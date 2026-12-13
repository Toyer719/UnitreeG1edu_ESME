"""Mires ArUco des points (vague 7, section 14 du plan) : module de contrat.

Une mire est un seul grand marqueur ArUco (dictionnaire DICT_4X4_50), imprimé sur une feuille A4 et posé
à côté d'un point (une salle de salles.yaml, l'accueil compris) : au sol, ou collé au mur. Le robot la
regarde avec la caméra de sa tête pour se recaler en arrivant (atelier.lieu.recalage, section 14.4).

Le champ facultatif « mire » d'une salle (schéma salles) :

    mire:
      numero: 3                 # 0 à 49, sauf 13 à 18 (la mire « origine » de g1-mire) ; unique dans le lieu
      cote_mm: 150              # côté du carré noir imprimé, MESURÉ sur la feuille (défaut 150)
      montage: sol              # sol | mur
      pose: {x: 21.0, y: 13.8, theta: 1.5708}
      hauteur_m: 0.40           # mur seulement : hauteur du centre du carré au-dessus du sol (défaut 0,40)
      arret: libre              # libre (défaut) | lie
      distance_m: 0.8           # arrêt lié : distance d'arrêt le long de l'axe de la mire (défaut 0,8)
      sens: face                # arrêt lié : face (défaut, robot tourné vers la mire) | dos

pose : le centre du carré noir dans le repère map de l'étage de la salle (au sol pour une mire murale : le
pied du mur sous la mire) ; theta (rad, comme partout) :
  - sol : le sens de la flèche imprimée, c'est-à-dire le haut de la feuille ; le robot qui regarde la mire
    regarde dans ce sens (comme « g1-mire --sol ») ;
  - mur : la normale qui sort du mur, vers la salle ; le robot qui regarde la mire regarde dans le sens
    opposé (theta + π).

Arrêt « libre » : le point garde sa propre pose ; la mire sert de repère (le recalage corrige la position,
puis amène le robot à la pose du point). Arrêt « lié » : la pose du point est DÉDUITE de la mire :
  pose_arret_liee(mire)   où le robot finit : à distance_m de la mire sur son axe, côté robot (sol :
                          derrière le centre, en amont de la flèche ; mur : devant le mur) ; tourné vers la
                          mire (face) ou dos à elle (dos). Au sol, 0 m = le robot se pose SUR la mire.
  pose_arrivee_liee(mire) où la navigation l'amène (la pose écrite dans salles.yaml et le nœud de même id) :
                          la même, sauf quand la caméra ne verrait pas la mire de là (au sol à moins de
                          DISTANCE_VUE_MIN_SOL_M, ou « dos ») : à DISTANCE_OBSERVATION_M, tourné vers la mire ;
                          le recalage finit alors le trajet à l'aveugle, avec l'odométrie.
  pose_cible(salle)       la pose finale du recalage : pose_arret_liee pour un arrêt lié, la pose du point sinon.

Le repère de la mire (celui des coins donnés à solvePnP, comme outils/mire.py) : origine au centre du carré
noir, X vers la droite de la feuille, Y vers le bas de la feuille, Z dans la feuille ; coins dans l'ordre
d'OpenCV (haut-gauche, haut-droite, bas-droite, bas-gauche du marqueur imprimé droit, haut de la feuille en
haut). transformation_mire(mire) le place dans la carte. La caméra de la tête : CAMERA_TETE_DEFAUT, réglable
dans lieu.yaml (robot.camera_tete, section 14.5) ; camera_tete(lieu) complète par les défauts.

Rien ici n'importe OpenCV : le motif des 50 marqueurs est recopié dans BITS_DICT_4X4_50 (comparé à OpenCV
par atelier/tests/test_contrats_vague7.py) ; numpy suffit (Python du système et conteneur du Jetson compris).
"""
import copy
import math
import numbers

import numpy as np

# ---------------------------------------------------------------- le marqueur

DICTIONNAIRE = "DICT_4X4_50"
NUMERO_MIN = 0
NUMERO_MAX = 49
NUMEROS_RESERVES = tuple(range(13, 19))      # mire « origine » de ~/aruco (g1-mire : 17 15 13 / 18 16 14)
NUMEROS_PERMIS = tuple(n for n in range(NUMERO_MIN, NUMERO_MAX + 1) if n not in NUMEROS_RESERVES)   # 44
CELLULES = 6                                 # 4 × 4 bits et un bord noir d'une cellule tout autour
# Motif de chaque marqueur : 16 bits, ligne par ligne depuis le haut, bit de poids fort en haut à gauche ;
# 1 = cellule blanche (cv2.aruco.generateImageMarker(DICT_4X4_50, n, 6), sans le bord)
BITS_DICT_4X4_50 = (
    46386, 3994, 13101, 39238, 21662, 31181, 40494, 50418, 65242, 53078, 63889, 4519, 3767, 10767, 9393,
    9790, 18021, 26112, 27742, 30383, 34443, 45099, 52437, 56706, 65095, 38001, 44260, 42324, 8483, 13423,
    17429, 22450, 40655, 61643, 2222, 2345, 6261, 1279, 3574, 7258, 5912, 10792, 12940, 14514, 9448, 12011,
    11583, 19300, 20526, 20499)

# ---------------------------------------------------------------- le format (schéma salles, champ mire)

COTE_DEFAUT_MM = 150.0
COTE_MIN_MM = 50.0
COTE_MAX_MM = 180.0                          # une page A4 en portrait, avec ses marges
MONTAGES = ("sol", "mur")
ARRETS = ("libre", "lie")
SENS_ARRET = ("face", "dos")
HAUTEUR_MUR_DEFAUT_M = 0.40                  # la caméra de la tête regarde vers le bas : mires murales basses
HAUTEUR_MUR_MIN_M = 0.10
HAUTEUR_MUR_MAX_M = 1.50
DISTANCE_DEVANT_POINT_M = 0.8                # mire neuve : au sol, à 0,8 m devant le point, dans le sens de sa flèche
DISTANCE_ARRET_DEFAUT_M = 0.8
DISTANCE_ARRET_MAX_M = 3.0
DISTANCE_MUR_MIN_M = 0.6                     # arrêt lié à une mire murale : jamais plus près (pas dans le mur)
DISTANCE_MIRE_MIN_M = 0.45                   # le recalage ne s'approche jamais plus d'une mire murale
DISTANCE_VUE_MIN_SOL_M = 0.6                 # plus près d'une mire au sol, la caméra ne la voit plus entière
DISTANCE_OBSERVATION_M = 0.8                 # d'où le robot regarde la mire avant de finir à l'aveugle
TOLERANCE_POSE_LIEE_M = 0.01                 # pose du point / pose d'arrivée liée : au-delà, verifier_lieu le dit
TOLERANCE_POSE_LIEE_RAD = 0.01
PREFIXE_MODELE = "mire_"                     # modèle Gazebo d'une mire : mire_<numero> (ids du monde réservés)
MIRE_DEFAUT = {"cote_mm": COTE_DEFAUT_MM, "montage": "sol", "hauteur_m": HAUTEUR_MUR_DEFAUT_M, "arret": "libre",
               "distance_m": DISTANCE_ARRET_DEFAUT_M, "sens": "face"}

# ---------------------------------------------------------------- la caméra de la tête (lieu.yaml, robot.camera_tete)

# RealSense D435i du Jetson, lue par la capture du conteneur (section 14.5) : 640 × 480 à 10 Hz ; position
# approchée d'après l'image du 19/11 (elle regarde nettement vers le bas), à mesurer au mètre ruban. z :
# hauteur au-dessus du sol sous le robot ; tangage positif = vers le bas (convention de ROS, comme camera.yaml).
CAMERA_TETE_DEFAUT = {
    "position": {"x": 0.06, "y": 0.0, "z": 1.20, "roulis": 0.0, "tangage": round(math.radians(50.0), 4),
                 "lacet": 0.0},
    "champ_horizontal_deg": 55.0,
    "largeur": 640,
    "hauteur": 480,
}
COTE_PX_MIN = 16.0                           # en dessous, la mire est trop petite dans l'image
MARGE_IMAGE_PX = 4.0                         # un coin plus près du bord de l'image : la mire n'est pas vue entière
# Repère optique (x à droite, y vers le bas, z devant) exprimé dans le repère de la caméra de ROS
# (x devant, y à gauche, z en haut) : la même matrice que outils/mire.py
R_CORPS_OPTIQUE = np.array([[0.0, 0.0, 1.0], [-1.0, 0.0, 0.0], [0.0, -1.0, 0.0]])


# ---------------------------------------------------------------- petits outils

def _champ(objet, nom, defaut=None):
    """Champ d'un dict ou d'un objet (Salle, Pose…)."""
    if isinstance(objet, dict):
        return objet.get(nom, defaut)
    return getattr(objet, nom, defaut)


def _pose(p):
    """(x, y, theta) d'une pose : dict, Pose ou tuple."""
    if isinstance(p, (tuple, list)):
        return float(p[0]), float(p[1]), float(p[2])
    return float(_champ(p, "x")), float(_champ(p, "y")), float(_champ(p, "theta"))


def _angle(a):
    """Angle ramené dans ]-π, π]."""
    a = math.atan2(math.sin(a), math.cos(a))
    return math.pi if a == -math.pi else a


def _nombre(v):
    if isinstance(v, bool) or not isinstance(v, numbers.Real):
        return v
    return int(v) if isinstance(v, numbers.Integral) else round(float(v), 6)


def mire_complete(mire):
    """Le champ mire complété par ses valeurs par défaut (MIRE_DEFAUT) ; mire inchangée."""
    resultat = copy.deepcopy(MIRE_DEFAUT)
    resultat.update(copy.deepcopy(dict(mire)))
    return resultat


def mire_de(salle):
    """Le champ mire d'une salle (dict ou Salle), ou None."""
    m = _champ(salle, "mire")
    return None if m is None else dict(m)


# ---------------------------------------------------------------- motif du marqueur

def bits_marqueur(numero):
    """Les 4 × 4 bits d'un marqueur (liste de 4 listes ; 1 = blanc). ValueError hors de 0 à 49."""
    if not isinstance(numero, numbers.Integral) or isinstance(numero, bool) or not NUMERO_MIN <= numero <= NUMERO_MAX:
        raise ValueError(f"numéro de mire {numero!r} : un entier de {NUMERO_MIN} à {NUMERO_MAX} est attendu")
    v = BITS_DICT_4X4_50[int(numero)]
    return [[(v >> (15 - 4 * ligne - colonne)) & 1 for colonne in range(4)] for ligne in range(4)]


def cellules_marqueur(numero):
    """Les 6 × 6 cellules du marqueur imprimé, bord compris (liste de 6 listes ; 1 = NOIR) : ce que le PDF dessine,
    cellule par cellule, en carrés de cote_mm / 6."""
    bits = bits_marqueur(numero)
    return [[1 if ligne in (0, 5) or colonne in (0, 5) else 1 - bits[ligne - 1][colonne - 1]
             for colonne in range(CELLULES)] for ligne in range(CELLULES)]


def image_marqueur(numero, pixels_par_cellule=20, marge_cellules=1):
    """Image en niveaux de gris (numpy uint8, 0 noir, 255 blanc) du marqueur avec une marge blanche de
    marge_cellules cellules : texture des mires de Gazebo, essais."""
    n = int(pixels_par_cellule)
    if n < 1 or marge_cellules < 0:
        raise ValueError("pixels_par_cellule ≥ 1 et marge_cellules ≥ 0")
    cellules = np.array(cellules_marqueur(numero), dtype=np.uint8)
    marqueur = np.kron(1 - cellules, np.ones((n, n), dtype=np.uint8)) * 255
    m = int(marge_cellules) * n
    return np.pad(marqueur, m, constant_values=255).astype(np.uint8)


# ---------------------------------------------------------------- numéros

def numeros_utilises(salles):
    """Numéros des mires d'une liste de salles (dicts ou Salle), dans l'ordre des salles."""
    return [int(m["numero"]) for m in (mire_de(s) for s in salles) if m is not None and "numero" in m]


def prochain_numero(salles):
    """Le plus petit numéro permis (NUMEROS_PERMIS) qu'aucune mire du lieu n'a ; None si les 44 sont pris."""
    pris = set(numeros_utilises(salles))
    return next((n for n in NUMEROS_PERMIS if n not in pris), None)


def mire_par_defaut(salle, salles):
    """La mire d'un point qui n'en a pas encore : le plus petit numéro libre, 150 mm, au sol à 0,8 m devant le
    point dans le sens de sa flèche, flèche dans le même sens, arrêt libre. ValueError si les 44 numéros sont pris."""
    numero = prochain_numero([s for s in salles if _champ(s, "id") != _champ(salle, "id")])
    if numero is None:
        raise ValueError(f"les {len(NUMEROS_PERMIS)} numéros de mire sont déjà pris dans ce lieu")
    x, y, theta = _pose(_champ(salle, "pose"))
    return {"numero": numero, "cote_mm": COTE_DEFAUT_MM, "montage": "sol",
            "pose": {"x": round(x + DISTANCE_DEVANT_POINT_M * math.cos(theta), 3),
                     "y": round(y + DISTANCE_DEVANT_POINT_M * math.sin(theta), 3), "theta": round(theta, 4)},
            "arret": "libre"}


# ---------------------------------------------------------------- poses liées à la mire

def axe(theta):
    """Vecteur unitaire (cos θ, sin θ)."""
    return math.cos(theta), math.sin(theta)


def _regard(m):
    """Le cap du robot qui regarde la mire : theta au sol, theta + π au mur."""
    x, y, theta = _pose(m["pose"])
    return _angle(theta if m["montage"] == "sol" else theta + math.pi)


def _sur_l_axe(m, distance):
    """Point de l'axe de la mire, côté robot, à distance (m) de son centre (au sol : du centre de la feuille ;
    au mur : du pied du mur)."""
    x, y, theta = _pose(m["pose"])
    ux, uy = axe(theta)
    signe = -1.0 if m["montage"] == "sol" else 1.0
    return x + signe * distance * ux, y + signe * distance * uy


def pose_arret_liee(mire):
    """(x, y, theta) où le robot finit pour un arrêt lié : à distance_m de la mire sur son axe, côté robot,
    tourné vers la mire (sens face) ou dos à elle (sens dos). Au sol, 0 m : SUR la mire, tourné comme sa flèche
    (face). Ne regarde pas le champ arret (calcule toujours)."""
    m = mire_complete(mire)
    px, py = _sur_l_axe(m, float(m["distance_m"]))
    cap = _regard(m) if m["sens"] == "face" else _angle(_regard(m) + math.pi)
    return round(px, 4), round(py, 4), round(cap, 4)


def pose_arrivee_liee(mire):
    """(x, y, theta) où la navigation amène le robot pour un arrêt lié (la pose du point dans salles.yaml) :
    pose_arret_liee, sauf si la caméra de la tête n'y verrait pas la mire (au sol plus près que
    DISTANCE_VUE_MIN_SOL_M, ou sens dos) : à max(distance_m, DISTANCE_OBSERVATION_M) sur l'axe, tourné vers elle."""
    m = mire_complete(mire)
    d = float(m["distance_m"])
    if m["sens"] == "face" and (m["montage"] == "mur" or d >= DISTANCE_VUE_MIN_SOL_M):
        return pose_arret_liee(m)
    px, py = _sur_l_axe(m, max(d, DISTANCE_OBSERVATION_M))
    return round(px, 4), round(py, 4), round(_regard(m), 4)


def distance_arret_min(mire):
    """Distance d'arrêt lié la plus petite permise (m) : 0 au sol (le robot se pose sur la mire) ; au mur,
    DISTANCE_MUR_MIN_M face au mur, et DISTANCE_OBSERVATION_M dos au mur (le robot arrive face à la mire, à
    0,8 m au moins, puis fait demi-tour sur place : il ne s'approche jamais d'un mur sans voir la mire)."""
    m = mire_complete(mire)
    if m["montage"] != "mur":
        return 0.0
    return DISTANCE_OBSERVATION_M if m["sens"] == "dos" else DISTANCE_MUR_MIN_M


def approche_aveugle(mire):
    """Distance (m) que le recalage fait sans voir la mire pour un arrêt lié : de la pose d'arrivée à la pose
    d'arrêt (0 si elles sont au même endroit)."""
    a, b = pose_arrivee_liee(mire), pose_arret_liee(mire)
    return round(math.hypot(a[0] - b[0], a[1] - b[1]), 4)


def pose_cible(salle):
    """(x, y, theta) de la pose finale du recalage d'une salle : arrêt lié → pose_arret_liee ; sinon (arrêt
    libre, ou pas de mire) → la pose du point."""
    m = mire_de(salle)
    if m is not None and mire_complete(m)["arret"] == "lie":
        return pose_arret_liee(m)
    return _pose(_champ(salle, "pose"))


def appliquer_arret_lie(salle):
    """Copie d'une salle (dict) dont la pose suit sa mire liée (pose_arrivee_liee) ; les autres, copiées telles
    quelles. Les écrans et g1-mire l'appliquent avant PUT …/salles?synchroniser=true (le nœud suit)."""
    s = copy.deepcopy(dict(salle))
    m = s.get("mire")
    if m is not None and mire_complete(m)["arret"] == "lie":
        x, y, theta = pose_arrivee_liee(m)
        s["pose"] = {"x": x, "y": y, "theta": theta}
    return s


def poses_de_la_mire(salle):
    """Résumé d'une salle à mire, pour l'interface et GET …/mires : {arrivee, arret, cible, aveugle_m}
    (poses en dicts x, y, theta) ; None sans mire."""
    m = mire_de(salle)
    if m is None:
        return None
    m = mire_complete(m)

    def d(p):
        return {"x": p[0], "y": p[1], "theta": p[2]}
    if m["arret"] == "lie":
        return {"arrivee": d(pose_arrivee_liee(m)), "arret": d(pose_arret_liee(m)), "cible": d(pose_arret_liee(m)),
                "aveugle_m": approche_aveugle(m)}
    p = _pose(_champ(salle, "pose"))
    return {"arrivee": d(p), "arret": d(p), "cible": d(p), "aveugle_m": 0.0}


# ---------------------------------------------------------------- repère de la mire

def transformation_mire(mire):
    """(R 3 × 3, t 3) du repère de la mire dans la carte (z vers le haut) : colonnes de R = axes X (droite de la
    feuille), Y (bas de la feuille), Z (dans la feuille) ; t = centre du carré (z = 0 au sol, hauteur_m au mur)."""
    m = mire_complete(mire)
    x, y, theta = _pose(m["pose"])
    c, s = math.cos(theta), math.sin(theta)
    if m["montage"] == "sol":
        R = np.array([[s, -c, 0.0], [-c, -s, 0.0], [0.0, 0.0, -1.0]])
        t = np.array([x, y, 0.0])
    else:
        R = np.array([[-s, 0.0, -c], [c, 0.0, -s], [0.0, -1.0, 0.0]])
        t = np.array([x, y, float(m["hauteur_m"])])
    return R, t


def coins_mire_local(cote_m):
    """Les 4 coins du carré noir dans le repère de la mire (4 × 3), ordre d'OpenCV : haut-gauche, haut-droite,
    bas-droite, bas-gauche (les points objet de solvePnP)."""
    h = float(cote_m) / 2.0
    return np.array([[-h, -h, 0.0], [h, -h, 0.0], [h, h, 0.0], [-h, h, 0.0]])


def coins_mire(mire):
    """Les 4 coins du carré noir dans la carte (4 × 3), même ordre."""
    m = mire_complete(mire)
    R, t = transformation_mire(m)
    return coins_mire_local(float(m["cote_mm"]) / 1000.0) @ R.T + t


# ---------------------------------------------------------------- la caméra de la tête

def _fusion(defaut, donnees):
    resultat = copy.deepcopy(defaut)
    for cle, valeur in (donnees or {}).items():
        if isinstance(valeur, dict) and isinstance(resultat.get(cle), dict):
            resultat[cle] = _fusion(resultat[cle], valeur)
        else:
            resultat[cle] = copy.deepcopy(valeur)
    return resultat


def camera_tete(lieu=None):
    """Réglages complets de la caméra de la tête : robot.camera_tete de lieu.yaml (Lieu, ou dict de lieu.yaml)
    complété par CAMERA_TETE_DEFAUT ; sans lieu : les défauts."""
    robot = _champ(lieu, "robot") if lieu is not None else None
    return _fusion(CAMERA_TETE_DEFAUT, (robot or {}).get("camera_tete"))


def rotation_rpy(roulis, tangage, lacet):
    """Rotation de ROS (axes fixes x, y, z) : tangage positif = la caméra regarde vers le bas."""
    cr, sr = math.cos(roulis), math.sin(roulis)
    cp, sp = math.cos(tangage), math.sin(tangage)
    cy, sy = math.cos(lacet), math.sin(lacet)
    rx = np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]])
    ry = np.array([[cp, 0, sp], [0, 1, 0], [-sp, 0, cp]])
    rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]])
    return rz @ ry @ rx


def camera_dans_robot(camera=None):
    """(R, t) du repère optique de la caméra dans base_link (base_link au sol sous le robot), depuis ses
    réglages (camera_tete) ; comme camera_dans_robot de outils/mire.py."""
    p = (camera or CAMERA_TETE_DEFAUT)["position"]
    R = rotation_rpy(float(p["roulis"]), float(p["tangage"]), float(p["lacet"]))
    return R @ R_CORPS_OPTIQUE, np.array([float(p["x"]), float(p["y"]), float(p["z"])])


def intrinseques(camera=None):
    """Matrice K (3 × 3) d'une caméra sans distorsion, tirée de son champ horizontal et de sa taille d'image."""
    c = camera or CAMERA_TETE_DEFAUT
    largeur, hauteur = float(c["largeur"]), float(c["hauteur"])
    f = (largeur / 2.0) / math.tan(math.radians(float(c["champ_horizontal_deg"])) / 2.0)
    return np.array([[f, 0.0, largeur / 2.0], [0.0, f, hauteur / 2.0], [0.0, 0.0, 1.0]])


def _robot_dans_carte(pose_robot):
    x, y, theta = _pose(pose_robot)
    c, s = math.cos(theta), math.sin(theta)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]]), np.array([x, y, 0.0])


def mire_dans_camera(pose_robot, mire, camera=None):
    """(R, t) du repère de la mire dans le repère optique de la caméra, pour un robot posé en pose_robot :
    ce que solvePnP rendrait (essais, simulation des vues)."""
    R_mr, t_mr = _robot_dans_carte(pose_robot)
    R_rc, t_rc = camera_dans_robot(camera)
    R_m, t_m = transformation_mire(mire)
    R_mc, t_mc = R_mr @ R_rc, R_mr @ t_rc + t_mr          # caméra dans la carte
    return R_mc.T @ R_m, R_mc.T @ (t_m - t_mc)


def projeter_mire(pose_robot, mire, camera=None, marge_px=MARGE_IMAGE_PX, cote_px_min=COTE_PX_MIN):
    """Ce que la caméra de la tête voit de la mire depuis pose_robot : {visible, coins_px (liste de 4 [u, v]
    ou None si un coin est derrière la caméra), cote_px, distance_m (caméra → centre de la mire), raison}.
    visible : les 4 coins devant la caméra, dans l'image avec la marge, et la mire assez grande."""
    c = camera or CAMERA_TETE_DEFAUT
    m = mire_complete(mire)
    R_cm, t_cm = mire_dans_camera(pose_robot, m, c)
    points = coins_mire_local(float(m["cote_mm"]) / 1000.0) @ R_cm.T + t_cm
    distance = float(np.linalg.norm(t_cm))
    if np.any(points[:, 2] <= 0.05):
        return {"visible": False, "coins_px": None, "cote_px": 0.0, "distance_m": round(distance, 3),
                "raison": "la mire est derrière la caméra ou sous elle"}
    K = intrinseques(c)
    uv = (points @ K.T)[:, :2] / points[:, 2:3]
    cote = float(np.mean(np.linalg.norm(uv - np.roll(uv, 1, axis=0), axis=1)))
    largeur, hauteur = float(c["largeur"]), float(c["hauteur"])
    dans_image = bool(np.all((uv[:, 0] >= marge_px) & (uv[:, 0] <= largeur - marge_px)
                             & (uv[:, 1] >= marge_px) & (uv[:, 1] <= hauteur - marge_px)))
    raison = None
    if not dans_image:
        raison = "la mire sort de l'image de la caméra de la tête"
    elif cote < cote_px_min:
        raison = f"la mire est trop petite dans l'image ({cote:.0f} px)"
    # la caméra doit voir le côté imprimé : Z de la mire (dans la feuille) s'éloigne de la caméra
    elif float(R_cm[:, 2] @ t_cm) <= 0.0:
        raison = "la caméra voit le dos de la feuille"
    return {"visible": raison is None, "coins_px": [[round(float(u), 2), round(float(v), 2)] for u, v in uv],
            "cote_px": round(cote, 2), "distance_m": round(distance, 3), "raison": raison}


def voit_mire(pose_robot, mire, camera=None):
    """Vrai si la caméra de la tête voit la mire entière depuis pose_robot (projeter_mire)."""
    return projeter_mire(pose_robot, mire, camera)["visible"]


def pose_robot_depuis_mire(R_cm, t_cm, mire, camera=None):
    """(x, y, theta) du robot dans la carte, d'après la pose de la mire vue dans le repère optique de la caméra
    (R_cm, t_cm : ce que rend solvePnP avec coins_mire_local) et la pose connue de la mire dans la carte :
    T_carte_robot = T_carte_mire · (T_robot_camera · T_camera_mire)⁻¹, ramenée au sol (lacet seul)."""
    R_cm = np.asarray(R_cm, dtype=float)
    t_cm = np.asarray(t_cm, dtype=float).reshape(3)
    R_rc, t_rc = camera_dans_robot(camera)
    R_rm, t_rm = R_rc @ R_cm, R_rc @ t_cm + t_rc          # la mire dans base_link
    R_m, t_m = transformation_mire(mire)
    R_robot = R_m @ R_rm.T
    t_robot = t_m - R_robot @ t_rm
    return float(t_robot[0]), float(t_robot[1]), _angle(math.atan2(R_robot[1, 0], R_robot[0, 0]))


def coherence_mire(R_cm, t_cm, mire, camera=None):
    """Ce que pose_robot_depuis_mire jette : {z_m, inclinaison_deg, tangage_deg} du robot tiré de la mire. Avec
    des réglages justes (caméra de la tête, taille de la feuille, hauteur d'une mire murale), le robot est au sol
    et droit : z_m et inclinaison_deg valent 0 au bruit près. Un écart les trahit : caméra inclinée de 5° de plus
    ou de moins que le réglage → inclinaison de 5° (et une pose fausse de 10 cm) ; feuille imprimée à 94 % →
    z de + 8 cm ; caméra 10 cm plus bas que le réglage → z de − 10 cm.
    z_m : hauteur de base_link au-dessus du sol ; inclinaison_deg : angle entre la verticale du robot et celle de
    la carte ; tangage_deg : sa part vers l'avant (positif : la caméra regarde plus bas que le réglage)."""
    R_cm = np.asarray(R_cm, dtype=float)
    t_cm = np.asarray(t_cm, dtype=float).reshape(3)
    R_rc, t_rc = camera_dans_robot(camera)
    R_rm, t_rm = R_rc @ R_cm, R_rc @ t_cm + t_rc
    R_m, t_m = transformation_mire(mire)
    R_robot = R_m @ R_rm.T
    t_robot = t_m - R_robot @ t_rm
    inclinaison = math.degrees(math.acos(max(-1.0, min(1.0, float(R_robot[2, 2])))))
    tangage = math.degrees(math.asin(max(-1.0, min(1.0, float(-R_robot[2, 0])))))
    return {"z_m": float(t_robot[2]), "inclinaison_deg": inclinaison, "tangage_deg": tangage}


# ---------------------------------------------------------------- vérification des mires d'un lieu

def _texte(v):
    return f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",") if isinstance(v, float) else str(v)


def _pt(x, y):
    return f"({_texte(round(x, 2))} ; {_texte(round(y, 2))})"


def regles_mires(salles, fichier="salles.yaml"):
    """Règles des mires d'une liste de salles déjà conforme au schéma (appelée par regles_salles) : numéros
    uniques, numéros réservés, arrêt lié à une mire murale à distance_arret_min au moins (0,6 m face au mur, 0,8 m
    dos au mur). Messages en français."""
    messages = []
    par_numero = {}
    for s in salles:
        m = s.get("mire")
        if m is None:
            continue
        par_numero.setdefault(int(m["numero"]), []).append(s["id"])
    libre = prochain_numero(salles)
    for numero, ids in sorted(par_numero.items()):
        if len(ids) > 1:
            conseil = f" (le plus petit libre : {libre})" if libre is not None else ""
            messages.append(f"{fichier} : les salles {', '.join('« ' + i + ' »' for i in ids)} ont la même mire "
                            f"n° {numero} ; chaque mire a un numéro différent{conseil}")
    for s in salles:
        m = s.get("mire")
        if m is None:
            continue
        ou = f"{fichier}, salle « {s['id']} »"
        if int(m["numero"]) in NUMEROS_RESERVES:
            conseil = f" ; prenez le numéro {libre}" if libre is not None else ""
            messages.append(f"{ou} : la mire n° {m['numero']} est réservée ({NUMEROS_RESERVES[0]} à "
                            f"{NUMEROS_RESERVES[-1]} : la mire « origine » de g1-mire){conseil}")
        c = mire_complete(m)
        if c["montage"] == "mur" and c["arret"] == "lie" and float(c["distance_m"]) < DISTANCE_MUR_MIN_M - 1e-9:
            messages.append(f"{ou} : une mire murale demande un arrêt à {_texte(DISTANCE_MUR_MIN_M)} m au moins (le "
                            f"robot ne doit pas foncer dans le mur) ; distance_m vaut {_texte(float(c['distance_m']))}")
        elif (c["montage"] == "mur" and c["arret"] == "lie" and c["sens"] == "dos"
              and float(c["distance_m"]) < DISTANCE_OBSERVATION_M - 1e-9):
            messages.append(f"{ou} : dos à une mire murale, l'arrêt se fait à {_texte(DISTANCE_OBSERVATION_M)} m au "
                            "moins (le robot arrive face à la mire, puis fait demi-tour sur place : il ne s'approche "
                            f"jamais d'un mur sans la voir) ; distance_m vaut {_texte(float(c['distance_m']))} : "
                            "augmentez la distance d'arrêt, ou choisissez « face à la mire »")
    return messages


def _carte(lieu, etage, cache):
    """(info, image) de la carte de l'étage, lue une fois par vérification ; None sans carte (ou illisible : déjà
    signalé ailleurs)."""
    if etage not in cache:
        cache[etage] = None
        if lieu.dossier is not None:
            try:
                from .fichiers import chemin_carte, charger_carte
                chemin = chemin_carte(lieu.dossier, etage)
                if chemin.is_file():
                    cache[etage] = charger_carte(chemin)
            except Exception:      # noqa: BLE001 : une carte illisible est déjà signalée par verifier_lieu
                cache[etage] = None
    return cache[etage]


def _obstacle_sous(lieu, etage, points, cache=None):
    """Nom du premier obstacle fixe (mur ou objet du monde, pixel occupé de la carte) qui couvre un des points
    (x, y), ou None. Sans monde ni carte : None."""
    from .conversions import dans_image, monde_vers_pixel
    from .verification import _obstacles
    monde = lieu.mondes.get(etage)
    if monde is not None:
        for nom, distance in _obstacles(monde):
            for p in points:
                if distance(p, p) <= 0.0:
                    return nom
    carte = _carte(lieu, etage, {} if cache is None else cache)
    if carte is not None:
        info, image = carte
        for x, y in points:
            col, lig = monde_vers_pixel(x, y, info)
            if dans_image(col, lig, info):
                valeur = int(image[lig, col])
                occupation = valeur / 255.0 if info.negate else (255 - valeur) / 255.0
                if occupation > info.occupied_thresh:
                    return "un obstacle de la carte"
    return None


def _distance_obstacle(lieu, etage, x, y, portee, cache=None):
    """Distance (m) du point au plus proche obstacle fixe (monde, puis carte), ou None au-delà de portee."""
    from .verification import _obstacles, distance_obstacle_carte
    meilleure = None
    monde = lieu.mondes.get(etage)
    if monde is not None:
        for _, distance in _obstacles(monde):
            d = distance((x, y), (x, y))
            if d < portee and (meilleure is None or d < meilleure):
                meilleure = d
    carte = _carte(lieu, etage, {} if cache is None else cache)
    if carte is not None:
        d = distance_obstacle_carte(x, y, carte[0], carte[1], portee)
        if d is not None and (meilleure is None or d < meilleure):
            meilleure = d
    return meilleure


def verifier_mires(lieu, rapport):
    """Vérifie les mires d'un Lieu chargé (appelée par verifier_lieu) ; ajoute au Rapport :
    erreurs : mire au sol sous un obstacle, mire murale tournée vers le mur, pose d'un point lié qui n'est pas sa
    pose d'arrivée, arrêt dans un obstacle ou une zone interdite ;
    avertissements : mire murale sans mur derrière elle, caméra de la tête qui ne voit pas la mire depuis la pose
    d'arrivée du point, arrêt près d'un obstacle, approche à l'aveugle longue, point libre à moins de
    DISTANCE_MUR_MIN_M de sa mire murale (le recalage ne s'y placerait jamais)."""
    from . import geometrie
    from .principal import point_principal
    from .verification import RAYON_ROBOT
    camera = camera_tete(lieu)
    principal = point_principal(lieu)
    cache = {}
    for s in lieu.salles:
        brute = mire_de(s)
        if brute is None:
            continue
        m = mire_complete(brute)
        ou = f"salles.yaml, salle « {s.id} », mire n° {m['numero']}"
        x, y, theta = _pose(m["pose"])
        ux, uy = axe(theta)
        if m["montage"] == "sol":
            coins = [(float(c[0]), float(c[1])) for c in coins_mire(m)] + [(x, y)]
            nom = _obstacle_sous(lieu, s.etage, coins, cache)
            if nom is not None:
                rapport.erreur(f"{ou} : la mire au sol {_pt(x, y)} est sous {nom} : la caméra ne la verra pas ; "
                               "déplacez-la sur le sol libre (Placer › Mire ArUco)")
        else:
            devant = [(x + d * ux, y + d * uy) for d in (0.03, 0.1, 0.2, 0.3)]
            if _obstacle_sous(lieu, s.etage, devant, cache) is not None:
                rapport.erreur(f"{ou} : la mire murale regarde vers le mur (sa flèche doit sortir du mur, vers la "
                               "salle) ; tournez-la de 180°")
            elif _distance_obstacle(lieu, s.etage, x - 0.05 * ux, y - 0.05 * uy, 0.25, cache) is None:
                rapport.avertir(f"{ou} : aucun mur derrière la mire murale {_pt(x, y)} (à moins de 0,25 m) ; "
                                "placez-la contre un mur, flèche vers la salle")
        if m["arret"] == "lie":
            attendue = pose_arrivee_liee(m)
            p = s.pose
            if (math.hypot(p.x - attendue[0], p.y - attendue[1]) > TOLERANCE_POSE_LIEE_M
                    or abs(_angle(p.theta - attendue[2])) > TOLERANCE_POSE_LIEE_RAD):
                rapport.erreur(f"{ou} : l'arrêt est lié à la mire, la pose du point doit être celle qui s'en déduit "
                               f"(x: {attendue[0]:g}, y: {attendue[1]:g}, theta: {attendue[2]:g}) ; "
                               "enregistrez le point dans Placer (son nœud suit)")
            arret = pose_arret_liee(m)
            aveugle = approche_aveugle(m)
            if aveugle > DISTANCE_OBSERVATION_M + 1e-6:
                rapport.avertir(f"{ou} : le robot finirait {_texte(aveugle)} m à l'aveugle ; rapprochez la pose "
                                "d'arrêt (distance_m)")
            if principal is not None and principal.id == s.id and aveugle > 0.0:
                rapport.avertir(f"{ou} : l'accueil finit à {_texte(aveugle)} m de sa pose (arrêt sur ou près de la "
                                "mire) : la démo ne croira pas le robot à l'accueil ; pour l'accueil, gardez un arrêt "
                                f"libre, ou lié à {_texte(DISTANCE_VUE_MIN_SOL_M)} m au moins")
        else:
            arret = _pose(s.pose)
            devant_le_mur = (arret[0] - x) * ux + (arret[1] - y) * uy
            if m["montage"] == "mur" and -1e-6 < devant_le_mur < DISTANCE_MUR_MIN_M - 1e-6:
                # le recalage ne fait pas un pas à moins de 0,6 m d'une mire murale (0,45 m et la marge des pas du
                # vrai robot) : à ce point, il s'arrêterait toujours sans se placer (la visite continue)
                rapport.avertir(f"{ou} : le point est à {_texte(round(devant_le_mur, 2))} m de la mire murale ; le "
                                f"robot ne se place pas à moins de {_texte(DISTANCE_MUR_MIN_M)} m d'elle : il ne se "
                                "recalera pas à ce point ; éloignez le point du mur, ou posez la mire au sol")
        nom = _obstacle_sous(lieu, s.etage, [(arret[0], arret[1])], cache)
        if nom is not None:
            rapport.erreur(f"{ou} : le robot s'arrêterait sur {nom} {_pt(arret[0], arret[1])} ; changez la distance "
                           "ou la place de la mire")
        else:
            d = _distance_obstacle(lieu, s.etage, arret[0], arret[1], RAYON_ROBOT, cache)
            if d is not None and m["arret"] == "lie":
                rapport.avertir(f"{ou} : la pose d'arrêt {_pt(arret[0], arret[1])} est à {_texte(round(d, 2))} m "
                                f"d'un obstacle, moins que le rayon du robot ({_texte(RAYON_ROBOT)} m)")
        for z in lieu.zones.interdites:
            if z.etage == s.etage and geometrie.point_dans_polygone((arret[0], arret[1]), z.polygone):
                rapport.erreur(f"{ou} : le robot s'arrêterait dans une zone interdite {_pt(arret[0], arret[1])}")
                break
        arrivee = pose_arrivee_liee(m) if m["arret"] == "lie" else _pose(s.pose)
        vue = projeter_mire(arrivee, m, camera)
        if not vue["visible"]:
            rapport.avertir(f"{ou} : depuis la pose d'arrivée du point, la caméra de la tête ne voit pas la mire "
                            f"({vue['raison']}) ; au sol, mettez-la de 0,6 à 1,5 m devant le point ; au mur, plus bas "
                            "(30 à 50 cm)")


__all__ = ["ARRETS", "BITS_DICT_4X4_50", "CAMERA_TETE_DEFAUT", "CELLULES", "COTE_DEFAUT_MM",
           "COTE_MAX_MM", "COTE_MIN_MM", "COTE_PX_MIN", "DICTIONNAIRE", "DISTANCE_ARRET_DEFAUT_M",
           "DISTANCE_ARRET_MAX_M", "DISTANCE_DEVANT_POINT_M", "DISTANCE_MIRE_MIN_M", "DISTANCE_MUR_MIN_M",
           "DISTANCE_OBSERVATION_M", "DISTANCE_VUE_MIN_SOL_M", "HAUTEUR_MUR_DEFAUT_M", "HAUTEUR_MUR_MAX_M",
           "HAUTEUR_MUR_MIN_M", "MARGE_IMAGE_PX", "MIRE_DEFAUT", "MONTAGES", "NUMEROS_PERMIS", "NUMEROS_RESERVES",
           "NUMERO_MAX", "NUMERO_MIN", "PREFIXE_MODELE", "SENS_ARRET", "TOLERANCE_POSE_LIEE_M",
           "TOLERANCE_POSE_LIEE_RAD", "appliquer_arret_lie", "approche_aveugle", "axe", "bits_marqueur",
           "camera_dans_robot", "camera_tete", "cellules_marqueur", "coherence_mire", "coins_mire", "coins_mire_local",
           "distance_arret_min",
           "image_marqueur", "intrinseques", "mire_complete", "mire_dans_camera", "mire_de", "mire_par_defaut",
           "numeros_utilises", "pose_arret_liee", "pose_arrivee_liee", "pose_cible", "pose_robot_depuis_mire",
           "poses_de_la_mire", "prochain_numero", "projeter_mire", "regles_mires", "rotation_rpy",
           "transformation_mire", "verifier_mires", "voit_mire"]
