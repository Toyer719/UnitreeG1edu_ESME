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
