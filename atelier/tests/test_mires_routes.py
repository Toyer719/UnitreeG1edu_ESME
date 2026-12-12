"""Routes des mires et commande en ligne (vague 7, sections 14.3 et 14.8 du plan) : agent ArUco.

  GET /api/lieux/{id}/mires, …/mires.pdf, …/mires/{salle}.pdf : réponses, en-têtes, refus en français (404 sans
  mire, point inconnu, 400 identifiant mal formé), jamais d'erreur 500 ;
  PUT …/salles?synchroniser=true avec des mires : numéros donnés par prochain_numero, refus en 422 (numéro réservé,
  deux fois le même, mire murale liée sous 0,6 m), le point lié écrit avec sa pose d'arrivée et son nœud ;
  g1-mire imprimer --lieu L [--salle ID] [--sortie F] et g1-mire mires --lieu L (outils/mire.py, main) : le même PDF
  que la route ; sans --lieu, la mire « origine » d'avant.
"""
import math

import pytest
import yaml

import atelier
from atelier.lieu import copier_lieu
from atelier.lieu import mires as M

from . import test_mires_communs as C

DEMO = atelier.RACINE / "lieux" / "demo"
sans_outils_pdf = pytest.mark.skipif(not (C.PDFTOPPM and C.PDFTOTEXT and C.PDFINFO),
                                     reason="pdftoppm, pdftotext ou pdfinfo (poppler-utils) absent")


@pytest.fixture
def client(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from atelier.serveur.main import creer_app
    monkeypatch.setenv("ATELIER_LIEUX", str(tmp_path / "lieux"))
    monkeypatch.setenv("ATELIER_INTERFACE_ROBOT", "interface_absente_v7_mires")
    monkeypatch.delenv("ATELIER_HOTE", raising=False)
    copier_lieu(DEMO, tmp_path / "lieux" / "demo")
    with TestClient(creer_app(ros=False)) as c:
        c.dossier = tmp_path / "lieux" / "demo"
        yield c


def _salles(client):
    r = client.get("/api/lieux/demo/salles")
    assert r.status_code == 200
    return r.json()


def _poser(client, salles):
    return client.put("/api/lieux/demo/salles?synchroniser=true", json=salles)


def _avec_mires(client):
    """Les mires de l'essai (test_mires_communs), écrites par l'API comme le fait l'écran Salles."""
    salles = C.mires_de_l_essai(_salles(client))
    r = _poser(client, salles)
    assert r.status_code == 200, r.text
    return salles


# ---------------------------------------------------------------- GET …/mires

def test_liste_vide_puis_avec_mires(client):
    r = client.get("/api/lieux/demo/mires")
    assert r.status_code == 200
    assert r.json()["mires"] == [] and r.json()["prochain_numero"] == 0 and len(r.json()["numeros_libres"]) == 44
    _avec_mires(client)
    d = client.get("/api/lieux/demo/mires").json()
    assert [m["salle"] for m in d["mires"]] == ["accueil", "infirmerie", "cdi", "b204"]
    assert [m["mire"]["numero"] for m in d["mires"]] == [2, 3, 1, 0]
    assert d["prochain_numero"] == 4
    cdi = d["mires"][2]
    assert cdi["poses"]["arret"]["x"] == pytest.approx(23.0) and cdi["poses"]["arret"]["y"] == pytest.approx(6.2)
    assert cdi["poses"]["aveugle_m"] == pytest.approx(0.8) and cdi["mire"]["sens"] == "face"
    assert {"salle", "nom", "etage", "mire", "poses", "visible", "raison"} <= set(cdi)


def test_lieu_inconnu_ou_mal_nomme(client):
    assert client.get("/api/lieux/absent/mires").status_code == 404
    assert "n'existe pas" in client.get("/api/lieux/absent/mires.pdf").json()["detail"]
    r = client.get("/api/lieux/demo/mires/B..204.pdf")
    assert r.status_code == 400 and "identifiant de point" in r.json()["detail"]


# ---------------------------------------------------------------- les PDF

@sans_outils_pdf
def test_pdf_du_lieu_et_d_un_point(client):
    r = client.get("/api/lieux/demo/mires.pdf")
    assert r.status_code == 404 and "n'a pas encore de mire" in r.json()["detail"]
    _avec_mires(client)
    r = client.get("/api/lieux/demo/mires.pdf")
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert r.headers["content-disposition"] == 'inline; filename="mires_demo.pdf"'
    assert len(C.pages_pdf(r.content)) == 4
    r = client.get("/api/lieux/demo/mires/b204.pdf")
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert r.headers["content-disposition"] == 'inline; filename="mire_demo_b204.pdf"'
    assert len(C.pages_pdf(r.content)) == 1 and "Salle B204" in C.texte_pages(r.content)[0]
    r = client.get("/api/lieux/demo/mires/vie_scolaire.pdf")
    assert r.status_code == 404 and "« Vie scolaire » n'a pas de mire" in r.json()["detail"]
    r = client.get("/api/lieux/demo/mires/zz.pdf")
    assert r.status_code == 404 and "« zz » n'existe pas" in r.json()["detail"]


def test_salles_invalides_jamais_d_erreur_500(client):
    (client.dossier / "salles.yaml").write_text("- id: [cassé\n", encoding="utf-8")
    for url in ("/api/lieux/demo/mires", "/api/lieux/demo/mires.pdf", "/api/lieux/demo/mires/b204.pdf"):
        r = client.get(url)
        assert r.status_code == 422 and "invalide" in r.json()["detail"], (url, r.status_code, r.text[:200])


# ---------------------------------------------------------------- PUT …/salles avec des mires

def test_numeros_automatiques_et_refus_en_francais(client):
    salles = _salles(client)
    par = {s["id"]: s for s in salles}
    for ident in ("b204", "cdi", "accueil"):
        par[ident]["mire"] = M.mire_par_defaut(par[ident], salles)
    assert [par[i]["mire"]["numero"] for i in ("b204", "cdi", "accueil")] == [0, 1, 2]
    assert _poser(client, salles).status_code == 200
    rapport = client.get("/api/lieux/demo/verification").json()
    assert rapport["erreurs"] == [], rapport["erreurs"]
    # numéro réservé (13 à 18 : la mire « origine »)
    r = _poser(client, [dict(s, mire=dict(s["mire"], numero=14)) if s["id"] == "b204" else s for s in salles])
    assert r.status_code == 422 and any("réservée" in e for e in r.json()["erreurs"]), r.json()
    # deux fois le même numéro
    r = _poser(client, [dict(s, mire=dict(s["mire"], numero=1)) if s["id"] == "b204" else s for s in salles])
    assert r.status_code == 422 and any("même mire n° 1" in e for e in r.json()["erreurs"]), r.json()
    # mire murale liée à 0,4 m
    murale = dict(par["b204"]["mire"], montage="mur", arret="lie", distance_m=0.4)
    r = _poser(client, [dict(s, mire=murale) if s["id"] == "b204" else s for s in salles])
    assert r.status_code == 422 and any("0,6 m au moins" in e for e in r.json()["erreurs"]), r.json()
    # salles.yaml n'a pas changé
    assert [s.get("mire", {}).get("numero") for s in _salles(client)] == [2, None, None, 1, None, 0]


def test_point_lie_ecrit_avec_sa_pose_d_arrivee_et_son_noeud(client):
    salles = _salles(client)
    cdi = next(s for s in salles if s["id"] == "cdi")
    cdi["mire"] = dict(M.mire_par_defaut(cdi, salles), pose={"x": 23.0, "y": 6.2, "theta": -math.pi / 2},
                       arret="lie", distance_m=0.0)
    salles = [M.appliquer_arret_lie(s) for s in salles]
    assert _poser(client, salles).status_code == 200
    ecrit = next(s for s in yaml.safe_load((client.dossier / "salles.yaml").read_text(encoding="utf-8"))
                 if s["id"] == "cdi")
    assert ecrit["pose"]["x"] == pytest.approx(23.0) and ecrit["pose"]["y"] == pytest.approx(7.0)
    assert ecrit["pose"]["theta"] == pytest.approx(-math.pi / 2, abs=1e-3)
    noeud = yaml.safe_load((client.dossier / "itineraires.yaml").read_text(encoding="utf-8"))["noeuds"]["cdi"]
    assert (noeud["x"], noeud["y"]) == pytest.approx((23.0, 7.0))
    m = next(x for x in client.get("/api/lieux/demo/mires").json()["mires"] if x["salle"] == "cdi")
    assert m["poses"]["arret"]["y"] == pytest.approx(6.2) and m["poses"]["aveugle_m"] == pytest.approx(0.8)


def test_lieu_sans_mire_reecrit_a_l_identique(client):
    avant = (client.dossier / "salles.yaml").read_bytes()
    assert _poser(client, _salles(client)).status_code == 200
    # PUT réécrit le fichier dans sa forme à lui : relu puis réécrit, il ne change plus
    une = (client.dossier / "salles.yaml").read_bytes()
    assert _poser(client, _salles(client)).status_code == 200
    assert (client.dossier / "salles.yaml").read_bytes() == une
    assert avant  # le demo d'origine a ses commentaires ; la forme réécrite est stable


# ---------------------------------------------------------------- g1-mire imprimer --lieu, g1-mire mires

@pytest.fixture
def g1_mire():
    pytest.importorskip("cv2")
    from outils import mire
    return mire


@sans_outils_pdf
def test_g1_mire_imprimer_lieu_le_meme_pdf_que_la_route(client, g1_mire, tmp_path, capsys, monkeypatch):
    _avec_mires(client)
    monkeypatch.setenv("ATELIER_LIEUX", str(client.dossier.parent))
    sortie = tmp_path / "mires.pdf"
    assert g1_mire.main(["imprimer", "--lieu", "demo", "--sortie", str(sortie)]) == 0
    assert sortie.read_bytes() == client.get("/api/lieux/demo/mires.pdf").content
    assert "4 pages A4" in capsys.readouterr().out
    une = tmp_path / "cdi.pdf"
    assert g1_mire.main(["imprimer", "--lieu", str(client.dossier), "--salle", "cdi", "--sortie", str(une)]) == 0
    assert len(C.pages_pdf(une.read_bytes())) == 1 and "CDI" in C.texte_pages(une.read_bytes())[0]
    assert g1_mire.main(["imprimer", "--lieu", "demo", "--salle", "vie_scolaire", "--sortie", str(une)]) == 1
    assert "n'a pas de mire" in capsys.readouterr().out
    assert g1_mire.main(["imprimer", "--lieu", "demo", "--cote", "80"]) == 1
    assert g1_mire.main(["imprimer", "--salle", "cdi"]) == 1
    # défaut : ~/mires_<lieu>.pdf
    monkeypatch.setenv("HOME", str(tmp_path))
    assert g1_mire.main(["imprimer", "--lieu", "demo"]) == 0 and (tmp_path / "mires_demo.pdf").is_file()
    assert g1_mire.main(["imprimer", "--lieu", "demo", "--salle", "b204"]) == 0
    assert (tmp_path / "mire_demo_b204.pdf").is_file()


@sans_outils_pdf
def test_g1_mire_imprimer_sans_lieu_la_mire_origine(g1_mire, tmp_path):
    if C.cv2_aruco() is None:
        pytest.skip("OpenCV avec ArUco absent")
    sortie = tmp_path / "origine.pdf"
    assert g1_mire.main(["imprimer", "--sortie", str(sortie)]) == 0
    vus = C.marqueurs(C.rendre_pages(sortie.read_bytes(), 150)[0])
    assert sorted(n for n, _ in vus) == [13, 14, 15, 16, 17, 18]


def test_g1_mire_mires(client, g1_mire, capsys, monkeypatch):
    monkeypatch.setenv("ATELIER_LIEUX", str(client.dossier.parent))
    assert g1_mire.main(["mires", "--lieu", "demo"]) == 0
    assert "n'a pas encore de mire" in capsys.readouterr().out
    _avec_mires(client)
    assert g1_mire.main(["mires", "--lieu", "demo"]) == 0
    sortie = capsys.readouterr().out
    assert "Mires du lieu « Lycée démo » (4)" in sortie and "prochain numéro libre : 4" in sortie
    assert "Accueil ★" in sortie and "sur la mire" in sortie and "mur (40 cm)" in sortie
    assert "fin à l'aveugle : 0,80 m" in sortie and "23,00   7,00" in sortie
    assert g1_mire.main(["mires", "--lieu", "absent"]) == 1
