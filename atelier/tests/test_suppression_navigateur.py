"""Supprimer un lieu depuis l'accueil, dans Firefox sans fenêtre : clic droit sur le lieu → menu contextuel →
« Supprimer… » → fenêtre de confirmation dans la page (« Annuler » par défaut) → le lieu quitte la liste, son dossier
est dans la corbeille de l'Atelier, et l'accueil dit où. Le menu : rôles ARIA, Échap, clic ailleurs, clavier
(Maj+F10, flèches, Entrée), jamais hors de la fenêtre. Le refus du serveur (lieu des tests) est affiché tel quel.

Les clics droits et les touches sont de vraies actions WebDriver (pas des événements fabriqués dans la page).
Serveur : bin/g1-atelier sans ROS 2, sur un $ATELIER_LIEUX temporaire. Sauté sans geckodriver ou Firefox.
Variable CAPTURES_SUPPRESSION=dossier : captures d'écran du parcours (pour les regarder).
"""
import json
import os
from pathlib import Path

from atelier import lieu as L

from . import test_coque_communs as C
from .test_serveur_communs import faux_bin, journaux, lieux  # noqa: F401
from .test_serveur_demarrage import serveur  # noqa: F401
from .test_serveur_navigateur import navigateur, pytestmark, sans_ros  # noqa: F401

# Touches de WebDriver (caractères de la zone privée d'Unicode, écrits par leur code pour rester lisibles)
MAJ, F10, ECHAP, ENTREE, TAB, BAS, HAUT = "\ue008", "\ue03a", "\ue00c", "\ue007", "\ue004", "\ue015", "\ue013"

MENU = "[data-role=menu-contextuel]"
SUPPRIMER = MENU + " [data-choix=supprimer-lieu]"
CONFIRMATION = "[data-role=confirmation]"
MENU_OUVERT = f"return !!document.querySelector('{MENU}')"
MENU_FERME = f"return !document.querySelector('{MENU}')"
FOCUS = "const a = document.activeElement; return a ? (a.getAttribute('data-lieu') || a.getAttribute('data-choix') " \
        "|| a.getAttribute('data-role') || a.tagName) : null;"
DANS_LA_FENETRE = f"""const r = document.querySelector('{MENU}').getBoundingClientRect();
return r.width > 20 && r.height > 20 && r.left >= 0 && r.top >= 0 && r.right <= window.innerWidth
  && r.bottom <= window.innerHeight;"""
MESSAGE = "const m = document.querySelector('[data-role=accueil-message]'); return [m.getAttribute('data-genre'), m.textContent];"


def _actions(nav, *sources):
    nav._requete("POST", f"/session/{nav.session}/actions", {"actions": list(sources)})
    nav._requete("DELETE", f"/session/{nav.session}/actions")


def _centre(nav, selecteur):
    return nav.js("const r = document.querySelector(arguments[0]).getBoundingClientRect();"
                  "return [Math.round(r.left + r.width / 2), Math.round(r.top + r.height / 2)];", selecteur)


def clic_souris(nav, selecteur, bouton=0):
    """Un vrai clic de souris au centre de l'élément (bouton 2 : clic droit)."""
    x, y = _centre(nav, selecteur)
    _actions(nav, {"type": "pointer", "id": "souris", "parameters": {"pointerType": "mouse"}, "actions": [
        {"type": "pointerMove", "duration": 0, "x": x, "y": y, "origin": "viewport"},
        {"type": "pointerDown", "button": bouton}, {"type": "pointerUp", "button": bouton}]})


def touches(nav, *suite):
    """De vraies touches, envoyées à l'élément qui a le focus. Une liste : touches tenues ensemble (Maj+F10)."""
    actions = []
    for t in suite:
        tenues = list(t) if isinstance(t, (list, tuple)) else [t]
        actions += [{"type": "keyDown", "value": k} for k in tenues]
        actions += [{"type": "keyUp", "value": k} for k in reversed(tenues)]
    _actions(nav, {"type": "key", "id": "clavier", "actions": actions})


def _capture(nav, nom):
    dossier = os.environ.get("CAPTURES_SUPPRESSION")
    if dossier:
        nav.capture(Path(dossier) / f"{nom}.png")


def _accueil(nav, base, *ids):
    """Ouvre l'accueil et attend ces lieux dans la liste (les espions sont posés : fetch notés, pas de boîte native)."""
    C.charger(nav, base + "/", f"return {json.dumps(list(ids))}.every((i) => document.querySelector("
                               "'[data-role=liste-lieux] [data-lieu=\"' + i + '\"]'))",
              "les lieux dans la liste de l'accueil")


def _lieux_affiches(nav):
    return nav.js("return Array.from(document.querySelectorAll('[data-role=liste-lieux] [data-lieu]'))"
                  ".map((b) => b.getAttribute('data-lieu'))")


def test_clic_droit_supprimer_confirmer(sans_ros, serveur, navigateur, lieux):
    _, base = serveur
    nav = navigateur
    nav.taille(1366, 768)
    L.creer_lieu("vieux_lieu", "Vieux lieu")
    (lieux / "vieux_lieu" / "scans").mkdir()
    (lieux / "vieux_lieu" / "scans" / "nuage.pcd").write_bytes(b"\x00points\xff")
    _accueil(nav, base, "demo", "vieux_lieu")
    ligne = "[data-lieu=vieux_lieu]"

    # clic droit : le menu, à la souris, dans la fenêtre ; le lieu visé est marqué, la sélection ne change pas
    choisi = "return document.querySelector('[data-lieu][aria-selected=true]').getAttribute('data-lieu')"
    assert nav.js(choisi) == "demo"
    clic_souris(nav, ligne, bouton=2)
    nav.attendre(MENU_OUVERT, message="menu contextuel après le clic droit")
    _capture(nav, "1_menu")
    assert nav.js(f"const m = document.querySelector('{MENU}'); const c = m.querySelectorAll('[role=menuitem]');"
                  "return [m.getAttribute('role'), m.getAttribute('aria-label'), c.length, c[0].textContent, "
                  "c[0].tagName, c[0].getAttribute('data-choix')];") \
        == ["menu", "Lieu vieux_lieu", 1, "Supprimer…", "BUTTON", "supprimer-lieu"]
    assert nav.js(DANS_LA_FENETRE)
    assert nav.js(f"return document.querySelector('{ligne}').classList.contains('menu-contextuel-cible')")
    assert nav.js(choisi) == "demo"
    # l'action qui supprime est écrite avec le rouge du thème (jeton --danger-texte), pas une couleur à elle
    assert nav.js(f"""const t = document.createElement('span'); t.style.color = 'var(--danger-texte)';
        document.body.appendChild(t); const attendu = getComputedStyle(t).color; t.remove();
        return getComputedStyle(document.querySelector('{SUPPRIMER}')).color === attendu;""")

    # Échap ferme le menu, sans rien supprimer ni envoyer d'ARRÊT (rien ne tourne) ; le focus revient au lieu
    touches(nav, ECHAP)
    nav.attendre(MENU_FERME, message="menu fermé par Échap")
    assert nav.js(FOCUS) == "vieux_lieu"
    assert not nav.js(f"return document.querySelector('{ligne}').classList.contains('menu-contextuel-cible')")
    assert not nav.js(f"return !!document.querySelector('{CONFIRMATION}')")
    assert C.requetes(nav, "POST", "/api/arret") == [] and C.requetes(nav, "DELETE") == []

    # un clic ailleurs le ferme aussi
    clic_souris(nav, ligne, bouton=2)
    nav.attendre(MENU_OUVERT, message="menu rouvert")
    clic_souris(nav, ".accueil-titre")
    nav.attendre(MENU_FERME, message="menu fermé par un clic ailleurs")

    # « Supprimer… » : la confirmation nomme le lieu et dit où va le dossier ; « Annuler » a le focus
    clic_souris(nav, ligne, bouton=2)
    nav.attendre(MENU_OUVERT, message="menu rouvert")
    clic_souris(nav, SUPPRIMER)
    nav.attendre(f"return !!document.querySelector('{CONFIRMATION}')", message="fenêtre de confirmation")
    _capture(nav, "2_confirmation")
    assert nav.js(MENU_FERME)
    texte = nav.js(f"return document.querySelector('{CONFIRMATION}').textContent")
    assert "Supprimer le lieu « Vieux lieu » (vieux_lieu) ?" in texte
    assert "corbeille de l'Atelier" in texte and str(lieux / ".corbeille") in texte and "Rien n'est effacé" in texte
    assert "remettre ce dossier à sa place" in texte and str(lieux / "vieux_lieu") in texte
    assert nav.js(f"const c = document.querySelector('{CONFIRMATION}'); return ["
                  "c.querySelector('[data-role=renoncer]').textContent, c.querySelector('[data-role=confirmer]').textContent, "
                  "c.querySelector('[data-role=confirmer]').classList.contains('bouton-danger-plein')];") \
        == ["Annuler", "Supprimer", True]
    assert nav.js(FOCUS) == "renoncer"
    touches(nav, ENTREE)                                 # Entrée sur le bouton par défaut : on renonce
    nav.attendre(f"return !document.querySelector('{CONFIRMATION}')", message="confirmation fermée")
    assert _lieux_affiches(nav) == ["demo", "vieux_lieu"] and (lieux / "vieux_lieu" / "lieu.yaml").is_file()
    assert C.requetes(nav, "DELETE") == []

    # cette fois on confirme : le lieu quitte la liste, l'accueil dit où il est rangé
    clic_souris(nav, ligne, bouton=2)
    nav.attendre(MENU_OUVERT, message="menu rouvert")
    clic_souris(nav, SUPPRIMER)
    nav.attendre(f"return !!document.querySelector('{CONFIRMATION}')", message="fenêtre de confirmation")
    clic_souris(nav, CONFIRMATION + " [data-role=confirmer]")
    nav.attendre(f"return !document.querySelector('{ligne}')", message="le lieu quitte la liste")
    genre, message = nav.attendre("const r = (() => {" + MESSAGE + "})(); return r[0] === 'succes' ? r : null;",
                                  message="message de réussite")
    _capture(nav, "3_supprime")
    ranges = list((lieux / ".corbeille").iterdir())
    assert len(ranges) == 1 and ranges[0].name.startswith("vieux_lieu_")
    assert message == f"Lieu « Vieux lieu » supprimé : son dossier est rangé dans {ranges[0]} (rien n'est effacé)."
    assert not (lieux / "vieux_lieu").exists()
    assert (ranges[0] / "lieu.yaml").is_file() and (ranges[0] / "scans" / "nuage.pcd").read_bytes() == b"\x00points\xff"
    assert _lieux_affiches(nav) == ["demo"]
    assert [r["url"] for r in C.requetes(nav, "DELETE")] == ["/api/lieux/vieux_lieu"]
    assert C.fenetres_natives(nav) == []
    assert nav.js("return window.erreursAtelier") == []


def test_au_clavier_et_refus_du_serveur(sans_ros, serveur, navigateur, lieux):
    _, base = serveur
    nav = navigateur
    nav.taille(1366, 768)
    L.creer_lieu("au_clavier", "Lieu du clavier")
    _accueil(nav, base, "demo", "au_clavier")

    # Maj+F10 sur le lieu qui a le focus : le menu s'ouvre sous lui, son premier choix a le focus
    nav.js("document.querySelector('[data-lieu=au_clavier]').focus()")
    touches(nav, [MAJ, F10])
    nav.attendre(MENU_OUVERT, message="menu contextuel après Maj+F10")
    assert nav.js(FOCUS) == "supprimer-lieu" and nav.js(DANS_LA_FENETRE)
    assert nav.js(f"""const m = document.querySelector('{MENU}').getBoundingClientRect();
        const l = document.querySelector('[data-lieu=au_clavier]').getBoundingClientRect();
        return m.left >= l.left && m.left <= l.right && Math.abs(m.top - l.bottom) <= 2;""")
    touches(nav, BAS, HAUT)                              # un seul choix : les flèches y restent, le mode ne change pas
    assert nav.js(FOCUS) == "supprimer-lieu"
    touches(nav, ECHAP)
    nav.attendre(MENU_FERME, message="menu fermé par Échap")
    assert nav.js(FOCUS) == "au_clavier"

    # Maj+F10, Entrée : la confirmation ; Tab puis Entrée : « Supprimer »
    touches(nav, [MAJ, F10])
    nav.attendre(MENU_OUVERT, message="menu rouvert")
    touches(nav, ENTREE)
    nav.attendre(f"return !!document.querySelector('{CONFIRMATION}')", message="fenêtre de confirmation")
    assert nav.js(FOCUS) == "renoncer"
    touches(nav, TAB)
    assert nav.js(FOCUS) == "confirmer"
    touches(nav, ENTREE)
    nav.attendre("return !document.querySelector('[data-lieu=au_clavier]')", message="le lieu quitte la liste")
    assert not (lieux / "au_clavier").exists() and len(list((lieux / ".corbeille").iterdir())) == 1
    assert nav.js("return !!document.querySelector('[data-role=accueil]')")          # Entrée n'a pas ouvert de lieu

    # le lieu des tests : le serveur refuse, sa phrase est affichée telle quelle, le lieu reste
    nav.attendre("return (() => {" + FOCUS + "})() === 'demo'", message="le focus va au lieu choisi")
    touches(nav, [MAJ, F10])
    nav.attendre(MENU_OUVERT, message="menu du demo")
    touches(nav, ENTREE)
    nav.attendre(f"return !!document.querySelector('{CONFIRMATION}')", message="fenêtre de confirmation")
    clic_souris(nav, CONFIRMATION + " [data-role=confirmer]")
    genre, message = nav.attendre("const r = (() => {" + MESSAGE + "})(); return r[0] === 'erreur' ? r : null;",
                                  message="refus affiché")
    assert message == "Le lieu « demo » sert aux tests de l'Atelier : il ne peut pas être supprimé."
    assert _lieux_affiches(nav) == ["demo"] and (lieux / "demo" / "lieu.yaml").is_file()
    assert C.fenetres_natives(nav) == []
    assert nav.js("return window.erreursAtelier") == []


def test_le_menu_ne_sort_jamais_de_la_fenetre(sans_ros, serveur, navigateur, lieux):
    _, base = serveur
    nav = navigateur
    nav.taille(1366, 768)
    _accueil(nav, base, "demo")
    # le calcul seul : à droite et en bas, le menu s'ouvre de l'autre côté du point ; trop grand, il part du coin
    places = nav.js_async("""const fini = arguments[arguments.length - 1];
        import('/js/coque/menu_contextuel.js').then((M) => fini([
          M.placerMenu(100, 100, 200, 60, 1366, 768), M.placerMenu(1300, 100, 200, 60, 1366, 768),
          M.placerMenu(100, 750, 200, 60, 1366, 768), M.placerMenu(1360, 760, 200, 60, 1366, 768),
          M.placerMenu(100, 750, 200, 60, 1366, 768, 8, 700), M.placerMenu(10, 10, 500, 900, 400, 300),
        ].map((p) => [p.gauche, p.haut])));""")
    assert places == [[100, 100], [1100, 100], [100, 690], [1158, 700], [100, 640], [8, 8]]
    # en vrai, dans chaque coin de la fenêtre, avec plusieurs choix et un séparateur ; un seul menu à la fois
    # (un seul script : le module chargé par un script du test n'est pas celui de la page, il a son propre état)
    coins = [[2, 2], [1364, 2], [2, 766], [1364, 766], [683, 384]]
    vus = nav.js_async("""const [coins, fini] = arguments;
        import('/js/coque/menu_contextuel.js').then((M) => fini(coins.map((c) => {
          M.ouvrirMenuContextuel([{ id: 'ouvrir', libelle: 'Ouvrir' }, { separateur: true },
            { id: 'renommer', libelle: 'Renommer…', desactive: true },
            { id: 'supprimer', libelle: 'Supprimer…', danger: true }, { separateur: true }], { x: c[0], y: c[1] });
          const menus = document.querySelectorAll('[data-role=menu-contextuel]');
          const r = menus[0].getBoundingClientRect();
          return [menus.length, menus[0].querySelectorAll('[role=menuitem]').length,
            menus[0].querySelectorAll('[role=separator]').length, M.menuContextuelOuvert(),
            r.width > 20 && r.height > 20 && r.left >= 0 && r.top >= 0 && r.right <= window.innerWidth
              && r.bottom <= window.innerHeight];
        })));""", coins)
    assert vus == [[1, 3, 1, True, True]] * len(coins), vus
    assert nav.js(DANS_LA_FENETRE)
    # les flèches sautent le choix grisé et tournent en boucle
    touches(nav, BAS)
    assert nav.js(FOCUS) == "ouvrir"
    touches(nav, BAS)
    assert nav.js(FOCUS) == "supprimer"
    touches(nav, BAS)
    assert nav.js(FOCUS) == "ouvrir"
    touches(nav, HAUT)
    assert nav.js(FOCUS) == "supprimer"
    touches(nav, ECHAP)
    nav.attendre(MENU_FERME, message="menu fermé par Échap")
    assert nav.js("return window.erreursAtelier") == []
