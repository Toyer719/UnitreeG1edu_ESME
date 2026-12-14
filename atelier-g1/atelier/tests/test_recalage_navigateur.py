"""Le recalage dans l'Atelier, dans Firefox sans fenêtre (vague 7, sections 14.4 et 14.7 du plan) : agent Recalage.

Un vrai serveur (g1-atelier avec son pont ROS 2, dans le domaine du test) et un nœud du test qui joue le nœud
recalage : il publie /recalage/etat (2 fois par seconde, comme le vrai) et note les /recalage/demande.

- le petit état de la barre d'état : caché tant que rien n'est publié, puis « Recalé à 4 cm (Salle B204) »,
  « Recalage en cours… », le problème en clair (« Mire pas vue : on continue sans recalage »), caché de nouveau
  quand le nœud se tait ;
- la fenêtre du recalage (clic sur le petit état, ou Naviguer › Recaler maintenant) : l'état, le détail, le dernier
  recalage, « Recaler maintenant » (une demande conforme, source atelier ; le point choisi), « Annuler » permis
  seulement pendant un recalage ; Échap la ferme ; elle tient dans la page à 1366 × 768 sans couvrir l'ARRÊT ;
  aucun nom de sujet ROS à l'écran ; aucune fenêtre native, window.erreursAtelier vide ;
- les fonctions pures (resumeRecalage, phraseDernier, genreRecalage, raisonSansRecaler) dans le navigateur.

Corrections après la revue de la vague 7 : un recalage qui ne se fait pas est orange, jamais rouge, et dit « on
continue sans recalage » (décision D3) ; une seule forme « … (le point) », sans point médian ; « (ARRÊT) » n'est plus
écrit pour « Annuler » ; la fenêtre se pose sur la vue, sans couvrir le panneau ni ses « Y aller » ; la réponse d'un
vieux clic s'efface quand l'état change ; « Recaler maintenant » est grisé avec sa raison tant que rien n'est lancé
(« la simulation », « la répétition ») ; Échap pendant un recalage fait ARRÊT et laisse la fenêtre ouverte.
"""
import json
import os
import threading
import time

import pytest

from atelier.lieu import recalage as R
from atelier.lieu import valider_message

from . import test_coque_communs as C
from .test_serveur_communs import faux_bin, journaux, lieux  # noqa: F401
from .test_serveur_demarrage import serveur  # noqa: F401
from .test_serveur_navigateur import GECKODRIVER, navigateur  # noqa: F401

os.environ.setdefault("ROS_DOMAIN_ID", "162")
rclpy = pytest.importorskip("rclpy", reason="ROS 2 n'est pas chargé : source ~/robot-g1/setup/env.sh")
pytestmark = pytest.mark.skipif(GECKODRIVER is None, reason="geckodriver absent")

PETIT = "[data-role=zone-recalage] [data-role=recalage-etat]"
VISIBLE = f"const b = document.querySelector('{PETIT}'); return !!b && !b.hidden && b.offsetParent !== null"
CACHE = f"const b = document.querySelector('{PETIT}'); return !b || b.hidden || b.offsetParent === null"
TEXTE = f"const b = document.querySelector('{PETIT}'); return b ? [b.getAttribute('data-etat'), b.textContent] : null"
FENETRE = "return !!document.querySelector('[data-role=recalage]')"
MESURE = """
const f = document.querySelector('[data-role=recalage]');
const a = document.querySelector('[data-role=arret]');
const r = f.getBoundingClientRect();
let couvre = false;
if (a && a.offsetParent !== null) {
  const ra = a.getBoundingClientRect();
  couvre = !(r.bottom <= ra.top || r.top >= ra.bottom || r.right <= ra.left || r.left >= ra.right);
}
const touche = (x) => {
  if (!x || x.offsetParent === null) return false;
  const q = x.getBoundingClientRect();
  return !(r.bottom <= q.top || r.top >= q.bottom || r.right <= q.left || r.left >= q.right);
};
const vue = document.querySelector('main.vue').getBoundingClientRect();
const barre = document.querySelector('.barre-etat, [data-role=barre-etat]');
return {dedans: r.left >= 0 && r.top >= 0 && r.right <= window.innerWidth + 1 && r.bottom <= window.innerHeight + 1,
        couvre_arret: couvre, defile: document.documentElement.scrollHeight > window.innerHeight + 1
          || document.documentElement.scrollWidth > window.innerWidth + 1,
        sur_la_vue: r.left >= vue.left - 1 && r.right <= vue.right + 1 && r.top >= vue.top - 1
          && r.bottom <= vue.bottom + 1,
        couvre_panneau: touche(document.querySelector('[data-role=panneau-corps]')),
        couvre_arbre: touche(document.querySelector('[data-role=arbre]')),
        couvre_barre_vue: touche(document.querySelector('.barre-vue')),
        couvre_barre_etat: touche(barre)};
"""
COULEURS = f"""
const b = document.querySelector('{PETIT}');
const sonde = document.createElement('span');
document.body.appendChild(sonde);
const jeton = (nom) => {{ sonde.style.color = 'var(' + nom + ')'; return getComputedStyle(sonde).color; }};
const d = {{orange: jeton('--avertissement'), rouge: jeton('--danger'), rouge_texte: jeton('--danger-texte'),
  vert: jeton('--succes')}};
sonde.remove();
d.bord = getComputedStyle(b).borderTopColor;
d.texte = getComputedStyle(b.querySelector('.recalage-etat-texte')).color;
d.pastille = getComputedStyle(b.querySelector('.recalage-pastille')).backgroundColor;
const f = document.querySelector('[data-role=recalage]');
if (f) {{
  d.fenetre_pastille = getComputedStyle(f.querySelector('.recalage-pastille')).backgroundColor;
  d.fenetre_cadre = getComputedStyle(f.querySelector('.recalage-bandeau')).borderTopColor;
  d.genre = f.getAttribute('data-genre');
}}
return d;
"""
PURES = """
const [fini] = arguments;
import('/js/coque/recalage.js').then((m) => {
  const e = {version: 1, etat: 'fini', nom: 'Salle B204', salle: 'b204', precision: {m: 0.04, deg: 1.8}};
  fini({
    fini: m.resumeRecalage(e), vide: m.resumeRecalage(null),
    cours: m.resumeRecalage(Object.assign({}, e, {etat: 'placement'})),
    absente: m.resumeRecalage(Object.assign({}, e, {etat: 'echec', probleme: 'mire_absente', precision: null})),
    arret: m.resumeRecalage(Object.assign({}, e, {etat: 'annule', probleme: 'arret'})),
    demande: m.resumeRecalage(Object.assign({}, e, {etat: 'annule', probleme: 'demande'})),
    reglages: m.resumeRecalage(Object.assign({}, e, {etat: 'echec', probleme: 'reglages', precision: null})),
    repos_echec: m.resumeRecalage({version: 1, etat: 'repos', dernier: {salle: 'cdi', nom: 'CDI', etat: 'echec',
      probleme: 'mire_absente'}}),
    courts: m.PROBLEMES_COURTS, titres: m.TITRES_ETATS,
    genres: ['fini', 'placement', 'echec', 'refuse', 'annule', 'repos'].map(
      (x) => m.genreRecalage(Object.assign({}, e, {etat: x}))),
    raisons: [
      m.raisonSansRecaler(null, null, 'la simulation'),
      m.raisonSansRecaler(Object.assign({age_recu_s: 9}, e), null, 'la répétition'),
      m.raisonSansRecaler(Object.assign({age_recu_s: 0.2}, e), {etat: 'arrive', age_s: 0.2}, 'la navigation'),
      m.raisonSansRecaler(Object.assign({age_recu_s: 0.2}, e, {etat: 'placement'}), {etat: 'arrive', age_s: 0.2},
        'la navigation'),
      m.raisonSansRecaler(Object.assign({age_recu_s: 0.2}, e), {etat: 'en_route', age_s: 0.2}, 'la navigation'),
      m.raisonSansRecaler(Object.assign({age_recu_s: 0.2}, e), {etat: 'retour', age_s: 0.2}, 'la navigation'),
      m.raisonSansRecaler(Object.assign({age_recu_s: 0.2}, e), {etat: 'en_route', age_s: 30}, 'la navigation'),
      m.raisonSansRecaler(Object.assign({age_recu_s: 0.2}, e), null, 'la navigation'),
    ],
    en_route: [m.guideEnRoute({etat: 'en_route'}), m.guideEnRoute({etat: 'arrive'}), m.guideEnRoute(null)],
    lancements: [m.lancement({mode: 'simu'}), m.lancement({mode: 'repetition'}), m.lancement({mode: 'reel'}),
      m.lancement({mode: 'reel', modeActuel: () => 'simu'}), m.lancement({mode: 'reel', enRepetition: () => true}),
      m.lancement(null)],
    repos: m.resumeRecalage({version: 1, etat: 'repos', dernier: {salle: 'cdi', nom: 'CDI', etat: 'fini',
      precision: {m: 0.031}}}),
    pret: m.resumeRecalage({version: 1, etat: 'repos'}),
    tous: Object.keys(m.PROBLEMES_COURTS),
    dernier: m.phraseDernier({salle: 'b204', nom: 'Salle B204', etat: 'fini', fin: '2026-12-12T14:01:10+01:00',
      precision: {m: 0.03}, ecart: {m: 0.36}, reperage_corrige: true}),
    frais: [m.etatFrais(Object.assign({age_recu_s: 0.4}, e)), m.etatFrais(Object.assign({age_recu_s: 9}, e))],
    lignes: m.lignesDetail(Object.assign({numero: 3, declencheur: 'arrivee', ecart: {m: 0.36, deg: 5.1},
      reperage_corrige: true, pas: 3, aveugle_m: 0.8}, e)),
  });
}).catch((err) => fini({erreur: String(err)}));
"""


class NoeudRecalageFaux:
    """Joue le nœud recalage : /recalage/etat publié 4 fois par seconde (etat=None : rien), /recalage/demande noté."""

    def __init__(self):
        from rclpy.executors import SingleThreadedExecutor
        from rclpy.signals import SignalHandlerOptions
        from std_msgs.msg import String
        self.contexte = rclpy.Context()
        rclpy.init(context=self.contexte, signal_handler_options=SignalHandlerOptions.NO)
        self.noeud = rclpy.create_node("essai_faux_recalage", context=self.contexte)
        self.String = String
        self.etat = None
        self.demandes = []
        self.verrou = threading.Lock()
        self.pub = self.noeud.create_publisher(String, R.SUJET_ETAT, 10)
        self.noeud.create_subscription(String, R.SUJET_DEMANDE, self._demande, 10)
        self.noeud.create_timer(0.25, self._publier)
        self.executeur = SingleThreadedExecutor(context=self.contexte)
        self.executeur.add_node(self.noeud)
        self.fil = threading.Thread(target=self.executeur.spin, daemon=True)
        self.fil.start()

    def _publier(self):
        with self.verrou:
            etat = self.etat
        if etat is not None:
            self.pub.publish(self.String(data=json.dumps(etat, ensure_ascii=False)))

    def _demande(self, m):
        with self.verrou:
            self.demandes.append(json.loads(m.data))

    def poser(self, etat):
        with self.verrou:
            self.etat = etat

    def attendre_demande(self, action, delai=10.0):
        fin = time.monotonic() + delai
        while time.monotonic() < fin:
            with self.verrou:
                trouvees = [d for d in self.demandes if d.get("action") == action]
            if trouvees:
                return trouvees[-1]
            time.sleep(0.1)
        raise AssertionError(f"aucune demande « {action} » reçue ({self.demandes})")

    def fermer(self):
        self.executeur.shutdown()
        self.noeud.destroy_node()
        rclpy.try_shutdown(context=self.contexte)


@pytest.fixture
def faux_noeud():
    n = NoeudRecalageFaux()
    yield n
    n.fermer()


def texte_page(nav):
    return nav.js("return document.querySelector('[data-role=recalage]').textContent")


def test_fonctions_pures_dans_le_navigateur(serveur, navigateur, lieux):  # noqa: F811
    _, base = serveur
    nav = navigateur
    C.charger(nav, base + "/", C.ACCUEIL, "accueil")
    d = nav.js_async(PURES)
    assert "erreur" not in d, d
    assert d["fini"] == "Recalé à 4 cm (Salle B204)" and d["vide"] == ""
    assert d["cours"] == "Recalage en cours… (Salle B204)"
    # corrections après revue : « on continue sans recalage », une seule forme « … (le point) », sans point médian
    assert d["absente"] == "Mire pas vue : on continue sans recalage (Salle B204)"
    assert d["repos_echec"] == "Mire pas vue : on continue sans recalage (CDI)"
    assert d["reglages"] == "Réglages de la caméra à vérifier : on continue sans recalage (Salle B204)"
    assert d["arret"] == "Recalage annulé par l'ARRÊT (Salle B204)" and d["repos"] == "Recalé à 3 cm (CDI)"
    assert d["demande"] == "Recalage annulé (Salle B204)"               # « Annuler » n'est pas un ARRÊT
    assert d["pret"] == "Recalage prêt" and sorted(d["tous"]) == sorted(R.PROBLEMES_RECALAGE)
    for probleme, court in d["courts"].items():
        assert "·" not in court and "(" not in court, (probleme, court)
        assert ("ARRÊT" in court) == (probleme == "arret"), (probleme, court)
        if probleme in ("camera", "mire_absente", "ecart_enorme", "reperage", "reglages"):
            assert court.endswith(": on continue sans recalage"), (probleme, court)
    assert "Échec" not in d["titres"].values()
    # jamais de rouge : un recalage qui ne se fait pas est une information orange (décision D3)
    assert d["genres"] == ["ok", "en-cours", "attention", "attention", "attention", "aucun"]
    r = d["raisons"]
    assert r[0].startswith("Lancez d'abord la simulation (« Lancer »)") and "mire" in r[0]
    assert r[1].startswith("Lancez d'abord la répétition (« Lancer »)")
    assert r[2] is None and r[3] == "Un recalage est déjà en cours"
    assert "en route" in r[4] and "en route" in r[5] and r[6] is None and r[7] is None
    assert d["en_route"] == [True, False, False]
    # ce que « Lancer » démarre, dans les mots de l'onglet (le mode de la coque : simu, repetition, reel)
    assert d["lancements"] == ["la simulation", "la répétition", "la navigation", "la simulation", "la répétition",
                               "la navigation"]
    assert d["dernier"] == "Salle B204 : recalé à 3 cm, position corrigée de 36 cm (14:01)"
    assert d["frais"] == [True, False]
    lignes = dict(d["lignes"])
    assert lignes["Point"] == "Salle B204 (mire n° 3)" and lignes["Quand"] == "à l'arrivée"
    assert lignes["Écart"] == "36 cm et 5° entre la carte et la mire : position corrigée"
    assert lignes["Sans voir la mire"] == "80 cm" and lignes["Précision"] == "4 cm et 2° de sa place"


def test_petit_etat_et_fenetre_du_recalage(serveur, navigateur, lieux, faux_noeud):  # noqa: F811
    _, base = serveur
    nav = navigateur
    nav.taille(1366, 768)
    C.ouvrir_espace(nav, base, "repetition")
    assert nav.js("return !!document.querySelector('[data-role=zone-recalage]')")
    assert not nav.js(VISIBLE)                                         # rien de publié : caché
    # un recalage fini : « Recalé à 4 cm (Salle B204) »
    fini = dict(R.EXEMPLE_ETAT_FINI)
    assert valider_message("etat_recalage", fini) == []
    faux_noeud.poser(fini)
    nav.attendre(VISIBLE, delai=20.0, message="le petit état n'apparaît pas")
    assert nav.js(TEXTE) == ["fini", "Recalé à 4 cm (Salle B204)"]
    # la fenêtre par un clic sur le petit état
    nav.clic(PETIT)
    nav.attendre(FENETRE, message="fenêtre du recalage")
    assert nav.js("return document.querySelector('[data-role=recalage]').hasAttribute('data-ferme-echap')")
    nav.attendre("return document.querySelector('[data-role=recalage]').getAttribute('data-etat') === 'fini'")
    texte = texte_page(nav)
    assert "Recalé : le robot est à 4 cm de sa place." in texte and "Salle B204 (mire n° 3)" in texte
    assert "/recalage" not in texte and "/camera" not in texte and "ros2" not in texte
    mesure = nav.js(MESURE)
    assert mesure["dedans"] and not mesure["couvre_arret"] and not mesure["defile"], mesure
    # corrections après revue : posée sur la vue, elle ne couvre ni le panneau (les « Y aller »), ni l'arbre, ni la
    # barre de la vue, ni la barre d'état
    assert mesure["sur_la_vue"] and not mesure["couvre_panneau"] and not mesure["couvre_arbre"], mesure
    assert not mesure["couvre_barre_vue"] and not mesure["couvre_barre_etat"], mesure
    couleurs = nav.js(COULEURS)
    assert couleurs["bord"] == couleurs["vert"] == couleurs["fenetre_cadre"] and couleurs["genre"] == "ok", couleurs
    # la liste « Point » a l'allure des champs de l'application, pas celle du navigateur
    liste = nav.js("const s = document.querySelector('[data-role=recalage-point]'); const sonde = "
                   "document.createElement('span'); document.body.appendChild(sonde); sonde.style.color = "
                   "'var(--champ)'; const fond = getComputedStyle(sonde).color; sonde.style.color = "
                   "'var(--bord-fort)'; const bord = getComputedStyle(sonde).color; sonde.remove(); const c = "
                   "getComputedStyle(s); return [c.backgroundColor === fond, c.borderTopColor === bord];")
    assert liste == [True, True], liste
    assert not nav.js("return document.querySelector('[data-role=recaler]').disabled")
    assert nav.js("return document.querySelector('[data-role=annuler-recalage]').disabled")
    # « Recaler maintenant » : le point le plus proche (pas de salle), source atelier
    nav.clic("[data-role=recalage] [data-role=recaler]")
    d = faux_noeud.attendre_demande("recaler")
    assert valider_message("demande_recalage", d) == [] and d["source"] == "atelier" and "salle" not in d
    nav.attendre("const r = document.querySelector('[data-role=recalage-retour]'); return r && !r.hidden "
                 "&& r.getAttribute('data-genre') === 'succes'", message="pas de retour après « Recaler »")
    # un recalage en cours : « Annuler » permis, « Recaler » grisé
    faux_noeud.poser(dict(R.EXEMPLE_ETAT_RECALAGE))
    nav.attendre("return document.querySelector('[data-role=recalage]').getAttribute('data-etat') === 'placement'")
    assert nav.js(TEXTE) == ["placement", "Recalage en cours… (Salle B204)"]
    assert nav.js("return document.querySelector('[data-role=recaler]').disabled")
    nav.clic("[data-role=recalage] [data-role=annuler-recalage]")
    assert faux_noeud.attendre_demande("annuler")["source"] == "atelier"
    retour = "const r = document.querySelector('[data-role=recalage-retour]'); "
    nav.attendre(retour + "return r && !r.hidden && r.textContent.indexOf('ne se replace plus') >= 0",
                 message="la réponse d'« Annuler » ne dit pas ce qui se passe")
    assert "est arrêté" not in nav.js(retour + "return r.textContent")
    assert nav.js(retour + "return !!r.querySelector('svg') && getComputedStyle(r).borderTopWidth") == "1px"
    assert "ne repart pas seul" not in nav.js("return document.querySelector('[data-role=annuler-recalage]').title")
    # un échec : le problème en clair
    echec = dict(R.EXEMPLE_ETAT_RECALAGE, etat="echec", probleme="mire_absente", message=R.MESSAGES_RECALAGE[
        "mire_absente"], cible=None)
    assert valider_message("etat_recalage", echec) == []
    faux_noeud.poser(echec)
    nav.attendre(f"return document.querySelector('{PETIT}').getAttribute('data-etat') === 'echec'")
    assert nav.js(TEXTE)[1] == "Mire pas vue : on continue sans recalage (Salle B204)"
    assert "La mire n'est pas vue : on continue sans recalage" in texte_page(nav)
    # orange, jamais rouge (décision D3), dans la barre d'état comme dans la fenêtre
    nav.attendre("return document.querySelector('[data-role=recalage]').getAttribute('data-genre') === 'attention'")
    couleurs = nav.js(COULEURS)
    assert couleurs["bord"] == couleurs["pastille"] == couleurs["orange"], couleurs
    assert couleurs["fenetre_pastille"] == couleurs["fenetre_cadre"] == couleurs["orange"], couleurs
    for cle in ("bord", "texte", "pastille", "fenetre_pastille", "fenetre_cadre"):
        assert couleurs[cle] not in (couleurs["rouge"], couleurs["rouge_texte"]), (cle, couleurs)
    # la réponse du vieux clic sur « Annuler » ne reste pas sous un état qui a changé
    nav.attendre(retour + "return r.hidden && r.textContent === ''", message="la vieille réponse reste affichée")
    # tout le texte de l'état tient dans la barre d'état à 1366 px (pas de « … »)
    assert nav.js(f"const t = document.querySelector('{PETIT} .recalage-etat-texte'); "
                  "return t.scrollWidth <= t.clientWidth + 1")
    # Échap ferme la fenêtre ; Naviguer › Recaler maintenant la rouvre après la demande
    nav.js("document.querySelector('[data-role=recalage]').focus();"
           "document.querySelector('[data-role=recalage]').dispatchEvent(new KeyboardEvent('keydown', "
           "{key: 'Escape', bubbles: true}));")
    nav.attendre("return !document.querySelector('[data-role=recalage]')", message="Échap ne ferme pas")
    faux_noeud.poser(fini)
    nav.attendre(f"return document.querySelector('{PETIT}').getAttribute('data-etat') === 'fini'")
    n = len(faux_noeud.demandes)
    nav.commande("navigation.recaler")
    nav.attendre(FENETRE, message="fenêtre par le ruban")
    fin = time.monotonic() + 10
    while len(faux_noeud.demandes) <= n and time.monotonic() < fin:
        time.sleep(0.1)
    assert faux_noeud.demandes[-1]["action"] == "recaler"
    # le nœud se tait : le petit état disparaît
    faux_noeud.poser(None)
    nav.attendre(CACHE, delai=15.0, message="le petit état reste affiché")
    assert C.fenetres_natives(nav) == [] and nav.js("return window.erreursAtelier") == []


BOUTON_RUBAN = ("const b = document.querySelector('[data-commande=\"' + arguments[0] + '\"]'); "
                "return b ? [b.disabled, b.title] : null")


def test_recaler_maintenant_grise_tant_que_rien_n_est_lance(serveur, navigateur, lieux, faux_noeud):  # noqa: F811
    """Corrections après revue : sans nœud recalage, « Recaler maintenant » du ruban est grisé comme ses voisins, avec
    la raison dans les mots de l'onglet (« la simulation », « la répétition ») ; il s'allume quand le recalage
    tourne ; si le nœud se tait pendant que la fenêtre est ouverte, elle dit quoi lancer."""
    _, base = serveur
    nav = navigateur
    nav.taille(1366, 768)
    C.ouvrir_espace(nav, base, "simu")
    nav.onglet("simuler")
    nav.attendre("const b = document.querySelector('[data-commande=\"simulation.recaler\"]'); "
                 "return b && b.disabled", message="« Recaler maintenant » reste allumé sans simulation")
    grise, raison = nav.js(BOUTON_RUBAN, "simulation.recaler")
    assert grise and raison.startswith("Lancez d'abord la simulation (« Lancer »)") and "navigation" not in raison
    assert not nav.js(FENETRE)
    C.ouvrir_espace(nav, base, "repetition")
    nav.onglet("naviguer")
    nav.attendre("const b = document.querySelector('[data-commande=\"navigation.recaler\"]'); "
                 "return b && b.disabled", message="« Recaler maintenant » reste allumé sans répétition")
    grise, raison = nav.js(BOUTON_RUBAN, "navigation.recaler")
    assert grise and raison.startswith("Lancez d'abord la répétition (« Lancer »)"), raison
    # le recalage tourne : la commande s'allume, avec son aide
    faux_noeud.poser(dict(R.EXEMPLE_ETAT_FINI))
    nav.attendre("const b = document.querySelector('[data-commande=\"navigation.recaler\"]'); "
                 "return b && !b.disabled", delai=20.0, message="« Recaler maintenant » reste grisé")
    assert "regarde la mire" in nav.js(BOUTON_RUBAN, "navigation.recaler")[1]
    # en cours : grisé, « déjà en cours »
    faux_noeud.poser(dict(R.EXEMPLE_ETAT_RECALAGE))
    nav.attendre("const b = document.querySelector('[data-commande=\"navigation.recaler\"]'); "
                 "return b && b.disabled && b.title.indexOf('déjà en cours') >= 0", delai=10.0,
                 message="« Recaler maintenant » reste allumé pendant un recalage")
    # la fenêtre ouverte, puis le nœud se tait : elle dit quoi lancer, dans les mots de l'onglet
    nav.clic(PETIT)
    nav.attendre(FENETRE, message="fenêtre du recalage")
    faux_noeud.poser(None)
    nav.attendre("return document.querySelector('[data-role=recalage]').getAttribute('data-etat') === 'absent'",
                 delai=15.0)
    texte = texte_page(nav)
    assert "Le recalage ne tourne pas" in texte and "Il démarre avec la répétition" in texte and "Mire ArUco" in texte
    assert nav.js("return document.querySelector('[data-role=recaler]').disabled")
    assert "Lancez d'abord la répétition" in nav.js("return document.querySelector('[data-role=recaler]').title")
    assert C.fenetres_natives(nav) == [] and nav.js("return window.erreursAtelier") == []


def test_echap_pendant_un_recalage_fait_arret(serveur, navigateur, lieux, faux_noeud):  # noqa: F811
    """Corrections après revue : pendant un recalage, Échap envoie l'ARRÊT (avant : elle fermait seulement la fenêtre
    du recalage, le robot continuait) et la fenêtre reste ouverte pour montrer la suite."""
    _, base = serveur
    nav = navigateur
    nav.taille(1366, 768)
    C.ouvrir_espace(nav, base, "repetition")
    faux_noeud.poser(dict(R.EXEMPLE_ETAT_RECALAGE))
    nav.attendre(VISIBLE, delai=20.0, message="le petit état n'apparaît pas")
    nav.clic(PETIT)
    nav.attendre(FENETRE, message="fenêtre du recalage")
    nav.attendre("return document.querySelector('[data-role=recalage]').getAttribute('data-etat') === 'placement'")
    C.installer_espions(nav)
    nav.js("document.querySelector('[data-role=recalage]').focus();"
           "document.querySelector('[data-role=recalage]').dispatchEvent(new KeyboardEvent('keydown', "
           "{key: 'Escape', bubbles: true}));")
    fin = time.monotonic() + 5
    while not C.requetes(nav, "POST", "/api/arret") and time.monotonic() < fin:
        time.sleep(0.1)
    assert C.requetes(nav, "POST", "/api/arret"), "Échap pendant un recalage n'a pas envoyé l'ARRÊT"
    assert nav.js(FENETRE), "la fenêtre du recalage s'est fermée pendant le recalage"
    # le recalage fini : Échap ferme la fenêtre
    faux_noeud.poser(dict(R.EXEMPLE_ETAT_FINI))
    nav.attendre("return document.querySelector('[data-role=recalage]').getAttribute('data-etat') === 'fini'")
    nav.js("document.querySelector('[data-role=recalage]').dispatchEvent(new KeyboardEvent('keydown', "
           "{key: 'Escape', bubbles: true}));")
    nav.attendre("return !document.querySelector('[data-role=recalage]')", message="Échap ne ferme pas")
    assert C.fenetres_natives(nav) == []
