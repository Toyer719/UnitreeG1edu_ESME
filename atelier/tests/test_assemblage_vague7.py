"""Ce que l'assemblage de la vague 7 a réglé entre les modules (section 14.13 du plan).

Le calque « mires » proposé par la coque, le jeton de couleur des mires, les exemples de /pont/etat qui suivent les
défauts de la vague 7 (course acceptée), « Vérifier le robot » qui reçoit le lieu de la navigation qui tourne, et la
boîte noire qui nomme les recalages.
"""
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from atelier.lieu import copier_lieu, valider_donnees, valider_message
from atelier.lieu import pilotage as P
from atelier.lieu import robot as R
from atelier.lieu.seance import GENRES_ACTION

RACINE = Path(__file__).resolve().parents[2]
WEB = RACINE / "atelier" / "web"
DEMO = RACINE / "lieux" / "demo"


def test_la_coque_propose_le_calque_des_mires():
    texte = (WEB / "js" / "coque" / "coque.js").read_text(encoding="utf-8")
    defauts = re.search(r"const defauts = \{(.*?)\};", texte, re.S).group(1)
    assert re.search(r"\bmires: true\b", defauts), "le calque des mires est visible par défaut"
    appel = re.search(r"etat\.vue\.calques\(calques, (.*?)\);", texte, re.S).group(1)
    listes = re.findall(r"\[([^\]]*)\]", appel)
    assert len(listes) == 2, appel
    for liste in listes:                         # Simulation, puis Réel
        assert "'mires'" in liste, liste
    vue = (WEB / "js" / "coque" / "vue.js").read_text(encoding="utf-8")
    assert "mires: 'Mires ArUco'" in vue


def test_jeton_des_mires_dans_le_theme_et_repli_de_la_carte_3d():
    theme = (WEB / "css" / "theme.css").read_text(encoding="utf-8")
    jeton = re.search(r"--repere-mire:\s*(#[0-9a-fA-F]{6})", theme)
    assert jeton, "--repere-mire manque dans theme.css"
    carte = (WEB / "js" / "carte3d" / "carte3d.js").read_text(encoding="utf-8")
    repli = re.search(r"\['--repere-mire',\s*'(#[0-9a-fA-F]{6})'\]", carte)
    assert repli and repli.group(1).lower() == jeton.group(1).lower()


def test_exemples_du_pont_avec_la_course():
    for exemple in (R.EXEMPLE_ETAT_PONT, R.EXEMPLE_ETAT_PONT_V5):
        assert valider_message("etat_pont", exemple) == []
        mode = exemple["mode_robot"]
        assert mode["modes_marche"] == list(P.MODES_NAVIGATION_DEFAUT) == [500, 501, 801, 802]
        assert mode["course"] is False
    en_course = dict(R.EXEMPLE_ETAT_PONT, mode_robot=dict(R.EXEMPLE_ETAT_PONT["mode_robot"], fsm=802, nom="course",
                                                           course=True))
    assert valider_message("etat_pont", en_course) == []
    faux = dict(R.EXEMPLE_ETAT_PONT, mode_robot=dict(R.EXEMPLE_ETAT_PONT["mode_robot"], course="oui"))
    assert valider_message("etat_pont", faux) != []


@pytest.fixture
def client(tmp_path, monkeypatch):
    from atelier.serveur.main import creer_app
    monkeypatch.setenv("ATELIER_LIEUX", str(tmp_path / "lieux"))
    monkeypatch.delenv("ATELIER_HOTE", raising=False)
    copier_lieu(DEMO, tmp_path / "lieux" / "demo")
    app = creer_app(ros=False)
    with TestClient(app) as c:
        c.etat = app.state.atelier
        c.racine = tmp_path
        yield c


def test_verifier_le_robot_recoit_le_lieu_de_la_navigation(client, monkeypatch):
    """En répétition, la caméra de la tête compte quand le lieu de la navigation a une mire : la route passe ce lieu à
    diagnostiquer (sans navigation : lieu None)."""
    import atelier.serveur.routes.diagnostic as D
    appels = []

    def faux_diagnostic(mode, **k):
        appels.append(dict(k, mode=mode))
        raise ValueError("essai")               # la route rend 400 en français : seul l'appel compte ici
    monkeypatch.setattr(D, "diagnostiquer", faux_diagnostic)
    client.etat.simulation = None
    r = client.get("/api/robot/diagnostic?mode=repetition")
    assert r.status_code == 400 and appels[-1]["lieu"] is None
    dossier = str(client.racine / "lieux" / "demo")
    client.etat.simulation = {"lieu": "demo", "etage": "rdc", "dossier": dossier, "mode": "repetition"}
    # rapide=1 : une autre clé que la demande d'avant (la route partage une demande pareille en cours)
    r = client.get("/api/robot/diagnostic?mode=repetition&rapide=1")
    assert r.status_code == 400 and appels[-1]["lieu"] == dossier and appels[-1]["mode"] == "repetition"


def test_la_boite_noire_nomme_les_recalages():
    from atelier.seance.actions import decrire, ligne_action
    assert "recalage" in GENRES_ACTION
    assert decrire("POST", "/api/recalage/recaler", {"salle": "cdi"}, None, {"cdi": "CDI"}) == \
        ("recalage", "Recaler maintenant : CDI")
    action = {"t": "2026-12-12T14:05:41.218+01:00", "methode": "POST", "chemin": "/api/recalage/annuler",
              "requete": {}, "statut": 200, "reponse": {"envoye": True, "id": "atelier-1"}, "duree_ms": 3.0,
              "client": "local"}
    ligne = ligne_action(action, debut=None, mode="repetition")
    assert ligne["genre"] == "recalage" and ligne["texte"] == "Annuler le recalage"
    assert valider_donnees("action_seance", ligne) == []
