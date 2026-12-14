// Les réglages du robot dans le lieu (vague 7, sections 14.5 à 14.7 du plan) : module de l'agent Mode course.
//
// Contrat (les outils de la coque, comme js/coque/diagnostic.js : {mode, repetition, lieu, nomLieu, etage, api,
// message(texte, genre, details), confirmer(texte, options), ouvrirCommande(id)}) :
//   ouvrirReglagesRobot(outils) → promesse
//       la fenêtre « Réglages du robot » dans la page ([data-role=reglages-robot], data-ferme-echap), sous la barre
//       d'outils (elle ne couvre jamais l'ARRÊT) : trois blocs,
//       « Marche » (case [data-role=reglage-course] : « Naviguer aussi en mode course (choisi à la
//       télécommande) », le mode du robot en ce moment [data-role=mode-robot-actuel], et s'il faut relancer la
//       navigation),
//       « Caméra de la tête » (hauteur en cm, inclinaison en degrés vers le bas, avance en cm, champ en degrés,
//       avec une petite aide pour les mesurer au mètre ruban et le calcul de l'inclinaison par une mire posée à
//       1,00 m ; [data-reglage=camera-z|camera-tangage|camera-x|camera-champ], [data-role=calculer-inclinaison])
//       et « Recalage » ([data-reglage=automatique|tolerance|ecart-max]) ;
//       ✓ Enregistrer ([data-role=enregistrer-reglages]) : PUT /api/lieux/{id}/reglages-robot {robot, recalage} ;
//       un changement compte au prochain lancement de la navigation (la fenêtre le dit) ; Annuler, ✗ et Échap la
//       ferment sans rien écrire ; le retour ([data-role=reglages-robot-retour], data-genre succes | erreur | info)
//       est un cadre de la couleur de l'état avec son icône ; une valeur refusée : son champ est marqué
//       (aria-invalid, bord rouge), montré et prend le curseur ; le sous-titre dit le nom du lieu ;
//   executer(nom, valeur, outils)
//       les commandes du ruban simulation.reglages-robot et navigation.reglages-robot (nom « reglages-robot »).
// Données : GET /api/lieux/{id}/reglages-robot (routes/reglages_robot.py). Textes simples, sans jargon ROS ; aucune
// donnée insérée en HTML (textContent, value) ; pas de fenêtre du navigateur (confirm, alert). Aucun réglage ne
// change le mode du robot : la course se choisit à la télécommande.

import { abonner } from '../direct.js';
import { fenetreOuverte } from './confirmation.js';
import { icone } from './icones.js';

// Bornes des champs de la fenêtre (unités de la fenêtre), dans celles du schéma lieu (robot, recalage). L'écart
// accepté s'arrête à 0,9 m (atelier.lieu.recalage.ECART_MAX_PLAFOND_M : sous la limite du repérage, 1,0 m ; une
// valeur plus grande ne compterait que pour 0,9 m)
export const BORNES = {
  cameraZ: [30, 200], cameraTangage: [0, 89], cameraX: [-100, 100], cameraChamp: [30, 120],
  tolerance: [2, 30], ecartMax: [0.2, 0.9],
};
// L'icône du retour, par genre (DESIGN.md : un état = un cadre de sa couleur avec son icône)
export const ICONES_RETOUR = { succes: 'coche', erreur: 'alerte', info: 'info' };
export const LIBELLES = {
  cameraZ: 'Hauteur de la caméra', cameraTangage: 'Inclinaison vers le bas', cameraX: 'Avance de la caméra',
  cameraChamp: 'Champ de vision', tolerance: 'Précision visée', ecartMax: 'Écart accepté',
};
export const UNITES = {
  cameraZ: 'cm', cameraTangage: '°', cameraX: 'cm', cameraChamp: '°', tolerance: 'cm', ecartMax: 'm',
};
export const TEXTE_COURSE = 'Naviguer aussi en mode course (choisi à la télécommande)';
export const AIDE_COURSE = 'En course, le robot marche plus souplement, fait moins de bruit et va à une allure '
  + 'correcte. Le logiciel ne change jamais son mode : choisissez la course ou la marche normale à la télécommande. '
  + 'Les danses et les chorégraphies se jouent toujours en marche normale.';
export const AIDE_CAMERA = 'Hauteur : du sol au centre de l\'objectif, au mètre ruban. Inclinaison : posez une mire '
  + 'au sol à 1,00 m devant les pieds du robot ; si elle est au centre de l\'image, l\'inclinaison vaut l\'angle dont '
  + 'la tangente est hauteur / 1,00.';
export const AIDE_RECALAGE = 'À chaque arrivée à un point qui a une mire, le robot regarde la mire et se replace à '
  + 'petits pas. Si la mire dit qu\'il est très loin d\'où il croit être, il ne bouge pas.';
export const TEXTE_PROCHAIN_LANCEMENT = 'Un changement compte au prochain lancement de la navigation.';
const DISTANCE_MIRE_CM = 100;

// État du module : la fenêtre ouverte (une seule)
const memoire = { fenetre: null };

function el(balise, classe, texte) {
  const e = document.createElement(balise);
  if (classe) e.className = classe;
  if (texte !== undefined && texte !== null) e.textContent = texte;
  return e;
}

// ---------------------------------------------------------------- fonctions pures (testées dans Firefox)

export function arrondi(x, chiffres) {
  const f = Math.pow(10, chiffres === undefined ? 1 : chiffres);
  return Math.round(x * f) / f;
}

// Nombre tapé à la française (virgule) ou à l'anglaise ; NaN s'il n'est pas lisible
export function nombreDepuisTexte(texte) {
  if (typeof texte === 'number') return texte;
  const t = String(texte === undefined || texte === null ? '' : texte).trim().replace(',', '.');
  if (!/^[-+]?(\d+\.?\d*|\.\d+)$/.test(t)) return NaN;
  return Number(t);
}

export function nombreFr(x, chiffres) {
  return String(arrondi(x, chiffres === undefined ? 1 : chiffres)).replace('.', ',');
}

// Les valeurs de la fenêtre (unités de la fenêtre) depuis les réglages complétés de GET …/reglages-robot
export function valeursFenetre(reglages) {
  const robot = (reglages && reglages.robot) || {};
  const recalage = (reglages && reglages.recalage) || {};
  const camera = robot.camera_tete || {};
  const p = camera.position || {};
  return {
    course: robot.course !== false,
    cameraZ: arrondi((p.z || 0) * 100, 1),
    cameraTangage: arrondi((p.tangage || 0) * 180 / Math.PI, 1),
    cameraX: arrondi((p.x || 0) * 100, 1),
    cameraChamp: arrondi(camera.champ_horizontal_deg || 0, 1),
    automatique: recalage.automatique !== false,
    tolerance: arrondi((recalage.tolerance_m || 0) * 100, 1),
    ecartMax: arrondi(recalage.ecart_max_m || 0, 2),
  };
}

// Les problèmes des valeurs tapées : [{cle, message}], dans l'ordre des champs (liste vide : tout va bien)
export function problemesValeurs(v) {
  const problemes = [];
  Object.keys(BORNES).forEach((cle) => {
    const x = v[cle];
    const b = BORNES[cle];
    if (typeof x !== 'number' || !isFinite(x)) {
      problemes.push({ cle: cle, message: LIBELLES[cle] + ' : un nombre est attendu.' });
    } else if (x < b[0] || x > b[1]) {
      problemes.push({ cle: cle, message: LIBELLES[cle] + ' : de ' + nombreFr(b[0], 2) + ' à ' + nombreFr(b[1], 2)
        + ' ' + UNITES[cle] + ', pas ' + nombreFr(x, 2) + '.' });
    }
  });
  return problemes;
}

// Les mêmes, en phrases seulement (liste vide : tout va bien)
export function verifierValeurs(v) {
  return problemesValeurs(v).map((p) => p.message);
}

// Le corps de PUT …/reglages-robot : la caméra complète (y, roulis, lacet, largeur et hauteur de l'image gardés),
// et les seuls champs du recalage montrés dans la fenêtre (les autres ne changent pas)
export function corpsReglages(v, reglages) {
  const robot = (reglages && reglages.robot) || {};
  const camera = JSON.parse(JSON.stringify(robot.camera_tete || {}));
  const position = Object.assign({ x: 0, y: 0, z: 1.2, roulis: 0, tangage: 0, lacet: 0 }, camera.position || {});
  position.z = arrondi(v.cameraZ / 100, 4);
  position.x = arrondi(v.cameraX / 100, 4);
  position.tangage = arrondi(v.cameraTangage * Math.PI / 180, 4);
  camera.position = position;
  camera.champ_horizontal_deg = arrondi(v.cameraChamp, 2);
  return {
    robot: { course: !!v.course, camera_tete: camera },
    recalage: { automatique: !!v.automatique, tolerance_m: arrondi(v.tolerance / 100, 4),
      ecart_max_m: arrondi(v.ecartMax, 3) },
  };
}

// L'inclinaison (degrés vers le bas) qui met au centre de l'image une mire posée au sol à distanceCm des pieds
export function inclinaisonDepuisMire(hauteurCm, distanceCm) {
  const h = nombreDepuisTexte(hauteurCm);
  const d = distanceCm === undefined ? DISTANCE_MIRE_CM : nombreDepuisTexte(distanceCm);
  if (!isFinite(h) || !isFinite(d) || h <= 0 || d <= 0) return null;
  return arrondi(Math.atan2(h, d) * 180 / Math.PI, 1);
}

// Le mode du robot en ce moment et ce que la navigation qui tourne accepte (champ maintenant de GET, ou /ws/etat)
export function phraseModeRobot(maintenant) {
  const m = maintenant || {};
  const mode = m.mode_robot;
  let phrase;
  if (!mode || mode.fsm === null || mode.fsm === undefined) {
    phrase = m.navigation ? 'Mode du robot pas encore lu.' : 'La navigation ne tourne pas : mode du robot inconnu.';
  } else if (mode.course) {
    phrase = 'En ce moment, le robot est en mode course.';
    if (m.course_acceptee === false) phrase += ' La navigation qui tourne refuse la course : il ne bouge pas.';
  } else if (mode.en_marche === false) {
    phrase = 'En ce moment, le robot n\'est pas en mode marche (' + (mode.nom || 'mode ' + mode.fsm) + ').';
  } else {
    phrase = 'En ce moment, le robot est en marche normale.';
  }
  if (m.a_relancer) phrase += ' La navigation qui tourne n\'a pas encore ce réglage : relancez-la pour qu\'il compte.';
  return phrase;
}

// Le champ maintenant tiré d'un message de /ws/etat (pont et mode de navigation), comme le donne GET
export function maintenantDepuisDirect(d, modesLieu) {
  const pont = d && d.pont;
  const mode = pont && !pont.perime ? pont.mode_robot : null;
  const modesPont = mode && Array.isArray(mode.modes_marche) && mode.modes_marche.length
    ? mode.modes_marche.slice() : null;
  const resume = mode && mode.fsm !== null && mode.fsm !== undefined
    ? { fsm: mode.fsm, nom: mode.nom, course: mode.fsm === 802, en_marche: mode.en_marche } : null;
  const trie = (l) => l.slice().sort((a, b) => a - b).join(',');
  return {
    navigation: (d && d.mode) || null, mode_robot: resume, modes_pont: modesPont,
    course_acceptee: modesPont ? modesPont.indexOf(802) >= 0 : null,
    a_relancer: !!(modesPont && Array.isArray(modesLieu) && trie(modesPont) !== trie(modesLieu)),
  };
}

// ---------------------------------------------------------------- la fenêtre

function champNombre(cle, reglage, aide) {
  const ligne = el('label', 'champ reglages-robot-champ');
  ligne.appendChild(el('span', 'champ-libelle', LIBELLES[cle]));
  const entree = document.createElement('input');
  entree.type = 'text';
  entree.inputMode = 'decimal';
  entree.setAttribute('data-reglage', reglage);
  entree.setAttribute('aria-label', LIBELLES[cle] + ' (' + UNITES[cle] + ')');
  if (aide) entree.title = aide;
  ligne.appendChild(entree);
  ligne.appendChild(el('span', 'champ-unite', UNITES[cle]));
  return { ligne: ligne, entree: entree };
}

function caseACocher(role, attribut, texte) {
  const ligne = el('label', 'champ champ-case reglages-robot-case');
  const entree = document.createElement('input');
  entree.type = 'checkbox';
  entree.setAttribute(attribut, role);
  ligne.appendChild(entree);
  ligne.appendChild(el('span', 'champ-libelle', texte));
  return { ligne: ligne, entree: entree };
}

function bloc(titre, nomIcone) {
  const section = el('section', 'reglages-robot-bloc');
  const h3 = el('h3', 'reglages-robot-bloc-titre');
  h3.appendChild(icone(nomIcone, 18));
  h3.appendChild(el('span', '', titre));
  section.appendChild(h3);
  return section;
}

function construireFenetre(outils) {
  const racine = el('section', 'reglages-robot-fenetre');
  racine.setAttribute('data-role', 'reglages-robot');
  racine.setAttribute('data-ferme-echap', '');
  racine.setAttribute('data-occupe', 'oui');
  racine.setAttribute('role', 'dialog');
  racine.setAttribute('aria-modal', 'false');
  racine.setAttribute('aria-labelledby', 'reglages-robot-titre');
  racine.tabIndex = -1;

  const entete = el('header', 'reglages-robot-entete');
  const pictogramme = el('span', 'reglages-robot-icone');
  pictogramme.appendChild(icone('reglages', 22));
  entete.appendChild(pictogramme);
  const titres = el('div', 'reglages-robot-titres');
  const h2 = el('h2', 'reglages-robot-titre', 'Réglages du robot');
  h2.id = 'reglages-robot-titre';
  titres.appendChild(h2);
  // le nom du lieu, comme dans la barre d'outils (pas son identifiant)
  const sousTitre = el('span', 'reglages-robot-sous-titre', outils.nomLieu || outils.lieu || '');
  sousTitre.setAttribute('data-role', 'reglages-robot-lieu');
  titres.appendChild(sousTitre);
  entete.appendChild(titres);
  const fermer = el('button', 'bouton-icone petit reglages-robot-fermer');
  fermer.type = 'button';
  fermer.setAttribute('data-role', 'fermer-reglages-robot');
  fermer.setAttribute('aria-label', 'Fermer');
  fermer.title = 'Fermer sans enregistrer (Échap)';
  fermer.appendChild(icone('croix', 18));
  entete.appendChild(fermer);
  racine.appendChild(entete);

  const corps = el('div', 'reglages-robot-corps');
  // Marche
  const marche = bloc('Marche', 'robot');
  const course = caseACocher('reglage-course', 'data-role', TEXTE_COURSE);
  course.entree.title = 'Le pont vers la marche accepte le mode course (802) en plus de la marche normale.';
  marche.appendChild(course.ligne);
  marche.appendChild(el('p', 'reglages-robot-aide', AIDE_COURSE));
  const modeActuel = el('p', 'reglages-robot-mode');
  modeActuel.setAttribute('data-role', 'mode-robot-actuel');
  modeActuel.setAttribute('aria-live', 'polite');
  marche.appendChild(modeActuel);
  corps.appendChild(marche);
  // Caméra de la tête
  const camera = bloc('Caméra de la tête', 'camera');
  const z = champNombre('cameraZ', 'camera-z', 'Du sol au centre de l\'objectif.');
  const tangage = champNombre('cameraTangage', 'camera-tangage',
    '0 : la caméra regarde droit devant ; 90 : vers le sol.');
  const x = champNombre('cameraX', 'camera-x', 'Distance de l\'objectif devant le centre des pieds.');
  const champ = champNombre('cameraChamp', 'camera-champ', 'Angle vu de gauche à droite par la caméra.');
  [z, tangage, x, champ].forEach((c) => camera.appendChild(c.ligne));
  const calcul = el('button', 'bouton bouton-petit reglages-robot-calcul', 'Inclinaison d\'après une mire à 1,00 m');
  calcul.type = 'button';
  calcul.setAttribute('data-role', 'calculer-inclinaison');
  calcul.title = 'La mire au sol à 1,00 m des pieds est au centre de l\'image : l\'inclinaison se déduit de la '
    + 'hauteur.';
  camera.appendChild(calcul);
  camera.appendChild(el('p', 'reglages-robot-aide', AIDE_CAMERA));
  corps.appendChild(camera);
  // Recalage
  const recalage = bloc('Recalage sur les mires', 'valider');
  const automatique = caseACocher('automatique', 'data-reglage',
    'Se recaler à chaque arrivée à un point qui a une mire');
  recalage.appendChild(automatique.ligne);
  const tolerance = champNombre('tolerance', 'tolerance',
    'Le robot se replace jusqu\'à être à moins de cette distance de sa place.');
  const ecart = champNombre('ecartMax', 'ecart-max',
    'Plus loin que cela, la mire et le repérage ne sont pas d\'accord : le robot ne bouge pas.');
  recalage.appendChild(tolerance.ligne);
  recalage.appendChild(ecart.ligne);
  recalage.appendChild(el('p', 'reglages-robot-aide', AIDE_RECALAGE));
  corps.appendChild(recalage);
  racine.appendChild(corps);

  const retour = el('div', 'reglages-robot-retour');
  retour.setAttribute('data-role', 'reglages-robot-retour');
  retour.setAttribute('aria-live', 'polite');
  retour.hidden = true;
  racine.appendChild(retour);

  const pied = el('footer', 'reglages-robot-pied');
  pied.appendChild(el('span', 'reglages-robot-note', TEXTE_PROCHAIN_LANCEMENT));
  const annuler = el('button', 'bouton', 'Annuler');
  annuler.type = 'button';
  annuler.setAttribute('data-role', 'annuler-reglages-robot');
  const enregistrer = el('button', 'bouton bouton-principal');
  enregistrer.type = 'button';
  enregistrer.setAttribute('data-role', 'enregistrer-reglages');
  enregistrer.appendChild(icone('valider', 16));
  enregistrer.appendChild(el('span', '', 'Enregistrer'));
  pied.appendChild(annuler);
  pied.appendChild(enregistrer);
  racine.appendChild(pied);

  const f = {
    racine: racine, outils: outils, reglages: null, retour: retour, modeActuel: modeActuel, enregistrer: enregistrer,
    champs: { course: course.entree, cameraZ: z.entree, cameraTangage: tangage.entree, cameraX: x.entree,
      cameraChamp: champ.entree, automatique: automatique.entree, tolerance: tolerance.entree, ecartMax: ecart.entree },
    avant: document.activeElement, clavier: null, desabonner: () => {},
  };
  f.clavier = (ev) => {
    // une confirmation ouverte au-dessus se ferme d'abord ; la coque reçoit aussi Échap (l'ARRÊT si le robot bouge)
    if (ev.key === 'Escape' && !fenetreOuverte()) fermerFenetre();
  };
  // une frappe dans un champ refusé retire sa marque (elle revient au prochain « Enregistrer » s'il est encore faux)
  corps.addEventListener('input', (ev) => {
    if (ev.target && ev.target.removeAttribute) ev.target.removeAttribute('aria-invalid');
  });
  fermer.addEventListener('click', fermerFenetre);
  annuler.addEventListener('click', fermerFenetre);
  enregistrer.addEventListener('click', () => enregistrerFenetre(f));
  calcul.addEventListener('click', () => {
    const deg = inclinaisonDepuisMire(f.champs.cameraZ.value);
    if (deg === null) {
      dessinerRetour(f, 'Tapez d\'abord la hauteur de la caméra (en cm).', 'erreur');
      return;
    }
    f.champs.cameraTangage.value = nombreFr(deg, 1);
    dessinerRetour(f, 'Inclinaison calculée : ' + nombreFr(deg, 1) + '° (mire au centre de l\'image à 1,00 m).',
      'info');
  });
  return f;
}

// Le retour : un cadre de la couleur de son genre (succes, erreur, info), son icône, le texte et la liste des refus
function dessinerRetour(f, texte, genre, erreurs) {
  const g = ICONES_RETOUR[genre] ? genre : 'info';
  f.retour.hidden = !texte;
  f.retour.textContent = '';
  f.retour.setAttribute('data-genre', g);
  if (!texte) return;
  f.retour.appendChild(icone(ICONES_RETOUR[g], 16));
  const corps = el('div', 'reglages-robot-retour-corps');
  corps.appendChild(el('p', 'reglages-robot-retour-texte', texte));
  if (erreurs && erreurs.length) {
    const liste = el('ul', 'reglages-robot-erreurs');
    erreurs.forEach((m) => liste.appendChild(el('li', '', m)));
    corps.appendChild(liste);
  }
  f.retour.appendChild(corps);
}

// Marque les champs refusés (aria-invalid, bord rouge par la feuille de style) ; cles vide : plus aucune marque.
// Le premier champ refusé est montré (la fenêtre défile) et prend le curseur.
function marquerChampsFautifs(f, cles) {
  Object.keys(BORNES).forEach((cle) => {
    const e = f.champs[cle];
    if (cles.indexOf(cle) >= 0) e.setAttribute('aria-invalid', 'true');
    else e.removeAttribute('aria-invalid');
  });
  if (!cles.length) return;
  const premier = f.champs[cles[0]];
  try {
    premier.scrollIntoView({ block: 'center' });
    premier.focus({ preventScroll: true });
  } catch (e) {
    premier.focus();
  }
  if (premier.select) premier.select();
}

function remplir(f, reglages) {
  f.reglages = reglages;
  const v = valeursFenetre(reglages);
  f.champs.course.checked = v.course;
  f.champs.automatique.checked = v.automatique;
  ['cameraZ', 'cameraTangage', 'cameraX', 'cameraChamp', 'tolerance', 'ecartMax'].forEach((cle) => {
    f.champs[cle].value = nombreFr(v[cle], cle === 'ecartMax' ? 2 : 1);
  });
  f.modeActuel.textContent = phraseModeRobot(reglages.maintenant);
  f.racine.setAttribute('data-occupe', 'non');
  marquerChampsFautifs(f, []);
}

function lireValeurs(f) {
  const v = { course: f.champs.course.checked, automatique: f.champs.automatique.checked };
  ['cameraZ', 'cameraTangage', 'cameraX', 'cameraChamp', 'tolerance', 'ecartMax'].forEach((cle) => {
    v[cle] = nombreDepuisTexte(f.champs[cle].value);
  });
  return v;
}

async function enregistrerFenetre(f) {
  if (!f.reglages) return null;
  const v = lireValeurs(f);
  const problemes = problemesValeurs(v);
  if (problemes.length) {
    dessinerRetour(f, 'Rien n\'est enregistré : corrigez ' + (problemes.length > 1 ? 'ces valeurs.' : 'cette valeur.'),
      'erreur', problemes.map((p) => p.message));
    // après le retour (il prend de la place dans la fenêtre) : le champ fautif est montré
    marquerChampsFautifs(f, problemes.map((p) => p.cle));
    return null;
  }
  marquerChampsFautifs(f, []);
  f.enregistrer.disabled = true;
  f.racine.setAttribute('data-occupe', 'oui');
  const avant = f.reglages.course;
  let r = null;
  try {
    r = await f.outils.api.ecrire('/api/lieux/' + encodeURIComponent(f.outils.lieu) + '/reglages-robot',
      corpsReglages(v, f.reglages));
  } catch (e) {
    if (memoire.fenetre === f) {
      f.enregistrer.disabled = false;
      f.racine.setAttribute('data-occupe', 'non');
      dessinerRetour(f, (e && e.message) || 'Les réglages n\'ont pas pu être enregistrés.', 'erreur',
        e && e.erreurs);
    }
    return null;
  }
  const texte = 'Réglages du robot enregistrés. ' + TEXTE_PROCHAIN_LANCEMENT
    + (r.reglages.course === avant ? '' : (r.reglages.course ? ' La course sera acceptée.'
      : ' La course sera refusée.'));
  if (f.outils.message) f.outils.message(texte, 'succes');
  if (memoire.fenetre === f) {
    f.enregistrer.disabled = false;
    remplir(f, r.reglages);
    dessinerRetour(f, texte, 'succes');
  }
  return r;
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

export function ouvrirReglagesRobot(outils) {
  const o = outils || {};
  if (!o.lieu || !o.api) {
    if (o.message) {
      o.message('Choisissez d\'abord un lieu : les réglages du robot sont propres à chaque lieu.', 'info');
    }
    return Promise.resolve(null);
  }
  if (memoire.fenetre) fermerFenetre();
  const f = construireFenetre(o);
  memoire.fenetre = f;
  document.addEventListener('keydown', f.clavier, true);
  document.body.appendChild(f.racine);
  try {
    f.racine.focus({ preventScroll: true });
  } catch (e) {
    f.racine.focus();
  }
  return o.api.lire('/api/lieux/' + encodeURIComponent(o.lieu) + '/reglages-robot').then((reglages) => {
    if (memoire.fenetre !== f) return null;
    remplir(f, reglages);
    // le mode du robot en direct (pastille du pont de /ws/etat), tant que la fenêtre est ouverte
    f.desabonner = abonner((d) => {
      if (memoire.fenetre !== f || !f.reglages) return;
      const m = maintenantDepuisDirect(d, f.reglages.modes_navigation);
      if (m.modes_pont || m.navigation) f.modeActuel.textContent = phraseModeRobot(m);
    });
    return reglages;
  }, (e) => {
    if (memoire.fenetre === f) {
      f.racine.setAttribute('data-occupe', 'non');
      f.enregistrer.disabled = true;
      dessinerRetour(f, (e && e.message) || 'Les réglages du robot n\'ont pas pu être lus.', 'erreur',
        e && e.erreurs);
    }
    return null;
  });
}

// La fenêtre est-elle ouverte ? (tests, et la coque si elle veut le savoir)
export function fenetreReglagesRobotOuverte() {
  return !!memoire.fenetre;
}

export function fermerReglagesRobot() {
  fermerFenetre();
}

export function executer(nom, valeur, outils) {
  if (nom === 'reglages-robot') return ouvrirReglagesRobot(outils);
  return null;
}
