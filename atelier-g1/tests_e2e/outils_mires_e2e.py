#!/usr/bin/env python3
"""Outils des critères 43 et 44 (les mires ArUco des points, section 14.9 du plan) : agent ArUco.

  outils_mires_e2e.py pdf --api URL --lieux DOSSIER
        critère 43, sur des copies du demo dans DOSSIER (servies par l'Atelier de URL, id « demo », « demo_table »,
        « demo_brut ») : mires par l'API (numéros 0, 1, 2 donnés par prochain_numero ; jamais 13 à 18), g1-lieu
        valider sans erreur, refus en 422 en français (numéro réservé, en double, mire murale liée à 0,4 m), mire au
        sol sous la table t1 du monde (erreur de g1-lieu valider), le demo sans mire relu et réécrit à l'identique ;
        GET …/mires.pdf (3 pages A4, l'accueil d'abord), …/mires/b204.pdf (1 page), 404 sans mire ; chaque page rendue
        par pdftoppm -r 300 : un seul marqueur DICT_4X4_50, du bon numéro, son côté à 0,5 mm près (150 et 100 mm), le
        trait de 100 mm, les textes ; g1-mire imprimer --lieu (mêmes pages et numéros), --salle cdi, sans --lieu (la
        mire « origine ») ; le cdi en arrêt lié à 0 m (pose d'arrivée, nœud, poses de GET …/mires) ; une mire murale
  outils_mires_e2e.py parcours --api URL --lieu DOSSIER [--captures DOSSIER]
        critère 44, Firefox sans fenêtre (WebGL), par la coque : Réel (répétition) › Placer, b204, « Ajouter une
        mire » (n° 0, au sol à 0,8 m devant : window.carte3d.etat().mires à 1 cm près), ✓ ; « Mire ArUco » : la mire
        glissée en 3D vers (21,0 ; 14,5) et tournée de 90°, ✓ (0,05 m et 2°) ; Plan 2D (lat = y, lng = x, 0,05 m),
        glissée en 2D puis retrouvée en 3D (3 pixels) ; arrêt lié à 0 m (pose d'arrivée à 1 cm, trait, fantôme) ;
        montage mur : 0,4 m refusé dans le panneau, 0,6 m accepté et enregistré ; « Imprimer les mires » et « Imprimer
        sa mire » (window.open espionné, le PDF répond) ; l'arbre « Mire n° 0 » ; Simulation : les mêmes commandes ;
        1366 px : le ruban et la barre d'état tiennent ; aucune erreur dans la page
  outils_mires_e2e.py sans-webgl --api URL --lieu DOSSIER
        WebGL coupé : le Plan 2D suffit pour poser et déplacer une mire

Codes de sortie : 0 réussi, 1 échoué, 77 en attente (une pièce manque : la coque, Firefox, OpenCV, poppler-utils).
Chaque étape réussie écrit une ligne « ok : … ».
"""
import argparse
import json
import math
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

import pytest  # noqa: E402  (les outils de test de la carte 3D en ont besoin pour « skip »)

from atelier.lieu import charger_lieu, charger_monde, enregistrer_lieu, enregistrer_monde  # noqa: E402
from atelier.lieu import mires as M  # noqa: E402
from atelier.lieu.modeles import Objet  # noqa: E402
from atelier.tests import test_carte3d_communs as C  # noqa: E402
from atelier.tests import test_mires_communs as CM  # noqa: E402


class EnAttente(Exception):
    """Une pièce manque : le critère est « en attente » (77)."""


class Echec(Exception):
    pass


def nb(v, decimales=2):
    """Nombre à la française (21,00)."""
    return f"{v:.{decimales}f}".replace(".", ",")


def ok(texte):
    print("ok : " + texte, flush=True)


def verifier(condition, texte):
    if not condition:
        raise Echec(texte)


# ---------------------------------------------------------------- HTTP

def requete(methode, url, corps=None):
    """(statut, en-têtes, octets) ; jamais d'exception pour un statut HTTP."""
    donnees = None if corps is None else json.dumps(corps).encode()
    req = urllib.request.Request(url, data=donnees, method=methode, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.headers, r.read()          # en-têtes : get() sans souci de la casse
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


def lire_json(api, chemin):
    statut, _, octets = requete("GET", api + chemin)
    verifier(statut == 200, f"GET {chemin} : {statut} {octets[:300]!r}")
    return json.loads(octets)


def poser_salles(api, lieu, salles):
    statut, _, octets = requete("PUT", f"{api}/api/lieux/{lieu}/salles?synchroniser=true", salles)
    return statut, (json.loads(octets) if octets else None)


def valider(dossier):
    """g1-lieu valider : (code, sortie)."""
    p = subprocess.run([str(RACINE / "bin" / "g1-lieu"), "valider", "--lieu", str(dossier)], capture_output=True,
                       text=True, timeout=120)
    return p.returncode, p.stdout + p.stderr


def erreurs_de_validation(sortie):
    """Les lignes d'erreur de g1-lieu valider (« Erreurs (n) : » puis « - … » ; pas les avertissements)."""
    erreurs, dans = [], False
    for ligne in sortie.splitlines():
        if ligne.startswith("Erreurs"):
            dans = True
        elif ligne.startswith(("Avertissements", "Aucune erreur")):
            dans = False
        elif dans and ligne.strip().startswith("- "):
            erreurs.append(ligne.strip()[2:])
    return erreurs


# ---------------------------------------------------------------- critère 43

def verifier_pages(pdf, attendus, contexte):
    """Chaque page : un seul marqueur, du bon numéro, côté à 0,5 mm près, trait de 100 mm, page A4. attendus :
    [(numero, cote_mm)]."""
    pages = CM.pages_pdf(pdf)
    verifier(len(pages) == len(attendus), f"{contexte} : {len(pages)} pages au lieu de {len(attendus)}")
    for i, (l, h) in enumerate(pages):
        verifier(abs(l - 210) <= 0.5 and abs(h - 297) <= 0.5, f"{contexte}, page {i + 1} : {l:.1f} × {h:.1f} mm")
    images = CM.rendre_pages(pdf, 300)
    for i, (image, (numero, cote)) in enumerate(zip(images, attendus)):
        vus = CM.marqueurs(image)
        verifier([n for n, _ in vus] == [numero], f"{contexte}, page {i + 1} : marqueurs vus {[n for n, _ in vus]}, "
                                                  f"attendu [{numero}]")
        mesure = CM.cote_mm(vus[0][1], 300)
        verifier(abs(mesure - cote) <= 0.5, f"{contexte}, page {i + 1} : côté mesuré {mesure:.2f} mm au lieu de {cote}")
        trait = CM.trait_mm(image, 300)
        verifier(trait is not None and abs(trait - 100) <= 0.5, f"{contexte}, page {i + 1} : trait de {trait} mm")
    return images


def critere_43(api, lieux):
    if not (CM.PDFTOPPM and CM.PDFTOTEXT and CM.PDFINFO):
        raise EnAttente("pdftoppm, pdftotext et pdfinfo (poppler-utils) sont nécessaires")
    if CM.cv2_aruco() is None:
        raise EnAttente("OpenCV avec ArUco (.venv-projet) est nécessaire pour détecter les marqueurs")
    dossier = lieux / "demo"
    statut, _, _ = requete("GET", f"{api}/api/lieux/demo/mires")
    if statut == 501:
        raise EnAttente("GET /api/lieux/{id}/mires répond 501 (agent ArUco)")
    # 1. mires de b204, cdi et l'accueil par l'API (numéros de prochain_numero)
    salles = lire_json(api, "/api/lieux/demo/salles")
    verifier(lire_json(api, "/api/lieux/demo/mires")["prochain_numero"] == 0, "prochain numéro d'un lieu sans mire")
    par = {s["id"]: s for s in salles}
    numeros = []
    for ident in ("b204", "cdi", "accueil"):
        n = M.prochain_numero(salles)
        par[ident]["mire"] = M.mire_par_defaut(par[ident], salles)
        verifier(par[ident]["mire"]["numero"] == n, f"mire de {ident} : numéro {par[ident]['mire']['numero']} au lieu de {n}")
        numeros.append(n)
    verifier(numeros == [0, 1, 2] and not set(numeros) & set(M.NUMEROS_RESERVES), f"numéros : {numeros}")
    statut, r = poser_salles(api, "demo", salles)
    verifier(statut == 200, f"PUT …/salles avec trois mires : {statut} {r}")
    verifier(lire_json(api, "/api/lieux/demo/mires")["prochain_numero"] == 3, "prochain numéro après trois mires")
    code, sortie = valider(dossier)
    verifier(code == 0 and not erreurs_de_validation(sortie), f"g1-lieu valider : code {code}\n{sortie[-1500:]}")
    ok("mires de b204, cdi et l'accueil par l'API : numéros 0, 1, 2 (jamais 13 à 18) ; g1-lieu valider sans erreur")
    # 2. refus en 422, en français
    for nom, changement, attendu in (
            ("numéro réservé 14", lambda s: dict(s, mire=dict(s["mire"], numero=14)) if s["id"] == "b204" else s,
             "réservée"),
            ("deux mires n° 1", lambda s: dict(s, mire=dict(s["mire"], numero=1)) if s["id"] == "b204" else s,
             "même mire"),
            ("mire murale liée à 0,4 m", lambda s: dict(s, mire=dict(s["mire"], montage="mur", arret="lie",
                                                                       distance_m=0.4)) if s["id"] == "b204" else s,
             "0,6 m au moins")):
        statut, r = poser_salles(api, "demo", [changement(s) for s in salles])
        erreurs = " ".join((r or {}).get("erreurs") or []) + " " + str((r or {}).get("detail"))
        verifier(statut == 422 and attendu in erreurs, f"{nom} : {statut} {r}")
        ok(f"{nom} : refusé (422) — « {next(e for e in r['erreurs'] if attendu in e)[:110]}… »")
    # 3. une mire au sol sous la table t1 du monde : erreur de g1-lieu valider (sur une autre copie)
    table = lieux / "demo_table"
    monde = charger_monde(table, "rdc")
    monde.objets.append(Objet.boite("t1", (5.0, 3.0), (1.2, 0.6, 0.75), 0.0))      # la table de l'exemple 4.1
    enregistrer_monde(table, "rdc", monde)
    sous = [dict(s) for s in lire_json(api, "/api/lieux/demo_table/salles")]
    for s in sous:
        if s["id"] == "vie_scolaire":
            s["mire"] = {"numero": 0, "montage": "sol", "pose": {"x": 5.0, "y": 3.0, "theta": -1.5708}, "arret": "libre"}
    statut, r = poser_salles(api, "demo_table", sous)
    verifier(statut == 200, f"PUT de la mire sous t1 : {statut} {r}")
    code, sortie = valider(table)
    sous_table = [e for e in sortie.splitlines() if "sous" in e and "mire" in e]
    verifier(code != 0 and sous_table, f"g1-lieu valider aurait dû refuser la mire sous t1 : code {code}\n{sortie[-1500:]}")
    ok(f"mire au sol sous la table t1 : erreur de g1-lieu valider — « {sous_table[0].strip().lstrip('- ')[:120]}… »")
    # 4. le demo sans mire, relu puis réécrit : salles.yaml identique octet pour octet
    brut = lieux / "demo_brut"
    enregistrer_lieu(charger_lieu(brut))
    une = (brut / "salles.yaml").read_bytes()
    enregistrer_lieu(charger_lieu(brut))
    statut, _ = poser_salles(api, "demo_brut", lire_json(api, "/api/lieux/demo_brut/salles"))
    verifier(statut == 200 and (brut / "salles.yaml").read_bytes() == une and b"mire" not in une,
             "le demo sans mire, relu puis réécrit, a changé")
    ok("le demo sans mire relu puis réécrit (fichiers et API) : salles.yaml identique octet pour octet")
    # 5. b204 à 100 mm ; le PDF du lieu et d'un point
    salles = [dict(s, mire=dict(s["mire"], cote_mm=100)) if s["id"] == "b204" else s for s in salles]
    statut, r = poser_salles(api, "demo", salles)
    verifier(statut == 200, f"b204 à 100 mm : {statut} {r}")
    statut, entetes, pdf = requete("GET", f"{api}/api/lieux/demo/mires.pdf")
    verifier(statut == 200 and entetes.get("Content-Type") == "application/pdf" and pdf.startswith(b"%PDF"),
             f"GET …/mires.pdf : {statut} {entetes.get('Content-Type')}")
    textes = CM.texte_pages(pdf)
    noms = [t.strip().split("\n")[0].split("  ")[0] for t in textes]
    verifier(noms == ["Accueil", "CDI", "Salle B204"], f"ordre des pages : {noms}")
    verifier_pages(pdf, [(2, 150.0), (1, 150.0), (0, 100.0)], "mires.pdf")
    for texte, (nom, n) in zip(textes, (("Accueil", 2), ("CDI", 1), ("Salle B204", 0))):
        verifier(nom in texte and f"n° {n}" in texte and "au sol" in texte and "100 %" in texte,
                 f"textes de la page de {nom} : {texte[:400]!r}")
    ok("GET …/mires.pdf : application/pdf, 3 pages A4 (210 × 297 mm), l'accueil d'abord ; pdftoppm -r 300 : un seul "
       "marqueur par page, du bon numéro, côtés 150, 150 et 100 mm à 0,5 mm près, traits de 100 mm ; textes")
    statut, entetes, une_page = requete("GET", f"{api}/api/lieux/demo/mires/b204.pdf")
    verifier(statut == 200 and entetes.get("Content-Type") == "application/pdf", f"GET …/mires/b204.pdf : {statut}")
    verifier_pages(une_page, [(0, 100.0)], "mires/b204.pdf")
    statut, _, corps = requete("GET", f"{api}/api/lieux/demo/mires/vie_scolaire.pdf")
    verifier(statut == 404 and "n'a pas de mire" in json.loads(corps)["detail"], f"point sans mire : {statut} {corps!r}")
    ok("GET …/mires/b204.pdf : 1 page (100 mm) ; un point sans mire : 404 en français")
    # 6. g1-mire imprimer
    sortie_pdf = lieux.parent / "mires_cli.pdf"
    p = subprocess.run([str(RACINE / "bin" / "g1-mire"), "imprimer", "--lieu", str(dossier), "--sortie",
                        str(sortie_pdf)], capture_output=True, text=True, timeout=120)
    verifier(p.returncode == 0 and sortie_pdf.is_file(), f"g1-mire imprimer --lieu : {p.returncode} {p.stdout}{p.stderr}")
    verifier_pages(sortie_pdf.read_bytes(), [(2, 150.0), (1, 150.0), (0, 100.0)], "g1-mire imprimer --lieu")
    verifier(sortie_pdf.read_bytes() == pdf, "g1-mire imprimer --lieu n'écrit pas le même PDF que la route")
    p = subprocess.run([str(RACINE / "bin" / "g1-mire"), "imprimer", "--lieu", str(dossier), "--salle", "cdi",
                        "--sortie", str(sortie_pdf)], capture_output=True, text=True, timeout=120)
    verifier(p.returncode == 0, f"g1-mire imprimer --salle cdi : {p.stdout}{p.stderr}")
    verifier_pages(sortie_pdf.read_bytes(), [(1, 150.0)], "g1-mire imprimer --salle cdi")
    origine = lieux.parent / "origine.pdf"
    p = subprocess.run([str(RACINE / "bin" / "g1-mire"), "imprimer", "--sortie", str(origine)], capture_output=True,
                       text=True, timeout=120)
    verifier(p.returncode == 0, f"g1-mire imprimer (origine) : {p.stdout}{p.stderr}")
    vus = sorted(n for n, _ in CM.marqueurs(CM.rendre_pages(origine.read_bytes(), 150)[0]))
    verifier(vus == [13, 14, 15, 16, 17, 18], f"mire « origine » : marqueurs {vus}")
    ok("g1-mire imprimer --lieu : le même PDF (3 pages, mêmes numéros) ; --salle cdi : 1 page ; sans --lieu : la mire "
       "« origine » (marqueurs 13 à 18)")
    # 7. le cdi en arrêt lié à 0 m
    salles = [M.appliquer_arret_lie(dict(s, mire=dict(s["mire"], arret="lie", distance_m=0.0))) if s["id"] == "cdi"
              else s for s in salles]
    statut, r = poser_salles(api, "demo", salles)
    verifier(statut == 200, f"cdi lié à 0 m : {statut} {r}")
    cdi = CM.salle_du_fichier(dossier, "cdi")
    attendu = M.pose_arrivee_liee(cdi["mire"])
    verifier(math.dist((cdi["pose"]["x"], cdi["pose"]["y"]), attendu[:2]) <= 0.01
             and abs(cdi["pose"]["theta"] - attendu[2]) <= 0.01, f"pose du cdi : {cdi['pose']} au lieu de {attendu}")
    centre = (cdi["mire"]["pose"]["x"], cdi["mire"]["pose"]["y"])
    verifier(abs(math.dist((cdi["pose"]["x"], cdi["pose"]["y"]), centre) - 0.8) <= 0.01,
             "la pose d'arrivée du cdi n'est pas à 0,8 m de sa mire")
    import yaml
    noeud = yaml.safe_load((dossier / "itineraires.yaml").read_text(encoding="utf-8"))["noeuds"]["cdi"]
    verifier(math.dist((noeud["x"], noeud["y"]), attendu[:2]) <= 0.01, f"nœud cdi : {noeud}")
    m = next(x for x in lire_json(api, "/api/lieux/demo/mires")["mires"] if x["salle"] == "cdi")
    verifier(math.dist((m["poses"]["arret"]["x"], m["poses"]["arret"]["y"]), centre) <= 0.01
             and abs(m["poses"]["aveugle_m"] - 0.8) <= 0.01, f"GET …/mires, cdi : {m['poses']}")
    code, sortie = valider(dossier)
    verifier(not erreurs_de_validation(sortie) and code == 0, f"g1-lieu valider après le cdi lié : {sortie[-800:]}")
    ok(f"cdi lié à 0 m : pose d'arrivée ({nb(attendu[0])} ; {nb(attendu[1])}), tournée vers la mire, nœud synchronisé ; "
       "GET …/mires : arrêt au centre de la mire, aveugle_m 0,8")
    # 8. une mire murale : sa page dit « au mur » et la hauteur
    salles = [dict(s, mire={"numero": 3, "cote_mm": 150, "montage": "mur", "hauteur_m": 0.4, "arret": "libre",
                            "pose": {"x": 14.0, "y": 5.58, "theta": 1.5708}}) if s["id"] == "infirmerie" else s
              for s in salles]
    statut, r = poser_salles(api, "demo", salles)
    verifier(statut == 200, f"mire murale de l'infirmerie : {statut} {r}")
    statut, _, mur = requete("GET", f"{api}/api/lieux/demo/mires/infirmerie.pdf")
    verifier(statut == 200, f"PDF de la mire murale : {statut}")
    verifier_pages(mur, [(3, 150.0)], "mires/infirmerie.pdf")
    texte = CM.texte_pages(mur)[0]
    verifier("au mur" in texte and "40 cm" in texte and "Infirmerie" in texte and "n° 3" in texte,
             f"page de la mire murale : {texte[:500]!r}")
    ok("une mire murale à 40 cm : sa page dit « au mur » et « 40 cm », un seul marqueur, n° 3, 150 mm")


# ---------------------------------------------------------------- critère 44

def ouvrir_firefox(prefs=None, largeur=1600, hauteur=1000):
    try:
        return C.ouvrir_firefox(prefs, largeur=largeur, hauteur=hauteur)
    except pytest.skip.Exception as e:            # geckodriver ou Firefox absent
        raise EnAttente(f"Firefox sans fenêtre : {e}") from None


def ouvrir(nav, api, mode="repetition"):
    if not CM.ouvrir_espace(nav, api, mode):
        raise EnAttente("la coque n'ouvre pas l'écran Salles (Placer) : agent Coquille")
    for c in ("salles.mire", "salles.imprimer-mires"):
        if not nav.js("return !!document.querySelector('[data-commande=\"' + arguments[0] + '\"]')", c):
            raise EnAttente(f"la commande {c} n'est pas dans le ruban (contrats)")
    nav.js(CM.ESPION_OPEN)


def carte_3d(nav):
    verifier(CM.choisir_vue(nav, "3d"), "pas de bouton 3D dans la barre de la vue")
    if not CM.attendre_vrai(nav, "return window.carte3d && window.carte3d.etat().webgl", delai=15):
        raise EnAttente("la vue 3D de la coque n'a pas WebGL")
    C.attendre_camera(nav)


def cadrer(nav, bornes):
    nav.js("window.carte3d.vue('dessus'); window.carte3d.recadrer(arguments[0]);", bornes)
    C.attendre_camera(nav)


def mire_3d(nav, ident):
    return next((m for m in nav.js("return window.carte3d.etat().mires || []") if m["salle"] == ident), None)


def ecart_angle(a, b):
    return abs(math.degrees(math.atan2(math.sin(a - b), math.cos(a - b))))


def mire_du_fichier(dossier, ident, predicat=None):
    return CM.attendre_fichier(lambda: (lambda x: x if x and (predicat is None or predicat(x)) else None)(
        (CM.salle_du_fichier(dossier, ident) or {}).get("mire")))


def erreurs_page(nav):
    return nav.js("return window.erreursAtelier || []")


def parcours(api, dossier, captures):
    nav, gecko = ouvrir_firefox()
    try:
        if not C.webgl_disponible(nav):
            raise EnAttente(C.RAISON_SANS_WEBGL)
        ouvrir(nav, api)
        carte_3d(nav)
        # Ajouter une mire à b204
        verifier(CM.choisir_point(nav, "b204"), "b204 choisie dans l'arbre : pas de bloc « Mire ArUco »")
        verifier(CM.cliquer(nav, "[data-role=ajouter-mire]"), "pas de bouton « Ajouter une mire »")
        m = CM.attendre_vrai(nav, "return (window.carte3d.etat().mires || []).find((m) => m.salle === 'b204')")
        verifier(m and m["numero"] == 0 and m["montage"] == "sol" and math.dist((m["x"], m["y"]), (21.0, 13.8)) <= 0.01,
                 f"mire ajoutée : {m}")
        verifier(CM.ok_du_panneau(nav), "✓ Enregistrer inactif")
        s = mire_du_fichier(dossier, "b204")
        verifier(s and s["numero"] == 0 and math.dist((s["pose"]["x"], s["pose"]["y"]), (21.0, 13.8)) <= 0.01,
                 f"salles.yaml, b204 : {s}")
        ok("Réel (répétition) › Placer, b204, « Ajouter une mire » : n° 0, au sol à 0,8 m devant (carte 3D à 1 cm), "
           "✓ : salles.yaml la contient")
        if captures:
            cadrer(nav, {"xmin": 18.5, "ymin": 11.5, "xmax": 23.5, "ymax": 15.5})
            nav.capture(captures / "critere44_ajout.png")
        # Mire ArUco : glisser et tourner en 3D
        verifier(CM.commande(nav, "salles.mire"), "commande salles.mire")
        verifier(CM.attendre_vrai(nav, "const e = window.carte3d.etat(); return e.outil === 'mire' && e.idOutil === 'b204'"),
                 "la commande salles.mire ne prend pas l'outil « mire » pour b204")
        cadrer(nav, {"xmin": 19.0, "ymin": 12.0, "xmax": 23.0, "ymax": 15.5})
        C.glisser(nav, [C.vers_ecran(nav, 21.0, 13.8), C.vers_ecran(nav, 21.0, 14.1), C.vers_ecran(nav, 21.0, 14.5)])
        time.sleep(0.3)
        p = nav.js("return window.carte3d.positionRepere('mire', 'b204', 'poignee')")
        C.glisser(nav, [(p["x"], p["y"]), C.vers_ecran(nav, 20.6, 14.9), C.vers_ecran(nav, 20.3, 14.5)])
        time.sleep(0.3)
        verifier(CM.ok_du_panneau(nav), "✓ Enregistrer inactif après le glissé")
        s = mire_du_fichier(dossier, "b204", lambda x: x["pose"]["y"] > 14.3)
        verifier(s and math.dist((s["pose"]["x"], s["pose"]["y"]), (21.0, 14.5)) <= 0.05
                 and ecart_angle(s["pose"]["theta"], math.pi) <= 2, f"salles.yaml après glissé et rotation : {s}")
        ok(f"« Mire ArUco » : glissée en 3D vers (21,0 ; 14,5) et tournée de 90°, ✓ : salles.yaml ({nb(s['pose']['x'])} ; "
           f"{nb(s['pose']['y'])} ; {math.degrees(s['pose']['theta']):.0f}°)")
        if captures:
            nav.capture(captures / "critere44_glissee_3d.png")
        # Plan 2D : mêmes coordonnées ; glissée en 2D, retrouvée en 3D
        bornes = C.lire_api(api, "/api/lieux/demo/etages/rdc/carte.yaml")["bornes"]
        verifier(CM.choisir_vue(nav, "plan"), "pas de bouton Plan 2D")
        CM.attendre_plan_stable(nav)
        centre = CM.attendre_vrai(nav, "const e = document.querySelector('[data-role=vue-plan] [data-mire=b204]');"
                                       "if (!e) return null; const q = e.getBoundingClientRect();"
                                       "return q.width > 0 ? [q.left + q.width / 2, q.top + q.height / 2] : null;")
        verifier(centre, "le Plan 2D n'a pas le marqueur de la mire ([data-mire=b204])")
        xy = CM.point_du_plan(nav, bornes, centre[0], centre[1])
        verifier(math.dist(xy, (21.0, 14.5)) <= 0.05, f"marqueur 2D de la mire en {xy}")
        ok(f"Plan 2D : le marqueur de la mire en ({nb(xy[0])} ; {nb(xy[1])}) (lat = y, lng = x, à 5 cm)")
        if captures:
            nav.capture(captures / "critere44_plan_2d.png")
        CM.glisser_fenetre(nav, centre, (centre[0] - 50, centre[1] + 40))
        time.sleep(0.4)
        verifier(CM.ok_du_panneau(nav), "✓ Enregistrer inactif après le glissé 2D")
        s = mire_du_fichier(dossier, "b204", lambda x: math.dist((x["pose"]["x"], x["pose"]["y"]), (21.0, 14.5)) > 0.2)
        verifier(s, "la mire glissée en 2D n'a pas bougé dans salles.yaml")
        CM.choisir_vue(nav, "3d")
        C.attendre_camera(nav)
        trouve = CM.attendre_vrai(nav, """
          const c = window.carte3d; const a = c.positionRepere('mire', 'b204'); const b = c.versEcran(arguments[0], arguments[1], 0);
          return a && b && Math.hypot(a.x - b.x, a.y - b.y) <= 3 ? [a, b] : null;""", s["pose"]["x"], s["pose"]["y"])
        verifier(trouve, f"la mire déplacée en 2D en ({s['pose']['x']} ; {s['pose']['y']}) n'est pas à sa place en 3D")
        ok(f"mire glissée dans le Plan 2D en ({nb(s['pose']['x'])} ; {nb(s['pose']['y'])}) : retrouvée en 3D à 3 pixels "
           "près")
        # Arrêt lié à 0 m (b204), puis montage mur : 0,4 refusé, 0,6 accepté
        verifier(CM.choisir_point(nav, "b204"), "b204 de nouveau choisie")
        CM.champ_mire(nav, "mire-arret", "lie")
        verifier(CM.attendre_vrai(nav, "return !!document.querySelector('[data-champ=mire-distance]')"),
                 "pas de champ distance pour l'arrêt lié")
        CM.champ_mire(nav, "mire-distance", "0")
        m = CM.attendre_vrai(nav, "const m = (window.carte3d.etat().mires || []).find((x) => x.salle === 'b204');"
                                  "return m && m.fantome ? m : null;")
        verifier(m and m["trait"], f"arrêt lié : trait et fantôme de l'arrêt attendus : {m}")
        mire_js = {"numero": 0, "montage": "sol", "pose": {"x": m["x"], "y": m["y"], "theta": m["theta"]},
                   "arret": "lie", "distance_m": 0.0}
        attendu = M.pose_arrivee_liee(mire_js)
        x = float(CM.valeur_champ(nav, "x", "[data-role=panneau]"))
        y = float(CM.valeur_champ(nav, "y", "[data-role=panneau]"))
        verifier(math.dist((x, y), attendu[:2]) <= 0.01, f"pose du point lié ({x} ; {y}) au lieu de {attendu}")
        verifier(math.dist((m["fantome"]["x"], m["fantome"]["y"]), (m["x"], m["y"])) <= 0.01,
                 "le fantôme de l'arrêt n'est pas sur la mire")
        ok(f"« Le robot s'arrête par rapport à la mire », 0 m : la pose du point devient ({nb(x)} ; {nb(y)}) (1 cm), le "
           "trait mire–point et le fantôme de l'arrêt (sur la mire) sont dessinés")
        if captures:
            cadrer(nav, {"xmin": s["pose"]["x"] - 2.2, "ymin": s["pose"]["y"] - 2.2, "xmax": s["pose"]["x"] + 2.2,
                         "ymax": s["pose"]["y"] + 2.2})
            nav.capture(captures / "critere44_arret_lie.png")
        CM.champ_mire(nav, "mire-montage", "mur")
        verifier(CM.attendre_vrai(nav, "return !!document.querySelector('[data-champ=mire-hauteur]')"),
                 "montage mur : pas de champ hauteur")
        CM.champ_mire(nav, "mire-distance", "0.4")
        refus = CM.attendre_vrai(nav, "const r = document.querySelector('[data-role=mire-refus]');"
                                      "return r && !r.hidden ? r.textContent : null;")
        verifier(refus and "0,6 m au moins" in refus, f"0,4 m au mur : pas de refus dans le panneau ({refus})")
        verifier(float(CM.valeur_champ(nav, "mire-distance")) == 0.6, "la distance refusée est restée dans le champ")
        CM.champ_mire(nav, "mire-distance", "0.6")
        verifier(CM.ok_du_panneau(nav), "✓ inactif (mur, 0,6 m)")
        s = mire_du_fichier(dossier, "b204", lambda x: x.get("montage") == "mur")
        verifier(s and s["arret"] == "lie" and s["distance_m"] == 0.6, f"salles.yaml, mire murale : {s}")
        ok(f"montage mur et distance 0,4 : refusé dans le panneau (« {refus} ») ; 0,6 : accepté et enregistré")
        # Imprimer les mires, Imprimer sa mire ; l'arbre
        nav.js("window.ouverturesAtelier = [];")
        verifier(CM.commande(nav, "salles.imprimer-mires"), "commande salles.imprimer-mires")
        CM.choisir_point(nav, "b204")
        verifier(CM.cliquer(nav, "[data-role=imprimer-mire]"), "pas de bouton « Imprimer sa mire »")
        urls = [o["url"] for o in (CM.attendre_vrai(nav, "const o = window.ouverturesAtelier || [];"
                                                         "return o.length >= 2 ? o : null;") or [])]
        verifier(urls == ["/api/lieux/demo/mires.pdf", "/api/lieux/demo/mires/b204.pdf"], f"window.open : {urls}")
        for url in urls:
            statut, entetes, _ = requete("GET", api + url)
            verifier(statut == 200 and entetes.get("Content-Type") == "application/pdf", f"{url} : {statut}")
        texte = CM.attendre_vrai(nav, "const n = document.querySelector('[data-noeud=\"mire:b204\"]');"
                                      "return n ? n.textContent : null;", delai=15)
        verifier(texte and "Mire n° 0" in texte, f"l'arbre ne montre pas « Mire n° 0 » : {texte}")
        ok("« Imprimer les mires » et « Imprimer sa mire » ouvrent le PDF (window.open, 200 application/pdf) ; l'arbre "
           "montre « Mire n° 0 »")
        if captures:
            nav.capture(captures / "critere44_panneau.png")
        err = erreurs_page(nav)
        verifier(err == [], f"erreurs dans la page : {err}")
        # Simulation : les mêmes commandes
        ouvrir(nav, api, "simu")
        verifier(nav.js("return document.querySelector('[data-role=espace]').getAttribute('data-mode')") == "simu",
                 "pas en Simulation")
        carte_3d(nav)
        verifier(CM.choisir_point(nav, "amphi"), "amphi choisi")
        verifier(CM.commande(nav, "salles.mire"), "commande salles.mire en Simulation")
        m = CM.attendre_vrai(nav, "return (window.carte3d.etat().mires || []).find((m) => m.salle === 'amphi')")
        verifier(m and m["numero"] == 1, f"mire de l'amphi : {m}")
        cadrer(nav, {"xmin": 7.0, "ymin": 12.0, "xmax": 11.0, "ymax": 15.5})
        C.glisser(nav, [C.vers_ecran(nav, 9.0, 13.8), C.vers_ecran(nav, 9.3, 13.6), C.vers_ecran(nav, 9.6, 13.5)])
        verifier(CM.ok_du_panneau(nav), "✓ inactif en Simulation")
        s = mire_du_fichier(dossier, "amphi", lambda x: x["pose"]["x"] > 9.4)
        verifier(s and s["numero"] == 1 and math.dist((s["pose"]["x"], s["pose"]["y"]), (9.6, 13.5)) <= 0.05,
                 f"salles.yaml, amphi : {s}")
        ok("Simulation : « Mire ArUco » ajoute la mire de l'amphi (n° 1), glissée en 3D, ✓ : salles.yaml")
        if captures:
            cadrer(nav, {"xmin": 0, "ymin": 0, "xmax": 30, "ymax": 20})
            nav.capture(captures / "critere44_simulation.png")
        err = erreurs_page(nav)
        verifier(err == [], f"erreurs dans la page : {err}")
        ok("aucune erreur dans la page")
    finally:
        C.fermer_firefox(nav, gecko)
    # 1366 px : le ruban et la barre d'état tiennent
    nav, gecko = ouvrir_firefox(largeur=1366, hauteur=768)
    try:
        ouvrir(nav, api)
        CM.choisir_point(nav, "b204")
        mesure = nav.js("""
          const page = document.documentElement;
          const r = document.querySelector('[data-role=ruban]') || document.querySelector('.ruban');
          const b = document.querySelector('[data-role=barre-etat]');
          const vis = (s) => { const e = document.querySelector(s); if (!e) return false;
            const q = e.getBoundingClientRect(); return q.width > 0 && q.left >= 0 && q.right <= innerWidth; };
          return {page: page.scrollWidth <= innerWidth + 1, ruban: !r || r.scrollWidth <= r.clientWidth + 1,
                  barre: !b || b.scrollWidth <= b.clientWidth + 1, mire: vis('[data-commande="salles.mire"]'),
                  imprimer: vis('[data-commande="salles.imprimer-mires"]'),
                  bloc: (() => { const p = document.querySelector('[data-role=panneau-mire]');
                    return !!p && p.scrollWidth <= p.clientWidth + 1; })(), largeur: innerWidth};""")
        verifier(all(mesure[k] for k in ("page", "ruban", "barre", "mire", "imprimer", "bloc")),
                 f"à 1366 px : {mesure}")
        ok(f"à {mesure['largeur']} px : le ruban, la barre d'état et le bloc « Mire ArUco » tiennent, les deux commandes "
           "des mires sont visibles")
        if captures:
            nav.capture(captures / "critere44_1366.png")
        err = erreurs_page(nav)
        verifier(err == [], f"erreurs dans la page : {err}")
    finally:
        C.fermer_firefox(nav, gecko)


def sans_webgl(api, dossier, captures=None):
    nav, gecko = ouvrir_firefox({"webgl.disabled": True})
    try:
        ouvrir(nav, api)
        if not CM.attendre_vrai(nav, "return !!document.querySelector('[data-role=carte3d-sans-webgl]')", delai=15):
            raise EnAttente("sans WebGL, la coque ne montre pas [data-role=carte3d-sans-webgl] : agent Coquille")
        verifier(CM.choisir_point(nav, "cdi"), "cdi choisi")
        verifier(CM.commande(nav, "salles.mire"), "commande salles.mire")
        verifier(CM.attendre_vrai(nav, "return !!document.querySelector('[data-role=vue-plan] [data-mire=cdi]')"),
                 "pas de marqueur 2D pour la mire ajoutée")
        bornes = C.lire_api(api, "/api/lieux/demo/etages/rdc/carte.yaml")["bornes"]
        CM.attendre_plan_stable(nav)
        CM.glisser_fenetre(nav, CM.pixel_plan(nav, bornes, 24.0, 6.4), CM.pixel_plan(nav, bornes, 24.0, 5.8))
        time.sleep(0.4)
        verifier(CM.ok_du_panneau(nav), "✓ inactif")
        s = mire_du_fichier(dossier, "cdi", lambda x: x["pose"]["x"] > 23.5)
        verifier(s and math.dist((s["pose"]["x"], s["pose"]["y"]), (24.0, 6.4)) <= 0.06
                 and ecart_angle(s["pose"]["theta"], -math.pi / 2) <= 2, f"mire posée en 2D : {s}")
        ok("sans WebGL : « Mire ArUco », un appui sur le Plan 2D pose la mire en (24,0 ; 6,4), tirée vers le sud")
        centre = CM.centre_element(nav, "[data-role=vue-plan] [data-mire=cdi]")
        CM.glisser_fenetre(nav, centre, (centre[0] - 30, centre[1]))
        time.sleep(0.4)
        verifier(CM.ok_du_panneau(nav), "✓ inactif")
        s2 = mire_du_fichier(dossier, "cdi", lambda x: x["pose"]["x"] < 23.8)
        verifier(s2, "la mire glissée en 2D n'a pas bougé")
        ok(f"sans WebGL : la mire glissée sur le Plan 2D, en ({nb(s2['pose']['x'])} ; {nb(s2['pose']['y'])})")
        if captures:
            nav.capture(captures / "critere44_sans_webgl.png")
        err = erreurs_page(nav)
        verifier(err == [], f"erreurs dans la page : {err}")
        ok("aucune erreur dans la page")
    finally:
        C.fermer_firefox(nav, gecko)


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sous = p.add_subparsers(dest="commande", required=True)
    a = sous.add_parser("pdf")
    a.add_argument("--api", required=True)
    a.add_argument("--lieux", required=True, type=Path)
    for nom in ("parcours", "sans-webgl"):
        a = sous.add_parser(nom)
        a.add_argument("--api", required=True)
        a.add_argument("--lieu", required=True, type=Path)
        a.add_argument("--captures", type=Path)
    args = p.parse_args()
    try:
        if args.commande == "pdf":
            critere_43(args.api, args.lieux)
        elif args.commande == "parcours":
            parcours(args.api, args.lieu, args.captures)
        else:
            sans_webgl(args.api, args.lieu, args.captures)
    except EnAttente as e:
        print(f"en attente : {e}", flush=True)
        return 77
    except Echec as e:
        print(f"échec : {e}", flush=True)
        return 1
    except (urllib.error.URLError, RuntimeError, subprocess.SubprocessError) as e:
        print(f"échec : {e}", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
