"""
Tests de outils/mire.py (g1-mire) : géométrie de la mire « origine », pose vue par une caméra
virtuelle, passage au repère du robot, choix des pas et refus. Sans ROS ni robot : les images sont
fabriquées par projection de la feuille imprimée (page_mire) avec une pose connue.
"""
import math

import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")
if not hasattr(cv2, "aruco") or not hasattr(cv2.aruco, "generateImageMarker"):
    pytest.skip("OpenCV sans ArUco récent : lancer avec .venv-projet", allow_module_level=True)

from outils import mire as M  # noqa: E402

DPI = 300.0
PX_MM = DPI / 25.4


def test_points_mire_centres_et_ecarts():
    pts = M.points_mire(0.067)
    assert sorted(pts) == [13, 14, 15, 16, 17, 18]
    tous = np.vstack(list(pts.values()))
    assert np.allclose(tous[:, :2].mean(axis=0), 0.0, atol=1e-9)
    assert np.allclose(tous[:, 2], 0.0)
    # 17 en haut à gauche, 13 en haut à droite : pas horizontal = côté + 17,5 mm
    assert pts[15][0, 0] - pts[17][0, 0] == pytest.approx(0.067 + 0.0175)
    assert pts[18][0, 1] - pts[17][0, 1] == pytest.approx(0.067 + 0.0185)
    largeur, hauteur = M.taille_mire_mm(67.0)
    assert largeur == pytest.approx(3 * 67 + 2 * 17.5)
    assert hauteur == pytest.approx(2 * 67 + 18.5)


def test_la_feuille_imprimee_contient_les_six_marqueurs():
    page = M.page_mire(70.0)
    vus = M.detecter(page)
    assert sorted(vus) == [13, 14, 15, 16, 17, 18]
    cote_px = np.mean(np.linalg.norm(vus[17] - np.roll(vus[17], 1, axis=0), axis=1))
    assert cote_px / PX_MM == pytest.approx(70.0, abs=0.5)


def test_une_mire_trop_grande_est_refusee():
    with pytest.raises(M.Erreur):
        M.page_mire(90.0)


def _centre_mire_sur_la_page(cote_mm):
    """Position (px) du centre des six marqueurs sur la page de page_mire."""
    page = M.page_mire(cote_mm)
    vus = M.detecter(page)
    return np.vstack(list(vus.values())).mean(axis=0), page


def _vue(R_cm, t_cm, K, cote_mm=70.0, taille=(1280, 720)):
    """Image vue par la caméra (K) quand la mire est en (R_cm, t_cm) dans son repère optique."""
    centre, page = _centre_mire_sur_la_page(cote_mm)
    # page (px) → repère de la mire (m) : origine au centre des six marqueurs, X à droite, Y vers le bas
    S = np.array([[1 / (PX_MM * 1000), 0, -centre[0] / (PX_MM * 1000)],
                  [0, 1 / (PX_MM * 1000), -centre[1] / (PX_MM * 1000)],
                  [0, 0, 1]])
    H = K @ np.column_stack([R_cm[:, 0], R_cm[:, 1], t_cm]) @ S
    return cv2.warpPerspective(page, H, taille, flags=cv2.INTER_AREA, borderValue=255)


def _rot_y(a):
    return np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])


def test_pose_de_face_a_1_metre():
    K, dist = M.intrinseques(1280, 720, 90.0)
    R = np.eye(3)                       # mire face à la caméra, X à droite, Y vers le bas
    t = np.array([0.05, -0.02, 1.0])
    image = _vue(R, t, K)
    pose = M.pose_mire(M.detecter(image), K, dist, 0.070)
    assert pose is not None and pose["marqueurs"] == 6
    assert pose["erreur_px"] < 1.0
    assert np.allclose(pose["t"], t, atol=0.01)
    assert np.degrees(math.acos(np.clip(pose["R"][:, 2] @ R[:, 2], -1, 1))) < 1.5


def test_pose_de_biais():
    K, dist = M.intrinseques(1280, 720, 90.0)
    R = _rot_y(math.radians(25))
    t = np.array([-0.2, 0.05, 1.4])
    pose = M.pose_mire(M.detecter(_vue(R, t, K)), K, dist, 0.070)
    assert pose is not None
    assert np.linalg.norm(pose["t"] - t) < 0.02
    assert np.degrees(math.acos(np.clip(pose["R"][:, 2] @ R[:, 2], -1, 1))) < 2.0


def test_mauvais_cote_donne_une_distance_fausse_en_proportion():
    """--cote faux de 10 % : la distance l'est aussi (c'est pourquoi on mesure la feuille)."""
    K, dist = M.intrinseques(1280, 720, 90.0)
    t = np.array([0.0, 0.0, 1.0])
    pose = M.pose_mire(M.detecter(_vue(np.eye(3), t, K)), K, dist, 0.077)
    assert pose["t"][2] == pytest.approx(1.1, rel=0.02)


def test_moins_de_deux_marqueurs_rien():
    K, dist = M.intrinseques(1280, 720, 90.0)
    vus = M.detecter(_vue(np.eye(3), np.array([0.0, 0.0, 1.0]), K))
    seul = {17: vus[17]}
    assert M.pose_mire(seul, K, dist, 0.070) is None


def test_intrinseques_depuis_un_etalonnage_mis_a_l_echelle(tmp_path):
    f = tmp_path / "calib.npz"
    np.savez(f, K=np.array([[1000.0, 0, 960], [0, 1000.0, 540], [0, 0, 1]]), dist=np.zeros((1, 5)),
             image_size=np.array([1920, 1080]))
    K, dist = M.intrinseques(640, 360, calibration=str(f))
    assert K[0, 0] == pytest.approx(1000 / 3)
    assert K[0, 2] == pytest.approx(320)
    assert dist.shape == (5,)


# ---------------------------------------------------------------- repère du robot

def _vue_depuis_le_robot(position_camera, R_rm, t_rm, K):
    """Image de la mire posée en (R_rm, t_rm) dans base_link, vue par la caméra du robot."""
    R_rc, t_rc = M.camera_dans_robot(position_camera)
    R_cm = R_rc.T @ R_rm
    t_cm = R_rc.T @ (t_rm - t_rc)
    return _vue(R_cm, t_cm, K)


def _mire_au_mur(x, y, z, lacet_deg):
    """Mire collée à un mur, face au robot, tournée de lacet autour de la verticale. Son Z (dans la
    feuille) pointe à l'opposé du robot ; son Y vers le bas."""
    a = math.radians(lacet_deg)
    z_mire = np.array([math.cos(a), math.sin(a), 0.0])          # dans la feuille, loin du robot
    y_mire = np.array([0.0, 0.0, -1.0])                         # vers le bas
    x_mire = np.cross(y_mire, z_mire)
    return np.column_stack([x_mire, y_mire, z_mire]), np.array([x, y, z])


POSITION_SEE3CAM = {"x": 0.08, "y": 0.0, "z": 1.10, "roulis": 0.0, "tangage": -0.21, "lacet": 0.0}


def test_camera_dans_robot_regarde_devant():
    R, t = M.camera_dans_robot({"x": 0.1, "z": 1.0})
    assert np.allclose(R @ np.array([0, 0, 1.0]), [1, 0, 0])     # z optique = devant
    assert np.allclose(R @ np.array([1.0, 0, 0]), [0, -1, 0])    # x optique = à droite
    R, _ = M.camera_dans_robot({"tangage": math.radians(20)})
    assert (R @ np.array([0, 0, 1.0]))[2] < 0                     # tangage > 0 : regarde vers le bas


def test_situation_mire_au_mur_droit_devant():
    R_rm, t_rm = _mire_au_mur(1.5, 0.0, 1.2, 0.0)
    s = M.situation(R_rm, t_rm, 1.0)
    assert s["distance_mire"] == pytest.approx(1.5)
    assert s["cible_x"] == pytest.approx(0.5)
    assert s["cible_y"] == pytest.approx(0.0, abs=1e-9)
    assert s["cible_angle"] == pytest.approx(0.0, abs=1e-9)


def test_situation_mire_tournee_et_decalee():
    R_rm, t_rm = _mire_au_mur(1.6, 0.4, 1.2, 20.0)
    s = M.situation(R_rm, t_rm, 1.0)
    a = math.radians(20)
    assert s["cible_x"] == pytest.approx(1.6 - math.cos(a))
    assert s["cible_y"] == pytest.approx(0.4 - math.sin(a))
    assert s["cible_angle"] == pytest.approx(a)


def test_de_l_image_a_la_cible_dans_le_repere_du_robot():
    """De bout en bout : mire au mur à 1,6 m, 0,3 m à gauche, tournée de 10° ; caméra de poitrine
    inclinée de 12° vers le haut ; la cible calculée depuis l'image est juste à 3 cm et 1,5° près."""
    K, dist = M.intrinseques(1280, 720, 90.0)
    R_rm, t_rm = _mire_au_mur(1.6, 0.3, 1.25, 10.0)
    image = _vue_depuis_le_robot(POSITION_SEE3CAM, R_rm, t_rm, K)
    pose = M.pose_mire(M.detecter(image), K, dist, 0.070)
    assert pose is not None
    R, t = M.mire_dans_robot(pose, POSITION_SEE3CAM)
    vu = M.situation(R, t, 1.0)
    vrai = M.situation(R_rm, t_rm, 1.0)
    assert math.hypot(vu["cible_x"] - vrai["cible_x"], vu["cible_y"] - vrai["cible_y"]) < 0.03
    assert abs(math.degrees(M.angle_norme(vu["cible_angle"] - vrai["cible_angle"]))) < 1.5


def test_situation_mire_au_sol():
    # mire à plat 1,2 m devant, son haut vers l'avant (loin du robot) : X à droite = -y, Y vers le bas
    # de la feuille = vers le robot (-x), Z dans la feuille = vers le bas
    R_rm = np.column_stack([[0, -1.0, 0], [-1.0, 0, 0], [0, 0, -1.0]])
    s = M.situation(R_rm, np.array([1.2, 0.0, 0.0]), 0.8, sol=True)
    assert s["cible_x"] == pytest.approx(0.4)
    assert s["cible_angle"] == pytest.approx(0.0, abs=1e-9)


def test_mediane_des_angles_autour_de_pi():
    liste = [{"mire_x": 1, "mire_y": 0, "distance_mire": 1, "cible_x": 0, "cible_y": 0,
              "cible_angle": a} for a in (math.pi - 0.01, -math.pi + 0.01, math.pi - 0.02)]
    m = M.mediane_situations(liste)
    assert abs(abs(m["cible_angle"]) - math.pi) < 0.03


# ---------------------------------------------------------------- les pas

def _s(dx=0.0, dy=0.0, da=0.0, mire_x=1.5, mire_y=0.0):
    return {"cible_x": dx, "cible_y": dy, "cible_angle": da, "mire_x": mire_x, "mire_y": mire_y,
            "distance_mire": math.hypot(mire_x, mire_y)}


def test_arrive_dans_la_tolerance():
    assert M.prochain_pas(_s(0.05, -0.05, math.radians(3))) is None


def test_tourner_d_abord():
    pas = M.prochain_pas(_s(0.5, 0.3, math.radians(-20)))
    assert pas["quoi"] == "tourner" and pas["wz"] < 0
    assert pas["vx"] == 0 and pas["vy"] == 0
    assert pas["duree"] == pytest.approx(math.radians(20) / M.ATTEINTE_ROT)


def test_puis_l_axe_le_plus_loin_un_seul_a_la_fois():
    pas = M.prochain_pas(_s(0.4, 0.2, 0.0))
    assert pas["quoi"] == "avancer" and pas["vy"] == 0 and pas["wz"] == 0
    assert pas["vx"] == pytest.approx(M.VITESSE_LIN)
    assert pas["duree"] == pytest.approx((0.4 - M.GLISSE_LIN) / M.ATTEINTE_LIN)
    pas = M.prochain_pas(_s(0.1, -0.4, 0.0))
    assert pas["quoi"] == "decaler" and pas["vy"] < 0 and pas["vx"] == 0
    pas = M.prochain_pas(_s(-0.3, 0.0, 0.0))
    assert pas["quoi"] == "reculer" and pas["vx"] < 0


def test_durees_bornees():
    assert M.prochain_pas(_s(0.14, 0.0, 0.0))["duree"] == pytest.approx(M.PAS_MIN_S)
    assert M.prochain_pas(_s(3.0, 0.0, 0.0))["duree"] == pytest.approx(M.PAS_MAX_S)
    assert M.prochain_pas(_s(0, 0, math.radians(170)))["duree"] == pytest.approx(M.PAS_MAX_S)


def test_vitesses_au_dessus_des_seuils_mesures():
    """Le 10/11 : rien sous 0,12 m/s ni sous 0,15 rad/s ; chaque pas reste au-dessus."""
    assert M.VITESSE_LIN >= 0.12 and M.VITESSE_ROT >= 0.2
    pas = M.prochain_pas(_s(0.5, 0.0, 0.0), vitesse_lin=0.2)
    assert pas["vx"] == pytest.approx(0.2)


def test_refus_trop_pres_trop_loin_recul():
    assert "trop près" in M.refus(_s(mire_x=0.4), None)
    assert "trop loin" in M.refus(_s(mire_x=4.5), None, depart=True)
    assert M.refus(_s(mire_x=4.5), None, depart=False) is None
    recul = M.prochain_pas(_s(-0.5, 0.0, 0.0))
    assert M.refus(_s(), recul, recule_m=0.0) is None
    assert "reculer" in M.refus(_s(), recul, recule_m=0.5)
    avance = {"quoi": "avancer", "ecart": 0.9, "vx": 0.15, "vy": 0, "wz": 0, "duree": 1}
    assert "trop près" in M.refus(_s(mire_x=1.0), avance)


def test_textes_en_francais():
    assert "gauche" in M.texte_pas(M.prochain_pas(_s(0, 0, math.radians(30))))
    assert "droite" in M.texte_pas(M.prochain_pas(_s(0, -0.5, 0)))
    assert "mire à 1.50 m" in M.texte_situation(_s(0.5, 0, 0), 1.0)


def test_position_de_la_camera_et_corrections():
    class A:
        camera = "poitrine"
        camera_z = None
        camera_tangage = None
    camera = {"camera": {"position": dict(POSITION_SEE3CAM)}}
    assert M.position_camera(camera, A())["z"] == pytest.approx(1.10)
    A.camera_z, A.camera_tangage = 1.0, -10.0
    p = M.position_camera(camera, A())
    assert p["z"] == pytest.approx(1.0) and p["tangage"] == pytest.approx(math.radians(-10))
    A.camera, A.camera_z, A.camera_tangage = "tete", None, None
    assert M.position_camera(camera, A())["tangage"] > 0       # la tête regarde vers le bas


# ---------------------------------------------------------------- suivre une mire tenue à la main

def _vue_suivi(d, angle_deg):
    a = math.radians(angle_deg)
    return {"mire_x": d * math.cos(a), "mire_y": d * math.sin(a), "distance_mire": d,
            "cible_x": 0.0, "cible_y": 0.0, "cible_angle": 0.0}


REPOS = {"tourne": False, "marche": 0}


def test_suivi_mire_perdue_arret():
    vx, wz, etat, texte = M.consigne_suivi(None, {"tourne": True, "marche": 1})
    assert (vx, wz) == (0.0, 0.0) and etat == REPOS and "perdue" in texte


def test_suivi_avance_vers_une_mire_loin_et_s_arrete_avant():
    vx, wz, etat, _ = M.consigne_suivi(_vue_suivi(2.0, 0), REPOS)
    assert vx == pytest.approx(M.SUIVI_VITESSE_LOIN) and wz == 0 and etat["marche"] == 1
    vx, _, etat, _ = M.consigne_suivi(_vue_suivi(1.35, 0), etat)          # 15 cm de trop : continue
    assert vx == pytest.approx(M.VITESSE_LIN)
    vx, _, etat, _ = M.consigne_suivi(_vue_suivi(1.25, 0), etat)          # 5 cm : s'arrête
    assert vx == 0 and etat["marche"] == 0
    vx, _, etat, _ = M.consigne_suivi(_vue_suivi(1.35, 0), etat)          # à l'arrêt, 15 cm : reste
    assert vx == 0


def test_suivi_tourne_avec_hysteresis():
    _, wz, etat, texte = M.consigne_suivi(_vue_suivi(1.2, 15), REPOS)
    assert wz == pytest.approx(M.VITESSE_ROT) and etat["tourne"] and "gauche" in texte
    _, wz, etat, _ = M.consigne_suivi(_vue_suivi(1.2, 6), etat)
    assert wz > 0                                                           # continue jusqu'à 4°
    _, wz, etat, _ = M.consigne_suivi(_vue_suivi(1.2, 3), etat)
    assert wz == 0 and not etat["tourne"]
    _, wz, _, _ = M.consigne_suivi(_vue_suivi(1.2, -12), etat)
    assert wz < 0


def test_suivi_tourne_sur_place_si_la_mire_est_trop_sur_le_cote():
    vx, wz, _, _ = M.consigne_suivi(_vue_suivi(2.0, 40), REPOS)
    assert vx == 0 and wz > 0
    vx, wz, _, _ = M.consigne_suivi(_vue_suivi(2.0, 20), REPOS)
    assert vx > 0 and wz > 0                                                # avance en tournant


def test_suivi_jamais_trop_pres():
    vx, _, _, texte = M.consigne_suivi(_vue_suivi(0.7, 0), {"tourne": False, "marche": 1})
    assert vx == 0 and "trop près" in texte
    vx, _, _, _ = M.consigne_suivi(_vue_suivi(0.7, 0), REPOS, reculer=True)
    assert vx == pytest.approx(-M.SUIVI_RECUL)
    vx, _, _, _ = M.consigne_suivi(_vue_suivi(0.7, 0), REPOS, reculer=True, recule_m=M.SUIVI_RECUL_MAX)
    assert vx == 0


def test_suivi_recule_seulement_si_permis():
    vx, _, _, _ = M.consigne_suivi(_vue_suivi(0.95, 0), REPOS)              # 25 cm trop près
    assert vx == 0
    vx, _, etat, _ = M.consigne_suivi(_vue_suivi(0.95, 0), REPOS, reculer=True)
    assert vx < 0 and etat["marche"] == -1


def test_suivi_vitesses_au_dessus_des_seuils():
    for d, a in ((2.0, 0), (1.4, 0), (1.2, 20), (0.95, 0)):
        vx, wz, _, _ = M.consigne_suivi(_vue_suivi(d, a), REPOS, reculer=True)
        assert vx == 0 or abs(vx) >= 0.12
        assert wz == 0 or abs(wz) >= 0.2
