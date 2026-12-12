// Les mires ArUco des points dans l'Atelier (vague 7, sections 14.2, 14.3 et 14.7 du plan) : module de l'agent
// ArUco. Squelette livré par l'agent Contrats : les constantes sont celles du contrat (atelier.lieu.mires), les
// fonctions existent et ne font encore rien.
//
// Contrat :
//   prochainNumero(salles) → numéro | null          le plus petit numéro permis libre (comme prochain_numero)
//   mireParDefaut(salle, salles) → mire              au sol, à 0,8 m devant le point, 150 mm, arrêt libre
//   poseArretLiee(mire), poseArriveeLiee(mire) → {x, y, theta}   (comme pose_arret_liee, pose_arrivee_liee)
//   appliquerArretLie(salle) → salle                 copie dont la pose suit sa mire liée (avant PUT …/salles)
//   urlPdfMires(lieu, salle?) → texte                /api/lieux/<lieu>/mires.pdf ou …/mires/<salle>.pdf
//   commandeMire(nom, outils)                        commandes « mire » et « imprimer-mires » de l'écran Salles
//       (outils : {lieu, choisi, coque, carte3d, plan, salles, modifier(salles)}) : « mire » : la mire du point
//       choisi (ajout, déplacement et orientation dans la carte 3D et le plan 2D) ; « imprimer-mires » : ouvre le
//       PDF des mires du lieu dans un nouvel onglet ;
//   panneauMire(element, salle, outils) → {rafraichir(salle), detruire()}
//       le bloc « Mire ArUco » du panneau d'un point ([data-role=panneau-mire]) : numéro, côté (mm), montage,
//       x, y, orientation, hauteur (mur), arrêt libre ou lié, distance, sens, « Imprimer sa mire », « Recaler
//       maintenant ».
// Les fonctions pures sont comparées à atelier.lieu.mires par les tests de l'agent ArUco. Textes simples ; aucune
// donnée insérée en HTML (textContent, value).

export const NUMEROS_RESERVES = [13, 14, 15, 16, 17, 18];
export const NUMEROS_PERMIS = Array.from({ length: 50 }, (v, i) => i).filter((n) => NUMEROS_RESERVES.indexOf(n) < 0);
export const COTE_DEFAUT_MM = 150;
export const DISTANCE_DEVANT_POINT_M = 0.8;
export const DISTANCE_MUR_MIN_M = 0.6;
export const DISTANCE_VUE_MIN_SOL_M = 0.6;
export const DISTANCE_OBSERVATION_M = 0.8;
export const HAUTEUR_MUR_DEFAUT_M = 0.4;
export const MONTAGES = ['sol', 'mur'];
export const ARRETS = ['libre', 'lie'];
export const SENS_ARRET = ['face', 'dos'];

const PAS_ENCORE_FAIT = 'Pas encore fait : les mires ArUco des points (vague 7, agent ArUco, section 14.2 du plan).';

export function prochainNumero(salles) {
  return null;
}

export function mireParDefaut(salle, salles) {
  return null;
}

export function poseArretLiee(mire) {
  return null;
}

export function poseArriveeLiee(mire) {
  return null;
}

export function appliquerArretLie(salle) {
  return salle;
}

export function urlPdfMires(lieu, salle) {
  return '/api/lieux/' + encodeURIComponent(lieu) + (salle ? '/mires/' + encodeURIComponent(salle) + '.pdf'
    : '/mires.pdf');
}

export function commandeMire(nom, outils) {
  if (outils && outils.coque && outils.coque.message) outils.coque.message(PAS_ENCORE_FAIT, 'avertissement');
  return null;
}

export function panneauMire(element, salle, outils) {
  return { rafraichir: () => {}, detruire: () => {} };
}
