#!/usr/bin/env python3
"""
g1-mire : le robot se place devant la mire ArUco « origine » (6 marqueurs), vue par sa caméra.

  g1-mire imprimer [--sortie mire.pdf]   la mire « origine » à imprimer (PDF A4 paysage, taille réelle)
  g1-mire imprimer --lieu L [--salle ID] [--sortie F.pdf]
                                         les mires des points d'un lieu (vague 7) : une page A4 par mire,
                                         à la taille réelle (le même PDF que l'Atelier, Placer › Imprimer
                                         les mires) ; défaut : ~/mires_<lieu>.pdf (~/mire_<lieu>_<point>.pdf)
  g1-mire mires --lieu L                 la liste des mires d'un lieu : numéro, point, montage, arrêt,
                                         poses d'arrivée et d'arrêt, vue ou non depuis le point
  g1-mire voir                           la mire et où est le robot par rapport à elle (rien ne bouge)
  g1-mire aller --distance 1.0           ce que ferait le robot, sans bouger (essai à blanc)
  g1-mire aller --distance 1.0 --armer   le robot se place à 1 m devant la mire, face à elle
  g1-mire suivre --armer                 quelqu'un tient la mire : le robot se tourne vers elle et
                                         garde 1,2 m ; si la personne bouge, il la suit

Réglages communs :
  --camera tete|poitrine|N|/dev/…|image.png   d'où vient l'image (défaut : tete, la caméra de la tête
        du robot, service videohub par ROS 2 ; poitrine : la See3CAM sur /camera_poitrine/image/compressed)
  --cote 70        côté d'un carré noir de la mire, en mm, MESURÉ sur la feuille imprimée
  --lieu L         position de la caméra sur le robot : camera.yaml du lieu (sinon l'exemple)
  --calibration K.npz   étalonnage de la caméra (K, dist, image_size), sinon son champ de vision
  --sol            mire posée au sol (le robot se place derrière elle, tourné vers son haut)

La mire est celle de ~/aruco (generation_3_mires.py, mire « origine ») : 3 × 2 marqueurs
DICT_4X4_50, numéros 17, 15, 13 en haut et 18, 16, 14 en bas, écarts de 17,5 et 18,5 mm pour des
carrés de 67 mm (proportions gardées pour toute autre taille). Repère de la mire : X à droite, Y vers
le bas, Z dans la feuille, origine au centre des six marqueurs.

Le robot bouge par le pont (/cmd_vel → ordres 7105), qui doit tourner : à petits pas, un seul axe à
la fois (tourner, avancer ou reculer, se décaler), en revoyant la mire entre deux pas, robot arrêté.
Jamais sans --armer. Arrêt au moindre doute : mire perdue, pont pas prêt, robot hors du mode marche,
trop près de la mire, trop de pas ou trop long. La télécommande reste l'arrêt d'urgence.
"""
import argparse
import json
import math
import sys
import threading
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))

import numpy as np  # noqa: E402

IDS_ORIGINE = ((17, 15, 13), (18, 16, 14))
COTE_DEFAUT_MM = 70.0
ECART_X = 17.5 / 67.0          # écart entre colonnes / côté d'un carré (mire du générateur de ~/aruco)
ECART_Y = 18.5 / 67.0          # écart entre lignes / côté
SUJET_IMAGE = "/camera_poitrine/image/compressed"
SUJET_CMD = "/cmd_vel"
SUJET_PONT = "/pont/etat"

# Le robot, mesuré à la séance du 10/11 (pont en consignes brutes) : seuils 0,12 m/s et 0,15 à
# 0,20 rad/s ; de côté, 0,15 m/s demandés → 0,114 atteints, et 0,11 à 0,22 m parcourus après le
# dernier ordre ; en rotation, 0,3 rad/s → 0,2 atteints, arrêt en 0,4 s, 1 à 2° de plus.
VITESSE_LIN = 0.15             # m/s demandés (au-dessus du seuil de 0,12)
VITESSE_ROT = 0.30             # rad/s demandés
ATTEINTE_LIN = 0.11            # m/s réellement atteints
ATTEINTE_ROT = 0.20            # rad/s réellement atteints
GLISSE_LIN = 0.15              # m parcourus après le dernier ordre
PAS_MIN_S = 0.3                # durée d'un ordre la plus courte
PAS_MAX_S = 3.0                # et la plus longue (on revoit la mire entre deux)
TOLERANCE_POS = 0.12           # m
TOLERANCE_ANGLE = math.radians(5.0)
DISTANCE_MIN = 0.45            # m : jamais plus près de la mire
DISTANCE_MAX_DEPART = 4.0      # m : au-delà, la mesure est trop imprécise
RECUL_MAX = 0.8                # m en arrière au plus
PAS_MAX = 30
DUREE_MAX_S = 180.0
ATTENTE_ARRET_S = 2.0          # le robot se pose avant qu'on mesure de nouveau
COTE_PX_MIN = 16.0             # en dessous, la mire est trop petite dans l'image
# Caméra de la tête (--camera tete) : la RealSense D435i, lue par g1-camera-tete sur SUJET_TETE.
# Position approchée d'après une image du 19/11 (elle regarde nettement vers le bas), à vérifier
# (--camera-z, --camera-tangage). Champ : 69° en 16/9, environ 55° en 640 × 480 (4/3).
SUJET_TETE = "/camera_tete/image/compressed"
POSITION_TETE = {"x": 0.06, "y": 0.0, "z": 1.20, "roulis": 0.0, "tangage": math.radians(50.0), "lacet": 0.0}
CHAMP_TETE_DEG = 55.0
ETATS_PONT_OK = ("pret", "en_mouvement")
# Suivre une mire tenue à la main (g1-mire suivre)
SUIVI_DISTANCE = 1.2           # m gardés entre le robot et la mire
SUIVI_DISTANCE_MIN = 0.8       # m : jamais plus près ; le robot s'arrête (ou recule avec --reculer)
SUIVI_BANDE_DEBUT = 0.20       # m d'écart pour se mettre à marcher
SUIVI_BANDE_FIN = 0.08         # m d'écart pour s'arrêter (le robot glisse encore de 10 à 20 cm)
SUIVI_ANGLE_DEBUT = math.radians(10.0)
SUIVI_ANGLE_FIN = math.radians(4.0)
SUIVI_ANGLE_MARCHE = math.radians(30.0)   # au-delà, il tourne sur place avant d'avancer
SUIVI_VITESSE_LOIN = 0.20      # m/s quand la mire est à plus de 0,6 m de la bonne distance
SUIVI_RECUL = 0.12             # m/s en arrière (--reculer)
SUIVI_RECUL_MAX = 1.0          # m en arrière au plus pendant un suivi
SUIVI_PERDUE_S = 0.8           # s sans voir la mire : le robot s'arrête et attend
SUIVI_DUREE_S = 300.0


class Erreur(Exception):
    """Échec qui arrête la commande (code 1), avec un message qui dit quoi faire."""


def dire(texte):
    print(f"g1-mire : {texte}", flush=True)


def _cv2():
    import cv2
    if not hasattr(cv2, "aruco"):
        raise Erreur("OpenCV n'a pas le module ArUco : lancez g1-mire (Python du projet, .venv-projet)")
    return cv2


# ---------------------------------------------------------------- géométrie de la mire

def points_mire(cote_m, ids=IDS_ORIGINE, tourne=False):
    """{numéro: coins (4 × 3)} dans le repère de la mire (X à droite, Y vers le bas, Z dans la
    feuille, origine au centre), dans l'ordre d'OpenCV pour un motif droit : haut-gauche, haut-droite,
    bas-droite, bas-gauche. tourne : motifs tournés d'un quart de tour (comme la planche photographiée
    de ~/aruco/parking_vision.py)."""
    pas_x = cote_m * (1.0 + ECART_X)
    pas_y = cote_m * (1.0 + ECART_Y)
    h = cote_m / 2.0
    lignes = len(ids)
    resultat = {}
    for r, ligne in enumerate(ids):
        for c, ident in enumerate(ligne):
            cx = (c - (len(ligne) - 1) / 2.0) * pas_x
            cy = (r - (lignes - 1) / 2.0) * pas_y
            hg, hd = (cx - h, cy - h, 0.0), (cx + h, cy - h, 0.0)
            bd, bg = (cx + h, cy + h, 0.0), (cx - h, cy + h, 0.0)
            coins = (hd, bd, bg, hg) if tourne else (hg, hd, bd, bg)
            resultat[int(ident)] = np.array(coins, dtype=np.float64)
    return resultat


def taille_mire_mm(cote_mm, ids=IDS_ORIGINE):
    """(largeur, hauteur) des six marqueurs, en mm."""
    colonnes = len(ids[0])
    lignes = len(ids)
    return (colonnes * cote_mm + (colonnes - 1) * cote_mm * ECART_X,
            lignes * cote_mm + (lignes - 1) * cote_mm * ECART_Y)


def intrinseques(largeur, hauteur, champ_deg=90.0, calibration=None):
    """(K, dist) de la caméra : l'étalonnage (fichier .npz : K, dist, image_size, mis à l'échelle de
    l'image reçue), sinon un modèle sans distorsion tiré du champ de vision horizontal."""
    if calibration:
        with np.load(calibration) as d:
            K = np.array(d["K"], dtype=np.float64)
            dist = np.array(d["dist"], dtype=np.float64).reshape(-1)
            taille = tuple(int(v) for v in d["image_size"]) if "image_size" in d.files else None
        if taille and (taille[0], taille[1]) != (largeur, hauteur):
            sx, sy = largeur / float(taille[0]), hauteur / float(taille[1])
            K = K.copy()
            K[0, 0] *= sx
            K[0, 2] *= sx
            K[1, 1] *= sy
            K[1, 2] *= sy
        return K, dist
    f = (largeur / 2.0) / math.tan(math.radians(champ_deg) / 2.0)
    K = np.array([[f, 0.0, largeur / 2.0], [0.0, f, hauteur / 2.0], [0.0, 0.0, 1.0]])
    return K, np.zeros(5)


def detecter(image, cv2=None):
    """{numéro: coins (4 × 2) en pixels} des marqueurs DICT_4X4_50 vus dans l'image."""
    cv2 = cv2 or _cv2()
    gris = image if image.ndim == 2 else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    dictionnaire = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    if hasattr(cv2.aruco, "ArucoDetector"):
        parametres = cv2.aruco.DetectorParameters()
        parametres.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
        coins, ids, _ = cv2.aruco.ArucoDetector(dictionnaire, parametres).detectMarkers(gris)
    else:
        parametres = cv2.aruco.DetectorParameters_create()
        parametres.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
        coins, ids, _ = cv2.aruco.detectMarkers(gris, dictionnaire, parameters=parametres)
    if ids is None:
        return {}
    return {int(i): np.array(c, dtype=np.float64).reshape(4, 2) for i, c in zip(ids.reshape(-1), coins)}


def pose_mire(vus, K, dist, cote_m, ids=IDS_ORIGINE, cv2=None):
    """Pose de la mire dans le repère optique de la caméra (x à droite, y vers le bas, z devant) :
    {R, t, erreur_px, marqueurs, cote_px}, ou None si moins de deux de ses marqueurs sont vus.
    Les deux ordres de coins possibles (motifs droits ou tournés) sont essayés : on garde le meilleur."""
    cv2 = cv2 or _cv2()
    meilleure = None
    for tourne in (False, True):
        reference = points_mire(cote_m, ids, tourne)
        numeros = sorted(i for i in vus if i in reference)
        if len(numeros) < 2:
            return None
        objet = np.vstack([reference[i] for i in numeros])
        image = np.vstack([vus[i] for i in numeros])
        ok, rvec, tvec = cv2.solvePnP(objet, image, K, dist, flags=cv2.SOLVEPNP_IPPE)
        if not ok:
            continue
        ok, rvec, tvec = cv2.solvePnP(objet, image, K, dist, rvec, tvec, True, cv2.SOLVEPNP_ITERATIVE)
        if not ok:
            continue
        projetes, _ = cv2.projectPoints(objet, rvec, tvec, K, dist)
        erreur = float(np.sqrt(np.mean(np.sum((projetes.reshape(-1, 2) - image) ** 2, axis=1))))
        if meilleure is None or erreur < meilleure["erreur_px"]:
            R, _ = cv2.Rodrigues(rvec)
            cotes = [np.mean(np.linalg.norm(vus[i] - np.roll(vus[i], 1, axis=0), axis=1)) for i in numeros]
            meilleure = {"R": R, "t": tvec.reshape(3), "erreur_px": erreur, "marqueurs": len(numeros),
                         "cote_px": float(np.mean(cotes))}
    return meilleure


# ---------------------------------------------------------------- du repère de la caméra à celui du robot

# Repère optique (x à droite, y vers le bas, z devant) exprimé dans le repère de la caméra de ROS
# (x devant, y à gauche, z en haut), et rotation de ROS (tangage positif = la caméra regarde vers le bas) :
# celles d'atelier.lieu.mires (vague 7, section 14.3), les mêmes que celles écrites ici avant.
from atelier.lieu.mires import R_CORPS_OPTIQUE, rotation_rpy  # noqa: E402,F401


def camera_dans_robot(position):
    """(R, t) du repère optique de la caméra dans base_link, depuis la position de camera.yaml
    (x, y, z en m ; roulis, tangage, lacet en rad)."""
    p = position or {}
    R = rotation_rpy(float(p.get("roulis", 0.0)), float(p.get("tangage", 0.0)), float(p.get("lacet", 0.0)))
    t = np.array([float(p.get("x", 0.0)), float(p.get("y", 0.0)), float(p.get("z", 0.0))])
    return R @ R_CORPS_OPTIQUE, t


def mire_dans_robot(pose, position_camera):
    """(R, t) de la mire dans base_link."""
    R_rc, t_rc = camera_dans_robot(position_camera)
    return R_rc @ pose["R"], R_rc @ pose["t"] + t_rc


def _unitaire(v):
    n = math.hypot(v[0], v[1])
    if n < 1e-6:
        raise Erreur("la mire est vue presque de face par en dessus ou par en dessous : "
                     "vérifiez --sol (mire au sol) et la position de la caméra")
    return v[0] / n, v[1] / n


def angle_norme(a):
    return math.atan2(math.sin(a), math.cos(a))


def situation(R_rm, t_rm, distance, sol=False):
    """Où est la mire et où doit aller le robot, dans le repère du robot (x devant, y à gauche) :
    {mire_x, mire_y, distance_mire, cible_x, cible_y, cible_angle}. Mire au mur : le robot se place à
    « distance » devant elle, face à elle. Au sol : à « distance » derrière son centre, tourné vers son
    haut (le haut de la feuille s'éloigne de lui)."""
    cx, cy = float(t_rm[0]), float(t_rm[1])
    if sol:
        haut = _unitaire(-R_rm[:, 1])                 # vers le haut de la feuille, à plat
        px, py = cx - distance * haut[0], cy - distance * haut[1]
        cap = math.atan2(haut[1], haut[0])
    else:
        sortant = _unitaire(-R_rm[:, 2])              # la normale qui sort de la feuille, vers le robot
        px, py = cx + distance * sortant[0], cy + distance * sortant[1]
        cap = math.atan2(-sortant[1], -sortant[0])
    return {"mire_x": cx, "mire_y": cy, "distance_mire": math.hypot(cx, cy),
            "cible_x": px, "cible_y": py, "cible_angle": angle_norme(cap)}


def mediane_situations(liste):
    cles = ("mire_x", "mire_y", "distance_mire", "cible_x", "cible_y")
    m = {k: float(np.median([s[k] for s in liste])) for k in cles}
    m["cible_angle"] = math.atan2(float(np.median([math.sin(s["cible_angle"]) for s in liste])),
                                  float(np.median([math.cos(s["cible_angle"]) for s in liste])))
    return m


# ---------------------------------------------------------------- les pas

def prochain_pas(s, tolerance_pos=TOLERANCE_POS, tolerance_angle=TOLERANCE_ANGLE, vitesse_lin=VITESSE_LIN,
                 vitesse_rot=VITESSE_ROT, atteinte_lin=ATTEINTE_LIN, atteinte_rot=ATTEINTE_ROT,
                 glisse_lin=GLISSE_LIN):
    """Le pas suivant : None si le robot est arrivé, sinon {quoi, vx, vy, wz, duree, ecart}. Un seul axe
    à la fois : d'abord l'orientation, puis l'axe où l'écart est le plus grand. La durée tient compte
    de la vitesse réellement atteinte et de ce que le robot parcourt encore après le dernier ordre."""
    dx, dy, da = s["cible_x"], s["cible_y"], s["cible_angle"]
    if math.hypot(dx, dy) <= tolerance_pos and abs(da) <= tolerance_angle:
        return None
    if abs(da) > tolerance_angle:
        duree = min(PAS_MAX_S, max(PAS_MIN_S, abs(da) / atteinte_rot))
        return {"quoi": "tourner", "vx": 0.0, "vy": 0.0, "wz": math.copysign(vitesse_rot, da),
                "duree": duree, "ecart": da}
    axe_x = abs(dx) >= abs(dy)
    ecart = dx if axe_x else dy
    duree = min(PAS_MAX_S, max(PAS_MIN_S, (abs(ecart) - glisse_lin) / atteinte_lin))
    v = math.copysign(vitesse_lin, ecart)
    if axe_x:
        return {"quoi": "avancer" if ecart > 0 else "reculer", "vx": v, "vy": 0.0, "wz": 0.0,
                "duree": duree, "ecart": ecart}
    return {"quoi": "decaler", "vx": 0.0, "vy": v, "wz": 0.0, "duree": duree, "ecart": ecart}


def refus(s, pas, recule_m=0.0, depart=False):
    """Une raison de ne pas faire ce pas (texte), ou None."""
    if s["distance_mire"] < DISTANCE_MIN:
        return (f"la mire est à {s['distance_mire']:.2f} m : trop près (moins de {DISTANCE_MIN} m). "
                "Reculez le robot à la télécommande.")
    if depart and s["distance_mire"] > DISTANCE_MAX_DEPART:
        return (f"la mire est à {s['distance_mire']:.2f} m : trop loin pour une mesure sûre (plus de "
                f"{DISTANCE_MAX_DEPART:.0f} m). Approchez le robot à la télécommande.")
    if pas and pas["quoi"] == "reculer" and recule_m + abs(pas["ecart"]) > RECUL_MAX:
        return (f"il faudrait reculer de plus de {RECUL_MAX} m sans voir derrière : "
                "faites-le à la télécommande, puis relancez.")
    if pas and pas["quoi"] == "avancer":
        reste = math.hypot(s["mire_x"], s["mire_y"]) - abs(pas["ecart"]) - GLISSE_LIN
        if reste < DISTANCE_MIN - 0.05:
            return "ce pas amènerait le robot trop près de la mire : arrêt."
    return None


def texte_pas(pas):
    if pas["quoi"] == "tourner":
        sens = "gauche" if pas["wz"] > 0 else "droite"
        return f"tourner de {math.degrees(abs(pas['ecart'])):.0f}° vers la {sens} ({pas['duree']:.1f} s)"
    if pas["quoi"] == "decaler":
        sens = "gauche" if pas["vy"] > 0 else "droite"
        return f"se décaler de {abs(pas['ecart']) * 100:.0f} cm vers la {sens} ({pas['duree']:.1f} s)"
    return f"{pas['quoi']} de {abs(pas['ecart']) * 100:.0f} cm ({pas['duree']:.1f} s)"


def texte_situation(s, distance):
    cote = "à gauche" if s["mire_y"] > 0 else "à droite"
    return (f"mire à {s['distance_mire']:.2f} m ({s['mire_x']:.2f} m devant, {abs(s['mire_y']):.2f} m {cote}) ; "
            f"pour être à {distance:.2f} m face à elle : {s['cible_x'] * 100:+.0f} cm devant, "
            f"{s['cible_y'] * 100:+.0f} cm à gauche, {math.degrees(s['cible_angle']):+.0f}°")


def consigne_suivi(s, etat, distance=SUIVI_DISTANCE, distance_min=SUIVI_DISTANCE_MIN, reculer=False,
                   recule_m=0.0, vitesse_lin=VITESSE_LIN, vitesse_rot=VITESSE_ROT):
    """Suivre une mire tenue à la main : (vx, wz, état, texte). « s » : la situation vue (None si la
    mire n'est pas vue depuis un moment) ; « état » : {"tourne": bool, "marche": -1, 0 ou 1}, gardé
    d'un appel à l'autre (hystérésis : on démarre à 20 cm ou 10° d'écart, on s'arrête à 8 cm ou 4°,
    car le robot glisse encore après l'arrêt). Jamais en marche et en pas de côté à la fois ; tourner
    et avancer ensemble, oui. Jamais plus près que distance_min."""
    etat = dict(etat)
    if s is None:
        etat.update(tourne=False, marche=0)
        return 0.0, 0.0, etat, "mire perdue : je m'arrête et j'attends"
    d = math.hypot(s["mire_x"], s["mire_y"])
    angle = math.atan2(s["mire_y"], s["mire_x"])
    ecart = d - distance
    if etat.get("tourne"):
        if abs(angle) < SUIVI_ANGLE_FIN:
            etat["tourne"] = False
    elif abs(angle) > SUIVI_ANGLE_DEBUT:
        etat["tourne"] = True
    marche = etat.get("marche", 0)
    if marche > 0 and ecart < SUIVI_BANDE_FIN:
        marche = 0
    elif marche < 0 and ecart > -SUIVI_BANDE_FIN:
        marche = 0
    elif marche == 0 and ecart > SUIVI_BANDE_DEBUT:
        marche = 1
    elif marche == 0 and ecart < -SUIVI_BANDE_DEBUT and reculer:
        marche = -1
    if marche > 0 and abs(angle) > SUIVI_ANGLE_MARCHE:
        marche = 0                                    # d'abord se tourner vers la mire
    if d < distance_min:
        marche = -1 if reculer and recule_m < SUIVI_RECUL_MAX else 0
    if marche < 0 and recule_m >= SUIVI_RECUL_MAX:
        marche = 0
    etat["marche"] = marche
    wz = math.copysign(vitesse_rot, angle) if etat["tourne"] else 0.0
    if marche > 0:
        vx = max(vitesse_lin, SUIVI_VITESSE_LOIN) if ecart > 0.6 else vitesse_lin
    elif marche < 0:
        vx = -max(SUIVI_RECUL, vitesse_lin if vitesse_lin > VITESSE_LIN else SUIVI_RECUL)
    else:
        vx = 0.0
    morceaux = []
    if wz:
        morceaux.append("je tourne vers la " + ("gauche" if wz > 0 else "droite"))
    if vx > 0:
        morceaux.append("j'avance")
    elif vx < 0:
        morceaux.append("je recule")
    if d < distance_min and vx >= 0:
        morceaux.append(f"trop près (moins de {distance_min:.1f} m) : je ne m'approche plus")
    texte = (f"mire à {d:.2f} m, {math.degrees(angle):+.0f}° : "
             + (", ".join(morceaux) if morceaux else "je reste en place"))
    return vx, wz, etat, texte


# ---------------------------------------------------------------- l'image

def SourceTete(noeud):
    """La caméra de la tête : l'image publiée par g1-camera-tete (RealSense du Jetson) sur SUJET_TETE.
    Le service videohub d'Unitree ne répond pas sur ce robot (il attend /dev/video4, absent)."""
    from outils.visiteurs import SourceRobot
    source = SourceRobot(noeud, SUJET_TETE)
    source.description = f"caméra de la tête du robot ({SUJET_TETE}, lancée par g1-camera-tete)"
    return source


class Ros:
    """Le nœud ROS 2 de g1-mire : image du robot, état du pont, ordres /cmd_vel."""

    def __init__(self, avec_image, armer=False, tete=False):
        import rclpy
        from geometry_msgs.msg import Twist
        from std_msgs.msg import String
        rclpy.init()
        self.rclpy = rclpy
        self.Twist = Twist
        self.noeud = rclpy.create_node("g1_mire")
        self.armer = armer                     # sans --armer, rien n'est jamais publié sur /cmd_vel
        self.pub = self.noeud.create_publisher(Twist, SUJET_CMD, 10) if armer else None
        self._pont = None
        self._t_pont = 0.0
        self.noeud.create_subscription(String, SUJET_PONT, self._etat_pont, 10)
        self.source = None
        if avec_image:
            from outils.visiteurs import SourceRobot
            self.source = SourceRobot(self.noeud, SUJET_IMAGE)
            self.source.description = f"caméra de poitrine du robot ({SUJET_IMAGE})"
        if tete:
            self.source = SourceTete(self.noeud)
        self._fin = threading.Event()
        self._fil = threading.Thread(target=self._tourner, daemon=True)
        self._fil.start()

    def _tourner(self):
        while not self._fin.is_set() and self.rclpy.ok():
            self.rclpy.spin_once(self.noeud, timeout_sec=0.05)

    def _etat_pont(self, msg):
        try:
            self._pont = json.loads(msg.data)
            self._t_pont = time.monotonic()
        except ValueError:
            pass

    def etat_pont(self):
        if self._pont is None or time.monotonic() - self._t_pont > 2.0:
            return None
        return self._pont

    def envoyer(self, vx, vy, wz):
        if self.pub is None:
            return
        m = self.Twist()
        m.linear.x, m.linear.y, m.angular.z = float(vx), float(vy), float(wz)
        self.pub.publish(m)

    def arreter(self):
        for _ in range(3):
            self.envoyer(0.0, 0.0, 0.0)
            time.sleep(0.05)

    def fermer(self):
        try:
            self.arreter()
        finally:
            self._fin.set()
            self._fil.join(timeout=1)
            self.noeud.destroy_node()
            self.rclpy.shutdown()


def ouvrir_source(texte, camera, ros):
    if texte == "poitrine":
        return ros.source
    if texte == "tete":
        return ros.source
    from outils.visiteurs import SourceLocale
    return SourceLocale(texte, camera)


class Oeil:
    """Regarde la mire : une pose par image, et la médiane sur un court moment, robot arrêté."""

    def __init__(self, source, camera, args):
        self.source = source
        self.camera = camera
        self.args = args
        self.cote_m = args.cote / 1000.0
        self.position = position_camera(camera, args)
        champ_defaut = (CHAMP_TETE_DEG if args.camera == "tete"
                        else camera.get("camera", {}).get("champ_horizontal_deg", 90.0))
        self.champ = float(args.champ or champ_defaut)
        self._K = None
        self._dernier = 0
        self.alerte_petite = False

    def une(self, delai=1.0):
        """(situation, pose) d'une image neuve, ou (None, raison)."""
        cv2 = _cv2()
        fin = time.monotonic() + delai
        while time.monotonic() < fin:
            pris = self.source.prendre(self._dernier)
            if pris is None:
                time.sleep(0.02)
                continue
            self._dernier, image, _ = pris
            h, w = image.shape[:2]
            if self._K is None or self._K[2] != (w, h):
                K, dist = intrinseques(w, h, self.champ, self.args.calibration)
                self._K = (K, dist, (w, h))
            K, dist, _ = self._K
            pose = pose_mire(detecter(image, cv2), K, dist, self.cote_m, cv2=cv2)
            if pose is None:
                return None, "mire pas vue (moins de deux de ses marqueurs)"
            if pose["erreur_px"] > 3.0:
                return None, f"mire mal vue (écart de {pose['erreur_px']:.1f} px) : vérifiez --cote"
            if pose["cote_px"] < COTE_PX_MIN and not self.alerte_petite:
                self.alerte_petite = True
                dire(f"la mire est petite dans l'image ({pose['cote_px']:.0f} px par carré) : la mesure sera "
                     "moins précise ; rapprochez le robot, imprimez-la plus grande, ou publiez l'image en 1280 px")
            R, t = mire_dans_robot(pose, self.position)
            return situation(R, t, self.args.distance, self.args.sol), pose
        return None, ("aucune image reçue (caméra de la tête : g1-camera-tete demarrer)"
                      if self.args.camera == "tete" else "aucune image reçue")

    def mediane(self, duree=1.0, minimum=3):
        """Médiane des situations sur « duree » secondes (robot immobile), ou (None, raison)."""
        vues = []
        raison = "aucune image reçue"
        fin = time.monotonic() + duree
        while time.monotonic() < fin or (len(vues) < minimum and time.monotonic() < fin + 2.0):
            s, info = self.une(delai=0.5)
            if s is None:
                raison = info
                continue
            vues.append(s)
        if len(vues) < minimum:
            return None, raison
        return mediane_situations(vues), len(vues)


def position_camera(camera, args):
    """Position de la caméra dans base_link : camera.yaml (See3CAM), ou celle de la tête, puis les
    corrections de la ligne de commande (--camera-z en m, --camera-tangage en degrés, > 0 = vers le bas)."""
    if args.camera == "tete":
        position = dict(POSITION_TETE)
    else:
        position = dict(camera.get("camera", {}).get("position", {}))
    if getattr(args, "camera_z", None) is not None:
        position["z"] = args.camera_z
    if getattr(args, "camera_tangage", None) is not None:
        position["tangage"] = math.radians(args.camera_tangage)
    return position


# ---------------------------------------------------------------- commandes

def lire_camera(lieu):
    from outils.visiteurs import Erreur as ErreurVisiteurs
    from outils.visiteurs import lire_camera as lire
    try:
        return lire(lieu)
    except ErreurVisiteurs as e:
        raise Erreur(str(e)) from None


def commande_voir(args):
    camera, origine = lire_camera(args.lieu)
    ros = Ros(avec_image=args.camera == "poitrine", tete=args.camera == "tete") \
        if args.camera in ("poitrine", "tete") else None
    source = ouvrir_source(args.camera, camera, ros)
    dire(f"image : {source.description} ; position de la caméra : {origine} ; carrés de {args.cote:.0f} mm")
    oeil = Oeil(source, camera, args)
    try:
        fin = time.monotonic() + args.duree
        while time.monotonic() < fin:
            s, info = oeil.une(delai=2.0)
            if s is None:
                dire(info)
            else:
                dire(f"{texte_situation(s, args.distance)} ({info['marqueurs']} marqueurs, "
                     f"{info['cote_px']:.0f} px par carré)")
            time.sleep(0.5)
    finally:
        source.fermer()
        if ros:
            ros.fermer()
    return 0


def commande_aller(args):
    if args.distance < DISTANCE_MIN + 0.1:
        raise Erreur(f"--distance {args.distance} : au moins {DISTANCE_MIN + 0.1:.2f} m")
    camera, origine = lire_camera(args.lieu)
    ros = Ros(avec_image=args.camera == "poitrine", armer=args.armer, tete=args.camera == "tete")
    source = ouvrir_source(args.camera, camera, ros)
    oeil = Oeil(source, camera, args)
    dire(f"image : {source.description} ; position de la caméra : {origine} ; carrés de {args.cote:.0f} mm"
         + ("" if args.armer else " ; ESSAI À BLANC (ajoutez --armer pour que le robot bouge)"))
    debut = time.monotonic()
    recule = 0.0
    pas_faits = 0
    try:
        vitesse_lin = VITESSE_LIN
        if args.armer:
            pont = None
            for _ in range(30):
                pont = ros.etat_pont()
                if pont:
                    break
                time.sleep(0.1)
            if pont is None:
                raise Erreur("le pont ne répond pas sur /pont/etat : lancez-le (voir g1-mire --help), "
                             "et source ~/robot-g1/setup/robot.sh dans ce terminal")
            minimum = float((pont.get("minimums") or {}).get("vitesse_min_lin") or 0.0)
            if minimum > vitesse_lin:
                vitesse_lin = minimum
                dire(f"le pont monte les vitesses à {minimum:.2f} m/s : pas plus grands, arrivée moins précise")
        while True:
            if time.monotonic() - debut > DUREE_MAX_S:
                raise Erreur(f"plus de {DUREE_MAX_S:.0f} s : arrêt")
            s, info = oeil.mediane(1.0)
            if s is None:
                raise Erreur(f"{info} : arrêt (le robot ne bouge plus)")
            dire(texte_situation(s, args.distance))
            pas = prochain_pas(s, args.tolerance / 100.0, math.radians(args.tolerance_angle),
                               vitesse_lin=vitesse_lin)
            raison = refus(s, pas, recule, depart=pas_faits == 0)
            if raison:
                raise Erreur(raison)
            if pas is None:
                ecart = math.hypot(s["cible_x"], s["cible_y"]) * 100
                dire(f"ARRIVÉ : {s['distance_mire']:.2f} m de la mire, écart {ecart:.0f} cm "
                     f"et {math.degrees(abs(s['cible_angle'])):.0f}° (tolérance {args.tolerance:.0f} cm, "
                     f"{args.tolerance_angle:.0f}°)")
                return 0
            if pas_faits >= PAS_MAX:
                raise Erreur(f"{PAS_MAX} pas sans arriver : arrêt")
            dire(("pas " if args.armer else "je ferais : ") + texte_pas(pas))
            if not args.armer:
                return 0
            pont = ros.etat_pont()
            if pont is None or pont.get("etat") not in ETATS_PONT_OK or pont.get("verrou"):
                etat = "absent" if pont is None else pont.get("etat")
                detail = f" : {pont.get('message', '')}" if pont else ""
                raise Erreur(f"le pont n'est pas prêt ({etat}{detail}) : arrêt")
            fin = time.monotonic() + pas["duree"]
            while time.monotonic() < fin:
                ros.envoyer(pas["vx"], pas["vy"], pas["wz"])
                time.sleep(0.1)
            ros.arreter()
            pas_faits += 1
            if pas["quoi"] == "reculer":
                recule += abs(pas["ecart"])
            time.sleep(ATTENTE_ARRET_S)
    finally:
        if ros:
            ros.arreter()
        source.fermer()
        if ros:
            ros.fermer()


class Vigie:
    """Regarde la mire en continu (fil à part) : la dernière situation vue et son heure."""

    def __init__(self, oeil):
        self.oeil = oeil
        self._verrou = threading.Lock()
        self._derniere = (None, "pas encore d'image", 0.0)
        self._fin = threading.Event()
        self._fil = threading.Thread(target=self._regarder, daemon=True)
        self._fil.start()

    def _regarder(self):
        while not self._fin.is_set():
            try:
                s, info = self.oeil.une(delai=1.0)
            except Erreur as e:
                s, info = None, str(e)
            with self._verrou:
                if s is not None:
                    self._derniere = (s, info, time.monotonic())
                else:
                    self._derniere = (self._derniere[0], info, self._derniere[2])

    def lire(self, fraicheur=SUIVI_PERDUE_S):
        """(situation ou None si trop vieille, raison)."""
        with self._verrou:
            s, info, t = self._derniere
        if s is None or time.monotonic() - t > fraicheur:
            return None, info if isinstance(info, str) else "mire perdue"
        return s, info

    def fermer(self):
        self._fin.set()
        self._fil.join(timeout=2)


def commande_suivre(args):
    if args.distance_min < 0.6:
        raise Erreur("--distance-min : 0,6 m au moins (le robot ne doit pas toucher la personne)")
    if args.distance < args.distance_min + 0.2:
        raise Erreur(f"--distance {args.distance} : au moins --distance-min + 0,2 m")
    camera, origine = lire_camera(args.lieu)
    ros = Ros(avec_image=args.camera == "poitrine", armer=args.armer, tete=args.camera == "tete")
    source = ouvrir_source(args.camera, camera, ros)
    oeil = Oeil(source, camera, args)
    dire(f"image : {source.description} ; carrés de {args.cote:.0f} mm ; distance gardée {args.distance:.1f} m "
         f"(jamais moins de {args.distance_min:.1f} m) ; recul {'permis' if args.reculer else 'interdit'}"
         + ("" if args.armer else " ; ESSAI À BLANC (ajoutez --armer pour que le robot bouge)"))
    vitesse_lin = VITESSE_LIN
    if args.armer:
        pont = None
        for _ in range(30):
            pont = ros.etat_pont()
            if pont:
                break
            time.sleep(0.1)
        if pont is None:
            raise Erreur("le pont ne répond pas sur /pont/etat : lancez-le (voir g1-mire --help), "
                         "et source ~/robot-g1/setup/robot.sh dans ce terminal")
        vitesse_lin = max(vitesse_lin, float((pont.get("minimums") or {}).get("vitesse_min_lin") or 0.0))
    vigie = Vigie(oeil)
    etat = {"tourne": False, "marche": 0}
    recule = 0.0
    dernier_texte, t_texte = None, 0.0
    debut = time.monotonic()
    try:
        while time.monotonic() - debut < args.duree:
            s, info = vigie.lire()
            vx, wz, etat, texte = consigne_suivi(s, etat, args.distance, args.distance_min, args.reculer,
                                                 recule, vitesse_lin)
            if s is None:
                texte = f"{texte} ({info})"
            if args.armer:
                pont = ros.etat_pont()
                if pont is None or pont.get("etat") not in ETATS_PONT_OK or pont.get("verrou"):
                    etat_pont = "absent" if pont is None else pont.get("etat")
                    detail = f" : {pont.get('message', '')}" if pont else ""
                    raise Erreur(f"le pont n'est pas prêt ({etat_pont}{detail}) : le suivi s'arrête")
                ros.envoyer(vx, 0.0, wz)
                if vx < 0:
                    recule += abs(vx) * 0.1 * (ATTEINTE_LIN / VITESSE_LIN)
            if texte != dernier_texte and time.monotonic() - t_texte > 0.5 or time.monotonic() - t_texte > 3.0:
                dire(texte)
                dernier_texte, t_texte = texte, time.monotonic()
            time.sleep(0.1)
        dire(f"fin du suivi ({args.duree:.0f} s)")
        return 0
    finally:
        if ros:
            ros.arreter()
        vigie.fermer()
        source.fermer()
        if ros:
            ros.fermer()


def page_mire(cote_mm, dpi=300.0):
    """La feuille A4 paysage de la mire (image en niveaux de gris, dpi points par pouce)."""
    cv2 = _cv2()
    px_mm = dpi / 25.4
    l_mm, h_mm = 297.0, 210.0
    page = np.full((int(round(h_mm * px_mm)), int(round(l_mm * px_mm))), 255, np.uint8)
    largeur, hauteur = taille_mire_mm(cote_mm)
    if largeur > l_mm - 20 or hauteur > h_mm - 40:
        raise Erreur(f"--cote {cote_mm:.0f} : la mire ({largeur:.0f} × {hauteur:.0f} mm) ne tient pas sur une "
                     "feuille A4 paysage ; 75 mm au plus")
    dictionnaire = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    cote_px = int(round(cote_mm * px_mm))
    x0 = (page.shape[1] - largeur * px_mm) / 2.0
    y0 = (page.shape[0] - hauteur * px_mm) / 2.0 - 8 * px_mm
    for r, ligne in enumerate(IDS_ORIGINE):
        for c, ident in enumerate(ligne):
            x = int(round(x0 + c * cote_mm * (1 + ECART_X) * px_mm))
            y = int(round(y0 + r * cote_mm * (1 + ECART_Y) * px_mm))
            page[y:y + cote_px, x:x + cote_px] = cv2.aruco.generateImageMarker(dictionnaire, ident, cote_px)
    bas = int(round(y0 + hauteur * px_mm + 12 * px_mm))
    gauche = int(round(x0))
    cent = int(round(100 * px_mm))
    cv2.line(page, (gauche, bas), (gauche + cent, bas), 0, 4)
    for x in (gauche, gauche + cent):
        cv2.line(page, (x, bas - 20), (x, bas + 20), 0, 4)
    lignes = (f"Mire ORIGINE (ArUco 4x4_50, 17 15 13 / 18 16 14) - carre noir : {cote_mm:.0f} mm",
              "Imprimer a 100 % (taille reelle), puis mesurer un carre noir et le donner a --cote.",
              "Trait ci-dessus : 100 mm.")
    for i, texte in enumerate(lignes):
        cv2.putText(page, texte, (gauche, bas + int((12 + 9 * i) * px_mm)), cv2.FONT_HERSHEY_SIMPLEX,
                    1.6, 0, 3, cv2.LINE_AA)
    return page


def commande_imprimer(args):
    if args.lieu:
        return commande_imprimer_lieu(args)
    if args.salle:
        raise Erreur("--salle va avec --lieu (les mires des points d'un lieu)")
    from PIL import Image
    cote = COTE_DEFAUT_MM if args.cote is None else args.cote
    page = page_mire(cote)
    largeur, hauteur = taille_mire_mm(cote)
    sortie = Path(args.sortie or "~/mire_origine.pdf").expanduser()
    Image.fromarray(page).save(sortie, "PDF", resolution=300.0)
    dire(f"mire écrite : {sortie} (A4 paysage, carrés de {cote:.0f} mm, mire de {largeur:.0f} × {hauteur:.0f} mm)")
    return 0


def _lieu_des_mires(texte):
    """Le lieu chargé (chemin ou id), ou Erreur en français."""
    import atelier
    from atelier.lieu import ErreurLieu, charger_lieu
    dossier = atelier.chemin_lieu(texte)
    if not (dossier / "lieu.yaml").is_file():
        raise Erreur(f"le lieu « {texte} » n'existe pas ({dossier}) ; g1-lieu liste montre les lieux")
    try:
        return charger_lieu(dossier)
    except ErreurLieu as e:
        raise Erreur(f"le lieu « {texte} » a un fichier invalide : {'; '.join(e.erreurs[:3])}") from None


def commande_imprimer_lieu(args):
    """Les mires des points d'un lieu (vague 7, section 14.3) : le même PDF que GET /api/lieux/{id}/mires.pdf."""
    from atelier.mires import nom_fichier, pdf_mires, salles_a_mire
    if args.cote is not None:
        raise Erreur("--cote ne va pas avec --lieu : le côté de chaque mire se règle dans le panneau de son point")
    lieu = _lieu_des_mires(args.lieu)
    salles = args.salle or None
    try:
        choisies = salles_a_mire(lieu, salles)
        contenu = pdf_mires(lieu, salles)
    except ValueError as e:
        raise Erreur(str(e)) from None
    nom = nom_fichier(lieu.id, salles[0] if salles and len(salles) == 1 else None)
    sortie = Path(args.sortie or f"~/{nom}").expanduser()
    sortie.write_bytes(contenu)
    numeros = ", ".join(f"n° {s.mire['numero']} ({s.nom})" for s in choisies)
    if len(choisies) == 1:
        dire(f"mire écrite : {sortie} (1 page A4 : {numeros}) ; imprimez-la à 100 % (taille réelle)")
    else:
        dire(f"mires écrites : {sortie} ({len(choisies)} pages A4 : {numeros}) ; imprimez-les à 100 % (taille réelle)")
    return 0


def _pose_texte(p):
    return f"{p['x']:6.2f} {p['y']:6.2f} {math.degrees(p['theta']):5.0f}°".replace(".", ",")


def commande_mires(args):
    """La liste des mires d'un lieu (vague 7, section 14.3)."""
    from atelier.mires import liste_mires
    lieu = _lieu_des_mires(args.lieu)
    r = liste_mires(lieu)
    if not r["mires"]:
        dire(f"le lieu « {lieu.nom} » n'a pas encore de mire (Atelier : choisissez un point, puis Placer › Mire "
             "ArUco)")
        return 0
    print(f"Mires du lieu « {lieu.nom} » ({len(r['mires'])}) ; prochain numéro libre : {r['prochain_numero']}")
    print(f"{'n°':>3}  {'point':<22} {'montage':<13} {'arrêt':<20} {'arrivée (x, y, cap)':<22} "
          f"{'arrêt (x, y, cap)':<22} vue depuis le point")
    for x in r["mires"]:
        m = x["mire"]
        montage = "sol" if m["montage"] == "sol" else f"mur ({m['hauteur_m'] * 100:.0f} cm)"
        if m["arret"] == "lie":
            arret = "sur la mire" if m["distance_m"] < 0.005 else f"lié, {m['distance_m']:.2f} m".replace(".", ",")
            arret += "" if m["sens"] == "face" else " (dos)"
        else:
            arret = "libre (au point)"
        vue = "oui" if x["visible"] else f"non : {x['raison']}"
        nom = x["nom"] + (" ★" if x["principal"] else "")
        print(f"{m['numero']:>3}  {nom[:22]:<22} {montage:<13} {arret:<20} {_pose_texte(x['poses']['arrivee']):<22} "
              f"{_pose_texte(x['poses']['arret']):<22} {vue}")
        if x["poses"]["aveugle_m"] > 0:
            print(f"{'':5}fin à l'aveugle : {x['poses']['aveugle_m']:.2f} m".replace(".", ","))
    return 0


def analyseur():
    p = argparse.ArgumentParser(prog="g1-mire", description=__doc__.split("\n\n")[0].strip(),
                                formatter_class=argparse.RawDescriptionHelpFormatter, epilog="""
Avant « aller --armer » : robot debout en marche normale, télécommande en main, 2 m libres autour,
le pont lancé dans un autre terminal (après source ~/robot-g1/setup/robot.sh), par exemple :
  ros2 run g1_bridge pont --ros-args -p exiger_reperage:=false -p vitesse_min_lin:=0.12 \\
      -p vitesse_min_rot:=0.2 -p vx_max:=0.2 -p vy_max:=0.2 -p wz_max:=0.3
et l'image de la caméra de poitrine (g1-jetson demarrer --veille, See3CAM branchée sur le Jetson),
ou --camera tete.""")
    sous = p.add_subparsers(dest="commande", required=True)
    for nom, aide in (("voir", "voir la mire et la position du robot (rien ne bouge)"),
                      ("aller", "se placer devant la mire (essai à blanc sans --armer)"),
                      ("suivre", "suivre une mire tenue à la main (essai à blanc sans --armer)")):
        s = sous.add_parser(nom, help=aide)
        s.add_argument("--camera", default="tete", help="tete (défaut), poitrine, N, /dev/…, image.png")
        s.add_argument("--cote", type=float, default=COTE_DEFAUT_MM, help="côté d'un carré noir, en mm (mesuré)")
        s.add_argument("--lieu", default=None, help="lieu dont camera.yaml donne la position de la caméra")
        s.add_argument("--calibration", default=None, help="étalonnage de la caméra (.npz : K, dist, image_size)")
        s.add_argument("--champ", type=float, default=None, help="champ de vision horizontal (°) sans étalonnage")
        s.add_argument("--distance", type=float, default=SUIVI_DISTANCE if nom == "suivre" else 1.0,
                       help="distance voulue à la mire, en m (défaut 1, et 1,2 pour suivre)")
        s.add_argument("--sol", action="store_true", help="mire posée au sol")
        s.add_argument("--camera-z", type=float, default=None,
                       help="hauteur de la caméra (m), à la place de camera.yaml")
        s.add_argument("--camera-tangage", type=float, default=None,
                       help="inclinaison de la caméra (°, > 0 = vers le bas), à la place de camera.yaml")
        if nom == "voir":
            s.add_argument("--duree", type=float, default=30.0, help="durée de l'affichage, en s")
        elif nom == "suivre":
            s.add_argument("--armer", action="store_true", help="le robot bouge vraiment")
            s.add_argument("--distance-min", type=float, default=SUIVI_DISTANCE_MIN,
                           help="jamais plus près que cela, en m (défaut 0,8)")
            s.add_argument("--reculer", action="store_true",
                           help="reculer si la mire s'approche trop (1 m au plus) ; sinon il s'arrête")
            s.add_argument("--duree", type=float, default=SUIVI_DUREE_S, help="durée du suivi, en s (défaut 300)")
        else:
            s.add_argument("--armer", action="store_true", help="le robot bouge vraiment")
            s.add_argument("--tolerance", type=float, default=TOLERANCE_POS * 100, help="cm (défaut 12)")
            s.add_argument("--tolerance-angle", type=float, default=math.degrees(TOLERANCE_ANGLE),
                           help="degrés (défaut 5)")
    s = sous.add_parser("imprimer", help="la mire « origine » (A4 paysage), ou avec --lieu les mires des points")
    s.add_argument("--cote", type=float, default=None, help="mire « origine » : côté d'un carré noir, en mm (70)")
    s.add_argument("--lieu", default=None, help="les mires des points de ce lieu (chemin ou id), une page A4 chacune")
    s.add_argument("--salle", action="append", default=None,
                   help="avec --lieu : seulement la mire de ce point (id ; peut se répéter)")
    s.add_argument("--sortie", default=None,
                   help="fichier PDF (défaut : ~/mire_origine.pdf, ou ~/mires_<lieu>.pdf avec --lieu)")
    s = sous.add_parser("mires", help="la liste des mires des points d'un lieu")
    s.add_argument("--lieu", required=True, help="le lieu (chemin ou id)")
    return p


def main(argv=None):
    args = analyseur().parse_args(argv)
    try:
        if args.commande == "imprimer":
            return commande_imprimer(args)
        if args.commande == "mires":
            return commande_mires(args)
        if args.commande == "voir":
            return commande_voir(args)
        if args.commande == "suivre":
            return commande_suivre(args)
        return commande_aller(args)
    except Erreur as e:
        dire(f"erreur : {e}")
        return 1
    except KeyboardInterrupt:
        dire("arrêté (Ctrl+C) : ordre d'arrêt envoyé au pont")
        return 1


if __name__ == "__main__":
    sys.exit(main())
