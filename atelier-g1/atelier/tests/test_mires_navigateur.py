"""Les mires dans l'Atelier, par la coque, dans Firefox sans fenêtre (vague 7, sections 14.2 et 14.7 du plan) : agent
ArUco.

  - Réel (répétition) › Placer : « Ajouter une mire » à b204 (n° 0, au sol, 0,8 m devant), la commande « Mire ArUco »
    (outil de placement), la mire glissée puis tournée en 3D, ✓ : salles.yaml ; le Plan 2D aux mêmes coordonnées, la
    mire glissée en 2D retrouvée en 3D ;
  - le bloc « Mire ArUco » : arrêt lié à 0 m (trait et fantôme de l'arrêt, pose du point en lecture seule), montage mur
    (la distance passe à 0,6 m), 0,4 m refusé avec la phrase du contrat, numéro réservé refusé, ✓ ; « Retirer la mire » ;
  - « Imprimer les mires » et « Imprimer sa mire » (window.open espionné ; le PDF répond), l'arbre « Mire n° 0 », « Recaler
    maintenant » grisé sans navigation ;
  - Simulation : les mêmes commandes ; sans WebGL, le Plan 2D suffit pour poser et déplacer une mire ; à 1366 px, le ruban
    et la barre d'état tiennent. Jamais d'erreur dans la page.
WebGL dans Firefox sans fenêtre : il faut l'affichage X de la session (DISPLAY) ; sinon les tests 3D sont sautés.
"""
import math
import time
import urllib.request

import pytest

from . import test_carte3d_communs as C
from . import test_mires_communs as CM
from .test_carte3d_communs import atelier_carte3d, firefox, firefox_sans_webgl, lieux_carte3d  # noqa: F401


def _ouvrir(nav, atelier, mode="repetition"):
    assert CM.ouvrir_espace(nav, atelier["adresse"], mode), "l'écran Salles ne s'ouvre pas"
    nav.js(CM.ESPION_OPEN)


def _carte_3d(nav):
    assert CM.choisir_vue(nav, "3d")
    assert CM.attendre_vrai(nav, "return window.carte3d && window.carte3d.etat().webgl", delai=15)
    C.attendre_camera(nav)


def _cadrer(nav, bornes):
    nav.js("window.carte3d.vue('dessus'); window.carte3d.recadrer(arguments[0]);", bornes)
    C.attendre_camera(nav)


def _mire_3d(nav, ident):
    return next((m for m in nav.js("return window.carte3d.etat().mires") if m["salle"] == ident), None)


def _sans_erreur(nav):
    assert nav.js("return window.erreursAtelier || []") == []


def _bornes(atelier):
    return C.lire_api(atelier["adresse"], "/api/lieux/demo/etages/rdc/carte.yaml")["bornes"]


def _ecart_angle(a, b):
    return abs(math.degrees(math.atan2(math.sin(a - b), math.cos(a - b))))


# ---------------------------------------------------------------- 3D et 2D

def test_ajouter_deplacer_tourner_en_3d_puis_en_2d(atelier_carte3d, firefox):
    nav, dossier = firefox, atelier_carte3d["dossier"]
    _ouvrir(nav, atelier_carte3d)
    _carte_3d(nav)
    assert CM.choisir_point(nav, "b204")
    # pas encore de mire : « Ajouter une mire »
    assert nav.js("return !!document.querySelector('[data-role=ajouter-mire]')")
    assert CM.cliquer(nav, "[data-role=ajouter-mire]")
    m = CM.attendre_vrai(nav, "return (window.carte3d.etat().mires || []).find((m) => m.salle === 'b204')")
    assert m and m["numero"] == 0 and m["montage"] == "sol" and m["trait"] is True
    assert math.dist((m["x"], m["y"]), (21.0, 13.8)) <= 0.01 and abs(m["theta"] - 1.5708) < 1e-3
    assert nav.js("return document.querySelector('[data-role=badge-mire]').textContent") == "n° 0"
    assert nav.js("return document.querySelector('.carte3d-etiquette[data-mire=b204]').textContent") == "n° 0"
    assert CM.ok_du_panneau(nav)
    s = CM.attendre_fichier(lambda: (CM.salle_du_fichier(dossier, "b204") or {}).get("mire"))
    assert s["numero"] == 0 and s["montage"] == "sol" and s["pose"]["y"] == pytest.approx(13.8)
    # la caméra de la tête voit la mire depuis le point (GET …/mires, la version enregistrée)
    assert "voit la mire depuis le point" in CM.attendre_vrai(
        nav, "const v = document.querySelector('[data-role=mire-vue]'); return v && !v.hidden ? v.textContent : null;")
    # la commande « Mire ArUco » : l'outil de placement de la mire du point choisi
    assert CM.commande(nav, "salles.mire")
    assert CM.attendre_vrai(nav, "const e = window.carte3d.etat(); return e.outil === 'mire' && e.idOutil === 'b204'")
    _cadrer(nav, {"xmin": 19.0, "ymin": 12.0, "xmax": 23.0, "ymax": 15.5})
    C.glisser(nav, [C.vers_ecran(nav, 21.0, 13.8), C.vers_ecran(nav, 21.0, 14.1), C.vers_ecran(nav, 21.0, 14.5)])
    time.sleep(0.3)
    m = _mire_3d(nav, "b204")
    assert math.dist((m["x"], m["y"]), (21.0, 14.5)) <= 0.03, m
    # tournée de 90° par sa poignée (au bout de sa flèche)
    p = nav.js("return window.carte3d.positionRepere('mire', 'b204', 'poignee')")
    C.glisser(nav, [(p["x"], p["y"]), C.vers_ecran(nav, 20.6, 14.9), C.vers_ecran(nav, 20.3, 14.5)])
    time.sleep(0.3)
    m = _mire_3d(nav, "b204")
    assert _ecart_angle(m["theta"], math.pi) < 1.0, m
    assert CM.ok_du_panneau(nav)
    s = CM.attendre_fichier(lambda: (lambda x: x if x and x["pose"]["y"] > 14.3 else None)(
        (CM.salle_du_fichier(dossier, "b204") or {}).get("mire")))
    assert s and math.dist((s["pose"]["x"], s["pose"]["y"]), (21.0, 14.5)) <= 0.05
    assert _ecart_angle(s["pose"]["theta"], math.pi) <= 2.0
    # le Plan 2D : le marqueur de la mire aux mêmes coordonnées
    bornes = _bornes(atelier_carte3d)
    assert CM.choisir_vue(nav, "plan")
    assert CM.attendre_plan_stable(nav)
    centre = CM.attendre_vrai(nav, "const e = document.querySelector('[data-role=vue-plan] [data-mire=b204]');"
                                   "if (!e) return null; const q = e.getBoundingClientRect();"
                                   "return q.width > 0 ? [q.left + q.width / 2, q.top + q.height / 2] : null;")
    assert centre
    xy = CM.point_du_plan(nav, bornes, centre[0], centre[1])
    assert math.dist(xy, (21.0, 14.5)) <= 0.05, xy
    # glissée en 2D, puis retrouvée en 3D
    CM.glisser_fenetre(nav, centre, (centre[0] - 50, centre[1] + 40))
    time.sleep(0.4)
    assert CM.ok_du_panneau(nav)
    s = CM.attendre_fichier(lambda: (lambda x: x if x and math.dist((x["pose"]["x"], x["pose"]["y"]), (21.0, 14.5)) > 0.2
                                     else None)((CM.salle_du_fichier(dossier, "b204") or {}).get("mire")))
    assert s, "la mire glissée en 2D n'a pas bougé dans salles.yaml"
    assert CM.choisir_vue(nav, "3d")
    C.attendre_camera(nav)
    trouve = CM.attendre_vrai(nav, """
      const c = window.carte3d; const a = c.positionRepere('mire', 'b204'); const b = c.versEcran(arguments[0], arguments[1], 0);
      return a && b && Math.hypot(a.x - b.x, a.y - b.y) <= 3 ? [a, b] : null;""", s["pose"]["x"], s["pose"]["y"])
    assert trouve
    _sans_erreur(nav)


def test_arret_lie_mur_refus_et_retrait(atelier_carte3d, firefox):
    nav, dossier = firefox, atelier_carte3d["dossier"]
    _ouvrir(nav, atelier_carte3d)
    _carte_3d(nav)
    assert CM.choisir_point(nav, "cdi")
    assert CM.cliquer(nav, "[data-role=ajouter-mire]")
    assert CM.attendre_vrai(nav, "return !!document.querySelector('[data-champ=mire-arret]')")
    # arrêt lié à 0 m : le robot finit sur la mire ; la navigation l'amène à 0,8 m (la pose du point)
    assert CM.champ_mire(nav, "mire-arret", "lie")
    assert CM.attendre_vrai(nav, "return !!document.querySelector('[data-champ=mire-distance]')")
    assert CM.champ_mire(nav, "mire-distance", "0")
    m = CM.attendre_vrai(nav, "const m = (window.carte3d.etat().mires || []).find((x) => x.salle === 'cdi');"
                              "return m && m.fantome ? m : null;")
    assert m["arret"] == "lie" and m["trait"] is True
    assert math.dist((m["fantome"]["x"], m["fantome"]["y"]), (23.0, 6.2)) <= 0.01
    assert float(CM.valeur_champ(nav, "x", "[data-role=panneau]")) == pytest.approx(23.0, abs=0.01)
    assert float(CM.valeur_champ(nav, "y", "[data-role=panneau]")) == pytest.approx(7.0, abs=0.01)
    assert nav.js("return document.querySelector('[data-role=panneau] [data-champ=x] input').readOnly")
    assert "sur la mire" in nav.js("return document.querySelector('[data-role=mire-resume]').textContent")
    # au mur : la distance passe à 0,6 m ; 0,4 m est refusé avec la phrase du contrat ; 0,6 m accepté
    assert CM.champ_mire(nav, "mire-montage", "mur")
    assert CM.attendre_vrai(nav, "return !!document.querySelector('[data-champ=mire-hauteur]')")
    assert float(CM.valeur_champ(nav, "mire-distance")) == pytest.approx(0.6)
    assert CM.champ_mire(nav, "mire-distance", "0.4")
    refus = CM.attendre_vrai(nav, "const r = document.querySelector('[data-role=mire-refus]');"
                                  "return r && !r.hidden ? r.textContent : null;")
    assert refus == "Une mire murale demande un arrêt à 0,6 m au moins (le robot ne doit pas foncer dans le mur)."
    assert float(CM.valeur_champ(nav, "mire-distance")) == pytest.approx(0.6)
    assert CM.champ_mire(nav, "mire-distance", "0.6")
    # un numéro réservé est refusé, un numéro libre accepté
    assert CM.champ_mire(nav, "mire-numero", "14")
    assert "réservés" in CM.attendre_vrai(nav, "const r = document.querySelector('[data-role=mire-refus]');"
                                              "return r && !r.hidden ? r.textContent : null;")
    assert CM.champ_mire(nav, "mire-numero", "5")
    assert CM.attendre_vrai(nav, "return document.querySelector('[data-role=badge-mire]').textContent === 'n° 5'")
    assert CM.ok_du_panneau(nav)
    s = CM.attendre_fichier(lambda: (lambda x: x if x and x.get("mire", {}).get("numero") == 5 else None)(
        CM.salle_du_fichier(dossier, "cdi")))
    assert s["mire"]["montage"] == "mur" and s["mire"]["arret"] == "lie" and s["mire"]["distance_m"] == 0.6
    # la pose du point est celle qui se déduit de la mire murale (devant le mur, face à lui)
    from atelier.lieu import mires as M
    x, y, theta = M.pose_arrivee_liee(s["mire"])
    assert math.dist((s["pose"]["x"], s["pose"]["y"]), (x, y)) <= 0.01 and _ecart_angle(s["pose"]["theta"], theta) < 1
    # « Retirer la mire »
    assert CM.choisir_point(nav, "cdi")
    assert CM.cliquer(nav, "[data-role=retirer-mire]")
    assert CM.attendre_vrai(nav, "return !!document.querySelector('[data-role=ajouter-mire]')")
    assert CM.ok_du_panneau(nav)
    assert CM.attendre_fichier(lambda: "mire" not in CM.salle_du_fichier(dossier, "cdi"))
    _sans_erreur(nav)


# ---------------------------------------------------------------- imprimer, arbre, recaler

def test_imprimer_arbre_et_recaler(atelier_carte3d, firefox_sans_webgl):
    nav, api = firefox_sans_webgl, atelier_carte3d["adresse"]
    _ouvrir(nav, atelier_carte3d)
    # sans mire : « Imprimer les mires » le dit, rien ne s'ouvre
    assert CM.commande(nav, "salles.imprimer-mires")
    time.sleep(0.4)
    assert CM.ouvertures(nav) == []
    assert "pas encore de mire" in nav.js("return document.querySelector('[data-role=barre-etat]').textContent")
    assert CM.choisir_point(nav, "b204")
    assert CM.cliquer(nav, "[data-role=ajouter-mire]")
    assert CM.ok_du_panneau(nav)
    assert CM.attendre_fichier(lambda: (CM.salle_du_fichier(atelier_carte3d["dossier"], "b204") or {}).get("mire"))
    assert CM.commande(nav, "salles.imprimer-mires")
    assert CM.attendre_vrai(nav, "return (window.ouverturesAtelier || []).length === 1")
    assert CM.choisir_point(nav, "b204")
    assert CM.cliquer(nav, "[data-role=imprimer-mire]")
    assert CM.attendre_vrai(nav, "return (window.ouverturesAtelier || []).length === 2")
    urls = [o["url"] for o in CM.ouvertures(nav)]
    assert urls == ["/api/lieux/demo/mires.pdf", "/api/lieux/demo/mires/b204.pdf"]
    assert all(o["cible"] == "_blank" for o in CM.ouvertures(nav))
    for url in urls:
        with urllib.request.urlopen(api + url, timeout=20) as r:
            assert r.status == 200 and r.headers["Content-Type"] == "application/pdf" and r.read(4) == b"%PDF"
    # une mire pas encore enregistrée : « Imprimer sa mire » enregistre d'abord, puis ouvre le PDF
    assert CM.choisir_point(nav, "cdi")
    assert CM.cliquer(nav, "[data-role=ajouter-mire]")
    assert CM.attendre_vrai(nav, "return !!document.querySelector('[data-role=imprimer-mire]')")
    assert CM.cliquer(nav, "[data-role=imprimer-mire]")
    assert CM.attendre_vrai(nav, "return (window.ouverturesAtelier || []).length === 3")
    assert CM.ouvertures(nav)[2]["url"] == "/api/lieux/demo/mires/cdi.pdf"
    assert CM.attendre_fichier(lambda: (CM.salle_du_fichier(atelier_carte3d["dossier"], "cdi") or {}).get("mire"))
    with urllib.request.urlopen(api + "/api/lieux/demo/mires/cdi.pdf", timeout=20) as r:
        assert r.status == 200
    assert CM.choisir_point(nav, "b204")
    # « Recaler maintenant » : grisé sans navigation, avec la raison
    b = nav.js("const b = document.querySelector('[data-role=recaler-mire]'); return [b.disabled, b.title];")
    assert b[0] is True and "navigation" in b[1]
    # l'arbre : « Mire n° 0 » sous b204 ; un clic choisit le point et montre son bloc
    texte = CM.attendre_vrai(nav, "const n = document.querySelector('[data-noeud=\"mire:b204\"]');"
                                  "return n ? n.textContent : null;", delai=15)
    assert texte and "Mire n° 0" in texte and "au sol" in texte
    assert CM.choisir_point(nav, "accueil")
    nav.js("document.querySelector('[data-noeud=\"mire:b204\"]').click()")
    assert CM.attendre_vrai(nav, "const t = document.querySelector('[data-role=panneau] [data-champ=nom] input');"
                                 "return t && t.value === 'Salle B204' && !!document.querySelector('.bloc-mire-montre');")
    _sans_erreur(nav)


@pytest.mark.skipif(CM.cv2_aruco() is None, reason="OpenCV avec ArUco absent (.venv-projet)")
def test_le_pdf_dans_le_lecteur_du_navigateur_sans_trait_gris(atelier_carte3d, firefox_sans_webgl, tmp_path):
    """Revue de la vague 7 : « Imprimer sa mire » ouvre le PDF dans le lecteur de Firefox, où de fins traits gris
    coupaient le noir du marqueur entre deux rangées de cellules (niveaux 32 à 63). On ouvre le PDF de deux mires à
    plusieurs zooms, on capture la page et on regarde le bord commun de chaque paire de cellules noires voisines."""
    import numpy as np
    from PIL import Image

    from .test_mires_pdf import coutures_du_marqueur
    nav = firefox_sans_webgl
    CM.lieu_avec_mires(atelier_carte3d["dossier"])
    vus = 0
    for salle, zoom in (("cdi", "page-fit"), ("cdi", "80"), ("b204", "page-fit"), ("accueil", "70")):
        nav.ouvrir("about:blank")
        nav.ouvrir(atelier_carte3d["adresse"] + f"/api/lieux/demo/mires/{salle}.pdf#zoom={zoom}")
        fin = time.monotonic() + 20
        pire = None
        while pire is None and time.monotonic() < fin:
            time.sleep(1.0)
            nav.capture(tmp_path / "pdf.png")
            image = np.array(Image.open(tmp_path / "pdf.png").convert("L"))
            if len(CM.marqueurs(image)) == 1:                # la page est rendue et le marqueur tient dans la fenêtre
                time.sleep(0.5)
                nav.capture(tmp_path / "pdf.png")
                pire = coutures_du_marqueur(np.array(Image.open(tmp_path / "pdf.png").convert("L")))
        assert pire is not None, f"le PDF de {salle} ne s'affiche pas dans le lecteur (zoom {zoom})"
        assert pire <= 8, f"trait gris (niveau {pire}) dans le noir du marqueur de {salle}, zoom {zoom}"
        vus += 1
    assert vus == 4


# ---------------------------------------------------------------- Simulation, sans WebGL, 1366 px

def test_en_simulation_les_memes_commandes(atelier_carte3d, firefox):
    nav, dossier = firefox, atelier_carte3d["dossier"]
    _ouvrir(nav, atelier_carte3d, mode="simu")
    assert nav.js("return document.querySelector('[data-role=espace]').getAttribute('data-mode')") == "simu"
    _carte_3d(nav)
    assert CM.choisir_point(nav, "amphi")
    # la commande ajoute la mire (le point n'en a pas) et prend l'outil
    assert CM.commande(nav, "salles.mire")
    m = CM.attendre_vrai(nav, "return (window.carte3d.etat().mires || []).find((m) => m.salle === 'amphi')")
    assert m and math.dist((m["x"], m["y"]), (9.0, 13.8)) <= 0.01
    assert CM.attendre_vrai(nav, "return window.carte3d.etat().outil === 'mire'")
    _cadrer(nav, {"xmin": 7.0, "ymin": 12.0, "xmax": 11.0, "ymax": 15.5})
    C.glisser(nav, [C.vers_ecran(nav, 9.0, 13.8), C.vers_ecran(nav, 9.3, 13.6), C.vers_ecran(nav, 9.6, 13.5)])
    assert CM.ok_du_panneau(nav)
    s = CM.attendre_fichier(lambda: (lambda x: x if x and x["pose"]["x"] > 9.4 else None)(
        (CM.salle_du_fichier(dossier, "amphi") or {}).get("mire")))
    assert s and math.dist((s["pose"]["x"], s["pose"]["y"]), (9.6, 13.5)) <= 0.05
    # Échap : retour à « choisir »
    nav.js("document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true}))")
    assert CM.attendre_vrai(nav, "return window.carte3d.etat().outil === 'naviguer'")
    _sans_erreur(nav)


def test_sans_webgl_le_plan_2d_suffit(atelier_carte3d, firefox_sans_webgl):
    nav, dossier = firefox_sans_webgl, atelier_carte3d["dossier"]
    _ouvrir(nav, atelier_carte3d)
    assert CM.attendre_vrai(nav, "return !!document.querySelector('[data-role=carte3d-sans-webgl]')", delai=15)
    assert CM.choisir_point(nav, "b204")
    assert CM.commande(nav, "salles.mire")
    assert CM.attendre_vrai(nav, "return !!document.querySelector('[data-role=vue-plan] [data-mire=b204]')")
    bornes = _bornes(atelier_carte3d)
    assert CM.attendre_plan_stable(nav)
    # outil « mire » : un appui sur le sol y pose la mire (glissé : sa flèche, vers l'est)
    de = CM.pixel_plan(nav, bornes, 22.0, 14.0)
    a = CM.pixel_plan(nav, bornes, 22.6, 14.0)
    CM.glisser_fenetre(nav, de, a)
    time.sleep(0.4)
    assert CM.ok_du_panneau(nav)
    s = CM.attendre_fichier(lambda: (lambda x: x if x and x["pose"]["x"] > 21.5 else None)(
        (CM.salle_du_fichier(dossier, "b204") or {}).get("mire")))
    assert s and math.dist((s["pose"]["x"], s["pose"]["y"]), (22.0, 14.0)) <= 0.06 and abs(s["pose"]["theta"]) < 0.02
    # glisser le marqueur la déplace
    centre = CM.centre_element(nav, "[data-role=vue-plan] [data-mire=b204]")
    CM.glisser_fenetre(nav, centre, (centre[0] - 40, centre[1]))
    time.sleep(0.4)
    assert CM.ok_du_panneau(nav)
    s2 = CM.attendre_fichier(lambda: (lambda x: x if x and x["pose"]["x"] < 21.9 else None)(
        (CM.salle_du_fichier(dossier, "b204") or {}).get("mire")))
    assert s2 and s2["pose"]["y"] == pytest.approx(14.0, abs=0.06)
    _sans_erreur(nav)


# Contraste (WCAG) du texte d'un élément sur son propre fond, et son cadre
CONTRASTE = r"""
function rgb(t) { const m = /rgba?\(([^)]+)\)/.exec(t || ''); return m ? m[1].split(',').map(parseFloat) : null; }
function lum(c) { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
  return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); }
function contraste(e) { const s = getComputedStyle(e); const a = lum(rgb(s.color)); const b = lum(rgb(s.backgroundColor));
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05); }
const sonde = document.createElement('div');
sonde.className = 'carte3d-etiquette carte3d-mire';
sonde.textContent = 'n° 2';
document.body.appendChild(sonde);
const r = { plan: contraste(document.querySelector('[data-role=vue-plan] .mire-2d-numero')),
  badge: contraste(document.querySelector('[data-role=badge-mire]')), carte3d: contraste(sonde),
  taille: parseFloat(getComputedStyle(document.querySelector('[data-role=vue-plan] .mire-2d-numero')).fontSize) };
sonde.remove();
return r;
"""
# Une ligne d'état du bloc de la mire : son état, son cadre, son icône, son texte
CADRE = """
const e = document.querySelector(arguments[0]);
if (!e || e.hidden) return null;
const s = getComputedStyle(e);
return {etat: e.getAttribute('data-etat'), bords: [s.borderTopWidth, s.borderRightWidth, s.borderBottomWidth,
  s.borderLeftWidth], icone: !!e.querySelector('svg'), texte: e.textContent, couleur: s.borderTopColor};
"""
JETON = ("const x = document.createElement('span'); x.style.color = 'var(' + arguments[0] + ')';"
         "document.body.appendChild(x); const c = getComputedStyle(x).color; x.remove(); return c;")
OK_PANNEAU = "const b = document.querySelector('[data-role=panneau] [data-role=ok]'); return b ? !b.disabled : null;"


def test_corrections_apres_la_revue_bloc_plan_et_barre_d_etat(atelier_carte3d):
    """Les défauts de la revue de la vague 7 sur les mires, à 1366 × 768, sans WebGL (le plan 2D) :
    numéros lisibles en clair et en sombre ; contour vert de la mire dessiné et mire de l'accueil au-dessus de
    l'étiquette du point ; « Enregistrer » reste éteint après une valeur refusée, le refus est un cadre avec son icône ;
    la ligne « la caméra voit la mire » est un cadre avec son icône, dit la distance « de la caméra », et demande
    d'enregistrer dès que la mire affichée n'est plus celle du fichier ; la consigne de l'outil suit le montage et la
    barre d'état n'est pas coupée ; passer « au mur » dit où poser la feuille."""
    CM.lieu_avec_mires(atelier_carte3d["dossier"])
    nav, gecko = C.ouvrir_firefox({"webgl.disabled": True}, largeur=1366, hauteur=768)
    try:
        _ouvrir(nav, atelier_carte3d)
        assert CM.attendre_vrai(nav, "return !!document.querySelector('[data-role=vue-plan] [data-mire=accueil]')")
        assert CM.attendre_plan_stable(nav)
        # --- le plan 2D : le contour vert est dessiné ; la mire de l'accueil n'est pas sous l'étiquette du point
        plan = nav.js("""
          const m = document.querySelector('[data-role=vue-plan] [data-mire=accueil]');
          const c = m.querySelector('.mire-2d-carre');
          const r = c.getBoundingClientRect();
          const dessus = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
          const volet = m.closest('.leaflet-pane');
          const z = (sel) => { const e = document.querySelector(sel); return e ? Number(getComputedStyle(e).zIndex) : null; };
          return {ombre: getComputedStyle(c).boxShadow, dessus: !!dessus && m.contains(dessus),
                  volet: volet.className, z: Number(getComputedStyle(volet).zIndex),
                  etiquettes: z('.leaflet-tooltip-pane'), points: z('.leaflet-marker-pane')};""")
        assert plan["ombre"] != "none" and nav.js(JETON, "--succes") in plan["ombre"], plan
        assert plan["dessus"] and "leaflet-mires-pane" in plan["volet"], plan
        assert plan["z"] > plan["etiquettes"] >= plan["points"], plan
        # … et elle n'en cache pas le début : la mire de l'accueil est à sa droite, son nom s'écrit donc au-dessus de
        # lui (en entier dans le plan, même près du bord gauche) ; le nom de b204 (mire au nord du point) reste à
        # droite (recette de la vague 7)
        noms = nav.js("""
          const touche = (a, b) => !(a.right <= b.left || a.left >= b.right || a.bottom <= b.top || a.top >= b.bottom);
          const etiquette = (nom) => Array.from(
            document.querySelectorAll('[data-role=vue-plan] .leaflet-tooltip.etiquette'))
            .find((e) => e.textContent.indexOf(nom) >= 0);
          const mire = (id) => Array.from(document.querySelectorAll('[data-role=vue-plan] [data-mire=' + id + '] '
            + '.mire-2d-carre, [data-role=vue-plan] [data-mire=' + id + '] .mire-2d-numero'))
            .map((e) => e.getBoundingClientRect());
          const plan = document.querySelector('[data-role=vue-plan]').getBoundingClientRect();
          const a = etiquette('Accueil');
          const b = etiquette('Salle B204');
          const ra = a.getBoundingClientRect();
          return {accueil_dessus: a.classList.contains('leaflet-tooltip-top'),
                  accueil_cache: mire('accueil').some((r) => touche(ra, r)), accueil: a.textContent,
                  morceaux: mire('accueil').length,
                  accueil_entier: ra.left >= plan.left && ra.right <= plan.right && ra.top >= plan.top,
                  b204_droite: b.classList.contains('leaflet-tooltip-right'),
                  b204_cache: mire('b204').some((r) => touche(b.getBoundingClientRect(), r))};""")
        assert noms["accueil_dessus"] and not noms["accueil_cache"] and "principal" in noms["accueil"], noms
        assert noms["accueil_entier"] and noms["morceaux"] == 2, noms
        assert noms["b204_droite"] and not noms["b204_cache"], noms
        # --- une valeur refusée sur un document pas modifié : « Enregistrer » reste éteint ; le refus est encadré
        assert CM.choisir_point(nav, "infirmerie")
        assert nav.js(OK_PANNEAU) is False
        assert CM.champ_mire(nav, "mire-numero", "14")
        refus = CM.attendre_vrai(nav, CADRE, "[data-role=mire-refus]")
        assert refus and "réservés" in refus["texte"] and refus["icone"] and refus["bords"] == ["1px"] * 4, refus
        assert refus["couleur"] == nav.js(JETON, "--danger")
        assert nav.js(OK_PANNEAU) is False, "« Enregistrer » s'allume après une valeur refusée"
        # --- les numéros des mires : lisibles (4,5:1 au moins) en clair comme en sombre, 12 px au moins
        for theme in ("clair", "sombre"):
            if nav.js("return document.documentElement.getAttribute('data-theme')") != theme:
                nav.js("document.querySelector('[data-role=theme]').click()")
                assert CM.attendre_vrai(nav, "return document.documentElement.getAttribute('data-theme') === arguments[0]",
                                        theme)
            k = nav.js(CONTRASTE)
            assert min(k["plan"], k["badge"], k["carte3d"]) >= 4.5 and k["taille"] >= 12, (theme, k)
        nav.js("document.querySelector('[data-role=theme]').click()")
        # --- « la caméra voit la mire » : la version enregistrée, dans un cadre avec son icône, la distance « de la
        # caméra » ; au mur, sans mur… la mire de l'infirmerie est vue ou pas, mais toujours encadrée
        assert CM.choisir_point(nav, "b204")
        vue = CM.attendre_vrai(nav, CADRE, "[data-role=mire-vue]")
        assert vue and vue["etat"] == "oui" and vue["icone"] and vue["bords"] == ["1px"] * 4, vue
        assert "voit la mire depuis le point (à " in vue["texte"] and "m de la caméra)." in vue["texte"], vue
        assert "version enregistrée" not in vue["texte"]
        assert vue["couleur"] == nav.js(JETON, "--succes")
        # la mire change (pas encore enregistrée) : la ligne ne parle plus de l'ancienne place
        assert CM.champ_mire(nav, "mire-cote", "120")
        vue = CM.attendre_vrai(nav, "const e = document.querySelector('[data-role=mire-vue]');"
                                    "return e && e.getAttribute('data-etat') === 'inconnu' ? e.textContent : null;")
        assert vue == "Enregistrez pour savoir si la caméra de la tête voit la mire depuis le point.", vue
        assert nav.js(OK_PANNEAU) is True
        # --- l'outil « mire » : la consigne suit le montage, la barre d'état n'est pas coupée à 1366 px
        assert CM.commande(nav, "salles.mire")
        consigne = CM.attendre_vrai(nav, "const e = document.querySelector('[data-role=etat-outil]');"
                                         "return e && e.textContent.indexOf('Glissez la mire') >= 0 ? e.textContent : null;")
        assert consigne and "Clic au sol" in consigne and "mur" not in consigne, consigne
        barre = "const b = document.querySelector('[data-role=barre-etat]'); const o = document.querySelector(" \
                "'[data-role=etat-outil]'); return [b.scrollWidth <= b.clientWidth + 1, o.scrollWidth <= o.clientWidth + 1," \
                " document.documentElement.scrollWidth <= innerWidth + 1];"
        assert nav.js(barre) == [True, True, True]
        # passer « au mur » : la consigne de l'outil change, un message dit où poser la feuille
        assert CM.champ_mire(nav, "mire-montage", "mur")
        consigne = CM.attendre_vrai(nav, "const e = document.querySelector('[data-role=etat-outil]');"
                                         "return e && e.textContent.indexOf('contre un mur') >= 0 ? e.textContent : null;")
        assert consigne and "sa flèche sort du mur, le robot lui fait face" in consigne, consigne
        message = CM.attendre_vrai(nav, "const e = document.querySelector('[data-role=etat-message]');"
                                        "return e && e.textContent.indexOf('Mire au mur') >= 0 ? e.textContent : null;")
        assert message and "glissez-la contre un mur" in message, message
        assert nav.js(barre) == [True, True, True]
        assert CM.champ_mire(nav, "mire-montage", "sol")
        message = CM.attendre_vrai(nav, "const e = document.querySelector('[data-role=etat-message]');"
                                        "return e && e.textContent.indexOf('Mire au sol') >= 0 ? e.textContent : null;")
        assert message and "à plat" in message, message
        _sans_erreur(nav)
    finally:
        C.fermer_firefox(nav, gecko)


def test_le_ruban_et_la_barre_d_etat_tiennent_a_1366(atelier_carte3d):
    nav, gecko = C.ouvrir_firefox({"webgl.disabled": True}, largeur=1366, hauteur=768)
    try:
        _ouvrir(nav, atelier_carte3d)
        mesure = nav.js("""
          const page = document.documentElement;
          const r = document.querySelector('[data-role=ruban]') || document.querySelector('.ruban');
          const b = document.querySelector('[data-role=barre-etat]');
          const vis = (s) => { const e = document.querySelector(s); if (!e) return false;
            const q = e.getBoundingClientRect(); return q.width > 0 && q.left >= 0 && q.right <= innerWidth; };
          return {page: page.scrollWidth <= innerWidth + 1, ruban: !r || r.scrollWidth <= r.clientWidth + 1,
                  barre: !b || b.scrollWidth <= b.clientWidth + 1, mire: vis('[data-commande="salles.mire"]'),
                  imprimer: vis('[data-commande="salles.imprimer-mires"]'), largeur: innerWidth};""")
        assert mesure["largeur"] <= 1366 and all(mesure[k] for k in ("page", "ruban", "barre", "mire", "imprimer")), mesure
        assert CM.choisir_point(nav, "b204")
        assert CM.cliquer(nav, "[data-role=ajouter-mire]")
        # le panneau défile : le bloc de la mire tient dans sa largeur
        assert nav.js("const p = document.querySelector('[data-role=panneau-mire]'); return p.scrollWidth <= p.clientWidth + 1;")
        _sans_erreur(nav)
    finally:
        C.fermer_firefox(nav, gecko)
