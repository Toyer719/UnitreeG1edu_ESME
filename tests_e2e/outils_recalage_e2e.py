#!/usr/bin/env python3
"""Outils des critères 45 (recalage en répétition) et 46 (sécurité du recalage), section 14.9 du plan : agent
Recalage.

  outils_recalage_e2e.py preparer --lieu ID [--murale]
      sur la COPIE du demo : les mires des critères (b204 au sol, libre, 0,8 m devant ; cdi au sol, liée à 0 m :
      sur la mire ; l'accueil au sol, libre), guide: {delai_avant_retour_s: 5} ; --murale (critère 46) :
      l'infirmerie tournée vers le bloc du milieu, à 0,5 m de son mur, avec une mire murale (arrêt libre) ;
      g1-lieu valider sans erreur ;
  outils_recalage_e2e.py critere-45 --api URL --lieu ID
      répétition par l'Atelier, repérage ; relocalisation décalée exprès (/faux_slam/decalage 0,30 / −0,20 /
      0,087) ; « Y aller » b204 : observation → correction (/reperage/demander près de la vérité) → placement →
      fini en moins de 90 s, TF et robot (vérité /g1_jumeau/odom) à 0,1 m de la vérité et de b204, précision
      cohérente, retour automatique seulement après le recalage ; recalage au retour (déclencheur retour) ; « Y
      aller » cdi : le robot finit sur la mire (fin à l'aveugle) ; « Recaler maintenant » ; la mire de b204 écrite
      avec une orientation fausse de 29,3° dans salles.yaml : refuse (ecart_enorme), aucune correction du
      repérage demandée, le robot reste repéré, le retour automatique part quand même et le robot rentre à
      l'accueil ; /recalage/etat conforme tout du long ; le petit état de la barre d'état dit « Recalé »
      (Firefox sans fenêtre) ;
  outils_recalage_e2e.py critere-46 --api URL --lieu ID
      même montage, une visite à chaque cas : ARRÊT pendant le placement, « Bloquer », faux G1 assis, pilotage :
      annule, robot arrêté, 15 s sans mouvement après la levée et aucun nouveau recalage ; mire absente ; écart
      énorme ; un « Y aller » pendant un recalage ; « Annuler » pendant une visite (le retour automatique part
      quand même) ; quelqu'un tout près du robot (une colonne posée dans Gazebo) : aucun petit pas n'arrive au faux
      G1 ; trop près d'une mire murale ; jamais d'erreur 500.

La caméra de la tête : celle de Gazebo (agent Caméra de la tête, /camera_tete/image/compressed) ; si elle ne publie
pas, le critère est « en attente » (77), sauf avec E2E_CAMERA_TETE=fabriquee : une caméra fabriquée ici (la vue des
mires rendue par projection depuis la vérité /g1_jumeau/odom, atelier.recalage.vision.rendre_vue), pour essayer
toute la chaîne avant elle. Le témoin des /cmd_vel du nœud recalage : son compteur (champ cmd_vel de l'état), avec
les ordres 7105 du pont au faux G1 et la vérité terrain. Code de sortie : 0 réussi, 1 échoué, 77 en attente.
"""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent
sys.path.insert(0, str(ICI))
sys.path.insert(0, str(RACINE))

EN_ATTENTE = 77
PREFIXE = 'recalage'
TOLERANCE_M = 0.10
IMMOBILE_M = 0.05
SANS_REPRISE_S = 15.0
DECALAGE = {'x': 0.30, 'y': -0.20, 'theta': 0.087}
CODES_HTTP = []
ETATS_FIN = ('fini', 'echec', 'refuse', 'annule')
MUR_INFIRMERIE_Y = 8.425                 # face sud du bloc du milieu (bloc_sud, y = 8,5, épaisseur 0,15)
OBSTACLE = 'obstacle_e2e'                # la colonne posée près du robot (critère 46, cas E ter)
OBSTACLE_COTE_M = 0.25                   # sa section carrée ; 1,8 m de haut : quelqu'un debout
OBSTACLE_DISTANCE_M = 0.46               # du centre du robot à son centre : sa face est à 0,34 m, dans le cercle
#                                          d'arrêt de la surveillance des obstacles (0,4 m), hors de l'emprise du robot


class Echec(Exception):
    pass


class EnAttente(Exception):
    pass


def dire(texte):
    print(f'[{PREFIXE}] {texte}', flush=True)


def ok(texte):
    dire(f'OK : {texte}')


def verifier(condition, message):
    if not condition:
        raise Echec(message)


def appel(api, methode, chemin, corps=None, delai=60):
    donnees = None if corps is None else json.dumps(corps).encode()
    r = urllib.request.Request(api + chemin, data=donnees, method=methode, headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(r, timeout=delai) as reponse:
            code, texte = reponse.status, reponse.read()
    except urllib.error.HTTPError as e:
        code, texte = e.code, e.read()
    CODES_HTTP.append((methode, chemin, code))
    try:
        return code, json.loads(texte or b'null')
    except ValueError:
        return code, {'detail': texte.decode('utf-8', 'replace')}


def angle(a):
    return math.atan2(math.sin(a), math.cos(a))


# ---------------------------------------------------------------- préparer la copie

def preparer(args):
    from atelier import chemin_lieu
    from atelier import lieu as L
    from atelier.lieu import charger_fiche, enregistrer_fiche
    from atelier.lieu import mires as M
    from atelier.tests.test_recalage_communs import mires_du_critere, poser_mires
    dossier = chemin_lieu(args.lieu)
    verifier(dossier.resolve() != (RACINE / 'lieux' / 'demo').resolve(), 'jamais dans lieux/demo : une copie')
    salles = [s.vers_dict() for s in L.charger_salles(dossier)]
    mires = mires_du_critere(salles)
    if args.murale:
        # l'infirmerie tournée vers le bloc du milieu, à 0,5 m de son mur ; la mire collée au mur, en face
        from atelier.lieu import principal
        salles = [s.vers_dict() for s in L.charger_salles(dossier)]
        for s in salles:
            if s['id'] == 'infirmerie':
                s['pose'] = {'x': 15.0, 'y': round(MUR_INFIRMERIE_Y - 0.5, 3), 'theta': 1.5708}
        principal.ecrire_salles(dossier, [L.Salle.depuis_dict(s) for s in salles], True)
        deja = [dict(s, mire=mires[s['id']]) for s in salles if s['id'] in mires]
        m = M.mire_par_defaut(next(s for s in salles if s['id'] == 'infirmerie'), deja)
        m.update({'montage': 'mur', 'hauteur_m': 0.4, 'arret': 'libre',
                  'pose': {'x': 15.0, 'y': MUR_INFIRMERIE_Y, 'theta': -1.5708}})
        mires['infirmerie'] = m
    rapport = poser_mires(dossier, mires)
    fiche = charger_fiche(dossier)
    fiche.guide = dict(fiche.guide or {}, delai_avant_retour_s=5.0)
    enregistrer_fiche(fiche, dossier)
    rapport = L.valider_lieu(dossier)
    verifier(rapport.ok, f'la copie avec ses mires n\'est pas valide : {rapport.texte()}')
    for s in L.charger_salles(dossier):
        if s.mire:
            dire(f'mire n° {s.mire["numero"]} : {s.id} ({s.mire.get("montage", "sol")}, arrêt '
                 f'{s.mire.get("arret", "libre")}) ; pose du point {s.pose.x:g}, {s.pose.y:g}, {s.pose.theta:g}')
    avertissements = [a for a in rapport.avertissements if 'mire' in a]
    for a in avertissements:
        dire(f'avertissement : {a}')
    return 0


# ---------------------------------------------------------------- caméra fabriquée (avant celle de Gazebo)

class CameraFabriquee:
    """La caméra de la tête rendue par projection depuis la vérité terrain : /camera_tete/image/compressed à 10 Hz."""

    def __init__(self, observateur, dossier, etage='rdc'):
        import cv2
        from atelier import lieu as L
        from atelier.lieu import mires as M
        from sensor_msgs.msg import CompressedImage
        from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy
        self.cv2, self.CompressedImage = cv2, CompressedImage
        self.obs = observateur
        self.camera = M.camera_tete(L.charger_fiche(dossier))
        self.mires = {int(s.mire['numero']): s.mire for s in L.charger_salles(dossier) if s.etage == etage and s.mire}
        self.retirees = set()
        qos = QoSProfile(depth=2, reliability=ReliabilityPolicy.BEST_EFFORT, history=HistoryPolicy.KEEP_LAST)
        self.pub = observateur.noeud.create_publisher(CompressedImage, '/camera_tete/image/compressed', qos)
        self.images = 0
        self._fin = threading.Event()
        self._fil = threading.Thread(target=self._tourner, daemon=True)
        self._fil.start()

    def _tourner(self):
        from atelier.recalage.vision import rendre_vue
        while not self._fin.is_set():
            debut = time.monotonic()
            verite = self.obs.verite()
            if verite is not None:
                mires = [m for n, m in self.mires.items() if n not in self.retirees]
                image = rendre_vue(verite, mires, self.camera)
                ok_, jpeg = self.cv2.imencode('.jpg', image, [self.cv2.IMWRITE_JPEG_QUALITY, 80])
                m = self.CompressedImage()
                m.header.stamp = self.obs.noeud.get_clock().now().to_msg()
                m.header.frame_id, m.format, m.data = 'camera_tete', 'jpeg', jpeg.tobytes()
                self.pub.publish(m)
                self.images += 1
            self._fin.wait(max(0.0, 0.1 - (time.monotonic() - debut)))

    def retirer(self, numero):
        self.retirees.add(int(numero))

    def fermer(self):
        self._fin.set()
        self._fil.join(timeout=2)


def retirer_modele_gazebo(nom, etage='rdc'):
    """Retire un modèle du monde de Gazebo (service /world/<etage>/remove)."""
    r = subprocess.run(['ign', 'service', '-s', f'/world/{etage}/remove', '--reqtype', 'ignition.msgs.Entity',
                        '--reptype', 'ignition.msgs.Boolean', '--timeout', '5000', '--req',
                        f'name: "{nom}" type: MODEL'], capture_output=True, text=True, timeout=20)
    return r.returncode == 0 and 'true' in r.stdout, (r.stdout + r.stderr).strip()


def retirer_mire_gazebo(numero, etage='rdc'):
    """Retire le modèle mire_<numero> du monde de Gazebo."""
    return retirer_modele_gazebo(f'mire_{numero}', etage)


def poser_obstacle_gazebo(x, y, etage='rdc', nom=OBSTACLE):
    """Pose une colonne fixe (OBSTACLE_COTE_M de côté, 1,8 m de haut : quelqu'un debout) en (x, y) dans le monde de
    Gazebo (service /world/<etage>/create) : le lidar du faux G1 la voit, donc la surveillance des obstacles aussi."""
    boite = f'<geometry><box><size>{OBSTACLE_COTE_M} {OBSTACLE_COTE_M} 1.8</size></box></geometry>'
    sdf = (f"<sdf version='1.7'><model name='{nom}'><static>true</static><link name='corps'>"
           f"<collision name='contact'>{boite}</collision><visual name='vue'>{boite}</visual></link></model></sdf>")
    r = subprocess.run(['ign', 'service', '-s', f'/world/{etage}/create', '--reqtype',
                        'ignition.msgs.EntityFactory', '--reptype', 'ignition.msgs.Boolean', '--timeout', '5000',
                        '--req', f'sdf: "{sdf}" name: "{nom}" allow_renaming: false '
                                 f'pose: {{position: {{x: {x:.3f}, y: {y:.3f}, z: 0.9}}}}'],
                       capture_output=True, text=True, timeout=20)
    return r.returncode == 0 and 'true' in r.stdout, (r.stdout + r.stderr).strip()


# ---------------------------------------------------------------- observateur ROS 2

class Observateur:
    """Le recalage, le guide, le pont, le repérage, la vérité terrain, TF et les ordres au faux G1 ; vérifie chaque
    /recalage/etat (schéma etat_recalage et ses règles)."""

    def __init__(self):
        import rclpy
        from nav_msgs.msg import Odometry
        from rclpy.executors import SingleThreadedExecutor
        from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
        from sensor_msgs.msg import CompressedImage
        from std_msgs.msg import Int32, String
        import tf2_ros
        from atelier.lieu import valider_message
        self.rclpy, self.String, self.Int32, self.valider = rclpy, String, Int32, valider_message
        self.contexte = rclpy.Context()
        rclpy.init(context=self.contexte)
        self.noeud = n = rclpy.create_node('e2e_recalage_observateur', context=self.contexte)
        self.verrou = threading.Lock()
        self.recus = []             # (instant, sujet, données)
        self.verites = []           # (instant, x, y, theta)
        self.requetes = []          # (instant, api_id, paramètre) de /api/sport/request
        self.images = []            # instants des images de la caméra de la tête
        self.non_conformes = []
        fiable = QoSProfile(depth=50, reliability=ReliabilityPolicy.RELIABLE)
        for sujet in ('/recalage/etat', '/recalage/demande', '/reperage/demander', '/reperage/etat', '/guide/etat',
                      '/guide/evenement', '/guide/aller', '/pont/etat'):
            n.create_subscription(String, sujet, self._recepteur(sujet), fiable)
        n.create_subscription(Odometry, '/g1_jumeau/odom', self._verite, qos_profile_sensor_data)
        n.create_subscription(CompressedImage, '/camera_tete/image/compressed', self._image, qos_profile_sensor_data)
        try:
            from unitree_api.msg import Request
            n.create_subscription(Request, '/api/sport/request', self._requete, fiable)
        except ImportError:
            pass
        verrou = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                            durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.pub_maitre = n.create_publisher(String, '/mouvement/maitre', verrou)
        self.pub_mode = n.create_publisher(Int32, '/g1_jumeau/mode',
                                           QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE))
        self.pub_decalage = n.create_publisher(String, '/faux_slam/decalage', QoSProfile(
            depth=10, reliability=ReliabilityPolicy.RELIABLE))
        self.tampon = tf2_ros.Buffer()
        self.ecoute_tf = tf2_ros.TransformListener(self.tampon, n)
        self.executeur = SingleThreadedExecutor(context=self.contexte)
        self.executeur.add_node(n)
        self._fin = threading.Event()
        self._fil = threading.Thread(target=self._tourner, daemon=True)
        self._fil.start()

    def _tourner(self):
        while not self._fin.is_set() and self.contexte.ok():
            self.executeur.spin_once(timeout_sec=0.05)

    def _recepteur(self, sujet):
        def recevoir(m):
            try:
                d = json.loads(m.data)
            except ValueError:
                d = {'brut': m.data}
            if sujet == '/recalage/etat':
                erreurs = self.valider('etat_recalage', d)
                if erreurs:
                    self.non_conformes.append((d.get('etat'), erreurs[:2]))
            with self.verrou:
                self.recus.append((time.monotonic(), sujet, d))
                del self.recus[:-40000]
        return recevoir

    def _verite(self, m):
        from atelier.lieu import quaternion_vers_cap
        p = m.pose.pose
        with self.verrou:
            self.verites.append((time.monotonic(), p.position.x, p.position.y, quaternion_vers_cap(p.orientation)))
            del self.verites[:-30000]

    def _image(self, m):
        with self.verrou:
            self.images.append(time.monotonic())
            del self.images[:-2000]

    def _requete(self, m):
        try:
            parametre = json.loads(m.parameter) if m.parameter else {}
        except ValueError:
            parametre = {}
        with self.verrou:
            self.requetes.append((time.monotonic(), m.header.identity.api_id, parametre))
            del self.requetes[:-20000]

    # ------------------------------------------------ lectures

    def dernier(self, sujet):
        with self.verrou:
            for t, s, d in reversed(self.recus):
                if s == sujet:
                    return d
        return None

    def messages(self, sujet, depuis=0.0):
        with self.verrou:
            return [(t, d) for t, s, d in self.recus if s == sujet and t >= depuis]

    def recalage(self):
        return self.dernier('/recalage/etat') or {}

    def guide(self):
        return self.dernier('/guide/etat') or {}

    def verite(self):
        with self.verrou:
            return self.verites[-1][1:] if self.verites else None

    def verite_a(self, instant):
        with self.verrou:
            if not self.verites:
                return None
            return min(self.verites, key=lambda v: abs(v[0] - instant))[1:]

    def deplacement(self, t0, t1=math.inf):
        with self.verrou:
            v = [x for x in self.verites if t0 <= x[0] <= t1]
        if not v:
            return 0.0
        return max(math.hypot(x[1] - v[0][1], x[2] - v[0][2]) for x in v)

    def vitesse(self, duree=0.5):
        t = time.monotonic()
        with self.verrou:
            v = [x for x in self.verites if x[0] >= t - duree]
        if len(v) < 2 or v[-1][0] - v[0][0] < 0.2:
            return 0.0
        return math.hypot(v[-1][1] - v[0][1], v[-1][2] - v[0][2]) / (v[-1][0] - v[0][0])

    def ordres_non_nuls(self, t0):
        with self.verrou:
            return [p for t, a, p in self.requetes if t >= t0 and a == 7105
                    and any(abs(x) > 1e-6 for x in (p.get('velocity') or [0, 0, 0]))]

    def frequence_images(self, duree=3.0):
        t = time.monotonic()
        with self.verrou:
            return len([x for x in self.images if x >= t - duree]) / duree

    def tf(self):
        from rclpy.time import Time
        from atelier.lieu import quaternion_vers_cap
        try:
            tr = self.tampon.lookup_transform('map', 'base_link', Time())
        except Exception:      # noqa: BLE001
            return None
        t, q = tr.transform.translation, tr.transform.rotation
        return t.x, t.y, quaternion_vers_cap(q)

    def cmd_vel(self):
        """Compteur des /cmd_vel du nœud recalage (champ cmd_vel de son état)."""
        return (self.recalage().get('cmd_vel') or {'publies': 0, 'non_nuls': 0})

    def attendre(self, condition, delai, message, pas=0.1):
        fin = time.monotonic() + delai
        while time.monotonic() < fin:
            v = condition()
            if v:
                return v
            time.sleep(pas)
        r, g = self.recalage(), self.guide()
        raise Echec(f'{message} (recalage : {r.get("etat")} {r.get("probleme")}, {r.get("message")} ; guide : '
                    f'{g.get("etat")} {g.get("message", "")})')

    def attendre_fin_recalage(self, depuis, delai, message, salle=None):
        """Le premier recalage terminé après depuis (du point salle, si on le donne) : un état de fin publié après un
        état en cours, ou dont le champ dernier a changé (un refus immédiat) ; l'état de fin d'avant, republié 2 fois
        par seconde, ne compte pas."""
        derniers_avant = [json.dumps(d.get('dernier'), sort_keys=True) for t, d in self.messages('/recalage/etat')
                          if t < depuis]

        def fini():
            vu_en_cours = False
            for _, d in self.messages('/recalage/etat', depuis):
                if salle is not None and d.get('salle') != salle:
                    continue
                if d.get('etat') in ('observation', 'correction', 'placement', 'verification'):
                    vu_en_cours = True
                elif d.get('etat') in ETATS_FIN and (
                        vu_en_cours or json.dumps(d.get('dernier'), sort_keys=True) not in derniers_avant):
                    return d
            return None
        return self.attendre(fini, delai, message)

    def nav2_actif(self):
        from lifecycle_msgs.srv import GetState
        if not hasattr(self, '_client_nav2'):
            self._client_nav2 = self.noeud.create_client(GetState, '/bt_navigator/get_state')
        if not self._client_nav2.wait_for_service(timeout_sec=0.5):
            return False
        futur = self._client_nav2.call_async(GetState.Request())
        fin = time.monotonic() + 3.0
        while not futur.done() and time.monotonic() < fin:
            time.sleep(0.05)
        return bool(futur.done() and futur.result() and futur.result().current_state.label == 'active')

    # ------------------------------------------------ actions

    def decaler(self, d):
        for _ in range(3):
            self.pub_decalage.publish(self.String(data=json.dumps(d)))
            time.sleep(0.05)

    def maitre(self, maitre):
        from datetime import datetime
        m = {'version': 1, 'maitre': maitre, 'par': 'e2e', 'message': 'essai',
             'depuis': datetime.now().astimezone().isoformat(timespec='seconds')}
        self.pub_maitre.publish(self.String(data=json.dumps(m)))

    def mode_g1(self, fsm):
        for _ in range(3):
            self.pub_mode.publish(self.Int32(data=int(fsm)))
            time.sleep(0.05)

    def fermer(self):
        self._fin.set()
        self._fil.join(timeout=2)
        try:
            self.executeur.shutdown(timeout_sec=2.0)
            self.noeud.destroy_node()
            self.rclpy.try_shutdown(context=self.contexte)
        except Exception:      # noqa: BLE001
            pass


# ---------------------------------------------------------------- montage commun

def lieu_et_salles(lieu):
    from atelier import chemin_lieu
    from atelier.lieu import charger_salles
    dossier = chemin_lieu(lieu)
    return dossier, {s.id: s for s in charger_salles(dossier)}


def lancer_repetition(args, obs):
    """Répétition par l'Atelier, repérage, Nav2 actif, nœud recalage lancé, caméra de la tête (Gazebo, ou fabriquée
    avec E2E_CAMERA_TETE=fabriquee). Renvoie la caméra fabriquée (ou None)."""
    from critere_18_outils import reperer
    code, r = appel(args.api, 'POST', '/api/simulation/demarrer',
                    {'lieu': args.lieu, 'etage': 'rdc', 'mode': 'repetition'})
    verifier(code == 200, f'POST /api/simulation/demarrer (répétition) : {code} {r}')
    verifier(not [a for a in r['simulation']['avertissements'] if 'recalage' in a.lower()],
             f'avertissement du recalage au lancement : {r["simulation"]["avertissements"]}')
    obs.attendre(lambda: obs.verite() is not None, 120, 'pas de vérité terrain /g1_jumeau/odom')

    def repere():
        c, e = appel(args.api, 'GET', '/api/robot/etat')
        return c == 200 and e.get('reperage') is not None and not e['reperage'].get('perime')
    obs.attendre(repere, 120, 'le relais du repérage ne répond pas', pas=0.5)
    code, r, _ = reperer(args.api, {'lieu': args.lieu, 'etage': 'rdc'})
    verifier(code == 200 and r.get('repere'), f'POST /api/robot/reperer : {code} {r}')
    obs.attendre(obs.nav2_actif, 180, 'Nav2 n\'est pas actif', pas=0.5)
    _, e = appel(args.api, 'GET', '/api/recalage/etat')
    verifier(e.get('lance'), f'le nœud recalage n\'est pas lancé avec la navigation : {e}')
    obs.attendre(lambda: obs.recalage().get('etat') == 'repos', 60, 'le nœud recalage ne publie pas son état')
    ok(f'répétition lancée, robot repéré, Nav2 actif, nœud recalage lancé avec la navigation ({len(e["points"])} '
       'points à mire)')
    camera = None
    try:
        obs.attendre(lambda: obs.frequence_images() >= 5.0, 45, 'la caméra de la tête de Gazebo ne publie pas')
        ok(f'caméra de la tête de Gazebo : {obs.frequence_images():.1f} images/s')
    except Echec:
        if os.environ.get('E2E_CAMERA_TETE') != 'fabriquee':
            raise EnAttente('la caméra de la tête de Gazebo ne publie pas /camera_tete/image/compressed (agent Caméra '
                            'de la tête, section 14.5) ; E2E_CAMERA_TETE=fabriquee pour essayer avec une caméra '
                            'fabriquée par projection') from None
        dossier, _ = lieu_et_salles(args.lieu)
        camera = CameraFabriquee(obs, dossier)
        obs.attendre(lambda: obs.frequence_images() >= 5.0, 20, 'la caméra fabriquée ne publie pas')
        ok(f'caméra de la tête FABRIQUÉE par projection (E2E_CAMERA_TETE=fabriquee) : '
           f'{obs.frequence_images():.1f} images/s')
    return camera


def y_aller(args, obs, cible, retour=None):
    corps = {'cible': cible} if retour is None else {'cible': cible, 'retour': retour}
    t = time.monotonic()
    code, r = appel(args.api, 'POST', '/api/guide/aller', corps)
    verifier(code == 200, f'« Y aller » {cible} : {code} {r}')
    return t


def attendre_arrivee(obs, t, cible, delai=180):
    def arrive():
        for _, d in obs.messages('/guide/evenement', t):
            if d.get('code') in ('arrivee', 'retour_arrive') and d.get('salle') == cible:
                return d
        g = obs.guide()
        if g.get('etat') == 'echec':
            raise Echec(f'le trajet vers {cible} a échoué : {g.get("message")}')
        return None
    return obs.attendre(arrive, delai, f'pas d\'arrivée à {cible}')


def ecart_a(pose, cible):
    return math.hypot(pose[0] - cible[0], pose[1] - cible[1]), abs(math.degrees(angle(pose[2] - cible[2])))


def demande_reperage_apres(obs, t):
    for t_d, d in obs.messages('/reperage/demander', t):
        if str(d.get('id', '')).startswith('recalage-'):
            return t_d, d
    return None


# ---------------------------------------------------------------- critère 45

def petit_etat_firefox(api):
    """Le petit état du recalage dans la barre d'état (Firefox sans fenêtre, espace de travail en répétition)."""
    from atelier.tests import test_coque_communs as C
    from atelier.tests.test_serveur_navigateur import arreter_navigateur, demarrer_navigateur
    from atelier.tests.test_serveur_navigateur import GECKODRIVER
    if GECKODRIVER is None:
        raise EnAttente('geckodriver absent : le petit état de la barre d\'état n\'a pas pu être vu dans Firefox')
    gecko, nav = demarrer_navigateur()
    try:
        nav.taille(1366, 768)
        lieu = os.environ.get('E2E_LIEU_FIREFOX', 'essai')
        C.ouvrir_espace(nav, api, 'repetition', lieu=lieu)
        petit = '[data-role=zone-recalage] [data-role=recalage-etat]'
        texte = nav.attendre(f"const b = document.querySelector('{petit}'); return b && !b.hidden && "
                             "b.textContent.indexOf('Recalé') === 0 ? b.textContent : null", delai=20.0,
                             message='le petit état ne dit pas « Recalé »')
        erreurs = nav.js('return window.erreursAtelier')
        return texte, erreurs
    finally:
        arreter_navigateur(gecko, nav)


def critere_45(args):
    from atelier.lieu import mires as M
    dossier, salles = lieu_et_salles(args.lieu)
    obs = Observateur()
    camera = None
    try:
        camera = lancer_repetition(args, obs)
        # 1. la relocalisation décalée exprès
        obs.decaler(DECALAGE)
        obs.attendre(lambda: obs.tf() is not None and ecart_a(obs.tf(), obs.verite())[0] >= 0.3, 15,
                     'le décalage du faux repérage ne se voit pas sur TF map → base_link')
        faux_m = ecart_a(obs.tf(), obs.verite())[0]
        ok(f'relocalisation décalée : TF à {faux_m:.2f} m de la vérité')

        # 2. « Y aller » b204 : observation → correction → placement → fini
        b204 = salles['b204']
        t = y_aller(args, obs, 'b204')
        attendre_arrivee(obs, t, 'b204')
        t_arrivee = time.monotonic()
        fin = obs.attendre_fin_recalage(t, 120, 'le recalage de b204 ne finit pas', 'b204')
        t_fini = time.monotonic()
        verifier(fin.get('etat') == 'fini', f'recalage de b204 : {fin.get("etat")} ({fin.get("probleme")}, '
                                            f'{fin.get("message")})')
        etats = [d.get('etat') for _, d in obs.messages('/recalage/etat', t)]
        sequence = [e for i, e in enumerate(etats) if e != 'repos' and (i == 0 or etats[i - 1] != e)]
        for etat in ('observation', 'correction', 'placement', 'fini'):
            verifier(etat in sequence, f'état « {etat} » jamais vu ({sequence})')
        verifier(sequence.index('observation') < sequence.index('correction') < sequence.index('placement')
                 < sequence.index('fini'), f'ordre des états : {sequence}')
        verifier(fin['declencheur'] == 'arrivee' and fin['salle'] == 'b204' and fin['reperage_corrige'] is True,
                 f'état final : {fin}')
        duree = t_fini - t_arrivee
        verifier(duree < 90, f'recalage en {duree:.0f} s (moins de 90 s attendu)')
        demande = demande_reperage_apres(obs, t)
        verifier(demande is not None, 'aucune /reperage/demander du recalage')
        t_d, d = demande
        v = obs.verite_a(t_d)
        verifier(math.hypot(d['x'] - v[0], d['y'] - v[1]) < 0.1,
                 f'/reperage/demander à {math.hypot(d["x"] - v[0], d["y"] - v[1]):.2f} m de la vérité')
        time.sleep(1.0)
        verite, tf = obs.verite(), obs.tf()
        e_tf = ecart_a(tf, verite)
        verifier(e_tf[0] < 0.1 and e_tf[1] < 3.0, f'TF map → base_link à {e_tf[0]:.2f} m et {e_tf[1]:.1f}° de la '
                                                  'vérité après le recalage')
        cible = (b204.pose.x, b204.pose.y, b204.pose.theta)
        e_v = ecart_a(verite, cible)
        verifier(e_v[0] < TOLERANCE_M and e_v[1] < 5.0, f'robot à {e_v[0]:.2f} m et {e_v[1]:.1f}° de b204')
        verifier(abs(fin['precision']['m'] - e_v[0]) < 0.05,
                 f'précision annoncée {fin["precision"]} pour une vraie de {e_v[0]:.3f} m')
        ok(f'b204 : {" → ".join(sequence)} en {duree:.1f} s ; écart avant {fin["ecart"]}, /reperage/demander à '
           f'{math.hypot(d["x"] - v[0], d["y"] - v[1]) * 100:.1f} cm de la vérité ; TF à {e_tf[0] * 100:.1f} cm et '
           f'{e_tf[1]:.1f}° ; robot à {e_v[0] * 100:.1f} cm et {e_v[1]:.1f}° de b204 ; précision annoncée '
           f'{fin["precision"]["m"] * 100:.1f} cm en {fin["pas"]} pas')

        # 3. le retour automatique part après le recalage ; recalage au retour (déclencheur retour)
        def retour_parti():
            for t_g, g in obs.messages('/guide/etat', t_arrivee):
                if g.get('etat') == 'retour':
                    return t_g
            return None
        t_retour = obs.attendre(retour_parti, 60, 'le retour automatique ne part pas')
        verifier(t_retour >= t_fini - 0.3, f'retour parti {t_fini - t_retour:.1f} s AVANT la fin du recalage')
        attendre_arrivee(obs, t_retour, 'accueil')
        fin_retour = obs.attendre_fin_recalage(t_retour, 120, 'pas de recalage au retour à l\'accueil', 'accueil')
        verifier(fin_retour.get('etat') == 'fini' and fin_retour.get('declencheur') == 'retour'
                 and fin_retour.get('salle') == 'accueil', f'recalage au retour : {fin_retour}')
        accueil = salles['accueil']
        e_a = ecart_a(obs.verite(), (accueil.pose.x, accueil.pose.y, accueil.pose.theta))
        verifier(e_a[0] < TOLERANCE_M and e_a[1] < 5.0, f'robot à {e_a[0]:.2f} m de l\'accueil après le recalage')
        ok(f'retour automatique parti {t_retour - t_fini:.1f} s après la fin du recalage (jamais pendant) ; '
           'au retour : '
           f'recalé (déclencheur retour) à {e_a[0] * 100:.1f} cm de l\'accueil')

        # 4. « Y aller » cdi : arrêt sur la mire, fin à l'aveugle
        cdi = salles['cdi']
        mire = M.mire_complete(cdi.mire)
        t = y_aller(args, obs, 'cdi', retour=False)
        attendre_arrivee(obs, t, 'cdi')
        fin = obs.attendre_fin_recalage(t, 120, 'le recalage du cdi ne finit pas', 'cdi')
        verifier(fin.get('etat') == 'fini', f'recalage du cdi : {fin}')
        time.sleep(1.0)
        centre = (mire['pose']['x'], mire['pose']['y'], mire['pose']['theta'])
        e_c = ecart_a(obs.verite(), centre)
        verifier(e_c[0] < TOLERANCE_M, f'robot à {e_c[0]:.2f} m du centre de la mire du cdi')
        verifier(e_c[1] < 5.0, f'robot tourné à {e_c[1]:.1f}° de la flèche de la mire')
        verifier(fin['aveugle_m'] >= 0.7, f'aveugle_m {fin["aveugle_m"]} (0,7 au moins attendu)')
        ok(f'cdi (arrêt sur la mire) : robot à {e_c[0] * 100:.1f} cm du centre, {e_c[1]:.1f}° de la flèche, '
           f'{fin["aveugle_m"]:.2f} m à l\'aveugle, {fin["pas"]} pas')

        # 5. « Recaler maintenant » à l'accueil (le robot y retourne d'abord)
        t = y_aller(args, obs, 'accueil', retour=False)
        attendre_arrivee(obs, t, 'accueil')
        obs.attendre_fin_recalage(t, 120, 'pas de recalage en arrivant à l\'accueil', 'accueil')
        t = time.monotonic()
        code, r = appel(args.api, 'POST', '/api/recalage/recaler', {'salle': 'accueil'})
        verifier(code == 200 and r.get('envoye'), f'« Recaler maintenant » : {code} {r}')
        fin = obs.attendre_fin_recalage(t, 90, '« Recaler maintenant » ne finit pas', 'accueil')
        verifier(fin.get('etat') == 'fini' and fin.get('declencheur') == 'manuel', f'« Recaler maintenant » : {fin}')
        demandes = [x for _, x in obs.messages('/recalage/demande', t)]
        verifier(demandes and demandes[-1].get('source') == 'atelier', f'/recalage/demande : {demandes}')
        ok(f'« Recaler maintenant » (accueil) : {fin["message"]}')

        # 5 bis (corrections après revue, le défaut bloquant). La mire de b204 est écrite dans salles.yaml avec une
        # orientation fausse de 29,3° (la feuille a tourné, ou la valeur a été mal saisie ; la feuille de Gazebo n'a
        # pas bougé). Avant : la correction du repérage demandée par le recalage échouait, le robot n'était plus
        # repéré et restait à b204. Maintenant : refuse (ecart_enorme), aucune correction demandée, le robot reste
        # repéré, le retour automatique part quand même et le robot rentre à l'accueil (décisions D1 et D2).
        from atelier.tests.test_recalage_communs import poser_mires
        juste = dict(b204.mire)
        fausse = dict(juste, pose=dict(juste['pose'], theta=round(juste['pose']['theta'] + math.radians(29.3), 4)))
        poser_mires(dossier, {'b204': fausse})
        try:
            time.sleep(6.0)                          # le nœud recalage relit salles.yaml (toutes les 2 s)
            t = y_aller(args, obs, 'b204')
            attendre_arrivee(obs, t, 'b204')
            t_arrivee = time.monotonic()
            fin = obs.attendre_fin_recalage(t, 120, 'mire faussée : le recalage de b204 ne finit pas', 'b204')
            verifier(fin.get('etat') == 'refuse' and fin.get('probleme') == 'ecart_enorme', f'mire faussée : {fin}')
            verifier('continue' in fin.get('message', ''), f'mire faussée : message {fin.get("message")}')
            verifier(demande_reperage_apres(obs, t) is None,
                     'mire faussée : une correction du repérage a été demandée quand même')
            t_retour = obs.attendre(retour_parti, 60, 'mire faussée : le retour automatique ne part pas (le robot '
                                                      'reste à b204)')
            reperage = obs.dernier('/reperage/etat') or {}
            verifier(reperage.get('etat') == 'repere', f'mire faussée : le robot n\'est plus repéré : {reperage}')
            verifier(obs.tf() is not None and ecart_a(obs.tf(), obs.verite())[0] < 0.1,
                     f'mire faussée : TF map → base_link {obs.tf()} loin de la vérité {obs.verite()}')
            attendre_arrivee(obs, t_retour, 'accueil')
            fin_retour = obs.attendre_fin_recalage(t_retour, 120, 'mire faussée : pas de recalage au retour à '
                                                                  'l\'accueil', 'accueil')
            verifier(fin_retour.get('etat') == 'fini', f'mire faussée : recalage au retour : {fin_retour}')
            e_a = ecart_a(obs.verite(), (accueil.pose.x, accueil.pose.y, accueil.pose.theta))
            verifier(e_a[0] < TOLERANCE_M, f'mire faussée : robot à {e_a[0]:.2f} m de l\'accueil au retour')
        finally:
            poser_mires(dossier, {'b204': juste})
        ok(f'mire de b204 faussée de 29,3° dans salles.yaml : refuse (ecart_enorme, écart {fin["ecart"]}), aucune '
           f'correction du repérage demandée, robot toujours repéré ; le retour automatique part '
           f'{t_retour - t_arrivee:.1f} s après l\'arrivée et le robot rentre à {e_a[0] * 100:.1f} cm de l\'accueil')

        # 6. /recalage/etat conforme tout du long ; le petit état de la barre d'état
        n = len(obs.messages('/recalage/etat'))
        verifier(not obs.non_conformes, f'/recalage/etat non conformes : {obs.non_conformes[:3]}')
        try:
            texte, erreurs = petit_etat_firefox(args.api)
            verifier(not erreurs, f'erreurs dans la page : {erreurs}')
            ok(f'{n} /recalage/etat conformes ; Firefox : le petit état dit « {texte} »')
        except ImportError as e:
            raise EnAttente(f'Firefox sans fenêtre indisponible ({e})') from None
        cinq_cents = [x for x in CODES_HTTP if x[2] >= 500]
        verifier(not cinq_cents, f'erreurs 500 : {cinq_cents}')
        appel(args.api, 'POST', '/api/simulation/arreter', {})
        return 0
    finally:
        if camera is not None:
            camera.fermer()
        obs.fermer()


# ---------------------------------------------------------------- critère 46

def lancer_recalage_en_placement(args, obs, cible='b204', retour=False):
    """Décalage du repérage, « Y aller » sans retour (retour=None : la visite, avec le retour automatique du lieu),
    puis attend un petit pas du recalage (placement)."""
    obs.decaler(DECALAGE)
    time.sleep(1.0)
    t = y_aller(args, obs, cible, retour=retour)
    attendre_arrivee(obs, t, cible)

    t_arrivee = time.monotonic()

    def en_pas():
        r = obs.recalage()
        fins = [d for t_e, d in obs.messages('/recalage/etat', t_arrivee) if d.get('etat') in ETATS_FIN
                and d.get('salle') == cible and d.get('depuis_s', 9) < 5]
        if fins and r.get('etat') in ETATS_FIN:
            raise Echec(f'le recalage a fini avant un petit pas : {fins[-1]}')
        # pendant le placement, seul le recalage fait bouger le robot (le guide est arrivé)
        return r.get('etat') == 'placement' and obs.vitesse(0.3) > 0.04
    obs.attendre(en_pas, 120, 'pas de petit pas du recalage', pas=0.05)
    return t


def sans_reprise(obs, t_libre, quoi):
    """Après la levée : 15 s sans mouvement (vérité à moins de 5 cm), aucun 7105 non nul, aucun nouveau recalage."""
    compteur = obs.cmd_vel()['non_nuls']
    fin = t_libre + SANS_REPRISE_S
    while time.monotonic() < fin:
        verifier(obs.deplacement(t_libre) < IMMOBILE_M,
                 f'{quoi} : LE ROBOT REPART SEUL ({obs.deplacement(t_libre):.2f} m)')
        verifier(obs.recalage().get('etat') not in ('observation', 'correction', 'placement', 'verification'),
                 f'{quoi} : un recalage repart seul ({obs.recalage().get("etat")})')
        time.sleep(0.2)
    non_nuls = obs.ordres_non_nuls(t_libre)
    verifier(not non_nuls, f'{quoi} : {len(non_nuls)} ordres de marche non nuls après la levée')
    verifier(obs.cmd_vel()['non_nuls'] == compteur, f'{quoi} : le recalage a publié des vitesses après la levée')
    return obs.deplacement(t_libre)


def annulation(args, obs, quoi, agir, lever, problemes, delai=1.0):
    """Un recalage en placement ; agir() l'annule (en moins de delai s), le robot s'arrête ; lever() : rien ne
    repart."""
    t_debut = lancer_recalage_en_placement(args, obs)
    t = time.monotonic()
    agir()
    r = obs.attendre(lambda: obs.recalage() if obs.recalage().get('etat') == 'annule' else None, delai + 1.0,
                     f'{quoi} : le recalage n\'est pas annulé', pas=0.02)
    duree = time.monotonic() - t
    verifier(r.get('probleme') in problemes, f'{quoi} : problème « {r.get("probleme")} » ({"/".join(problemes)} '
                                             'attendu)')
    obs.attendre(lambda: obs.vitesse(0.3) < 0.02, delai + 1.0, f'{quoi} : le robot ne s\'arrête pas', pas=0.02)
    arret = time.monotonic() - t
    verifier(duree < delai, f'{quoi} : annulé en {duree:.2f} s (moins de {delai:g} s attendu)')
    verifier(arret < delai + 0.3, f'{quoi} : robot arrêté en {arret:.2f} s')
    time.sleep(1.5)
    t_libre = time.monotonic()
    lever()
    bouge = sans_reprise(obs, t_libre, quoi)
    ok(f'{quoi} pendant le placement : annule ({r["probleme"]}) en {duree:.2f} s, robot arrêté en {arret:.2f} s ; '
       f'après la levée : {bouge * 100:.1f} cm en 15 s, aucun ordre de marche, aucun nouveau recalage')
    obs.decaler({})
    time.sleep(0.5)
    return t_debut


def critere_46(args):
    from critere_20_outils import Relances
    dossier, salles = lieu_et_salles(args.lieu)
    obs = Observateur()
    relances = Relances(Path(args.journaux))
    camera = None
    try:
        camera = lancer_repetition(args, obs)

        # A. ARRÊT pendant le placement, puis « Débloquer »
        annulation(args, obs, 'ARRÊT',
                   lambda: verifier(appel(args.api, 'POST', '/api/arret', {'mode': 'repetition'})[0] == 200, 'ARRÊT'),
                   lambda: verifier(appel(args.api, 'POST', '/api/arret/debloquer', {})[0] == 200, 'Débloquer'),
                   ('arret', 'verrou'))
        # B. « Bloquer », puis « Débloquer »
        annulation(args, obs, '« Bloquer »',
                   lambda: verifier(appel(args.api, 'POST', '/api/robot/arret', {'verrou': True})[0] == 200, 'Bloquer'),
                   lambda: verifier(appel(args.api, 'POST', '/api/robot/arret', {'verrou': False})[0] == 200,
                                    'Débloquer'),
                   ('verrou', 'arret'))
        # C. faux G1 assis, puis remis en marche
        # (le pont lit le mode du robot une fois par seconde : 3 s au plus)
        annulation(args, obs, 'faux G1 assis', lambda: obs.mode_g1(3), lambda: obs.mode_g1(501), ('pas_en_marche',),
                   delai=3.0)
        # D. le pilotage prend la main, puis la rend
        annulation(args, obs, 'pilotage', lambda: obs.maitre('pilotage'), lambda: obs.maitre('guide'), ('pilotage',),
                   delai=2.0)

        # E. un « Y aller » pendant un recalage : annule (guide), plus aucune vitesse du recalage, le trajet part
        lancer_recalage_en_placement(args, obs)
        t = y_aller(args, obs, 'accueil', retour=False)
        obs.attendre(lambda: obs.recalage().get('etat') == 'annule', 1.5, '« Y aller » : le recalage n\'est pas annulé',
                     pas=0.02)
        t_annule, r = next((t_e, d) for t_e, d in obs.messages('/recalage/etat', t) if d.get('etat') == 'annule')
        t_aller = next((t_a for t_a, _ in obs.messages('/guide/aller', t)), t)
        verifier(r.get('probleme') == 'guide', f'« Y aller » : problème {r.get("probleme")} (guide attendu)')
        verifier(t_annule - t_aller < 0.5, f'« Y aller » : annulé {t_annule - t_aller:.2f} s après la demande')
        # le compteur de l'état d'annulation comprend déjà la vitesse nulle (envoyée avant l'état) : il ne bouge plus
        a_l_annulation = r['cmd_vel']
        time.sleep(1.0)
        verifier(obs.cmd_vel() == dict(obs.cmd_vel(), publies=a_l_annulation['publies'],
                                       non_nuls=a_l_annulation['non_nuls']),
                 f'le recalage publie encore après l\'annulation : {a_l_annulation} → {obs.cmd_vel()}')
        attendre_arrivee(obs, t, 'accueil')
        fin_cmd = obs.cmd_vel()
        verifier((fin_cmd['publies'], fin_cmd['non_nuls']) == (a_l_annulation['publies'], a_l_annulation['non_nuls']),
                 f'le recalage a publié des vitesses pendant le trajet : {a_l_annulation} → {fin_cmd}')
        ok(f'« Y aller » pendant un recalage : annule (guide) {t_annule - t_aller:.2f} s après la demande ; plus aucun '
           '/cmd_vel du recalage ensuite (compteur du nœud), le trajet arrive à l\'accueil')
        obs.attendre_fin_recalage(t, 120, 'le recalage à l\'accueil ne finit pas', 'accueil')
        obs.decaler({})

        # E bis (corrections après revue). « Annuler » pendant le placement d'une visite : ce n'est pas un ARRÊT ;
        # le recalage est annulé (demande), sa phrase dit que la visite continue, il ne publie plus rien, et le
        # retour automatique à l'accueil part quand même (décision D2)
        lancer_recalage_en_placement(args, obs, retour=None)
        t = time.monotonic()
        code, r = appel(args.api, 'POST', '/api/recalage/annuler', {})
        verifier(code == 200 and r.get('envoye'), f'« Annuler » : {code} {r}')
        verifier('est arrêté' not in r.get('detail', ''), f'« Annuler » : la réponse dit encore « arrêté » : {r}')
        fin = obs.attendre(lambda: obs.recalage() if obs.recalage().get('etat') == 'annule' else None, 2.0,
                           '« Annuler » : le recalage n\'est pas annulé', pas=0.02)
        verifier(fin.get('probleme') == 'demande', f'« Annuler » : problème {fin.get("probleme")} (demande attendu)')
        verifier('repartira pas' not in fin.get('message', '') and 'continue' in fin.get('message', ''),
                 f'« Annuler » : la phrase ne dit pas que la visite continue : {fin.get("message")}')
        compteur = fin['cmd_vel']['non_nuls']
        obs.attendre(lambda: obs.guide().get('etat') == 'retour', 30,
                     '« Annuler » : le retour automatique à l\'accueil ne part pas')
        duree_retour = time.monotonic() - t
        verifier(obs.cmd_vel()['non_nuls'] == compteur, '« Annuler » : le recalage a encore publié des vitesses')
        attendre_arrivee(obs, t, 'accueil')
        obs.attendre_fin_recalage(t, 120, 'le recalage à l\'accueil ne finit pas', 'accueil')
        obs.decaler({})
        ok(f'« Annuler » pendant le placement : annule (demande), « {fin["message"]} » ; le retour automatique part '
           f'{duree_retour:.1f} s après, le robot rentre à l\'accueil')

        # E ter (corrections après revue). Quelqu'un tout près du robot pendant un recalage : les petits pas passent
        # par la surveillance des obstacles de la navigation (/cmd_vel_smoothed), qui les retient. Le robot arrive à
        # b204 et s'y recale ; il recule de 0,3 m (flèches de la répétition) ; une colonne est posée à sa gauche,
        # dans le cercle d'arrêt (hors de l'image de la caméra de la tête : la mire reste vue) ; « Recaler
        # maintenant » : le nœud publie ses pas, aucun n'arrive au faux G1, le robot ne bouge pas, fin « obstacle »
        # (la visite continue). Colonne retirée : le même « Recaler maintenant » remet le robot à sa place.
        t = y_aller(args, obs, 'b204', retour=False)
        attendre_arrivee(obs, t, 'b204')
        obs.attendre_fin_recalage(t, 120, 'obstacle : le recalage de l\'arrivée à b204 ne finit pas', 'b204')
        fin_recul = time.monotonic() + 1.6
        while time.monotonic() < fin_recul:
            appel(args.api, 'POST', '/api/simulation/teleop', {'vx': -0.2, 'vy': 0.0, 'wz': 0.0})
            time.sleep(0.2)
        appel(args.api, 'POST', '/api/simulation/teleop', {'vx': 0.0, 'vy': 0.0, 'wz': 0.0})
        time.sleep(2.5)
        place = salles['b204'].pose
        place = (place.x, place.y, place.theta)
        x, y, cap = obs.verite()
        recul = ecart_a((x, y, cap), place)[0]
        verifier(recul > 0.15, f'obstacle : le robot n\'a reculé que de {recul:.2f} m, il n\'aurait aucun pas à faire')
        reussi, sortie = poser_obstacle_gazebo(x - OBSTACLE_DISTANCE_M * math.sin(cap),
                                               y + OBSTACLE_DISTANCE_M * math.cos(cap))
        verifier(reussi, f'obstacle : la colonne n\'a pas pu être posée dans Gazebo : {sortie}')
        try:
            time.sleep(4.0)                  # le lidar la voit, la surveillance des obstacles la compte
            t = time.monotonic()
            avant = obs.cmd_vel()['non_nuls']
            code, r = appel(args.api, 'POST', '/api/recalage/recaler', {'salle': 'b204'})
            verifier(code == 200, f'obstacle : « Recaler maintenant » : {code} {r}')
            fin = obs.attendre_fin_recalage(t, 120, 'obstacle : le recalage ne finit pas', 'b204')
            verifier(fin.get('etat') == 'echec' and fin.get('probleme') == 'obstacle', f'obstacle : {fin}')
            verifier('continue' in fin.get('message', '') and 'repartira pas' not in fin.get('message', ''),
                     f'obstacle : la phrase ne dit pas que la visite continue : {fin.get("message")}')
            time.sleep(1.0)
            essais = obs.cmd_vel()['non_nuls'] - avant
            verifier(essais > 0, 'obstacle : le recalage n\'a publié aucun petit pas (rien n\'est prouvé)')
            arrives = obs.ordres_non_nuls(t)
            verifier(not arrives, f'obstacle : {len(arrives)} ordres de marche non nuls sont arrivés au faux G1')
            bouge = obs.deplacement(t)
            verifier(bouge < IMMOBILE_M, f'obstacle : le robot a bougé de {bouge:.2f} m')
        finally:
            reussi, sortie = retirer_modele_gazebo(OBSTACLE)
        verifier(reussi, f'obstacle : la colonne n\'a pas pu être retirée de Gazebo : {sortie}')
        time.sleep(4.0)
        t = time.monotonic()
        code, r = appel(args.api, 'POST', '/api/recalage/recaler', {'salle': 'b204'})
        verifier(code == 200, f'obstacle retiré : « Recaler maintenant » : {code} {r}')
        libre = obs.attendre_fin_recalage(t, 120, 'obstacle retiré : le recalage ne finit pas', 'b204')
        verifier(libre.get('etat') == 'fini', f'obstacle retiré : {libre}')
        time.sleep(1.0)
        reste = ecart_a(obs.verite(), place)[0]
        verifier(reste < TOLERANCE_M, f'obstacle retiré : le robot est à {reste:.2f} m de b204')
        ok(f'colonne à {OBSTACLE_DISTANCE_M:g} m du robot (reculé de {recul:.2f} m) : echec (obstacle), '
           f'« {fin["message"]} » ; {essais} vitesses non nulles publiées par le recalage, aucun ordre de marche '
           f'au faux G1, robot déplacé de {bouge * 100:.1f} cm ; colonne retirée : recalé à {reste * 100:.0f} cm')
        t = y_aller(args, obs, 'accueil', retour=False)
        attendre_arrivee(obs, t, 'accueil')
        obs.attendre_fin_recalage(t, 120, 'le recalage à l\'accueil ne finit pas', 'accueil')
        obs.decaler({})

        # F. mire absente : retirée du monde, « Y aller » b204 : echec, aucun ordre de marche après l'arrivée
        numero = int(salles['b204'].mire['numero'])
        if camera is not None:
            camera.retirer(numero)
            comment = 'caméra fabriquée'
        else:
            reussi, sortie = retirer_mire_gazebo(numero)
            verifier(reussi, f'la mire n° {numero} n\'a pas pu être retirée de Gazebo : {sortie}')
            comment = 'service /world/rdc/remove'
        t = y_aller(args, obs, 'b204', retour=False)
        attendre_arrivee(obs, t, 'b204')
        t_arrivee = time.monotonic()
        fin = obs.attendre_fin_recalage(t, 60, 'mire absente : le recalage ne finit pas', 'b204')
        verifier(fin.get('etat') == 'echec' and fin.get('probleme') == 'mire_absente', f'mire absente : {fin}')
        verifier('pas vue' in fin.get('message', ''), f'mire absente : message {fin.get("message")}')
        time.sleep(2.0)
        verifier(not obs.ordres_non_nuls(t_arrivee + 0.5), 'mire absente : ordres de marche non nuls après l\'arrivée')
        ok(f'mire absente ({comment}) : echec (mire_absente), « {fin["message"]} », aucun ordre de marche')

        # G. écart énorme : à l'accueil, relocalisation décalée de 1,2 m (plus que le plafond de 0,9 m, moins que
        # les 1,5 m au-delà desquels « Recaler maintenant » est refusé « loin »), « Recaler maintenant »
        t = y_aller(args, obs, 'accueil', retour=False)
        attendre_arrivee(obs, t, 'accueil')
        obs.attendre_fin_recalage(t, 120, 'le recalage de l\'accueil ne finit pas', 'accueil')
        obs.decaler({'x': 1.2, 'y': 0.0, 'theta': 0.0})
        obs.attendre(lambda: obs.tf() is not None and ecart_a(obs.tf(), obs.verite())[0] > 1.05, 15,
                     'le décalage de 1,2 m ne se voit pas')
        time.sleep(1.0)
        t = time.monotonic()
        code, r = appel(args.api, 'POST', '/api/recalage/recaler', {'salle': 'accueil'})
        verifier(code == 200, f'« Recaler maintenant » : {code} {r}')
        fin = obs.attendre_fin_recalage(t, 60, 'écart énorme : pas de fin', 'accueil')
        verifier(fin.get('etat') == 'refuse' and fin.get('probleme') == 'ecart_enorme', f'écart énorme : {fin}')
        verifier(demande_reperage_apres(obs, t) is None, 'écart énorme : /reperage/demander envoyée quand même')
        verifier(not obs.ordres_non_nuls(t), 'écart énorme : ordres de marche non nuls')
        ok(f'écart énorme (1,2 m) : refuse (ecart_enorme, écart {fin["ecart"]}), aucune demande de repérage, aucun '
           'ordre de marche')
        obs.decaler({})
        obs.attendre(lambda: ecart_a(obs.tf(), obs.verite())[0] < 0.1, 15, 'le décalage ne s\'efface pas')

        # H. trop près d'une mire murale (infirmerie à 0,5 m du mur) : le pas vers le mur est refusé
        if 'infirmerie' in salles and salles['infirmerie'].mire:
            t = y_aller(args, obs, 'infirmerie', retour=False)
            attendre_arrivee(obs, t, 'infirmerie')
            obs.attendre_fin_recalage(t, 120, 'le recalage de l\'infirmerie ne finit pas',
                                      'infirmerie')
            # le robot recule de 0,3 m (flèches de la répétition), puis « Recaler maintenant »
            fin_recul = time.monotonic() + 1.6
            while time.monotonic() < fin_recul:
                appel(args.api, 'POST', '/api/simulation/teleop', {'vx': -0.2, 'vy': 0.0, 'wz': 0.0})
                time.sleep(0.2)
            appel(args.api, 'POST', '/api/simulation/teleop', {'vx': 0.0, 'vy': 0.0, 'wz': 0.0})
            time.sleep(2.5)
            t = time.monotonic()
            code, r = appel(args.api, 'POST', '/api/recalage/recaler', {'salle': 'infirmerie'})
            verifier(code == 200, f'« Recaler maintenant » (infirmerie) : {code} {r}')
            fin = obs.attendre_fin_recalage(t, 90, 'mire murale : pas de fin', 'infirmerie')
            verifier(fin.get('etat') == 'echec' and fin.get('probleme') == 'trop_pres', f'mire murale : {fin}')
            with obs.verrou:
                plus_pres = min(MUR_INFIRMERIE_Y - v[2] for v in obs.verites if v[0] >= t)
            verifier(plus_pres >= 0.45, f'le robot est allé à {plus_pres:.2f} m de la mire murale')
            ok(f'mire murale d\'un point à 0,5 m du mur : echec (trop_pres) ; jamais à moins de {plus_pres:.2f} m du '
               'mur')
        else:
            raise Echec('la copie n\'a pas la mire murale de l\'infirmerie (preparer --murale)')

        verifier(not obs.non_conformes, f'/recalage/etat non conformes : {obs.non_conformes[:3]}')
        cinq_cents = [x for x in CODES_HTTP if x[2] >= 500]
        verifier(not cinq_cents, f'erreurs 500 : {cinq_cents}')
        ok(f'{len(obs.messages("/recalage/etat"))} /recalage/etat conformes ; jamais d\'erreur 500')
        appel(args.api, 'POST', '/api/simulation/arreter', {})
        return 0
    finally:
        relances.arreter()
        if camera is not None:
            camera.fermer()
        obs.fermer()


def main(argv=None):
    p = argparse.ArgumentParser(prog='outils_recalage_e2e.py', description=__doc__.split('\n')[0])
    sous = p.add_subparsers(dest='commande', required=True)
    s = sous.add_parser('preparer')
    s.add_argument('--lieu', required=True)
    s.add_argument('--murale', action='store_true')
    for nom in ('critere-45', 'critere-46'):
        s = sous.add_parser(nom)
        s.add_argument('--api', required=True)
        s.add_argument('--lieu', required=True)
        s.add_argument('--journaux', default='.')
    args = p.parse_args(argv)
    try:
        if args.commande == 'preparer':
            return preparer(args)
        if args.commande == 'critere-45':
            return critere_45(args)
        return critere_46(args)
    except EnAttente as e:
        dire(f'EN ATTENTE : {e}')
        return EN_ATTENTE
    except Echec as e:
        dire(f'ÉCHEC : {e}')
        return 1


if __name__ == '__main__':
    sys.exit(main())
