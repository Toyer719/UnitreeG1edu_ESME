"""Les réglages du robot d'un lieu (vague 7, sections 14.6 et 14.8 du plan) : agent Mode course.

GET et PUT /api/lieux/{id}/reglages-robot, sans ROS : réglages complétés par les défauts, modes de la navigation
(marche et course par défaut), ce que la navigation qui tourne accepte, écriture section par section (le reste de
lieu.yaml et les autres fichiers ne changent pas), refus en français (422, 404, 400), jamais d'erreur 500.
"""
import pytest
import yaml

from atelier import lieu as L
from atelier.lieu import recalage as R
from atelier.serveur.routes import reglages_robot as RR

from .test_contrats_vague7 import DEMO


@pytest.fixture
def client(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from atelier.serveur.main import creer_app
    monkeypatch.setenv("ATELIER_LIEUX", str(tmp_path / "lieux"))
    monkeypatch.setenv("ATELIER_INTERFACE_ROBOT", "interface_absente_v7_course")
    monkeypatch.delenv("ATELIER_HOTE", raising=False)
    L.copier_lieu(DEMO, tmp_path / "lieux" / "demo")
    app = creer_app(ros=False)
    with TestClient(app) as c:
        c.app_atelier = app
        c.dossier = tmp_path / "lieux" / "demo"
        yield c


URL = "/api/lieux/demo/reglages-robot"


def test_lire_les_defauts(client):
    r = client.get(URL)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["lieu"] == "demo" and d["course"] is True
    assert d["robot"] == R.ROBOT_DEFAUT and d["recalage"] == R.RECALAGE_DEFAUT
    assert d["fichier"] == {"robot": None, "recalage": None}
    assert d["defauts"] == {"robot": R.ROBOT_DEFAUT, "recalage": R.RECALAGE_DEFAUT}
    assert d["modes_navigation"] == [500, 501, 801, 802]
    assert d["maintenant"] == {"navigation": None, "mode_robot": None, "modes_pont": None,
                               "course_acceptee": None, "a_relancer": False}


def test_refuser_la_course_puis_l_accepter(client):
    dossier = client.dossier
    salles_avant = (dossier / "salles.yaml").read_bytes()
    lieu_avant = yaml.safe_load((dossier / "lieu.yaml").read_text(encoding="utf-8"))
    r = client.put(URL, json={"robot": {"course": False}})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["enregistre"] == ["lieu.yaml"] and "ok" in d["rapport"]
    assert d["reglages"]["course"] is False and d["reglages"]["modes_navigation"] == [500, 501, 801]
    ecrit = yaml.safe_load((dossier / "lieu.yaml").read_text(encoding="utf-8"))
    assert ecrit["robot"] == {"course": False}
    assert {k: v for k, v in ecrit.items() if k != "robot"} == lieu_avant      # le reste ne change pas
    assert (dossier / "salles.yaml").read_bytes() == salles_avant
    g = client.get(URL).json()
    assert g["course"] is False and g["fichier"]["robot"] == {"course": False}
    assert R.modes_navigation(dossier) == [500, 501, 801]
    # de nouveau acceptée
    assert client.put(URL, json={"robot": {"course": True}}).json()["reglages"]["modes_navigation"] == \
        [500, 501, 801, 802]


def test_ecriture_section_par_section(client):
    dossier = client.dossier
    camera = R.reglages_robot()["camera_tete"]
    camera["position"]["z"] = 1.15
    camera["champ_horizontal_deg"] = 60.0
    assert client.put(URL, json={"robot": {"camera_tete": camera}}).status_code == 200
    # la course seule : la caméra reste
    assert client.put(URL, json={"robot": {"course": False}}).status_code == 200
    d = client.get(URL).json()
    assert d["robot"]["camera_tete"]["position"]["z"] == 1.15 and d["course"] is False
    # un champ à null : retiré (le défaut revient) ; la section recalage ne bouge pas
    assert client.put(URL, json={"recalage": {"tolerance_m": 0.08, "automatique": False}}).status_code == 200
    assert client.put(URL, json={"robot": {"camera_tete": None}}).status_code == 200
    d = client.get(URL).json()
    assert d["fichier"]["robot"] == {"course": False}
    assert d["robot"]["camera_tete"] == R.ROBOT_DEFAUT["camera_tete"]
    assert d["recalage"]["tolerance_m"] == 0.08 and d["recalage"]["automatique"] is False
    assert d["recalage"]["ecart_max_m"] == R.RECALAGE_DEFAUT["ecart_max_m"]
    # null : toute la section retirée, lieu.yaml sans section robot
    assert client.put(URL, json={"robot": None}).status_code == 200
    ecrit = yaml.safe_load((dossier / "lieu.yaml").read_text(encoding="utf-8"))
    assert "robot" not in ecrit and ecrit["recalage"] == {"tolerance_m": 0.08, "automatique": False}
    assert client.put(URL, json={"recalage": None}).status_code == 200
    assert client.get(URL).json()["fichier"] == {"robot": None, "recalage": None}


@pytest.mark.parametrize("corps, mot", [
    ({"robot": {"course": "oui"}}, "course"),
    ({"recalage": {"tolerance_m": 5.0}}, "tolerance_m"),
    ({"robot": {"vitesse": 2}}, "vitesse"),
    ({"robot": {"camera_tete": {"champ_horizontal_deg": 10}}}, "champ_horizontal_deg"),
    ({"salle": "b204"}, "champ inconnu"),
    ({}, "rien à enregistrer"),
    ({"robot": 3}, "doit être un objet"),
    ([1, 2], "objet JSON"),
    (None, "objet JSON"),
])
def test_refus_en_francais_rien_d_ecrit(client, corps, mot):
    avant = (client.dossier / "lieu.yaml").read_bytes()
    r = client.put(URL, json=corps)
    assert r.status_code == 422, r.text
    d = r.json()
    texte = d["detail"] + " ".join(d.get("erreurs", []))
    assert mot in texte and "Traceback" not in texte
    assert (client.dossier / "lieu.yaml").read_bytes() == avant


def test_lieu_inconnu_ou_mal_nomme(client):
    assert client.get("/api/lieux/inconnu/reglages-robot").status_code == 404
    assert client.put("/api/lieux/inconnu/reglages-robot", json={"robot": {"course": False}}).status_code == 404
    r = client.get("/api/lieux/Pas..Bon/reglages-robot")
    assert r.status_code in (400, 404) and r.json()["detail"]


def test_jamais_d_erreur_500(client):
    for corps in ("pas du json", "[[[", '{"robot": {"course": NaN}}', '{"recalage": {"pas_max": 1e400}}'):
        r = client.put(URL, content=corps, headers={"Content-Type": "application/json"})
        assert r.status_code < 500 and r.json()["detail"], (corps, r.status_code, r.text[:200])


def test_ce_que_la_navigation_qui_tourne_accepte(client, monkeypatch):
    """Le dernier /pont/etat dit les modes du pont lancé : un lieu qui refuse maintenant la course demande de
    relancer la navigation."""
    etat = client.app_atelier.state.atelier
    pont = {"etat": "pret", "perime": False, "mode_robot": {"fsm": 802, "nom": "course", "en_marche": True,
                                                             "modes_marche": [500, 501, 801, 802]}}
    monkeypatch.setattr(etat.pont, "etat_pont", lambda: dict(pont))
    monkeypatch.setattr(etat, "mode_navigation", lambda: "repetition")
    d = client.get(URL).json()
    assert d["maintenant"] == {"navigation": "repetition", "course_acceptee": True,
                               "modes_pont": [500, 501, 801, 802], "a_relancer": False,
                               "mode_robot": {"fsm": 802, "nom": "course", "course": True, "en_marche": True}}
    d = client.put(URL, json={"robot": {"course": False}}).json()["reglages"]
    assert d["maintenant"]["a_relancer"] is True and d["modes_navigation"] == [500, 501, 801]
    # un /pont/etat périmé ne compte pas
    pont["perime"] = True
    d = client.get(URL).json()
    assert d["maintenant"]["mode_robot"] is None and d["maintenant"]["a_relancer"] is False


def test_fusionner():
    assert RR.fusionner(None, {"course": False}) == {"course": False}
    assert RR.fusionner({"course": False, "camera_tete": {"x": 1}}, {"camera_tete": None}) == {"course": False}
    assert RR.fusionner({"course": False}, None) == {}
    actuelle = {"course": False}
    RR.fusionner(actuelle, {"course": True})
    assert actuelle == {"course": False}                     # jamais modifiée sur place
