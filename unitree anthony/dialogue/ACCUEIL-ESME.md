# Refonte de l’accueil et des fiches — 6 novembre 2026

Le robot doit donner envie de découvrir l’ESME en reliant les intérêts du
visiteur aux cours, compétences, projets et métiers. Un avis sur les cours
appelle des arguments concrets : pratique, accompagnement, projets, profils
auxquels la formation peut plaire. Une incertitude sur une précision ne doit
plus contaminer toute la réponse ni entraîner des avertissements hors sujet.

## Modifications

- `dialogue_config.py` contient les mêmes consignes et paramètres pour 2B et 4B.
- `chat.py/prepare_messages` prépare le contexte commun au site et à la console.
- `documentation.py` cible la majeure, le cursus et l’intention de la question.
  Les fiches de frais, contacts, emploi ou groupe ne sont plus proposées hors sujet.
- `base_esme/corpus.json` contient 60 fiches, dont 18 majeures détaillées,
  issues de 50 pages officielles. Les nouveaux textes sont reformulés pour
  expliquer des compétences et applications, avec des projets nommés lorsque
  ceux-ci sont effectivement présentés par l’école.
- `connaissances.md` garde le contexte utile du projet sans présentation
  institutionnelle du groupe. IONIS dispose d’une fiche réservée aux questions
  explicites sur ce rattachement.
- `web.py` utilise exactement la même préparation que la console, et expose
  le profil et les paramètres dans `/api/models` pour vérifier leur égalité.

La fiche sur le décompte des majeures ne bénéficie plus d’un bonus à chaque
mention de spécialisation. Les relances comme « Et concrètement quels cours ? »
reprennent le sujet précédent. Les noms de majeures ne sont pas remplacés par
des domaines imaginaires : la robotique est notamment expliquée à partir de
Mécatronique, au lieu d’inventer une majeure nommée simplement « Robotique ».

Les exemples incluent ChessRobot (mécatronique), Bindly (IA), Mini Grid (énergie),
RaceVolution (mobilité), VR Autisme (biotech) et Dash’y (data/marketing).
Ils servent d’illustrations publiées, sans promettre que chaque étudiant fera
précisément ces projets. Les exemples généraux peuvent être inventés pour
expliquer un principe, mais ne sont pas attribués comme réalisations de l’école.

## Réglages communs

Température 0,5 ; top-p 0,9 ; top-k 20 ; pénalité de répétition 1,05 ; pénalité
de présence 0 ; sortie maximale 256 tokens. Le moteur conserve le contexte
4096, les mêmes limites d’historique et la réflexion désactivée. Aucun réglage
de personnalité ou de génération ne dépend de la taille 2B/4B.

Ce choix est une amélioration de comportement testée sur des cas d’accueil,
pas la preuve d’un optimum sur toutes les questions. Il ne change ni les poids
des modèles ni le chargement exclusif : un seul Qwen reste chargé à la fois.

## Validation et limites pratiques

Quinze scénarios de recherche, une relance IA, une question hors sujet et la
question explicite sur IONIS ont été contrôlés. La taille des synthèses,
titres et mots-clés cumulés est sous 200 mots par URL source.

Seize échanges réels ont ensuite été exécutés : huit par modèle, incluant
avis sur les cours, orientation robotique, portée de la majeure IA, écologie
et code, raisons de découvrir l’école, emploi, identité d’un enseignant et
relance sur les matières et projets. Les paramètres retournés par les deux
modèles ont été comparés à l’identique.

Les questions courantes testées n’ont pas produit de refus générique ni
de mention d’IONIS. Les deux modèles ont identifié Mécatronique et Smart Grids.
Les détails précis absents restent à demander aux équipes concernées.
Le 2B peut encore abréger un intitulé ou formuler une explication approximative :
la relecture des exemples reste utile pour comparer les modèles. Le premier
essai comportait un exemple de phrase dans les consignes ; il a été retiré
car les modèles le recopiaient trop.

Rapports : `rapports/avant-refonte-accueil.json`,
`rapports/verification-recherche-refonte.json`,
`rapports/premier-essai-accueil-majeures.json` et
`rapports/validation-accueil-majeures.json`.

## Déploiement et emplacement

Sur le G1, les fichiers sont dans
`/home/unitree/Projets/esme-g1/dialogue/client/`. Les fiches sont dans le
sous-dossier `base_esme/`. Cette notice est copiée à
`/home/unitree/Projets/esme-g1/dialogue/ACCUEIL-ESME.md`.
Une sauvegarde du client précédent est conservée dans
`dialogue/sources/avant-refonte-accueil-20261106/client.tar.gz`.
Le serveur web a été redémarré et le 4B a été restauré après les comparaisons.
Actualiser la page et commencer une nouvelle conversation évite de conserver
le ton ou les erreurs d’un ancien échange dans l’historique.

Les copies destinées à Git sont mises à jour dans `Remi/INSIDE`, sans dupliquer
les poids, les environnements Python ou les captures caméra.
