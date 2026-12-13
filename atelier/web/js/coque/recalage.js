// Le recalage sur les mires dans l'Atelier (vague 7, sections 14.4 et 14.7 du plan) : agent Recalage.
//
// Contrat (les outils de la coque : {mode, repetition, lieu, etage, message(texte, genre, details),
// confirmer(texte, options) → promesse, ouvrirCommande(id), api}) :
//   monterRecalage(element, outils) → {rafraichir(direct), detruire()}
//       dans la barre d'état ([data-role=zone-recalage], posée par la coque) : le petit état du recalage
//       ([data-role=recalage-etat], data-etat = l'état de /recalage/etat ou « absent ») : « Recalé à 4 cm
//       (Salle B204) », « Recalage en cours… », le problème en clair ; caché tant que le nœud recalage ne publie
//       rien ; un clic ouvre la fenêtre du recalage ;
//   ouvrirRecalage(outils) → promesse
//       la fenêtre du recalage dans la page ([data-role=recalage], data-ferme-echap) : l'état, le dernier recalage
//       (point, précision, écart corrigé), « Recaler maintenant » ([data-role=recaler]) et « Annuler »
//       ([data-role=annuler-recalage]) ; jamais au-dessus de l'ARRÊT ; posée sur la vue (en bas à gauche de la
//       carte), jamais sur le panneau : les boutons « Y aller » restent cliquables ;
//   raisonSansRecaler(etat, guide, lancement) → texte ou null
//       fonction pure : pourquoi « Recaler maintenant » est grisé (rien de lancé, robot en route, recalage en
//       cours) ; le ruban et la fenêtre montrent la même raison ;
//   executer(nom, valeur, outils)
//       les commandes du ruban simulation.recaler et navigation.recaler (nom « recaler ») :
//       POST /api/recalage/recaler, puis la fenêtre du recalage ;
//   resumeRecalage(etat) → texte
//       fonction pure : la phrase courte de la barre d'état pour un /recalage/etat (ou null : « »).
// Données : champ recalage de /ws/etat (dernier /recalage/etat avec age_recu_s), GET /api/recalage/etat (les points
// qui ont une mire, pour choisir lequel recaler).
// Textes simples, sans jargon ROS ; aucune donnée insérée en HTML (textContent) ; jamais de fenêtre du navigateur.
//
// La mire est un plus, jamais une condition (décision D de la vague 7) : un recalage qui ne se fait pas (mire pas
// vue, réglages à vérifier, « Annuler »…) est une information orange, « on continue sans recalage », jamais une
// alarme rouge ; « (ARRÊT) » n'est écrit que pour le vrai ARRÊT.

import { abonner } from '../direct.js';
import { fenetreOuverte } from './confirmation.js';
import { icone } from './icones.js';

export const ETATS_RECALAGE = ['repos', 'observation', 'correction', 'placement', 'verification', 'fini', 'echec',
  'refuse', 'annule'];
export const ETATS_EN_COURS = ['observation', 'correction', 'placement', 'verification'];
// /recalage/etat plus vieux (le nœud publie 2 fois par seconde) : le recalage ne tourne plus, rien n'est montré
export const DELAI_ETAT_S = 3.0;
// Le problème en quelques mots (atelier.lieu.recalage.PROBLEMES_RECALAGE ; la phrase complète est dans message)
// Une seule forme : « ce qui s'est passé (le point) », comme « Recalé à 1 cm (Salle B204) »
export const PROBLEMES_COURTS = {
  sans_mire: 'Pas de mire à ce point',
  camera: 'Caméra de la tête muette : on continue sans recalage',
  mire_absente: 'Mire pas vue : on continue sans recalage',
  ecart_enorme: 'Repérage douteux : on continue sans recalage',
  reperage: 'Position pas corrigée : on continue sans recalage',
  arret: 'Recalage annulé par l\'ARRÊT',
  verrou: 'Recalage annulé : robot bloqué',
  pas_en_marche: 'Recalage annulé : plus en mode marche',
  robot_muet: 'Recalage annulé : robot muet',
  pont: 'Recalage annulé : marche pas prête',
  pilotage: 'Recalage annulé : pilotage',
  guide: 'Recalage annulé : nouveau trajet',
  bouge: 'Recalage refusé : robot en mouvement',
  trop_pres: 'Recalage arrêté : trop près de la mire',
  trop_de_pas: 'Recalage arrêté : trop de pas',
  trop_long: 'Recalage arrêté : trop long',
  demande: 'Recalage annulé',
  reglages: 'Réglages de la caméra à vérifier : on continue sans recalage',
  obstacle: 'Recalage arrêté : obstacle',
  loin: 'Recalage refusé : robot trop loin du point',
};
export const TITRES_ETATS = {
  repos: 'Prêt', observation: 'Le robot regarde la mire', correction: 'Correction de la position sur la carte',
  placement: 'Le robot se place', verification: 'Vérification', fini: 'Recalé', echec: 'Pas de recalage cette fois',
  refuse: 'Recalage refusé', annule: 'Recalage annulé',
};
// États du guide où le robot roule ou peut repartir tout de suite (comme atelier/serveur/routes/recalage.py)
export const ETATS_GUIDE_EN_ROUTE = ['en_route', 'retour', 'bloque', 'detour', 'attente_passage', 'attente_visiteur',
  'perdu'];
// Ce que « Lancer » démarre, selon l'onglet : la simulation, la répétition ou la navigation
export const NOMS_LANCEMENT = { simulation: 'la simulation', repetition: 'la répétition', navigation: 'la navigation' };
// Les commandes du ruban de ce module et ce qu'elles lancent (ruban.js : simulation.recaler, navigation.recaler)
const COMMANDES_RECALER = ['simulation.recaler', 'navigation.recaler'];
export const DECLENCHEURS = { arrivee: 'à l\'arrivée', retour: 'au retour à l\'accueil', manuel: 'à la main' };

// État du module : dernier /recalage/etat reçu, abonnés, fenêtre ouverte
const memoire = { etat: null, guide: null, abonnes: [], fenetre: null, points: [], desabonnerDirect: null };

function el(balise, classe, texte) {
  const e = document.createElement(balise);
  if (classe) e.className = classe;
  if (texte !== undefined && texte !== null) e.textContent = texte;
  return e;
}

// ---------------------------------------------------------------- fonctions pures (testées)

export function nombreFr(x, chiffres) {
  return Number(x).toFixed(chiffres === undefined ? 0 : chiffres).replace('.', ',');
}

export function enCours(etat) {
  return !!etat && ETATS_EN_COURS.indexOf(etat.etat) >= 0;
}

// Vrai si le nœud recalage publie (dernier /recalage/etat de moins de DELAI_ETAT_S)
export function etatFrais(etat) {
  if (!etat || typeof etat !== 'object' || ETATS_RECALAGE.indexOf(etat.etat) < 0) return false;
  const age = typeof etat.age_recu_s === 'number' ? etat.age_recu_s : 0;
  return age <= DELAI_ETAT_S;
}

// « 4 cm », « 1,2 m »
export function distanceTexte(m) {
  if (typeof m !== 'number' || !isFinite(m)) return '';
  if (m < 1) return Math.max(0, Math.round(m * 100)) + ' cm';
  return nombreFr(m, 1) + ' m';
}

// « 36 cm et 5° »
export function ecartTexte(e) {
  if (!e || typeof e.m !== 'number') return '';
  return distanceTexte(e.m) + ' et ' + Math.round(e.deg || 0) + '°';
}

function avecPoint(texte, nom) {
  return nom ? texte + ' (' + nom + ')' : texte;
}

// La phrase courte de la barre d'état pour un /recalage/etat (sans âge : l'appelant cache un état trop vieux)
export function resumeRecalage(etat) {
  if (!etat || typeof etat !== 'object' || ETATS_RECALAGE.indexOf(etat.etat) < 0) return '';
  const nom = etat.nom || etat.salle || '';
  if (etat.etat === 'repos') {
    const d = etat.dernier;
    if (d && d.etat === 'fini' && d.precision) {
      return 'Recalé à ' + distanceTexte(d.precision.m) + ' (' + (d.nom || d.salle) + ')';
    }
    if (d && d.probleme && PROBLEMES_COURTS[d.probleme]) {
      return avecPoint(PROBLEMES_COURTS[d.probleme], d.nom || d.salle);
    }
    return 'Recalage prêt';
  }
  if (enCours(etat)) return nom ? 'Recalage en cours… (' + nom + ')' : 'Recalage en cours…';
  if (etat.etat === 'fini') {
    const m = etat.precision ? etat.precision.m : null;
    return 'Recalé à ' + distanceTexte(m) + (nom ? ' (' + nom + ')' : '');
  }
  const court = PROBLEMES_COURTS[etat.probleme] || TITRES_ETATS[etat.etat];
  return avecPoint(court, nom);
}

// Le genre d'un état pour les couleurs : ok, en-cours, attention (pas de recalage cette fois, refusé, annulé),
// aucun. Jamais « probleme » (rouge) : un recalage qui ne se fait pas n'arrête pas la visite (décision D3).
export function genreRecalage(etat) {
  if (!etat) return 'aucun';
  if (enCours(etat)) return 'en-cours';
  if (etat.etat === 'fini') return 'ok';
  if (etat.etat === 'echec' || etat.etat === 'refuse' || etat.etat === 'annule') return 'attention';
  return 'aucun';
}

// Vrai si le guide fait rouler le robot, ou peut le faire repartir tout de suite (état de moins de 3 s : champ
// age_s du guide de /ws/etat, comme js/coque/arret.js)
export function guideEnRoute(guide) {
  if (!guide || typeof guide !== 'object') return false;
  const age = typeof guide.age_s === 'number' ? guide.age_s
    : (typeof guide.age_recu_s === 'number' ? guide.age_recu_s : 0);
  return age <= 3.0 && ETATS_GUIDE_EN_ROUTE.indexOf(guide.etat) >= 0;
}

// Pourquoi « Recaler maintenant » ne peut pas servir (null : il peut) ; lancement : « la simulation », « la
// répétition » ou « la navigation » (ce que démarre « Lancer » dans l'onglet ouvert)
export function raisonSansRecaler(etat, guide, lancement) {
  if (!etatFrais(etat)) {
    return 'Lancez d\'abord ' + (lancement || NOMS_LANCEMENT.navigation) + ' (« Lancer ») : le recalage démarre avec, '
      + 'si l\'étage a au moins une mire';
  }
  if (enCours(etat)) return 'Un recalage est déjà en cours';
  if (guideEnRoute(guide)) return 'Le robot est en route : le recalage se fait une fois arrivé';
  return null;
}

// L'heure locale d'une date ISO (« 14:01 »), ou ''
export function heureDe(dateIso) {
  if (typeof dateIso !== 'string') return '';
  const m = /T(\d\d):(\d\d)/.exec(dateIso);
  return m ? m[1] + ':' + m[2] : '';
}

// Les lignes (titre, valeur) du détail d'un /recalage/etat pour la fenêtre
export function lignesDetail(etat) {
  const lignes = [];
  if (!etat) return lignes;
  if (etat.salle) {
    lignes.push(['Point', (etat.nom || etat.salle) + (etat.numero !== null && etat.numero !== undefined
      ? ' (mire n° ' + etat.numero + ')' : '')]);
  }
  if (etat.declencheur && DECLENCHEURS[etat.declencheur]) lignes.push(['Quand', DECLENCHEURS[etat.declencheur]]);
  if (etat.ecart) {
    let t = ecartTexte(etat.ecart) + ' entre la carte et la mire';
    if (etat.reperage_corrige === true) t += ' : position corrigée';
    else if (etat.reperage_corrige === false && etat.ecart.m > 0.05) t += ' : pas corrigée';
    lignes.push(['Écart', t]);
  }
  if (etat.precision) lignes.push(['Précision', ecartTexte(etat.precision) + ' de sa place']);
  if (etat.pas) lignes.push(['Petits pas', String(etat.pas)]);
  if (etat.aveugle_m) lignes.push(['Sans voir la mire', distanceTexte(etat.aveugle_m)]);
  if (etat.mire_vue) {
    lignes.push(['Mire vue', 'à ' + distanceTexte(etat.mire_vue.distance_m) + ', '
      + Math.round(etat.mire_vue.cote_px) + ' pixels de côté']);
  }
  return lignes;
}

// La phrase du dernier recalage terminé (champ dernier), ou ''
export function phraseDernier(d) {
  if (!d || !d.salle) return '';
  const nom = d.nom || d.salle;
  const heure = heureDe(d.fin);
  let t;
  if (d.etat === 'fini' && d.precision) t = nom + ' : recalé à ' + distanceTexte(d.precision.m);
  else t = nom + ' : ' + (PROBLEMES_COURTS[d.probleme] || TITRES_ETATS[d.etat] || d.etat).toLowerCase();
  if (d.ecart && d.reperage_corrige) t += ', position corrigée de ' + distanceTexte(d.ecart.m);
  return heure ? t + ' (' + heure + ')' : t;
}

// ---------------------------------------------------------------- données

function notifier() {
  memoire.abonnes.forEach((f) => {
    try {
      f(memoire.etat);
    } catch (e) {
      console.error(e);
    }
  });
}

function suivre(f) {
  memoire.abonnes.push(f);
  if (!memoire.desabonnerDirect) {
    memoire.desabonnerDirect = abonner((direct) => {
      memoire.guide = direct && direct.guide ? direct.guide : null;
      recevoirRecalage(direct ? direct.recalage : null);
    });
  }
  return () => {
    memoire.abonnes = memoire.abonnes.filter((g) => g !== f);
    if (!memoire.abonnes.length && memoire.desabonnerDirect) {
      memoire.desabonnerDirect();
      memoire.desabonnerDirect = null;
    }
  };
}

// Le dernier /recalage/etat (avec age_recu_s), d'où qu'il vienne (/ws/etat, GET /api/recalage/etat) : le petit état
// et la fenêtre suivent
export function recevoirRecalage(etat) {
  memoire.etat = etat && typeof etat === 'object' ? etat : null;
  notifier();
}

function chargerEtat(outils) {
  return outils.api.lire('/api/recalage/etat').then((d) => {
    memoire.points = (d && d.points) || [];
    if (d && d.etat) recevoirRecalage(d.etat);
    else notifier();
    return d;
  });
}

// Ce que « Lancer » démarre dans l'espace ouvert (outils de la coque : mode simulation ou reel, répétition ou non)
export function lancement(outils) {
  const o = outils || {};
  // le mode lu au moment de l'appel (coque.js modeCourant : 'simu', 'repetition' ou 'reel')
  const mode = typeof o.modeActuel === 'function' ? o.modeActuel() : o.mode;
  if (mode === 'simu' || mode === 'simulation') return NOMS_LANCEMENT.simulation;
  if (mode === 'repetition') return NOMS_LANCEMENT.repetition;
  const repetition = typeof o.enRepetition === 'function' ? o.enRepetition() : !!o.repetition;
  return repetition ? NOMS_LANCEMENT.repetition : NOMS_LANCEMENT.navigation;
}

function recaler(outils, salle) {
  const corps = salle ? { salle: salle } : {};
  return outils.api.envoyer('/api/recalage/recaler', corps);
}

// ---------------------------------------------------------------- la fenêtre

function pastille(genre) {
  const p = el('span', 'recalage-pastille');
  p.setAttribute('data-etat', genre);
  p.setAttribute('aria-hidden', 'true');
  return p;
}

function fermerFenetre() {
  const f = memoire.fenetre;
  if (!f) return;
  memoire.fenetre = null;
  f.desabonner();
  document.removeEventListener('keydown', f.clavier, true);
  window.removeEventListener('resize', f.taille);
  f.racine.remove();
  if (f.avant && f.avant.focus && document.contains(f.avant)) {
    try {
      f.avant.focus();
    } catch (e) {
      // l'élément n'accepte plus le focus : rien de grave
    }
  }
}

// La fenêtre se pose sur la vue, en bas à gauche de la carte (à côté de la boussole de la carte 3D si la place le
// permet), jamais sur le panneau de droite : ses boutons (« Y aller », « Visite guidée ») restent cliquables. Sans
// vue (écran en pleine page), la feuille de style la laisse en bas à droite.
const DEGAGEMENT_BOUSSOLE_PX = 108;
const LARGEUR_FENETRE_PX = 440;

function placerFenetre(f) {
  const style = f.racine.style;
  const vue = document.querySelector('main.vue');
  const r = vue ? vue.getBoundingClientRect() : null;
  if (!r || r.width < 320 || r.height < 240) {
    ['left', 'right', 'bottom', 'width', 'maxHeight'].forEach((k) => { style[k] = ''; });
    return;
  }
  const largeur = Math.min(LARGEUR_FENETRE_PX, r.width - 24);
  let gauche = r.left + 12;
  if (r.width >= largeur + 24 + DEGAGEMENT_BOUSSOLE_PX) gauche += DEGAGEMENT_BOUSSOLE_PX;
  style.left = Math.round(gauche) + 'px';
  style.right = 'auto';
  style.width = Math.round(largeur) + 'px';
  style.bottom = Math.round(Math.max(0, window.innerHeight - r.bottom) + 10) + 'px';
  // sous la barre de la vue (3D, Plan 2D, Caméra…), qui reste cliquable
  style.maxHeight = Math.round(Math.max(200, r.height - 64)) + 'px';
}

// La réponse d'un clic, dans un cadre de la couleur de son genre avec son icône (DESIGN.md : un état = un cadre)
const ICONES_GENRES = { info: 'info', succes: 'coche', erreur: 'alerte' };

function dessinerRetour(f, texte, genre) {
  const g = ICONES_GENRES[genre] ? genre : 'info';
  f.retour.hidden = !texte;
  f.retour.textContent = '';
  f.retour.setAttribute('data-genre', g);
  if (!texte) return;
  f.retour.appendChild(icone(ICONES_GENRES[g], 16));
  f.retour.appendChild(el('span', '', texte));
}

function dessinerPoints(f) {
  const choix = f.choix.value;
  f.choix.textContent = '';
  const proche = el('option', '', 'Le point le plus proche du robot');
  proche.value = '';
  f.choix.appendChild(proche);
  memoire.points.forEach((p) => {
    const o = el('option', '', (p.nom || p.salle) + ' (mire n° ' + p.numero + ')');
    o.value = p.salle;
    f.choix.appendChild(o);
  });
  if (choix && memoire.points.some((p) => p.salle === choix)) f.choix.value = choix;
}

function dessinerFenetre(f) {
  const etat = memoire.etat;
  const frais = etatFrais(etat);
  const genre = frais ? genreRecalage(etat) : 'aucun';
  // la réponse d'un vieux clic (« Recalage annulé… ») ne reste pas sous un état qui a changé depuis
  const cle = frais ? [etat.etat, etat.salle || '', etat.dernier ? etat.dernier.numero : ''].join('|') : 'absent';
  if (f.cleEtat !== undefined && f.cleEtat !== cle && !f.occupe && f.retour.getAttribute('data-genre') !== 'erreur') {
    dessinerRetour(f, '', 'info');
  }
  f.cleEtat = cle;
  f.racine.setAttribute('data-etat', frais ? etat.etat : 'absent');
  f.racine.setAttribute('data-genre', genre);
  f.bandeau.textContent = '';
  f.bandeau.appendChild(pastille(genre));
  const textes = el('div', 'recalage-bandeau-textes');
  const titre = el('strong', 'recalage-bandeau-titre', frais ? (resumeRecalage(etat) || TITRES_ETATS[etat.etat])
    : 'Le recalage ne tourne pas');
  titre.setAttribute('data-role', 'recalage-titre');
  textes.appendChild(titre);
  const message = el('p', 'recalage-bandeau-message', frais ? etat.message
    : 'Il démarre avec ' + lancement(f.outils) + ' quand l\'étage a au moins une mire (Placer › Mire ArUco).');
  message.setAttribute('data-role', 'recalage-message');
  textes.appendChild(message);
  f.bandeau.appendChild(textes);
  f.detail.textContent = '';
  if (frais) {
    lignesDetail(etat).forEach((l) => {
      f.detail.appendChild(el('dt', '', l[0]));
      f.detail.appendChild(el('dd', '', l[1]));
    });
  }
  f.detail.hidden = !f.detail.firstChild;
  const dernier = frais && etat.dernier && (etat.etat === 'repos' || enCours(etat)) ? phraseDernier(etat.dernier) : '';
  f.dernier.textContent = dernier ? 'Dernier recalage : ' + dernier : '';
  f.dernier.hidden = !dernier;
  const courant = frais && enCours(etat);
  const raison = raisonSansRecaler(etat, memoire.guide, lancement(f.outils));
  f.recaler.disabled = !!raison || f.occupe;
  f.annuler.disabled = !courant || f.occupe;
  f.choix.disabled = !!raison || f.occupe;
  f.recaler.title = raison || 'Le robot regarde la mire du point et se recale';
  placerFenetre(f);
}

function construireFenetre(outils) {
  const racine = el('section', 'recalage-fenetre');
  racine.setAttribute('data-role', 'recalage');
  // Échap la ferme ; la coque reçoit aussi Échap (l'ARRÊT si le robot bouge : la sécurité d'abord)
  racine.setAttribute('data-ferme-echap', '');
  racine.setAttribute('role', 'dialog');
  racine.setAttribute('aria-modal', 'false');
  racine.setAttribute('aria-labelledby', 'recalage-titre-fenetre');
  racine.tabIndex = -1;
  const entete = el('header', 'recalage-entete');
  const pictogramme = el('span', 'recalage-icone');
  pictogramme.appendChild(icone('recaler', 22));
  entete.appendChild(pictogramme);
  const h2 = el('h2', 'recalage-titre-fenetre', 'Recalage sur les mires');
  h2.id = 'recalage-titre-fenetre';
  entete.appendChild(h2);
  const fermer = el('button', 'bouton-icone petit recalage-fermer');
  fermer.type = 'button';
  fermer.setAttribute('data-role', 'fermer-recalage');
  fermer.setAttribute('aria-label', 'Fermer');
  fermer.title = 'Fermer (Échap)';
  fermer.appendChild(icone('croix', 18));
  entete.appendChild(fermer);
  racine.appendChild(entete);

  const bandeau = el('div', 'recalage-bandeau');
  bandeau.setAttribute('data-role', 'recalage-bandeau');
  bandeau.setAttribute('aria-live', 'polite');
  racine.appendChild(bandeau);
  const detail = el('dl', 'recalage-detail');
  detail.setAttribute('data-role', 'recalage-detail');
  racine.appendChild(detail);
  const dernier = el('p', 'recalage-dernier');
  dernier.setAttribute('data-role', 'recalage-dernier');
  racine.appendChild(dernier);
  const retour = el('p', 'recalage-retour');
  retour.setAttribute('data-role', 'recalage-retour');
  retour.setAttribute('aria-live', 'polite');
  retour.hidden = true;
  racine.appendChild(retour);

  const pied = el('footer', 'recalage-pied');
  // la liste prend l'allure des champs de l'application (règle « .champ select » de atelier.css)
  const etiquette = el('label', 'champ champ-empile recalage-choix');
  etiquette.appendChild(el('span', '', 'Point'));
  const choix = el('select', 'recalage-point');
  choix.setAttribute('data-role', 'recalage-point');
  etiquette.appendChild(choix);
  pied.appendChild(etiquette);
  const boutons = el('div', 'recalage-boutons');
  const annuler = el('button', 'bouton recalage-annuler', 'Annuler');
  annuler.type = 'button';
  annuler.setAttribute('data-role', 'annuler-recalage');
  annuler.title = 'Annule le recalage en cours : le robot ne se replace plus, la visite continue. Pour arrêter le '
    + 'robot : ARRÊT';
  boutons.appendChild(annuler);
  const btn = el('button', 'bouton bouton-principal recalage-recaler');
  btn.type = 'button';
  btn.setAttribute('data-role', 'recaler');
  btn.appendChild(icone('recaler', 16));
  btn.appendChild(el('span', '', 'Recaler maintenant'));
  boutons.appendChild(btn);
  pied.appendChild(boutons);
  racine.appendChild(pied);

  const f = { racine: racine, bandeau: bandeau, detail: detail, dernier: dernier, retour: retour, choix: choix,
    recaler: btn, annuler: annuler, outils: outils, occupe: false, avant: document.activeElement,
    desabonner: () => {}, clavier: null, taille: null, cleEtat: undefined };
  f.clavier = (ev) => {
    // pendant un recalage, Échap fait d'abord ARRÊT (js/coque/arret.js : la sécurité d'abord) ; la fenêtre reste
    // ouverte pour montrer la suite
    if (ev.key === 'Escape' && !fenetreOuverte() && !(etatFrais(memoire.etat) && enCours(memoire.etat))) {
      fermerFenetre();
    }
  };
  f.taille = () => placerFenetre(f);
  fermer.addEventListener('click', fermerFenetre);
  btn.addEventListener('click', () => {
    f.occupe = true;
    dessinerRetour(f, 'Demande envoyée…', 'info');
    dessinerFenetre(f);
    recaler(outils, choix.value).then((r) => {
      dessinerRetour(f, (r && r.detail) || 'Recalage demandé.', 'succes');
    }, (e) => {
      dessinerRetour(f, (e && e.message) || 'Le recalage n\'a pas pu être demandé.', 'erreur');
    }).then(() => {
      f.occupe = false;
      if (memoire.fenetre === f) dessinerFenetre(f);
    });
  });
  annuler.addEventListener('click', () => {
    f.occupe = true;
    dessinerFenetre(f);
    outils.api.envoyer('/api/recalage/annuler', {}).then((r) => {
      dessinerRetour(f, (r && r.detail) || 'Recalage annulé.', 'info');
    }, (e) => {
      dessinerRetour(f, (e && e.message) || 'L\'annulation n\'a pas pu être envoyée.', 'erreur');
    }).then(() => {
      f.occupe = false;
      if (memoire.fenetre === f) dessinerFenetre(f);
    });
  });
  return f;
}

export function ouvrirRecalage(outils) {
  if (memoire.fenetre) {
    dessinerFenetre(memoire.fenetre);
    memoire.fenetre.racine.focus();
    return Promise.resolve(memoire.fenetre.racine);
  }
  const f = construireFenetre(outils);
  memoire.fenetre = f;
  document.body.appendChild(f.racine);
  document.addEventListener('keydown', f.clavier, true);
  window.addEventListener('resize', f.taille);
  f.desabonner = suivre(() => {
    if (memoire.fenetre === f) dessinerFenetre(f);
  });
  dessinerPoints(f);
  dessinerFenetre(f);
  f.racine.focus();
  return chargerEtat(outils).then(() => {
    if (memoire.fenetre === f) {
      dessinerPoints(f);
      dessinerFenetre(f);
    }
    return f.racine;
  }, (e) => {
    if (memoire.fenetre === f) {
      dessinerRetour(f, (e && e.message) || 'L\'état du recalage n\'a pas pu être lu.', 'erreur');
    }
    return f.racine;
  });
}

export function fenetreRecalageOuverte() {
  return !!memoire.fenetre;
}

export function fermerRecalage() {
  fermerFenetre();
}

// ---------------------------------------------------------------- la barre d'état

export function monterRecalage(element, outils) {
  element.textContent = '';
  const bouton = el('button', 'recalage-etat');
  bouton.type = 'button';
  bouton.setAttribute('data-role', 'recalage-etat');
  bouton.setAttribute('data-etat', 'absent');
  const point = pastille('aucun');
  bouton.appendChild(point);
  const texte = el('span', 'recalage-etat-texte');
  bouton.appendChild(texte);
  bouton.hidden = true;
  element.appendChild(bouton);

  function dessiner(etat) {
    const frais = etatFrais(etat);
    bouton.hidden = !frais;
    bouton.setAttribute('data-etat', frais ? etat.etat : 'absent');
    point.setAttribute('data-etat', frais ? genreRecalage(etat) : 'aucun');
    const phrase = frais ? resumeRecalage(etat) : '';
    texte.textContent = phrase;
    const titre = frais ? (etat.message || phrase) + ' (cliquez pour le détail)' : '';
    bouton.title = titre;
    bouton.setAttribute('aria-label', titre || 'Recalage');
    // « Recaler maintenant » du ruban : grisé avec sa raison tant qu'il ne peut pas servir, comme ses voisins
    if (outils && typeof outils.griser === 'function') {
      const raison = raisonSansRecaler(etat, memoire.guide, lancement(outils));
      COMMANDES_RECALER.forEach((id) => outils.griser(id, raison));
    }
  }
  bouton.addEventListener('click', () => {
    ouvrirRecalage(outils).catch((e) => console.error(e));
  });
  const desabonner = suivre(dessiner);
  dessiner(memoire.etat);
  return {
    rafraichir: (direct) => {
      if (direct && Object.prototype.hasOwnProperty.call(direct, 'recalage')) recevoirRecalage(direct.recalage);
      else dessiner(memoire.etat);
    },
    detruire: () => {
      // l'espace de travail se ferme : la fenêtre ouverte par la barre ou par le ruban se ferme avec lui
      desabonner();
      fermerFenetre();
      element.textContent = '';
    },
  };
}

// ---------------------------------------------------------------- le ruban

export function executer(nom, valeur, outils) {
  if (nom !== 'recaler') return null;
  return recaler(outils, valeur && typeof valeur === 'string' ? valeur : null).then((r) => {
    if (outils && outils.message) outils.message((r && r.detail) || 'Recalage demandé.', 'succes');
    return ouvrirRecalage(outils);
  }, (e) => {
    if (outils && outils.message) {
      outils.message((e && e.message) || 'Le recalage n\'a pas pu être demandé.', 'erreur');
    }
    return ouvrirRecalage(outils);
  });
}
