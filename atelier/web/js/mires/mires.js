// Les mires ArUco des points dans l'Atelier (vague 7, sections 14.2, 14.3 et 14.7 du plan) : module de l'agent
// ArUco.
//
// Une mire est une feuille A4 imprimée (un seul grand marqueur ArUco DICT_4X4_50) posée à côté d'un point, au sol ou
// collée au mur : le robot la regarde avec la caméra de sa tête pour se recaler en arrivant. Le champ facultatif
// « mire » d'une salle de salles.yaml (atelier.lieu.mires) :
//   {numero, cote_mm, montage: sol|mur, pose: {x, y, theta}, hauteur_m, arret: libre|lie, distance_m, sens: face|dos}
// theta : au sol, le sens de la flèche imprimée (le robot qui regarde la mire regarde dans ce sens) ; au mur, la
// normale qui sort du mur (le robot regarde dans le sens opposé). Arrêt « libre » : le point garde sa pose ; arrêt
// « lié » : la pose du point se déduit de la mire (poseArriveeLiee) ; au sol, 0 m = le robot se pose sur la mire.
//
// Contrat :
//   prochainNumero(salles) → numéro | null          le plus petit numéro permis libre (comme prochain_numero)
//   mireParDefaut(salle, salles) → mire              au sol, à 0,8 m devant le point, 150 mm, arrêt libre (null si
//                                                    les 44 numéros sont pris)
//   poseArretLiee(mire), poseArriveeLiee(mire) → {x, y, theta}   (comme pose_arret_liee, pose_arrivee_liee)
//   appliquerArretLie(salle) → salle                 copie dont la pose suit sa mire liée (avant PUT …/salles)
//   urlPdfMires(lieu, salle?) → texte                /api/lieux/<lieu>/mires.pdf ou …/mires/<salle>.pdf
//   commandeMire(nom, outils)                        commandes « mire » et « imprimer-mires » de l'écran Salles
//       (outils : {lieu, choisi, coque, carte3d, salles, modifier(f), outil, choisirOutil(nom), modifie(),
//       enregistrer() → promesse vrai/faux}) :
//       « mire » : la mire du point choisi (ajout s'il n'en a pas, puis l'outil de placement dans la carte 3D et le
//       plan 2D) ; « imprimer-mires » : ouvre le PDF des mires du lieu dans un nouvel onglet (après avoir enregistré
//       les changements en cours : le PDF se fait depuis les fichiers) ;
//   panneauMire(element, salle, outils) → {rafraichir(salle), detruire()}
//       le bloc « Mire ArUco » du panneau d'un point ([data-role=panneau-mire]) : numéro, côté (mm), montage,
//       x, y, orientation, hauteur (mur), arrêt libre ou lié, distance, sens, « Imprimer sa mire », « Recaler
//       maintenant », le dernier recalage sur cette mire.
// En plus : mireComplete, posesDeLaMire, approcheAveugle, poseCible, cellulesMarqueur (motif 6 × 6, 1 = noir),
// changerMontage (sol ↔ mur en gardant la place du robot), refusMire (la phrase d'un refus), texteArret,
// demanderBlocMire(salle) (l'arbre : le bloc s'ouvre au prochain affichage du point), iconeMire2D (plan 2D),
// recalagePossible et dernierRecalageDe (/ws/etat), oublierMires (après un enregistrement : le bloc relit GET …/mires
// pour dire si la caméra de la tête voit la mire depuis le point).
// Les fonctions pures sont comparées à atelier.lieu.mires par atelier/tests/test_mires_js.py. Textes simples ; aucune
// donnée insérée en HTML (textContent, value).

import { api } from '../api.js';
import { icone } from '../coque/icones.js';
import { abonner } from '../direct.js';
import * as F from '../formulaire.js';

export const NUMEROS_RESERVES = [13, 14, 15, 16, 17, 18];
export const NUMEROS_PERMIS = Array.from({ length: 50 }, (v, i) => i).filter((n) => NUMEROS_RESERVES.indexOf(n) < 0);
export const COTE_DEFAUT_MM = 150;
export const COTE_MIN_MM = 50;
export const COTE_MAX_MM = 180;
export const DISTANCE_DEVANT_POINT_M = 0.8;
export const DISTANCE_ARRET_DEFAUT_M = 0.8;
export const DISTANCE_ARRET_MAX_M = 3;
export const DISTANCE_MUR_MIN_M = 0.6;
export const DISTANCE_VUE_MIN_SOL_M = 0.6;
export const DISTANCE_OBSERVATION_M = 0.8;
export const HAUTEUR_MUR_DEFAUT_M = 0.4;
export const HAUTEUR_MUR_MIN_M = 0.1;
export const HAUTEUR_MUR_MAX_M = 1.5;
export const MONTAGES = ['sol', 'mur'];
export const ARRETS = ['libre', 'lie'];
export const SENS_ARRET = ['face', 'dos'];
export const MIRE_DEFAUT = { cote_mm: COTE_DEFAUT_MM, montage: 'sol', hauteur_m: HAUTEUR_MUR_DEFAUT_M, arret: 'libre',
  distance_m: DISTANCE_ARRET_DEFAUT_M, sens: 'face' };
export const DISTANCE_MANUELLE_MAX_M = 1.5;     // « Recaler maintenant » : robot à moins de tant de la pose d'arrivée
export const ETATS_RECALAGE_EN_COURS = ['observation', 'correction', 'placement', 'verification'];
// La phrase du contrat (atelier.lieu.mires.regles_mires) pour une mire murale liée trop près
export const MESSAGE_MUR_TROP_PRES = 'Une mire murale demande un arrêt à 0,6 m au moins (le robot ne doit pas '
  + 'foncer dans le mur).';
// Dos à une mire murale : le robot arrive face à elle, puis fait demi-tour sur place (contrat : distance_arret_min)
export const MESSAGE_MUR_DOS_TROP_PRES = 'Dos à une mire murale, l\'arrêt se fait à 0,8 m au moins (le robot arrive '
  + 'face à la mire, puis fait demi-tour sur place) : augmentez la distance, ou choisissez « face à la mire ».';
// Ce qu'on dit quand le montage change : où poser la feuille, et le sens de sa flèche (revue de la vague 7)
export const MESSAGE_PASSE_AU_MUR = 'Mire au mur : glissez-la contre un mur ; sa flèche sort du mur, le robot lui '
  + 'fait face.';
export const MESSAGE_PASSE_AU_SOL = 'Mire au sol : posez-la à plat près du point, sa flèche dans le sens du robot.';
// Motif des 50 marqueurs (recopié d'atelier.lieu.mires.BITS_DICT_4X4_50) : 16 bits ligne par ligne, 1 = blanc
export const BITS_DICT_4X4_50 = [
  46386, 3994, 13101, 39238, 21662, 31181, 40494, 50418, 65242, 53078, 63889, 4519, 3767, 10767, 9393,
  9790, 18021, 26112, 27742, 30383, 34443, 45099, 52437, 56706, 65095, 38001, 44260, 42324, 8483, 13423,
  17429, 22450, 40655, 61643, 2222, 2345, 6261, 1279, 3574, 7258, 5912, 10792, 12940, 14514, 9448, 12011,
  11583, 19300, 20526, 20499];

const NOMS_MONTAGES = { sol: 'Au sol (à plat)', mur: 'Au mur (verticale)' };
const NOMS_ARRETS = { libre: 'Le point garde sa place', lie: 'Le robot s\'arrête par rapport à la mire' };
const NOMS_SENS = { face: 'face à la mire', dos: 'dos à la mire' };

// ---------------------------------------------------------------- petits outils

function copie(v) {
  return v === undefined ? undefined : JSON.parse(JSON.stringify(v));
}

function angle(a) {
  const r = Math.atan2(Math.sin(a), Math.cos(a));
  return r === -Math.PI ? Math.PI : r;
}

function arrondi(v, decimales) {
  const k = Math.pow(10, decimales);
  return Math.round(v * k) / k;
}

// Nombre à la française : 0,80 ; 21,5
export function nombre(v, decimales) {
  const d = decimales === undefined ? 2 : decimales;
  const t = Number(v).toFixed(d);
  return (Number(t) === 0 ? Math.abs(Number(t)).toFixed(d) : t).replace('.', ',');
}

export function degres(theta) {
  const d = Math.round(angle(theta) * 180 / Math.PI);
  return d === -180 ? 180 : d;
}

function pose(p) {
  return { x: Number(p.x), y: Number(p.y), theta: Number(p.theta) };
}

// ---------------------------------------------------------------- format et numéros

export function mireComplete(mire) {
  return Object.assign(copie(MIRE_DEFAUT), copie(mire || {}));
}

export function numerosUtilises(salles) {
  return (salles || []).filter((s) => s && s.mire && s.mire.numero !== undefined).map((s) => Number(s.mire.numero));
}

export function prochainNumero(salles) {
  const pris = numerosUtilises(salles);
  const n = NUMEROS_PERMIS.find((k) => pris.indexOf(k) < 0);
  return n === undefined ? null : n;
}

export function numerosLibres(salles) {
  const pris = numerosUtilises(salles);
  return NUMEROS_PERMIS.filter((k) => pris.indexOf(k) < 0);
}

export function mireParDefaut(salle, salles) {
  const numero = prochainNumero((salles || []).filter((s) => s.id !== salle.id));
  if (numero === null) return null;
  const p = pose(salle.pose);
  return { numero: numero, cote_mm: COTE_DEFAUT_MM, montage: 'sol',
    pose: { x: arrondi(p.x + DISTANCE_DEVANT_POINT_M * Math.cos(p.theta), 3),
      y: arrondi(p.y + DISTANCE_DEVANT_POINT_M * Math.sin(p.theta), 3), theta: arrondi(p.theta, 4) },
    arret: 'libre' };
}

// ---------------------------------------------------------------- poses liées à la mire

function regard(m) {
  const t = Number(m.pose.theta);
  return angle(m.montage === 'sol' ? t : t + Math.PI);
}

function surLAxe(m, distance) {
  const p = pose(m.pose);
  const signe = m.montage === 'sol' ? -1 : 1;
  return [p.x + signe * distance * Math.cos(p.theta), p.y + signe * distance * Math.sin(p.theta)];
}

export function poseArretLiee(mire) {
  const m = mireComplete(mire);
  const q = surLAxe(m, Number(m.distance_m));
  const cap = m.sens === 'face' ? regard(m) : angle(regard(m) + Math.PI);
  return { x: arrondi(q[0], 4), y: arrondi(q[1], 4), theta: arrondi(cap, 4) };
}

export function poseArriveeLiee(mire) {
  const m = mireComplete(mire);
  const d = Number(m.distance_m);
  if (m.sens === 'face' && (m.montage === 'mur' || d >= DISTANCE_VUE_MIN_SOL_M)) return poseArretLiee(m);
  const q = surLAxe(m, Math.max(d, DISTANCE_OBSERVATION_M));
  return { x: arrondi(q[0], 4), y: arrondi(q[1], 4), theta: arrondi(regard(m), 4) };
}

export function approcheAveugle(mire) {
  const a = poseArriveeLiee(mire);
  const b = poseArretLiee(mire);
  return arrondi(Math.hypot(a.x - b.x, a.y - b.y), 4);
}

export function poseCible(salle) {
  if (salle.mire && mireComplete(salle.mire).arret === 'lie') return poseArretLiee(salle.mire);
  return pose(salle.pose);
}

export function appliquerArretLie(salle) {
  const s = copie(salle);
  if (s && s.mire && mireComplete(s.mire).arret === 'lie') s.pose = poseArriveeLiee(s.mire);
  return s;
}

export function posesDeLaMire(salle) {
  if (!salle || !salle.mire) return null;
  const m = mireComplete(salle.mire);
  if (m.arret === 'lie') {
    return { arrivee: poseArriveeLiee(m), arret: poseArretLiee(m), cible: poseArretLiee(m), aveugle_m: approcheAveugle(m) };
  }
  const p = pose(salle.pose);
  return { arrivee: p, arret: p, cible: p, aveugle_m: 0 };
}

// La distance d'arrêt lié la plus petite permise (m), comme atelier.lieu.mires.distance_arret_min : 0 au sol ; au
// mur 0,6 m face à la mire et 0,8 m dos à elle
export function distanceArretMin(mire) {
  const m = mireComplete(mire);
  if (m.montage !== 'mur') return 0;
  return m.sens === 'dos' ? DISTANCE_OBSERVATION_M : DISTANCE_MUR_MIN_M;
}

// Remonte la distance d'un arrêt lié à son minimum s'il le faut ; la phrase à montrer, ou null
function remonterDistance(brute) {
  const m = mireComplete(brute);
  const mini = distanceArretMin(m);
  if (m.arret !== 'lie' || Number(m.distance_m) >= mini - 1e-9) return null;
  brute.distance_m = mini;
  return 'La distance d\'arrêt passe à ' + nombre(mini, 1) + ' m. '
    + (m.sens === 'dos' ? MESSAGE_MUR_DOS_TROP_PRES : MESSAGE_MUR_TROP_PRES);
}

// Sol ↔ mur : theta change de sens (au sol, la flèche ; au mur, la normale) pour que le robot garde sa place et son
// cap ; une mire murale liée passe à sa distance minimale (0,6 m, ou 0,8 m dos à la mire). {mire, message}
export function changerMontage(mire, montage) {
  const r = copie(mire);
  if (MONTAGES.indexOf(montage) < 0 || mireComplete(r).montage === montage) return { mire: r, message: null };
  r.montage = montage;
  r.pose.theta = arrondi(angle(Number(r.pose.theta) + Math.PI), 4);
  const message = remonterDistance(r);
  return { mire: r, message: message };
}

// Face ↔ dos : dos à une mire murale, la distance passe à 0,8 m au moins. {mire, message}
export function changerSens(mire, sens) {
  const r = copie(mire);
  if (SENS_ARRET.indexOf(sens) < 0) return { mire: r, message: null };
  r.sens = sens;
  return { mire: r, message: remonterDistance(r) };
}

// La phrase d'un refus pour la mire d'une salle (null : acceptée) : numéro, côté, hauteur, distance, mur trop près
export function refusMire(salles, salle, mire) {
  const m = mireComplete(mire);
  const n = Number(m.numero);
  const autres = (salles || []).filter((s) => s.id !== salle.id);
  const libre = prochainNumero(autres);
  if (!Number.isInteger(n) || n < 0 || n > 49) return 'Le numéro d\'une mire va de 0 à 49.';
  if (NUMEROS_RESERVES.indexOf(n) >= 0) {
    return 'Les numéros 13 à 18 sont réservés (la mire « origine » de g1-mire)'
      + (libre !== null ? ' : prenez le numéro ' + libre + '.' : '.');
  }
  const deja = autres.find((s) => s.mire && Number(s.mire.numero) === n);
  if (deja) {
    return 'La mire n° ' + n + ' est déjà celle de « ' + deja.nom + ' » : chaque mire a un numéro différent'
      + (libre !== null ? ' (le plus petit libre : ' + libre + ').' : '.');
  }
  const cote = Number(m.cote_mm);
  if (!(cote >= COTE_MIN_MM && cote <= COTE_MAX_MM)) {
    return 'Le côté du carré noir va de 50 à 180 mm (mesuré sur la feuille imprimée).';
  }
  const h = Number(m.hauteur_m);
  if (!(h >= HAUTEUR_MUR_MIN_M - 1e-9 && h <= HAUTEUR_MUR_MAX_M + 1e-9)) {
    return 'La hauteur du centre de la mire va de 10 à 150 cm.';
  }
  const d = Number(m.distance_m);
  if (!(d >= 0 && d <= DISTANCE_ARRET_MAX_M)) return 'La distance d\'arrêt va de 0 à 3 m.';
  if (m.montage === 'mur' && m.arret === 'lie' && d < DISTANCE_MUR_MIN_M - 1e-9) return MESSAGE_MUR_TROP_PRES;
  if (m.arret === 'lie' && d < distanceArretMin(m) - 1e-9) return MESSAGE_MUR_DOS_TROP_PRES;
  return null;
}

// Où le robot s'arrête, en une phrase (comme le PDF)
export function texteArret(mire) {
  const m = mireComplete(mire);
  if (m.arret !== 'lie') return 'Le robot s\'arrête au point ; la mire lui sert de repère pour se recaler.';
  const d = Number(m.distance_m);
  if (m.montage === 'sol' && d < 0.005) {
    return 'Le robot s\'arrête sur la mire, ' + (m.sens === 'face' ? 'tourné comme la flèche.' : 'tourné à l\'opposé de la flèche.');
  }
  return 'Le robot s\'arrête à ' + nombre(d) + ' m de la mire, ' + (m.sens === 'face' ? 'face à elle.' : 'dos à elle.');
}

// La phrase courte du bloc : « Au sol, 0,80 m devant le point » ; « Au mur, à 40 cm du sol »
export function texteMontage(salle) {
  const m = mireComplete(salle.mire);
  const p = pose(salle.pose);
  const q = pose(m.pose);
  const d = Math.hypot(q.x - p.x, q.y - p.y);
  let ou = 'sur le point';
  if (d >= 0.05) {
    const a = angle(Math.atan2(q.y - p.y, q.x - p.x) - p.theta) * 180 / Math.PI;
    if (Math.abs(a) <= 45) ou = nombre(d) + ' m devant le point';
    else if (Math.abs(a) >= 135) ou = nombre(d) + ' m derrière le point';
    else ou = nombre(d) + ' m ' + (a > 0 ? 'à gauche du point' : 'à droite du point');
  }
  return m.montage === 'sol' ? 'Au sol, ' + ou : 'Au mur, à ' + Math.round(Number(m.hauteur_m) * 100) + ' cm du sol, '
    + ou;
}

// ---------------------------------------------------------------- motif du marqueur

export function bitsMarqueur(numero) {
  const v = BITS_DICT_4X4_50[numero];
  const lignes = [];
  for (let l = 0; l < 4; l++) {
    const ligne = [];
    for (let c = 0; c < 4; c++) ligne.push((v >> (15 - 4 * l - c)) & 1);
    lignes.push(ligne);
  }
  return lignes;
}

// 6 × 6 cellules, bord compris, 1 = noir (comme cellules_marqueur)
export function cellulesMarqueur(numero) {
  const n = Number(numero);
  if (!Number.isInteger(n) || n < 0 || n > 49) return null;
  const bits = bitsMarqueur(n);
  const lignes = [];
  for (let l = 0; l < 6; l++) {
    const ligne = [];
    for (let c = 0; c < 6; c++) ligne.push(l === 0 || l === 5 || c === 0 || c === 5 ? 1 : 1 - bits[l - 1][c - 1]);
    lignes.push(ligne);
  }
  return lignes;
}

// ---------------------------------------------------------------- adresses

export function urlPdfMires(lieu, salle) {
  return '/api/lieux/' + encodeURIComponent(lieu) + (salle ? '/mires/' + encodeURIComponent(salle) + '.pdf'
    : '/mires.pdf');
}

// Ouvre le PDF dans un nouvel onglet (window.open : jamais de fenêtre du navigateur à part, un onglet)
function ouvrirPdf(url, coque) {
  let w = null;
  try {
    w = window.open(url, '_blank');
  } catch (e) {
    w = null;
  }
  if (w === null && coque && coque.message) {
    coque.message('Le navigateur a bloqué l\'onglet du PDF : autorisez les fenêtres de l\'Atelier, ou ouvrez ' + url,
      'avertissement');
  }
  return w;
}

// Le PDF se fait depuis les fichiers enregistrés : avec des changements en cours, on enregistre d'abord (✓), puis on
// l'ouvre (le clic vient de l'utilisateur : le navigateur laisse ouvrir l'onglet juste après) ; rien si
// l'enregistrement est refusé (le message de l'écran dit pourquoi)
function imprimer(url, o) {
  const coque = o.coque || { message: () => {} };
  if (o.modifie && o.modifie() && o.enregistrer) {
    return Promise.resolve(o.enregistrer()).then((fait) => (fait ? ouvrirPdf(url, coque) : null));
  }
  return ouvrirPdf(url, coque);
}

// ---------------------------------------------------------------- l'arbre : ouvrir le bloc d'un point

let blocDemande = null;

// L'arbre (« Mire n° 5 ») : au prochain affichage du panneau de ce point, son bloc « Mire ArUco » s'ouvre et se
// montre
export function demanderBlocMire(idSalle) {
  blocDemande = idSalle === undefined || idSalle === null ? null : String(idSalle);
}

// ---------------------------------------------------------------- commandes de l'écran Salles

export function commandeMire(nom, outils) {
  const o = outils || {};
  const coque = o.coque || { message: () => {} };
  const salles = o.salles || [];
  if (nom === 'imprimer-mires') {
    if (!salles.some((s) => s.mire)) {
      coque.message('Ce lieu n\'a pas encore de mire : choisissez un point, puis « Mire ArUco » (ou « Ajouter une '
        + 'mire » dans son panneau).', 'info');
      return null;
    }
    return imprimer(urlPdfMires(o.lieu), o);
  }
  if (nom !== 'mire') return null;
  const s = salles.find((x) => x.id === o.choisi) || null;
  // le ruban garde l'outil d'avant si la commande ne mène à rien
  const garder = () => { if (coque.activer) coque.activer(o.outil && o.outil !== 'choisir' ? o.outil : null); };
  if (!s) {
    coque.message('Choisissez d\'abord un point (cliquez sur une salle ou sur l\'accueil), puis « Mire ArUco ».', 'info');
    garder();
    return null;
  }
  if (o.outil === 'mire') {
    if (o.choisirOutil) o.choisirOutil('choisir');
    return null;
  }
  if (!s.mire) {
    const m = ajouterMire(s, o);
    if (!m) {
      garder();
      return null;
    }
  }
  if (o.choisirOutil) o.choisirOutil('mire');
  return s.mire;
}

// Ajoute la mire par défaut à un point (au sol, à 0,8 m devant, le plus petit numéro libre) ; null si impossible
function ajouterMire(s, o) {
  const coque = o.coque || { message: () => {} };
  const m = mireParDefaut(s, o.salles || []);
  if (!m) {
    coque.message('Les 44 numéros de mire sont déjà pris dans ce lieu : retirez une mire d\'un autre point.', 'erreur');
    return null;
  }
  o.modifier(() => { s.mire = m; });
  coque.message('Mire n° ' + m.numero + ' ajoutée au sol, 0,8 m devant « ' + s.nom + ' ». Glissez-la pour la déplacer, '
    + 'sa poignée pour la tourner ; puis « Imprimer sa mire ».', 'succes');
  return m;
}

// ---------------------------------------------------------------- le bloc « Mire ArUco » du panneau d'un point

// GET …/mires, gardé une seconde et demie (le panneau se redessine à chaque changement)
const cacheMires = { lieu: null, quand: 0, promesse: null };

function lireMires(lieu) {
  const t = Date.now();
  if (cacheMires.lieu !== lieu || t - cacheMires.quand > 1500 || !cacheMires.promesse) {
    cacheMires.lieu = lieu;
    cacheMires.quand = t;
    cacheMires.promesse = api.lire('/api/lieux/' + encodeURIComponent(lieu) + '/mires');
  }
  return cacheMires.promesse;
}

// Après un enregistrement : la prochaine lecture de GET …/mires repart du serveur
export function oublierMires() {
  cacheMires.promesse = null;
}

function heure(texte) {
  const d = new Date(texte);
  if (isNaN(d.getTime())) return '';
  const z = (n) => ('0' + n).slice(-2);
  return z(d.getHours()) + ' h ' + z(d.getMinutes());
}

// Le dernier recalage de ce point dans /recalage/etat (le recalage fini en cours, ou « dernier ») ; null sinon
export function dernierRecalageDe(etat, idSalle) {
  if (!etat || !idSalle) return null;
  if (etat.etat === 'fini' && etat.salle === idSalle && etat.precision) {
    return { precision: etat.precision, fin: etat.temps || null, etat: 'fini' };
  }
  const d = etat.dernier;
  if (d && d.salle === idSalle) return { precision: d.precision || null, fin: d.fin || null, etat: d.etat, probleme: d.probleme };
  return null;
}

// « Recaler maintenant » possible ? {ok, raison} d'après /ws/etat : navigation lancée, robot près de la pose
// d'arrivée du point, aucun recalage en cours
export function recalagePossible(direct, salle) {
  const d = direct || {};
  const lancee = !!(d.mode || (d.simulation && d.simulation.en_cours));
  if (!lancee) return { ok: false, raison: 'Lancez d\'abord la navigation (ou la simulation).' };
  const r = d.recalage;
  if (r && ETATS_RECALAGE_EN_COURS.indexOf(r.etat) >= 0 && (r.age_recu_s === undefined || r.age_recu_s < 2)) {
    return { ok: false, raison: 'Un recalage est déjà en cours.' };
  }
  const robot = d.robot;
  const p = posesDeLaMire(salle);
  if (!robot || typeof robot.x !== 'number' || !p) return { ok: false, raison: 'La position du robot n\'est pas connue.' };
  const ecart = Math.hypot(robot.x - p.arrivee.x, robot.y - p.arrivee.y);
  if (ecart > DISTANCE_MANUELLE_MAX_M) {
    return { ok: false, raison: 'Le robot est à ' + nombre(ecart, 1) + ' m du point : amenez-le d\'abord (Y aller).' };
  }
  return { ok: true, raison: null };
}

export function panneauMire(element, salle, outils) {
  const o = outils || {};
  const coque = o.coque || { message: () => {} };
  const bloc = F.el('section', 'section-panneau bloc-mire');
  bloc.setAttribute('data-role', 'panneau-mire');
  const titre = F.el('h3', 'panneau-titre bloc-mire-titre');
  titre.appendChild(F.el('span', 'bloc-mire-icone'));
  titre.appendChild(F.el('span', '', 'Mire ArUco'));
  bloc.appendChild(titre);
  element.appendChild(bloc);
  const champs = {};
  let desabonner = null;
  let boutonRecaler = null;
  let ligneDernier = null;
  let refus = null;

  if (blocDemande !== null && blocDemande === String(salle.id)) {
    blocDemande = null;
    bloc.classList.add('bloc-mire-montre');
    setTimeout(() => {
      try {
        bloc.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
      } catch (e) {
        bloc.scrollIntoView();
      }
    }, 0);
  }

  if (!salle.mire) {
    F.paragraphe(bloc, 'Une feuille imprimée, posée près du point (au sol ou au mur) : le robot la regarde en arrivant '
      + 'pour se recaler, comme un « homing ».', 'panneau-note');
    const b = F.bouton(bloc, 'Ajouter une mire', () => ajouterMire(salle, o), 'bouton bouton-principal bouton-ajouter-mire');
    b.setAttribute('data-role', 'ajouter-mire');
    b.title = 'Au sol, à 0,8 m devant le point, le plus petit numéro libre ; vous la déplacerez ensuite.';
    return { rafraichir: () => {}, detruire: () => {} };
  }

  const m = mireComplete(salle.mire);
  const lie = m.arret === 'lie';

  // en-tête : le numéro en badge, où est la mire
  const entete = F.el('div', 'bloc-mire-entete');
  const badge = F.el('span', 'badge-mire', 'n° ' + m.numero);
  badge.setAttribute('data-role', 'badge-mire');
  entete.appendChild(badge);
  const resumePlace = F.el('span', 'bloc-mire-place', texteMontage(salle));
  resumePlace.setAttribute('data-role', 'mire-place');
  entete.appendChild(resumePlace);
  bloc.appendChild(entete);

  // le refus d'une valeur : un cadre de la couleur de l'erreur, avec son icône (DESIGN.md : un état = un cadre)
  refus = F.el('p', 'bloc-mire-refus');
  refus.setAttribute('data-role', 'mire-refus');
  refus.setAttribute('role', 'alert');
  refus.hidden = true;
  refus.appendChild(icone('alerte', 16));
  const texteRefus = F.el('span', '');
  refus.appendChild(texteRefus);

  // Applique un changement de la mire, ou le refuse (la phrase sous les champs et dans la barre d'état) ; vrai si
  // accepté
  function appliquer(change) {
    const brute = copie(salle.mire);
    change(brute);
    const r = refusMire(o.salles || [], salle, brute);
    if (r) {
      texteRefus.textContent = r;
      refus.hidden = false;
      coque.message(r, 'erreur');
      // rien n'a changé : « Enregistrer » et « Annuler » du panneau reviennent à l'état du document (la frappe les
      // avait allumés)
      if (o.apresRefus) o.apresRefus();
      return false;
    }
    refus.hidden = true;
    o.modifier(() => {
      salle.mire = brute;
      if (mireComplete(brute).arret === 'lie') salle.pose = poseArriveeLiee(brute);
    });
    return true;
  }

  function champNombre(parent, cle, libelle, valeur, options, versMire) {
    const c = F.champNombre(parent, libelle, valeur, options, (v) => {
      if (!appliquer((brute) => versMire(brute, v))) c.value = String(valeur);
    });
    c.parentNode.setAttribute('data-champ', cle);
    champs[cle] = c;
    return c;
  }

  function liste(parent, cle, libelle, valeur, choix, versMire) {
    const s = F.listeDeroulante(parent, libelle, valeur, choix, (v) => {
      if (!appliquer((brute) => versMire(brute, v))) s.value = valeur;
    });
    s.parentNode.setAttribute('data-champ', cle);
    champs[cle] = s;
    return s;
  }

  const grille = F.el('div', 'champs-mire');
  champNombre(grille, 'mire-numero', 'Numéro', m.numero, { pas: 1, min: 0, max: 49, decimales: 0 },
    (b, v) => { b.numero = Math.round(v); }).title = 'Le numéro du marqueur (0 à 49, sauf 13 à 18), unique dans le lieu.';
  champNombre(grille, 'mire-cote', 'Côté', m.cote_mm, { pas: 1, min: COTE_MIN_MM, max: COTE_MAX_MM, unite: 'mm',
    decimales: 1 }, (b, v) => { b.cote_mm = v; }).title = 'Le côté du carré noir, mesuré sur la feuille imprimée.';
  bloc.appendChild(grille);
  const ligneMontage = F.el('div', 'champs-mire champs-mire-large');
  liste(ligneMontage, 'mire-montage', 'Montage', m.montage, MONTAGES.map((k) => ({ id: k, texte: NOMS_MONTAGES[k] })),
    (b, v) => {
      const r = changerMontage(b, v);
      Object.keys(b).forEach((k) => delete b[k]);
      Object.assign(b, r.mire);
      // le montage a changé : où poser la feuille maintenant (et la distance d'arrêt remontée, s'il y a lieu)
      const consigne = mireComplete(r.mire).montage === 'mur' ? MESSAGE_PASSE_AU_MUR : MESSAGE_PASSE_AU_SOL;
      setTimeout(() => coque.message(r.message ? consigne + ' ' + r.message : consigne, 'info'), 0);
    });
  bloc.appendChild(ligneMontage);
  const place = F.el('div', 'champs-pose champs-mire-pose');
  champNombre(place, 'mire-x', 'x', m.pose.x, { pas: 0.05, unite: 'm' }, (b, v) => { b.pose.x = arrondi(v, 3); });
  champNombre(place, 'mire-y', 'y', m.pose.y, { pas: 0.05, unite: 'm' }, (b, v) => { b.pose.y = arrondi(v, 3); });
  champNombre(place, 'mire-orientation', 'Orientation', degres(m.pose.theta), { pas: 15, unite: '°', decimales: 1 },
    (b, v) => { b.pose.theta = arrondi(angle(v * Math.PI / 180), 4); }).title = m.montage === 'sol'
    ? 'Le sens de la flèche imprimée (le sens du robot) : 0° vers l\'est (la droite du plan), 90° vers le nord.'
    : 'Le sens où regarde la mire, vers la salle : 0° vers l\'est (la droite du plan), 90° vers le nord.';
  if (m.montage === 'mur') {
    champNombre(place, 'mire-hauteur', 'Hauteur', Math.round(Number(m.hauteur_m) * 1000) / 10, { pas: 5, min: 10,
      max: 150, unite: 'cm', decimales: 1 }, (b, v) => { b.hauteur_m = arrondi(v / 100, 3); }).title =
      'Hauteur du centre du carré au-dessus du sol (assez bas : la caméra de la tête regarde vers le bas).';
  }
  bloc.appendChild(place);

  // où le robot s'arrête : deux choix écrits en entier (boutons radio)
  const arret = F.el('div', 'bloc-mire-arret');
  const choixArret = F.el('div', 'champ choix-arret-mire');
  choixArret.setAttribute('data-champ', 'mire-arret');
  choixArret.setAttribute('role', 'radiogroup');
  choixArret.appendChild(F.el('span', 'champ-libelle', 'Où s\'arrête le robot ?'));
  ARRETS.forEach((k) => {
    const option = F.el('label', 'option-arret-mire');
    const r = F.el('input');
    r.type = 'radio';
    r.name = 'mire-arret-' + salle.id;
    r.value = k;
    r.checked = m.arret === k;
    r.addEventListener('change', () => {
      if (!r.checked) return;
      F.valider(() => {
        appliquer((b) => {
          b.arret = k;
          if (k === 'lie') {
            if (b.distance_m === undefined) b.distance_m = DISTANCE_ARRET_DEFAUT_M;
            if (b.sens === undefined) b.sens = 'face';
            remonterDistance(b);
          }
        });
      });
    });
    option.appendChild(r);
    option.appendChild(F.el('span', '', NOMS_ARRETS[k]));
    choixArret.appendChild(option);
  });
  champs['mire-arret'] = choixArret;
  arret.appendChild(choixArret);
  if (lie) {
    const reglages = F.el('div', 'champs-mire');
    champNombre(reglages, 'mire-distance', 'Distance', m.distance_m, { pas: 0.1, min: 0, max: DISTANCE_ARRET_MAX_M,
      unite: 'm', decimales: 2 }, (b, v) => { b.distance_m = arrondi(v, 3); }).title = m.montage === 'sol'
      ? 'Distance d\'arrêt le long de l\'axe de la mire ; 0 : le robot se pose sur la mire.'
      : 'Distance d\'arrêt devant le mur : 0,6 m au moins face à la mire, 0,8 m dos à elle.';
    liste(reglages, 'mire-sens', 'Sens', m.sens, SENS_ARRET.map((k) => ({ id: k, texte: NOMS_SENS[k] })),
      (b, v) => {
        const r = changerSens(b, v);
        Object.keys(b).forEach((k) => delete b[k]);
        Object.assign(b, r.mire);
        if (r.message) setTimeout(() => coque.message(r.message, 'info'), 0);
      });
    arret.appendChild(reglages);
  }
  const resume = F.el('p', 'panneau-note bloc-mire-resume');
  resume.setAttribute('data-role', 'mire-resume');
  const poses = posesDeLaMire(salle);
  resume.textContent = texteArret(m) + (lie && poses.aveugle_m > 0
    ? ' La navigation l\'amène à ' + nombre(Math.max(Number(m.distance_m), DISTANCE_OBSERVATION_M)) + ' m, puis il finit '
      + nombre(poses.aveugle_m) + ' m à l\'aveugle.' : '') + (lie ? ' La pose du point suit la mire.' : '');
  arret.appendChild(resume);
  bloc.appendChild(arret);
  bloc.appendChild(refus);

  // actions
  const actions = F.el('div', 'formulaire-ligne bloc-mire-actions');
  const placer = F.bouton(actions, o.outil === 'mire' ? 'Fin du placement' : 'Placer dans la carte', () => {
    if (o.choisirOutil) o.choisirOutil(o.outil === 'mire' ? 'choisir' : 'mire');
  }, 'bouton');
  placer.setAttribute('data-role', 'placer-mire');
  placer.title = 'Glisser la mire dans la carte 3D ou le plan 2D, sa poignée pour la tourner.';
  const boutonImprimer = F.bouton(actions, 'Imprimer sa mire', () => imprimer(urlPdfMires(o.lieu, salle.id), o), 'bouton');
  boutonImprimer.setAttribute('data-role', 'imprimer-mire');
  boutonImprimer.title = 'Ouvre le PDF de cette mire (une page A4) : imprimez-le à 100 % (taille réelle).';
  boutonRecaler = F.bouton(actions, 'Recaler maintenant', async () => {
    try {
      await api.envoyer('/api/recalage/recaler', { salle: salle.id });
      coque.message('Le robot regarde la mire n° ' + m.numero + ' et se replace, à petits pas.', 'info');
    } catch (e) {
      coque.message(e && e.message ? e.message : 'Le recalage n\'a pas pu partir.', 'erreur');
    }
  }, 'bouton');
  boutonRecaler.setAttribute('data-role', 'recaler-mire');
  boutonRecaler.disabled = true;
  boutonRecaler.title = 'Lancez d\'abord la navigation (ou la simulation).';
  const retirer = F.bouton(actions, 'Retirer la mire', () => {
    o.modifier(() => { delete salle.mire; });
    if (o.outil === 'mire' && o.choisirOutil) o.choisirOutil('choisir');
    coque.message('Mire retirée de « ' + salle.nom + ' » (à l\'enregistrement). Le point garde sa place.', 'info');
  }, 'bouton bouton-discret bouton-danger-discret');
  retirer.setAttribute('data-role', 'retirer-mire');
  bloc.appendChild(actions);

  // la caméra de la tête voit-elle la mire depuis la pose d'arrivée du point ? (GET …/mires : la version
  // enregistrée). Un état dans son cadre, avec son icône : réussite, avertissement, ou « enregistrez pour savoir »
  // tant que la mire affichée n'est pas celle du fichier (la réponse parlerait de l'ancienne place)
  const ligneVue = F.el('p', 'panneau-note bloc-mire-vue');
  ligneVue.setAttribute('data-role', 'mire-vue');
  ligneVue.hidden = true;
  bloc.appendChild(ligneVue);
  const ecrireVue = (etatVue, nomIcone, texte) => {
    ligneVue.textContent = '';
    ligneVue.setAttribute('data-etat', etatVue);
    ligneVue.appendChild(icone(nomIcone, 16));
    ligneVue.appendChild(F.el('span', '', texte));
    ligneVue.hidden = false;
    // la ligne arrive après le défilement vers le bloc : on le refait pour qu'elle ne reste pas sous le bord
    if (bloc.classList.contains('bloc-mire-montre')) {
      try {
        ligneVue.scrollIntoView({ block: 'nearest' });
      } catch (e) {
        ligneVue.scrollIntoView();
      }
    }
  };
  if (o.modifie && o.modifie()) {
    ecrireVue('inconnu', 'info', 'Enregistrez pour savoir si la caméra de la tête voit la mire depuis le point.');
  } else if (o.lieu) {
    lireMires(o.lieu).then((r) => {
      const x = r && (r.mires || []).find((v) => v.salle === salle.id);
      if (!x || !bloc.isConnected) return;
      if (x.visible) {
        ecrireVue('oui', 'coche', 'La caméra de la tête voit la mire depuis le point (à ' + nombre(x.distance_m, 1)
          + ' m de la caméra).');
      } else {
        ecrireVue('non', 'alerte', 'Depuis le point, la caméra de la tête ne voit pas la mire : ' + x.raison + '.');
      }
    }).catch(() => {});
  }

  ligneDernier = F.el('p', 'panneau-note bloc-mire-dernier', 'Pas encore recalé sur cette mire.');
  ligneDernier.setAttribute('data-role', 'mire-dernier-recalage');
  bloc.appendChild(ligneDernier);

  function direct(d) {
    const possible = recalagePossible(d, salle);
    boutonRecaler.disabled = !possible.ok;
    boutonRecaler.title = possible.ok ? 'Le robot regarde la mire et se replace dessus, à petits pas.' : possible.raison;
    const dernier = dernierRecalageDe(d && d.recalage, salle.id);
    if (!dernier) {
      ligneDernier.textContent = 'Pas encore recalé sur cette mire.';
    } else if (dernier.etat === 'fini' && dernier.precision) {
      ligneDernier.textContent = 'Dernier recalage : à ' + Math.round(Number(dernier.precision.m) * 100) + ' cm et '
        + nombre(dernier.precision.deg, 0) + '° de sa place' + (dernier.fin ? ', à ' + heure(dernier.fin) : '') + '.';
    } else {
      ligneDernier.textContent = 'Dernier recalage : ' + ({ echec: 'pas fait', refuse: 'refusé', annule: 'annulé' }[dernier.etat]
        || dernier.etat) + (dernier.fin ? ', à ' + heure(dernier.fin) : '') + '.';
    }
  }
  try {
    desabonner = abonner(direct);
  } catch (e) {
    desabonner = null;
  }

  return {
    // pendant un glissé dans la carte : les champs suivent sans tout redessiner
    rafraichir: (s) => {
      if (!s || !s.mire) return;
      const q = mireComplete(s.mire);
      const ecrire = (cle, v) => {
        if (champs[cle] && document.activeElement !== champs[cle]) champs[cle].value = String(v);
      };
      ecrire('mire-x', arrondi(q.pose.x, 3));
      ecrire('mire-y', arrondi(q.pose.y, 3));
      ecrire('mire-orientation', Math.round(degres(q.pose.theta) * 10) / 10);
      resumePlace.textContent = texteMontage(s);
    },
    detruire: () => {
      if (desabonner) desabonner();
      desabonner = null;
    },
  };
}

// ---------------------------------------------------------------- plan 2D

// De quel côté d'un point écrire son nom dans le plan 2D ('right', 'top' ou 'left', les mots de Leaflet) : à droite,
// sauf quand sa mire est de ce côté-là (à l'est du point, à 45° près) : dessinée par-dessus les noms, elle en cacherait
// le début (l'accueil du lycée démo, tourné vers l'est, avec sa mire à 0,8 m devant lui). Le nom passe alors au-dessus
// du point (il y tient même près du bord gauche du plan) ; à gauche si la mire monte vers le nord (elle toucherait le
// nom écrit au-dessus).
export function coteEtiquette(salle) {
  const p = salle && salle.pose;
  const m = salle && salle.mire && salle.mire.pose;
  if (!p || !m) return 'right';
  const dx = Number(m.x) - Number(p.x);
  const dy = Number(m.y) - Number(p.y);
  if (!(dx > 0 && Math.abs(dy) <= dx)) return 'right';
  return dy <= 0.05 * dx ? 'top' : 'left';
}

// Le décalage (en pixels d'écran) qui écarte le nom du rond du point, selon le côté choisi par coteEtiquette.
export function decalageEtiquette(cote) {
  if (cote === 'top') return [0, -14];
  return cote === 'left' ? [-14, 0] : [14, 0];
}

// Icône Leaflet d'une mire (window.L) : un petit carré noir et blanc tourné de theta (la flèche au sol, la normale au
// mur), son numéro dessous. Construite en éléments (aucune donnée insérée en HTML).
export function iconeMire2D(mire, classes) {
  const m = mireComplete(mire);
  const L = window.L;
  const racine = document.createElement('div');
  racine.className = 'mire-2d-corps';
  const carre = document.createElement('div');
  carre.className = 'mire-2d-carre mire-2d-' + m.montage;
  carre.style.transform = 'rotate(' + (-Number(m.pose.theta) * 180 / Math.PI) + 'deg)';
  const motif = cellulesMarqueur(m.numero) || [];
  const grille = document.createElement('div');
  grille.className = 'mire-2d-motif';
  motif.forEach((ligne) => ligne.forEach((v) => {
    const c = document.createElement('span');
    if (v) c.className = 'noir';
    grille.appendChild(c);
  }));
  carre.appendChild(grille);
  const fleche = document.createElement('span');
  fleche.className = 'mire-2d-fleche';
  carre.appendChild(fleche);
  racine.appendChild(carre);
  const numero = document.createElement('span');
  numero.className = 'mire-2d-numero';
  numero.textContent = 'n° ' + m.numero;
  racine.appendChild(numero);
  return L.divIcon({ className: 'icone-mire' + (classes ? ' ' + classes : ''), html: racine, iconSize: [20, 20],
    iconAnchor: [10, 10] });
}
