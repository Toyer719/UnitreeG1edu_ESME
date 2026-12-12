"""Le PDF des mires (atelier.mires, vague 7, section 14.3 du plan) : agent ArUco.

Chaque page est rendue par pdftoppm à 300 points par pouce, puis lue par OpenCV : exactement un marqueur
DICT_4X4_50, du bon numéro, droit, son côté à cote_mm près (0,5 mm) ; le trait de contrôle mesure 100 mm ; la page
fait 210 × 297 mm ; pdftotext y trouve le nom du point, « n° N », la consigne (au sol, au mur et la hauteur), « 100 % ».
Puis les textes (orientation en mots, place par rapport au point, arrêt), la marge blanche, les refus et la liste
des mires d'un lieu (liste_mires).
"""
import datetime
import math

import numpy as np
import pytest

import atelier
from atelier.lieu import charger_lieu, copier_lieu
from atelier.lieu import mires as M
from atelier.mires import liste_mires, nom_fichier, numeros_libres, pdf_mires
from atelier.mires import pdf as P

from . import test_mires_communs as C

DEMO = atelier.RACINE / "lieux" / "demo"
sans_outils_pdf = pytest.mark.skipif(not (C.PDFTOPPM and C.PDFTOTEXT and C.PDFINFO),
                                     reason="pdftoppm, pdftotext ou pdfinfo (poppler-utils) absent")
sans_opencv = pytest.mark.skipif(C.cv2_aruco() is None, reason="OpenCV avec ArUco absent (.venv-projet)")


@pytest.fixture
def lieu(tmp_path):
    dossier = copier_lieu(DEMO, tmp_path / "demo")
    C.lieu_avec_mires(dossier)
    return dossier


@pytest.fixture
def pdf(lieu):
    return pdf_mires(lieu)


# ---------------------------------------------------------------- pages, marqueurs, tailles

@sans_outils_pdf
def test_une_page_a4_par_mire_le_principal_d_abord(pdf, lieu):
    assert pdf.startswith(b"%PDF")
    pages = C.pages_pdf(pdf)
    assert len(pages) == 4
    for largeur, hauteur in pages:
        assert largeur == pytest.approx(210.0, abs=0.5) and hauteur == pytest.approx(297.0, abs=0.5)
    textes = C.texte_pages(pdf)
    # l'accueil d'abord, puis l'ordre de salles.yaml : infirmerie, cdi, b204
    assert [t.split("\n")[0].split("  ")[0].strip() for t in textes] == ["Accueil", "Infirmerie", "CDI", "Salle B204"]


@sans_outils_pdf
@sans_opencv
def test_chaque_page_a_un_seul_marqueur_du_bon_numero_a_la_bonne_taille(pdf, lieu):
    attendus = [(2, 150.0), (3, 150.0), (1, 150.0), (0, 100.0)]
    for image, (numero, cote) in zip(C.rendre_pages(pdf, 300), attendus):
        vus = C.marqueurs(image)
        assert [n for n, _ in vus] == [numero], vus
        assert C.cote_mm(vus[0][1], 300) == pytest.approx(cote, abs=0.5)
        assert abs(C.rotation_du_marqueur(vus[0][1])) < 0.5          # le haut du marqueur en haut de la page
        assert C.trait_mm(image, 300) == pytest.approx(100.0, abs=0.5)


@sans_outils_pdf
@sans_opencv
@pytest.mark.parametrize("cote", [50, 120, 150, 165, 180])
def test_tailles_extremes_et_marge_blanche(tmp_path, cote):
    dossier = copier_lieu(DEMO, tmp_path / "demo")
    salles = C.lieu_avec_mires(dossier)
    salles = [dict(s, mire=dict(s["mire"], cote_mm=cote)) if s["id"] == "b204" else s for s in salles]
    from atelier.lieu.principal import ecrire_salles
    ecrire_salles(dossier, salles, synchroniser=True)
    image = C.rendre_pages(pdf_mires(dossier, ["b204"]), 300)[0]
    vus = C.marqueurs(image)
    assert [n for n, _ in vus] == [0]
    assert C.cote_mm(vus[0][1], 300) == pytest.approx(cote, abs=0.5)
    # rien d'imprimé dans la marge blanche autour du carré (une cellule, ou ce que la feuille permet)
    px = 300 / 25.4
    coins = vus[0][1]
    x0, y0 = coins[:, 0].min(), coins[:, 1].min()
    x1, y1 = coins[:, 0].max(), coins[:, 1].max()
    marge = min(cote / 6.0, (210 - cote) / 2.0, P.MARGE_BLANCHE_MIN_MM if cote > 155 else cote / 6.0)
    m = int((marge - 0.6) * px)
    cadre = image[int(y0) - m:int(y1) + m, int(x0) - m:int(x1) + m].copy()
    cadre[m - 4:cadre.shape[0] - m + 4, m - 4:cadre.shape[1] - m + 4] = 255     # le carré (et son bord) ne compte pas
    assert np.count_nonzero(cadre < 200) == 0
    assert C.trait_mm(image, 300) == pytest.approx(100.0, abs=0.5)


def test_disposition_marge_d_une_cellule_tant_que_la_feuille_le_permet():
    for cote in (50, 100, 150):
        d = P.disposition(cote, 35.0, 40.0)
        assert d["marge"] == pytest.approx(cote / 6.0)
        assert d["x"] == pytest.approx((210 - cote) / 2.0)
    d = P.disposition(180, 35.0, 40.0)
    assert P.MARGE_BLANCHE_MIN_MM <= d["marge"] < 30.0


def test_cellules_dessinees_sans_lisere_et_au_bon_endroit():
    """Les rectangles noirs couvrent exactement les cellules noires (au débord près, toujours sur du noir)."""
    for numero in (0, 7, 23, 49):
        cote = 150.0
        c = cote / 6
        grille = np.zeros((600, 600), dtype=bool)                 # 1 pixel = 0,25 mm
        for x, y, lg, h in P.rectangles_noirs(numero, cote):
            assert x >= 0 and y >= 0 and x + lg <= cote + 1e-9 and y + h <= cote + 1e-9
            grille[int(round(y * 4)):int(round((y + h) * 4)), int(round(x * 4)):int(round((x + lg) * 4))] = True
        attendu = np.kron(np.array(M.cellules_marqueur(numero), dtype=bool), np.ones((100, 100), dtype=bool))
        assert np.array_equal(grille, attendu), numero
        assert all(abs(h - c) < 1e-9 or abs(h - c - P.CHEVAUCHEMENT_MM) < 1e-9 for _, _, _, h in
                   P.rectangles_noirs(numero, cote))


# ---------------------------------------------------------------- textes

@sans_outils_pdf
def test_textes_des_pages(pdf):
    accueil, infirmerie, cdi, b204 = C.texte_pages(pdf)
    for page, nom, numero in ((accueil, "Accueil", 2), (infirmerie, "Infirmerie", 3), (cdi, "CDI", 1),
                              (b204, "Salle B204", 0)):
        assert nom in page and f"n° {numero}" in page and "100 %" in page and "Lycée démo" in page
        assert "ce trait doit mesurer 10 cm" in page
    assert "À poser au sol" in accueil and "la flèche vers l'est de la carte (0°" in accueil
    assert "Sens du robot" in accueil and "ruban adhésif" in accueil
    assert "Centre : x = 3,30 m, y = 10,00 m sur la carte, à 0,80 m devant le point « Accueil »" in accueil
    assert "Le robot s'arrête au point « Accueil »" in accueil
    assert "À coller au mur" in infirmerie and "40 cm du sol" in infirmerie and "Haut" in infirmerie
    assert "Au pied du mur" in infirmerie
    assert "Le robot s'arrête sur la mire" in cdi and "vers le sud de la carte (-90°" in cdi
    assert "il doit faire 100 mm" in " ".join(b204.split())
    assert "il doit faire 150 mm" in " ".join(accueil.split())


def test_orientation_en_mots():
    assert P.direction_en_mots(0.0) == "vers l'est de la carte (0°, la droite du plan)"
    assert P.direction_en_mots(math.pi / 2) == "vers le nord de la carte (90°, le haut du plan)"
    assert P.direction_en_mots(-math.pi / 2).startswith("vers le sud de la carte (-90°")
    assert P.direction_en_mots(math.pi).startswith("vers l'ouest de la carte (180°")
    assert P.direction_en_mots(-math.pi).startswith("vers l'ouest de la carte (180°")
    assert P.direction_en_mots(math.radians(40)).startswith("vers le nord-est")
    assert P.direction_en_mots(math.radians(-130)).startswith("vers le sud-ouest")
    assert P.nombre(-0.001) == "0,00" and P.nombre(21.0) == "21,00" and P.nombre(0.4, 1) == "0,4"


def test_place_et_arret_en_phrases():
    salle = {"id": "b204", "nom": "Salle B204", "pose": {"x": 21.0, "y": 13.0, "theta": math.pi / 2}}
    devant = {"numero": 0, "montage": "sol", "pose": {"x": 21.0, "y": 13.8, "theta": math.pi / 2}}
    assert P.place_par_rapport_au_point(salle, devant) == "à 0,80 m devant le point « Salle B204 »"
    gauche = dict(devant, pose={"x": 20.0, "y": 13.0, "theta": 0.0})
    assert P.place_par_rapport_au_point(salle, gauche) == "à 1,00 m à gauche du point « Salle B204 »"
    droite = dict(devant, pose={"x": 22.5, "y": 13.0, "theta": 0.0})
    assert "à droite du point" in P.place_par_rapport_au_point(salle, droite)
    derriere = dict(devant, pose={"x": 21.0, "y": 12.0, "theta": 0.0})
    assert "derrière le point" in P.place_par_rapport_au_point(salle, derriere)
    dessus = dict(devant, pose={"x": 21.02, "y": 13.0, "theta": 0.0})
    assert P.place_par_rapport_au_point(salle, dessus) == "sur le point « Salle B204 »"
    assert "s'arrête au point « Salle B204 »" in P.texte_arret(salle, devant)
    assert P.texte_arret(salle, dict(devant, arret="lie", distance_m=0.0)) == \
        "Le robot s'arrête sur la mire, tourné comme la flèche."
    assert P.texte_arret(salle, dict(devant, arret="lie", distance_m=1.2, sens="dos")) == \
        "Le robot s'arrête à 1,20 m de la mire, dos à elle."
    mur = dict(devant, montage="mur", arret="lie", distance_m=0.6)
    assert P.texte_arret(salle, mur) == "Le robot s'arrête à 0,60 m de la mire, face à elle."
    assert "le centre du carré à 40 cm du sol" in P.consigne(mur)
    assert "le centre du carré à 85 cm du sol" in P.consigne(dict(mur, hauteur_m=0.85))


@sans_outils_pdf
def test_noms_tels_quels_sans_balise(tmp_path):
    from atelier.lieu.principal import ecrire_salles
    dossier = copier_lieu(DEMO, tmp_path / "demo")
    salles = C.lieu_avec_mires(dossier)
    long = "Salle <b>des</b> « professeurs » & laboratoire de sciences de la vie et de la Terre 日本"
    salles = [dict(s, nom=long) if s["id"] == "b204" else s for s in salles]
    ecrire_salles(dossier, salles, synchroniser=True)
    texte = C.texte_pages(pdf_mires(dossier, ["b204"]))[0]
    assert "Salle <b>des</b> « professeurs » &" in texte          # aucune balise interprétée
    assert "??" in texte                                         # caractère absent des polices : « ? »
    assert P.lisible("é « » œ ° ×") == "é « » œ ° ×"


def test_meme_pdf_pour_une_meme_date(lieu):
    jour = datetime.date(2026, 12, 18)
    assert P.pdf_mires(lieu, None, jour) == P.pdf_mires(lieu, None, jour)
    assert P.pdf_mires(lieu, None, jour) != P.pdf_mires(lieu, None, datetime.date(2026, 12, 19))


# ---------------------------------------------------------------- choix des mires et refus

@sans_outils_pdf
def test_une_seule_mire_ou_quelques_unes(lieu):
    assert len(C.pages_pdf(pdf_mires(lieu, ["cdi"]))) == 1
    assert len(C.pages_pdf(pdf_mires(lieu, ["b204", "accueil", "b204"]))) == 2
    assert [t.split("\n")[0].split("  ")[0] for t in C.texte_pages(pdf_mires(lieu, ["b204", "accueil"]))] == \
        ["Salle B204", "Accueil"]
    charge = charger_lieu(lieu)
    assert len(C.pages_pdf(pdf_mires(charge))) == 4                 # un Lieu déjà chargé convient aussi


def test_refus_en_francais(tmp_path, lieu):
    sans = copier_lieu(DEMO, tmp_path / "sans")
    with pytest.raises(ValueError, match="n'a pas encore de mire"):
        pdf_mires(sans)
    with pytest.raises(ValueError, match="« zz » n'existe pas"):
        pdf_mires(lieu, ["zz"])
    with pytest.raises(ValueError, match="« Vie scolaire » n'a pas de mire"):
        pdf_mires(lieu, ["vie_scolaire"])
    assert nom_fichier("demo") == "mires_demo.pdf" and nom_fichier("demo", "b204") == "mire_demo_b204.pdf"


# ---------------------------------------------------------------- la liste des mires (GET …/mires)

def test_liste_des_mires(lieu, tmp_path):
    r = liste_mires(lieu)
    assert [m["salle"] for m in r["mires"]] == ["accueil", "infirmerie", "cdi", "b204"]
    assert r["prochain_numero"] == 4 and r["numeros_libres"][:3] == [4, 5, 6] and 13 not in r["numeros_libres"]
    assert len(r["numeros_libres"]) == 40
    cdi = next(m for m in r["mires"] if m["salle"] == "cdi")
    assert cdi["mire"]["arret"] == "lie" and cdi["mire"]["cote_mm"] == 150 and cdi["mire"]["sens"] == "face"
    assert cdi["poses"]["arret"] == {"x": 23.0, "y": 6.2, "theta": pytest.approx(-1.5708, abs=1e-4)}
    assert cdi["poses"]["arrivee"]["y"] == pytest.approx(7.0) and cdi["poses"]["aveugle_m"] == pytest.approx(0.8)
    assert cdi["visible"] is True and cdi["raison"] is None
    accueil = r["mires"][0]
    assert accueil["principal"] is True and accueil["visible"] is True
    vide = liste_mires(copier_lieu(DEMO, tmp_path / "vide"))
    assert vide["mires"] == [] and vide["prochain_numero"] == 0 and len(vide["numeros_libres"]) == 44
    assert numeros_libres([{"mire": {"numero": 0}}, {"mire": {"numero": 2}}, {}])[:3] == [1, 3, 4]
