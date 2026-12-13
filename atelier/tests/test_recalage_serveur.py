"""Les routes /api/recalage/* et le lancement du recalage avec la navigation (vague 7, sections 14.4 et 14.8 du plan) :
agent Recalage. Sans ROS : le pont ROS 2 du serveur est remplacé par un faux (dernier /recalage/etat et /guide/etat
donnés par le test, publications notées), g1-recalage, g1-monde et g1-guide par de fausses commandes.

Accroches de la navigation : rien sans mire ; avec des mires, g1-recalage avec le lieu, l'étage, suivre_pont et le
modèle des pas selon le mode ; commande absente : un avertissement ; la simulation (POST /api/simulation/demarrer puis
arreter) lance et arrête le nœud. Routes : état (points à mire, automatique), « Recaler maintenant » (503 sans ROS 2,
409 sans nœud ou sans mire dans l'étage, 404, 422, 409 en route ou pendant un recalage, demande conforme, source
atelier), annuler, démarrer et arrêter à la main ; jamais d'erreur 500 ; aucun sujet ROS dans les phrases.
"""
import json
import os
import signal
import sys
import time

import pytest

from atelier import lieu as L
from atelier.lieu import recalage as R
from atelier.lieu.validation import valider_donnees
from atelier.serveur.pont_ros import PontRos

from .test_recalage_communs import mires_du_critere, poser_mires
from .test_serveur_communs import attendre, faux_bin, journaux, lieux, processus_vivant  # noqa: F401

FAUX_RECALAGE = r'''#!{python}
"""Faux g1-recalage des tests du serveur : note ses arguments, puis attend (ou s'arrête si FAUX_RECALAGE_ECHEC)."""
import os, sys, time
with open(os.environ["FAUX_JOURNAL"], "a") as f:
    f.write("g1-recalage " + " ".join(sys.argv[1:]) + "\n")
with open(os.environ["FAUX_JOURNAL"] + ".pids", "a") as f:
    f.write(f"{{os.getpid()}}\n")
if os.environ.get("FAUX_RECALAGE_ECHEC"):
    print("g1-recalage : erreur : lieu illisible", flush=True)
    sys.exit(1)
time.sleep(120)
'''


class FauxPont(PontRos):
    """Le pont ROS 2 du serveur, sans ROS : derniers messages donnés par le test, publications notées."""

    def __init__(self):
        super().__init__()
        self.actif = True
        self.derniers = {}
        self.publies = []
        self.ecoutent = 1

    def dernier(self, sujet):
        return self.derniers.get(sujet)

    def publier_json(self, sujet, donnees):
        self.publies.append((sujet, donnees))
        return self.ecoutent

    def abonnes_aller(self):
        return 0


def etat_frais(**champs):
    d = dict(R.EXEMPLE_ETAT_FINI, age_recu_s=0.3, perime=False)
    d.update(champs)
    return d


@pytest.fixture
def banc(lieux, faux_bin, monkeypatch):  # noqa: F811
    from fastapi.testclient import TestClient
    from atelier.serveur.main import creer_app
    faux_bin.ecrire("g1-recalage", FAUX_RECALAGE)
    monkeypatch.delenv("FAUX_RECALAGE_ECHEC", raising=False)
    app = creer_app(ros=False)
    pont = FauxPont()
    app.state.atelier.pont = pont
    with TestClient(app) as client:
        client.pont, client.etat, client.faux_bin, client.lieux = pont, app.state.atelier, faux_bin, lieux
        yield client


def avec_mires(dossier):
    salles = [s.vers_dict() for s in L.charger_salles(dossier)]
    assert poser_mires(dossier, mires_du_critere(salles)).ok


def appels_recalage(banc):
    return [a for a in banc.faux_bin.appels() if a.startswith("g1-recalage")]


def sans_jargon(texte):
    return "/recalage" not in texte and "/guide" not in texte and "ros2" not in texte


# ---------------------------------------------------------------- accroches de la navigation

def test_rien_sans_mire(banc):
    from atelier.serveur.routes import recalage as RR
    dossier = banc.lieux / "demo"
    assert RR.demarrer_avec_navigation(banc.etat, "demo", "rdc", "simu", dossier) is None
    assert RR.ROLE not in banc.etat.gestionnaire.processus and not appels_recalage(banc)
    assert RR.arreter_avec_navigation(banc.etat) is None


@pytest.mark.parametrize("mode,suivre_pont,modele", [("simu", "false", "simulation"),
                                                     ("repetition", "true", "simulation"),
                                                     ("robot", "true", "robot")])
def test_lance_avec_la_navigation_selon_le_mode(banc, mode, suivre_pont, modele):
    from atelier.serveur.routes import recalage as RR
    dossier = banc.lieux / "demo"
    avec_mires(dossier)
    assert RR.demarrer_avec_navigation(banc.etat, "demo", "rdc", mode, dossier) is None
    assert attendre(lambda: appels_recalage(banc))
    assert appels_recalage(banc) == [f"g1-recalage --lieu {dossier} --etage rdc -- --ros-args -p "
                                     f"suivre_pont:={suivre_pont} -p modele:={modele}"]
    p = banc.etat.gestionnaire.processus[RR.ROLE]
    assert p.en_cours and p.infos["mode"] == mode
    pid = p.popen.pid
    assert RR.arreter_avec_navigation(banc.etat) is None
    assert attendre(lambda: not processus_vivant(pid), 5)


def test_sans_mode_connu_les_reglages_du_vrai_robot(banc):
    """Corrections après revue : lancé à la main sans navigation de l'Atelier (elle tourne peut-être au terminal, sur
    le vrai robot), le nœud suit le pont (verrou, mode de marche) et prend le modèle des pas du vrai robot."""
    from atelier.serveur.routes import recalage as RR
    dossier = banc.lieux / "demo"
    assert RR._arguments(dossier, "rdc", None)[-4:] == ["-p", "suivre_pont:=true", "-p", "modele:=robot"]
    avec_mires(dossier)
    assert banc.etat.mode_navigation() is None
    r = banc.post("/api/recalage/demarrer", json={"lieu": "demo"})
    assert r.status_code == 200, r.text
    assert r.json()["arguments"][-4:] == ["-p", "suivre_pont:=true", "-p", "modele:=robot"]
    assert attendre(lambda: appels_recalage(banc))
    assert appels_recalage(banc)[-1].endswith("-p suivre_pont:=true -p modele:=robot")
    assert banc.etat.gestionnaire.processus[RR.ROLE].infos["mode"] is None
    assert banc.post("/api/recalage/arreter").json()["arrete"]


def test_commande_absente_un_avertissement(banc):
    from atelier.serveur.routes import recalage as RR
    dossier = banc.lieux / "demo"
    avec_mires(dossier)
    banc.faux_bin.retirer("g1-recalage")
    message = RR.demarrer_avec_navigation(banc.etat, "demo", "rdc", "simu", dossier)
    assert "g1-recalage" in message and "sans lui" in message
    assert RR.demarrer_avec_navigation(banc.etat, "demo", "rdc", "simu", banc.lieux / "inconnu") is None


def test_la_simulation_lance_et_arrete_le_recalage(banc):
    dossier = banc.lieux / "demo"
    avec_mires(dossier)
    assert banc.post("/api/lieux/demo/etages/rdc/monde/generer").status_code == 200
    r = banc.post("/api/simulation/demarrer", json={"lieu": "demo", "etage": "rdc"})
    assert r.status_code == 200, r.text
    e = r.json()
    assert e["processus"]["recalage"]["en_cours"] and e["simulation"]["avertissements"] == []
    assert attendre(lambda: appels_recalage(banc))
    assert "suivre_pont:=false" in appels_recalage(banc)[0]
    pid = banc.etat.gestionnaire.processus["recalage"].popen.pid
    d = banc.get("/api/recalage/etat").json()
    assert d["lance"] and d["lieu"] == "demo" and sorted(p["salle"] for p in d["points"]) == ["accueil", "b204", "cdi"]
    assert d["automatique"] is True and d["tourne"] is False and d["etat"] is None
    r = banc.post("/api/simulation/arreter")
    assert r.status_code == 200 and not r.json()["processus"]["recalage"]["en_cours"]
    assert attendre(lambda: not processus_vivant(pid), 5)


# ---------------------------------------------------------------- état

def test_etat_sans_rien(banc):
    d = banc.get("/api/recalage/etat").json()
    assert d == {"lance": False, "tourne": False, "etat": None, "processus": None, "automatique": None, "points": [],
                 "lieu": None, "etage": None}
    banc.pont.derniers[R.SUJET_ETAT] = etat_frais(automatique=False)
    d = banc.get("/api/recalage/etat").json()
    assert d["tourne"] is True and d["automatique"] is False and d["etat"]["etat"] == "fini"
    banc.pont.derniers[R.SUJET_ETAT] = etat_frais(age_recu_s=8.0)
    assert banc.get("/api/recalage/etat").json()["tourne"] is False


# ---------------------------------------------------------------- « Recaler maintenant »

def lancer_a_la_main(banc):
    avec_mires(banc.lieux / "demo")
    r = banc.post("/api/recalage/demarrer", json={"lieu": "demo"})
    assert r.status_code == 200, r.text
    return r.json()


def test_recaler_refus_clairs(banc):
    r = banc.post("/api/recalage/recaler", json={})
    assert r.status_code == 409 and "navigation" in r.json()["detail"] and sans_jargon(r.json()["detail"])
    banc.pont.actif = False
    assert banc.post("/api/recalage/recaler", json={}).status_code == 503
    banc.pont.actif = True
    lancer_a_la_main(banc)
    banc.pont.derniers[R.SUJET_ETAT] = etat_frais()
    r = banc.post("/api/recalage/recaler", json={"salle": "grenier"})
    assert r.status_code == 404 and "grenier" in r.json()["detail"]
    r = banc.post("/api/recalage/recaler", json={"salle": "amphi"})
    assert r.status_code == 422 and "n'a pas de mire" in r.json()["detail"]
    assert banc.post("/api/recalage/recaler", json={"salle": "../x"}).status_code == 400
    assert banc.post("/api/recalage/recaler", content=b"pas du json",
                     headers={"Content-Type": "application/json"}).status_code == 400
    banc.pont.derniers["/guide/etat"] = {"version": 1, "etat": "en_route", "cible": "cdi", "age_recu_s": 0.2}
    r = banc.post("/api/recalage/recaler", json={"salle": "b204"})
    assert r.status_code == 409 and "en route" in r.json()["detail"]
    banc.pont.derniers["/guide/etat"] = {"version": 1, "etat": "arrive", "cible": "b204", "age_recu_s": 0.2}
    banc.pont.derniers[R.SUJET_ETAT] = dict(R.EXEMPLE_ETAT_RECALAGE, age_recu_s=0.2)
    r = banc.post("/api/recalage/recaler", json={"salle": "b204"})
    assert r.status_code == 409 and "déjà en cours" in r.json()["detail"]
    assert not banc.pont.publies


def test_recaler_sans_mire_dans_l_etage(banc):
    r = banc.post("/api/recalage/demarrer", json={"lieu": "demo", "etage": "rdc"})
    assert r.status_code == 200 and "pas encore de mire" in r.json()["avertissement"]
    r = banc.post("/api/recalage/recaler", json={})
    assert r.status_code == 409 and "Mire ArUco" in r.json()["detail"]


def test_recaler_et_annuler_publient_des_demandes_conformes(banc):
    lancer_a_la_main(banc)
    banc.pont.derniers[R.SUJET_ETAT] = etat_frais()
    banc.pont.derniers["/guide/etat"] = {"version": 1, "etat": "arrive", "cible": "b204", "age_recu_s": 0.2}
    r = banc.post("/api/recalage/recaler", json={"salle": "b204"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["envoye"] and d["salle"] == "b204" and d["ecoutent"] == 1
    sujet, demande = banc.pont.publies[-1]
    assert sujet == R.SUJET_DEMANDE and demande["action"] == "recaler" and demande["salle"] == "b204"
    assert demande["source"] == "atelier" and demande["id"] == d["id"]
    assert valider_donnees("demande_recalage", demande) == []
    r = banc.post("/api/recalage/recaler")                                  # sans corps : le point le plus proche
    assert r.status_code == 200 and "salle" not in banc.pont.publies[-1][1]
    r = banc.post("/api/recalage/annuler", json={})
    assert r.status_code == 200 and r.json()["envoye"]
    # corrections après revue : « Annuler » n'est pas un ARRÊT (la visite continue), la réponse ne dit plus le contraire
    assert "ne se replace plus" in r.json()["detail"] and "ARRÊT" in r.json()["detail"]
    assert "est arrêté" not in r.json()["detail"] and sans_jargon(r.json()["detail"])
    assert banc.pont.publies[-1][1]["action"] == "annuler"
    assert valider_donnees("demande_recalage", banc.pont.publies[-1][1]) == []
    banc.pont.ecoutent = 0
    r = banc.post("/api/recalage/annuler")
    assert r.status_code == 200 and not r.json()["envoye"] and "Aucun recalage" in r.json()["detail"]


# ---------------------------------------------------------------- démarrer et arrêter à la main

def test_demarrer_et_arreter_a_la_main(banc, monkeypatch):
    assert banc.post("/api/recalage/demarrer", json={}).status_code == 422
    assert banc.post("/api/recalage/demarrer", json={"lieu": "nulle_part"}).status_code == 404
    assert banc.post("/api/recalage/demarrer", json={"lieu": "demo", "etage": "cave"}).status_code == 404
    d = lancer_a_la_main(banc)
    assert d["lance"] and "avertissement" not in d
    assert appels_recalage(banc)[-1].startswith(f"g1-recalage --lieu {banc.lieux / 'demo'} --etage rdc")
    e = banc.get("/api/recalage/etat").json()
    assert e["lance"] and e["lieu"] == "demo" and len(e["points"]) == 3
    r = banc.post("/api/recalage/arreter")
    assert r.status_code == 200 and r.json()["arrete"]
    assert not banc.post("/api/recalage/arreter").json()["arrete"]
    monkeypatch.setenv("FAUX_RECALAGE_ECHEC", "1")
    r = banc.post("/api/recalage/demarrer", json={"lieu": "demo"})
    assert r.status_code == 502 and "lieu illisible" in r.json()["sortie"]
    banc.pont.actif = False
    monkeypatch.delenv("FAUX_RECALAGE_ECHEC")
    assert banc.post("/api/recalage/demarrer", json={"lieu": "demo"}).status_code == 503


def test_jamais_d_erreur_500(banc):
    for methode, url, corps in (("get", "/api/recalage/etat", None), ("post", "/api/recalage/recaler", "[1]"),
                                ("post", "/api/recalage/recaler", "null"), ("post", "/api/recalage/annuler", "{"),
                                ("post", "/api/recalage/demarrer", '{"lieu": 3}'),
                                ("post", "/api/recalage/demarrer", '{"lieu": "demo", "etage": 7}'),
                                ("post", "/api/recalage/arreter", None)):
        kw = {} if corps is None else {"content": corps.encode(), "headers": {"Content-Type": "application/json"}}
        r = getattr(banc, methode)(url, **kw)
        assert r.status_code < 500 or r.status_code == 503, (url, corps, r.status_code, r.text)
        if r.status_code >= 400:
            assert r.json()["detail"] and sans_jargon(r.json()["detail"]), r.text
    _ = (json, os, signal, sys, time)
