# Interface web de l'Atelier G1

HTML, CSS et modules JavaScript servis tels quels par `atelier.serveur`, sans étape de compilation.
Leaflet 1.9.4 et three.js 0.160.0 sont copiés dans `vendor/` : l'Atelier marche sans Internet.

Lancer : `g1-atelier` (ouvre http://localhost:8000). Options : `--port 8080`, `--sans-navigateur`,
`--hote 0.0.0.0` (pour une tablette du même réseau). Avec le vrai robot : `source ~/robot-g1/setup/robot.sh`
d'abord, dans le même terminal.

## L'interface en bref (vague 5, section 12.2 du plan)

Structure et habillage d'un logiciel de bureau (SolidWorks, CATIA, MATLAB), aux couleurs de la charte de l'équipe Sinan
(bleu nuit, bleu Sinan, blanc brume) : thème clair par défaut, barre de titre qui dit le mode, logo sur l'accueil et dans
« À propos ». Les règles de style sont dans [DESIGN.md](DESIGN.md), celles du logo dans [marque/LISEZMOI.md](marque/LISEZMOI.md)
(refonte du 13/12/2026).

1. **L'accueil** : deux grandes cartes, **Simulation** (« Dessiner un lieu et essayer le guide sur
   l'ordinateur, sans robot ») et **Robot réel** (« Scanner le bâtiment, placer les salles et guider le vrai
   G1 »). Un clic choisit, un double-clic ou Entrée ouvre. Dessous : la liste des lieux (le dernier ouvert
   présélectionné), « Nouveau lieu », le bouton **Ouvrir**. **Supprimer un lieu** : clic droit sur le lieu (ou
   la touche Menu, ou Maj+F10, sur le lieu qui a le focus) › « Supprimer… », puis une fenêtre de confirmation
   (« Annuler » par défaut). Rien n'est effacé : le dossier du lieu part dans la corbeille de l'Atelier,
   `lieux/.corbeille/<id>_<AAAA-MM-JJ_HHhMMSS>` ; pour le retrouver, le remettre à la main
   (`mv lieux/.corbeille/<id>_<date> lieux/<id>`). Refusé, avec la raison, pour le lieu `demo` (il sert aux
   tests) et pour un lieu en service (simulation, navigation, scan, séance). En Robot réel : la case
   **« Répétition sans robot (faux G1) »** et les vérifications (Atelier lancé avec robot.sh, câble branché, PC1 et Jetson répondent,
   télécommande en main), relues toutes les 4 s par `GET /api/robot/liaison`. Lien « Piloter le robot sans
   lieu ». Une adresse avec un hash (`#salles`…) ou `?recharger` saute l'accueil ; ⌂ y revient.
2. **L'espace de travail**, qui ne défile jamais :

```
┌ barre d'outils : ⌂ Atelier G1 │ Lieu ▾ › Étage ▾ │ SIMULATION / RÉEL / RÉPÉTITION │ ↶ ↷ Enregistrer │ états │ ◐ ⚙ │ ARRÊT ┐
├ ruban (96 px, repliable) : onglets du mode ; groupes nommés, icônes et libellés courts ; menu ⚙ Avancé de l'onglet ──┤
├ arbre du lieu (252 px) ┬ vue centrale : 3D │ Plan 2D │ Caméra + Dessus Iso Face Recadrer · Calques ┬ panneau (320 px) ┤
└ barre d'état : consigne de l'outil · dernier message (clic : le journal) · x, y sous le pointeur ────────────────────┘
```

| Mode | Onglets du ruban |
|---|---|
| Simulation | **Dessiner** (choisir, mur, passage, objet, piéton, départ), **Placer** (salle, accueil, nœud, relier, zones), **Simuler** (lancer, arrêter, Y aller, accompagner, retour ; Avancé : faux visiteur, passants, réglages du guide, scan simulé), **Équipe** (personnalités, dialogues, caméra ; Avancé : réglages de la caméra) |
| Réel (et répétition) | **Scanner** (Scan, Fin, Utiliser cette carte), **Placer**, **Naviguer** (vérifier le robot, lancer, repérer, Y aller, bloquer, débloquer, arrêter ; Avancé : terminer la séance, rapport de séance), **Piloter** (prendre la main, postures, gestes, voix, lumière, joysticks ; groupe Spectacle : danses, chorégraphies), **Équipe** (et le groupe Démo, comme en Simulation) |

Vague 6 (section 13.7 du plan) : l'onglet **Équipe** des deux modes reçoit le groupe **Démo** (Lancer la démo, Arrêter la
démo, Borne ; Avancé : Réglages de la démo, avec les réglages de la voix) ; en Réel, **Naviguer** commence par **Vérifier
le robot** (le diagnostic) et son menu Avancé a **Terminer la séance** et **Rapport de séance** (la boîte noire).

- **Arbre** : Lieu ▸ Étage ▸ Carte, Monde, Points (★ Accueil d'abord, puis les salles dans l'ordre et avec le
  numéro de leur épingle 3D), Itinéraires, Zones, Scans, Équipe ; clic : l'élément choisi dans la vue et ses
  propriétés à droite ; double-clic : la vue 3D se centre dessus ; ⚠ sur ce que signale « Vérifier le lieu ».
  Replié (bouton « Replier l'arbre », double chevron en tête de l'arbre), il se rouvre par la languette
  « ▸ Le lieu » au bord gauche de la vue (ou ⚙ › Montrer l'arbre du lieu).
- **Vue centrale** : 3D (la carte 3D de `js/carte3d/`, partagée : nuage du scan en Réel, monde en Simulation,
  points, itinéraires, zones, robot, piétons), Plan 2D (Leaflet : la carte de l'écran ouvert), Caméra (Réel).
  Sans WebGL, la coque passe au Plan 2D. Gestes 3D : glisser = tourner, clic droit ou Maj = déplacer,
  molette = zoom vers le pointeur, F = tout voir. « Recadrer » (et F) existe aussi en Plan 2D. Le sol du
  nuage (moins de 12 cm) a sa couleur (`--nuage-sol`), le dégradé ne colore que ce qui dépasse ; avec un
  outil de pose, un aperçu du repère et sa consigne suivent le pointeur.
- **Panneau de tâches** : l'état et la tâche en cours (pas une seconde barre de commandes : Lancer,
  Repérer, Bloquer… sont dans le ruban), ou les propriétés de l'élément choisi, avec ✓ Enregistrer et
  ✗ Annuler en haut ; il défile seul. ✓ et ✗ s'activent dès qu'on tape ; un champ se valide en le quittant,
  et le clic sur ✓ (ou Ctrl+S, même pendant une saisie) l'enregistre avec le reste ; redessiné, le panneau
  garde son défilement, ses blocs « Avancé » ouverts et le curseur (Tab passe au champ suivant).
- **ARRÊT** (barre d'outils ; sur l'accueil quand quelque chose tourne encore) : `POST /api/arret` arrête en
  moins de 1 s le guide, la téléopération et le pilotage, et en Réel ou en répétition bloque le robot
  (verrou du pont) ; le bouton devient alors « Débloquer » (confirmation dans la page), aussi quand le pont
  garde un verrou d'avant un redémarrage de l'Atelier. Chaque appui part (délai de 1,5 s : sans réponse, la
  barre d'état dit de prendre la télécommande). Les écrans lâchent leurs manettes et les flèches à l'appui
  (événement `atelier-arret` de la page ; une flèche tenue ne relance rien). L'ARRÊT n'arrête pas un scan.
- **Échap** (revue de la vague 5) : l'ARRÊT dès que le robot bouge (guide en mission, pont en marche, main
  prise, flèches tenues), et quand quelque chose tourne (simulation, navigation, pilotage, pont vivant) si
  la touche ne sert pas déjà à fermer un menu, une fenêtre, un volet ou un tiroir, à annuler une saisie,
  l'outil ou le geste en cours ; rien ne tourne : Échap ferme et annule seulement (`decisionEchap` de
  `js/coque/arret.js`).
- **Messages** : dans la barre d'état (une ligne) et son journal (le message complet, ses détails), plus de
  notifications volantes. « Ce qui tourne » (commandes lancées par l'Atelier) : menu ⚙, ou le bouton de la
  barre d'état quand quelque chose tourne.
- **Thème** : clair par défaut ; ◐ passe au sombre (clé `atelier.theme`) ; la vue 3D reste sombre. La barre de titre est
  bleu nuit ; en Robot réel et en Répétition, un liseré orange la surmonte.
- **Écrans étroits** (moins de 1100 px, tablette) : l'arbre et le panneau deviennent des tiroirs (boutons
  de la barre d'outils) ; cibles tactiles de 44 px.
- **Vague 6 dans la barre d'outils** (Réel et répétition), après les pastilles d'état : le badge de la séance
  (`[data-role=seance]`, un point rouge qui bat pendant l'enregistrement ; son menu : Terminer la séance, rapports des
  dernières séances) et **Vérifier le robot** (`[data-role=verifier-robot]`, l'icône et la pastille du dernier
  diagnostic). Les pastilles d'état ne rétrécissent jamais : les listes du lieu et de l'étage d'abord, puis la marque
  (sous 1600 px), le texte d'« Enregistrer » (sous 1440 px en Réel, 1366 px en Simulation) et de ROS 2 (sous
  1366 px) ; le badge dit « Séance » de 1366 à 1799 px et « Enregistrement » à partir de 1800 px, « Vérifier » écrit
  son texte dès 1700 px (corrections de la vague 6, plan 13.14). En Réel sans séance ouverte (après « Terminer la
  séance »), « Nouvelle séance » (`[data-role=nouvelle-seance]`) en ouvre une.
- **Échap et les fenêtres des modules** : une fenêtre ou une incrustation qu'Échap ferme porte `data-ferme-echap`
  (fenêtre du diagnostic, adresse de la borne en grand, fenêtres du recalage et des réglages du robot) ; la coque la
  compte comme un menu (`echapServi`) : Échap la ferme sans ARRÊT tant que le robot ne bouge pas.
- **Vague 7** (section 14.7 du plan) : **Placer** a le groupe **Mires** (Mire ArUco, Imprimer les mires) ; **Simuler**
  et **Naviguer** ont **Recaler maintenant** (groupe guide) et, dans ⚙ Avancé, **Réglages du robot**. Le panneau d'un
  point a son bloc « Mire ArUco » ; la vue 3D a le calque **Mires ArUco** (menu Calques) et l'outil `mire` ; le Plan 2D
  montre les mires ; l'arbre met « Mire n° N » sous chaque point qui en a une ; la barre d'état montre le dernier
  recalage (« Recalé à 4 cm (Salle B204) »), et un clic ouvre la fenêtre du recalage.
- **Corrections après la revue de la vague 7** (section 14.14 du plan) :
  - un recalage pas fait (`echec`, `refuse`, `annule`) est un cadre **orange** avec son icône, jamais rouge
    (`genreRecalage` rend `attention`) ; le texte dit « … : on continue sans recalage » ; une seule forme pour
    l'état court : « Mire pas vue (Infirmerie) » ;
  - la fenêtre du recalage est posée **sur la vue** (`placerFenetre` : en bas à gauche de `main.vue`, à côté de la
    boussole), elle ne couvre ni le panneau ni la barre d'état ; « Annuler » n'est pas un ARRÊT (la visite continue) ;
    **Échap pendant un recalage fait l'ARRÊT** (`arret.js` : `recalageEnCours`, un recalage en cours compte comme un
    mouvement) et ne ferme pas la fenêtre ;
  - « Recaler maintenant » du ruban est grisé tant que rien n'est lancé (`raisonSansRecaler`, `lancement` : « la
    simulation », « la répétition », « la navigation ») ; les outils de la coque (`outilsCoque`) ont en plus
    `griser(id, raison)`, `modeActuel()`, `enRepetition()` et `nomLieu` ;
  - la pastille du robot dit le mode (`textePastilleRobot` : « Robot prêt, marche », « Robot prêt, course », « En
    course ») ;
  - mires : numéros en sombre sur `--repere-mire` (4,5:1 au moins dans les deux thèmes) ; plan 2D : contour vert
    dessiné, volet Leaflet `mires` au-dessus des étiquettes des points, fantôme de l'arrêt au-dessus de la mire (en
    3D aussi : `ORDRE_FANTOME` de `mires3d.js`) ; la consigne de l'outil suit le montage (`AIDES.mireMur`,
    `CONSIGNES_OUTILS.mireMur`), `MESSAGE_PASSE_AU_MUR` et `MESSAGE_PASSE_AU_SOL` quand le montage change ;
  - bloc de la mire : `[data-role=mire-vue]` (`data-etat` : `oui`, `non`, `inconnu`) et `[data-role=mire-refus]`
    sont des cadres avec leur icône ; « (à 1,5 m de la caméra) » ; « Enregistrez pour savoir… » tant que la mire
    affichée n'est pas enregistrée ; une valeur refusée n'allume plus ✓ (`apresRefus`) ; l'arbre dit les alertes
    d'une mire avec le nom du point (`alerteDeMire`) ;
  - « Réglages du robot » : retour encadré avec icône (`ICONES_RETOUR`), champ refusé marqué (`aria-invalid`,
    `problemesValeurs`), nom du lieu (`[data-role=reglages-robot-lieu]`), fenêtre au-dessus de la barre d'état, écart
    accepté de 0,2 à 0,9 m.

## Fichiers

| Fichier | Rôle |
|---|---|
| `index.html` | page unique ; thème posé avant les feuilles ; importmap de three.js ; Leaflet en script classique (`window.L`) ; `window.erreursAtelier` |
| `css/theme.css` | les jetons : couleurs des deux thèmes, couleurs de la vue 3D et des repères, tailles de la coque (rien d'autre) |
| `DESIGN.md`, `vendor/polices/` | la fiche de style (couleurs, écriture, formes, ce qu'on refuse) ; la police Source Sans 3 copiée ici (licence OFL), chargée par `css/atelier.css` |
| `marque/`, `js/coque/marque.js` | les logos de la charte Sinan, copiés tels quels, et leurs règles (`marque/LISEZMOI.md`) ; `logoSinan()` pose un logo (accueil, « À propos ») sans descendre sous la taille minimale du guide |
| `css/atelier.css` | la mise en page de la coque (accueil, barres, ruban, arbre, vue, panneau, tiroirs) et les styles communs des écrans |
| `css/{principal,passants,guide,pilotage,equipe}.css` | les styles des écrans et panneaux de la vague 4 (jetons du thème seulement) |
| `css/{scan,carte3d,camera}.css` | écran Scan, carte 3D, vue Caméra (agents Scan, Carte 3D, Caméra) |
| `js/app.js` | point d'entrée : `demarrerCoque()` |
| `js/coque/coque.js` | la coque : accueil ou espace de travail, table des écrans, commandes du ruban, carte 3D partagée, clavier, mémoire du navigateur (`MODES`, `CLES_MEMOIRE`, `demarrerCoque`, `ouvrirEspace`, `retourAccueil`, `modeCourant`, `ouvrirCommande`) |
| `js/coque/accueil.js` | l'écran d'accueil (`afficherAccueil`), les vérifications du Réel, la suppression d'un lieu (clic droit › « Supprimer… ») |
| `js/coque/menu_contextuel.js` | le menu du clic droit, réutilisable : `brancherMenuContextuel(zone, selecteur, choixPour)` (clic droit, touche Menu, Maj+F10), `ouvrirMenuContextuel(choix, {x, y} ou {ancre})`, `fermerMenuContextuel`, `placerMenu` (jamais hors de la fenêtre) ; flèches, Entrée, Échap, rôles `menu` et `menuitem` |
| `js/coque/ruban.js` | `ONGLETS_RUBAN`, le registre `COMMANDES` (id stable, modes, onglet, groupe, libellé, icône, aide, écran, commande, avance, case, menu), `construireRuban` |
| `js/coque/arbre.js`, `vue.js`, `panneau.js`, `barre_etat.js` | arbre du lieu, vue centrale et sa barre flottante, panneau de tâches, barre d'état |
| `js/coque/arret.js` | le bouton ARRÊT / Débloquer (`monterArret`) |
| `js/coque/confirmation.js` | `demanderConfirmation` et `demanderSaisie` : fenêtres dans la page (plus de `confirm` ni de `prompt`) |
| `js/coque/anciens_hash.js` | les anciennes adresses (`#salles`, `#simulation`, `#scan`, `#pilotage`…) |
| `js/coque/ecran.js`, `icones.js` | outils des écrans (`preparerEcran`, `section`) ; icônes SVG en ligne et illustrations de l'accueil |
| `js/ecrans/*.js` | un module par écran : lieux, monde, carte, salles, itineraires, zones, simulation, scan, pilotage, personnalites, dialogues, camera |
| `js/carte3d/carte3d.js` | la carte 3D partagée (`creerCarte3D`, section 12.3 du plan) : nuage coloré par la hauteur (vert → jaune → rose de 0 à 2,2 m, plafond caché), monde en volumes et maillage STL, carte 2D au sol, repères, robot et piétons en direct, vues Dessus / Iso / Face / Recadrer, gestes (souris, molette vers le pointeur, tactile, clavier), outils de placement ; rendu à la demande |
| `js/carte3d/geometrie3d.js`, `reperes.js`, `monde3d.js`, `edition.js`, `direct3d.js` | fonctions pures (rayon contre le sol, accroche à 5 cm et 15°, couleurs, cadrage, étiquettes sans chevauchement), repères (étoile de l'accueil, épingles numérotées, couloirs, zones), monde en volumes, gestes de placement, robot et piétons de `/ws/etat` |
| `js/carte3d/essai.js`, `essais/carte3d.html` | page d'essai de la carte seule (`?lieu=demo&mode=simu`), jamais liée par l'interface |
| `js/camera/flux.js` | la vue Caméra (`creerVueCamera`, section 12.7) : le flux MJPEG de `/api/camera/flux` dans `<img data-role=camera-flux>`, les cadres des visiteurs dans `<canvas data-role=camera-cadres>` ; le flux s'arrête quand la vue est cachée ; `data-etat` (`arrete`, `attente`, `sans-image`, `ok`) replie l'incrustation |
| `js/camera/essai.js`, `essais/camera.html` | page d'essai de la vue Caméra |
| `js/coque/diagnostic.js`, `css/diagnostic.css` | vague 6 (13.2) : « Vérifier le robot » : bouton et résumé de l'accueil Réel (`monterDiagnosticAccueil`), bouton de la barre d'outils (`monterDiagnosticBarre`), commande `robot.verifier` (`executer`), fenêtre dans la page `[data-role=diagnostic]` (vérifications par groupe, `[data-verification=<id>][data-etat]`, boutons `[data-action=<id>]` avec confirmation dans la page, `[data-role=reverifier]`) |
| `js/coque/seance.js`, `css/seance.css` | vague 6 (13.3) : la boîte noire : `surEspace` (ouvre la séance en Réel), badge `[data-role=seance]` (`data-etat` : `enregistrement`, `coupe`, `arrete`) et son menu, « Terminer la séance » (confirmation dans la page), lien `[data-role=rapport-seance]` ; commandes `seance.terminer`, `seance.rapport` |
| `js/ecrans/demo.js`, `css/demo.css` | vague 6 (13.4) : l'écran Démo : état (`[data-role=demo-etat]`, mascotte), Lancer et Arrêter, Pause, Reprendre, Ramener, statistiques (`[data-role=demo-statistiques]`), plan avec les salles et le robot, adresse de la borne en grand avec son code QR (`[data-role=adresse-borne]`), réglages de `demo.yaml` et salles cachées de la borne |
| `js/voix/reglages_voix.js` | vague 6 (13.6, monté par l'écran Démo dans ses réglages) : la voix du robot : sortie, voix, volume, vitesse, « Démarrer la voix », « Arrêter la voix », « Essayer » et l'écoute sur le PC (`[data-role=voix-reglages]`, `voix-etat`, `voix-demarrer`, `voix-arreter`, `voix-essai`, `voix-essayer`, `voix-ecouter`) |
| `borne.html`, `js/borne/`, `css/borne.css` | vague 6 (13.5) : la page de la borne visiteur (`/borne`), pour une tablette ou un téléphone : `borne.js` (les écrans : hors service, salles, confirmation, suivez-moi, arrivée, retour, occupé, pause ; mode opérateur), `textes.js` (français, anglais), `dessins.js` (mascotte, pictogrammes), `liaison.js` (`/ws/borne`, repli sur `GET`, anti-rebond), `son.js` (le son de la sortie borne), `qr.js` (code QR, aussi pour l'écran Démo) ; elle ne charge que `theme.css`, `borne.css` et `js/borne/` (la garde du serveur ne laisse rien d'autre à une tablette) ; `window.erreursBorne` |
| `js/mires/mires.js`, `css/mires.css` | vague 7 (14.2, 14.7) : les mires ArUco des points côté interface : les mêmes fonctions qu'`atelier.lieu.mires` (numéros, `mireParDefaut`, `poseArretLiee`, `poseArriveeLiee`, `appliquerArretLie`, `posesDeLaMire`, `changerMontage`, `refusMire`, motif des 50 marqueurs ; `test_mires_js.py` les compare au Python), les commandes `mire` et `imprimer-mires` de l'écran Salles (`commandeMire` ; « Imprimer » enregistre d'abord), le bloc « Mire ArUco » du panneau d'un point (`panneauMire` : numéro, côté, montage, x, y, orientation, hauteur au mur, « Où s'arrête le robot ? », Placer, Imprimer sa mire, Recaler maintenant, Retirer ; un point lié a sa pose en lecture seule), `iconeMire2D` (le marqueur du Plan 2D) |
| `js/carte3d/mires3d.js` | vague 7 (14.7) : les mires dans la carte 3D (calque `mires`) : la feuille A4 à sa taille avec le marqueur et un liseré (`--repere-mire`), au sol avec sa flèche ou debout au mur à `hauteur_m`, l'étiquette « n° N », le trait pointillé vers le point et le fantôme de l'arrêt lié ; `carte3d.js` a l'outil `outil('mire', {id})` (clic : le centre ; glissé : la flèche ; poignée : tourner ; Échap annule ; le point lié suit) et `etat().mires` |
| `js/coque/recalage.js`, `css/recalage.css` | vague 7 (14.4, 14.7) : le recalage : petit état de la barre d'état (`monterRecalage` dans `[data-role=zone-recalage]`, `resumeRecalage` : « Recalé à 4 cm (Salle B204) », « Recalage en cours… », le problème en clair), fenêtre du recalage (`ouvrirRecalage` : état, dernier recalage, « Recaler maintenant », « Annuler »), commande `recaler` (`executer`) |
| `js/coque/reglages_robot.js`, `css/reglages_robot.css` | vague 7 (14.6, 14.7) : la fenêtre « Réglages du robot » (`ouvrirReglagesRobot`, commande `reglages-robot`) : Marche (« Naviguer aussi en mode course », le mode du robot en direct), Caméra de la tête (hauteur, inclinaison, avance, champ, et le calcul de l'inclinaison par une mire à 1 m), Recalage (automatique, tolérance, écart maximal) ; valeurs vérifiées avant `PUT /api/lieux/{id}/reglages-robot` |
| `js/ecrans/scan.js`, `js/nuage3d.js`, `css/scan.css` | l'écran de scan : plein écran sombre pendant le scan (nuage en direct, trajet, compteurs, gros boutons Scan et Fin), progression, « Utiliser cette carte » |
| `js/panneaux/`, `js/pilotage/`, `js/equipe/` | panneaux de la vague 4 (passants, guide), vue du robot et joysticks du pilotage, éditeurs de l'équipe |
| `js/api.js`, `contexte.js`, `direct.js` | appels à l'API (`ErreurApi`), lieu et étage choisis, WebSocket `/ws/etat` (reconnexion automatique) |
| `js/plan.js`, `vue3d.js`, `nuage3d.js`, `teleop.js` | plan 2D Leaflet (`CRS.Simple`, 1 unité = 1 m, lat = y, lng = x), vue 3D du monde, nuage du scan, flèches du robot simulé |
| `js/geometrie.js`, `historique.js`, `formulaire.js`, `messages.js` | outils communs (`messages.js` envoie les messages à la barre d'état quand la coque est là) |

### Le contrat des écrans

`ouvrir(racine, options)` → `{modifie(), fermer(), commande?(nom, valeur), selectionner?(genre, id),
vue?(nom), enregistrer?(), defaire?(), refaire?(), peutDefaire?(), peutRefaire?()}` :
- `racine` : la vue Plan 2D de la vue centrale, où l'écran met sa carte (ou sa page, qui défile seule) ;
  la coque y pose `class="ecran ecran-<id>"` et `data-ecran="<id>"` ;
- `options.panneau` : le corps du panneau de tâches, vidé, pour le formulaire ; `ouvrirPanneau` règle
  le titre et ✓ / ✗ ;
- `options.mode` (`simu`, `reel`, `repetition`), `options.commande` (la commande du ruban : `salle`,
  `mur`…), `options.vue` et `options.carte3d` (la carte 3D partagée, ou null sans WebGL) ;
- `options.coque` : `confirmer`, `saisir`, `message`, `pleinEcran`, `ouvrirCommande`, `choisirVue`,
  `surVue`, `barreEtat`, `activer`, `griser`, `libelle`, `menu`, `coche`, `lieuModifie`, `incruster`…
Un écran d'avant, `ouvrir(racine)` sans options, marche encore : il dessine tout dans la racine.

## Règles d'écriture

- JavaScript lisible par esprima (ES2017) : pas de `?.`, de `??`, de champs de classe, ni de `catch {}`.
  `atelier/tests/test_serveur_web.py` vérifie la syntaxe et les imports de chaque module.
- Textes en français simples : une phrase d'aide par commande (infobulle et barre d'état) ; aucun nom de
  sujet ROS ni de fichier dans les titres (seulement en infobulle, en Avancé ou dans cette documentation).
- Aucune donnée des fichiers insérée en HTML : `textContent` ou `value` seulement.
- Aucune boîte native : `options.coque.confirmer` (ou `demanderConfirmation`), jamais `window.confirm`.
- **Défilement** : `html, body {height: 100%; overflow: hidden}` ; la page ne défile jamais ; l'arbre, le
  panneau, les pages des écrans et les menus défilent seuls (`overflow-y: auto`, `overscroll-behavior:
  contain`) ; `min-height: 0` sur les enfants de grille et de flex ; jamais `100vh` ni de hauteur fixe en
  pixels pour une liste ; `[hidden] {display: none !important}` ; les cadres qui coupent sans défiler sont
  en `overflow: clip` (un cadre `hidden` défile encore par programme).
- **Couleurs** : seulement les jetons de `css/theme.css` (`var(--accent)`…), jamais en dur ; contrastes AA
  vérifiés par `atelier/tests/test_coque.py` (texte 4,5:1 sur tous les fonds, dans les deux thèmes).
- Toute conversion mètres ↔ pixels de la carte se fait côté serveur (`atelier.lieu.conversions`).
- Stockage du navigateur (`CLES_MEMOIRE`, toujours dans un try/catch) : `atelier.mode`, `atelier.repetition`,
  `atelier.theme`, `atelier.lieu`, `atelier.etage`, `atelier.onglet.<mode>`, `atelier.vue.<mode>`,
  `atelier.calques`, `atelier.arbre.replie`, `atelier.ruban.replie` ; les anciennes clés
  `atelier.mode-simulation`, `atelier.scan.mode`, `atelier.scan.repetition` restent écrites.

## Repères stables des tests

Les tests ne cherchent jamais un bouton par son texte : `[data-role=accueil]`, `[data-role=mode-simu|mode-reel]`,
`[data-role=repetition]`, `[data-role=verifications] [data-verif=ros|cable|robot|telecommande]` (`data-etat`),
`[data-role=liste-lieux] [data-lieu=<id>]`, `[data-role=ouvrir]` ; `[data-role=espace]` (`data-mode`),
`[data-role=barre-outils|lieu|etage|accueil-retour|defaire|refaire|enregistrer|theme|arret]` ;
`[data-role=ruban]`, `[data-onglet=<id>]`, `[data-commande=<id>]`, `[data-role=avance]` ; `[data-role=arbre]`,
`[data-noeud=<genre>:<id>]` ; `[data-role=vue|vue-plan|vue-3d|vue-camera|barre-vue]`, `[data-vue]`,
`[data-cadrage]`, `[data-calque]` ; `[data-role=panneau|panneau-titre|panneau-corps|ok|annuler]` ;
`[data-role=barre-etat|etat-message|etat-coordonnees|etat-liaison]` ; `[data-role=confirmation|confirmer|renoncer]` ;
`[data-ecran=<id>]` sur l'écran ouvert. Liste complète : section 12.2 du plan.
Menu du clic droit : `[data-role=menu-contextuel]`, `[data-choix=<id>]` (accueil : `[data-choix=supprimer-lieu]`) ;
l'élément visé porte la classe `menu-contextuel-cible` tant que le menu est ouvert.
Vague 6 (13.7 et 13.13) : `[data-role=zone-diagnostic-accueil|zone-diagnostic|zone-seance]`, `[data-role=verifier-robot]`,
`[data-role=diagnostic-resume]`, `[data-role=diagnostic]` avec `[data-verification=<id>][data-etat]` et `[data-action=<id>]`,
`[data-role=reverifier]` ; `[data-role=seance]` (`data-etat`), `[data-role=menu-seance]`, `[data-role=rapport-seance]` ;
`[data-ecran=demo]`, `[data-role=demo-etat|demo-statistiques|demo-reglages|adresse-borne]`, `[data-role=voix-reglages]` ;
borne : `[data-role=borne]` (`data-ecran`), `[data-salle=<id>]`, `[data-role=confirmer-salle|borne-son|borne-operateur]`.
Vague 7 (14.7) : `[data-role=panneau-mire]`, `[data-role=ajouter-mire|placer-mire|imprimer-mire|recaler-mire|retirer-mire]`,
`[data-champ=mire-numero|mire-arret|…]`, `[data-role=mire-refus|mire-resume|mire-vue|mire-dernier-recalage]` ;
`[data-noeud=mire:<salle>]` (arbre) ; `[data-mire=<salle>]` (Plan 2D, étiquettes 3D) ; `[data-calque=mires]` ;
`[data-role=zone-recalage]`, `[data-role=recalage-etat]` (`data-etat`), `[data-role=recalage]`, `[data-role=recaler]`,
`[data-role=annuler-recalage]` ; `[data-role=reglages-robot]`, `[data-role=reglage-course]`,
`[data-reglage=camera-z|camera-tangage|camera-x|camera-champ|automatique|tolerance|ecart-max]`,
`[data-role=calculer-inclinaison|enregistrer-reglages|mode-robot-actuel]`.

## Routes de la vague 7 (section 14.8 du plan)

- Mires : `GET /api/lieux/{id}/mires` (la liste, les poses, `visible` depuis le point), `GET …/mires.pdf` (toutes) et
  `GET …/mires/{salle}.pdf` (une page), servis en `inline` ; 404 sans mire, 422 `salles.yaml` invalide.
- Recalage : `GET /api/recalage/etat`, `POST /api/recalage/recaler {salle?}`, `POST /api/recalage/annuler`,
  `POST /api/recalage/demarrer|arreter` (d'habitude, le nœud part avec la navigation quand l'étage a une mire).
- Réglages du robot : `GET|PUT /api/lieux/{id}/reglages-robot` (`robot.course`, `robot.camera_tete`, `recalage`).
- Caméra de la tête : `GET /api/camera/image?source=tete`, `GET /api/camera/flux?source=tete`.
- `/ws/etat` reçoit `recalage` (le dernier `/recalage/etat`, avec `age_recu_s`).

## Routes de la vague 6 (section 13.8 du plan)

- Diagnostic : `GET /api/robot/diagnostic?mode=reel|repetition&rapide=1`, `GET …/diagnostic/dernier?mode=`,
  `POST /api/robot/diagnostic/{demarrer-services|retablir-cable|cable-automatique} {confirme: true}` (409 sans
  confirmation ou en simulation, 403 service interdit).
- Boîte noire : `GET /api/seance`, `POST /api/seance/demarrer|arreter`, `GET /api/seances`, `GET /api/seances/{id}`,
  `GET|POST …/{id}/rapport` (`?format=md|json`), `GET …/{id}/fichiers/{nom}`, `GET …/{id}/export[?sans_bag=1]`.
- Démo : `GET /api/demo/etat`, `POST /api/demo/lancer|arreter`, `POST /api/demo/commande {action}`,
  `GET|PUT /api/lieux/{id}/demo`.
- Borne : `GET /borne`, `GET /api/borne/etat`, `WS /ws/borne[?jeton=]`, `POST /api/borne/appui|choisir|annuler`,
  `POST /api/borne/operateur {code}` puis `POST /api/borne/operateur/{pause|reprendre|ramener}` (en-tête
  `X-Jeton-Borne`), `GET /api/borne/adresse`.
- Voix : `GET /api/voix/etat`, `POST /api/voix/demarrer|arreter|essayer|commande`, `GET /api/voix/son/{id}` (WAV).
- `/ws/etat` reçoit `seance`, `demo` et `voix`. Quand l'Atelier écoute le réseau (`g1-atelier --hote 0.0.0.0`), un
  client qui n'est pas ce PC n'a que la borne (`/borne`, `/js/borne/`, `/api/borne/`, `/ws/borne`, `/api/voix/son/`,
  `theme.css`, `borne.css`) : tout le reste répond 403 (`g1-atelier --distant-complet` rend tout).

## Routes de la coque

- `DELETE /api/lieux/{id}` → `{supprime, nom, corbeille, remettre, detail}` : le dossier du lieu est déplacé dans
  `$ATELIER_LIEUX/.corbeille/<id>_<AAAA-MM-JJ_HHhMMSS>` (`_2`, `_3`… si le nom est pris), rien n'est effacé ;
  `remettre` est la commande `mv` qui le remet. 400 identifiant invalide, 404 lieu inconnu, 403 lieu `demo`
  (il sert aux tests), 409 lieu en service (simulation, répétition, navigation, scan, séance, démo, voix :
  la phrase dit quoi arrêter), 503 déplacement impossible (`atelier/serveur/routes/lieux.py`,
  `atelier.lieu.mettre_a_la_corbeille`). `GET /api/etat` donne aussi `corbeille` (le chemin de la corbeille).
- `POST /api/arret {mode?, raison?}` → `{arrete, mode, verrou, duree_s, parties: {guide, teleop, pilotage,
  verrou: {ok, detail}}, message}`, toujours 200 et en moins de 1 s (`atelier/serveur/routes/arret.py`) ;
  `POST /api/arret/debloquer` ; `GET /api/arret` (aussi dans `/ws/etat`, champ `arret`).
- `GET /api/robot/liaison` → câble (`/sys/class/net/<interface>/carrier`), ping du PC1 et du Jetson (seulement
  si le câble est là), domaine ROS et `CYCLONEDDS_URI`, `pret`, `message` (`routes/liaison.py`). Réglages :
  `ATELIER_INTERFACE_ROBOT` (eno2), `ATELIER_PC1` (192.168.123.161), `ATELIER_JETSON` (192.168.123.164) ;
  les tests visent `lo` et 127.0.0.1.

## Tests

```bash
cd ~/robot-g1
.venv-projet/bin/python -m pytest -q atelier/tests/test_coque.py            # registre, icônes, contrastes, feuilles, pas de boîte native
.venv-projet/bin/python -m pytest -q atelier/tests/test_coque_navigateur.py # Firefox sans fenêtre : accueil, mise en page, ARRÊT, thème
.venv-projet/bin/python -m pytest -q atelier/tests/test_arret.py atelier/tests/test_liaison.py
.venv-projet/bin/python -m pytest -q atelier/tests/test_lieu_corbeille.py atelier/tests/test_serveur_suppression.py atelier/tests/test_suppression_navigateur.py # supprimer un lieu : corbeille, refus, clic droit dans Firefox
E2E_DOMAINE=101 tests_e2e/tout.sh 9 31 36                                   # parcours, coque à trois tailles, ARRÊT global
DISPLAY=:1 .venv-projet/bin/python -m pytest -q atelier/tests/test_carte3d_web.py atelier/tests/test_carte3d_geometrie.py atelier/tests/test_carte3d_navigateur.py
.venv-projet/bin/python -m pytest -q atelier/tests/test_camera_geometrie.py atelier/tests/test_camera_serveur.py atelier/tests/test_camera_navigateur.py
DISPLAY=:1 E2E_DOMAINE=101 tests_e2e/tout.sh 32 35                           # carte 3D par la coque (WebGL), caméra
DISPLAY=:1 .venv-projet/bin/python -m pytest -q atelier/tests/test_diagnostic_navigateur.py atelier/tests/test_seance_navigateur.py \
  atelier/tests/test_borne_navigateur.py atelier/tests/test_demo_navigateur.py atelier/tests/test_assemblage_vague6.py   # vague 6
E2E_DOMAINE=101 tests_e2e/tout.sh 37 38 39 40 41 42                          # vague 6 : diagnostic, boîte noire, borne, voix, démo
DISPLAY=:1 .venv-projet/bin/python -m pytest -q atelier/tests/test_mires_js.py atelier/tests/test_mires_navigateur.py \
  atelier/tests/test_recalage_navigateur.py atelier/tests/test_course_navigateur.py                  # vague 7
DISPLAY=:1 E2E_DOMAINE=101 tests_e2e/tout.sh 43 44 45 46 47 48                # vague 7 : mires, PDF, recalage, course, caméra de la tête
```

- La carte 3D a besoin de WebGL : Firefox sans fenêtre n'en a qu'avec l'affichage X de la session
  graphique (`DISPLAY=:1` : aucune fenêtre ne s'ouvre ; `DISPLAY=:0` quand la session est en Wayland : dans
  un terminal de la session, la variable est déjà réglée et le préfixe `DISPLAY=:1` des commandes ci-dessus est
  inutile). Sans lui, la coque passe au Plan 2D, les tests WebGL sont sautés et les critères 32 et 44 répondent
  « en attente ».

- `atelier/tests/test_coque_communs.py` : la mesure de la mise en page dans la page (rien ne déborde, chaque
  élément cliquable de la barre d'outils, du ruban, de l'arbre, du panneau et de la barre de la vue peut être
  amené à l'écran, entier et non recouvert ; ARRÊT visible) et les parcours partagés par les tests et le
  critère 31.
- Critère 31 (`tests_e2e/critere_31_coque.sh`) : la même mesure à 1366 × 768, 1600 × 1000 et 1920 × 1080, en
  Simulation, en Réel et en répétition, pour chaque onglet et chaque commande ; `CRITERE31_CAPTURES=dossier`
  ajoute des captures (accueil et chaque onglet, thèmes sombre et clair). Captures seules :
  `tests_e2e/outils_coque_e2e.py captures --api http://127.0.0.1:8111 --sortie dossier`.
- Critère 36 (`tests_e2e/critere_36_arret.sh`) : l'ARRÊT en simulation (sans verrou), en répétition (guide,
  verrou, Débloquer), par le bouton et Échap dans Firefox, et avec le nœud pilotage (joystick, nœud arrêté) ;
  « Bloquer » puis « Débloquer » ne relance jamais l'ancien trajet (15 s sans mouvement, section 12.15 du plan) ;
  pendant le blocage, les boutons « Y aller » de Naviguer et la commande du ruban sont grisés (« Robot bloqué :
  « Débloquer » d'abord ») et le panneau le dit (`TITRES_IMMOBILE`, champ `immobilise` du guide) : vérifié dans
  Firefox depuis la relecture du 01/11/2026 (`Y_ALLER_GRISE`), comme Échap avec le menu « Y aller » ouvert pendant
  l'attente du retour automatique (l'ARRÊT part : `guideActif` de `js/coque/arret.js`).
- Revue de la vague 5 (`test_coque_navigateur.py`, fin du fichier) : l'arbre replié se rouvre ; un seul vrai
  clic sur ✓ après une saisie enregistre, Tab garde le curseur, Ctrl+S pendant une saisie ; le Plan 2D cadré
  après avoir été caché ; Échap n'arrête que ce qui tourne (`decisionEchap`) ; l'ARRÊT sans réponse et les
  flèches lâchées ; l'ARRÊT (bouton et Échap) sur l'accueil pendant une simulation, absent quand rien ne
  tourne ; « Démarrer » le pilotage depuis le ruban ; ordre et numéros des salles, textes sans jargon.
  Le critère 31 refait ces mesures (`parcours_revue_v5` de `test_coque_communs.py`).
- Les écrans des vagues précédentes ont leurs tests dans Firefox sans fenêtre, réécrits sur les repères de la
  coque : `test_serveur_navigateur.py` (critère 9 : créer, dessiner, carte, salle, simulation, Y aller),
  `test_robot_navigateur.py`, `test_principal_navigateur.py`, `test_passants_navigateur.py`,
  `test_guide_navigateur.py`, `test_pilotage_navigateur.py`, `test_pilotage_vue_navigateur.py`,
  `test_equipe_navigateur.py`.

## Où sont passés les anciens onglets

| Avant (vagues 1 à 4) | Maintenant |
|---|---|
| Lieux | l'accueil (liste, Nouveau lieu) ; la fiche du lieu : clic sur le lieu dans l'arbre |
| Monde, Carte | Simulation › Dessiner (la carte se refait seule après « Enregistrer » ; Avancé : Refaire la carte) |
| Salles, Itinéraires, Zones | Placer (Simulation et Réel) ; l'accueil (point principal) : commande « Accueil » |
| Simulation | Simulation › Simuler ; la répétition et le vrai robot : Réel › Naviguer (repérage, Y aller, bloquer) ; passants, guide, faux visiteur : Simuler › Avancé et le panneau |
| Scan | Réel › Scanner ; le scan simulé : Simulation › Simuler › Avancé › Scan simulé |
| Pilotage | Réel › Piloter (la vue du robot au centre, deux joysticks en surimpression ; postures et gestes dans le ruban ; Spectacle : danses et chorégraphies) |
| Personnalités, Dialogues, Caméra | Équipe |

Les détails de chaque écran (repérage, passants, comportement du guide, pilotage, équipe) sont dans les
sections 10.8, 11 et 12 du plan (`docs/plan-atelier-multi-agents.md`).
