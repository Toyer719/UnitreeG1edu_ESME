"""Outils communs aux tests des mires ArUco (agent ArUco, vague 7, sections 14.2 et 14.3 du plan).

Pas de test ici : des fonctions, importées par les fichiers test_mires_*.py et par tests_e2e/outils_mires_e2e.py.
  lieu_avec_mires(dossier)        écrit dans une copie du demo les mires de l'essai : b204 (n° 0, 100 mm), cdi (n° 1,
                                  arrêt lié à 0 m), accueil (n° 2), infirmerie (n° 3, murale à 40 cm) ; renvoie salles
  pages_pdf(pdf)                  [(largeur_mm, hauteur_mm)] de chaque page (pdfinfo)
  rendre_pages(pdf, dpi)          images numpy (niveaux de gris) de chaque page (pdftoppm)
  texte_pages(pdf)                texte de chaque page (pdftotext)
  marqueurs(image)                [(numero, coins 4 × 2)] des marqueurs DICT_4X4_50 vus par OpenCV
  cote_mm(coins, dpi)             côté moyen d'un marqueur, en mm
  trait_mm(image, dpi)            longueur du trait de contrôle (milieu des graduations), en mm, ou None
OpenCV (cv2.aruco) : seulement dans .venv-projet ; les tests qui en ont besoin sont sautés sans lui.
"""
import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from atelier.lieu import charger_salles
from atelier.lieu import mires as M
from atelier.lieu.principal import ecrire_salles

MM_PAR_POUCE = 25.4
PDFTOPPM = shutil.which("pdftoppm")
PDFTOTEXT = shutil.which("pdftotext")
PDFINFO = shutil.which("pdfinfo")


def cv2_aruco():
    """Le module cv2 avec ArUco, ou None."""
    try:
        import cv2
    except ImportError:
        return None
    return cv2 if hasattr(cv2, "aruco") else None


def mires_de_l_essai(salles):
    """Les mires de l'essai, posées sur une liste de salles (dicts) du demo, par les fonctions du contrat."""
    par = {s["id"]: s for s in salles}
    for ident in ("b204", "cdi", "accueil"):
        par[ident]["mire"] = M.mire_par_defaut(par[ident], salles)
    par["b204"]["mire"]["cote_mm"] = 100
    par["cdi"]["mire"].update(arret="lie", distance_m=0.0)
    par["cdi"] = M.appliquer_arret_lie(par["cdi"])
    # infirmerie : murale, sur le mur sud du couloir (mur_sud_2 : y = 5,5, épaisseur 0,15, jusqu'à x = 14,4, avant la
    # porte), tournée vers le nord (vers le couloir)
    par["infirmerie"]["mire"] = {"numero": M.prochain_numero(list(par.values())), "cote_mm": 150, "montage": "mur",
                                 "pose": {"x": 14.0, "y": 5.58, "theta": 1.5708}, "hauteur_m": 0.4, "arret": "libre"}
    return [par[s["id"]] for s in salles]


def lieu_avec_mires(dossier):
    """Écrit les mires de l'essai dans salles.yaml de la copie (nœuds synchronisés) ; renvoie les salles (dicts)."""
    salles = mires_de_l_essai([s.vers_dict() for s in charger_salles(dossier)])
    ecrire_salles(dossier, salles, synchroniser=True)
    return salles


def pages_pdf(pdf):
    """Taille de chaque page en mm : [(largeur, hauteur)]."""
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "m.pdf"
        f.write_bytes(pdf)
        sortie = subprocess.run([PDFINFO, "-f", "1", "-l", "999", str(f)], capture_output=True, text=True,
                                check=True).stdout
    tailles = re.findall(r"Page\s+\d+\s+size:\s+([\d.]+) x ([\d.]+) pts", sortie)
    return [(float(a) * MM_PAR_POUCE / 72.0, float(b) * MM_PAR_POUCE / 72.0) for a, b in tailles]


def rendre_pages(pdf, dpi=300):
    """Chaque page en image numpy uint8 (niveaux de gris), par pdftoppm -r dpi."""
    from PIL import Image
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "m.pdf"
        f.write_bytes(pdf)
        subprocess.run([PDFTOPPM, "-r", str(dpi), "-gray", "-png", str(f), str(Path(d) / "p")], check=True,
                       capture_output=True)
        fichiers = sorted(Path(d).glob("p-*.png"), key=lambda p: int(p.stem.split("-")[-1]))
        return [np.array(Image.open(p).convert("L")) for p in fichiers]


def texte_pages(pdf):
    """Le texte de chaque page (pdftotext, pages séparées par un saut de page)."""
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "m.pdf"
        f.write_bytes(pdf)
        sortie = subprocess.run([PDFTOTEXT, "-layout", str(f), "-"], capture_output=True, text=True, check=True).stdout
    pages = sortie.split("\f")
    return pages[:-1] if pages and not pages[-1].strip() else pages


def marqueurs(image):
    """Les marqueurs DICT_4X4_50 vus par OpenCV : [(numero, coins numpy 4 × 2)]."""
    cv2 = cv2_aruco()
    dictionnaire = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    detecteur = cv2.aruco.ArucoDetector(dictionnaire, cv2.aruco.DetectorParameters())
    coins, ids, _ = detecteur.detectMarkers(image)
    if ids is None:
        return []
    return [(int(i), c.reshape(4, 2)) for i, c in zip(ids.ravel(), coins)]


def cote_mm(coins, dpi=300):
    """Côté moyen du carré noir (mm) d'après ses quatre coins (pixels)."""
    c = np.asarray(coins, dtype=float)
    cotes = [np.linalg.norm(c[i] - c[(i + 1) % 4]) for i in range(4)]
    return float(np.mean(cotes)) * MM_PAR_POUCE / dpi


def _suites(ligne):
    """Suites de pixels foncés d'une ligne : [(début, fin exclue)]."""
    fonce = np.concatenate([[False], ligne < 128, [False]])
    bords = np.flatnonzero(np.diff(fonce.astype(np.int8)))
    return list(zip(bords[::2], bords[1::2]))


def trait_mm(image, dpi=300):
    """Longueur du trait de contrôle (mm), du milieu de sa première graduation au milieu de la seconde : la ligne
    horizontale de 95 à 105 mm du bas de la page, puis ses deux graduations, 1,5 mm au-dessus. None sans trait."""
    px = dpi / MM_PAR_POUCE
    h = image.shape[0]
    for y in range(int(h * 0.6), h):
        longues = [(a, b) for a, b in _suites(image[y]) if 95 * px <= b - a <= 106 * px]
        if not longues:
            continue
        a, b = longues[0]
        # un trait fin (moins de 1 mm d'épaisseur au milieu), pas une ligne du marqueur
        milieu = image[y:y + int(round(1.2 * px)), (a + b) // 2]
        if np.count_nonzero(milieu < 128) > px:
            continue
        dessus = image[int(round(y - 1.5 * px)), max(0, a - int(2 * px)):b + int(2 * px)]
        graduations = _suites(dessus)
        if len(graduations) != 2:
            continue
        centres = [(g0 + g1 - 1) / 2.0 for g0, g1 in graduations]
        return (centres[1] - centres[0]) / px
    return None


def rotation_du_marqueur(coins):
    """Angle (degrés) du bord haut du marqueur dans l'image (0 : droit, haut de la page en haut)."""
    c = np.asarray(coins, dtype=float)
    return math.degrees(math.atan2(c[1][1] - c[0][1], c[1][0] - c[0][0]))


# ---------------------------------------------------------------- l'interface dans Firefox (tests et critère 44)

def ouvrir_espace(nav, api, mode="repetition", lieu="demo", attendre=None):
    """L'espace de travail de la coque, onglet Placer, écran Salles (ancien hash #salles) : mode « repetition »
    (Réel avec la répétition) ou « simu ». Rend vrai quand l'écran Salles est là."""
    import time
    nav.ouvrir(api + "/")
    reel = "reel" if mode in ("repetition", "reel") else "simu"
    rep = "1" if mode == "repetition" else "0"
    nav.js("try { localStorage.setItem('atelier.mode', arguments[0]); localStorage.setItem('atelier.repetition', "
           "arguments[1]); localStorage.setItem('atelier.lieu', arguments[2]); localStorage.setItem('atelier.etage', "
           "'rdc'); localStorage.removeItem('atelier.calques'); } catch (e) {}", reel, rep, lieu)
    nav.ouvrir(api + "/?recharger=1#salles")
    fin = time.monotonic() + (attendre or 25)
    while time.monotonic() < fin:
        if nav.js("return !!document.querySelector('[data-ecran=salles]') && "
                  "!document.querySelector('[data-ecran=salles].chargement, [data-ecran=salles] .chargement') && "
                  "document.querySelectorAll('[data-role=vue-plan] .leaflet-marker-icon.salle').length > 0"):
            return True
        time.sleep(0.2)
    return False


def attendre_vrai(nav, script, *args, delai=10.0):
    """La valeur vraie du script, ou None après le délai."""
    import time
    fin = time.monotonic() + delai
    while time.monotonic() < fin:
        v = nav.js(script, *args)
        if v:
            return v
        time.sleep(0.15)
    return None


def choisir_vue(nav, nom):
    import time
    fait = nav.js("const b = document.querySelector('[data-role=barre-vue] [data-vue=\"' + arguments[0] + '\"]');"
                  "if (!b || b.hidden) return false; b.click(); return true;", nom)
    time.sleep(0.4)
    return fait


def choisir_point(nav, ident):
    """Un clic sur le point dans l'arbre du lieu : il est choisi, son panneau s'ouvre."""
    nav.js("const n = document.querySelector('[data-noeud=\"salle:' + arguments[0] + '\"]'); if (n) n.click();", ident)
    return attendre_vrai(nav, "const t = document.querySelector('[data-role=panneau] [data-champ=nom] input');"
                              "return !!document.querySelector('[data-role=panneau-mire]') && !!t;")


def cliquer(nav, selecteur):
    """Clique l'élément (sélecteur CSS) s'il existe et n'est pas grisé ; vrai si cliqué."""
    return nav.js("const b = document.querySelector(arguments[0]); if (!b || b.disabled) return false; b.click();"
                  " return true;", selecteur)


def commande(nav, ident):
    """Une commande du ruban ([data-commande=<id>])."""
    return cliquer(nav, f'[data-commande="{ident}"]')


def champ_mire(nav, cle, valeur):
    """Écrit un champ du bloc « Mire ArUco » ([data-champ=<cle>] : input ou select) et le valide (change)."""
    return nav.js("""
      const l = document.querySelector('[data-role=panneau-mire] [data-champ="' + arguments[0] + '"]');
      const radio = l ? l.querySelector('input[type=radio][value="' + arguments[1] + '"]') : null;
      if (radio) { radio.click(); return true; }
      const c = l ? l.querySelector('input, select') : null;
      if (!c) return false;
      c.focus();
      c.value = String(arguments[1]);
      c.dispatchEvent(new Event('input', {bubbles: true}));
      c.dispatchEvent(new Event('change', {bubbles: true}));
      c.blur();
      return true;""", cle, valeur)


def valeur_champ(nav, cle, bloc="[data-role=panneau-mire]"):
    return nav.js("const l = document.querySelector(arguments[1] + ' [data-champ=\"' + arguments[0] + '\"]');"
                  "const r = l ? l.querySelector('input[type=radio]:checked') : null; if (r) return r.value;"
                  "const c = l ? l.querySelector('input, select') : null; return c ? c.value : null;", cle, bloc)


def ok_du_panneau(nav):
    """✓ Enregistrer du panneau (actif)."""
    return attendre_vrai(nav, "const b = document.querySelector('[data-role=panneau] [data-role=ok]');"
                              "if (!b || b.disabled) return false; b.click(); return true;", delai=5)


ESPION_OPEN = """
window.ouverturesAtelier = [];
window.open = function (url, cible) { window.ouverturesAtelier.push({url: String(url), cible: cible || null});
  return {closed: false, focus: function () {}, close: function () {}}; };
return true;"""


def ouvertures(nav):
    """Les adresses passées à window.open (espion ESPION_OPEN)."""
    return nav.js("return window.ouverturesAtelier || []")


def lire_salles(dossier):
    import yaml
    return yaml.safe_load((Path(dossier) / "salles.yaml").read_text(encoding="utf-8"))


def salle_du_fichier(dossier, ident):
    return next((s for s in lire_salles(dossier) if s["id"] == ident), None)


def attendre_fichier(f, delai=10.0):
    """Valeur de f() (qui lit les fichiers) dès qu'elle est vraie, ou None après le délai."""
    import time
    fin = time.monotonic() + delai
    while time.monotonic() < fin:
        try:
            v = f()
            if v:
                return v
        except (OSError, KeyError, TypeError, ValueError):
            pass
        time.sleep(0.2)
    return None


def pixel_plan(nav, bornes, x, y):
    """Pixel (fenêtre) d'un point (x, y) du Plan 2D de l'écran Salles : l'image de la carte occupe exactement les
    bornes de GET …/carte.yaml (lat = y, lng = x) ; None sans image."""
    return nav.js("""
      const b = arguments[0];
      const img = document.querySelector('[data-role=vue-plan] img.plan-image-carte, img.plan-image-carte');
      if (!img) return null;
      const r = img.getBoundingClientRect();
      if (r.width < 10) return null;
      return [r.left + (arguments[1] - b.xmin) / (b.xmax - b.xmin) * r.width,
              r.top + (b.ymax - arguments[2]) / (b.ymax - b.ymin) * r.height];""", bornes, x, y)


def point_du_plan(nav, bornes, px, py):
    """Point (x, y) en mètres sous un pixel (fenêtre) du Plan 2D."""
    return nav.js("""
      const b = arguments[0];
      const img = document.querySelector('[data-role=vue-plan] img.plan-image-carte, img.plan-image-carte');
      const r = img.getBoundingClientRect();
      return [b.xmin + (arguments[1] - r.left) / r.width * (b.xmax - b.xmin),
              b.ymax - (arguments[2] - r.top) / r.height * (b.ymax - b.ymin)];""", bornes, px, py)


def centre_element(nav, selecteur):
    """Centre (fenêtre) de l'élément, ou None."""
    return nav.js("const e = document.querySelector(arguments[0]); if (!e) return null;"
                  "const q = e.getBoundingClientRect(); return [q.left + q.width / 2, q.top + q.height / 2];", selecteur)


def glisser_fenetre(nav, de, a, etapes=3, duree_ms=300):
    """Appui en de, glissé jusqu'à a, relâché (pixels de la fenêtre), souris réelle (WebDriver)."""
    from .test_carte3d_communs import actions
    pas = [{"type": "pointerMove", "duration": 0, "x": int(round(de[0])), "y": int(round(de[1])), "origin": "viewport"},
           {"type": "pointerDown", "button": 0}]
    for k in range(1, etapes + 1):
        f = k / etapes
        pas.append({"type": "pointerMove", "duration": max(1, duree_ms // etapes),
                    "x": int(round(de[0] + f * (a[0] - de[0]))), "y": int(round(de[1] + f * (a[1] - de[1]))),
                    "origin": "viewport"})
    pas.append({"type": "pointerUp", "button": 0})
    actions(nav, [{"type": "pointer", "id": "souris", "parameters": {"pointerType": "mouse"}, "actions": pas}])


def attendre_plan_stable(nav, delai=5.0):
    """Attend que le Plan 2D ne bouge plus (fin d'un déplacement animé de Leaflet : panTo après un choix)."""
    import time
    fin = time.monotonic() + delai
    avant = None
    while time.monotonic() < fin:
        r = nav.js("const img = document.querySelector('[data-role=vue-plan] img.plan-image-carte');"
                   "if (!img) return null; const q = img.getBoundingClientRect(); return [q.left, q.top, q.width];")
        if r is not None and r == avant:
            return True
        avant = r
        time.sleep(0.35)
    return False
