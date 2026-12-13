"""Tests des contrats de la vague 7 (agent Contrats, section 14 du plan).

  ~/robot-g1/.venv-projet/bin/python -m pytest ~/robot-g1/atelier/tests/test_contrats_vague7.py -v

Vérifie que :
  - les schémas nouveaux (etat_recalage, demande_recalage) et changés (salles : champ mire ; lieu : sections robot et
    recalage) sont des schémas draft-07 valides, que leurs exemples sont conformes, qu'atelier.lieu et jsonschema
    rendent le même verdict sur des centaines de variantes, que leurs énumérations sont celles des modules de contrat,
    et que les règles refusent ce qu'elles doivent (numéros réservés ou en double, mire murale liée trop près, ids
    mire_<n> d'un monde, états du recalage incohérents) ;
  - atelier.lieu.mires suit le contrat : motif des 50 marqueurs (comparé à OpenCV), numéros, mire par défaut, poses
    liées (0 m au sol = sur la mire, jamais dans le mur), repère de la mire, caméra de la tête (projection, pose du
    robot tirée de la mire, aussi sur une image rendue et détectée par OpenCV), vérification des mires d'un lieu ;
  - atelier.lieu.recalage suit le contrat : réglages du lieu et leurs défauts, modes de la navigation, écriture de
    lieu.yaml, états, problèmes et messages ; les lieux sans mire ne changent pas ;
  - le serveur a ses routes (501, jamais d'erreur 500), le champ recalage de /ws/etat, les sujets du pont ROS 2, les
    accroches du recalage dans routes/simulation.py ;
  - l'interface a ses modules, ses exports, ses commandes du ruban et leurs points d'accroche ;
  - les commandes et paquets squelettes existent ; la section 14 du plan est là, avec les critères 43 à 48 ; tout.sh en
    compte 48 ; aucun fichier de la table 14.11 n'a deux propriétaires.
"""
import copy
import inspect
import json
import math
import os
import random
import re
import subprocess
import sys
from pathlib import Path

import jsonschema
import numpy as np
import pytest
import yaml

import atelier
from atelier import lieu as L
from atelier.lieu import mires as M
from atelier.lieu import pilotage as D
from atelier.lieu import recalage as R
from atelier.lieu.validation import erreurs_schema
from atelier.tests.test_contrats_vague5 import _exports, _revendications, _se_recouvrent
from atelier.tests.test_lieu_validation import MUTATIONS, _chemins, _muter

RACINE = atelier.RACINE
DOSSIER_SCHEMAS = RACINE / "atelier" / "lieu" / "schemas"
DEMO = RACINE / "lieux" / "demo"
WEB = RACINE / "atelier" / "web"
PLAN = RACINE / "docs" / "plan-atelier-multi-agents.md"
TOUT = RACINE / "tests_e2e" / "tout.sh"

NOUVEAUX = ("etat_recalage", "demande_recalage")
MESSAGES = ("etat_recalage", "demande_recalage")
CHANGES = ("salles", "lieu")
MIRE_SOL = {"numero": 5, "cote_mm": 150, "montage": "sol", "pose": {"x": 21.0, "y": 13.8, "theta": 1.5708},
            "arret": "libre"}
MIRE_MUR = {"numero": 9, "cote_mm": 150, "montage": "mur", "pose": {"x": 5.0, "y": 2.0, "theta": math.pi},
            "hauteur_m": 0.4, "arret": "lie", "distance_m": 0.6, "sens": "face"}


def schema(nom):
    return json.loads((DOSSIER_SCHEMAS / f"{nom}.schema.json").read_text(encoding="utf-8"))


def erreurs_js(nom, donnees):
    return [e.message for e in jsonschema.Draft7Validator(schema(nom)).iter_errors(donnees)]


def salles_demo():
    return yaml.safe_load((DEMO / "salles.yaml").read_text(encoding="utf-8"))


def exemples():
    """Un exemple conforme de chaque schéma nouveau ou changé."""
    salles = salles_demo()
    salles[5]["mire"] = dict(MIRE_SOL)
    salles[3]["mire"] = {"numero": 1, "montage": "mur", "pose": {"x": 23.0, "y": 5.6, "theta": 1.5708},
                         "hauteur_m": 0.35, "arret": "lie", "distance_m": 0.8, "sens": "dos", "cote_mm": 120}
    lieu = yaml.safe_load((DEMO / "lieu.yaml").read_text(encoding="utf-8"))
    lieu["robot"] = copy.deepcopy(R.ROBOT_DEFAUT)
    lieu["recalage"] = copy.deepcopy(R.RECALAGE_DEFAUT)
    return {"etat_recalage": R.EXEMPLE_ETAT_RECALAGE, "demande_recalage": R.EXEMPLE_DEMANDE, "salles": salles,
            "lieu": lieu}


@pytest.fixture
def demo(tmp_path):
    return L.copier_lieu(DEMO, tmp_path / "demo")


def poser_mires(dossier, changements):
    """Écrit des mires dans salles.yaml d'une copie (changements : {id: mire ou None}), par principal.ecrire_salles
    (comme PUT …/salles?synchroniser=true), avec appliquer_arret_lie."""
    from atelier.lieu import principal
    salles = [s.vers_dict() for s in L.charger_salles(dossier)]
    for s in salles:
        if s["id"] in changements:
            if changements[s["id"]] is None:
                s.pop("mire", None)
            else:
                s["mire"] = changements[s["id"]]
    salles = [M.appliquer_arret_lie(s) for s in salles]
    principal.ecrire_salles(dossier, [L.Salle.depuis_dict(s) for s in salles], True)
    return L.valider_lieu(dossier)


# ---------------------------------------------------------------- schémas, exemples et règles

@pytest.mark.parametrize("nom", NOUVEAUX + CHANGES)
def test_schema_draft07_valide(nom):
    s = schema(nom)
    assert s["$schema"] == "http://json-schema.org/draft-07/schema#"
    jsonschema.Draft7Validator.check_schema(s)
    assert nom in L.TYPES_FICHIERS
    erreurs_schema(nom, {})         # aucun mot-clé que notre moteur ne connaît pas


def test_types_des_messages():
    assert set(MESSAGES) <= set(L.TYPES_MESSAGES)
    for nom in MESSAGES:
        assert L.valider_message(nom, exemples()[nom]) == []
    for d in (R.EXEMPLE_ETAT_FINI, R.EXEMPLE_ETAT_REFUSE):
        assert L.valider_message("etat_recalage", d) == [], d


@pytest.mark.parametrize("nom", NOUVEAUX + CHANGES)
def test_exemples_conformes(nom):
    d = exemples()[nom]
    assert erreurs_js(nom, d) == []
    assert L.valider_donnees(nom, d) == []


@pytest.mark.parametrize("nom", NOUVEAUX + CHANGES)
def test_meme_verdict_que_jsonschema(nom):
    """Sur des centaines de variantes des exemples, atelier.lieu et jsonschema sont d'accord."""
    exemple = exemples()[nom]
    validateur = jsonschema.Draft7Validator(schema(nom))
    cas = [(c, m) for c in _chemins(exemple) for m in MUTATIONS]
    random.Random(7).shuffle(cas)
    desaccords = []
    for chemin, mutation in cas[:600]:
        variante = _muter(exemple, chemin, mutation)
        nous = bool(erreurs_schema(nom, variante))
        eux = any(True for _ in validateur.iter_errors(variante))
        if nous != eux:
            desaccords.append((chemin, mutation, nous, eux))
    assert desaccords == []


def test_enumerations_des_schemas_et_des_modules():
    """Les valeurs possibles des schémas sont celles des modules de contrat (un seul endroit pour chacune)."""
    mire = schema("salles")["definitions"]["salle"]["properties"]["mire"]["properties"]
    assert tuple(mire["montage"]["enum"]) == M.MONTAGES
    assert tuple(mire["arret"]["enum"]) == M.ARRETS
    assert tuple(mire["sens"]["enum"]) == M.SENS_ARRET
    assert (mire["numero"]["minimum"], mire["numero"]["maximum"]) == (M.NUMERO_MIN, M.NUMERO_MAX)
    assert (mire["cote_mm"]["minimum"], mire["cote_mm"]["maximum"]) == (M.COTE_MIN_MM, M.COTE_MAX_MM)
    assert (mire["hauteur_m"]["minimum"], mire["hauteur_m"]["maximum"]) == (M.HAUTEUR_MUR_MIN_M, M.HAUTEUR_MUR_MAX_M)
    assert mire["distance_m"]["maximum"] == M.DISTANCE_ARRET_MAX_M
    etat = schema("etat_recalage")["properties"]
    assert tuple(etat["etat"]["enum"]) == R.ETATS_RECALAGE
    assert tuple(x for x in etat["probleme"]["enum"] if x) == R.PROBLEMES_RECALAGE
    assert tuple(x for x in etat["declencheur"]["enum"] if x) == R.DECLENCHEURS
    lieu = schema("lieu")["properties"]
    assert set(lieu["recalage"]["properties"]) == set(R.RECALAGE_DEFAUT)
    assert set(lieu["robot"]["properties"]) == set(R.ROBOT_DEFAUT)
    assert set(lieu["robot"]["properties"]["camera_tete"]["properties"]) == set(M.CAMERA_TETE_DEFAUT)
    assert set(R.FIN_DU_PROBLEME) == set(R.PROBLEMES_RECALAGE) == set(R.MESSAGES_RECALAGE)
    assert set(R.FIN_DU_PROBLEME.values()) <= {"echec", "refuse", "annule"}
    assert set(R.ETATS_EN_COURS) | set(R.ETATS_FIN) | {"repos"} == set(R.ETATS_RECALAGE)


def _salles_avec(*mires):
    salles = salles_demo()
    for s, m in zip(salles, mires):
        if m is not None:
            s["mire"] = m
    return salles


REFUS = {
    "mire n° 14 réservée": ("salles", lambda: _salles_avec(dict(MIRE_SOL, numero=14))),
    "mire n° 18 réservée": ("salles", lambda: _salles_avec(dict(MIRE_SOL, numero=18))),
    "deux mires n° 1": ("salles", lambda: _salles_avec(dict(MIRE_SOL, numero=1), dict(MIRE_SOL, numero=1))),
    "mire murale liée à 0,4 m": ("salles", lambda: _salles_avec(dict(MIRE_MUR, distance_m=0.4))),
    "mire murale liée à 0 m": ("salles", lambda: _salles_avec(dict(MIRE_MUR, distance_m=0.0))),
    "numéro 50": ("salles", lambda: _salles_avec(dict(MIRE_SOL, numero=50))),
    "montage plafond": ("salles", lambda: _salles_avec(dict(MIRE_SOL, montage="plafond"))),
    "côté de 300 mm": ("salles", lambda: _salles_avec(dict(MIRE_SOL, cote_mm=300))),
    "mire sans pose": ("salles", lambda: _salles_avec({k: v for k, v in MIRE_SOL.items() if k != "pose"})),
    "mire avec un champ inconnu": ("salles", lambda: _salles_avec(dict(MIRE_SOL, couleur="rouge"))),
    "lieu : course en texte": ("lieu", lambda: dict(exemples()["lieu"], robot={"course": "oui"})),
    "lieu : caméra sans tangage": ("lieu", lambda: dict(exemples()["lieu"], robot={"camera_tete": {"position": {
        "x": 0, "y": 0, "z": 1.2, "roulis": 0, "lacet": 0}}})),
    "lieu : tolérance de 1 m": ("lieu", lambda: dict(exemples()["lieu"], recalage={"tolerance_m": 1.0})),
    "lieu : recalage inconnu": ("lieu", lambda: dict(exemples()["lieu"], recalage={"vite": True})),
    "état : échec sans problème": ("etat_recalage", lambda: dict(R.EXEMPLE_ETAT_RECALAGE, etat="echec")),
    "état : fini avec un problème": ("etat_recalage", lambda: dict(R.EXEMPLE_ETAT_FINI, probleme="camera")),
    "état : fini sans précision": ("etat_recalage", lambda: dict(R.EXEMPLE_ETAT_FINI, precision=None)),
    "état : placement sans point": ("etat_recalage", lambda: dict(R.EXEMPLE_ETAT_RECALAGE, salle=None)),
    "état : inconnu": ("etat_recalage", lambda: dict(R.EXEMPLE_ETAT_RECALAGE, etat="danse")),
    "demande : action inconnue": ("demande_recalage", lambda: dict(R.EXEMPLE_DEMANDE, action="tourner")),
    "demande : sans id": ("demande_recalage", lambda: {k: v for k, v in R.EXEMPLE_DEMANDE.items() if k != "id"}),
}


@pytest.mark.parametrize("cas", sorted(REFUS))
def test_les_regles_refusent(cas):
    nom, fabrique = REFUS[cas]
    messages = L.valider_donnees(nom, fabrique())
    assert messages != [], cas
    assert all(isinstance(m, str) and m for m in messages)


def test_messages_des_regles_des_mires():
    m = L.valider_donnees("salles", _salles_avec(dict(MIRE_SOL, numero=14)))
    assert len(m) == 1 and "réservée" in m[0] and "prenez le numéro 0" in m[0], m
    m = L.valider_donnees("salles", _salles_avec(dict(MIRE_SOL, numero=1), dict(MIRE_SOL, numero=1)))
    assert len(m) == 1 and "même mire n° 1" in m[0] and "« accueil »" in m[0] and "« vie_scolaire »" in m[0], m
    m = L.valider_donnees("salles", _salles_avec(dict(MIRE_MUR, distance_m=0.4)))
    assert len(m) == 1 and "0,6 m au moins" in m[0] and "mur" in m[0], m
    assert L.valider_donnees("salles", _salles_avec(dict(MIRE_MUR, distance_m=0.6))) == []
    assert L.valider_donnees("salles", _salles_avec(dict(MIRE_MUR, arret="libre", distance_m=0.1))) == []
    assert L.valider_donnees("salles", _salles_avec(dict(MIRE_SOL, arret="lie", distance_m=0.0))) == []
    monde = {"version": 1, "emprise": {"min": [0, 0], "max": [5, 5]}, "depart_robot": {"x": 1, "y": 1, "theta": 0},
             "objets": [{"id": "mire_3", "type": "cylindre", "centre": [2, 2], "rayon": 0.2, "hauteur": 1}]}
    m = L.valider_donnees("monde", monde)
    assert len(m) == 1 and "réservés aux mires" in m[0], m
    monde["objets"][0]["id"] = "mire_trois"
    assert L.valider_donnees("monde", monde) == []


def test_lieux_sans_mire_inchanges(demo):
    """Les salles et lieu.yaml d'avant la vague 7 se relisent et se réécrivent à l'identique (aucun champ ajouté)."""
    for s in salles_demo():
        assert L.Salle.depuis_dict(s).vers_dict() == s
    fiche = yaml.safe_load((DEMO / "lieu.yaml").read_text(encoding="utf-8"))
    assert L.Lieu.depuis_dict(fiche).vers_dict() == fiche
    lieu = L.charger_lieu(demo)
    L.enregistrer_lieu(lieu)
    avant = (demo / "salles.yaml").read_text(encoding="utf-8")
    L.enregistrer_lieu(L.charger_lieu(demo))
    assert (demo / "salles.yaml").read_text(encoding="utf-8") == avant
    assert "mire" not in avant and "robot:" not in (demo / "lieu.yaml").read_text(encoding="utf-8")
    # avec une mire et des réglages : tout est gardé tel quel
    s = dict(salles_demo()[5], mire=dict(MIRE_MUR))
    assert L.Salle.depuis_dict(s).vers_dict()["mire"] == MIRE_MUR
    fiche = exemples()["lieu"]
    assert L.Lieu.depuis_dict(fiche).vers_dict() == fiche


# ---------------------------------------------------------------- atelier.lieu.mires : marqueur et numéros

def test_motif_des_marqueurs_comme_opencv():
    cv2 = pytest.importorskip("cv2")
    if not hasattr(cv2, "aruco"):
        pytest.skip("OpenCV sans ArUco : lancer avec .venv-projet")
    dictionnaire = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    for n in range(50):
        image = cv2.aruco.generateImageMarker(dictionnaire, n, 6)
        assert (image < 128).astype(int).tolist() == M.cellules_marqueur(n), n
    detecteur = cv2.aruco.ArucoDetector(dictionnaire, cv2.aruco.DetectorParameters())
    for n in (0, 5, 12, 19, 49):
        coins, ids, _ = detecteur.detectMarkers(M.image_marqueur(n, 10, 2))
        assert ids is not None and ids.reshape(-1).tolist() == [n]


def test_marqueur_bord_et_image():
    for n in (0, 49):
        c = M.cellules_marqueur(n)
        assert len(c) == 6 and all(len(x) == 6 for x in c)
        assert all(c[0]) and all(c[5]) and all(x[0] == 1 and x[5] == 1 for x in c)
    image = M.image_marqueur(3, 10, 1)
    assert image.shape == (80, 80) and image.dtype == np.uint8
    assert image[:10].min() == 255 and image[10:20, 10:70].max() == 0       # marge blanche, puis le bord noir
    for faux in (-1, 50, 3.5, True, "3"):
        with pytest.raises(ValueError):
            M.bits_marqueur(faux)


def test_numeros():
    assert len(M.NUMEROS_PERMIS) == 44 and not set(M.NUMEROS_PERMIS) & set(M.NUMEROS_RESERVES)
    assert M.NUMEROS_RESERVES == (13, 14, 15, 16, 17, 18)
    salles = salles_demo()
    assert M.prochain_numero(salles) == 0
    for i, s in enumerate(salles[:3]):
        s["mire"] = M.mire_par_defaut(s, salles)
        assert s["mire"]["numero"] == i
    assert M.numeros_utilises(salles) == [0, 1, 2]
    salles[1].pop("mire")
    assert M.prochain_numero(salles) == 1
    pleines = [{"id": f"s{n}", "pose": {"x": 0, "y": 0, "theta": 0}, "mire": {"numero": n}} for n in M.NUMEROS_PERMIS]
    assert M.prochain_numero(pleines) is None
    with pytest.raises(ValueError):
        M.mire_par_defaut({"id": "autre", "pose": {"x": 0, "y": 0, "theta": 0}}, pleines)
    assert M.prochain_numero([{"id": "a", "mire": {"numero": n}} for n in range(13)]) == 19
    # une salle qui a déjà une mire garde son numéro libre pour elle-même
    assert M.mire_par_defaut(pleines[0], pleines)["numero"] == 0


def test_mire_par_defaut_devant_le_point():
    b204 = salles_demo()[5]
    m = M.mire_par_defaut(b204, salles_demo())
    assert m["montage"] == "sol" and m["arret"] == "libre" and m["cote_mm"] == 150
    assert m["pose"]["x"] == pytest.approx(21.0, abs=1e-3) and m["pose"]["y"] == pytest.approx(13.8, abs=1e-3)
    assert m["pose"]["theta"] == pytest.approx(1.5708)
    assert L.valider_donnees("salles", [dict(b204, mire=m)]) == []


# ---------------------------------------------------------------- poses liées à la mire

def _mire(montage, x, y, theta, d, sens="face", **plus):
    return dict({"numero": 1, "montage": montage, "pose": {"x": x, "y": y, "theta": theta}, "arret": "lie",
                 "distance_m": d, "sens": sens}, **plus)


def test_poses_liees_au_sol():
    sur = _mire("sol", 23.0, 6.2, -math.pi / 2, 0.0)
    assert M.pose_arret_liee(sur) == pytest.approx((23.0, 6.2, -math.pi / 2), abs=1e-3)     # SUR la mire
    assert M.pose_arrivee_liee(sur) == pytest.approx((23.0, 7.0, -math.pi / 2), abs=1e-3)   # 0,8 m en amont
    assert M.approche_aveugle(sur) == pytest.approx(0.8, abs=1e-3)
    loin = _mire("sol", 0.0, 0.0, 0.0, 1.2)
    assert M.pose_arret_liee(loin) == pytest.approx((-1.2, 0.0, 0.0), abs=1e-4)
    assert M.pose_arrivee_liee(loin) == M.pose_arret_liee(loin) and M.approche_aveugle(loin) == 0.0
    pres = _mire("sol", 0.0, 0.0, 0.0, 0.5)                    # sous 0,6 m : la caméra ne la verrait plus
    assert M.pose_arrivee_liee(pres) == pytest.approx((-0.8, 0.0, 0.0), abs=1e-4)
    dos = _mire("sol", 0.0, 0.0, 0.0, 1.0, "dos")
    assert M.pose_arret_liee(dos) == pytest.approx((-1.0, 0.0, math.pi), abs=1e-3)
    assert M.pose_arrivee_liee(dos) == pytest.approx((-1.0, 0.0, 0.0), abs=1e-4)          # tournée vers la mire


def test_poses_liees_au_mur_jamais_dans_le_mur():
    m = _mire("mur", 5.0, 2.0, math.pi, 0.6, hauteur_m=0.4)
    assert M.pose_arret_liee(m) == pytest.approx((4.4, 2.0, 0.0), abs=1e-3)               # devant le mur, face à lui
    assert M.pose_arrivee_liee(m) == M.pose_arret_liee(m)
    dos = dict(m, sens="dos")
    assert M.pose_arret_liee(dos)[2] == pytest.approx(math.pi, abs=1e-3)
    for d in (0.6, 1.0, 2.5):
        for theta in (0.0, 1.0, -2.0, math.pi):
            p = M.pose_arret_liee(_mire("mur", 1.0, 1.0, theta, d))
            normale = (math.cos(theta), math.sin(theta))
            assert (p[0] - 1.0) * normale[0] + (p[1] - 1.0) * normale[1] == pytest.approx(d, abs=1e-3)


def test_pose_cible_et_appliquer_arret_lie():
    b204 = salles_demo()[5]
    assert M.pose_cible(b204) == (21.0, 13.0, 1.5708)
    libre = dict(b204, mire=dict(MIRE_SOL))
    assert M.pose_cible(libre) == (21.0, 13.0, 1.5708) and M.appliquer_arret_lie(libre) == libre
    lie = dict(b204, mire=dict(MIRE_SOL, arret="lie", distance_m=0.0))
    s = M.appliquer_arret_lie(lie)
    assert (s["pose"]["x"], s["pose"]["y"]) == pytest.approx((21.0, 13.0), abs=1e-3) and lie["pose"] == b204["pose"]
    assert M.pose_cible(lie) == pytest.approx((21.0, 13.8, 1.5708), abs=1e-3)
    resume = M.poses_de_la_mire(s)
    assert resume["arret"]["y"] == pytest.approx(13.8) and resume["arrivee"]["y"] == pytest.approx(13.0)
    assert resume["aveugle_m"] == pytest.approx(0.8)
    assert M.poses_de_la_mire(b204) is None
    assert M.poses_de_la_mire(libre)["aveugle_m"] == 0.0


# ---------------------------------------------------------------- repère de la mire et caméra de la tête

def test_reperes_des_mires_directs():
    hasard = random.Random(3)
    for _ in range(40):
        montage = hasard.choice(M.MONTAGES)
        m = {"numero": 2, "montage": montage, "hauteur_m": 0.5,
             "pose": {"x": hasard.uniform(-5, 5), "y": hasard.uniform(-5, 5), "theta": hasard.uniform(-3, 3)}}
        Rm, t = M.transformation_mire(m)
        assert np.allclose(Rm.T @ Rm, np.eye(3)) and np.linalg.det(Rm) == pytest.approx(1.0)
        coins = M.coins_mire(dict(m, cote_mm=100))
        assert np.allclose(coins.mean(axis=0), t)
        assert np.linalg.norm(coins[0] - coins[1]) == pytest.approx(0.1)
        if montage == "sol":
            assert t[2] == 0.0 and Rm[2, 2] == pytest.approx(-1.0)                      # Z dans la feuille : vers le sol
            haut = coins[0] + coins[1] - coins[2] - coins[3]                          # vers le haut de la feuille
            assert math.atan2(haut[1], haut[0]) == pytest.approx(m["pose"]["theta"], abs=1e-9)
        else:
            assert t[2] == 0.5 and np.allclose(coins[:2, 2], 0.55) and np.allclose(coins[2:, 2], 0.45)
            sortante = -Rm[:, 2]                                                       # la normale qui sort du mur
            assert math.atan2(sortante[1], sortante[0]) == pytest.approx(m["pose"]["theta"], abs=1e-9)


def test_pose_du_robot_tiree_de_la_mire():
    hasard = random.Random(11)
    camera = M.camera_tete()
    for _ in range(50):
        m = {"numero": 4, "montage": hasard.choice(M.MONTAGES), "hauteur_m": hasard.uniform(0.2, 1.0),
             "pose": {"x": hasard.uniform(-5, 5), "y": hasard.uniform(-5, 5), "theta": hasard.uniform(-3, 3)}}
        robot = (hasard.uniform(-5, 5), hasard.uniform(-5, 5), hasard.uniform(-3, 3))
        R_cm, t_cm = M.mire_dans_camera(robot, m, camera)
        x, y, theta = M.pose_robot_depuis_mire(R_cm, t_cm, m, camera)
        assert (x, y) == pytest.approx(robot[:2], abs=1e-9)
        assert math.cos(theta - robot[2]) == pytest.approx(1.0, abs=1e-9)


def test_ce_que_voit_la_camera_de_la_tete():
    sol = {"numero": 0, "montage": "sol", "pose": {"x": 0.8, "y": 0.0, "theta": 0.0}}
    vue = M.projeter_mire((0, 0, 0), sol)
    assert vue["visible"] and 40 < vue["cote_px"] < 120 and len(vue["coins_px"]) == 4, vue
    assert not M.voit_mire((0, 0, math.pi), sol)                       # derrière le robot
    assert not M.voit_mire((0.5, 0, 0), sol)                           # sous la caméra : à 0,3 m
    assert not M.voit_mire((-3.0, 0, 0), sol)                          # trop loin et trop petite
    assert M.voit_mire((0.0, 0.0, 0.0), dict(sol, pose={"x": 1.4, "y": 0.0, "theta": 0.0}))
    mur = {"numero": 1, "montage": "mur", "hauteur_m": 0.4, "pose": {"x": 0.6, "y": 0.0, "theta": math.pi}}
    assert M.voit_mire((0, 0, 0), mur)                                 # mur bas, à 0,6 m : vue
    assert not M.voit_mire((0, 0, 0), dict(mur, hauteur_m=1.4))        # trop haute pour une caméra qui regarde en bas
    assert not M.voit_mire((0, 0, 0), dict(mur, pose={"x": 0.6, "y": 0.0, "theta": 0.0}))   # le dos de la feuille
    assert M.projeter_mire((0, 0, 0), dict(mur, pose={"x": 0.6, "y": 0.0, "theta": 0.0}))["raison"]


def test_reglages_de_la_camera_de_la_tete():
    assert M.camera_tete() == M.CAMERA_TETE_DEFAUT
    assert M.CAMERA_TETE_DEFAUT["position"]["tangage"] == pytest.approx(math.radians(50), abs=1e-4)
    lieu = {"robot": {"camera_tete": {"champ_horizontal_deg": 60.0}}}
    c = M.camera_tete(lieu)
    assert c["champ_horizontal_deg"] == 60.0 and c["position"] == M.CAMERA_TETE_DEFAUT["position"]
    K = M.intrinseques(c)
    assert K[0, 2] == 320 and K[1, 2] == 240 and K[0, 0] == pytest.approx(320 / math.tan(math.radians(30)))
    R_rc, t_rc = M.camera_dans_robot()
    assert np.allclose(t_rc, [0.06, 0.0, 1.2])
    axe_optique = R_rc[:, 2]                                           # z optique, dans base_link
    assert math.degrees(math.atan2(-axe_optique[2], axe_optique[0])) == pytest.approx(50.0, abs=0.01)


def test_pose_tiree_d_une_image_detectee_par_opencv():
    """Une mire rendue dans l'image de la caméra de la tête, détectée par OpenCV : la pose du robot à 2 cm et 1° près
    (c'est la chaîne du recalage : coins_mire_local, solvePnPGeneric IPPE, pose_robot_depuis_mire)."""
    cv2 = pytest.importorskip("cv2")
    if not hasattr(cv2, "aruco"):
        pytest.skip("OpenCV sans ArUco : lancer avec .venv-projet")
    camera = M.camera_tete()
    K = M.intrinseques(camera)
    dictionnaire = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    parametres = cv2.aruco.DetectorParameters()
    parametres.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    detecteur = cv2.aruco.ArucoDetector(dictionnaire, parametres)
    for m, robot in (({"numero": 3, "montage": "sol", "pose": {"x": 21.0, "y": 13.8, "theta": 1.5708}},
                      (21.05, 12.98, 1.5)),
                     ({"numero": 7, "montage": "sol", "pose": {"x": 2.0, "y": 1.0, "theta": 0.3}}, (1.3, 0.85, 0.2)),
                     ({"numero": 9, "montage": "mur", "hauteur_m": 0.4, "pose": {"x": 5.0, "y": 2.0, "theta": math.pi}},
                      (4.0, 2.05, 0.05))):
        m = M.mire_complete(m)
        R_cm, t_cm = M.mire_dans_camera(robot, m, camera)
        texture = M.image_marqueur(m["numero"], 40, 1)
        cote, cellule = m["cote_mm"] / 1000.0, m["cote_mm"] / 6000.0
        n = texture.shape[0]
        S = np.array([[8 * cellule / n, 0, -cote / 2 - cellule], [0, 8 * cellule / n, -cote / 2 - cellule], [0, 0, 1]])
        H = K @ np.column_stack([R_cm[:, 0], R_cm[:, 1], t_cm]) @ S
        image = cv2.warpPerspective(texture, H, (camera["largeur"], camera["hauteur"]), flags=cv2.INTER_AREA,
                                    borderValue=200)
        coins, ids, _ = detecteur.detectMarkers(image)
        assert ids is not None and ids.reshape(-1).tolist() == [m["numero"]]
        _, rvecs, tvecs, erreurs = cv2.solvePnPGeneric(M.coins_mire_local(cote), coins[0].reshape(4, 2), K,
                                                       np.zeros(5), flags=cv2.SOLVEPNP_IPPE)
        meilleure = int(np.argmin(np.asarray(erreurs).reshape(-1)))
        Rv, _ = cv2.Rodrigues(rvecs[meilleure])
        x, y, theta = M.pose_robot_depuis_mire(Rv, tvecs[meilleure], m, camera)
        assert math.hypot(x - robot[0], y - robot[1]) < 0.02, (m["numero"], x, y)
        assert abs(math.degrees(math.atan2(math.sin(theta - robot[2]), math.cos(theta - robot[2])))) < 1.0


# ---------------------------------------------------------------- vérification des mires d'un lieu

def test_verification_des_mires(demo):
    salles = salles_demo()
    for s in salles:
        s["mire"] = M.mire_par_defaut(s, salles)            # chacune prend le plus petit numéro libre
    defaut = {s["id"]: s["mire"] for s in salles}
    assert sorted(m["numero"] for m in defaut.values()) == [0, 1, 2, 3, 4, 5]
    r = poser_mires(demo, defaut)
    assert r.ok and not [a for a in r.avertissements if "mire" in a], r.texte()
    # mire au sol sous la table de l'est
    r = poser_mires(demo, {"cdi": dict(defaut["cdi"], pose={"x": 29.2, "y": 6.1, "theta": 0.0})})
    assert any("sous l'objet « table_est »" in e for e in r.erreurs), r.texte()
    # mire murale contre le bloc du milieu (face sud à y = 8,425) : bien tournée, puis tournée vers le mur
    murale = {"numero": 2, "montage": "mur", "hauteur_m": 0.4, "pose": {"x": 15.0, "y": 8.42, "theta": -math.pi / 2},
              "arret": "libre"}
    r = poser_mires(demo, {"cdi": defaut["cdi"], "infirmerie": murale})
    assert not [m for m in r.erreurs + r.avertissements if "infirmerie" in m and "murale" in m], r.texte()
    r = poser_mires(demo, {"infirmerie": dict(murale, pose={"x": 15.0, "y": 8.42, "theta": math.pi / 2})})
    assert any("regarde vers le mur" in e for e in r.erreurs), r.texte()
    r = poser_mires(demo, {"infirmerie": dict(murale, pose={"x": 15.0, "y": 7.6, "theta": -math.pi / 2})})
    assert any("aucun mur derrière" in a for a in r.avertissements), r.texte()
    # corrections après revue : un point libre à moins de 0,6 m de sa mire murale (le recalage ne s'y placerait
    # jamais) est signalé ; à 0,6 m et plus, rien
    infirmerie = next(x for x in salles if x["id"] == "infirmerie")["pose"]
    for distance, attendu in ((0.5, True), (0.6, False), (0.9, False)):
        r = poser_mires(demo, {"infirmerie": dict(murale, pose={"x": infirmerie["x"], "y": infirmerie["y"] + distance,
                                                                 "theta": -math.pi / 2})})
        assert any("ne se place pas à moins de 0,6 m" in a and "0,5 m de la mire murale" in a
                   for a in r.avertissements) == attendu, (distance, r.texte())
    # mire trop loin du point pour la caméra de la tête
    r = poser_mires(demo, {"infirmerie": dict(defaut["infirmerie"], pose={"x": 15.0, "y": 4.0, "theta": -1.5708})})
    assert any("ne voit pas la mire" in a and "infirmerie" in a for a in r.avertissements), r.texte()
    # arrêt lié sur la mire : cohérent quand la pose suit la mire ; faux quand on la change à la main
    r = poser_mires(demo, {"infirmerie": dict(defaut["infirmerie"], arret="lie", distance_m=0.0)})
    assert r.ok, r.texte()
    salles = yaml.safe_load((demo / "salles.yaml").read_text(encoding="utf-8"))
    infirmerie = next(s for s in salles if s["id"] == "infirmerie")
    assert infirmerie["pose"]["y"] == pytest.approx(7.0, abs=1e-3)
    infirmerie["pose"]["y"] = 7.3
    (demo / "salles.yaml").write_text(yaml.safe_dump(salles, allow_unicode=True), encoding="utf-8")
    r = L.valider_lieu(demo)
    assert any("pose du point doit être celle qui s'en déduit" in e for e in r.erreurs), r.texte()
    # l'accueil lié sur sa mire : la démo ne le croirait pas à l'accueil
    r = poser_mires(demo, {"infirmerie": None, "accueil": dict(defaut["accueil"], arret="lie", distance_m=0.0)})
    assert r.ok and any("la démo ne croira pas" in a for a in r.avertissements), r.texte()
    # arrêt lié dans la zone interdite de l'escalier
    escalier = {"numero": 4, "montage": "sol", "pose": {"x": 1.0, "y": 13.3, "theta": 1.5708}, "arret": "lie",
                "distance_m": 0.0}
    r = poser_mires(demo, {"accueil": None, "amphi": escalier})
    assert any("zone interdite" in e and "amphi" in e for e in r.erreurs), r.texte()


# ---------------------------------------------------------------- atelier.lieu.recalage

def test_reglages_du_lieu(demo):
    assert R.reglages_robot() == R.ROBOT_DEFAUT and R.reglages_recalage() == R.RECALAGE_DEFAUT
    assert R.reglages_robot(demo)["course"] is True and R.modes_navigation(demo) == [500, 501, 801, 802]
    avant = (demo / "lieu.yaml").read_text(encoding="utf-8")
    fiche = R.ecrire_reglages(demo, robot={"course": False}, recalage={"tolerance_m": 0.08})
    assert fiche.robot == {"course": False}
    assert R.modes_navigation(demo) == [500, 501, 801] and R.modes_navigation(demo, course=True)[-1] == 802
    assert R.reglages_recalage(demo)["tolerance_m"] == 0.08 and R.reglages_recalage(demo)["automatique"] is True
    lu = L.charger_fiche(demo)
    assert (lu.nom, lu.accueil, lu.etages) == (L.charger_fiche(DEMO).nom, L.charger_fiche(DEMO).accueil,
                                                L.charger_fiche(DEMO).etages)
    with pytest.raises(L.ErreurLieu):
        R.ecrire_reglages(demo, recalage={"tolerance_m": 5})
    assert R.reglages_recalage(demo)["tolerance_m"] == 0.08                   # rien n'a changé
    R.ecrire_reglages(demo, robot={}, recalage={})
    assert L.charger_fiche(demo).robot is None and "robot" not in (demo / "lieu.yaml").read_text(encoding="utf-8")
    assert avant.count("accueil:") == (demo / "lieu.yaml").read_text(encoding="utf-8").count("accueil:")
    camera = R.reglages_robot({"robot": {"camera_tete": {"position": dict(M.CAMERA_TETE_DEFAUT["position"], z=1.1)}}})
    assert camera["camera_tete"]["position"]["z"] == 1.1 and camera["camera_tete"]["largeur"] == 640


def test_modes_de_la_navigation_et_course():
    assert R.MODES_MARCHE_NORMALE == D.MODES_MARCHE and R.MODE_COURSE in D.MODES_COURSE
    assert tuple(R.modes_navigation()) == D.MODES_NAVIGATION_DEFAUT == (500, 501, 801, 802)
    assert "course" in D.MESSAGE_DANSE_EN_COURSE and "marche normale" in D.MESSAGE_DANSE_EN_COURSE
    assert D.nom_mode(802) == "course"


def test_etats_et_decisions_du_recalage():
    assert R.recalage_en_cours(R.EXEMPLE_ETAT_RECALAGE, 0.5)
    assert not R.recalage_en_cours(R.EXEMPLE_ETAT_RECALAGE, 2.5)                # trop vieux : arrêté
    assert not R.recalage_en_cours(R.EXEMPLE_ETAT_FINI, 0.1) and not R.recalage_en_cours(None, 0.1)
    e = R.ecart_poses((1.0, 1.0, 0.1), (1.3, 0.6, -0.1))
    assert e == {"m": 0.5, "deg": pytest.approx(11.5, abs=0.1)}
    assert R.ecart_poses((0, 0, 3.1), (0, 0, -3.1))["deg"] == pytest.approx(math.degrees(2 * math.pi - 6.2), abs=0.06)
    assert not R.ecart_enorme({"m": 0.36, "deg": 5}) and R.ecart_enorme({"m": 1.5, "deg": 3})
    assert R.ecart_enorme({"m": 0.1, "deg": 31}) and not R.ecart_enorme({"m": 1.5, "deg": 3}, {"ecart_max_m": 2,
                                                                                               "ecart_max_deg": 30})
    assert R.faut_corriger({"m": 0.06, "deg": 0}) and not R.faut_corriger({"m": 0.04, "deg": 1.0})
    assert not R.faut_corriger({"m": 0.5, "deg": 0}, dict(R.RECALAGE_DEFAUT, corriger_reperage=False))
    for p in R.PROBLEMES_RECALAGE:
        assert R.message_probleme(p).endswith(".") and R.fin_du_probleme(p) in R.ETATS_FIN
    assert R.fin_du_probleme("arret") == "annule" and R.fin_du_probleme("ecart_enorme") == "refuse"
    assert R.fin_du_probleme("mire_absente") == "echec"
    assert {"/camera_tete/image/compressed", "/guide/aller", "/guide/stop", "/pont/arret", "/reperage/demander",
            "/cmd_vel_smoothed", "/recalage/etat", "/recalage/demande"} <= set(R.SUJETS_RECALAGE)
    # corrections après la revue (14.14) : les petits pas entrent AVANT le contrôle des collisions de Nav2
    assert R.SUJET_VITESSE == "/cmd_vel_smoothed" and "/cmd_vel" not in R.SUJETS_RECALAGE
    assert "{precision_cm}" in R.MESSAGE_FINI


def test_sujets_de_la_seance_et_images():
    from atelier.equipe.images import SOURCES_IMAGES
    from atelier.lieu import equipe as E
    from atelier.lieu import seance as S
    assert S.SUJETS_SEANCE["/recalage/etat"] == 2.0 and "/recalage/demande" in S.SUJETS_SEANCE
    assert "/camera_tete/etat" in S.SUJETS_SEANCE
    assert "/camera_tete/image/compressed" not in S.SUJETS_SEANCE                  # jamais d'images dans le bag
    assert "/camera_tete/image/compressed" in E.SUJETS_IMAGES
    assert SOURCES_IMAGES["tete"] == "/camera_tete/image/compressed"
    assert set(SOURCES_IMAGES.values()) == set(E.SUJETS_IMAGES)
    for sujet, schema_json in (("/recalage/etat", "etat_recalage"), ("/recalage/demande", "demande_recalage"),
                               ("/camera_tete/etat", "etat_camera")):
        assert E.SUJETS_EQUIPE[sujet][:2] == ("std_msgs/String", schema_json), sujet


# ---------------------------------------------------------------- serveur

@pytest.fixture
def client(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from atelier.serveur.main import creer_app
    monkeypatch.setenv("ATELIER_LIEUX", str(tmp_path / "lieux"))
    monkeypatch.setenv("ATELIER_INTERFACE_ROBOT", "interface_absente_v7")
    monkeypatch.delenv("ATELIER_HOTE", raising=False)
    L.copier_lieu(DEMO, tmp_path / "lieux" / "demo")
    app = creer_app(ros=False)
    with TestClient(app) as c:
        c.app_atelier = app
        yield c


ROUTES_V7 = [("get", "/api/lieux/demo/mires"), ("get", "/api/lieux/demo/mires.pdf"),
             ("get", "/api/lieux/demo/mires/b204.pdf"), ("get", "/api/recalage/etat"),
             ("post", "/api/recalage/recaler"), ("post", "/api/recalage/annuler"), ("post", "/api/recalage/demarrer"),
             ("post", "/api/recalage/arreter"), ("get", "/api/lieux/demo/reglages-robot"),
             ("put", "/api/lieux/demo/reglages-robot"), ("get", "/api/camera/image?source=tete")]


def test_routes_de_la_vague_7_jamais_d_erreur_500(client):
    from atelier.serveur.communs import pas_encore_fait
    assert pas_encore_fait("un essai", "ArUco", "14.3").detail.startswith("Pas encore fait : un essai (vague 7")
    assert "(vague 6" in pas_encore_fait("un essai", "Voix", "13.6").detail
    assert "(vague 5" in pas_encore_fait("un essai", "Scan", "12.4").detail
    for methode, url in ROUTES_V7:
        r = getattr(client, methode)(url, **({"json": {"salle": "b204"}} if methode in ("post", "put") else {}))
        assert r.status_code < 500 or r.status_code in (501, 503), (url, r.status_code, r.text[:300])
        if r.status_code >= 400:
            assert r.json()["detail"], url
    with client.websocket_connect("/ws/etat") as ws:
        d = ws.receive_json()
    assert "recalage" in d and d["recalage"] is None


def test_pont_ros_de_la_vague_7():
    from atelier.serveur.pont_ros import PUBLICATIONS_JSON, SUJETS_JSON
    assert {"/recalage/etat", "/camera_tete/etat"} <= set(SUJETS_JSON)
    assert PUBLICATIONS_JSON["/recalage/demande"] == ("json", "defaut")


def test_accroches_du_recalage_dans_la_simulation(monkeypatch):
    from atelier.serveur.routes import recalage as RR
    from atelier.serveur.routes import simulation as SIM
    params = list(inspect.signature(RR.demarrer_avec_navigation).parameters)
    assert params == ["etat", "lieu", "etage", "mode", "dossier"]
    assert list(inspect.signature(RR.arreter_avec_navigation).parameters) == ["etat"]
    appels = []
    monkeypatch.setattr(RR, "demarrer_avec_navigation", lambda *a: appels.append(("demarrer",) + a[1:4]) or None)
    monkeypatch.setattr(RR, "arreter_avec_navigation", lambda etat: appels.append(("arreter",)) or None)
    assert SIM._recalage("demarrer", object(), "demo", "rdc", "repetition", "/x") is None
    assert SIM._recalage("arreter", object()) is None
    assert appels == [("demarrer", "demo", "rdc", "repetition"), ("arreter",)]

    def panne(*a):
        raise RuntimeError("g1-recalage absent")
    monkeypatch.setattr(RR, "demarrer_avec_navigation", panne)
    message = SIM._recalage("demarrer", object(), "demo", "rdc", "simu", "/x")
    assert "recalage" in message and "g1-recalage absent" in message           # jamais d'exception
    source = (RACINE / "atelier" / "serveur" / "routes" / "simulation.py").read_text(encoding="utf-8")
    assert source.count('_recalage, "demarrer"') == 2 and source.count('_recalage, "arreter"') == 2


# ---------------------------------------------------------------- interface web

EXPORTS_V7 = {
    "coque/recalage.js": {"ETATS_RECALAGE", "resumeRecalage", "monterRecalage", "ouvrirRecalage", "executer"},
    "coque/reglages_robot.js": {"ouvrirReglagesRobot", "executer"},
    "mires/mires.js": {"NUMEROS_RESERVES", "NUMEROS_PERMIS", "prochainNumero", "mireParDefaut", "poseArretLiee",
                       "poseArriveeLiee", "appliquerArretLie", "urlPdfMires", "commandeMire", "panneauMire"},
}


@pytest.mark.parametrize("module", sorted(EXPORTS_V7))
def test_modules_et_exports(module):
    chemin = WEB / "js" / module
    assert chemin.is_file()
    assert EXPORTS_V7[module] <= _exports(chemin), EXPORTS_V7[module] - _exports(chemin)


def test_registre_et_points_d_accroche():
    from atelier.tests.test_coque import _registre, _table
    commandes = {x["id"]: x for x in _registre()[0]}
    attendu = {"salles.mire": (["simu", "reel"], "placer", "mires", None, "salles"),
               "salles.imprimer-mires": (["simu", "reel"], "placer", "mires", None, "salles"),
               "simulation.recaler": (["simu"], "simuler", "guide", "recalage", None),
               "navigation.recaler": (["reel"], "naviguer", "guide", "recalage", None),
               "simulation.reglages-robot": (["simu"], "simuler", "avance", "reglages_robot", None),
               "navigation.reglages-robot": (["reel"], "naviguer", "avance", "reglages_robot", None)}
    for ident, (modes, onglet, groupe, module, ecran) in attendu.items():
        x = commandes[ident]
        assert (x["modes"], x["onglet"], x["groupe"], x.get("module"), x["ecran"]) == (
            modes, onglet, groupe, module, ecran), ident
    assert commandes["navigation.reglages-robot"]["avance"] and not commandes["navigation.recaler"]["avance"]
    assert {x["icone"] for i, x in commandes.items() if i in attendu} >= {"mire", "imprimer", "recaler"}
    coque = WEB / "js" / "coque" / "coque.js"
    modules = _table(coque, "MODULES_COQUE")
    assert modules["recalage"] == {"fichier": "recalage.js", "titre": "Recalage"}
    assert modules["reglages_robot"] == {"fichier": "reglages_robot.js", "titre": "Réglages du robot"}
    assert "imprimer-mires" in _table(coque, "ACTIONS")
    texte = coque.read_text(encoding="utf-8")
    for repere in ("'zone-recalage'", "monterRecalage", "executerRecalage", "executerReglagesRobot",
                   "[monterRecalage, zoneRecalage]"):
        assert repere in texte, repere
    salles = (WEB / "js" / "ecrans" / "salles.js").read_text(encoding="utf-8")
    assert "commandeMire(nom" in salles and "'imprimer-mires'" in salles and "'mire'" in salles
    index = (WEB / "index.html").read_text(encoding="utf-8")
    for css in ("mires", "recalage", "reglages_robot"):
        assert f'href="css/{css}.css"' in index and (WEB / "css" / f"{css}.css").is_file()
    from atelier.tests.test_coque_communs import ACTIONS
    assert {"recaler", "imprimer-mires", "reglages-robot"} <= ACTIONS


def test_constantes_des_mires_dans_l_interface():
    from atelier.tests.test_coque import _table
    js = WEB / "js" / "mires" / "mires.js"
    assert tuple(_table(js, "NUMEROS_RESERVES")) == M.NUMEROS_RESERVES
    for nom, valeur in (("COTE_DEFAUT_MM", M.COTE_DEFAUT_MM), ("DISTANCE_DEVANT_POINT_M", M.DISTANCE_DEVANT_POINT_M),
                        ("DISTANCE_MUR_MIN_M", M.DISTANCE_MUR_MIN_M),
                        ("DISTANCE_VUE_MIN_SOL_M", M.DISTANCE_VUE_MIN_SOL_M),
                        ("DISTANCE_OBSERVATION_M", M.DISTANCE_OBSERVATION_M),
                        ("HAUTEUR_MUR_DEFAUT_M", M.HAUTEUR_MUR_DEFAUT_M)):
        assert _table(js, nom) == valeur, nom
    assert tuple(_table(js, "MONTAGES")) == M.MONTAGES and tuple(_table(js, "ARRETS")) == M.ARRETS
    assert tuple(_table(js, "SENS_ARRET")) == M.SENS_ARRET
    assert tuple(_table(WEB / "js" / "coque" / "recalage.js", "ETATS_RECALAGE")) == R.ETATS_RECALAGE


def test_feuilles_de_la_vague_7_avec_les_seuls_jetons_du_theme():
    definis = set(re.findall(r"--([a-z0-9-]+)\s*:", (WEB / "css" / "theme.css").read_text(encoding="utf-8")))
    problemes = []
    for nom in ("mires", "recalage", "reglages_robot"):
        texte = re.sub(r"/\*.*?\*/", "", (WEB / "css" / f"{nom}.css").read_text(encoding="utf-8"), flags=re.S)
        locaux = set(re.findall(r"--([a-z0-9-]+)\s*:", texte))
        problemes += [f"{nom}.css : couleur en dur {c}" for c in re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", texte)]
        problemes += [f"{nom}.css : 100vh" for _ in re.findall(r"\b100d?vh\b", texte)]
        problemes += [f"{nom}.css : jeton --{j} inconnu" for j in re.findall(r"var\(--([a-z0-9-]+)\)", texte)
                      if j not in definis | locaux]
    assert problemes == []


# ---------------------------------------------------------------- commandes et squelettes

def test_commandes_et_paquets():
    for nom in ("g1-recalage", "g1-mire", "g1-camera-tete"):
        chemin = RACINE / "bin" / nom
        assert chemin.is_file() and os.access(chemin, os.X_OK), nom
        alias = RACINE / "bin" / nom.replace("g1-", "gl-", 1)
        assert alias.is_symlink() and os.readlink(alias) == nom, alias
    assert "-m atelier.recalage" in (RACINE / "bin" / "g1-recalage").read_text(encoding="utf-8")
    from atelier.mires import pdf_mires
    assert list(inspect.signature(pdf_mires).parameters) == ["lieu", "salles"]
    import atelier.recalage
    assert "recalage" in atelier.recalage.__doc__ and (RACINE / "atelier" / "recalage" / "__main__.py").is_file()


def test_le_noeud_recalage_se_lance():
    """Le squelette sort avec le code 1 et un message ; le nœud écrit par l'agent Recalage accepte --help."""
    r = subprocess.run([sys.executable, "-m", "atelier.recalage", "--help"], cwd=RACINE, capture_output=True,
                       text=True, timeout=60, env=dict(os.environ, PYTHONPATH=str(RACINE)))
    assert r.returncode in (0, 1), r.stderr
    assert r.returncode == 0 or "Pas encore fait" in r.stderr, r.stderr


# ---------------------------------------------------------------- plan, recette et propriétaires

def _section_14():
    plan = PLAN.read_text(encoding="utf-8")
    titre = "## 14. Mires ArUco des points, recalage et mode course (vague 7)"
    assert titre in plan
    s14 = plan[plan.index(titre):]
    fin = s14.find("\n## 15.")
    return plan, s14 if fin < 0 else s14[:fin]


def test_plan_section_14():
    plan, s14 = _section_14()
    for titre in ("### 14.1 Les décisions et qui les réalise", "### 14.2 Les mires des points (agent ArUco)",
                  "### 14.3 Le PDF des mires et la commande en ligne (agent ArUco)",
                  "### 14.4 Le recalage (agent Recalage)",
                  "### 14.5 La caméra de la tête : conteneur, diagnostic, Gazebo (agent Caméra de la tête)",
                  "### 14.6 Le mode course (agent Mode course)", "### 14.7 L'interface", "### 14.8 Les routes nouvelles",
                  "### 14.9 Critères de recette 43 à 48", "### 14.10 Ce qui reste à vérifier sur le robot",
                  "### 14.11 Les agents de la vague 7", "### 14.12 Dépendances entre agents"):
        assert titre in s14, titre
    for mot in ("DICT_4X4_50", "13 à 18", "prochain_numero", "pose_arret_liee", "pose_arrivee_liee", "pose_cible",
                "Au sol, 0 m", "0,6", "0,45 m", "solvePnPGeneric", "SOLVEPNP_IPPE", "pose_robot_depuis_mire",
                "/recalage/etat", "/recalage/demande", "/reperage/demander", "/cmd_vel", "/faux_slam/decalage",
                "retour automatique attend", "demarrer_avec_navigation", "/camera_tete/image/compressed",
                "G1_CAMERA_TETE", "camera_tete:=auto", "mire_<numero>", "modes_marche", "[500, 501, 801, 802]",
                "course:=auto", "MESSAGE_DANSE_EN_COURSE", "salles.mire", "salles.imprimer-mires",
                "navigation.recaler", "zone-recalage", "reglages-robot", "pdftoppm", "100 mm", "N / 48",
                "rien ne repart seul"):
        assert mot in s14, mot
    for n in range(43, 49):
        assert re.search(rf"^{n}\. \*\*", s14, re.M), f"critère {n} absent de la section 14"
    assert "section 14 en entier" in plan[:plan.index("## 1. Le but")]


def test_exemples_du_plan_conformes():
    """Les exemples JSON de la section 14 suivent un schéma de la vague 7 ; l'exemple YAML de 14.2, le schéma salles."""
    _, s14 = _section_14()
    blocs = [json.loads(b) for b in re.findall(r"```json\n(.*?)```", s14, re.S)]
    assert blocs
    for b in blocs:
        assert any(L.valider_donnees(nom, b) == [] for nom in NOUVEAUX), b
    yamls = [yaml.safe_load(b) for b in re.findall(r"```yaml\n(.*?)```", s14, re.S)]
    assert yamls and L.valider_donnees("salles", yamls[0]) == [] and "mire" in yamls[0][0]


def test_tout_sh_compte_48_criteres():
    tout = TOUT.read_text(encoding="utf-8")
    assert re.search(r"^TOUS=\(" + " ".join(str(n) for n in range(1, 49)) + r"\)$", tout, re.M)
    assert "N / 48" in tout
    for n in range(43, 49):
        assert re.search(rf"\[{n}\]=\d+", tout), f"délai du critère {n}"
    lisez = (RACINE / "tests_e2e" / "LISEZMOI.md").read_text(encoding="utf-8")
    for n in range(43, 49):
        assert re.search(rf"`critere_{n}_[a-z_]+\.sh`", lisez), n
    assert "N / 48" in lisez


def test_table_des_proprietaires_sans_recouvrement():
    """Aucun chemin (dossier, fichier ou motif) de la table 14.11 n'est à deux agents."""
    _, s14 = _section_14()
    table = s14[s14.index("### 14.11"):s14.index("### 14.12")]
    lignes = [x for x in table.splitlines() if x.startswith("| ") and not x.startswith("| Agent") and "---" not in x]
    assert len(lignes) == 5
    agents = {}
    for ligne in lignes:
        cellules = ligne.split(" | ")
        agents[cellules[0].strip("| ").strip()] = (_revendications(cellules[2]), cellules[1])
    for agent, domaine in (("ArUco", 161), ("Recalage", 162), ("Caméra de la tête", 163), ("Mode course", 164)):
        assert str(domaine) in agents[agent][1] and "`v7_" in agents[agent][1] and str(8000 + domaine) in agents[agent][1]
    conflits = []
    noms = sorted(agents)
    for i, a in enumerate(noms):
        (chemins_a, sauf_a), _ = agents[a]
        for b in noms[i + 1:]:
            (chemins_b, sauf_b), _ = agents[b]
            for x in chemins_a:
                for y in chemins_b:
                    if _se_recouvrent(x, y) and y not in sauf_a and x not in sauf_b:
                        conflits.append((a, x, b, y))
    assert conflits == []
    proprietaire = {c: n for n, ((chemins, _), _) in agents.items() for c in chemins}
    for chemin, agent in (("atelier/lieu/mires.py", "ArUco"), ("atelier/mires/", "ArUco"),
                          ("atelier/web/js/ecrans/salles.js", "ArUco"), ("atelier/web/js/carte3d/", "ArUco"),
                          ("outils/mire.py", "ArUco"), ("atelier/recalage/", "Recalage"),
                          ("atelier/lieu/recalage.py", "Recalage"), ("ws/src/g1_nav/g1_nav/guide.py", "Recalage"),
                          ("atelier/scan/faux_slam.py", "Recalage"), ("atelier/web/js/coque/recalage.js", "Recalage"),
                          ("docker/", "Caméra"), ("ws/src/g1_sim/", "Caméra"), ("atelier/diagnostic/", "Caméra"),
                          ("atelier/lieu/diagnostic.py", "Caméra"), ("ws/src/g1_bridge/", "Mode course"),
                          ("ws/src/g1_jumeau/", "Mode course"), ("ws/src/g1_nav/launch/navigation.launch.py", "Mode"),
                          ("atelier/lieu/pilotage.py", "Mode course"), ("atelier/serveur/main.py", "Contrats"),
                          ("atelier/web/js/coque/ruban.js", "Contrats"), ("tests_e2e/tout.sh", "Contrats"),
                          ("atelier/lieu/", "Contrats")):
        assert proprietaire[chemin].startswith(agent), (chemin, proprietaire[chemin])
    contrats = next(n for n in agents if n.startswith("Contrats"))
    assert {"atelier/lieu/mires.py", "atelier/lieu/recalage.py", "atelier/lieu/pilotage.py",
            "atelier/lieu/diagnostic.py"} <= agents[contrats][0][1]
    # les fichiers et dossiers nommés existent tous (les critères, outils et tests à venir mis à part)
    for (chemins, _), _ in agents.values():
        for c in chemins:
            if not any(x in c for x in "*?[") and "critere_" not in c and "outils_" not in c and "test_" not in c:
                assert (RACINE / c.rstrip("/")).exists(), c


def test_lieux_existants_toujours_valides():
    for nom in ("demo", "seance", "bomboclat", "demo_scan"):
        dossier = RACINE / "lieux" / nom
        if not (dossier / "lieu.yaml").is_file():
            continue
        r = L.valider_lieu(dossier)
        assert not [m for m in r.erreurs if "mire" in m], nom
    assert L.valider_lieu(DEMO).ok
