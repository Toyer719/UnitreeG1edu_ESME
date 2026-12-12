"""La vision du recalage avec OpenCV ArUco (vague 7, section 14.4 du plan) : agent Recalage.

Images fabriquées par projection de la feuille imprimée (vision.rendre_vue, comme test_mire.py), passées en JPEG
comme celles de la caméra de la tête : la pose du robot tirée de la mire à 2 cm et 1° près (au sol et au mur), le
bon numéro seulement, rien quand la mire sort de l'image ; puis la logique du recalage avec la vraie vision (arrêt
libre avec correction du repérage, arrêt lié sur la mire).
"""
import math

import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")
if not hasattr(cv2, "aruco") or not hasattr(cv2.aruco, "ArucoDetector"):
    pytest.skip("OpenCV sans ArUco récent : lancer avec .venv-projet", allow_module_level=True)

from atelier.lieu import mires as M  # noqa: E402
from atelier.recalage import vision as V  # noqa: E402

from .test_recalage_communs import B204, CDI, Monde, arrivee, avec_mire  # noqa: E402

SOL = {"numero": 3, "montage": "sol", "pose": {"x": 21.0, "y": 13.8, "theta": 1.5708}}
MUR = {"numero": 9, "montage": "mur", "hauteur_m": 0.4, "pose": {"x": 5.0, "y": 2.0, "theta": math.pi}}


def jpeg(image, qualite=80):
    ok, octets = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, qualite])
    assert ok
    return octets.tobytes()


def ecart(a, b):
    d = math.atan2(math.sin(a[2] - b[2]), math.cos(a[2] - b[2]))
    return math.hypot(a[0] - b[0], a[1] - b[1]), abs(math.degrees(d))


@pytest.mark.parametrize("mire,robot", [(SOL, (21.05, 12.98, 1.5)), (SOL, (21.0, 13.0, 1.5708)),
                                        (SOL, (20.85, 13.15, 1.75)), (MUR, (4.0, 2.05, 0.05)), (MUR, (4.4, 2.0, 0.0))])
def test_pose_du_robot_tiree_de_la_mire(mire, robot):
    image = V.decoder_jpeg(jpeg(V.rendre_vue(robot, [mire])))
    assert image.shape == (480, 640)
    v = V.voir_mire(image, mire)
    assert v is not None and v["marqueurs"] == 1 and v["numeros"] == [mire["numero"]]
    pose, erreur = v["candidats"][0]
    d, a = ecart(pose, robot)
    assert d < 0.02 and a < 1.0, (pose, robot)
    assert erreur < 1.0 and v["cote_px"] > 30 and 0.5 < v["distance_m"] < 2.0
    assert len(v["candidats"]) == 2 and v["candidats"][1][1] >= erreur


def test_seul_le_numero_de_la_mire_du_point_compte():
    autre = dict(SOL, numero=4, pose={"x": 21.3, "y": 13.8, "theta": 1.5708})
    image = V.rendre_vue((21.0, 13.0, 1.5708), [autre])
    assert V.voir_mire(image, SOL) is None
    v = V.voir_mire(V.rendre_vue((21.0, 13.0, 1.5708), [autre, dict(SOL, pose={"x": 20.8, "y": 13.8,
                                                                               "theta": 1.5708})]), SOL)
    assert v is not None and v["numeros"] == [3, 4]


def test_rien_quand_la_mire_n_est_pas_dans_l_image():
    assert V.voir_mire(V.rendre_vue((21.0, 13.0, -1.5708), [SOL]), SOL) is None       # dos à la mire
    assert V.voir_mire(V.rendre_vue((21.0, 13.8, 1.5708), [SOL]), SOL) is None        # debout dessus
    assert V.voir_mire(None, SOL) is None
    assert V.decoder_jpeg(b"") is None and V.decoder_jpeg(b"pas une image") is None
    noire = np.zeros((480, 640), np.uint8)
    assert V.voir_mire(noire, SOL) is None


def test_image_plus_grande_que_les_reglages():
    camera = dict(M.camera_tete(), largeur=1280, hauteur=960)
    image = V.rendre_vue((21.0, 13.0, 1.5708), [SOL], camera)
    v = V.voir_mire(image, SOL)                         # réglages en 640 × 480 : K mis à l'échelle de l'image
    d, a = ecart(v["candidats"][0][0], (21.0, 13.0, 1.5708))
    assert d < 0.02 and a < 1.0


def test_recalage_complet_avec_la_vraie_vision():
    salle = avec_mire(B204)
    monde = Monde([salle], arrivee(salle, (0.10, 0.06, math.radians(-8))), decalage=(0.30, -0.20, 0.087),
                  camera="rendue")
    monde.guide = dict(monde.guide, etat="arrive")
    monde.rec.sur_guide_evenement({"version": 1, "code": "arrivee", "texte": "", "salle": "b204"})
    e = monde.fin()
    assert e["etat"] == "fini" and e["reperage_corrige"] is True, e
    assert monde.ecart_a(M.pose_cible(salle))[0] < 0.07 and monde.images_rendues > 10
    assert e["mire_vue"] is not None and e["mire_vue"]["cote_px"] > 30


def test_arret_sur_la_mire_avec_la_vraie_vision():
    salle = avec_mire(CDI, arret="lie", distance_m=0.0)
    monde = Monde([salle], arrivee(salle, (-0.08, 0.05, math.radians(6))), camera="rendue")
    monde.guide = dict(monde.guide, etat="arrive")
    monde.rec.sur_guide_evenement({"version": 1, "code": "arrivee", "texte": "", "salle": "cdi"})
    e = monde.fin()
    assert e["etat"] == "fini" and e["aveugle_m"] >= 0.7, e
    m = salle["mire"]["pose"]
    assert monde.ecart_a((m["x"], m["y"], m["theta"]))[0] < 0.1
