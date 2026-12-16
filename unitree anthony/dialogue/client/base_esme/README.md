# Base ESME pour l’accueil des JPO

Mise à jour : **6 novembre 2026**. **60 fiches**, dont **18 fiches détaillées de
majeures**, issues de **50 pages officielles**. Les dates de vérification sont
conservées par fiche : les informations non revérifiées restent datées du
27 octobre. Il s’agit de synthèses rédigées, pas de copies intégrales du site.

## Donner envie avec du concret

Le robot relie les envies du visiteur aux compétences, applications et projets.
Une demande d’avis sur les cours appelle une explication de leurs attraits,
pas une déclaration d’incapacité à certifier la qualité. Les noms de formations
et projets restent exacts ; les exemples publiés ne sont pas des exercices
promis à tous les étudiants. Une illustration inventée pour expliquer une
technologie doit rester clairement une illustration.

Les 18 fiches couvrent mécatronique, IA, cybersécurité, systèmes d’information,
conversion d’énergie, smart grids, transition énergétique, Power Conversion &
Renewable Energy, systèmes embarqués en apprentissage, avionique, mobilité
électrique, design, transformation digitale, IoT/défense, biomécanique, biotech,
finance et big data/marketing.

Des projets comme ChessRobot, Bindly, Mini Grid, RaceVolution ou Dash’y servent
de points de départ pour expliquer les compétences. Les fiches relient aussi
cours, ateliers E-Smart Lab, prototypage et vie étudiante.

Le catalogue public annonce 19 majeures ; 18 pages de majeures ont ici été
vérifiées et synthétisées. La base ne reconstitue pas de dix-neuvième intitulé.
La fiche sur le nombre est sélectionnée seulement quand ce nombre est demandé.
IONIS est conservé dans une fiche de rattachement qui ne remonte que sur une
question explicite sur le groupe. Les frais, admissions, contacts, horaires,
statistiques et autres détails pratiques ne sont pas injectés hors sujet.

## Fonctionnement

Tout reste sur la Jetson : `dialogue/client/base_esme/corpus.json`,
`documentation.py`, `chat.py` et `dialogue_config.py`. La recherche est lexicale,
sans modèle supplémentaire ni service distant. Elle privilégie les intérêts,
le cursus et le campus évoqués, et reprend le sujet pour une relance courte.
Le contexte est borné et les fiches ne sont pas coupées au milieu.

La fonction commune `prepare_messages` construit les mêmes consignes et
repères pour le site et la console. Le 2B et le 4B utilisent les mêmes réglages
conservés dans `dialogue_config.py` : température 0,5, top-p 0,9, top-k 20,
pénalité de répétition 1,05, présence 0, sortie maximale 256 tokens.
Les réponses aux questions générales peuvent mobiliser des connaissances
générales ; les faits spécifiques à l’ESME restent appuyés sur les fiches.

## Garder des réponses utiles et fiables

Une information précise absente, comme le nom d’un professeur, appelle une
orientation courte vers la bonne équipe. Le robot ne fabrique pas un nom,
un motif de confidentialité, une note, un classement ou une promesse d’emploi.
Il ne récite pas de réserves sur des sujets que le visiteur n’a pas demandés.
Les tarifs et statistiques conservent leurs années. Les programmes et modalités
par campus ne sont pas supposés identiques.

## Mise à jour et tests

Modifier `corpus.json` après lecture de la page officielle, garder son URL et sa
date, et vérifier que la synthèse apporte une information utile à l’orientation.
Les domaines de source autorisés restent `esme.fr` et `www.esme.fr`.
Les notices de dates et de limites détaillées sont dans cette documentation ;
elles n’ont pas à être prononcées spontanément à chaque échange.

Tests de recherche : `../rapports/verification-recherche-refonte.json`.
Tests réels des deux modèles : `../rapports/validation-accueil-majeures.json`.
Le premier essai et l’ancien comportement sont conservés pour comparaison.
Une nouvelle conversation permet de ne pas conserver l’ancien ton dans
l’historique. Le choix 2B/4B et la décharge exclusive restent disponibles.

## Pages sources

- [Présentation de l’ESME Sudria](https://www.esme.fr/)
- [Journées portes ouvertes et visites](https://www.esme.fr/agenda/)
- [Fondation et histoire](https://www.esme.fr/celebrations-120-ans/)
- [Étudier à Bordeaux](https://www.esme.fr/ecole-ingenieur/bordeaux/)
- [E-Smart Lab et fabrication numérique](https://www.esme.fr/ecole-ingenieur/laboratoire-fabrication-numerique/)
- [Étudier à Lille : points à confirmer](https://www.esme.fr/ecole-ingenieur/lille/)
- [Étudier à Lyon](https://www.esme.fr/ecole-ingenieur/lyon/)
- [Logement et accompagnement quotidien](https://www.esme.fr/ecole-ingenieur/mode-emploi/)
- [Étudier à Paris et Ivry](https://www.esme.fr/ecole-ingenieur/paris/)
- [Statut et reconnaissance du diplôme](https://www.esme.fr/ecole-ingenieur/reconnaissance-academique-labels/)
- [Associations, BDE et vie étudiante](https://www.esme.fr/ecole-ingenieur/vie-associative/)
- [Débouchés et réseau alumni](https://www.esme.fr/ecole/anciens-eleves/)
- [Adresse et téléphone Paris-Centre](https://www.esme.fr/ecole/contact/)
- [Séjours internationaux et cursus en anglais](https://www.esme.fr/ecole/international/)
- [Créer une entreprise : Sudri’Cub](https://www.esme.fr/entreprises/entrepreneuriat/)
- [Diplôme d’ingénieur en apprentissage](https://www.esme.fr/formation-apprentissage/cycle-ingenieur/)
- [Bachelor : admission et pages divergentes](https://www.esme.fr/formation-bachelors/admissions/)
- [Bachelors : offre et diplômes](https://www.esme.fr/formation-bachelors/cursus-bachelor/)
- [Bachelor : tarif publié ancien](https://www.esme.fr/formation-bachelors/prix-tarifs-financement/)
- [Admission avec BUT, licence ou master](https://www.esme.fr/formation-ingenieur/admission-cycle-ingenieur/)
- [Réorientation après bac, bac+1 ou bac+2](https://www.esme.fr/formation-ingenieur/admission-parallele-ecole-ingenieur/)
- [Organisation du cursus ingénieur](https://www.esme.fr/formation-ingenieur/cursus-ingenieur/)
- [Cycle ingénieur : professionnalisation](https://www.esme.fr/formation-ingenieur/cycle-ingenieur/)
- [Prépa intégrée : matières et accompagnement](https://www.esme.fr/formation-ingenieur/cycle-prepa/)
- [Explorer les domaines et choisir une majeure](https://www.esme.fr/formation-ingenieur/domaines-majeures/)
- [Doubles diplômes et poursuite d’études](https://www.esme.fr/formation-ingenieur/doubles-diplomes/)
- [Admission après une prépa scientifique](https://www.esme.fr/formation-ingenieur/ecole-ingenieur-apres-cpge/)
- [Admission ingénieur après le bac](https://www.esme.fr/formation-ingenieur/ecole-ingenieur-post-bac/)
- [Majeure Power Conversion & Renewable Energy](https://www.esme.fr/formation-ingenieur/energies-renouvelables/)
- [Majeure Ingénierie et pilotage des systèmes d’information](https://www.esme.fr/formation-ingenieur/ingenieur-architecte-systeme-information/)
- [Majeure Biomécanique & robotique médicale](https://www.esme.fr/formation-ingenieur/ingenieur-biomecanique-robotique-medicale/)
- [Majeure Cybersecurity](https://www.esme.fr/formation-ingenieur/ingenieur-cybersecurite/)
- [Majeure Big Data & Digital Marketing](https://www.esme.fr/formation-ingenieur/ingenieur-data-digital-marketing/)
- [Majeure Ingénieur designer](https://www.esme.fr/formation-ingenieur/ingenieur-designer/)
- [Majeure Conversion d’énergie](https://www.esme.fr/formation-ingenieur/ingenieur-energie-environnement/)
- [Majeure Énergies renouvelables & Smart Grids](https://www.esme.fr/formation-ingenieur/ingenieur-energies-renouvelables/)
- [Majeure Ingénierie financière et statistique](https://www.esme.fr/formation-ingenieur/ingenieur-finance/)
- [Majeure Intelligence artificielle](https://www.esme.fr/formation-ingenieur/ingenieur-intelligence-artificielle/)
- [Majeure Advanced Technologies for Defense and Innovation](https://www.esme.fr/formation-ingenieur/ingenieur-iot/)
- [Majeure Mécatronique](https://www.esme.fr/formation-ingenieur/ingenieur-mecatronique-robotique/)
- [Majeure Biotech & numérique](https://www.esme.fr/formation-ingenieur/ingenieur-sante-biotech-numerique/)
- [Majeure Systèmes embarqués – Avionique & Défense](https://www.esme.fr/formation-ingenieur/ingenieur-systemes-embarques-avionique/)
- [Majeure Systèmes embarqués en apprentissage](https://www.esme.fr/formation-ingenieur/ingenieur-systemes-embarques/)
- [Majeure Ingénieur de la transformation digitale](https://www.esme.fr/formation-ingenieur/ingenieur-transformation-digitale/)
- [Majeure Management de la transition énergétique](https://www.esme.fr/formation-ingenieur/ingenieur-transition-energetique/)
- [Majeure Motorisation électrique & véhicules intelligents](https://www.esme.fr/formation-ingenieur/ingenieur-transport/)
- [Tarifs ingénieur 2026–2027](https://www.esme.fr/formation-ingenieur/tarifs-financement/)
- [MSc : programmes, durée et campus](https://www.esme.fr/formation-master/cursus-master-of-science/)
- [MSc en apprentissage : financement](https://www.esme.fr/formation-master/prix-tarifs-financement/)
- [Pédagogie par projets](https://www.esme.fr/pedagogie-projet/)
