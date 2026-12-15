"""
Carte vivante : la carte du lieu, corrigée par ce que le robot voit (correction du 15/12/2026).

Pourquoi. La carte 2D d'un lieu vient d'un scan : elle garde des taches (une personne passée
pendant le scan, une chaise déplacée depuis) et ses bords sont flous. Jusqu'ici Nav2 la prenait
pour une vérité : le 14/12/2026, sur le vrai robot, le calcul du chemin a été refusé 29 fois
(« Starting point in lethal space ») parce que le robot se tenait à 35 cm d'une table de la
carte, et « Y aller » a répondu dix fois « je ne peux pas vous y emmener » dans une pièce
dégagée. Ce nœud se place entre la carte du lieu et le calcul du chemin :

    map_server → /map → carte_vivante → /carte_vivante → carte de coût globale de Nav2

La carte du lieu n'est jamais modifiée sur le disque, et le repérage (AMCL) lit toujours /map.
Trois règles retirent des obstacles de la carte donnée au calcul du chemin :

  1. Là où le robot se tient. Dans un disque de rayon_libre autour du robot, les obstacles de
     la carte ne comptent pas : le robot y est, donc la place est libre. Le calcul du chemin
     n'est plus jamais refusé à cause de l'endroit où le robot se trouve. Les petites taches
     (taille_max_tache cases au plus) restent ignorées duree_trace_s après son passage ; les
     murs et les gros obstacles, seulement là où le robot est à cet instant (une trace le long
     d'un mur fin y ouvrirait un passage pour le calcul du chemin).
  2. Là où le LiDAR voit le sol (DÉSACTIVÉE par défaut, réglage ecarter_par_le_sol). Une
     petite tache de la carte est écartée quand, sur observations_min mesures, le LiDAR voit
     le sol sur au moins part_sol de ses cases et aucun obstacle dessus ; elle revient dès
     qu'il y revoit un obstacle. Les grands obstacles ne sont jamais écartés par cette règle.
     Pourquoi désactivée (relecture du 15/12/2026) : dans /points, le relais ramène au sol
     tout ce qui est plus bas que 15 cm + 5,2 cm par mètre (le sol paraît en hauteur quand la
     tête penche). Un objet bas, de 10 à 20 cm, est donc pris pour du sol : la règle
     l'effacerait de la carte, alors que ni la carte de coût locale ni le Collision Monitor
     ne le voient. Tant que le nœud ne reçoit pas les hauteurs mesurées, la carte du lieu
     reste la seule protection contre ces objets : on ne l'efface pas automatiquement.
  3. Là où l'utilisateur a placé un point. Autour de chaque nœud des itinéraires et de chaque
     salle, le même disque est libre : un point placé à 28 cm d'un obstacle de la carte ne
     fait plus refuser tout l'itinéraire. Exception : à moins de distance_min_mur d'un mur ou
     d'un gros obstacle, seules les petites taches sont dégagées (le disque ouvrirait le mur),
     et le journal demande de déplacer le point.

Ce qui protège le robot ne change pas : la carte de coût locale et le Collision Monitor ne
lisent que le LiDAR, jamais la carte. Les zones interdites (masque Keepout) ne passent pas par
ici : elles restent des murs. Si la position du robot saute (nouveau repérage), toutes les
corrections sont oubliées. Si le nœud s'arrête, ros2 launch le relance (respawn).

Sujets :
  /map                  nav_msgs/OccupancyGrid  la carte du lieu (map_server), fiable et gardée
  /points               sensor_msgs/PointCloud2 le nuage donné à la navigation (relais), repère
                                                du LiDAR, sol ramené à la hauteur 0 ; lu
                                                seulement si la règle 2 est activée
  /reperage/etat        std_msgs/String         JSON du relais : sans repérage, rien n'est
                                                corrigé ; un saut du repérage fait tout oublier
  /carte_vivante        nav_msgs/OccupancyGrid  la carte corrigée, fiable et gardée (comme /map)
  /carte_vivante/etat   std_msgs/String         JSON {version, cases_ignorees, taches_ecartees,
                                                cases_taches, cases_robot, cases_points,
                                                sol_vu, regle_sol, message}, une fois par
                                                seconde

La logique (classe CarteVivante) n'utilise que numpy : elle se teste sans ROS.

  ros2 run g1_nav carte_vivante --ros-args -p lieu:=demo -p etage:=rdc
"""
import array
import json
import math
import time

import numpy as np

SUJET_CARTE = '/carte_vivante'
SUJET_ETAT = '/carte_vivante/etat'
# Une case de /map est un obstacle à partir de cette valeur (map_server : 100 ; inconnue : -1)
SEUIL_OCCUPE = 65

REGLAGES = {
    # Règles 1 et 3. Le calcul du chemin refuse un départ à moins de 0,35 m d'un obstacle
    # (robot_radius de la carte de coût globale) : 0,40 m, une case de plus. Pas davantage :
    # le disque ne doit pas ouvrir dans un mur fin un passage de 0,70 m, assez large pour un
    # chemin (avec 0,40 m, il faudrait que le centre du robot soit à 19 cm du mur).
    'rayon_libre': 0.40,
    # La trace du robot ne vaut que pour les petites taches : additionnée le long d'un mur fin,
    # elle y ouvrirait un passage (relecture du 15/12/2026)
    'duree_trace_s': 20.0,
    # Règle 3 : à moins de cela d'un mur ou d'un gros obstacle (centre de la case), le point ne
    # le fait pas ignorer : le trou dans un mur d'une case dépasserait 0,62 m
    'distance_min_mur': 0.25,
    # Petite tache : 100 cases, 0,25 m², une personne ou une chaise ; une table en fait 300.
    'taille_max_tache': 100,
    # Règle 2 : désactivée par défaut (voir l'en-tête : un objet bas passe pour du sol)
    'ecarter_par_le_sol': False,
    # Le relais ramène au sol les points bas (15 cm + 5,2 cm par mètre) : à plus de 3,5 m, un
    # objet de 33 cm passerait pour du sol.
    'portee': 3.5,
    'hauteur_sol': 0.05,
    'hauteur_min': 0.15,
    'hauteur_max': 1.9,
    'observations_min': 5,
    'part_sol': 0.5,
    # Un obstacle fin n'est pas vu à chaque mesure : une seule mesure suffit à rétablir la
    # tache, et rien ne l'écarte de nouveau avant delai_apres_obstacle_s
    'obstacles_pour_retablir': 1,
    'delai_apres_obstacle_s': 60.0,
    # Saut du repérage : plus de saut_max_m d'un coup, ou plus de saut_min_m à plus de
    # vitesse_saut_m_s (le robot ne marche pas si vite)
    'saut_max_m': 1.0,
    'saut_min_m': 0.3,
    'vitesse_saut_m_s': 1.5,
}


def etiqueter(occupe):
    """
    Numérote les groupes de cases occupées qui se touchent (côtés et coins).

    Renvoie (etiquettes, tailles) : etiquettes vaut 0 pour une case libre, sinon le numéro de
    son groupe ; tailles[n] est le nombre de cases du groupe n (tailles[0] vaut 0).
    """
    hauteur, largeur = occupe.shape
    etiquettes = np.zeros((hauteur, largeur), dtype=np.int32)
    lignes, colonnes = np.nonzero(occupe)
    restantes = set(zip(lignes.tolist(), colonnes.tolist()))
    tailles = [0]
    while restantes:
        numero = len(tailles)
        pile = [restantes.pop()]
        groupe = []
        while pile:
            i, j = pile.pop()
            groupe.append((i, j))
            for a in (i - 1, i, i + 1):
                for b in (j - 1, j, j + 1):
                    if (a, b) in restantes:
                        restantes.remove((a, b))
                        pile.append((a, b))
        lignes, colonnes = zip(*groupe)
        etiquettes[list(lignes), list(colonnes)] = numero
        tailles.append(len(groupe))
    return etiquettes, np.array(tailles, dtype=np.int64)


def elargir(etiquettes):
    """Chaque case libre prend le numéro d'un groupe voisin (côtés et coins), s'il y en a un."""
    larges = etiquettes.copy()
    hauteur, largeur = etiquettes.shape
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            if di == 0 and dj == 0:
                continue
            source = etiquettes[max(0, -di):hauteur - max(0, di),
                                max(0, -dj):largeur - max(0, dj)]
            cible = larges[max(0, di):hauteur - max(0, -di), max(0, dj):largeur - max(0, -dj)]
            np.copyto(cible, source, where=(cible == 0) & (source != 0))
    return larges


class CarteVivante:
    """La carte du lieu et ses corrections. Aucune dépendance à ROS."""

    def __init__(self, occupation, resolution, origine, reglages=None):
        """
        Prépare la carte.

        occupation : tableau (hauteur, largeur) comme nav_msgs/OccupancyGrid (ligne 0 : y le
                     plus petit) : -1 inconnu, 0 libre, 100 occupé ;
        resolution : côté d'une case, en mètres ;
        origine    : (x, y) du coin de la case (0, 0), dans le repère de la carte ;
        reglages   : valeurs de REGLAGES à changer.
        """
        self.reglages = dict(REGLAGES, **(reglages or {}))
        self.origine_carte = np.array(occupation, dtype=np.int8)
        if self.origine_carte.ndim != 2:
            raise ValueError('la carte doit être un tableau à deux dimensions')
        self.resolution = float(resolution)
        self.origine = (float(origine[0]), float(origine[1]))
        self.occupe = self.origine_carte >= SEUIL_OCCUPE
        self.etiquettes, self.tailles = etiqueter(self.occupe)
        petites = self.tailles <= int(self.reglages['taille_max_tache'])
        petites[0] = False
        self.petite = petites                        # par numéro de groupe
        self._petites = np.where(petites[self.etiquettes], self.etiquettes, 0)
        self._larges = elargir(self._petites)        # avec une case de marge : obstacles vus
        self._gros = self.occupe & (self._petites == 0)     # murs, tables : jamais de trace
        nombre = len(self.tailles)
        self.ecartee = np.zeros(nombre, dtype=bool)
        self._observations = np.zeros(nombre, dtype=np.int64)
        self._obstacles = np.zeros(nombre, dtype=np.int64)
        self._obstacle_vu_a = np.full(nombre, -math.inf)
        self._sol_vu = np.zeros(self.occupe.shape, dtype=bool)
        self._libre_jusqua = np.full(self.occupe.shape, -math.inf)
        self._points = np.zeros(self.occupe.shape, dtype=bool)
        self.points_proches = []                     # (nom, distance à l'obstacle le plus proche)
        self.points_pres_d_un_mur = []               # (nom, distance) : non dégagés (règle 3)
        self._derniere_pose = None
        self._dernier_instant = None
        self._ici = None                             # disque du robot à cet instant
        self._sol_vu_a = None

    # ------------------------------------------------------------ outils

    def case(self, x, y):
        """(ligne, colonne) de la case qui contient le point (x, y), même hors de la carte."""
        return (int(math.floor((y - self.origine[1]) / self.resolution)),
                int(math.floor((x - self.origine[0]) / self.resolution)))

    def centre(self, numero):
        """(x, y) du centre du groupe de cases numero, en mètres."""
        lignes, colonnes = np.nonzero(self.etiquettes == numero)
        return (self.origine[0] + (float(colonnes.mean()) + 0.5) * self.resolution,
                self.origine[1] + (float(lignes.mean()) + 0.5) * self.resolution)

    def _disque(self, x, y, rayon):
        """(tranches, masque) des cases dont le centre est à moins de rayon de (x, y)."""
        hauteur, largeur = self.occupe.shape
        i, j = self.case(x, y)
        n = int(math.ceil(rayon / self.resolution)) + 1
        i0, i1 = max(0, i - n), min(hauteur, i + n + 1)
        j0, j1 = max(0, j - n), min(largeur, j + n + 1)
        if i0 >= i1 or j0 >= j1:
            return None, None
        ys = self.origine[1] + (np.arange(i0, i1) + 0.5) * self.resolution
        xs = self.origine[0] + (np.arange(j0, j1) + 0.5) * self.resolution
        masque = np.hypot(xs[None, :] - x, ys[:, None] - y) <= rayon
        return (slice(i0, i1), slice(j0, j1)), masque

    def distance_obstacle(self, x, y, portee=1.0, gros=False):
        """
        Distance de (x, y) au centre de la case occupée la plus proche, ou None au-delà.

        gros : seulement les murs et les gros obstacles (pas les petites taches).
        """
        tranches, masque = self._disque(x, y, portee)
        if tranches is None:
            return None
        cases = self._gros if gros else self.occupe
        lignes, colonnes = np.nonzero(cases[tranches] & masque)
        if not len(lignes):
            return None
        ys = self.origine[1] + (lignes + tranches[0].start + 0.5) * self.resolution
        xs = self.origine[0] + (colonnes + tranches[1].start + 0.5) * self.resolution
        return float(np.hypot(xs - x, ys - y).min())

    # ------------------------------------------------------------ les trois règles

    def noter_points(self, points):
        """
        Règle 3 : les points placés par l'utilisateur, [(nom, x, y), ...].

        Renvoie ceux qui sont à moins de rayon_libre d'un obstacle de la carte :
        [(nom, distance)], le plus proche d'abord. Ceux qui sont à moins de distance_min_mur
        d'un mur ou d'un gros obstacle sont dans points_pres_d_un_mur : autour d'eux, seules
        les petites taches sont dégagées.
        """
        rayon = float(self.reglages['rayon_libre'])
        marge = float(self.reglages['distance_min_mur'])
        self._points[:] = False
        proches, murs = [], []
        for nom, x, y in points:
            x, y = float(x), float(y)
            tranches, masque = self._disque(x, y, rayon)
            if tranches is None:
                continue
            mur = self.distance_obstacle(x, y, rayon, gros=True)
            if mur is not None and mur < marge:
                masque = masque & (self._petites[tranches] != 0)
                murs.append((str(nom), round(mur, 2)))
            self._points[tranches] |= masque
            distance = self.distance_obstacle(x, y, rayon)
            if distance is not None:
                proches.append((str(nom), round(distance, 2)))
        self.points_proches = sorted(proches, key=lambda p: p[1])
        self.points_pres_d_un_mur = sorted(murs, key=lambda p: p[1])
        return list(self.points_proches)

    def noter_robot(self, x, y, instant):
        """
        Règle 1 : le robot est en (x, y) à l'instant donné (secondes).

        Renvoie 'saut' si la position a sauté (tout est oublié), sinon None.
        """
        x, y, instant = float(x), float(y), float(instant)
        if not (math.isfinite(x) and math.isfinite(y)):
            return None
        r = self.reglages
        evenement = None
        if self._derniere_pose is not None:
            distance = math.dist(self._derniere_pose, (x, y))
            duree = instant - self._dernier_instant
            trop_vite = (distance > float(r['saut_min_m']) and duree > 0.0
                         and distance / duree > float(r['vitesse_saut_m_s']))
            if distance > float(r['saut_max_m']) or trop_vite:
                self.oublier()
                evenement = 'saut'
        self._derniere_pose, self._dernier_instant = (x, y), instant
        tranches, masque = self._disque(x, y, float(r['rayon_libre']))
        self._ici = None if tranches is None else (tranches, masque)
        if tranches is not None:
            # la trace : seulement sur les petites taches (jamais sur un mur)
            zone = self._libre_jusqua[tranches]
            fin = instant + float(r['duree_trace_s'])
            np.copyto(zone, fin, where=masque & (self._petites[tranches] != 0) & (zone < fin))
        return evenement

    def robot_inconnu(self):
        """Règle 1 : la position du robot n'est plus connue, son disque n'est plus ignoré."""
        self._ici = None

    def noter_nuage(self, points, robot, instant):
        """
        Règle 2 : une mesure du LiDAR, points (N, 3) dans le repère de la carte, sol à z = 0.

        robot : (x, y) du robot au même instant. Renvoie les événements :
        [('ecartee' ou 'retablie', numéro du groupe), ...]. Sans le réglage
        ecarter_par_le_sol, la règle ne fait rien.
        """
        r = self.reglages
        points = np.asarray(points, dtype=float).reshape(-1, 3)
        if not r['ecarter_par_le_sol'] or not len(points):
            return []
        pres = np.hypot(points[:, 0] - robot[0], points[:, 1] - robot[1]) <= float(r['portee'])
        points = points[pres]
        lignes = np.floor((points[:, 1] - self.origine[1]) / self.resolution).astype(np.int64)
        colonnes = np.floor((points[:, 0] - self.origine[0]) / self.resolution).astype(np.int64)
        hauteur, largeur = self.occupe.shape
        dedans = (lignes >= 0) & (lignes < hauteur) & (colonnes >= 0) & (colonnes < largeur)
        lignes, colonnes, z = lignes[dedans], colonnes[dedans], points[dedans, 2]
        sol = z < float(r['hauteur_sol'])
        obstacle = (z >= float(r['hauteur_min'])) & (z <= float(r['hauteur_max']))
        if sol.any():
            self._sol_vu_a = float(instant)
        avec_obstacle = set(np.unique(self._larges[lignes[obstacle], colonnes[obstacle]]).tolist())
        avec_obstacle.discard(0)
        sous_sol = self._petites[lignes[sol], colonnes[sol]]
        garde = sous_sol != 0
        self._sol_vu[lignes[sol][garde], colonnes[sol][garde]] = True
        avec_sol = set(np.unique(sous_sol[garde]).tolist()) - avec_obstacle
        evenements = []
        for numero in avec_obstacle:
            self._observations[numero] = 0
            self._sol_vu[self.etiquettes == numero] = False
            self._obstacles[numero] += 1
            self._obstacle_vu_a[numero] = float(instant)
            if self.ecartee[numero] \
                    and self._obstacles[numero] >= int(r['obstacles_pour_retablir']):
                self.ecartee[numero] = False
                evenements.append(('retablie', numero))
        for numero in avec_sol:
            # une mesure « sol seul » ne remet pas à zéro le compte des obstacles vus : un
            # obstacle fin n'est pas touché à chaque mesure
            self._observations[numero] += 1
            if self.ecartee[numero] or self._observations[numero] < int(r['observations_min']):
                continue
            if float(instant) - self._obstacle_vu_a[numero] < float(r['delai_apres_obstacle_s']):
                continue
            vues = int(np.count_nonzero(self._sol_vu & (self.etiquettes == numero)))
            if vues >= float(r['part_sol']) * int(self.tailles[numero]):
                self.ecartee[numero] = True
                self._obstacles[numero] = 0
                evenements.append(('ecartee', numero))
        return evenements

    def oublier(self):
        """Oublie tout ce qui a été vu (règles 1 et 2) : la position du robot a sauté."""
        self.ecartee[:] = False
        self._observations[:] = 0
        self._obstacles[:] = 0
        self._obstacle_vu_a[:] = -math.inf
        self._sol_vu[:] = False
        self._libre_jusqua[:] = -math.inf
        self._derniere_pose = None
        self._dernier_instant = None
        self._ici = None

    # ------------------------------------------------------------ résultat

    def _masques(self, instant):
        robot = self.occupe & (self._libre_jusqua > float(instant))
        if self._ici is not None:
            tranches, masque = self._ici
            robot[tranches] |= self.occupe[tranches] & masque
        points = self.occupe & self._points
        taches = self.occupe & self.ecartee[self.etiquettes]
        return robot, points, taches

    def carte(self, instant):
        """La carte corrigée à l'instant donné : même forme et mêmes valeurs que l'entrée."""
        robot, points, taches = self._masques(instant)
        corrigee = self.origine_carte.copy()
        corrigee[robot | points | taches] = 0
        return corrigee

    def resume(self, instant):
        """Le contenu de /carte_vivante/etat (sans le message)."""
        robot, points, taches = self._masques(instant)
        sol_vu = self._sol_vu_a is not None and float(instant) - self._sol_vu_a <= 5.0
        return {'version': 1,
                'cases_ignorees': int(np.count_nonzero(robot | points | taches)),
                'taches_ecartees': int(np.count_nonzero(self.ecartee)),
                'cases_taches': int(np.count_nonzero(taches)),
                'cases_robot': int(np.count_nonzero(robot)),
                'cases_points': int(np.count_nonzero(points)),
                'sol_vu': bool(sol_vu),
                'regle_sol': bool(self.reglages['ecarter_par_le_sol'])}


def message_etat(resume):
    """Phrase pour l'utilisateur, d'après resume()."""
    morceaux = []
    if resume['taches_ecartees']:
        n = resume['taches_ecartees']
        morceaux.append(f'{n} tache{"s" if n > 1 else ""} de la carte écartée'
                        f'{"s" if n > 1 else ""} (le LiDAR y voit le sol)')
    if resume['cases_robot']:
        morceaux.append('le robot est tout près d\'un obstacle de la carte, ignoré tant qu\'il '
                        'est là')
    if not morceaux:
        return 'Rien à corriger sur la carte en ce moment.'
    return 'Carte corrigée : ' + ' ; '.join(morceaux) + '.'


# ---------------------------------------------------------------------------------- nœud ROS

try:
    import rclpy
    from rclpy.node import Node
except ImportError:      # logique seule, sans ROS (tests)
    rclpy = None
    Node = object

# Corrections et publication de la carte, au plus ; elle n'est republiée que si elle change.
# Plus vite ne servirait à rien : la carte de coût globale ne relit sa carte qu'une fois par
# seconde (update_frequency). Le calcul du chemin voit donc le disque du robot (règle 1) avec
# 1,5 s de retard au plus.
FREQUENCE_HZ = 2.0
PERIODE_ETAT_S = 1.0
# Règle 2 : à défaut de la position du LiDAR à l'heure exacte de la mesure, la plus récente
# convient si elle en est à moins de cela (à 0,5 m/s : 12 cm, moins de trois cases)
ECART_TF_MAX_S = 0.25
DELAI_SANS_MESURE_S = 10.0       # règle 2 : au-delà, le journal le dit
DELAI_REPERAGE_PERIME_S = 2.0
DELAI_POSE_PERIMEE_S = 1.0
PERIODE_ANNONCE_S = 30.0         # même avertissement, au plus une fois par période


class NoeudCarteVivante(Node):
    """Nœud ROS 2 : /map et /points → /carte_vivante."""

    def __init__(self):
        super().__init__('carte_vivante')
        from nav_msgs.msg import OccupancyGrid
        from rcl_interfaces.msg import ParameterDescriptor
        from rclpy.qos import (DurabilityPolicy, HistoryPolicy, qos_profile_sensor_data,
                               QoSProfile, ReliabilityPolicy)
        from sensor_msgs.msg import PointCloud2
        from std_msgs.msg import String
        import tf2_ros

        self.lieu = self.declare_parameter('lieu', '').value
        self.etage = self.declare_parameter('etage', '').value
        self.repere_robot = self.declare_parameter('repere_robot', 'base_link').value
        sujet_carte = self.declare_parameter('carte', '/map').value
        sujet_nuage = self.declare_parameter('nuage', '/points').value
        libre = ParameterDescriptor(dynamic_typing=True)
        self.reglages = {nom: type(defaut)(self.declare_parameter(nom, defaut, libre).value)
                         for nom, defaut in REGLAGES.items()}
        self.carte = None
        self._info = None
        self._publiee = None
        self._nuage = None
        self._reperage = None            # (repéré ou non, instant de réception)
        self._sauts = None               # compteur de sauts du relais (/reperage/etat)
        self._mesure_utile = None        # règle 2 : dernière mesure placée sur la carte
        self._annonces = {}
        self._dernier_etat = 0.0
        self.OccupancyGrid, self.String = OccupancyGrid, String
        self.tampon_tf = tf2_ros.Buffer()
        self.ecoute_tf = tf2_ros.TransformListener(self.tampon_tf, self)
        gardee = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                            durability=DurabilityPolicy.TRANSIENT_LOCAL,
                            history=HistoryPolicy.KEEP_LAST)
        self.pub_carte = self.create_publisher(OccupancyGrid, SUJET_CARTE, gardee)
        self.pub_etat = self.create_publisher(String, SUJET_ETAT, 10)
        self.create_subscription(OccupancyGrid, sujet_carte, self._sur_carte, gardee)
        if self.reglages['ecarter_par_le_sol']:      # règle 2 : désactivée par défaut
            self.create_subscription(PointCloud2, sujet_nuage, self._sur_nuage,
                                     qos_profile_sensor_data)
        self.create_subscription(String, '/reperage/etat', self._sur_reperage, 10)
        self.create_timer(1.0 / FREQUENCE_HZ, self._sur_minuterie)
        self.get_logger().info(
            f'carte vivante : en attente de la carte du lieu sur {sujet_carte} ; la carte '
            f'corrigée sort sur {SUJET_CARTE} (calcul du chemin de Nav2)')

    # ------------------------------------------------------------ entrées

    def _points_places(self):
        """Nœuds des itinéraires et salles de l'étage : [(nom, x, y)]. Vide si le lieu manque."""
        if not self.lieu or not self.etage:
            return []
        try:
            from g1_nav.routeur import Routeur
            routeur = Routeur.depuis_lieu(self.lieu, self.etage)
        except Exception as erreur:      # lieu illisible : la règle 3 est sautée, pas le reste
            self.get_logger().warn(f'carte vivante : points du lieu illisibles ({erreur}) : '
                                   'ils ne sont pas dégagés sur la carte')
            return []
        points = [(nom, x, y) for nom, (x, y) in routeur.noeuds.items()]
        points += [(nom, salle['pose'][0], salle['pose'][1])
                   for nom, salle in routeur.salles.items() if nom in routeur.noeuds]
        return points

    def _sur_carte(self, msg):
        hauteur, largeur = msg.info.height, msg.info.width
        if hauteur * largeur == 0 or len(msg.data) != hauteur * largeur:
            self.get_logger().error('carte vivante : carte du lieu vide ou abîmée, ignorée')
            return
        occupation = np.array(msg.data, dtype=np.int8).reshape(hauteur, largeur)
        origine = (msg.info.origin.position.x, msg.info.origin.position.y)
        self.carte = CarteVivante(occupation, msg.info.resolution, origine, self.reglages)
        self._info, self._repere = msg.info, msg.header.frame_id or 'map'
        proches = self.carte.noter_points(self._points_places())
        self._publiee = None
        self._publier()
        c = self.carte
        texte = (f'carte vivante prête : {largeur} × {hauteur} cases, '
                 f'{int(np.count_nonzero(c.occupe))} cases occupées en {len(c.tailles) - 1} '
                 f'obstacles, dont {int(np.count_nonzero(c.petite))} petites taches')
        if c.reglages['ecarter_par_le_sol']:
            texte += ' que le LiDAR peut écarter s\'il voit le sol à leur place'
        else:
            texte += (' ; le robot ignore les obstacles de la carte là où il se tient et '
                      'autour des points placés (la règle « le LiDAR voit le sol » est '
                      'désactivée)')
        murs = dict(c.points_pres_d_un_mur)
        degages = [(nom, d) for nom, d in proches if nom not in murs]
        if degages:
            liste = ', '.join(f'« {nom} » ({d:.2f} m)' for nom, d in degages[:6])
            texte += (f'. Points placés à moins de {c.reglages["rayon_libre"]:g} m d\'un '
                      f'obstacle de la carte, dégagés pour le calcul du chemin : {liste}'
                      + (f' et {len(degages) - 6} autres' if len(degages) > 6 else ''))
        self.get_logger().info(texte)
        if murs:
            liste = ', '.join(f'« {nom} » ({d:.2f} m)' for nom, d in list(murs.items())[:6])
            self.get_logger().warn(
                f'carte vivante : points placés à moins de {c.reglages["distance_min_mur"]:g} m '
                f'd\'un mur ou d\'un gros obstacle de la carte : {liste}'
                + (f' et {len(murs) - 6} autres' if len(murs) > 6 else '')
                + '. Ils ne sont pas dégagés (cela ouvrirait le mur) : le calcul du chemin '
                'peut être refusé à cet endroit. Déplacez ces points dans l\'éditeur '
                'd\'itinéraires, à 40 cm au moins des murs.')

    def _sur_nuage(self, msg):
        self._nuage = msg                # le plus récent seulement ; traité par la minuterie

    def _sur_reperage(self, msg):
        try:
            etat = json.loads(msg.data)
            repere, sauts = bool(etat.get('repere')), etat.get('sauts')
        except (ValueError, AttributeError):
            return
        avant, self._reperage = self._reperage, (repere, time.monotonic())
        retrouve = avant is not None and not avant[0] and repere
        saute = False
        if isinstance(sauts, int) and not isinstance(sauts, bool):
            saute = self._sauts is not None and sauts > self._sauts
            self._sauts = sauts
        if self.carte is not None and (saute or retrouve):
            # la position d'avant ne vaut plus rien : ce qui a été corrigé avec elle non plus
            self.carte.oublier()
            self.get_logger().warn(
                'carte vivante : le repérage du robot a '
                + ('sauté' if saute else 'été retrouvé')
                + ' : les corrections de la carte sont oubliées')

    # ------------------------------------------------------------ corrections

    def _non_repere(self):
        """Vrai si le relais dit, depuis peu, que le robot n'est pas repéré sur la carte."""
        if self._reperage is None:
            return False                 # pas de relais (simulation) : la position de TF suffit
        repere, recu = self._reperage
        return not repere and time.monotonic() - recu <= DELAI_REPERAGE_PERIME_S

    def _transformation(self, repere, instant):
        """Matrice 4 × 4 carte ← repere à l'instant donné (rclpy Time), ou None."""
        from g1_nav import nuages
        try:
            t = self.tampon_tf.lookup_transform(self._repere, repere, instant)
        except Exception:                # TF absente, trop vieille ou pas encore arrivée
            return None
        p, q = t.transform.translation, t.transform.rotation
        return nuages.matrice_quaternion((p.x, p.y, p.z), (q.x, q.y, q.z, q.w)), t.header.stamp

    def _transformation_proche(self, repere, instant):
        """
        Comme _transformation ; à défaut, la plus récente si elle date de l'instant demandé.

        Le nuage arrive souvent un peu avant la position qui porte son heure : sans ce repli, la
        mesure serait sautée, parfois longtemps de suite (relecture du 15/12/2026).
        """
        from rclpy.time import Time
        trouvee = self._transformation(repere, instant)
        if trouvee is not None:
            return trouvee
        trouvee = self._transformation(repere, Time())
        if trouvee is None:
            return None
        heure = Time.from_msg(trouvee[1]).nanoseconds
        if heure and abs(heure - instant.nanoseconds) * 1e-9 > ECART_TF_MAX_S:
            return None
        return trouvee

    def _annoncer(self, cle, texte, niveau='info'):
        """Journal, au plus une fois par PERIODE_ANNONCE_S pour une même clé."""
        maintenant = time.monotonic()
        if maintenant - self._annonces.get(cle, -math.inf) < PERIODE_ANNONCE_S:
            return
        self._annonces[cle] = maintenant
        getattr(self.get_logger(), niveau)(texte)

    def _sur_minuterie(self):
        if self.carte is None:
            return
        from g1_nav import nuages
        from rclpy.time import Time
        instant = self.get_clock().now().nanoseconds * 1e-9
        nuage, self._nuage = self._nuage, None
        pose = None if self._non_repere() else self._transformation(self.repere_robot, Time())
        if pose is not None:
            m_robot, horodatage = pose
            age = instant - Time.from_msg(horodatage).nanoseconds * 1e-9
            if Time.from_msg(horodatage).nanoseconds > 0 and age > DELAI_POSE_PERIMEE_S:
                pose = None
        if pose is not None:
            x, y = float(m_robot[0, 3]), float(m_robot[1, 3])
            if self.carte.noter_robot(x, y, instant) == 'saut':
                self.get_logger().warn('carte vivante : la position du robot a sauté (nouveau '
                                       'repérage) : les corrections de la carte sont oubliées')
            if self.carte.distance_obstacle(x, y, self.carte.reglages['rayon_libre']) is not None:
                self._annoncer('robot', 'carte vivante : le robot est à moins de '
                               f'{self.carte.reglages["rayon_libre"]:g} m d\'un obstacle de la '
                               f'carte, vers ({x:.2f} ; {y:.2f}) : ignoré pour le calcul du '
                               'chemin tant que le robot est là (le LiDAR, lui, surveille '
                               'toujours)')
            if nuage is not None:
                self._corriger(nuage, nuages)
        else:
            # position inconnue ou périmée : plus aucun obstacle n'est ignoré « là où le robot
            # se tient » (le disque resterait ouvert à un endroit où le robot n'est plus)
            self.carte.robot_inconnu()
        self._publier()
        if time.monotonic() - self._dernier_etat >= PERIODE_ETAT_S:
            self._publier_etat(instant)

    def _corriger(self, nuage, nuages):
        """Règle 2 avec un nuage : il lui faut la position du LiDAR à l'heure de la mesure."""
        from rclpy.time import Time
        heure = Time.from_msg(nuage.header.stamp)
        m = self._transformation_proche(nuage.header.frame_id, heure)
        m_robot = self._transformation_proche(self.repere_robot, heure)
        maintenant = time.monotonic()
        if self._mesure_utile is None:
            self._mesure_utile = maintenant
        if m is None or m_robot is None:
            if maintenant - self._mesure_utile > DELAI_SANS_MESURE_S:
                self._annoncer('heure', 'carte vivante : position du LiDAR inconnue à l\'heure '
                               f'des mesures depuis {maintenant - self._mesure_utile:.0f} s : '
                               'la règle « le LiDAR voit le sol » ne corrige plus rien (ni '
                               'tache écartée, ni tache rétablie)', 'warn')
            return
        try:
            points = nuages.appliquer(m[0], nuages.lire_xyz(nuage))
        except ValueError:
            return
        self._mesure_utile = maintenant
        robot = (float(m_robot[0][0, 3]), float(m_robot[0][1, 3]))
        instant = self.get_clock().now().nanoseconds * 1e-9
        for genre, numero in self.carte.noter_nuage(points, robot, instant):
            x, y = self.carte.centre(numero)
            taille = int(self.carte.tailles[numero])
            if genre == 'ecartee':
                self.get_logger().info(
                    f'carte vivante : tache de la carte écartée ({taille} cases vers '
                    f'({x:.2f} ; {y:.2f})) : le LiDAR voit le sol à cet endroit')
            else:
                self.get_logger().info(
                    f'carte vivante : tache de la carte rétablie ({taille} cases vers '
                    f'({x:.2f} ; {y:.2f})) : le LiDAR y voit un obstacle')

    # ------------------------------------------------------------ sorties

    def _publier(self):
        """Publie la carte corrigée si elle a changé depuis la dernière publication."""
        instant = self.get_clock().now()
        corrigee = self.carte.carte(instant.nanoseconds * 1e-9)
        if self._publiee is not None and np.array_equal(corrigee, self._publiee):
            return
        self._publiee = corrigee
        msg = self.OccupancyGrid()
        msg.header.frame_id = self._repere
        msg.header.stamp = instant.to_msg()
        msg.info = self._info
        # array : 0,4 ms pour une carte d'un million de cases, contre 65 ms pour une liste
        msg.data = array.array('b', corrigee.tobytes())
        self.pub_carte.publish(msg)

    def _publier_etat(self, instant):
        self._dernier_etat = time.monotonic()
        resume = self.carte.resume(instant)
        resume['message'] = message_etat(resume)
        self.pub_etat.publish(self.String(data=json.dumps(resume, ensure_ascii=False)))


def main(args=None):
    import signal
    import sys

    from g1_nav.odom_vers_tf import arret_demande, SuiviArret, tourner
    from rclpy.executors import ExternalShutdownException

    suivi = SuiviArret().installer()     # avant rclpy.init : note le Ctrl+C (voir tourner)
    rclpy.init(args=args)
    try:
        noeud = NoeudCarteVivante()
    except Exception as e:     # paramètre faux, messages absents : message clair, sans trace
        print(f'carte_vivante : {e}', file=sys.stderr)
        rclpy.try_shutdown()
        return 1
    try:
        tourner(noeud, rclpy.spin, lambda: arret_demande(suivi, rclpy.ok),
                fin_de_ros=(ExternalShutdownException,))
    finally:
        signal.signal(signal.SIGINT, signal.SIG_IGN)     # un second Ctrl+C ne coupe pas l'arrêt
        noeud.destroy_node()
        rclpy.try_shutdown()
    return 0


if __name__ == '__main__':
    import sys
    sys.exit(main())
