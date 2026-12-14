"""Logique du recalage sur la mire d'un point, à fausse horloge (vague 7, section 14.4 du plan) : agent Recalage.

Sans ROS ni OpenCV : le monde simulé de test_recalage_communs (robot, caméra, guide, pont, relais du repérage).
Déroulé (arrêt libre, correction du repérage, arrêt lié sur la mire avec la fin à l'aveugle, dos à la mire, mire
murale), déclencheurs (arrivée, retour, « Recaler maintenant »), et toutes les règles de sécurité : ARRÊT, verrou,
mode hors marche, robot muet, pont absent, pilotage, nouveau trajet, annulation, mire absente, caméra muette, écart
énorme, robot qui bouge, trop près d'une mire murale, trop de pas, trop long, déplacement maximal ; rien ne repart
seul ; chaque /recalage/etat est conforme (schéma et règles).
"""
import math

import pytest

from atelier.lieu import mires as M
from atelier.lieu import recalage as R
from atelier.lieu import valider_message
from atelier.recalage import logique as LG

from .test_recalage_communs import ACCUEIL, B204, CDI, Monde, arrivee, avec_mire


def conformes(monde):
    """Chaque état publié est conforme au schéma etat_recalage et à ses règles."""
    for e in monde.etats + [monde.rec.etat()]:
        assert valider_message("etat_recalage", e) == [], e


def evenement(monde, code, salle):
    monde.rec.sur_guide_evenement({"version": 1, "code": code, "texte": "", "salle": salle})


def arriver(monde, salle_id, code="arrivee"):
    monde.guide = dict(monde.guide, etat="arrive" if code == "arrivee" else "attente", cible=salle_id)
    evenement(monde, code, salle_id)


def libre_b204():
    return avec_mire(B204)


# ---------------------------------------------------------------- outils de géométrie

def test_composer_inverser_relative():
    a, b = (1.0, 2.0, 0.5), (0.3, -0.2, -0.1)
    c = LG.composer(a, b)
    r = LG.relative(a, c)
    assert r == pytest.approx(b, abs=1e-9)
    assert LG.composer(a, LG.inverser(a)) == pytest.approx((0.0, 0.0, 0.0), abs=1e-9)
    s = LG.situation((0.0, 0.0, math.pi / 2), (0.0, 1.0, math.pi / 2))
    assert s["cible_x"] == pytest.approx(1.0) and s["cible_y"] == pytest.approx(0.0, abs=1e-9)


def test_mediane_des_poses_et_angles_autour_de_pi():
    poses = [(1.0, 2.0, math.pi - 0.01), (1.1, 2.1, -math.pi + 0.01), (0.9, 1.9, math.pi), (5.0, 5.0, math.pi)]
    m = LG.mediane_poses(poses)
    assert m[0] == pytest.approx(1.05) and m[1] == pytest.approx(2.05)
    assert abs(LG.angle(m[2] - math.pi)) < 0.02


def test_choisir_la_solution_de_solvepnp():
    bonne, fausse = ((1.0, 1.0, 0.0), 0.2), ((1.5, 0.8, 0.3), 1.5)
    assert LG.choisir_candidat([fausse, bonne]) == bonne                     # la plus faible erreur
    proche = ((1.5, 0.8, 0.3), 0.3)
    assert LG.choisir_candidat([bonne, proche]) == bonne                     # sans repérage : la meilleure
    assert LG.choisir_candidat([bonne, proche], (1.45, 0.82, 0.3)) == proche   # proches : celle du repérage
    assert LG.choisir_candidat([], (0, 0, 0)) is None


def test_modele_des_pas_aux_minimums_du_pont_et_qui_apprend():
    m = LG.ModelePas("robot")
    m.monter_aux_minimums({"vitesse_min_lin": 0.2, "vitesse_min_rot": 0.3})
    assert m.vitesse_lin == 0.2 and m.vitesse_rot == 0.3
    pas = {"quoi": "avancer", "vx": 0.2, "vy": 0.0, "wz": 0.0, "duree": 2.0, "ecart": 0.5}
    avant = m.rapport_lin
    assert m.apprendre(pas, 0.15 + 0.1 * 2.0)[0] == "rapport"      # atteint 0,1 m/s (rapport 0,5)
    assert m.rapport_lin < avant
    glisse = m.glisse_lin
    assert m.apprendre(dict(pas, duree=0.3), m.atteinte_lin * 0.3 + 0.05)[0] == "glisse"   # court : le glissement
    assert m.glisse_lin == pytest.approx(0.5 * glisse + 0.5 * 0.05)
    assert m.apprendre(pas, None) is None
    tourner = {"quoi": "tourner", "vx": 0.0, "vy": 0.0, "wz": 0.3, "duree": 0.3, "ecart": 0.1}
    m.apprendre(tourner, 5.0)
    assert m.glisse_rot <= LG.GLISSE_MAX[1]                         # jamais plus que le maximum
    with pytest.raises(ValueError):
        LG.ModelePas("fusee")


# ---------------------------------------------------------------- déroulé

def test_arret_libre_place_le_robot_sur_le_point():
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle, (0.12, -0.10, math.radians(12))))
    arriver(monde, "b204")
    e = monde.fin()
    assert e["etat"] == "fini", e
    d, a = monde.ecart_a(M.pose_cible(salle))
    assert d < 0.07 and a < 4.5, (d, a, e)
    assert e["precision"]["m"] <= 0.06 and e["declencheur"] == "arrivee" and e["pas"] >= 1
    assert e["reperage_corrige"] is False                        # écart sous 5 cm : pas de correction
    assert e["message"].startswith("Recalé : le robot est à ")
    etats = [x["etat"] for x in monde.etats]
    assert etats[0] == "observation" and "placement" in etats and "verification" in etats and etats[-1] == "fini"
    assert monde.arrets and not monde.demandes
    assert e["dernier"]["etat"] == "fini" and e["dernier"]["salle"] == "b204"
    conformes(monde)


def test_correction_du_reperage_puis_placement():
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle, (0.08, 0.05, math.radians(-6))), decalage=(0.30, -0.20, 0.087))
    arriver(monde, "b204")
    e = monde.fin()
    assert e["etat"] == "fini", e
    assert len(monde.demandes) == 1
    t, d = monde.demandes[0]
    assert d["id"].startswith("recalage-") and valider_message("demande_reperage", d) == []
    assert e["ecart"]["m"] == pytest.approx(0.36, abs=0.03) and e["reperage_corrige"] is True
    assert "correction" in [x["etat"] for x in monde.etats]
    assert monde.ecart_a(M.pose_cible(salle))[0] < 0.07
    # aucun pas pendant la correction
    fin_correction = next(x for x in monde.etats if x["etat"] == "observation" and x["message"].startswith("Position"))
    assert not [c for c in monde.vitesses_non_nulles() if c[0] < t]
    assert fin_correction
    conformes(monde)


def test_arret_lie_sur_la_mire_avec_la_fin_a_l_aveugle():
    salle = avec_mire(CDI, arret="lie", distance_m=0.0)
    mire = salle["mire"]
    assert M.approche_aveugle(mire) == pytest.approx(0.8)
    monde = Monde([salle], arrivee(salle, (-0.10, 0.06, math.radians(8))))
    arriver(monde, "cdi")
    e = monde.fin()
    assert e["etat"] == "fini", e
    cx, cy, _ = M._pose(mire["pose"])
    d, a = monde.ecart_a((cx, cy, mire["pose"]["theta"]))
    assert d < 0.08 and a < 5, (d, a)
    assert e["aveugle_m"] >= 0.7 and e["cible"]["x"] == pytest.approx(cx, abs=1e-3)
    assert any("sans la voir" in x["message"] for x in monde.etats)
    conformes(monde)


def test_arret_lie_dos_a_la_mire_tourne_a_l_aveugle():
    salle = avec_mire(B204, arret="lie", distance_m=0.8, sens="dos")
    monde = Monde([salle], arrivee(salle, (0.05, 0.0, 0.0)))
    arriver(monde, "b204")
    e = monde.fin()
    assert e["etat"] == "fini", e
    d, a = monde.ecart_a(M.pose_arret_liee(salle["mire"]))
    assert d < 0.08 and a < 5, (d, a)


def test_mire_murale_liee_a_0_6_m_vue_jusqu_au_bout():
    salle = dict(ACCUEIL)
    salle = avec_mire(salle, montage="mur", hauteur_m=0.4, pose={"x": 3.6, "y": 10.0, "theta": math.pi}, arret="lie",
                      distance_m=0.6)
    assert M.approche_aveugle(salle["mire"]) == 0.0
    monde = Monde([salle], arrivee(salle, (-0.12, 0.05, math.radians(5))))
    arriver(monde, "accueil", "retour_arrive")
    e = monde.fin()
    assert e["etat"] == "fini" and e["declencheur"] == "retour" and e["aveugle_m"] == 0.0, e
    assert monde.ecart_a(M.pose_arret_liee(salle["mire"]))[0] < 0.07


def test_robot_plus_lent_que_prevu_le_modele_s_ajuste():
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle, (-0.35, 0.0, 0.0)), rapport_lin=0.6, glisse_s=0.2)
    arriver(monde, "b204")
    e = monde.fin()
    assert e["etat"] == "fini", e
    assert monde.rec.modele.rapport_lin < 1.0                  # appris d'après l'odométrie


def test_vitesses_au_moins_les_minimums_du_pont():
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle, (-0.3, 0.0, 0.0)))
    arriver(monde, "b204")
    monde.fin()
    lineaires = [abs(c[1]) for c in monde.vitesses_non_nulles() if c[1]]
    assert lineaires and min(lineaires) >= 0.2 - 1e-9


def test_sans_relais_simulation_pas_de_correction():
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle), decalage=(0.2, 0.0, 0.0), relais=False, pont=False)
    arriver(monde, "b204")
    e = monde.fin()
    assert e["etat"] == "fini" and e["reperage_corrige"] is None and not monde.demandes, e


# ---------------------------------------------------------------- déclencheurs

def test_arrivee_avant_l_etat_du_guide_attend_qu_il_dise_arrive():
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle))
    monde.guide = dict(monde.guide, etat="en_route")
    monde.avancer(0.2)
    evenement(monde, "arrivee", "b204")
    monde.avancer(0.5)
    assert monde.rec.etat_courant == "repos"
    monde.guide = dict(monde.guide, etat="arrive")
    monde.avancer(0.3)
    assert monde.rec.etat_courant == "observation"


def test_arrivee_sans_que_le_guide_arrive_abandonnee():
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle))
    monde.guide = dict(monde.guide, etat="en_route")
    monde.avancer(0.2)
    evenement(monde, "arrivee", "b204")
    monde.avancer(5.0)
    assert monde.rec.etat_courant == "repos" and monde.rec._en_attente is None


def test_point_sans_mire_ou_automatique_desactive_rien():
    sans = dict(B204)
    monde = Monde([sans, libre_b204() | {"id": "x"}], arrivee(libre_b204()))
    arriver(monde, "b204")
    monde.avancer(1.0)
    assert monde.rec.etat_courant == "repos"
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle), automatique=False)
    arriver(monde, "b204")
    monde.avancer(1.0)
    assert monde.rec.etat_courant == "repos" and monde.rec.etat()["automatique"] is False
    monde.rec.sur_demande({"version": 1, "id": "t-1", "action": "recaler", "salle": "b204"})
    assert monde.fin()["etat"] == "fini"


def test_recaler_maintenant_sans_point_le_plus_proche():
    salle, autre = libre_b204(), avec_mire(CDI)
    monde = Monde([salle, autre], arrivee(salle, (0.05, 0.0, 0.0)))
    monde.avancer(0.2)
    monde.rec.sur_demande({"version": 1, "id": "t-1", "action": "recaler"})
    e = monde.fin()
    assert e["etat"] == "fini" and e["salle"] == "b204" and e["declencheur"] == "manuel", e


def test_recaler_maintenant_refus_clairs():
    salle = libre_b204()
    monde = Monde([salle, dict(CDI)], (10.0, 10.0, 0.0))
    monde.avancer(0.2)
    monde.rec.sur_demande({"version": 1, "id": "t-1", "action": "recaler"})
    e = monde.rec.etat()
    assert e["etat"] == "refuse" and e["probleme"] == "sans_mire" and "1,5 m" in e["message"], e
    monde.rec.sur_demande({"version": 1, "id": "t-2", "action": "recaler", "salle": "cdi"})
    e = monde.rec.etat()
    assert e["etat"] == "refuse" and e["probleme"] == "sans_mire" and e["salle"] == "cdi"
    monde.rec.sur_demande({"version": 1, "id": "t-3", "action": "recaler", "salle": "inconnu"})
    assert "n'existe pas" in monde.rec.etat()["message"]
    assert not monde.commandes
    conformes(monde)


def test_recaler_maintenant_robot_en_route_refuse():
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle))
    monde.guide = dict(monde.guide, etat="en_route")
    monde.avancer(0.2)
    monde.rec.sur_demande({"version": 1, "id": "t-1", "action": "recaler", "salle": "b204"})
    e = monde.rec.etat()
    assert e["etat"] == "annule" and e["probleme"] == "guide" and "en route" in e["message"]
    assert not monde.commandes


# ---------------------------------------------------------------- sécurité : rien ne bouge

def test_mire_absente_rien_ne_bouge():
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle))
    monde.mires_cachees = True
    arriver(monde, "b204")
    e = monde.fin()
    assert e["etat"] == "echec" and e["probleme"] == "mire_absente" and "pas vue" in e["message"]
    assert not monde.commandes and not monde.arrets
    conformes(monde)


def test_camera_muette_rien_ne_bouge():
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle), camera=False)
    arriver(monde, "b204")
    e = monde.fin()
    assert e["etat"] == "echec" and e["probleme"] == "camera" and not monde.commandes


def test_ecart_enorme_refuse_sans_correction_ni_pas():
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle), decalage=(1.5, 0.0, 0.0))
    arriver(monde, "b204")
    e = monde.fin()
    assert e["etat"] == "refuse" and e["probleme"] == "ecart_enorme" and e["reperage_corrige"] is False, e
    assert "douteux" in e["message"] and not monde.demandes and not monde.commandes
    monde2 = Monde([salle], arrivee(salle), decalage=(0.0, 0.0, math.radians(35)))
    arriver(monde2, "b204")
    assert monde2.fin()["probleme"] == "ecart_enorme"


def test_robot_qui_bouge_refuse():
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle))
    monde.consigne, monde.t_consigne = (0.1, 0.0, 0.0), monde.t
    arriver(monde, "b204")

    def pousser():
        monde.t_consigne = monde.t                    # quelqu'un pousse le robot sans arrêt
        return not monde.rec.en_cours
    monde.jusqua(pousser, 10.0)
    e = monde.rec.etat()
    assert e["etat"] == "refuse" and e["probleme"] == "bouge", e
    assert not monde.commandes


def test_sans_odometrie_refuse():
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle))
    monde.sans_odometrie = True
    monde.rec._odometrie = []
    arriver(monde, "b204")
    e = monde.fin()
    assert e["probleme"] == "bouge" and "odométrie" in e["message"]


@pytest.mark.parametrize("panne,probleme", [
    ("verrou", "verrou"), ("pas_en_marche", "pas_en_marche"), ("robot_muet", "robot_muet"), ("pont_muet", "pont"),
    ("pilotage", "pilotage"), ("guide_immobilise", "verrou"), ("demarrage", "pont")])
def test_pas_de_recalage_si_le_robot_ne_peut_pas_marcher(panne, probleme):
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle))
    if panne == "verrou":
        monde.rec.sur_pont_arret(True)
    elif panne == "pont_muet":
        monde.pont_muet = True
        monde.avancer(2.5)
    elif panne == "pilotage":
        monde.rec.sur_maitre({"maitre": "pilotage"})
    elif panne == "guide_immobilise":
        monde.guide = dict(monde.guide, immobilise="verrou")
    else:
        monde.pont = dict(monde.pont, etat=panne)
    monde.avancer(0.2)
    arriver(monde, "b204")
    monde.avancer(0.5)
    e = monde.rec.etat()
    assert e["etat"] == R.fin_du_probleme(probleme) and e["probleme"] == probleme, e
    assert not monde.commandes and not monde.arrets


# ---------------------------------------------------------------- sécurité : annulation pendant un placement

def en_placement(**options):
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle, (-0.45, 0.0, 0.0)), **options)
    arriver(monde, "b204")
    assert monde.jusqua(lambda: monde.rec._pas is not None, 20.0), monde.rec.etat()
    monde.avancer(0.2)
    return monde


@pytest.mark.parametrize("cause,probleme", [
    ("stop", "arret"), ("pont_arret", "verrou"), ("pont_verrou", "verrou"), ("assis", "pas_en_marche"),
    ("muet", "robot_muet"), ("pilotage", "pilotage"), ("aller", "guide"), ("annuler", "demande"),
    ("guide_en_route", "guide"), ("pont_absent", "pont")])
def test_annulation_immediate_et_rien_ne_repart_seul(cause, probleme):
    monde = en_placement()
    t = monde.t
    r = monde.rec
    if cause == "stop":
        r.sur_stop()
    elif cause == "pont_arret":
        r.sur_pont_arret(True)
    elif cause == "pont_verrou":
        monde.pont = dict(monde.pont, verrou=True, etat="arret_verrouille")
    elif cause == "assis":
        monde.pont = dict(monde.pont, etat="pas_en_marche", mode_robot={"fsm": 3, "modes_marche": [501]})
    elif cause == "muet":
        monde.pont = dict(monde.pont, etat="robot_muet")
    elif cause == "pilotage":
        r.sur_maitre({"maitre": "pilotage"})
    elif cause == "aller":
        r.sur_aller("cdi")
    elif cause == "annuler":
        r.sur_demande({"version": 1, "id": "t-9", "action": "annuler"})
    elif cause == "guide_en_route":
        monde.guide = dict(monde.guide, etat="en_route")
    elif cause == "pont_absent":
        monde.pont_muet = True
    monde.avancer(0.1 if cause != "pont_absent" else 2.6)
    e = r.etat()
    assert e["etat"] == "annule" and e["probleme"] == probleme, e
    assert monde.arrets and monde.arrets[-1] >= t
    if cause == "annuler":
        # « Annuler » n'est pas l'ARRÊT : le message ne promet pas que le robot reste là (décision D2)
        assert "à la demande" in e["message"] and "visite continue" in e["message"]
        assert "ne repartira pas seul" not in e["message"]
    # l'empêchement est levé : rien ne repart, aucun nouveau recalage
    r.sur_pont_arret(False)
    r.sur_maitre({"maitre": "guide"})
    monde.pont = dict(monde.pont, etat="pret", verrou=False, mode_robot={"fsm": 501, "modes_marche": [501]})
    monde.pont_muet = False
    monde.guide = dict(monde.guide, etat="arrive")
    t_libre = monde.t
    x0 = monde.verite
    monde.avancer(15.0)
    assert not monde.vitesses_non_nulles(t_libre + 0.01), monde.vitesses_non_nulles(t_libre)
    assert math.hypot(monde.verite[0] - x0[0], monde.verite[1] - x0[1]) < 0.02
    assert r.etat()["etat"] == "annule"
    conformes(monde)


def test_un_y_aller_coupe_les_vitesses_tout_de_suite():
    monde = en_placement()
    n = len(monde.commandes)
    monde.rec.sur_aller('{"cible": "cdi"}')
    nouvelles = monde.commandes[n:]
    assert all(c[1:] == (0.0, 0.0, 0.0) for c in nouvelles)     # seulement la vitesse nulle
    monde.avancer(2.0)
    assert len(monde.commandes) == n


# ---------------------------------------------------------------- sécurité : limites

def test_jamais_trop_pres_d_une_mire_murale():
    salle = avec_mire(dict(ACCUEIL), montage="mur", hauteur_m=0.4, pose={"x": 3.0, "y": 10.0, "theta": math.pi})
    assert M.poses_de_la_mire(salle)["arrivee"]["x"] == pytest.approx(2.5)    # le point libre à 0,5 m du mur
    monde = Monde([salle], arrivee(salle, (-0.3, 0.0, 0.0)))
    arriver(monde, "accueil", "retour_arrive")
    e = monde.fin()
    assert e["etat"] == "echec" and e["probleme"] == "trop_pres", e
    assert monde.verite[0] < 3.0 - R.DISTANCE_MIRE_MIN_M if hasattr(R, "DISTANCE_MIRE_MIN_M") else True
    assert 3.0 - monde.verite[0] >= M.DISTANCE_MIRE_MIN_M


def test_obstacle_si_le_robot_n_avance_pas():
    """Le robot ne fait pas ses pas (le contrôle des collisions le retient, ou il ne répond pas) : deux pas sans
    effet suffisent, on n'attend pas les douze."""
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle, (-0.4, 0.0, 0.0)), rapport_lin=0.0)
    arriver(monde, "b204")
    t = monde.t
    e = monde.fin()
    assert e["etat"] == "echec" and e["probleme"] == "obstacle", e
    assert e["pas"] == LG.PAS_NULS_MAX and monde.t - t < 20.0
    assert "visite continue" in e["message"]
    assert monde.rec.modele.rapport_lin == LG.MODELES_PAS["simulation"]["rapport_lin"]   # rien appris d'un pas nul
    conformes(monde)


def test_un_seul_pas_sans_effet_ne_suffit_pas():
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle, (-0.4, 0.0, 0.0)), rapport_lin=0.0)
    arriver(monde, "b204")
    assert monde.jusqua(lambda: monde.rec._pas_nuls == 1, 30.0)
    monde.rapport_lin = 1.0                              # le passant s'est écarté : le pas suivant marche
    e = monde.fin()
    assert e["etat"] == "fini" and monde.rec._pas_nuls == 0, e


def test_trop_de_pas():
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle, (-0.45, 0.12, 0.3)), reglages={"pas_max": 2})
    arriver(monde, "b204")
    e = monde.fin()
    assert e["etat"] == "echec" and e["probleme"] == "trop_de_pas", e
    assert e["pas"] <= 2 and "visite continue" in e["message"]


def test_trop_long():
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle, (-0.4, 0.0, 0.0)), reglages={"duree_max_s": 4.0})
    arriver(monde, "b204")
    e = monde.fin()
    assert e["etat"] == "echec" and e["probleme"] == "trop_long", e
    assert monde.arrets


def test_deplacement_maximal():
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle, (-0.45, 0.3, 0.0)))     # deux pas à faire : avancer, puis se décaler
    arriver(monde, "b204")
    assert monde.jusqua(lambda: monde.rec._pas is not None, 20.0), monde.rec.etat()
    monde.rec._deplacement = R.DEPLACEMENT_MAX_M - 0.01      # presque tout le déplacement permis est déjà fait
    e = monde.fin()
    assert e["etat"] == "echec" and e["probleme"] == "trop_de_pas" and "1,5 m" in e["message"], e
    assert monde.rec._deplacement <= R.DEPLACEMENT_MAX_M + 1e-6


def test_jamais_de_vitesse_hors_d_un_recalage():
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle))
    monde.avancer(5.0)
    monde.rec.arreter_tout()
    assert not monde.commandes and not monde.arrets
    assert monde.rec.etat()["cmd_vel"] == {"publies": 0, "non_nuls": 0, "age_s": None}


def test_compteur_des_vitesses_dans_l_etat():
    monde = en_placement()
    monde.fin()
    c = monde.rec.etat()["cmd_vel"]
    assert c["non_nuls"] == len(monde.vitesses_non_nulles()) > 0
    assert c["publies"] == len(monde.commandes) + 3 * len(monde.arrets) and c["age_s"] is not None


def test_arret_du_noeud_pendant_un_pas_vitesse_nulle():
    monde = en_placement()
    n = len(monde.arrets)
    monde.rec.arreter_tout()
    assert len(monde.arrets) == n + 1


def test_dernier_recalage_garde_et_nouveau_recalage():
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle, (0.1, 0.0, 0.0)))
    arriver(monde, "b204")
    monde.fin()
    premier = monde.rec.dernier
    monde.rec.sur_demande({"version": 1, "id": "t-1", "action": "recaler", "salle": "b204"})
    e = monde.rec.etat()
    assert e["etat"] == "observation" and e["dernier"] == premier and e["precision"] is None
    assert monde.fin()["etat"] == "fini"


def test_un_pas_qui_n_aiderait_pas_n_est_jamais_fait():
    """Vrai robot : 11 à 22 cm de glissement (10/11) : le plus petit pas va plus loin que l'écart ; le recalage
    s'arrête au mieux au lieu d'osciller jusqu'à trop_de_pas."""
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle, (0.12, -0.10, math.radians(12))), modele="robot", rapport_lin=0.75,
                  rapport_rot=0.67, glisse_s=0.8)
    arriver(monde, "b204")
    e = monde.fin()
    assert e["etat"] == "fini" and e["pas"] <= 4, e
    assert e["message"].startswith("Recalé au mieux") and e["precision"]["m"] > R.RECALAGE_DEFAUT["tolerance_m"]
    pas = {"quoi": "avancer", "vx": 0.2, "vy": 0.0, "wz": 0.0, "duree": 0.3, "ecart": 0.09}
    assert not LG.pas_utile(pas, monde.rec.modele)
    assert LG.pas_utile(dict(pas, ecart=0.3, duree=1.0), monde.rec.modele)


def test_fin_a_l_aveugle_jamais_plus_loin_que_prevu():
    salle = avec_mire(CDI, arret="lie", distance_m=0.0)
    monde = Monde([salle], arrivee(salle), rapport_lin=0.35)
    monde.rec.modele.rapport_lin = 0.35
    arriver(monde, "cdi")
    e = monde.fin()
    fait = e["aveugle_m"]
    assert fait <= M.approche_aveugle(salle["mire"]) + LG.MARGE_AVEUGLE_M + 0.02, e
    if e["etat"] != "fini":
        assert e["probleme"] == "trop_de_pas", e


def test_jamais_a_l_aveugle_vers_une_mire_murale():
    salle = avec_mire(dict(ACCUEIL), montage="mur", hauteur_m=0.4, pose={"x": 3.6, "y": 10.0, "theta": math.pi},
                      arret="lie", distance_m=0.6, sens="dos")
    monde = Monde([salle], arrivee(salle))
    arriver(monde, "accueil", "retour_arrive")
    e = monde.fin()
    assert e["etat"] == "echec" and e["probleme"] == "trop_pres" and "sans la voir" in e["message"], e
    assert 3.6 - monde.verite[0] >= 0.75                       # il a tourné sur place, sans reculer vers le mur


def test_l_etat_de_fin_porte_deja_son_dernier_recalage():
    """Le message publié à la fin (à chaque changement) porte le dernier recalage qui vient de finir, comme ceux qui
    suivent (2 fois par seconde) : un outil qui compare « dernier » ne prend pas l'ancien pour un nouveau."""
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle, (0.1, 0.0, 0.0)))
    arriver(monde, "b204")
    monde.fin()
    fin = monde.etats[-1]
    assert fin["etat"] == "fini" and fin["dernier"]["salle"] == "b204" and fin["dernier"]["etat"] == "fini"
    assert fin["dernier"] == monde.rec.etat()["dernier"] and fin["dernier"]["numero"] == 1
    monde.rec.sur_demande({"version": 1, "id": "t-1", "action": "recaler", "salle": "b204"})
    monde.fin()
    assert monde.etats[-1]["dernier"]["numero"] == 2 and monde.etats[-1]["dernier"] != fin["dernier"]


def test_le_pont_encore_en_mouvement_a_l_arrivee_n_empeche_pas_le_recalage():
    """À l'arrivée, le pont dit encore « en_mouvement » quelques dixièmes de seconde (fin du trajet, rotation finale du
    guide) : le recalage attend que le robot soit immobile, il ne s'annule pas (vu en répétition)."""
    salle = libre_b204()
    monde = Monde([salle], arrivee(salle, (0.1, 0.0, 0.0)))
    monde.pont = dict(monde.pont, etat="en_mouvement")
    monde.avancer(0.2)
    arriver(monde, "b204")
    monde.avancer(0.3)
    assert monde.rec.etat_courant == "observation"
    monde.pont = dict(monde.pont, etat="pret")
    assert monde.fin()["etat"] == "fini"
