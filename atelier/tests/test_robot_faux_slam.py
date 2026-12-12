"""Logique du faux slam_operate de la répétition (FauxSlamJumeau, section 10.6 du plan), sans ROS
ni SDK : 1804 contre la vérité terrain, cartes connues, refus de 1102, arrêt par 1901, et la ligne
de commande g1-slam faux-service --jumeau (refus des options incompatibles).
"""
import json

import pytest

from atelier.lieu import carte_vers_unitree
from atelier.scan import slam_client as sc
from atelier.scan.commande import principal_slam
from atelier.scan.faux_slam import (ERREUR_CARTE, ERREUR_DEROULE, ERREUR_RELOCALISATION, FauxSlamJumeau)

REPERE = (2.5, 10.0, 0.0)


def _faux(repere=REPERE, cartes=("rdc_scan.pcd", "repetition.pcd")):
    return FauxSlamJumeau(repere, cartes)


def _1804(faux, x, y, theta, carte="repetition.pcd"):
    code, texte = faux._traiter(sc.API_RELOCALISER, json.dumps(sc.parametres_relocaliser(x, y, theta, carte)))
    assert code == 0
    return json.loads(texte)


def test_cartes_connues():
    faux = _faux()
    assert faux.cartes == {"/home/unitree/rdc_scan.pcd", "/home/unitree/repetition.pcd"}
    faux.reinitialiser()
    assert "/home/unitree/repetition.pcd" in faux.cartes      # gardées après une remise à zéro


def test_1804_sans_verite_terrain():
    faux = _faux()
    r = _1804(faux, 0.0, 0.0, 0.0)
    assert r["succeed"] is False and r["errorCode"] == ERREUR_DEROULE and "g1_jumeau" in r["info"]
    assert faux.mode == "repos"


def test_1804_a_la_bonne_place():
    faux = _faux()
    faux.deplacement.noter(12.0, (2.6, 10.1, 0.1))
    r = _1804(faux, 0.0, 0.0, 0.0)
    assert r["succeed"] is True and faux.mode == "relocalise"
    assert faux.carte == "/home/unitree/repetition.pcd"
    # la position est la vérité, exprimée dans le repère d'Unitree ; 1804 ne téléporte pas le robot
    assert faux.position() == pytest.approx(carte_vers_unitree((2.6, 10.1, 0.1), REPERE))
    assert faux.deplacement.verite()[1] == (2.6, 10.1, 0.1)


@pytest.mark.parametrize("pose", [(1.2, 0.0, 0.0), (0.0, 0.0, 0.6)])
def test_1804_trop_loin_refuse(pose):
    faux = _faux()
    faux.deplacement.noter(12.0, REPERE)
    _1804(faux, 0.0, 0.0, 0.0)
    assert faux.mode == "relocalise"
    r = _1804(faux, *pose)
    assert r["succeed"] is False and r["errorCode"] == ERREUR_RELOCALISATION
    assert "pas à la position donnée" in r["info"]
    assert faux.mode == "repos" and faux.carte is None      # plus de relocalisation publiée


def test_1804_repere_tourne():
    """Variante B du critère 18 : repère (3 ; 9 ; 0,5), robot au départ (2,5 ; 10 ; 0)."""
    faux = _faux(repere=(3.0, 9.0, 0.5))
    faux.deplacement.noter(12.0, (2.5, 10.0, 0.0))
    assert _1804(faux, 0.0, 0.0, 0.0)["errorCode"] == ERREUR_RELOCALISATION
    u = carte_vers_unitree((2.5, 10.0, 0.0), (3.0, 9.0, 0.5))
    assert _1804(faux, *u)["succeed"] is True


def test_carte_inconnue_1102_et_1901():
    faux = _faux()
    faux.deplacement.noter(12.0, REPERE)
    assert _1804(faux, 0.0, 0.0, 0.0, carte="autre.pcd")["errorCode"] == ERREUR_CARTE
    _1804(faux, 0.0, 0.0, 0.0)
    code, texte = faux._traiter(sc.API_ALLER, json.dumps(sc.parametres_aller(1.0, 0.0, 0.0)))
    r = json.loads(texte)
    assert r["succeed"] is False and r["errorCode"] == ERREUR_DEROULE and "Nav2" in r["info"]
    code, texte = faux._traiter(sc.API_ARRETER, json.dumps(sc.parametres_vides()))
    assert json.loads(texte)["succeed"] and faux.mode == "repos"
    # le déplacement ne publie jamais de vitesse
    faux.deplacement.commander(1.0, 0.0, 0.0, 0.1)
    assert faux.deplacement.verite()[1] == REPERE


def test_commande_jumeau_refuse_les_options_incompatibles(capsys):
    assert principal_slam(["faux-service", "--jumeau"]) == 2
    assert "--lieu" in capsys.readouterr().out
    assert principal_slam(["faux-service", "--jumeau", "--lieu", "demo", "--gazebo"]) == 2
    assert "ne se combine pas" in capsys.readouterr().out


def test_commande_jumeau_lieu_inconnu(capsys, tmp_path):
    assert principal_slam(["faux-service", "--jumeau", "--lieu", str(tmp_path / "nulle_part")]) == 1
    assert "Erreur dans le lieu" in capsys.readouterr().out


# ---------------------------------------------------------------- vague 7 : le décalage d'essai (section 14.4 du plan)

def test_lire_le_decalage_d_essai():
    from atelier.scan.faux_slam import lire_decalage
    assert lire_decalage('{"x": 0.3, "y": -0.2, "theta": 0.087}') == (0.3, -0.2, 0.087)
    assert lire_decalage("{}") == (0.0, 0.0, 0.0) and lire_decalage('{"y": 1}') == (0.0, 1.0, 0.0)
    for faux in ("pas du json", "[1, 2]", '{"x": "a"}', '{"z": 1}', '{"x": 9.0}', '{"theta": 4}', '{"x": true}'):
        with pytest.raises(ValueError):
            lire_decalage(faux)


def test_decalage_de_la_relocalisation_puis_remis_a_zero_par_1804():
    """Le frontal ROS 2 ajoute le décalage à la relocalisation publiée ; un 1804 réussi (pose annoncée à la vérité)
    le remet à zéro ; un 1804 trop loin de la vérité est toujours refusé."""
    pytest.importorskip("rclpy")
    pytest.importorskip("unitree_api.msg")
    from builtin_interfaces.msg import Time
    from std_msgs.msg import String
    from unitree_api.msg import Request
    from atelier.lieu import quaternion_vers_cap, unitree_vers_carte
    from atelier.scan.faux_slam import FrontalRos
    faux = _faux()
    frontal = FrontalRos(faux, bavard=False)
    publies = []
    frontal._mettre_en_file = lambda publieur, msg: publies.append((publieur, msg))
    try:
        verite = (21.0, 13.0, 1.5708)
        faux.deplacement.noter(1.0, verite)
        frontal._verites.append((1.0, verite, Time(sec=1)))

        def requete_1804(pose_carte):
            r = Request()
            r.header.identity.id, r.header.identity.api_id = 7, sc.API_RELOCALISER
            u = carte_vers_unitree(pose_carte, REPERE)
            r.parameter = json.dumps(sc.parametres_relocaliser(u[0], u[1], u[2], "repetition.pcd"))
            frontal._sur_requete(r)

        def derniere_pose():
            publies.clear()
            frontal._publier()
            odom = next(m for p, m in publies if p is frontal._pub_reloc)
            p = odom.pose.pose
            return unitree_vers_carte((p.position.x, p.position.y, quaternion_vers_cap(p.orientation)), REPERE)

        requete_1804(verite)
        assert faux.mode == "relocalise"
        assert derniere_pose() == pytest.approx(verite, abs=1e-6)
        frontal._sur_decalage(String(data='{"x": 0.3, "y": -0.2, "theta": 0.087}'))
        assert derniere_pose() == pytest.approx((21.3, 12.8, 1.5708 + 0.087), abs=1e-6)
        frontal._sur_decalage(String(data="n'importe quoi"))                  # refusé : le décalage reste
        assert frontal.decalage == (0.3, -0.2, 0.087)
        requete_1804((22.6, 13.0, 1.5708))                                    # 1,6 m de la vérité : refusé
        assert faux.mode == "repos" and frontal.decalage == (0.3, -0.2, 0.087)
        requete_1804((21.02, 12.99, 1.56))                                    # près de la vérité : relocalisé
        assert faux.mode == "relocalise" and frontal.decalage == (0.0, 0.0, 0.0)
        assert derniere_pose() == pytest.approx(verite, abs=1e-6)
        frontal._sur_decalage(String(data='{"x": 1.5}'))
        frontal._sur_decalage(String(data="{}"))
        assert derniere_pose() == pytest.approx(verite, abs=1e-6)
    finally:
        frontal.fermer()
