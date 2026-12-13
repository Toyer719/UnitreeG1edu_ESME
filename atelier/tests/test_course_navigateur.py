"""La fenêtre « Réglages du robot » dans Firefox sans fenêtre (vague 7, sections 14.6 et 14.7 du plan) : agent Mode
course.

Un vrai serveur (g1-atelier, sans ROS) et une copie du demo :
- la commande du ruban (Réel › Naviguer › ⚙ Avancé › Réglages du robot, et Simulation) ouvre la fenêtre dans la page,
  remplie depuis le lieu (course acceptée par défaut, caméra de la tête, recalage), sans couvrir l'ARRÊT, à
  1366 × 768 et 1024 × 768, sans faire défiler la page ;
- décocher « Naviguer aussi en mode course » puis ✓ : lieu.yaml a robot.course faux (le reste ne change pas), le
  message le dit ; une valeur hors bornes est refusée dans la fenêtre (rien n'est écrit) ; le calcul de
  l'inclinaison par une mire à 1,00 m ; Échap, Annuler et ✗ ferment sans écrire ;
- les fonctions pures du module, exécutées dans le navigateur ; aucune fenêtre native, window.erreursAtelier vide.
Corrections après la revue de la vague 7 : le retour est un cadre de la couleur de l'état avec son icône, le champ
refusé est marqué (aria-invalid), montré et prend le curseur, le sous-titre dit le nom du lieu (pas son identifiant),
la fenêtre s'arrête au-dessus de la barre d'état, l'écart accepté va de 0,2 à 0,9 m.
"""
import math

import pytest
import yaml

from . import test_coque_communs as C
from .test_serveur_communs import faux_bin, journaux, lieux  # noqa: F401
from .test_serveur_demarrage import serveur  # noqa: F401
from .test_serveur_navigateur import GECKODRIVER, navigateur  # noqa: F401

pytestmark = pytest.mark.skipif(GECKODRIVER is None, reason="geckodriver absent")

FENETRE = "return !!document.querySelector('[data-role=reglages-robot][data-occupe=non]')"
FERMEE = "return !document.querySelector('[data-role=reglages-robot]')"
VALEUR = "return document.querySelector('[data-role=reglages-robot] [data-reglage=' + arguments[0] + ']').value"
MESURE = """
const f = document.querySelector('[data-role=reglages-robot]');
const a = document.querySelector('[data-role=arret]');
const r = f.getBoundingClientRect();
let couvre = false;
if (a && a.offsetParent !== null) {
  const ra = a.getBoundingClientRect();
  const e = document.elementFromPoint(ra.left + ra.width / 2, ra.top + ra.height / 2);
  couvre = !(e === a || a.contains(e));
  couvre = couvre || !(r.bottom <= ra.top || r.top >= ra.bottom || r.right <= ra.left || r.left >= ra.right);
}
const corps = f.querySelector('.reglages-robot-corps');
const barre = document.querySelector('[data-role=barre-etat]');
return {sur_barre_etat: !!barre && r.bottom > barre.getBoundingClientRect().top + 0.5,
        lieu: f.querySelector('[data-role=reglages-robot-lieu]').textContent,
        dedans: r.left >= 0 && r.top >= 0 && r.right <= window.innerWidth + 1 && r.bottom <= window.innerHeight + 1,
        couvre_arret: couvre, defile: document.documentElement.scrollHeight > window.innerHeight + 1
          || document.documentElement.scrollWidth > window.innerWidth + 1,
        corps_defile: corps.scrollHeight > corps.clientHeight + 1,
        enregistrer_visible: f.querySelector('[data-role=enregistrer-reglages]').getBoundingClientRect().bottom
          <= window.innerHeight};
"""
# Le retour de la fenêtre : son genre, son cadre (largeur et couleur du bord), son icône, la couleur attendue (jeton)
RETOUR = """
const r = document.querySelector('[data-role=reglages-robot-retour]');
const s = getComputedStyle(r);
const sonde = document.createElement('span');
sonde.style.color = 'var(' + arguments[0] + ')';
document.body.appendChild(sonde);
const attendue = getComputedStyle(sonde).color;
sonde.remove();
return {genre: r.getAttribute('data-genre'), bord: s.borderTopWidth, couleur: s.borderTopColor, attendue: attendue,
        cotes: [s.borderRightWidth, s.borderBottomWidth, s.borderLeftWidth], icone: !!r.querySelector(':scope > svg'),
        texte: r.textContent};
"""
# Un champ de la fenêtre : marqué refusé ? visible dans le corps qui défile ? a-t-il le curseur ?
CHAMP = """
const e = document.querySelector('[data-role=reglages-robot] [data-reglage=' + arguments[0] + ']');
const c = document.querySelector('.reglages-robot-corps').getBoundingClientRect();
const r = e.getBoundingClientRect();
return {invalide: e.getAttribute('aria-invalid'), visible: r.top >= c.top - 1 && r.bottom <= c.bottom + 1,
        curseur: document.activeElement === e, bord: getComputedStyle(e).borderTopColor};
"""


@pytest.fixture
def sans_ros(monkeypatch):
    monkeypatch.setenv("ATELIER_ROS", "0")
    monkeypatch.setenv("ATELIER_INTERFACE_ROBOT", "interface_absente_v7_course")


def lieu_yaml(lieux):  # noqa: F811
    return yaml.safe_load((lieux / "demo" / "lieu.yaml").read_text(encoding="utf-8"))


def test_fenetre_par_le_ruban_et_enregistrement(sans_ros, serveur, navigateur, lieux):  # noqa: F811
    _, base = serveur
    nav = navigateur
    avant = lieu_yaml(lieux)
    for largeur, hauteur in ((1366, 768), (1024, 768)):
        nav.taille(largeur, hauteur)
        C.ouvrir_espace(nav, base, "repetition")
        nav.commande("navigation.reglages-robot")
        nav.attendre(FENETRE, message="fenêtre des réglages du robot (ruban)")
        mesure = nav.js(MESURE)
        assert mesure["dedans"] and not mesure["couvre_arret"] and not mesure["defile"], (largeur, mesure)
        assert mesure["enregistrer_visible"], mesure
        # elle s'arrête au-dessus de la barre d'état (l'état du recalage, « Ce qui tourne »), et dit le nom du lieu
        assert not mesure["sur_barre_etat"], (largeur, mesure)
        assert mesure["lieu"] == "Lycée démo"
        assert nav.js("return document.querySelector('[data-role=reglage-course]').checked") is True
        assert nav.js(VALEUR, "camera-z") == "120" and nav.js(VALEUR, "camera-tangage") == "50"
        assert nav.js(VALEUR, "camera-champ") == "55" and nav.js(VALEUR, "camera-x") == "6"
        assert nav.js(VALEUR, "tolerance") == "6" and nav.js(VALEUR, "ecart-max") == "0,9"
        assert nav.js("return document.querySelector('[data-reglage=automatique]').checked") is True
        textes = nav.js("return document.querySelector('[data-role=reglages-robot]').textContent")
        assert "Naviguer aussi en mode course (choisi à la télécommande)" in textes
        assert "prochain lancement de la navigation" in textes and "mètre ruban" in textes
        assert "/pont" not in textes and "/camera" not in textes and "802" not in textes   # pas de jargon
        # Échap ferme sans écrire
        nav.js("document.activeElement.blur(); document.dispatchEvent(new KeyboardEvent('keydown', "
               "{key: 'Escape', bubbles: true}))")
        nav.attendre(FERMEE, message="fenêtre fermée par Échap")
    assert lieu_yaml(lieux) == avant
    # Annuler et ✗ ferment aussi sans écrire
    nav.commande("navigation.reglages-robot")
    nav.attendre(FENETRE, message="fenêtre")
    nav.clic("[data-role=reglage-course]")
    nav.clic("[data-role=annuler-reglages-robot]")
    nav.attendre(FERMEE, message="fermée par Annuler")
    nav.commande("navigation.reglages-robot")
    nav.attendre(FENETRE, message="fenêtre")
    nav.clic("[data-role=fermer-reglages-robot]")
    nav.attendre(FERMEE, message="fermée par ✗")
    assert lieu_yaml(lieux) == avant
    # une valeur hors bornes : refusée dans la fenêtre, rien d'écrit
    nav.commande("navigation.reglages-robot")
    nav.attendre(FENETRE, message="fenêtre")
    nav.js("const e = document.querySelector('[data-reglage=camera-z]'); e.value = '500';")
    nav.clic("[data-role=enregistrer-reglages]")
    nav.attendre("const r = document.querySelector('[data-role=reglages-robot-retour]');"
                 "return r && !r.hidden && r.getAttribute('data-genre') === 'erreur'", message="refus dans la fenêtre")
    retour = nav.js("return document.querySelector('[data-role=reglages-robot-retour]').textContent")
    assert "Hauteur de la caméra" in retour and "de 30 à 200 cm" in retour, retour
    assert "corrigez cette valeur" in retour
    assert lieu_yaml(lieux) == avant
    # le refus : un cadre complet de la couleur de l'erreur avec son icône ; le champ fautif est marqué, visible, et
    # a le curseur ; les autres champs ne sont pas marqués
    cadre = nav.js(RETOUR, "--danger")
    assert cadre["genre"] == "erreur" and cadre["icone"], cadre
    assert cadre["bord"] == "1px" and cadre["cotes"] == ["1px", "1px", "1px"] and cadre["couleur"] == cadre["attendue"]
    champ = nav.js(CHAMP, "camera-z")
    assert champ["invalide"] == "true" and champ["visible"] and champ["curseur"], champ
    assert champ["bord"] == cadre["attendue"]
    assert nav.js(CHAMP, "tolerance")["invalide"] is None
    # à 1024 × 768, un champ du bas refusé : la fenêtre défile jusqu'à lui (le retour ne le cache pas)
    nav.js("const e = document.querySelector('[data-reglage=camera-z]'); e.value = '120';"
           "const t = document.querySelector('[data-reglage=ecart-max]'); t.value = '1,5';"
           "document.querySelector('.reglages-robot-corps').scrollTop = 0;")
    nav.clic("[data-role=enregistrer-reglages]")
    nav.attendre("return document.querySelector('[data-reglage=ecart-max]').getAttribute('aria-invalid') === 'true'",
                 message="écart accepté refusé")
    champ = nav.js(CHAMP, "ecart-max")
    assert champ["visible"] and champ["curseur"], champ
    assert nav.js(CHAMP, "camera-z")["invalide"] is None
    retour = nav.js("return document.querySelector('[data-role=reglages-robot-retour]').textContent")
    assert "Écart accepté : de 0,2 à 0,9 m, pas 1,5" in retour, retour
    # une frappe dans le champ retire sa marque
    nav.js("const t = document.querySelector('[data-reglage=ecart-max]'); t.value = '0,9';"
           "t.dispatchEvent(new Event('input', {bubbles: true}));")
    assert nav.js(CHAMP, "ecart-max")["invalide"] is None
    assert lieu_yaml(lieux) == avant
    # l'inclinaison d'après une mire à 1,00 m : hauteur 115 cm → atan(1,15) = 49,0°
    nav.js("const e = document.querySelector('[data-reglage=camera-z]'); e.value = '115';")
    nav.clic("[data-role=calculer-inclinaison]")
    assert nav.js(VALEUR, "camera-tangage") == "49"
    # la course refusée, et la nouvelle hauteur : ✓ Enregistrer
    nav.clic("[data-role=reglage-course]")
    nav.clic("[data-role=enregistrer-reglages]")
    nav.attendre("const r = document.querySelector('[data-role=reglages-robot-retour]');"
                 "return r && !r.hidden && r.getAttribute('data-genre') === 'succes'", message="enregistré")
    retour = nav.js("return document.querySelector('[data-role=reglages-robot-retour]').textContent")
    assert "La course sera refusée" in retour and "prochain lancement" in retour, retour
    cadre = nav.js(RETOUR, "--succes")                      # la réussite : cadre de la couleur du succès, icône
    assert cadre["genre"] == "succes" and cadre["icone"] and cadre["bord"] == "1px", cadre
    assert cadre["couleur"] == cadre["attendue"]
    assert nav.js(CHAMP, "camera-z")["invalide"] is None
    ecrit = lieu_yaml(lieux)
    assert ecrit["robot"]["course"] is False
    position = ecrit["robot"]["camera_tete"]["position"]
    assert position["z"] == 1.15 and abs(position["tangage"] - math.radians(49.0)) < 1e-3
    assert ecrit["recalage"] == {"automatique": True, "tolerance_m": 0.06, "ecart_max_m": 0.9}
    assert {k: v for k, v in ecrit.items() if k not in ("robot", "recalage")} == avant
    assert nav.js("return document.querySelector('[data-role=reglage-course]').checked") is False
    # rouverte, elle relit le lieu ; en Simulation, la même commande
    nav.clic("[data-role=fermer-reglages-robot]")
    C.ouvrir_espace(nav, base, "simu")
    nav.commande("simulation.reglages-robot")
    nav.attendre(FENETRE, message="fenêtre en Simulation")
    assert nav.js("return document.querySelector('[data-role=reglage-course]').checked") is False
    assert nav.js(VALEUR, "camera-z") == "115"
    assert C.fenetres_natives(nav) == [] and nav.js("return window.erreursAtelier") == []


def test_fonctions_pures_du_module(sans_ros, serveur, navigateur):  # noqa: F811
    _, base = serveur
    navigateur.ouvrir(base + "/")
    from atelier.lieu import recalage as R
    reglages = {"robot": R.reglages_robot(), "recalage": R.reglages_recalage()}
    r = navigateur.js_async("""
        const [reglages] = arguments;
        const fin = arguments[arguments.length - 1];
        import('/js/coque/reglages_robot.js').then((M) => {
          const v = M.valeursFenetre(reglages);
          const faux = Object.assign({}, v, {cameraZ: 10, tolerance: NaN, ecartMax: 3});
          const refus = Object.assign({}, v, {course: false, cameraZ: 115, cameraTangage: 49});
          fin({
            valeurs: v, corps: M.corpsReglages(refus, reglages), erreurs: M.verifierValeurs(faux),
            aucune: M.verifierValeurs(v), fautifs: M.problemesValeurs(faux).map((p) => p.cle),
            aucun: M.problemesValeurs(v), bornes: M.BORNES, icones: M.ICONES_RETOUR,
            limite: M.verifierValeurs(Object.assign({}, v, {ecartMax: 0.95})),
            nombres: [M.nombreDepuisTexte('1,5'), M.nombreDepuisTexte(' 12 '), M.nombreDepuisTexte('abc'),
                      M.nombreDepuisTexte(''), M.nombreDepuisTexte('-0.25'), M.nombreDepuisTexte(3)],
            inclinaisons: [M.inclinaisonDepuisMire(120), M.inclinaisonDepuisMire('100', 100),
                           M.inclinaisonDepuisMire(''), M.inclinaisonDepuisMire(-5)],
            phrases: [M.phraseModeRobot(null),
                      M.phraseModeRobot({navigation: 'repetition', mode_robot: null}),
                      M.phraseModeRobot({mode_robot: {fsm: 802, nom: 'course', course: true, en_marche: true},
                                         course_acceptee: true}),
                      M.phraseModeRobot({mode_robot: {fsm: 802, nom: 'course', course: true, en_marche: false},
                                         course_acceptee: false}),
                      M.phraseModeRobot({mode_robot: {fsm: 501, nom: 'marche', course: false, en_marche: true},
                                         a_relancer: true}),
                      M.phraseModeRobot({mode_robot: {fsm: 3, nom: 'assis', course: false, en_marche: false}})],
            direct: [M.maintenantDepuisDirect({mode: 'repetition', pont: {perime: false, mode_robot: {fsm: 802,
                       nom: 'course', en_marche: true, modes_marche: [500, 501, 801, 802]}}}, [500, 501, 801]),
                     M.maintenantDepuisDirect({pont: {perime: true, mode_robot: {fsm: 501}}}, [500, 501, 801, 802]),
                     M.maintenantDepuisDirect(null, null)],
            executer: M.executer('autre', null, {}),
          });
        }).catch((e) => fin({erreur: String(e)}));""", reglages)
    assert "erreur" not in r, r
    assert r["valeurs"] == {"course": True, "cameraZ": 120, "cameraTangage": 50, "cameraX": 6, "cameraChamp": 55,
                            "automatique": True, "tolerance": 6, "ecartMax": 0.9}
    corps = r["corps"]
    assert corps["robot"]["course"] is False
    camera = corps["robot"]["camera_tete"]
    assert camera["position"]["z"] == 1.15 and camera["position"]["tangage"] == round(math.radians(49), 4)
    assert camera["position"]["y"] == 0 and camera["largeur"] == 640 and camera["hauteur"] == 480
    assert corps["recalage"] == {"automatique": True, "tolerance_m": 0.06, "ecart_max_m": 0.9}
    assert r["aucune"] == [] and r["aucun"] == []
    # les champs fautifs, dans l'ordre de la fenêtre ; l'écart accepté s'arrête au plafond du contrat (0,9 m)
    assert r["fautifs"] == ["cameraZ", "tolerance", "ecartMax"]
    assert r["bornes"]["ecartMax"] == [0.2, R.ECART_MAX_PLAFOND_M]
    assert r["limite"] == ["Écart accepté : de 0,2 à 0,9 m, pas 0,95."]
    assert r["icones"] == {"succes": "coche", "erreur": "alerte", "info": "info"}
    assert any("Hauteur de la caméra : de 30 à 200 cm, pas 10" in e for e in r["erreurs"])
    assert any("Précision visée : un nombre est attendu" in e for e in r["erreurs"])
    assert any("Écart accepté : de 0,2 à 0,9 m, pas 3" in e for e in r["erreurs"])
    assert r["nombres"][:2] == [1.5, 12] and r["nombres"][2] is None and r["nombres"][3] is None
    assert r["nombres"][4:] == [-0.25, 3]
    assert r["inclinaisons"] == [50.2, 45, None, None]
    p = r["phrases"]
    assert "ne tourne pas" in p[0] and "pas encore lu" in p[1]
    assert p[2] == "En ce moment, le robot est en mode course."
    assert "refuse la course" in p[3] and "en marche normale" in p[4] and "relancez-la" in p[4]
    assert "pas en mode marche (assis)" in p[5]
    assert r["direct"][0] == {"navigation": "repetition", "course_acceptee": True, "a_relancer": True,
                              "modes_pont": [500, 501, 801, 802],
                              "mode_robot": {"fsm": 802, "nom": "course", "course": True, "en_marche": True}}
    assert r["direct"][1]["mode_robot"] is None and r["direct"][1]["a_relancer"] is False
    assert r["direct"][2] == {"navigation": None, "mode_robot": None, "modes_pont": None, "course_acceptee": None,
                              "a_relancer": False}
    assert r["executer"] is None
