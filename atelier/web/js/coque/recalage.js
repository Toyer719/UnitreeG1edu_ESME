// Le recalage sur les mires dans l'Atelier (vague 7, sections 14.4 et 14.7 du plan) : module de l'agent Recalage.
// Squelette livré par l'agent Contrats : les fonctions du contrat existent et ne font encore rien.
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
// Données : champ recalage de /ws/etat (dernier /recalage/etat avec age_recu_s), GET /api/recalage/etat.
// Textes simples, sans jargon ROS ; aucune donnée insérée en HTML (textContent) ; jamais de fenêtre du navigateur.

export const ETATS_RECALAGE = ['repos', 'observation', 'correction', 'placement', 'verification', 'fini', 'echec',
  'refuse', 'annule'];

export function resumeRecalage(etat) {
  return '';
}

export function monterRecalage(element, outils) {
  return { rafraichir: () => {}, detruire: () => {} };
}

export function ouvrirRecalage(outils) {
  return Promise.resolve(null);
}

export function executer(nom, valeur, outils) {
  if (nom === 'recaler') {
    if (outils && outils.message) {
      outils.message('Pas encore fait : « Recaler maintenant » (vague 7, agent Recalage, section 14.4 du plan).',
        'avertissement');
    }
    return ouvrirRecalage(outils);
  }
  return null;
}
