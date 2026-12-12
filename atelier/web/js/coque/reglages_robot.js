// Les réglages du robot dans le lieu (vague 7, sections 14.5 à 14.7 du plan) : module de l'agent Mode course.
// Squelette livré par l'agent Contrats : les fonctions du contrat existent et ne font encore rien.
//
// Contrat (les outils de la coque, comme js/coque/diagnostic.js) :
//   ouvrirReglagesRobot(outils) → promesse
//       la fenêtre « Réglages du robot » dans la page ([data-role=reglages-robot], data-ferme-echap) : trois blocs,
//       « Marche » (case [data-role=reglage-course] : « Naviguer aussi en mode course »), « Caméra de la tête »
//       (hauteur en cm, inclinaison en degrés vers le bas, avance en cm, champ en degrés, avec une petite aide
//       pour les mesurer au mètre ruban ; [data-reglage=camera-z|camera-tangage|camera-x|camera-champ]) et
//       « Recalage » ([data-reglage=automatique|tolerance|ecart-max]) ; ✓ Enregistrer :
//       PUT /api/lieux/{id}/reglages-robot {robot, recalage} ; un changement du mode course compte au prochain
//       lancement de la navigation (la fenêtre le dit) ;
//   executer(nom, valeur, outils)
//       les commandes du ruban simulation.reglages-robot et navigation.reglages-robot (nom « reglages-robot »).
// Données : GET /api/lieux/{id}/reglages-robot. Textes simples ; aucune donnée insérée en HTML ; pas de fenêtre du
// navigateur.

export function ouvrirReglagesRobot(outils) {
  if (outils && outils.message) {
    outils.message('Pas encore fait : les réglages du robot (vague 7, agent Mode course, section 14.6 du plan).',
      'avertissement');
  }
  return Promise.resolve(null);
}

export function executer(nom, valeur, outils) {
  if (nom === 'reglages-robot') return ouvrirReglagesRobot(outils);
  return null;
}
