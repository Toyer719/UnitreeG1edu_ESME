"""DELETE /api/lieux/{id} : supprimer un lieu depuis l'Atelier, sans jamais rien effacer (fastapi.testclient).

Le dossier du lieu est déplacé dans $ATELIER_LIEUX/.corbeille/<id>_<AAAA-MM-JJ_HHhMMSS>. Refus en français : id mal
formé (400), lieu inconnu (404), lieu des tests (403), lieu en service (409 : simulation, répétition, navigation du
robot, scan, séance ouverte, autre processus du serveur). Ni ROS 2, ni Gazebo, ni robot : fausses commandes g1-*
(test_serveur_communs), $ATELIER_LIEUX temporaire.
"""
import os
import re
import shlex
import subprocess
import time

from atelier import lieu as L

from .test_serveur_communs import attendre, client, faux_bin, journaux, lieux, processus_vivant  # noqa: F401

NOM_CORBEILLE = re.compile(r"^essai_\d{4}-\d{2}-\d{2}_\d{2}h\d{4}(_\d+)?$")


def _erreur(r, statut):
    """La réponse est une erreur au format de l'Atelier, en français."""
    assert r.status_code == statut, (r.status_code, r.text)
    d = r.json()
    assert isinstance(d["detail"], str) and d["detail"]
    return d["detail"]


def _creer(client, ident="essai", nom="Lycée d'essai"):
    r = client.post("/api/lieux", json={"id": ident, "nom": nom, "largeur": 12, "profondeur": 8})
    assert r.status_code == 201, r.text


def _ids(client):
    return [x["id"] for x in client.get("/api/lieux").json()]


def _empreintes(dossier):
    return {str(p.relative_to(dossier)): p.read_bytes() for p in sorted(dossier.rglob("*")) if p.is_file()}


def _rien_n_a_bouge(lieux, ident="essai"):
    return (lieux / ident / "lieu.yaml").is_file() and not (lieux / ".corbeille").exists()


# ---------------------------------------------------------------- suppression

def test_supprimer_un_lieu_le_range_dans_la_corbeille(client, lieux):
    _creer(client)
    # ce qu'un lieu contient de précieux : une carte et un scan faits avec le robot
    (lieux / "essai" / "cartes").mkdir(exist_ok=True)
    (lieux / "essai" / "cartes" / "rdc.pgm").write_bytes(b"P5\n2 1\n255\n\x00\xfe")
    (lieux / "essai" / "scans" / "2026-12-01_10h00").mkdir(parents=True)
    (lieux / "essai" / "scans" / "2026-12-01_10h00" / "nuage.pcd").write_bytes(b"\x00points\xff")
    avant = _empreintes(lieux / "essai")
    assert client.get("/api/etat").json()["corbeille"] == str(lieux / ".corbeille")

    r = client.delete("/api/lieux/essai")
    assert r.status_code == 200, r.text
    d = r.json()
    assert set(d) == {"supprime", "nom", "corbeille", "remettre", "detail"}
    assert (d["supprime"], d["nom"]) == ("essai", "Lycée d'essai")
    range_dans = lieux / ".corbeille" / os.path.basename(d["corbeille"])
    assert d["corbeille"] == str(range_dans) and NOM_CORBEILLE.match(range_dans.name), d["corbeille"]
    assert d["corbeille"] in d["detail"] and "Lycée d'essai" in d["detail"] and "rien n'est effacé" in d["detail"]
    # le dossier est dans la corbeille, entier ; il n'est plus un lieu
    assert not (lieux / "essai").exists()
    assert _empreintes(range_dans) == avant and "scans/2026-12-01_10h00/nuage.pcd" in avant
    assert _ids(client) == ["demo"]
    assert L.lister_lieux() == [lieux / "demo"]
    assert "n'existe pas" in _erreur(client.get("/api/lieux/essai"), 404)
    assert "n'existe pas" in _erreur(client.delete("/api/lieux/essai"), 404)       # deux fois : déjà supprimé
    # la commande donnée par la réponse le remet à sa place, tel quel
    assert shlex.split(d["remettre"]) == ["mv", str(range_dans), str(lieux / "essai")]
    subprocess.run(shlex.split(d["remettre"]), check=True)
    assert _ids(client) == ["demo", "essai"] and _empreintes(lieux / "essai") == avant
    assert client.get("/api/lieux/essai").json()["nom"] == "Lycée d'essai"


def test_deux_suppressions_du_meme_id(client, lieux):
    """Supprimé, recréé sous le même id, supprimé encore (même dans la même seconde) : deux dossiers distincts."""
    chemins = []
    for nom in ("Premier essai", "Second essai"):
        _creer(client, nom=nom)
        r = client.delete("/api/lieux/essai")
        assert r.status_code == 200, r.text
        chemins.append(r.json()["corbeille"])
    assert chemins[0] != chemins[1]
    assert sorted(p.name for p in (lieux / ".corbeille").iterdir()) == sorted(os.path.basename(c) for c in chemins)
    assert all(NOM_CORBEILLE.match(os.path.basename(c)) for c in chemins)
    assert [L.charger_fiche(c).nom for c in chemins] == ["Premier essai", "Second essai"]
    assert _ids(client) == ["demo"]


def test_un_lieu_au_fichier_invalide_se_supprime(client, lieux):
    _creer(client)
    (lieux / "essai" / "lieu.yaml").write_text("nom: [pas fini\n", encoding="utf-8")
    assert client.get("/api/lieux").json()[1]["erreur"]
    d = client.delete("/api/lieux/essai")
    assert d.status_code == 200, d.text
    assert d.json()["nom"] == "essai" and _ids(client) == ["demo"]
    assert (lieux / ".corbeille" / os.path.basename(d.json()["corbeille"]) / "lieu.yaml").read_text() == "nom: [pas fini\n"


# ---------------------------------------------------------------- refus

def test_lieu_inconnu_ou_id_mal_forme(client, lieux):
    _creer(client)
    assert "n'existe pas" in _erreur(client.delete("/api/lieux/inconnu"), 404)
    # un id mal formé ne peut pas sortir du dossier des lieux, ni viser la corbeille
    for ident in ("..%2E", "Demo", ".corbeille", "essai.", "a" * 41):
        assert "identifiant" in _erreur(client.delete("/api/lieux/" + ident), 400), ident
    # un chemin à la place de l'id n'arrive même pas à la route
    assert client.delete("/api/lieux/essai%2F..%2Fdemo").status_code in (404, 405)
    assert client.delete("/api/lieux/").status_code in (404, 405)
    assert _rien_n_a_bouge(lieux) and _rien_n_a_bouge(lieux, "demo") and _ids(client) == ["demo", "essai"]


def test_le_lieu_des_tests_est_protege(client, lieux):
    detail = _erreur(client.delete("/api/lieux/demo"), 403)
    assert detail == "Le lieu « demo » sert aux tests de l'Atelier : il ne peut pas être supprimé."
    assert _rien_n_a_bouge(lieux, "demo") and _ids(client) == ["demo"]


def test_dossier_impossible_a_deplacer(client, lieux):
    _creer(client)
    (lieux / ".corbeille").write_text("pas un dossier", encoding="utf-8")
    assert "n'a pas été supprimé" in _erreur(client.delete("/api/lieux/essai"), 503)
    assert (lieux / "essai" / "lieu.yaml").is_file() and _ids(client) == ["demo", "essai"]


# ---------------------------------------------------------------- lieu en service

def _generer(client):
    assert client.post("/api/lieux/essai/etages/rdc/monde/generer").status_code == 200


def test_refus_pendant_la_simulation_ou_la_repetition(client, lieux, faux_bin):
    _creer(client)
    _generer(client)
    for mode, phrase, bouton in (("simu", "La simulation tourne sur le lieu « essai »", "Simuler › Arrêter"),
                                 ("repetition", "La répétition sans robot tourne sur le lieu « essai »",
                                  "Naviguer › Arrêter")):
        r = client.post("/api/simulation/demarrer", json={"lieu": "essai", "etage": "rdc", "mode": mode})
        assert r.status_code == 200, r.text
        detail = _erreur(client.delete("/api/lieux/essai"), 409)
        assert phrase in detail and bouton in detail, detail
        assert (lieux / "essai" / "lieu.yaml").is_file() and not (lieux / ".corbeille").exists()
        pids = faux_bin.pids()
        assert client.post("/api/simulation/arreter").status_code == 200
        assert attendre(lambda: not any(processus_vivant(p) for p in pids), 10)
    # un autre lieu que celui de la simulation se supprime pendant qu'elle tourne
    _creer(client, "autre", "Autre lieu")
    assert client.post("/api/simulation/demarrer", json={"lieu": "essai", "etage": "rdc"}).status_code == 200
    assert client.delete("/api/lieux/autre").status_code == 200
    _erreur(client.delete("/api/lieux/essai"), 409)
    assert client.post("/api/simulation/arreter").status_code == 200
    # tout est arrêté : le lieu se supprime
    assert client.delete("/api/lieux/essai").status_code == 200
    assert _ids(client) == ["demo"]


def test_refus_pendant_la_navigation_du_robot(client, lieux):
    """Mode robot : le conteneur du Jetson tourne (simulation["en_cours"]) jusqu'à « Arrêter »."""
    _creer(client)
    etat = client.app.state.atelier
    etat.simulation = {"lieu": "essai", "etage": "rdc", "dossier": str(lieux / "essai"), "monde": None,
                       "debut": time.time(), "avertissements": [], "mode": "robot", "en_cours": True}
    detail = _erreur(client.delete("/api/lieux/essai"), 409)
    assert "La navigation du robot tourne sur le lieu « essai »" in detail and "Naviguer › Arrêter" in detail
    assert _rien_n_a_bouge(lieux)
    etat.simulation["en_cours"] = False                 # « Arrêter » : g1-jetson arreter a rendu la main
    assert client.delete("/api/lieux/essai").status_code == 200


def test_refus_pendant_un_scan(client, lieux):
    _creer(client)
    s = L.creer_session(lieux / "essai", "rdc", "simu", nom="Scan du matin")
    L.maj_session(lieux / "essai", s["id"], processus=L.infos_processus())     # ce processus : il est vivant
    detail = _erreur(client.delete("/api/lieux/essai"), 409)
    assert "Un scan est en cours dans le lieu « essai »" in detail and "Scan du matin" in detail and "« Fin »" in detail
    assert _rien_n_a_bouge(lieux)
    # pendant le traitement aussi ; une fois le scan fini (ici en échec), le lieu se supprime avec son scan
    L.maj_session(lieux / "essai", s["id"], etat="traitement", etape="carte_3d", fin=s["debut"])
    assert "état traitement" in _erreur(client.delete("/api/lieux/essai"), 409)
    L.maj_session(lieux / "essai", s["id"], etat="echec", message="arrêté pour le test")
    r = client.delete("/api/lieux/essai")
    assert r.status_code == 200, r.text
    assert (lieux / ".corbeille" / os.path.basename(r.json()["corbeille"]) / "scans" / s["id"] / "session.json").is_file()


def test_refus_pendant_une_seance(client, lieux, monkeypatch):
    import atelier.diagnostic
    monkeypatch.setenv("ATELIER_INTERFACE_ROBOT", "interface_absente_suppression")

    def pas_de_diagnostic(*a, **k):
        raise NotImplementedError()
    monkeypatch.setattr(atelier.diagnostic, "diagnostiquer", pas_de_diagnostic)
    _creer(client)
    r = client.post("/api/seance/demarrer", json={"mode": "repetition", "lieu": "essai", "etage": "rdc"})
    assert r.status_code == 200, r.text
    ident = r.json()["seance"]["id"]
    detail = _erreur(client.delete("/api/lieux/essai"), 409)
    assert f"Une séance est ouverte sur le lieu « essai » (séance {ident})" in detail and "Terminer la séance" in detail
    assert _rien_n_a_bouge(lieux)
    # la séance d'un lieu n'empêche pas d'en supprimer un autre
    _creer(client, "autre", "Autre lieu")
    assert client.delete("/api/lieux/autre").status_code == 200
    assert client.post("/api/seance/arreter", json={}).status_code == 200
    assert client.delete("/api/lieux/essai").status_code == 200


class _FauxProcessus:
    """Un processus du serveur (« Ce qui tourne ») lancé pour un lieu, comme la démo ou la voix."""

    def __init__(self, lieu, en_cours=True):
        self.infos = {"lieu": lieu, "etage": "rdc"}
        self.en_cours = en_cours

    def etat(self):
        return dict(self.infos, en_cours=self.en_cours, commande="faux", pid=None, code=None)

    def arreter(self, attente_sigint=None):
        self.en_cours = False


def test_refus_pendant_un_autre_processus_du_lieu(client, lieux):
    _creer(client)
    etat = client.app.state.atelier
    etat.gestionnaire.processus["demo"] = _FauxProcessus("essai")
    etat.gestionnaire.processus["voix"] = _FauxProcessus("essai")
    etat.gestionnaire.processus["recalage"] = _FauxProcessus("demo")           # un autre lieu : ne compte pas
    detail = _erreur(client.delete("/api/lieux/essai"), 409)
    assert "Le lieu « essai » est en cours d'utilisation (la démo, la voix)" in detail and "Ce qui tourne" in detail
    assert _rien_n_a_bouge(lieux)
    etat.gestionnaire.arreter("demo")
    assert "(la voix)" in _erreur(client.delete("/api/lieux/essai"), 409)
    etat.gestionnaire.arreter("voix")
    assert client.delete("/api/lieux/essai").status_code == 200
