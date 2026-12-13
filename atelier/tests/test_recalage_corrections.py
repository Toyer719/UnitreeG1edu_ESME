"""Corrections après la revue de la vague 7 (section 14.14 du plan) : un test par défaut trouvé par les relecteurs.

La règle qui les réunit (décision D de la vague 7) : la mire est un plus, jamais une condition. Un recalage qui ne se
fait pas (mire pas vue, réglages faux, correction du repérage ratée, obstacle, annulation à la demande) laisse le
robot repéré comme avant et la visite continue ; seuls l'ARRÊT, le verrou et un robot qui n'est plus en marche
bloquent tout. Tout est joué à fausse horloge dans le petit monde de test_recalage_communs (le relais du repérage
peut y être la vraie classe g1_nav.reperage.Reperage, avec un faux service de cartographie).
"""
import itertools
import math

import pytest

from atelier import lieu as L
from atelier.lieu import mires as M
from atelier.lieu import recalage as R
from atelier.lieu import valider_message
from atelier.lieu.robot import PREFIXE_DEMANDE_RECALAGE, demande_du_recalage
from atelier.recalage import logique as LG
from atelier.recalage.noeud import FraicheurTf

from .test_recalage_communs import ACCUEIL, B204, CDI, Monde, arrivee, avec_mire

ROBOT = {"modele": "robot", "rapport_lin": 0.76, "rapport_rot": 0.67}       # le vrai robot (mesures du 10/11)
MUR_X = 3.5                                                                  # un mur devant l'accueil (x = 3,5 m)


def evenement(monde, salle, code="arrivee"):
    monde.rec.sur_guide_evenement({"version": 1, "code": code, "texte": "", "salle": salle})


def au_mur(**champs):
    """L'accueil avec une mire au mur (x = MUR_X, à 40 cm de haut), modifiée par champs."""
    return avec_mire(dict(ACCUEIL), montage="mur", hauteur_m=0.4, pose={"x": MUR_X, "y": 10.0, "theta": math.pi},
                     **champs)


def retour_a_l_accueil(monde):
    monde.guide = dict(monde.guide, etat="attente", cible="accueil")
    evenement(monde, "accueil", "retour_arrive")


# ---------------------------------------------------------------- défaut bloquant : correction du repérage ratée

@pytest.mark.parametrize("service", ["refus", "muet", "silence"])
def test_correction_ratee_le_robot_reste_repere(service):
    """Le vrai relais (g1_nav.reperage.Reperage) : la cartographie refuse, ne répond pas, ou se tait. Le recalage
    finit sans bloquer (problème « reperage »), le relais reste « repere » avec sa position d'avant (garde),
    map → odom est toujours publié : le guide peut repartir (décisions D1 et D2)."""
    salle = avec_mire(B204)
    monde = Monde([salle], arrivee(salle), decalage=(0.30, -0.20, 0.087), relais="vrai", service=service)
    evenement(monde, "b204")
    e = monde.fin(120)
    assert len(monde.demandes) == 1 and demande_du_recalage(monde.demandes[0][1]["id"])
    assert e["etat"] == "echec" and e["probleme"] == "reperage" and e["reperage_corrige"] is False, e
    assert e["probleme"] not in R.PROBLEMES_QUI_BLOQUENT
    assert "continue" in e["message"] and "repartira pas" not in e["message"]
    assert valider_message("etat_recalage", e) == []
    relais = monde.rep.etat()
    assert relais["etat"] == "repere" and relais["repere"] is True and relais["garde"] is True, relais
    assert relais["raison_garde"] and valider_message("etat_reperage", relais) == []
    assert monde.pose_tf() is not None                              # la position d'avant, pas « plus de position »
    d = math.hypot(monde.pose_tf()[0] - monde.verite[0], monde.pose_tf()[1] - monde.verite[1])
    assert d == pytest.approx(math.hypot(0.30, 0.20), abs=0.05)
    assert monde.vitesses_non_nulles() == []                        # pas de petits pas sur une position douteuse


def test_correction_sans_effet_pas_annoncee_corrigee():
    """La cartographie dit oui mais garde sa position : le relais reste repéré, le robot se place sur la mire (il la
    voit), et l'état ne dit pas que la position sur la carte a été corrigée."""
    salle = avec_mire(B204)
    monde = Monde([salle], arrivee(salle, (0.10, -0.08, 0.1)), decalage=(0.30, -0.20, 0.087), relais="vrai",
                  service="sourd")
    evenement(monde, "b204")
    e = monde.fin(120)
    assert e["etat"] == "fini" and e["reperage_corrige"] is False and len(monde.demandes) == 1, e
    assert monde.rep.etat()["etat"] == "repere" and monde.pose_tf() is not None
    assert monde.ecart_a(M.pose_cible(salle))[0] < 0.08


def test_correction_reussie_avec_le_vrai_relais():
    salle = avec_mire(B204)
    monde = Monde([salle], arrivee(salle, (0.10, -0.08, 0.1)), decalage=(0.30, -0.20, 0.087), relais="vrai")
    evenement(monde, "b204")
    e = monde.fin(120)
    assert e["etat"] == "fini" and e["reperage_corrige"] is True, e
    relais = monde.rep.etat()
    assert relais["etat"] == "repere" and relais["garde"] is False
    assert monde.ecart_a(M.pose_cible(salle))[0] < 0.08


def test_ancien_relais_qui_perd_le_reperage_rien_ne_bouge():
    """Un relais d'avant la correction (image du Jetson pas encore refaite) retire map → odom sur un échec : le
    recalage ne déplace jamais un robot sans position, et son problème ne bloque pas la suite."""
    salle = avec_mire(B204)
    monde = Monde([salle], arrivee(salle), decalage=(0.30, -0.20, 0.087), relais="ancien", service="refus")
    evenement(monde, "b204")
    e = monde.fin(120)
    assert e["etat"] == "echec" and e["probleme"] == "reperage", e
    assert monde.vitesses_non_nulles() == []
    # plus de position : « Recaler maintenant » est refusé sans un pas
    monde.rec.sur_demande({"version": 1, "id": "x", "action": "recaler", "salle": "b204", "source": "atelier"})
    monde.avancer(1.0)
    e = monde.rec.etat()
    assert e["etat"] == "refuse" and e["probleme"] == "loin" and e["message"] == LG.MESSAGE_SANS_POSITION, e
    assert monde.vitesses_non_nulles() == []


def test_les_plafonds_du_recalage_restent_sous_les_limites_du_relais():
    """Le recalage n'annonce jamais au relais une pose que celui-ci refuserait (0,9 m et 25° contre 1 m et 28,6°),
    même avec un lieu.yaml écrit avant la correction (2 m, 90°)."""
    assert R.ECART_MAX_PLAFOND_M < L.ECART_MAX_M and R.ECART_MAX_PLAFOND_DEG < math.degrees(L.ECART_MAX_RAD)
    assert R.RECALAGE_DEFAUT["ecart_max_m"] <= R.ECART_MAX_PLAFOND_M
    assert R.RECALAGE_DEFAUT["ecart_max_deg"] <= R.ECART_MAX_PLAFOND_DEG
    reglages = R.reglages_recalage({"recalage": {"ecart_max_m": 2.0, "ecart_max_deg": 90.0}})
    assert reglages["ecart_max_m"] == R.ECART_MAX_PLAFOND_M and reglages["ecart_max_deg"] == R.ECART_MAX_PLAFOND_DEG
    assert PREFIXE_DEMANDE_RECALAGE == "recalage-"
    assert demande_du_recalage("recalage-3-1") and not demande_du_recalage("atelier-1")
    assert not demande_du_recalage(None)


def test_ecart_de_cap_de_29_degres_refuse_sans_rien_demander():
    """Au-dessus du plafond (25°), le recalage n'essaie pas de corriger : « écart énorme », rien n'est demandé au
    relais, rien ne bouge, et la visite continue."""
    salle = avec_mire(B204)
    monde = Monde([salle], arrivee(salle), decalage=(0.0, 0.0, math.radians(29.5)), relais="vrai")
    evenement(monde, "b204")
    e = monde.fin(60)
    assert e["etat"] == "refuse" and e["probleme"] == "ecart_enorme", e
    assert monde.demandes == [] and monde.vitesses_non_nulles() == []
    assert monde.rep.etat()["etat"] == "repere"


# ---------------------------------------------------------------- arrêt lié : fini avec le modèle du vrai robot

@pytest.mark.parametrize("distance,sens", [(0.0, "face"), (0.3, "face"), (0.0, "dos"), (0.3, "dos"), (1.0, "dos")])
def test_arret_lie_fini_pour_toutes_les_arrivees_du_vrai_robot(distance, sens):
    """La grille du relecteur (arrivées de la navigation à ±0,2 m et ±0,1 m, glissement simple et double), avec le
    modèle des pas du vrai robot : toujours « fini », à 0,2 m au plus de la pose visée (avant : 1 échec sur 4)."""
    for dx, dy, glisse in itertools.product((-0.20, -0.12, -0.06, 0.0, 0.06, 0.12), (-0.10, 0.0, 0.10), (0.7, 1.4)):
        salle = avec_mire(dict(CDI), arret="lie", distance_m=distance, sens=sens)
        monde = Monde([salle], arrivee(salle, (dx, dy, 0.1)), glisse_s=glisse, **ROBOT)
        evenement(monde, "cdi")
        e = monde.fin(200)
        assert e["etat"] == "fini", (dx, dy, glisse, e["probleme"], e["message"])
        assert monde.ecart_a(M.pose_cible(salle))[0] <= 0.20, (dx, dy, glisse, monde.ecart_a(M.pose_cible(salle)))
        assert e["pas"] <= R.reglages_recalage(None)["pas_max"]


def test_la_fin_a_l_aveugle_ne_corrige_pas_d_abord_quelques_centimetres():
    """Avec une fin à l'aveugle (mire au sol), le robot ne fait pas d'aller et retour de 20 cm à la pose d'arrivée
    (le vrai robot ne sait pas faire moins) : il part de là où il est."""
    salle = avec_mire(dict(CDI), arret="lie", distance_m=0.0)
    monde = Monde([salle], arrivee(salle, (-0.12, 0.10, -0.3)), glisse_s=1.4, **ROBOT)
    evenement(monde, "cdi")
    e = monde.fin(200)
    assert e["etat"] == "fini" and e["pas"] <= 5, e
    reculs = [c for c in monde.vitesses_non_nulles() if c[1] < -1e-9]
    assert reculs == []


def test_le_modele_des_pas_apprend_une_seule_fois_par_pas(monkeypatch):
    """À l'aveugle avec un robot qui glisse longtemps : une mesure par pas, prise robot immobile (avant : 10 fois le
    même pas, en plein glissement)."""
    appels = []
    origine = LG.ModelePas.apprendre

    def espion(self, pas, mesure):
        appels.append(id(pas))
        return origine(self, pas, mesure)
    monkeypatch.setattr(LG.ModelePas, "apprendre", espion)
    salle = avec_mire(dict(CDI), arret="lie", distance_m=0.0)
    monde = Monde([salle], arrivee(salle, (-0.05, 0.0, 0.0)), glisse_s=2.5, **ROBOT)
    evenement(monde, "cdi")
    e = monde.fin(200)
    assert e["etat"] == "fini", e
    assert appels and max(appels.count(a) for a in set(appels)) == 1


# ---------------------------------------------------------------- mire murale

def test_mire_murale_liee_dos_a_moins_de_0_8_m_refusee_par_les_regles():
    """Une configuration qui échouait toujours (demi-tour puis fin à l'aveugle vers un mur) est refusée dès la saisie,
    avec la distance à mettre ; à 0,8 m et plus, elle est acceptée."""
    assert M.distance_arret_min({"montage": "sol"}) == 0.0
    assert M.distance_arret_min({"montage": "mur", "sens": "face"}) == M.DISTANCE_MIRE_MIN_M + 0.15
    assert M.distance_arret_min({"montage": "mur", "sens": "dos"}) == pytest.approx(0.8)
    trop_pres = au_mur(arret="lie", distance_m=0.6, sens="dos")
    erreurs = M.regles_mires([trop_pres])
    assert len(erreurs) == 1 and "0,8 m" in erreurs[0] and "dos" in erreurs[0], erreurs
    assert M.regles_mires([au_mur(arret="lie", distance_m=0.8, sens="dos")]) == []
    assert M.regles_mires([au_mur(arret="lie", distance_m=0.6, sens="face")]) == []


def test_mire_murale_liee_dos_trop_pres_refus_sans_un_pas():
    """Si un tel fichier existe quand même (écrit à la main), le recalage refuse avant le demi-tour (avant : 6 pas et
    27 s, puis l'échec), avec un conseil qu'on peut suivre."""
    salle = au_mur(arret="lie", distance_m=0.6, sens="dos")
    monde = Monde([salle], arrivee(salle, (-0.10, 0.06, 0.15)), glisse_s=0.7, **ROBOT)
    t = monde.t
    retour_a_l_accueil(monde)
    e = monde.fin(60)
    assert e["etat"] == "echec" and e["probleme"] == "trop_pres" and e["pas"] == 0, e
    assert monde.t - t < 1.0 and monde.vitesses_non_nulles() == []
    assert "Augmentez la distance d'arrêt" in e["message"] and "pose d'arrivée" not in e["message"]


@pytest.mark.parametrize("glisse", [0.7, 1.4])
def test_mire_murale_liee_dos_a_un_metre_fini(glisse):
    salle = au_mur(arret="lie", distance_m=1.0, sens="dos")
    monde = Monde([salle], arrivee(salle, (-0.10, 0.06, 0.15)), glisse_s=glisse, **ROBOT)
    retour_a_l_accueil(monde)
    e = monde.fin(200)
    assert e["etat"] == "fini", e


@pytest.mark.parametrize("distance_point", [0.52, 0.60, 0.70, 0.90])
@pytest.mark.parametrize("glisse", [0.10 / 0.152, 0.22 / 0.152])
@pytest.mark.parametrize("depart", [-0.30, -0.45])
def test_jamais_sous_0_45_m_d_une_mire_murale_meme_si_le_robot_glisse_le_double(distance_point, glisse, depart):
    """Le robot glisse de 22 cm au lieu des 10 prévus (mesure du 10/11) : la limite de 0,45 m tient compte du pas
    réel (l'odométrie pendant le pas), plus seulement du pas prévu. Avant : 0,446 m atteint."""
    salle = avec_mire(dict(ACCUEIL, pose={"x": MUR_X - distance_point, "y": 10.0, "theta": 0.0}), montage="mur",
                      hauteur_m=0.4, pose={"x": MUR_X, "y": 10.0, "theta": math.pi})
    monde = Monde([salle], arrivee(salle, (depart, 0.0, 0.0)), glisse_s=glisse, **ROBOT)
    retour_a_l_accueil(monde)
    plus_pres = [9.0]

    def suivi():
        plus_pres[0] = min(plus_pres[0], MUR_X - monde.verite[0])
        return not monde.rec.en_cours
    monde.jusqua(suivi, 120)
    monde.avancer(3.0)
    suivi()
    e = monde.rec.etat()
    assert plus_pres[0] >= M.DISTANCE_MIRE_MIN_M, (plus_pres[0], e)
    assert (e["etat"], e["probleme"]) in (("fini", None), ("echec", "trop_pres")), e
    if distance_point >= 0.90:
        assert e["etat"] == "fini", e


# ---------------------------------------------------------------- réglages de la caméra faux : on ne corrige rien

@pytest.mark.parametrize("tangage_deg,z", [(45.0, 1.20), (55.0, 1.20), (50.0, 1.08)])
def test_camera_mal_reglee_pas_de_correction_du_reperage(tangage_deg, z):
    """La caméra réelle penche de 45° ou 55° (réglage : 50°), ou est 12 cm plus bas : la pose tirée de la mire est
    fausse de 10 cm. Le recalage le voit (hauteur ou inclinaison impossibles), ne relance pas le repérage, ne bouge
    pas, et dit quel réglage vérifier (avant : repérage relancé depuis la pose fausse, sans alerte)."""
    salle = avec_mire(B204)
    reelle = M.camera_tete({"robot": {"camera_tete": {"position": {"tangage": math.radians(tangage_deg), "z": z}}}})
    monde = Monde([salle], arrivee(salle), camera_reelle=reelle, relais="vrai")
    evenement(monde, "b204")
    e = monde.fin(60)
    assert e["etat"] == "echec" and e["probleme"] == "reglages", e
    assert monde.demandes == [] and monde.vitesses_non_nulles() == []
    assert "Réglages du robot" in e["message"] and "continue" in e["message"], e["message"]
    if tangage_deg != 50.0:
        assert f"{tangage_deg:.0f}°" in e["message"] and "50°" in e["message"], e["message"]
    assert valider_message("etat_recalage", e) == []
    assert monde.rep.etat()["etat"] == "repere"


def test_coherence_de_la_vue():
    """coherence_mire : la hauteur et l'inclinaison que la pose du robot tirée de la mire devrait avoir nulles."""
    salle = avec_mire(B204)
    mire = M.mire_complete(salle["mire"])
    robot = arrivee(salle)
    reglee = M.camera_tete()
    R_cm, t_cm = M.mire_dans_camera(robot, mire, reglee)
    juste = M.coherence_mire(R_cm, t_cm, mire, reglee)
    assert abs(juste["z_m"]) < 1e-6 and juste["inclinaison_deg"] < 1e-4
    penchee = M.camera_tete({"robot": {"camera_tete": {"position": {"tangage": math.radians(45.0)}}}})
    R_cm, t_cm = M.mire_dans_camera(robot, mire, penchee)
    c = M.coherence_mire(R_cm, t_cm, mire, reglee)
    assert c["inclinaison_deg"] == pytest.approx(5.0, abs=0.3) and c["tangage_deg"] == pytest.approx(-5.0, abs=0.3)
    # une feuille imprimée « ajustée à la page » (94 %) paraît plus loin : la hauteur ne colle plus
    R_cm, t_cm = M.mire_dans_camera(robot, mire, reglee)
    c = M.coherence_mire(R_cm, t_cm / 0.94, mire, reglee)
    assert c["z_m"] > LG.COHERENCE_Z_MAX_M and c["inclinaison_deg"] < 0.1
    rec = Monde([salle], robot).rec
    rec.mire = mire
    phrase = rec._refus_coherence(c)
    assert phrase and "trop petite ou trop loin" in phrase and "100 %" in phrase, phrase
    assert rec._refus_coherence(juste) is None and rec._refus_coherence(None) is None


def test_la_vraie_vision_rend_la_coherence():
    """voir_mire (OpenCV) rend une cohérence par candidat ; sur une image rendue avec les bons réglages, celle du bon
    candidat reste sous les seuils du refus (bruit mesuré : 1,2° et 2,6 cm au plus de 0,8 à 2 m)."""
    V = pytest.importorskip("atelier.recalage.vision")
    try:
        V._cv2()
    except Exception:       # noqa: BLE001 : OpenCV sans ArUco
        pytest.skip("OpenCV ArUco absent")
    salle = avec_mire(B204)
    mire = M.mire_complete(salle["mire"])
    camera = M.camera_tete()
    for recul in (0.0, -0.4, -0.8):
        robot = arrivee(salle, (recul, 0.05, 0.05))
        vue = V.voir_mire(V.rendre_vue(robot, [mire], camera), mire, camera)
        assert vue is not None and len(vue["coherences"]) == len(vue["candidats"])
        meilleur = min(range(len(vue["candidats"])), key=lambda i: vue["candidats"][i][1])
        c = vue["coherences"][meilleur]
        assert abs(c["z_m"]) <= LG.COHERENCE_Z_MAX_M and c["inclinaison_deg"] <= LG.COHERENCE_INCLINAISON_MAX_DEG, c


# ---------------------------------------------------------------- « Recaler maintenant » loin du point

def robot_au_repos(monde):
    monde.guide = dict(monde.guide, etat="attente", cible=None)
    monde.avancer(1.0)


def test_recaler_maintenant_point_nomme_trop_loin_refuse():
    """La règle « près du point » (1,5 m) est vérifiée par la logique, pas seulement par l'interface : à 1,6 m, le
    robot ne part pas (avant : il marchait plus d'un mètre vers la mire)."""
    salle = avec_mire(B204)
    monde = Monde([salle], arrivee(salle, (-1.6, 0.0, 0.0)))
    robot_au_repos(monde)
    monde.rec.sur_demande({"version": 1, "id": "x", "action": "recaler", "salle": "b204", "source": "atelier"})
    monde.avancer(2.0)
    e = monde.rec.etat()
    assert e["etat"] == "refuse" and e["probleme"] == "loin" and e["salle"] == "b204", e
    assert "1,6 m" in e["message"] and "Salle B204" in e["message"] and "approchez" in e["message"].lower()
    assert monde.vitesses_non_nulles() == [] and valider_message("etat_recalage", e) == []
    # à 1,2 m : permis (la zone annoncée à l'utilisateur)
    monde = Monde([salle], arrivee(salle, (-1.2, 0.0, 0.0)))
    robot_au_repos(monde)
    monde.rec.sur_demande({"version": 1, "id": "y", "action": "recaler", "salle": "b204", "source": "atelier"})
    assert monde.fin(120)["etat"] == "fini"


def test_recaler_maintenant_sans_position_sur_la_carte_refuse():
    salle = avec_mire(B204)
    monde = Monde([salle], arrivee(salle, (-0.3, 0.0, 0.0)))
    robot_au_repos(monde)
    monde.pose_tf = lambda: None
    monde.rec.sur_pose_carte(None)
    monde.avancer(1.5)
    monde.rec.sur_demande({"version": 1, "id": "x", "action": "recaler", "salle": "b204", "source": "atelier"})
    monde.avancer(2.0)
    e = monde.rec.etat()
    assert e["etat"] == "refuse" and e["probleme"] == "loin" and e["message"] == LG.MESSAGE_SANS_POSITION, e
    assert monde.vitesses_non_nulles() == []


def test_position_perdue_pendant_l_observation_rien_ne_bouge():
    """À l'arrivée (déclenchement automatique) sans position sur la carte : ni correction, ni petits pas ; le
    garde-fou « écart énorme » n'est plus sauté."""
    salle = avec_mire(B204)
    monde = Monde([salle], arrivee(salle, (-0.3, 0.1, 0.1)))
    monde.pose_tf = lambda: None
    monde.rec.sur_pose_carte(None)
    monde.avancer(1.5)
    evenement(monde, "b204")
    e = monde.fin(60)
    assert e["etat"] == "echec" and e["probleme"] == "reperage" and e["message"] == LG.MESSAGE_REPERAGE_PERDU, e
    assert monde.demandes == [] and monde.vitesses_non_nulles() == []


# ---------------------------------------------------------------- ce que disent les fins (décision D3)

def test_les_phrases_disent_vrai_sur_la_suite():
    """Un problème qui ne bloque pas dit que la visite continue et ne promet jamais « ne repartira pas seul » ; les
    trois qui bloquent (ARRÊT, verrou, robot plus en marche) le disent."""
    assert set(R.PROBLEMES_QUI_BLOQUENT) == {"arret", "verrou", "pas_en_marche"}
    assert set(R.MESSAGES_RECALAGE) == set(R.PROBLEMES_RECALAGE) == set(R.FIN_DU_PROBLEME)
    for probleme in R.PROBLEMES_RECALAGE:
        phrase = R.message_probleme(probleme)
        if probleme in R.PROBLEMES_QUI_BLOQUENT:
            assert "repartira pas seul" in phrase or "ne repart" in phrase, (probleme, phrase)
        else:
            assert "repartira pas" not in phrase and "ne repart" not in phrase, (probleme, phrase)
            if probleme in ("camera", "mire_absente", "ecart_enorme", "reperage", "trop_pres", "trop_de_pas",
                            "trop_long", "demande", "reglages", "obstacle"):
                assert "continue" in phrase, (probleme, phrase)       # le recalage n'a pas abouti, la visite si
        for mot in ("/cmd_vel", "/reperage", "TF", "1804", "Nav2", "odom"):
            assert mot not in phrase, (probleme, mot)
    for nom in dir(LG):
        if nom.startswith("MESSAGE_") and isinstance(getattr(LG, nom), str):
            assert "repartira pas seul" not in getattr(LG, nom) or nom in ("MESSAGE_ARRET",), nom


def test_annuler_a_la_demande_n_est_pas_un_arret():
    """« Annuler » : le robot ne se replace plus, le problème est « demande » (plus « arret »), il ne bloque pas le
    retour à l'accueil, et la phrase le dit (avant : « Il ne repartira pas seul », puis le robot repartait)."""
    salle = avec_mire(B204)
    monde = Monde([salle], arrivee(salle, (-0.45, 0.0, 0.0)))
    evenement(monde, "b204")
    monde.jusqua(lambda: monde.rec.etat()["etat"] == "placement" and monde.vitesses_non_nulles(), 30)
    t = monde.t
    monde.rec.sur_demande({"version": 1, "id": "x", "action": "annuler", "source": "atelier"})
    monde.avancer(3.0)
    e = monde.rec.etat()
    assert e["etat"] == "annule" and e["probleme"] == "demande", e
    assert e["probleme"] not in R.PROBLEMES_QUI_BLOQUENT
    assert "ne se replace plus" in e["message"] and "ARRÊT" in e["message"] and "repartira pas" not in e["message"]
    assert "retour à l'accueil" in e["message"]
    assert monde.vitesses_non_nulles(t + 0.01) == [] and valider_message("etat_recalage", e) == []


def test_les_nouveaux_problemes_sont_dans_le_schema():
    for probleme in ("demande", "reglages", "obstacle", "loin"):
        assert probleme in R.PROBLEMES_RECALAGE
        etat = dict(R.EXEMPLE_ETAT_RECALAGE, etat=R.FIN_DU_PROBLEME[probleme], probleme=probleme,
                    message=R.message_probleme(probleme))
        assert valider_message("etat_recalage", etat) == [], probleme


# ---------------------------------------------------------------- vitesses : par la surveillance des obstacles

def test_les_petits_pas_passent_par_la_surveillance_des_obstacles():
    """Le nœud publie ses petits pas à l'entrée de la surveillance des obstacles de la navigation (avant : droit sur
    /cmd_vel, sans arrêt devant un obstacle)."""
    assert R.SUJET_VITESSE == "/cmd_vel_smoothed"
    assert R.SUJET_VITESSE in R.SUJETS_RECALAGE and "/cmd_vel" not in R.SUJETS_RECALAGE
    import yaml
    from pathlib import Path
    config = Path(__file__).resolve().parents[2] / "ws" / "src" / "g1_nav" / "config"
    for nom in ("nav2_g1_reel.yaml", "nav2_g1_simu.yaml"):
        surveillance = yaml.safe_load((config / nom).read_text())["collision_monitor"]["ros__parameters"]
        assert "/" + surveillance["cmd_vel_in_topic"] == R.SUJET_VITESSE
        assert surveillance["cmd_vel_out_topic"] == "cmd_vel"


def test_un_obstacle_arrete_le_recalage_sans_bloquer_la_visite():
    """La surveillance des obstacles retient les pas (robot immobile) : après deux pas sans effet, « obstacle », et
    la visite continue."""
    salle = avec_mire(B204)
    monde = Monde([salle], arrivee(salle, (-0.45, 0.0, 0.0)), rapport_lin=0.0)
    evenement(monde, "b204")
    e = monde.fin(120)
    assert e["etat"] == "echec" and e["probleme"] == "obstacle" and e["pas"] == LG.PAS_NULS_MAX, e
    assert e["probleme"] not in R.PROBLEMES_QUI_BLOQUENT and "continue" in e["message"]


# ---------------------------------------------------------------- la position sur la carte doit avancer

def test_fraicheur_de_la_position_sur_la_carte():
    f = FraicheurTf(delai=1.0)
    assert f.fraiche((10, 0), 100.0)
    assert f.fraiche((10, 0), 100.9)                 # la même heure depuis moins d'une seconde
    assert not f.fraiche((10, 0), 101.2)             # elle n'avance plus : repérage perdu ou relais arrêté
    assert f.fraiche((10, 50), 101.3) and f.fraiche((10, 50), 102.0)
    assert not f.fraiche((10, 50), 103.0)
    fixe = FraicheurTf(delai=1.0)
    assert fixe.fraiche((0, 0), 5.0) and fixe.fraiche((0, 0), 500.0)      # transformation fixe : toujours bonne
