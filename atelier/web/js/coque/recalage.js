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
//       ([data-role=annuler-recalage]) ; jamais au-dessus de l'ARRÊT ;
//   executer(nom, valeur, outils)
//       les commandes du ruban simulation.recaler et navigation.recaler (nom « recaler ») :
//       POST /api/recalage/recaler, puis la fenêtre du recalage ;
//   resumeRecalage(etat) → texte
//       fonction pure : la phrase courte de la barre d'état pour un /recalage/etat (ou null : « »).
// Données : champ recalage de /ws/etat (dernier /recalage/etat avec age_recu_s), GET /api/recalage/etat (les points
// qui ont une mire, pour choisir lequel recaler).
// Textes simples, sans jargon ROS ; aucune donnée insérée en HTML (textContent) ; jamais de fenêtre du navigateur.

import { abonner } from '../direct.js';
import { fenetreOuverte } from './confirmation.js';
import { icone } from './icones.js';

export const ETATS_RECALAGE = ['repos', 'observation', 'correction', 'placement', 'verification', 'fini', 'echec',
  'refuse', 'annule'];
export const ETATS_EN_COURS = ['observation', 'correction', 'placement', 'verification'];
// /recalage/etat plus vieux (le nœud publie 2 fois par seconde) : le recalage ne tourne plus, rien n'est montré
export const DELAI_ETAT_S = 3.0;
// Le problème en quelques mots (atelier.lieu.recalage.PROBLEMES_RECALAGE ; la phrase complète est dans message)
export const PROBLEMES_COURTS = {
  sans_mire: 'Pas de mire à ce point',
  camera: 'Caméra de la tête muette',
  mire_absente: 'Mire pas vue',
  ecart_enorme: 'Repérage douteux',
  reperage: 'Repérage pas corrigé',
  arret: 'Recalage annulé (ARRÊT)',
  verrou: 'Recalage annulé (robot bloqué)',
  pas_en_marche: 'Recalage annulé (pas en mode marche)',
  robot_muet: 'Recalage annulé (robot muet)',
  pont: 'Recalage annulé (marche pas prête)',
  pilotage: 'Recalage annulé (pilotage)',
  guide: 'Recalage annulé (nouveau trajet)',
  bouge: 'Recalage refusé (robot en mouvement)',
  trop_pres: 'Recalage arrêté (trop près de la mire)',
  trop_de_pas: 'Recalage arrêté (trop de pas)',
  trop_long: 'Recalage arrêté (trop long)',
};
export const TITRES_ETATS = {
  repos: 'Prêt', observation: 'Le robot regarde la mire', correction: 'Correction de la position sur la carte',
  placement: 'Le robot se place', verification: 'Vérification', fini: 'Recalé', echec: 'Échec', refuse: 'Refusé',
  annule: 'Annulé',
};
export const DECLENCHEURS = { arrivee: 'à l\'arrivée', retour: 'au retour à l\'accueil', manuel: 'à la main' };

// État du module : dernier /recalage/etat reçu, abonnés, fenêtre ouverte
const memoire = { etat: null, abonnes: [], fenetre: null, points: [], desabonnerDirect: null };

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
  return nom ? texte + ' · ' + nom : texte;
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

// Le genre d'un état pour les couleurs : ok, en-cours, attention (refusé, annulé), probleme (échec), aucun
export function genreRecalage(etat) {
  if (!etat) return 'aucun';
  if (enCours(etat)) return 'en-cours';
  if (etat.etat === 'fini') return 'ok';
  if (etat.etat === 'echec') return 'probleme';
  if (etat.etat === 'refuse' || etat.etat === 'annule') return 'attention';
  return 'aucun';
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
    memoire.desabonnerDirect = abonner((direct) => recevoirRecalage(direct ? direct.recalage : null));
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
  f.racine.remove();
  if (f.avant && f.avant.focus && document.contains(f.avant)) {
    try {
      f.avant.focus();
    } catch (e) {
      // l'élément n'accepte plus le focus : rien de grave
    }
  }
}

function dessinerRetour(f, texte, genre) {
  f.retour.hidden = !texte;
  f.retour.textContent = texte || '';
  f.retour.setAttribute('data-genre', genre || 'info');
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
  f.racine.setAttribute('data-etat', frais ? etat.etat : 'absent');
  f.bandeau.textContent = '';
  f.bandeau.appendChild(pastille(genre));
  const textes = el('div', 'recalage-bandeau-textes');
  const titre = el('strong', 'recalage-bandeau-titre', frais ? (resumeRecalage(etat) || TITRES_ETATS[etat.etat])
    : 'Le recalage ne tourne pas');
  titre.setAttribute('data-role', 'recalage-titre');
  textes.appendChild(titre);
  const message = el('p', 'recalage-bandeau-message', frais ? etat.message
    : 'Il démarre avec la navigation quand l\'étage a au moins une mire (Placer › Mire ArUco).');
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
  f.recaler.disabled = !frais || courant || f.occupe;
  f.annuler.disabled = !courant || f.occupe;
  f.choix.disabled = !frais || courant || f.occupe;
  f.recaler.title = !frais ? 'Lancez la navigation : le recalage démarre avec elle'
    : (courant ? 'Un recalage est déjà en cours' : 'Le robot regarde la mire du point et se recale');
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
  const etiquette = el('label', 'recalage-choix');
  etiquette.appendChild(el('span', '', 'Point'));
  const choix = el('select', 'champ recalage-point');
  choix.setAttribute('data-role', 'recalage-point');
  etiquette.appendChild(choix);
  pied.appendChild(etiquette);
  const boutons = el('div', 'recalage-boutons');
  const annuler = el('button', 'bouton recalage-annuler', 'Annuler');
  annuler.type = 'button';
  annuler.setAttribute('data-role', 'annuler-recalage');
  annuler.title = 'Arrête le recalage en cours : le robot s\'arrête et ne repart pas seul';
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
    desabonner: () => {}, clavier: null };
  f.clavier = (ev) => {
    if (ev.key === 'Escape' && !fenetreOuverte()) fermerFenetre();
  };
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
