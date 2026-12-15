# Robot d'accueil G1

Poste de développement du projet robot d'accueil sur Unitree G1 EDU.
Ubuntu 22.04, ROS 2 Humble, SDK Unitree, simulation MuJoCo.

## Les commandes

Toutes les commandes s'utilisent dans un terminal ouvert après l'installation (Ctrl+Alt+T).

| Commande | À quoi elle sert | Robot nécessaire |
|---|---|---|
| `g1-sim-marche` | G1 qui marche dans MuJoCo, piloté à la manette ou au clavier | non |
| `g1-sim` | Simulateur officiel Unitree : G1 complet relié au SDK | non |
| `g1-sim-demo` | Exemple bas niveau d'Unitree joué dans `g1-sim` | non |
| `g1-etat lo` | État du G1 simulé, en lecture seule | non |
| `source ~/robot-g1/setup/robot.sh` | Relier le PC au robot par le câble Ethernet | oui |
| `g1-etat` | État du vrai G1, en lecture seule | oui |
| `g1-telecommande` | Ce que le G1 reçoit de sa télécommande Unitree (`lo` : simulateur) | oui |
| `g1-releve` | Relevé du robot (version, sujets publiés, LiDAR, Jetson) dans `docs/releves/` | oui |
| `g1-nuage` | Affiche dans RViz le nuage de points du LiDAR publié sur le réseau | oui |
| `g1-premiers-pas` | Premiers tests : voix, LED, gestes, quelques pas | oui |
| `g1-manette` | Piloter le vrai G1 à la manette | oui |
| `g1-manette-virtuelle` | Manette Xbox virtuelle (clavier ou souris), vue comme une vraie | non |
| `g1-personnes` | Détecter et suivre les personnes (webcam ou caméra) | non |
| `g1-parler "texte"` | Voix française hors ligne (Piper) | non |
| `g1-ecouter` | Reconnaissance vocale en français (Vosk, faster-whisper) | non |
| `g1-atelier` | Atelier G1 : décrire ou scanner un lieu, fabriquer la carte, essayer le guide dans Gazebo (section ci-dessous) | non (oui pour scanner un vrai bâtiment) |
| `g1-jetson` | Conteneur de la navigation sur le Jetson du robot : construire, envoyer, démarrer, arrêter (section « Le vrai robot ») | oui (non avec `--local`) |
| `g1-pilotage` | Piloter le G1 comme Réel › Piloter de l'Atelier : postures, gestes, voix, LED, danses, chorégraphies (section « Pilotage et danses ») | oui (non contre le faux G1) |
| `g1-visiteurs` | Les visiteurs vus par la caméra de poitrine (YOLO) : cadres, distances, `/visiteurs/detectes` (section « L'équipe ») | non (oui pour la caméra du robot) |
| `g1-diagnostic` | « Vérifier le robot » en une commande : câble, réseau, services de cartographie, mode, batterie, Jetson ; dit quoi faire (section « Vérifier le robot ») | oui (non avec `--mode repetition`) |
| `g1-seance` | La boîte noire des séances avec le robot : liste, rapport, `.zip` à donner à Claude (section « La boîte noire ») | non |
| `g1-voix` | La voix du robot : ses phrases dites par son haut-parleur (Piper sur le PC), par la borne ou par la synthèse d'Unitree (section « La démo d'accueil ») | non (oui pour le haut-parleur du robot) |
| `g1-accueil` | Le nœud de la démo d'accueil, lancé d'habitude par Équipe › Démo › Lancer la démo (section « La démo d'accueil ») | non |
| `g1-mire` | Les mires ArUco : `imprimer --lieu L` (le PDF des mires des points), `mires --lieu L` (leur liste) ; `voir`, `aller`, `suivre` avec la mire « origine » (section « Les mires ArUco des points et le recalage ») | non pour imprimer (oui pour voir, aller, suivre) |
| `g1-camera-tete` | La caméra de la tête (RealSense du Jetson) sans la navigation : `demarrer`, `voir`, `etat`, `arreter` (section « La caméra de la tête ») | oui |
| `g1-recalage` | Le recalage du robot sur les mires des points, lancé d'habitude par l'Atelier avec la navigation (section « Les mires ArUco des points et le recalage ») | non (répétition) |

Le calendrier jour par jour, avec toutes les commandes de chaque étape, est sur la page du
projet : https://claude.ai/artifact/3sjPDb9CYcwJGrTZ8vgxNP

Chaque commande accepte `--help`. Pour arrêter une commande : **Ctrl+C** dans le terminal,
ou fermer la fenêtre MuJoCo.

Si un terminal répond « commande introuvable », il a été ouvert avant l'installation :
tapez `source ~/.bashrc` ou ouvrez-en un nouveau.

## Atelier G1 : décrire un lieu et y essayer le guide

L'Atelier G1 sert à décrire un bâtiment (murs, portes, meubles, piétons), à en tirer la carte
de navigation, à placer les salles et les itinéraires, puis à essayer le guide dans Gazebo,
**sans robot**. Il sait aussi **scanner** un étage avec le LiDAR, en simulation ou avec le vrai
G1 (section « Scanner un lieu »). Le même lieu servira ensuite au vrai G1 : seule la carte (scan
au lieu du monde dessiné) et le moteur de déplacement changent.
Plan : `docs/plan-atelier-multi-agents.md`. Décisions et état : `docs/journal-atelier.md`.

### Le plus simple : l'interface web

```bash
g1-atelier                 # ouvre http://localhost:8000 dans le navigateur
```

L'Atelier s'ouvre sur un **accueil** (comme « Nouveau document » de SolidWorks) : deux grandes
cartes, **Simulation** (dessiner un lieu et essayer le guide sur l'ordinateur, sans robot) et
**Robot réel** (scanner le bâtiment, placer les salles et guider le vrai G1 ; la case **Répétition
sans robot** joue tout contre un faux G1 dans Gazebo). Choisissez un lieu (ou « Nouveau lieu »),
puis **Ouvrir**. En Robot réel, l'accueil vérifie aussi le câble, le robot et la télécommande.

L'espace de travail ne défile jamais. Il a l'allure d'un logiciel de bureau (SolidWorks, CATIA, MATLAB), aux
couleurs de la charte de l'équipe Sinan : thème clair, ou sombre avec ◐ ; la barre de titre est bleu nuit, et
un liseré orange la surmonte quand on travaille avec le vrai robot (règles : `atelier/web/DESIGN.md`) :

- la **barre d'outils** : ⌂ (retour à l'accueil), lieu et étage, mode, Annuler / Rétablir,
  **Enregistrer**, et le gros bouton **ARRÊT** : il arrête le guide, la téléopération et le
  pilotage en moins d'une seconde, et en Réel il bloque le robot jusqu'à **Débloquer**. La touche
  **Échap** envoie l'ARRÊT dès que le robot bouge ou peut repartir seul (retour automatique prévu,
  départ qui attend la navigation), même si elle ferme aussi un menu ; quand quelque chose tourne
  (simulation, navigation, pilotage), aussi, sauf si elle ferme seulement le menu ou la fenêtre, ou
  annule la saisie ou l'outil en cours. Revenu à l'accueil pendant une navigation, l'ARRÊT y est aussi ;
- le **ruban**, avec de grosses icônes ; ce qui est rare est dans son menu **⚙ Avancé** :

| Mode | Onglets du ruban |
|---|---|
| Simulation | **Dessiner** (murs, passages, meubles, piétons, départ ; la carte se refait seule à « Enregistrer »), **Placer** (salle, accueil ★, nœud, relier, zones interdites et lentes), **Simuler** (Lancer, Arrêter, Y aller, Accompagner, Retour ; Avancé : faux visiteur, passants, réglages du guide, scan simulé), **Équipe** |
| Robot réel | **Scanner** (Scan, Fin, Utiliser cette carte), **Placer** (sur le nuage du scan, en 3D), **Naviguer** (Vérifier le robot, Lancer, Repérer, Y aller, Bloquer, Débloquer, Arrêter ; Avancé : Terminer la séance, Rapport de séance), **Piloter** (prendre la main, postures, gestes, voix, lumière, joysticks ; Spectacle : danses, chorégraphies), **Équipe** (personnalités, dialogues, caméra ; Démo : Lancer la démo, Arrêter la démo, Borne ; Avancé : Réglages de la démo) |

- l'**arbre du lieu** à gauche (étage, carte, monde, ★ accueil et salles, itinéraires, zones, scans,
  équipe ; ⚠ sur ce que « Vérifier le lieu » signale) ;
- la **vue** au centre : **3D** (le nuage de points du scan en Réel, coloré par la hauteur, plafond
  caché ; le monde en volumes et la carte 2D au sol en Simulation ; l'accueil en étoile ambre, les
  salles en épingles numérotées, les itinéraires, les zones, le robot et les piétons en direct),
  **Plan 2D** (pour dessiner le monde, les itinéraires et les zones) ou **Caméra** (en Réel) ;
  gestes en 3D : glisser = tourner, clic droit ou Maj = déplacer, molette = zoom vers le pointeur,
  F = tout voir ; boutons Dessus, Iso, Face, Recadrer ;
- le **panneau** à droite : le formulaire de la commande en cours, ✓ Enregistrer et ✗ Annuler.

**Placer un point en 3D** (Placer › Accueil ou Salle) : un clic sur le sol pose le point, un glissé
depuis le point règle son orientation (par pas de 15°, Maj : libre), x, y et l'angle se corrigent à
droite, puis ✓ Enregistrer. Les fichiers et les coordonnées sont les mêmes qu'en Plan 2D.
Ctrl+C dans le terminal arrête le serveur, et avec lui la simulation et la navigation. Les anciennes
adresses (`#salles`, `#simulation`, `#pilotage`…) mènent au bon endroit. Détails :
`atelier/web/LISEZMOI.md`.

Depuis la vague 4 (section 11 du plan) : le **point principal** du lieu (l'accueil : départ de la
simulation, pose du repérage, retour après chaque visite), des **passants** que le robot contourne
ou attend, l'**accompagnement** du visiteur et le retour automatique, **Piloter** (postures,
joystick, gestes, voix, LED, danses du robot, chorégraphies) et l'**Équipe** (personnalités,
dialogues, caméra). Depuis la vague 5 (section 12) : cette interface, la carte 3D, le scan corrigé,
la vitesse minimale du pont et la caméra de poitrine. Depuis la vague 6 (section 13) : **Vérifier le
robot** (le diagnostic en un clic), la **boîte noire** de chaque séance avec le robot (badge
« ● Enregistrement » et rapport de séance) et la **démo d'accueil** (borne visiteur sur une tablette,
voix du robot). Depuis la vague 7 (section 14) : les **mires ArUco** des points (posées au sol ou au mur à
côté d'un point, PDF à imprimer), le **recalage** du robot sur ces mires à chaque arrivée, la **caméra de la
tête** lancée avec la navigation et le **mode course** pour naviguer. Chacun a sa section ci-dessous.

### Les mêmes étapes en ligne de commande

Sur le lieu fourni `demo` (lycée de 30 × 20 m, deux couloirs, accueil et cinq salles) :

```bash
g1-lieu valider --lieu demo                                 # vérifie les fichiers et dit quoi corriger
g1-monde generer --lieu demo --etage rdc                    # monde Gazebo, carte 2D, masque des zones interdites
g1-monde simuler --lieu demo --etage rdc --sans-fenetre     # terminal 1 : Gazebo, robot proxy, piétons
g1-guide navigation --lieu demo --etage rdc --simu          # terminal 2 : Nav2, routeur et guide
g1-guide aller b204                                         # terminal 3 : le robot y va (suit l'état jusqu'à l'arrivée)
g1-guide stop                                               # arrêt immédiat
```

Sans `--sans-fenetre`, Gazebo s'ouvre dans une fenêtre. `--lieu` accepte un id (dossier de
`~/robot-g1/lieux/`) ou un chemin.

| Commande | À quoi elle sert |
|---|---|
| `g1-atelier [--port 8000] [--sans-navigateur] [--hote 0.0.0.0]` | Le logiciel web (`--hote 0.0.0.0` : depuis une tablette du réseau) |
| `g1-lieu creer ID --nom "Nom"`, `g1-lieu valider --lieu L`, `g1-lieu liste` | Créer, vérifier (fichiers de l'équipe compris), lister les lieux |
| `g1-lieu migrer --lieu L [--a-blanc] [--depuis-depart]` | Donne au lieu son point principal (la salle `accueil`), après une sauvegarde (section « Le point principal ») |
| `g1-monde generer --lieu L --etage E` | Monde Gazebo `.sdf`, carte `.pgm`/`.yaml` et masque, depuis le monde dessiné |
| `g1-monde simuler --lieu L --etage E [--sans-fenetre] [--jumeau]` | Gazebo avec le robot proxy (taille du G1, LiDAR à 1,245 m) et les piétons ; `--jumeau` : le faux G1 (répétition) |
| `g1-guide navigation --lieu L --etage E --simu [--localisation unitree\|amcl] [--pont auto\|oui\|non] [--vitesse-max 0.2]` | Nav2, routeur et guide (sans `--simu` : vrai robot) ; `--localisation unitree` : relais et repérage d'Unitree, avec le pont |
| `g1-guide aller ID [--accompagner] [--sans-retour]`, `g1-guide stop`, `g1-guide etat` | Envoyer le robot vers une salle (en accompagnant le visiteur, sans retour seul au point principal), l'arrêter, voir l'état du guide |
| `g1-banc --lieu L --etage E --trajets 20 --lancer` | Banc de test : trajets tirés au sort, résultats en CSV dans `journaux/` |
| `g1-banc --scene ID [--reaction aucune\|arret\|ecart]` | Banc d'une scène de passants (copie du lieu, simulation lancée, trajets, seuils ; section « Les passants ») |
| `g1-slam scan-debut`, `scan-fin --nom N`, `relocaliser`, `aller`, `pause`, `reprendre`, `arreter` | Service de cartographie du G1 (`--faux` : faux service, à lancer avec `g1-slam faux-service` ; `g1-slam faux-service --jumeau --lieu L --etage E` : celui de la répétition) |
| `g1-carte-3d --lieu L --etage E --enregistrement DOSSIER` | Enregistrement ros2 bag → nuage 3D `.pcd` |
| `g1-carte-2d --lieu L --etage E` | Nuage 3D → carte 2D de navigation |
| `g1-salle ajouter "Nom" --lieu L` | Ajoute une salle à la position actuelle du robot |
| `g1-scan demarrer\|arreter\|etat\|traiter\|adopter --lieu L …` | Le scan intégré, comme Scan, Fin et « Utiliser cette carte » de Réel › Scanner (section suivante) |
| `g1-scan traiter --lieu L --session S --refaire` | Refait le traitement d'un scan fini, même adopté, avec la chaîne d'aujourd'hui ; les résultats d'avant sont gardés dans `ancien_<date>/` (à réadopter) |
| `g1-scan carte-unitree --lieu L [--etage E] [--delai 60]` | Enregistre la carte d'Unitree (`/unitree/slam_relocation/global_map`, publiée pendant « Repérer le robot ») dans `cartes/<etage>_unitree.pcd` |
| `g1-visiteurs [--lieu L] [--source robot\|N\|/dev/…\|video.mp4] [--image] [--fenetre]` | Les visiteurs vus par la caméra de poitrine (YOLO pose et suivi), publiés sur `/visiteurs/detectes` (section « L'équipe ») |
| `g1-jetson construire\|envoyer\|demarrer\|arreter\|etat\|journal\|verifier …` | Le conteneur de la navigation sur le Jetson (section « Le vrai robot » ; `--local` : sur le PC) |
| `g1-diagnostic [--mode reel\|repetition] [--rapide] [--json]` | « Vérifier le robot » : chaque point OK, Attention, Problème ou Inconnu, avec ce qu'il faut faire ; code 0 si rien n'est à régler (section « Vérifier le robot ») |
| `g1-diagnostic --action demarrer-services\|retablir-cable\|cable-automatique` | Une action du diagnostic (services de cartographie, connexion du câble), après la réponse « oui » |
| `g1-seance demarrer\|arreter\|etat\|liste`, `g1-seance rapport\|exporter ID\|derniere [--sans-bag]` | La boîte noire : ouvrir ou terminer la séance de l'Atelier qui tourne, la liste des séances, refaire un rapport, le `.zip` d'une séance (section « La boîte noire ») |
| `g1-accueil --lieu L [--etage E]` | Le nœud de la démo d'accueil (section « La démo d'accueil ») |
| `g1-voix --lieu L [--sortie robot\|borne\|robot_tts] [--volume N] [--voix fr_FR-siwis-medium] [--vitesse 1.0]` | La voix du robot seule ; `g1-voix --mesurer` : le temps de synthèse de Piper sur ce PC |

Chaque commande a un alias `gl-…` et accepte `--help`.

### Scanner un lieu

Le scan fabrique la **carte 2D** de navigation d'un étage et son **nuage de points 3D** (celui de la
vue 3D), à partir de ce que voit le LiDAR du robot. Tout se fait dans **Réel › Scanner** : **Scan**
pour commencer, **Fin** pour arrêter, puis **Utiliser cette carte** ; le reste est automatique.
Depuis la vague 5, il n'y a plus de reconnaissance des tables et des chaises : la carte et le nuage
sont gardés tels quels (le nuage montre déjà les meubles), et le monde de simulation d'un étage
scanné est la carte extrudée sur 1,5 m, en un seul maillage.

**Avec le vrai robot sur REMI** : lancez l’Atelier avec `bash setup/navigation-wifi.sh IP_JETSON`.
Dans **Robot réel › Scanner**, le LiDAR et l’odométrie sont enregistrés directement sur la Jetson.
Le nuage s’affiche après **Fin**, une fois l’enregistrement transféré au PC. Le robot reste piloté
à la télécommande. Voir [le scan sur REMI](docs/jetson.md#scanner-un-lieu-sur-remi).

**Avec le vrai robot sur Ethernet** : le PC suit le robot au câble et reçoit les données en direct.
Une personne pilote le robot à la télécommande et l'autre suit avec le PC et un câble de 2 à 5 m.

1. Robot allumé et debout en mode marche, **sur le point de départ** (il deviendra l'origine de la
   carte : le plus simple est d'y mettre le point principal) ; dans l'appli Unitree, les services
   `unitree_slam` et `lidar_driver` sont activés.
2. Branchez le câble, puis dans un terminal : `source ~/robot-g1/setup/robot.sh` (doit dire « le
   robot répond »), puis `g1-atelier`.
3. Accueil : **Robot réel**, le lieu, **Ouvrir**. **Scanner › Scan** : le PC demande au robot de
   commencer sa cartographie (commande 1801) et enregistre ce qu'il publie
   (`/unitree/slam_mapping/points` et `/unitree/slam_mapping/odom`). L'écran passe en plein écran
   sombre, comme « 3D LiDAR Mapping » d'Unitree Explore : le nuage se remplit en direct, coloré par la
   hauteur, avec le trajet du robot, la durée, la distance et le nombre de points. Sans câble,
   l'Atelier répond « Robot non détecté » et ne lance rien.
4. Promenez le robot **lentement** dans tout l'étage (moins de 0,5 m/s, virages lents, personne entre
   le robot et les murs), câble lâche. Il se pilote à la télécommande, qui reste l'arrêt d'urgence.
5. Revenez au point de départ, puis **Fin** : le robot enregistre sa propre carte (commande 1802,
   fichier `<etage>_<session>.pcd` sur le robot) et le PC fabrique en quelques secondes la carte 2D
   et le nuage : tous les nuages sont gardés (même avec des horodatages nuls, comme sur le G1), les
   passants sont retirés depuis la vraie position du capteur, et le sol est trouvé comme un plan
   (même un peu penché) : plus de « damier » sur la carte.
6. Regardez la carte et le nuage, puis **Utiliser cette carte** : elle devient la carte de l'étage,
   le nuage devient celui de la vue 3D (`cartes/<etage>.nuage.bin`) et le monde de simulation devient
   la carte extrudée. Les salles, les itinéraires et les zones ne bougent pas (mêmes coordonnées) ;
   si l'étage avait un monde dessiné (autre repère), replacez-les.

**En simulation** (sans robot, pour essayer ou pour préparer) : **Simulation › Simuler › ⚙ Avancé ›
Scan simulé** : le robot simulé de Gazebo, à la taille du G1, scanne le monde dessiné de l'étage.
Cochez **Exploration automatique** pour qu'il fasse seul le tour des couloirs des itinéraires ;
sinon, conduisez-le avec les flèches de l'écran ou du clavier (il s'arrête dès qu'on lâche). Pour
s'entraîner au déroulé du vrai robot sans robot : **Robot réel** avec **Répétition sans robot**, puis
Scanner (faux service de cartographie et robot simulé).

Les mêmes étapes en ligne de commande :

```bash
g1-scan demarrer --lieu demo --etage rdc --mode simu --explorer   # « Scan » : rend la main tout de suite
g1-scan etat --lieu demo                                          # où en est le scan
g1-scan arreter --lieu demo --attendre                            # « Fin », puis attend la carte et le nuage
g1-scan adopter --lieu demo --session 2026-10-25_17h42            # « Utiliser cette carte »
g1-scan traiter --lieu seance --session 2026-10-27_14h22 --refaire   # refait le traitement d'un vieux scan
g1-scan carte-unitree --lieu seance --etage rdc                   # la carte d'Unitree, pendant « Repérer le robot »
```

Vrai robot : `--mode robot` (câble branché et `source ~/robot-g1/setup/robot.sh` fait) ;
répétition sans robot : `--mode robot --repetition`. Chaque scan est rangé dans
`lieux/<id>/scans/<date>_<heure>/` (enregistrement, aperçu, carte, nuage 3D `nuage.pcd`, nuage
d'affichage `nuage_affichage.bin`, `rapport.json` avec les nuages gardés, la base de temps, le plan du
sol et les passants retirés). `--refaire` range les résultats d'avant dans `ancien_<date>/`, sans
rien effacer ; la session est alors à réadopter. L'enregistrement pèse environ 100 Mo par minute de
scan ; il n'est pas sauvegardé par Git : gardez-en une copie (le scan du 27/10 est aussi dans
`~/robot-g1-donnees/2026-10-27_seance1/`).

**Le scan du 27/10** (lieu `seance`, étage `rdc`) a été retraité et adopté le 31/10 avec la nouvelle
chaîne : 2 327 nuages gardés sur 2 327 (953 avant), 299 558 points (158 791 avant), sol penché de
0,58° trouvé, plus de damier ; la carte nettoyée à la main n'est plus nécessaire. La copie d'avant est
dans `lieux/seance/sauvegardes/`.

### Le point principal

Chaque lieu a **un seul point principal** : l'accueil, où le robot attend les visiteurs. C'est une
salle de `salles.yaml` qui porte l'étiquette `principal`, avec une flèche (le sens du robot). Il sert
à trois choses :

- la **simulation** part de lui (le départ du robot du monde de son étage le suit) ;
- le **repérage** du vrai robot part de lui : on pose le robot sur le point principal, dans le sens
  de la flèche, puis « Repérer le robot » (plus besoin de la marque au départ du scan) ;
- le **retour** : après chaque visite, le guide revient seul au point principal et se tourne dans le
  sens de la flèche.

Dans l'Atelier, **Placer › Accueil** : le point principal est l'étoile ambre avec sa flèche, en 3D
comme en Plan 2D. Un clic sur le sol le pose, un glissé depuis l'étoile le tourne (par pas de 15°),
puis ✓ Enregistrer. Pour donner ce rôle à une autre salle : choisissez-la, puis **« Faire de cette
salle l'accueil »**. On ne peut pas supprimer le point principal sans en avoir choisi un autre. Un lieu d'avant la vague 4 sans
étiquette prend la salle `accueil` ; un lieu sans point principal du tout est refusé par
`g1-lieu valider`, et l'Atelier refuse d'y lancer la simulation.

Pour donner explicitement son point principal à un lieu existant (une sauvegarde est faite d'abord
dans `lieux/<id>/sauvegardes/`, avec un `LISEZMOI.txt` pour revenir en arrière) :

```bash
g1-lieu migrer --lieu bomboclat --a-blanc      # montre ce qui changerait, sans rien écrire
g1-lieu migrer --lieu bomboclat                # sauvegarde, puis étiquette « principal » sur la salle accueil
g1-lieu migrer --lieu L --depuis-depart        # le point principal prend d'abord la pose du départ du robot
g1-lieu valider --lieu bomboclat               # vérifie tout, fichiers de l'équipe compris
```

`lieux/demo` (la référence des tests) n'est jamais migré. API : `GET` et `PUT
/api/lieux/{id}/principal` (`{salle?, x?, y?, theta?}`).

### Les passants

Dans Gazebo, chaque piéton du monde est un **corps** (cylindre de 0,25 m de rayon, 1,7 m de haut)
que le LiDAR voit et que le robot ne peut pas traverser, et il **réagit** au robot (champ `reaction`
d'un piéton, Simulation › Dessiner) : `ecart` (défaut : il ralentit et s'écarte, ou attend 8 s au plus s'il
ne peut pas passer), `arret` (il s'arrête), `aucune` (il ne voit pas le robot : le pire cas).
`g1-monde simuler … ` lance les corps (argument `pietons:=corps` de `simulation.launch.py`, ou
`acteurs` pour les silhouettes de la vague 1).

Ce que fait le robot : il garde ses distances (carte des coûts locale, inflation de 0,9 m), voit les
obstacles bas de 0,15 à 1,9 m, ralentit de moitié quand un obstacle (une personne) est à moins de
1 m devant lui ou à moins de 0,7 m tout autour, et s'arrête à 0,4 m. Si une personne lui bouche le passage (aucun
progrès depuis 3 s, une personne vue à moins de 2,5 m devant lui ou dans la direction du couloir),
il **s'arrête et attend** (« Pardon, puis-je passer ? »), repart quand le passage est libre
(« Merci ! »), ou prend un autre couloir après 20 s (`delai_passant_s`).

Scènes de test (`atelier/monde/scenes/`, sur des copies du lieu `demo`) : `immobile_couloir`,
`en_face`, `coupe_route`, `groupe_couloir`, `groupe_reste`, `foule`, `accompagnement` :

```bash
g1-banc --scene immobile_couloir                  # copie du demo, simulation sans fenêtre, 5 trajets, seuils
g1-banc --scene en_face --reaction ecart          # même scène, piétons qui s'écartent
g1-banc --scene foule                             # les 5 piétons du demo, 20 trajets tirés au sort
```

Le CSV (dans `journaux/`) compte les contacts, leur cause (robot ou piéton), la distance bord à bord
la plus courte, les attentes de passage et la longueur parcourue. **Simuler › ⚙ Avancé › Passants**
montre les piétons en direct, la distance au plus proche, les scènes et les derniers bancs.

### Accompagnement du visiteur et retour au point principal

Le guide (`g1_nav`) sait maintenant :

- **accompagner** : au départ, le visiteur est la personne vue au LiDAR la plus proche derrière le
  robot (moins de 2,5 m) ; s'il traîne à plus de 2 m, le robot ralentit ; à plus de 3,5 m (ou plus
  vu), il l'attend 30 s au plus, puis abandonne et rentre. Sans visiteur au départ, il part seul ;
- **revenir seul** au point principal 15 s après l'arrivée (ou un abandon, ou un échec) ;
- **se dire perdu** quand le repérage se perd : il s'arrête, attend 30 s au plus de retrouver sa
  position, puis échoue avec un message qui dit quoi faire ;
- **attendre les passants** (section précédente) ;
- **annoncer** chaque étape au visiteur, en français, sur `/guide/evenement` (la voix de l'équipe
  les dit) : « Suivez-moi : direction … ! », « Je vous attends. », « Je retourne à l'accueil. »…

```bash
g1-guide aller b204 --accompagner          # le robot suit le visiteur des yeux, ralentit ou l'attend
g1-guide aller b204 --sans-retour          # il reste à b204
g1-guide aller principal                   # retour au point principal
g1-guide navigation --lieu L --etage E --simu --sans-personnes   # sans détecteur de personnes
```

Les délais se règlent par lieu, dans une section facultative de `lieu.yaml` :

```yaml
guide: {retour_auto: true, delai_avant_retour_s: 15, delai_visiteur_s: 30, distance_ralentir_m: 2.0,
        distance_attendre_m: 3.5, ralenti: 0.5, delai_perdu_s: 30, delai_passant_s: 20}
```

Dans **Simuler** : les cases **Accompagner** et **Retour**, puis **Y aller** vers une salle ; en Réel
(**Naviguer**), le bouton « Accompagner un visiteur » du panneau **Visite guidée**. Le panneau montre
l'état du guide et du visiteur et les derniers événements.
**⚙ Avancé › Faux visiteur** (Suivre, Traîner, Partir) joue un visiteur dans Gazebo, et **Réglages du
guide** règle les délais ci-dessus.

### Pilotage et danses

**Réel › Piloter** pilote le robot comme l'appli Unitree Explore (en Réel seulement : vrai robot ou
répétition). La vue du robot est au centre, avec deux **joysticks** en surimpression (tactiles sur une
tablette) ; le ruban donne **Prendre la main** / **Rendre la main**, **Postures**, **Gestes**,
**Voix**, **Lumière**, et le groupe **Spectacle** ; le bouton **ARRÊT** de la barre d'outils (touche
Échap dès que le robot bouge) reste toujours là ; en répétition, si le pilotage n'est pas démarré,
la première commande du ruban s'appelle **Démarrer** :

- **Postures** : 500 démarrer, 706 accroupi ↔ debout, 702 se relever, 3 s'asseoir ; **⚙ Avancé ›
  Portique** : 1 amortir et 0 couple nul, seulement avec la case « robot au portique » et une double
  confirmation ;
- **joysticks** : le robot s'arrête seul 0,5 s après le dernier ordre, ou dès que la page ou le Wi-Fi
  se coupe ; un manche à peine incliné fait marcher à 0,2 m/s (le robot ne marche pas plus lentement) ;
  refusés quand le robot est assis ou pas démarré ; **après un ARRÊT, un manche resté tenu ne relance
  pas le robot** : il faut le lâcher, puis le reprendre ;
- **Spectacle › Danses** : la liste lue dans le robot ; 401, 402 et 403 sont toujours interdites ;
  chaque danse demande la case « zone libre de 2 à 3 m autour du robot » ; permises en mode marche
  (500, 501 ou 801 : le vrai G1 marche en 501) ;
- **Spectacle › Chorégraphies** : éditeur à ligne de temps (poses des bras, pas de marche, gestes, LED,
  paroles, musique) et **aperçu 3D** du G1 avant de jouer. Les bras passent par rt/arm_sdk avec des
  rampes, des angles et des vitesses bornés ; les jambes restent au contrôleur d'Unitree. Un pas plus
  lent que 0,2 m/s est joué deux fois plus vite pendant deux fois moins longtemps (même trajet), avec
  un avertissement.

**La Vue du robot** (au centre de Piloter) montre ce que fait le robot, sans rien commander :

- une **carte** du lieu en cours avec la position et le cap du robot et les passants (en répétition
  et avec le robot, après **Naviguer › Repérer**) ; « Suivre le robot » la recentre ;
- **le G1 en 3D** : la posture d'après le mode du robot (debout, accroupi, assis, amorti), les
  jambes qui marchent avec le joystick, les gestes des bras et la danse du robot en **aperçu
  approché** (le vrai mouvement est dans le robot ; une danse montre sa barre de progression), et
  une chorégraphie de l'Atelier avec ses **vraies poses** ;
- la **caméra de la tête** : avec le robot, quelques images par seconde (bouton « Voir » /
  « Couper », seulement quand la vue est à l'écran) ; en répétition, une image de remplacement, et
  « Voir » montre l'image de test du faux G1 (toute la chaîne de la vidéo est essayée).

**Un seul maître des mouvements** : tant que le guide a la main, le pilotage refuse joystick,
postures, gestes et danses (voix, LED et ARRÊT restent permis) ; quand le pilotage a la main, le
guide refuse les visites et le pont ignore Nav2. **ARRÊT est toujours permis.** La télécommande
reste l'arrêt d'urgence (une danse du robot ne s'interrompt que par elle).

```bash
g1-pilotage noeud                              # simulation ou répétition : le nœud pilotage sur le PC
g1-pilotage prendre                            # prendre la main (--forcer pendant une visite : le guide s'arrête)
g1-pilotage posture 706                        # accroupi ↔ debout
g1-pilotage geste 26                           # grand salut (99 : relâcher les bras)
g1-pilotage dire "Bonjour" ; g1-pilotage led 0 120 255 ; g1-pilotage volume 70
g1-pilotage danses --lire                      # la liste des danses du robot
g1-pilotage danse 604 --zone-libre             # une danse courte, zone libre confirmée
g1-pilotage verifier exemple_kpop              # vérifie une chorégraphie (limites, vitesses, pas)
g1-pilotage jouer exemple_kpop --zone-libre    # la joue
g1-pilotage arret                              # ARRÊT
g1-pilotage rendre                             # rendre la main au guide
g1-pilotage importer-video danse.mp4 --id ma_danse   # bras d'une vidéo filmée de face (pose YOLO, hors ligne)
```

Dans l'Atelier, en répétition : bouton **« Démarrer le pilotage »** de Piloter (le nœud tourne sur le
PC, contre le faux G1). Avec le robot : le nœud tourne dans le conteneur du
Jetson (`G1_PILOTAGE=1`, défaut de `g1-jetson demarrer`), joint par le Wi-Fi ou le câble :
`G1_PILOTAGE_URL=http://<adresse du Jetson>:8010 g1-atelier` (jeton partagé dans
`opt/jetson/jeton_pilotage`, ou `G1_PILOTAGE_JETON`). Les chorégraphies sont dans
`~/robot-g1/choregraphies/` (`exemple_kpop` : 29 s sur un battement généré) ; vos musiques vont dans
`choregraphies/musique/`, jamais dans Git. Détails : `ws/src/g1_pilotage/LISEZMOI.md`.

La caméra de la tête passe par le service `videohub` du robot (une image JPEG à chaque demande,
5 par seconde au plus, partagée entre les pages) : le nœud pilotage la demande seulement quand une
page la regarde, et l'Atelier la relaie (`GET /api/pilotage/camera`). Le flux H264 de
`/frontvideostream` n'est jamais lu. Le 19/11, `videohub` ne répondait pas sur ce robot : la caméra
de la tête se lit maintenant par la RealSense du Jetson (section « La caméra de la tête »).

### L'équipe : personnalités, dialogues, caméra

Trois fichiers facultatifs du lieu, chacun avec son écran (ruban **Équipe**) et un bouton « Partir de
l'exemple » :

- `personnalites.yaml` (**Équipe › Personnalités**) : les modes du robot (salutation, voix et son
  nom, couleur de la LED, geste de salut, vitesse maximale, phrases du guide) ; la personnalité
  active part sur `/personnalite/active` : le guide applique sa vitesse maximale, le nœud pilotage
  sa LED ;
- `dialogues.yaml` (**Équipe › Dialogues**) : le chatbot à règles (guider, dire, personnalité, stop,
  geste) ; « Essayer » montre la réponse d'une phrase sans rien faire bouger ;
- `camera.yaml` (**Équipe › Caméra** ; ⚙ Avancé › Réglages de la caméra) : la See3CAM_11CUG, sa
  position sur le robot (tangage positif : vers le bas), l'exposition, les images publiées, la
  détection des visiteurs et l'étalonnage des distances.

**La caméra de poitrine** (vague 5) : la See3CAM_11CUG, branchée sur un port USB 3 du Jetson, est
passée au conteneur par `g1-jetson demarrer` quand elle est là (sinon il démarre sans) ; le nœud
`camera_usb` de `g1_equipe` règle l'exposition automatique, lit l'image en 1280 × 720 et publie un
JPEG de 640 pixels à 10 images par seconde sur `/camera_poitrine/image/compressed`. Sur le PC,
**`g1-visiteurs`** (YOLO pose et suivi, sur la carte graphique) trouve les personnes, estime leur
distance et publie `/visiteurs/detectes` ; l'Atelier montre l'image en direct avec un cadre autour de
chaque visiteur (vue **Caméra** de Naviguer, en incrustation dans Naviguer, et **Équipe › Caméra** ;
Piloter garde sa caméra de la tête).

```bash
ros2 run g1_equipe camera_usb                                   # la caméra branchée sur ce PC, sans conteneur
g1-visiteurs --source robot --image                             # les visiteurs de l'image du robot, cadres dessinés
g1-visiteurs --source /dev/v4l/by-id/<la See3CAM>-video-index0 --fenetre --sans-ros   # essai local, fenêtre (q : quitter)
```

Pour essayer sans la caméra ni la voix de l'équipe (simulation lancée) :

```bash
ros2 run g1_equipe dialogue --ros-args -p lieu:=demo -p etage:=rdc     # chatbot d'exemple et relais
ros2 run g1_equipe voix_journal                                         # écrit ce que le robot dirait
ros2 topic pub --once /visiteur/texte std_msgs/msg/String "{data: 'je cherche la salle b204'}"
```

Le robot répond (« Je vous emmène à Salle B204. Suivez-moi ! ») et le guide y va. Le guide pour les
coéquipiers (sujets, formats, comment brancher la See3CAM, le chatbot et la voix) :
**`docs/integration-equipe.md`**.

### La démo d'accueil : borne visiteur et voix du robot

La démo complète du robot d'accueil (vague 6, sections 13.4 à 13.6 du plan), qui marche sans le
chatbot de l'équipe : le robot attend à l'accueil ; un visiteur s'approche (vu par la caméra ou le
LiDAR) ou touche la **borne** (une tablette ou un téléphone) ; le robot le salue, la borne propose
les salles en grandes cartes, le visiteur en touche une (« Je vous accompagne à … ? » Oui), le robot
l'y accompagne (« Suivez-moi ! », la distance restante sur la borne), annonce l'arrivée, puis revient
seul à l'accueil et attend le visiteur suivant.

1. Lancer le guide : en Simulation, **Simuler › Lancer** ; avec le robot, **Naviguer › Lancer**, puis
   **Repérer**. En Simulation, le visiteur à accompagner est le faux visiteur de la scène d'essai
   « Accompagnement d'un visiteur » (Simuler › Avancé › Passants) ; sans lui, le robot part seul et le
   panneau de la démo le signale.
2. **Équipe › Démo › Lancer la démo** : le panneau montre l'état de la démo (« Attend un visiteur »),
   la visite en cours, les statistiques et ce que dit la voix ; Pause, Reprendre et Ramener à
   l'accueil.
3. La borne : sur ce PC, http://localhost:8000/borne ; sur une tablette du même réseau, lancez
   l'Atelier avec `g1-atelier --hote 0.0.0.0`, puis **Équipe › Démo › Borne** montre l'adresse en grand
   et son code QR. Depuis le réseau, seule la borne est permise (ni l'Atelier, ni « Débloquer », ni
   les réglages ; `g1-atelier --distant-complet` rend tout, pour un ordinateur de l'équipe).

**Sécurité** : un ARRÊT, « Bloquer », le robot assis ou muet, le pont arrêté ou le pilotage qui prend
la main mettent la démo **en pause**, et **rien ne repart seul** : « Reprendre » (le robot à l'accueil)
ou « Ramener à l'accueil » (une demande explicite) dans l'Atelier, ou sur la borne en mode opérateur
(un bouton discret et le code opérateur des réglages). Arrêter la démo n'arrête pas le robot : c'est
le rôle de l'ARRÊT.

**Réglages** (**Équipe › ⚙ Avancé › Réglages de la démo**, fichier `demo.yaml` du lieu) : personnalité,
**la voix** (où le robot parle, voix, volume, vitesse ; « Démarrer la voix » et « Essayer » une phrase
sans lancer la démo), les visiteurs (caméra, LiDAR ou borne seule, distance), les délais,
l'accompagnement, le retour seul, le titre et la langue de la borne, le code opérateur, et les salles
cachées de la borne.

**La voix du robot** (`g1-voix`, lancée avec la démo) dit les phrases du robot (salutation, « Direction
… : suivez-moi ! », arrivée, retour, pause, phrases des personnalités et, plus tard, du chatbot) par
l'une de trois sorties : **robot** (voix française de Piper calculée sur le PC, jouée par le
haut-parleur du robot), **borne** (la tablette joue le son ; c'est la sortie de la simulation) ou
**robot_tts** (la synthèse intégrée d'Unitree, dont le français est à vérifier à la séance 2). Une
seule phrase à la fois ; les phrases de sécurité passent devant.

```bash
g1-voix --lieu demo --sortie borne        # la voix seule (Ctrl+C : elle se tait, puis s'arrête)
g1-voix --mesurer                         # temps de synthèse de Piper sur ce PC (environ 0,1 s par phrase)
g1-accueil --lieu demo                    # la démo sans l'Atelier (le guide doit tourner)
```

### Les mires ArUco des points et le recalage

Pour que le robot reste juste au fil des visites (vague 7, sections 14.2 à 14.4 du plan), chaque point
(une salle, l'accueil) peut avoir sa **mire** : une feuille A4 avec un grand marqueur ArUco, posée **au
sol** (le mieux : la caméra de la tête regarde vers le bas) ou **collée au mur** assez bas (30 à 50 cm),
**à côté du point** et non dessus. À chaque arrivée, le robot la regarde avec la caméra de sa tête,
**corrige sa position sur la carte** (il relance le repérage depuis la position donnée par la mire), puis
se place précisément à petits pas : c'est le **recalage** (« homing »).

1. **Placer › choisir un point › bloc « Mire ArUco » › Ajouter une mire** : un numéro libre (13 à 18 sont
   réservés à la mire « origine » de `g1-mire`), au sol, 0,8 m devant le point dans le sens de sa flèche.
   On la déplace et on la tourne dans la carte 3D ou le Plan 2D (commande **Mire ArUco** du ruban), ou en
   chiffres dans le panneau : montage (sol ou mur, hauteur du centre au mur), x, y, orientation, côté.
2. **Où s'arrête le robot ?** « Le point garde sa place » (la mire sert seulement de repère), ou « Le
   robot s'arrête par rapport à la mire » : à telle distance, face à elle ou dos à elle ; **0 m au sol :
   le robot se pose sur la mire** (la navigation l'amène à 0,8 m pour la voir, puis il finit les derniers
   centimètres à l'aveugle avec son odométrie). Au mur, 0,6 m au moins (jamais dans le mur). Le point lié
   suit sa mire ; ces réglages laissent des choix si la patrouille pose problème.
3. **Imprimer les mires** (Placer, ou « Imprimer sa mire » dans le panneau d'un point) : un PDF, une page
   A4 par mire, **à imprimer à 100 %** (jamais « ajuster à la page »). Mesurez le carré noir (150 mm) et le
   trait de 10 cm ; si le carré mesure autre chose, notez la mesure dans le champ « Côté » du point. Posez
   la feuille comme dit la page (au sol : la flèche dans le sens du robot arrêté, scotchée des quatre côtés ;
   au mur : bien droite, le centre à la hauteur écrite).
4. **Vérifier le lieu** signale une mire sous un meuble, tournée vers le mur, ou que la caméra de la tête ne
   verrait pas depuis le point.

Le **recalage** tourne sur le PC (OpenCV), lancé par l'Atelier avec la navigation quand l'étage a au moins
une mire (en simulation, en répétition et avec le robot) : le PC reste donc relié au robot pendant la démo.
Il part tout seul à chaque arrivée et au retour à l'accueil (réglage « Recalage » des **Réglages du robot**),
ou à la demande : **Recaler maintenant** (Simuler et Naviguer, et dans le panneau du point). La barre d'état
dit « Recalé à 4 cm (Salle B204) » ou le problème ; un clic ouvre la fenêtre du recalage (dernier recalage,
« Recaler maintenant », « Annuler »). Le retour automatique attend la fin du recalage.

**Sécurité** : le recalage ne bouge le robot qu'à l'arrivée, robot arrêté, à petits pas, un axe à la fois,
1,5 m au plus en tout, jamais à moins de 45 cm d'une mire murale ni à l'aveugle vers un mur. Ses pas passent
par la surveillance des obstacles de la navigation : un obstacle tout près les arrête. Mire pas vue, caméra
mal réglée ou écart énorme avec la carte (plus de 0,9 m ou 25°) : **rien ne bouge** et **la visite continue
sans recalage** (la mire est un plus, jamais une condition) ; l'Atelier le dit en orange, pas en rouge. Un
ARRÊT, « Bloquer » ou le robot assis l'annulent tout de suite, et **rien ne repart seul**. « Annuler » dans
la fenêtre du recalage n'est pas un ARRÊT : le robot ne se replace plus, la visite continue. La touche Échap
pendant un recalage fait l'ARRÊT.

```bash
g1-mire imprimer --lieu demo                    # le PDF de toutes les mires du lieu (~/mires_demo.pdf)
g1-mire imprimer --lieu demo --salle b204       # une seule page
g1-mire mires --lieu demo                       # la liste : numéro, point, montage, arrêt, vue depuis le point
g1-recalage --lieu demo                         # le nœud seul (d'habitude lancé par l'Atelier)
```

### Le mode course

Depuis la vague 7 (section 14.6 du plan), le robot **navigue aussi en mode course** (802, « running ») :
plus fluide, moins bruyant, à une allure correcte. On le met en course **à la télécommande** : aucun
logiciel ne change le mode du robot. Le pont accepte la marche (500, 501, 801) et la course (802) ; assis,
amorti ou pas démarré restent refusés. La pastille du robot, en haut, dit « Robot prêt, marche » ou « Robot
prêt, course » (« En course » pendant un trajet) ; Naviguer l'écrit en entier (« en marche normale », « en
mode course »). Les **danses et les chorégraphies** se font en marche normale : en course, elles sont
refusées avec un message qui dit quoi faire (le joystick reste permis).

**Réglages du robot** (Simuler ou Naviguer › ⚙ Avancé) : « Naviguer aussi en mode course », la position de la
caméra de la tête (hauteur, inclinaison, avance, champ, avec une petite aide pour les mesurer) et le recalage
(automatique, tolérance, écart maximal). Ils sont écrits dans `lieu.yaml` et comptent au prochain lancement de
la navigation. En ligne de commande : `g1-guide navigation … --course oui|non|auto`.

Les seuils de marche en course sont encore inconnus (le 27/10, à 0,1 m/s en course : aucun pas) : on garde
ceux du pont et on les mesure à la séance 3, au portique, pont en consignes brutes (étape M de
`docs/tutoriel-seance-3.md`, qui donne aussi les mesures de côté et en rotation) :

```bash
python3 -m g1_bridge.mesure seuil --axe vx --de 0.1 --a 0.3 --pas 0.05 --mode course --enregistrer ~/robot-g1-donnees/mesures/course.jsonl
```

### Les fichiers d'un lieu

```
lieux/<id>/
├── lieu.yaml                          nom, étages, accueil ; sections facultatives robot (course, caméra de la
│                                      tête) et recalage (vague 7, « Réglages du robot »)
├── mondes/<etage>.monde.yaml          monde dessiné : murs, objets, piétons, départ du robot
├── mondes/<etage>.sdf                 monde Gazebo (généré)
├── cartes/<etage>.pgm + .yaml         carte de navigation (générée, ou issue du scan)
├── cartes/<etage>_interdit.pgm + .yaml   masque des zones interdites (généré)
├── cartes/<etage>.pcd                 nuage 3D du scan adopté
├── cartes/<etage>.nuage.bin + .json   nuage de la vue 3D (x, y du repère de la carte, z au-dessus du sol)
├── cartes/<etage>_unitree.pcd, _unitree.nuage.bin + .json   carte d'Unitree (g1-scan carte-unitree)
├── mondes/<etage>_carte.stl           carte d'un étage scanné, extrudée en un maillage (monde de simulation)
├── salles.yaml                        salles : nom, alias, position devant la porte, phrase d'arrivée ;
│                                      la salle qui porte l'étiquette « principal » est le point principal ;
│                                      champ facultatif mire (vague 7) : numéro, côté, sol ou mur, pose, arrêt
├── itineraires.yaml                   nœuds et couloirs du guide
├── zones.yaml                         zones interdites et lentes
├── personnalites.yaml, dialogues.yaml, camera.yaml   pour l'équipe (vague 4, facultatifs)
├── demo.yaml                          réglages de la démo d'accueil (vague 6, facultatif)
├── sauvegardes/<date>_<raison>/       copies faites avant une migration (g1-lieu migrer, vague 4)
└── scans/<date>_<heure>/              un dossier par scan (session.json, enregistrement, carte, nuages, rapport)
```

Les formats exacts sont dans `atelier/lieu/schemas/` et dans la section 4 du plan.

### Tester

```bash
cd ~/robot-g1 && .venv-projet/bin/python -m pytest atelier/tests -q --ignore=atelier/tests/test_robot_reperage_ros.py   # bibliothèques, scan, serveur, interface, vagues 6 et 7 : 25 min environ
cd ~/robot-g1 && ROS_LOCALHOST_ONLY=0 .venv-projet/bin/python -m pytest atelier/tests/test_robot_reperage_ros.py -q   # ce fichier à part (ses programmes l'imposent)
cd ~/robot-g1 && .venv-projet/bin/python -m pytest docker/tests -q    # conteneur du Jetson : 1 min
cd ~/robot-g1/ws && colcon test --executor sequential --packages-select g1_sim g1_nav g1_bridge g1_jumeau g1_pilotage g1_equipe g1_accueil && colcon test-result --all   # paquets ROS 2
~/robot-g1/tests_e2e/tout.sh            # les 48 critères de recette, sans fenêtre : « N / 48 »
~/robot-g1/tests_e2e/tout.sh 1 2 3 4    # seulement certains (11 à 15 : le scan ; 16 à 20 : le vrai robot en répétition ;
                                        # 21 à 30 : point principal, passants, guide, pilotage, équipe ;
                                        # 31 à 36 : coque, carte 3D, scan corrigé, pont, caméra, ARRÊT ;
                                        # 37 à 42 : diagnostic, boîte noire, borne, voix, démo, sécurité de la démo ;
                                        # 43 à 48 : mires et PDF, mires dans l'interface, recalage, sécurité du
                                        # recalage, mode course, caméra de la tête)
```

Tous les tests tournent sans robot et sans écran, sur des copies de `lieux/demo` dans des
dossiers temporaires. Journaux : `~/robot-g1/journaux/`. La carte 3D a besoin de WebGL : Firefox
sans fenêtre n'en a qu'avec l'affichage de la session graphique (la variable `DISPLAY`, déjà réglée
dans un terminal de la session : `:1` d'habitude, `:0` quand la session est en Wayland ; aucune fenêtre
ne s'ouvre) ; lancez donc les tests depuis un terminal de la session (sinon, les critères 32 et 44
répondent « en attente » et quelques tests de la carte 3D sont sautés). `tout.sh` dure 3 h environ.

Après une modification de `ws/src` (nouveau fichier, lancement, réglage), recompilez, puis
refaites l'image du Jetson (elle contient `g1_nav`, `g1_bridge`, `g1_pilotage`, `g1_equipe` et
`atelier/lieu`, `atelier/equipe` ; le recalage, lui, tourne sur le PC) :

```bash
cd ~/robot-g1/ws && colcon build --symlink-install
g1-jetson construire --arch amd64 && g1-jetson construire     # 30 s pour l'amd64, quelques minutes pour l'arm64
```

## Simulation

### Le G1 qui marche : `g1-sim-marche`

Le G1 marche grâce à la politique pré-entraînée d'Unitree. Vous lui donnez trois consignes :
avancer (m/s), glisser sur le côté (m/s), tourner (rad/s). Ce sont exactement les trois
valeurs que le vrai robot reçoit avec `LocoClient.Move(vx, vy, vyaw)`.

| Action | Manette | Clavier (fenêtre MuJoCo active) |
|---|---|---|
| Avancer / reculer | stick gauche haut / bas | flèches haut / bas (+/- 0,1 m/s par appui) |
| Glisser sur le côté | stick gauche gauche / droite | Page préc. / Page suiv. |
| Tourner | stick droit | flèches gauche / droite |
| Stop | B | Fin |
| Relever le robot tombé | A | Origine |

La caméra suit le robot. La souris tourne la vue (clic gauche) et zoome (molette).

**Sans manette physique :** lancez d'abord `g1-manette-virtuelle` dans un terminal, puis
`g1-sim-marche` dans un autre. Gardez la fenêtre de la manette virtuelle active :
Z Q S D = stick gauche, flèches = stick droit, Espace = A, B = B, Maj gauche = LB.
Activation une seule fois : `sudo bash ~/robot-g1/setup/activer_manette_virtuelle.sh`.
`g1-sim-marche --test 10` vérifie sans fenêtre que le robot marche 10 s sans tomber.

### Le simulateur officiel : `g1-sim`

Il reproduit le vrai G1 vu par le SDK, moteur par moteur. Un programme du SDK ne voit pas
la différence : il suffit de remplacer l'interface réseau `eno2` par `lo`.

- Le robot pend à un élastique virtuel, comme sur le portique : touche **7** pour le remonter,
  **8** pour le descendre, **9** pour le détacher ou le rattacher.
- Sans programme qui commande ses moteurs, le robot reste mou : c'est normal.
- Une manette branchée au lancement remplace la télécommande Unitree, y compris la manette
  virtuelle (`g1-manette-virtuelle`, à lancer avant). `g1-telecommande lo` affiche ce que le
  robot simulé reçoit.
- `g1-sim --ddl 23` charge la version à 23 degrés de liberté (29 par défaut).

Pour voir le SDK piloter le robot simulé, ouvrez un deuxième terminal pendant que `g1-sim` tourne :

```bash
g1-etat lo       # lit l'état du robot simulé (Ctrl+C pour quitter)
g1-sim-demo      # fait bouger chevilles et bras, moteur par moteur
```

Dans vos propres programmes Python :

```python
from unitree_sdk2py.core.channel import ChannelFactoryInitialize
ChannelFactoryInitialize(0, "lo")     # simulateur
ChannelFactoryInitialize(0, "eno2")   # vrai robot
```

**Limite à connaître :** le simulateur ne contient que la partie bas niveau. La marche
intégrée d'Unitree (`LocoClient`), la voix, la LED et les gestes n'existent que sur le
vrai robot. En simulation, ces appels renvoient l'erreur 3102 ou 3104, c'est normal.

### LiDAR et cartographie

Le pilote du LiDAR (Livox MID-360) et FAST-LIO2 sont dans l'espace de travail `~/robot-g1/ws`.
Adresses réglées pour le G1 dans `ws/src/livox_ros_driver2/config/MID360_config.json` :
PC en 192.168.123.99, LiDAR en 192.168.123.120 (adresse habituelle, à vérifier).

```bash
ros2 launch livox_ros_driver2 rviz_MID360_launch.py                 # voir le nuage de points
ros2 launch livox_ros_driver2 msg_MID360_launch.py                  # format pour FAST-LIO2
ros2 launch fast_lio mapping.launch.py config_file:=mid360.yaml    # carte 3D en direct
```

### Gazebo (navigation)

Gazebo Fortress et Nav2 sont installés. Le monde du bâtiment, le robot « proxy » et la
navigation sont ceux de l'Atelier G1 (section ci-dessus : `g1-monde simuler`,
`g1-guide navigation`). Pour vérifier que Gazebo s'ouvre : `ign gazebo shapes.sdf`.

## Le vrai robot

### Avant chaque séance

1. Robot sur son portique, zone dégagée.
2. Une personne garde la télécommande officielle en main pendant tout l'essai.
3. Chargeur du PC branché, batterie du robot chargée.
4. Câble branché, `source ~/robot-g1/setup/robot.sh`, `g1-atelier`, puis **Vérifier le robot**
   (ci-dessous) : tout doit être OK avant de lancer quoi que ce soit.

Le pas-à-pas de la prochaine séance (la veille, le matin, chaque étape avec ses commandes) :
`docs/tutoriel-seance-3.md`, et sa feuille de résultats `docs/releves/seance-3.md`.

### Vérifier le robot (diagnostic en un clic)

Sur l'accueil de l'Atelier (carte **Robot réel**), dans la barre d'outils et dans **Naviguer**, le bouton
**Vérifier le robot** contrôle tout en quelques secondes et dit, pour chaque point, OK, Attention,
Problème ou Inconnu, avec la phrase qui dit quoi faire : le câble, l'adresse du PC, la connexion
`robot-g1`, les réglages ROS, le PC1, le Jetson et le LiDAR, les sujets du robot, les **services de
cartographie** (`lidar_driver` et `unitree_slam`, arrêtés à la séance 1), le mode du robot, la
batterie, et le Jetson (clé SSH, Docker, version de l'image, place, horloge, caméra), et depuis la vague 7
la caméra de la tête. Les actions
proposées ne partent qu'après une confirmation dans la page : **Démarrer les services de
cartographie** (seulement ces deux-là, jamais un arrêt), **Rétablir la connexion du câble**, et **La
rétablir seule à chaque branchement**. Le diagnostic ne fait jamais bouger le robot.

```bash
g1-diagnostic                              # le même, dans un terminal (code 0 si tout est bon)
g1-diagnostic --action demarrer-services   # une action, après la réponse « oui »
g1-diagnostic --mode repetition            # contre le faux G1 de la répétition, sans robot
```

### La boîte noire : chaque séance est enregistrée

Dès qu'on ouvre l'espace en **Réel** (vrai robot ou répétition), une **séance** s'ouvre (badge
« ● Enregistrement » dans la barre d'outils, « Séance » sur un écran plus étroit) et l'Atelier garde tout dans
`~/robot-g1/journaux/seances/<date>_<heure>/` : le diagnostic du début, chaque action (ARRÊT, Bloquer,
Y aller, Repérer, postures…), un enregistrement ROS 2 léger (états du guide, du pont et du repérage,
ordres de marche, odométrie à 10 Hz, batterie, démo, voix, journaux des nœuds ; jamais les nuages de
points ni les images, et il s'arrête proprement au-delà de 1 Go ou sous 2 Go de place libre), les
journaux du serveur et des commandes, et le journal du conteneur du Jetson, récupéré avant chaque
arrêt. **Terminer la séance** (menu du badge, ou Naviguer › ⚙ Avancé) écrit le **rapport de séance**
(page HTML : durée, batterie, chaque trajet sur la carte avec son résultat et la cause des arrêts,
états du pont, erreurs, et « À regarder en premier » : les anomalies trouvées toutes seules, comme
un mouvement sans demande). Après un plantage, la séance est marquée interrompue et son rapport est
fait au redémarrage. Une séance va avec le mode Réel : rouvrir l'espace en Simulation la termine (une
fois la navigation du robot arrêtée) ; après « Terminer la séance », le bouton **Nouvelle séance** de la
barre d'outils en ouvre une autre. Si la navigation n'était pas encore lancée à l'ouverture, un second
diagnostic, en lecture seule, est pris une fois la navigation prête (« Diagnostic après le lancement »
dans le rapport).

```bash
g1-seance liste                           # les séances, la plus récente d'abord
g1-seance exporter derniere               # un .zip de la dernière séance, à donner à Claude
g1-seance rapport derniere                # refaire son rapport
```

### La caméra de la tête

La caméra de la tête du G1 est une RealSense D435i branchée sur le Jetson (le service `videohub` d'Unitree
ne répond pas sur ce robot). Depuis la vague 7 (section 14.5 du plan), **`g1-jetson demarrer`** (Naviguer ›
Lancer, ou `--veille`) la trouve tout seul et lance sa capture dans le conteneur de la navigation :
`/camera_tete/image/compressed`, 640 × 480 à 10 images par seconde, à côté de la caméra de poitrine. Sans
RealSense, la navigation démarre quand même (un message le dit). Elle sert au recalage sur les mires ;
**Vérifier le robot** la contrôle (ligne « Caméra de la tête ») et `g1-jetson verifier` aussi. Dans Gazebo,
une caméra de tête pareille (même place, même champ) et les mires du lieu sont ajoutées quand l'étage a une
mire. Sa position réelle (hauteur au mètre ruban, inclinaison avec une mire posée à 1 m) se règle dans
**Réglages du robot**.

```bash
g1-camera-tete demarrer      # la capture seule, sans la navigation (rien ne démarre en double)
g1-camera-tete voir          # l'image sur le PC
g1-camera-tete etat          # quelle capture tourne, et à quelle fréquence arrive l'image
g1-camera-tete arreter       # arrête la capture seule (pas celle de la navigation)
```

Dans le navigateur : http://localhost:8000/api/camera/flux?source=tete (l'image de la caméra de la tête).

### La télécommande officielle

Elle reste l'arrêt d'urgence, même quand le PC pilote le robot. Trois modes comptent pour
ce projet (combinaisons de boutons exactes dans le manuel du G1) :

- **amortissement** : les moteurs se relâchent doucement, c'est l'arrêt d'urgence ;
- **mode marche** : le contrôleur d'Unitree tient le robot debout ; `g1-premiers-pas`
  et `g1-manette` en ont besoin ;
- **mode debug** : coupe le contrôleur de marche. Ne jamais l'utiliser hors du portique.
  Ce projet n'en a pas besoin.

### Relier le PC au robot

Branchez le câble Ethernet entre le PC et le robot, puis :

```bash
source ~/robot-g1/setup/robot.sh   # PC en 192.168.123.99 sur le port eno2
g1-etat                            # doit afficher « Connecté »
```

`g1-etat` affiche le nombre de moteurs actifs : 23 ou 29 selon la version de votre G1.
`robot.sh` ne vaut que pour le terminal où vous le lancez : relancez-le dans chaque
nouveau terminal qui parle au robot.

### Premiers tests : `g1-premiers-pas`

Un menu propose, dans l'ordre conseillé : faire parler le robot, changer la LED, faire un
geste, faire coucou, avancer à 0,2 m/s pendant 2 s, tourner sur place. Chaque déplacement
demande une confirmation de sécurité. La voix intégrée ne parle pas français ; la voix
française (Piper) viendra plus tard.

### Piloter à la manette : `g1-manette`

| Bouton | Effet |
|---|---|
| LB (L1) **maintenu** | autorise le mouvement ; relâché, le robot s'arrête |
| Stick gauche | avancer / reculer, glisser |
| Stick droit | tourner |
| B (rond) | arrêt immédiat |
| A (croix) | coucou, robot à l'arrêt |

Vitesse limitée à 0,3 m/s par défaut ; `g1-manette --vitesse-max 0.5` pour aller plus vite
(plafond 0,6 m/s). Chaque consigne envoyée au robot ne vaut que 0,5 s : si la manette se
débranche ou si le programme s'arrête, le robot doit s'arrêter de lui-même. Vérifiez-le lors
du premier essai, robot sur le portique.

### Le guide sur le vrai robot : navigation de niveau 2

Le guide de l'Atelier conduit le vrai G1 avec Nav2. Trois pièces font le lien avec le robot (et,
depuis la vague 4, le nœud pilotage de Réel › Piloter, depuis la vague 5 la caméra de poitrine et
depuis la vague 7 la caméra de la tête, dans le même conteneur ; le recalage sur les mires tourne sur
le PC) :

- **le conteneur `g1-jetson`**, sur le Jetson du robot : ROS 2 Humble, Nav2, le guide, le relais
  de position et le pont ;
- **le pont** (`g1_bridge`) : il traduit les vitesses de Nav2 (`/cmd_vel`) en ordres de marche du
  robot (`/api/sport/request`, ordre 7105), avec les sécurités ci-dessous ;
- **le repérage** : au démarrage, le robot posé sur le point principal du lieu (dans le sens de sa
  flèche), « Repérer le robot » envoie la commande 1804 au service de cartographie d'Unitree, avec
  la pose du point principal ; le relais `odom_vers_tf` transforme ensuite la position fournie par
  Unitree en repères pour Nav2.

**État** : tout est prêt et répété sans robot, contre un faux G1 dans Gazebo (critères 16 à 20, 34
et 36 de `tests_e2e/tout.sh` ; 45 à 48 pour le recalage, sa sécurité, le mode course et la caméra de
la tête). La séance n° 1 avec le robot (27/10) a validé le scan et l'ordre de
marche 7105 du pont ; elle a montré que le G1 ne fait **aucun pas à 0,1 m/s** (il marche à 0,2) et
que le mode lu par 7001 vaut 0, 3, 501 ou 802 : le pont en tient compte depuis la vague 5 (voir
« Les sécurités »). La séance n° 2 (10/11, 30 minutes) a mesuré les seuils en marche normale
(0,12 m/s en avant et de côté, 0,15 à 0,20 rad/s en rotation) et mis l'image du conteneur sur le
Jetson ; le 19/11, la caméra de la tête a vu une mire. Le conteneur, le repérage, le premier trajet,
le recalage sur les mires et le mode course restent à essayer sur le vrai robot : suivez
**`docs/tutoriel-seance-3.md`** (séance n° 3, la dernière avant la démo du 18/12), avec sa feuille
de résultats `docs/releves/seance-3.md`. Les deux existent aussi en Word, à imprimer :
`docs/word/Seance3_A_faire.docx` et `docs/word/Seance3_A_remplir.docx` (`docs/word/LISEZMOI.md`).
`docs/tutoriel-seance-2.md` (la séance n° 2) et `docs/seance-robot.md` (le déroulé d'origine) sont
gardés comme référence.

#### 1. Installer le conteneur sur le Jetson

Une fois, puis après chaque modification de `g1_nav` ou `g1_bridge`. Le PC est relié au robot par
le câble (`source ~/robot-g1/setup/robot.sh`). Pas à pas et dépannage : `docs/jetson.md`.

```bash
g1-jetson construire                         # sur le PC, sans robot : l'image du Jetson (4 min, puis 30 s)
ssh-copy-id unitree@192.168.123.164          # une seule fois (mot de passe 123)
g1-jetson verifier                           # Docker, place, mémoire, réseau du robot
g1-jetson envoyer                            # copie l'image sur le Jetson (2 à 5 min)
g1-jetson verifier                           # doit voir les sujets du robot depuis le conteneur
```

#### 2. La carte et le point principal

Le robot navigue sur la carte d'un **scan fait avec lui** (Réel › Scanner, section « Scanner un
lieu »), adoptée pour l'étage. Placez ensuite les salles et les itinéraires sur la nouvelle carte
(Réel › Placer, sur le nuage en 3D), et le **point principal** (Placer › Accueil, section « Le point
principal ») : c'est
là qu'on pose le robot avant de le repérer. Marquez-le au sol d'une croix et d'une flèche (le sens
du robot). Le plus simple, au début : le point principal au point de départ du scan.

#### 3. Se repérer et lancer la navigation

```bash
source ~/robot-g1/setup/robot.sh      # câble branché : « le robot répond »
g1-atelier                            # ou G1_VITESSE_MAX=0.2 g1-atelier pour les premiers essais
```

1. Accueil : **Robot réel** (sans « Répétition »), le lieu, les vérifications au vert, **Ouvrir** ;
   puis **Naviguer › Lancer** : l'Atelier lance le conteneur sur le Jetson (`g1-jetson demarrer`, le
   lieu y est copié).
2. Posez le robot **sur le point principal, dans le sens de la flèche** (l'étoile sur la carte),
   debout en mode marche.
3. **Naviguer › Repérer** : « Repéré », avec la précision, en quelques secondes. Si le robot n'est
   pas sur le point principal : **⚙ Avancé › Situer le robot**, cliquez sa position sur la carte,
   glissez vers son orientation, puis repérez.
4. **Y aller** vers une salle. « Y aller » reste grisé tant que le robot n'est pas repéré.
5. Pour finir : **Naviguer › Arrêter** (arrêt propre du conteneur).

Sans l'Atelier : `g1-jetson demarrer --lieu L --etage E [--vitesse-max 0.2]`, `g1-jetson etat`,
`g1-jetson journal -f`, `g1-jetson arreter` ; `g1-guide aller ID` et `g1-guide stop`.

#### 4. Les sécurités

- **La télécommande reste l'arrêt d'urgence**, toujours en main pendant que le robot navigue.
- **Vitesses plafonnées** par le pont : 0,4 m/s en avant, 0,25 m/s de côté, 0,6 rad/s en rotation.
  Une valeur absurde (NaN, infini) donne un arrêt ; le pont refuse de démarrer avec des plafonds
  plus hauts. Premiers essais : `G1_VITESSE_MAX=0.2` (ou `--vitesse-max 0.2`) baisse les trois
  plafonds dans la même proportion, et aussi les vitesses de Nav2 ; moins de 0,2 m/s est refusé
  (« le robot ne marche pas sous 0,2 m/s »).
- **Vitesse minimale** (vague 5) : le G1 ne fait aucun pas sous 0,2 m/s ; le pont monte donc une
  petite consigne à 0,2 m/s dans la même direction (0,3 rad/s pour une rotation sur place), et une
  consigne minuscule (moins de 0,05 m/s et 0,1 rad/s) donne un arrêt. Nav2 ne recule jamais avec le
  vrai robot. Seuils à mesurer à la séance n° 2 (`python3 -m g1_bridge.mesure`, voir
  `ws/src/g1_bridge/LISEZMOI.md`).
- **Le mode du robot** (vague 5) : le pont le lit une fois par seconde (7001). Assis, amorti ou pas
  démarré, il n'envoie plus d'ordre de marche (`pas_en_marche`, avec un message qui dit quoi faire à
  la télécommande) ; revenu en marche, il attend une nouvelle consigne. Depuis la vague 7, la marche
  normale (501) **et la course** (802) sont acceptées pour naviguer (section « Le mode course » ; un
  lieu peut refuser la course dans les Réglages du robot).
- **Chaque ordre ne vaut que 0,5 s** : si le pont, le conteneur ou le Jetson s'arrête, le robot
  s'arrête seul. Le pont envoie aussi un arrêt 0,3 s après la dernière consigne de Nav2, et un
  arrêt quand il quitte.
- **Pas de mouvement sans repérage** : tant que le robot n'est pas repéré, ou si le repérage est
  perdu (plus de position d'Unitree depuis 3 s), le pont refuse de le faire bouger.
- **ARRÊT** (barre d'outils de l'Atelier, et de l'accueil quand quelque chose tourne ; touche Échap
  dès que le robot bouge ou qu'une navigation tourne) : arrête le guide, la téléopération et le
  pilotage en moins d'une seconde, et bloque le robot jusqu'à **Débloquer** ; sans réponse du serveur
  en 1,5 s, la barre d'état dit de prendre la télécommande ; `g1-guide stop` :
  arrêt immédiat, puis 1 s sans mouvement. **Naviguer › Bloquer** : le trajet en cours est annulé et
  le robot reste immobile, quoi qu'on lui demande (guide, pilotage), jusqu'à « Débloquer ». **Un
  déblocage ne relance jamais l'ancien trajet** : le robot attend un nouveau « Y aller » ; de même
  quand il est remis en mode marche, qu'il répond de nouveau, ou que le pont vers la marche, tué ou
  figé, est relancé (le guide annule son trajet dès que le pont se tait) ; au joystick, il faut
  lâcher puis reprendre le manche, et une chorégraphie interrompue (robot assis, amorti, muet) ne
  reprend pas (section 12.15 du plan).
- Si le robot ne répond plus (`robot_muet`), refuse les ordres (`refus`) ou n'est pas en mode marche
  (`pas_en_marche`), le pont le dit en français (pastille du robot dans la barre d'outils, panneau de
  Naviguer).
- Le conteneur ne redémarre jamais seul : on ne relance pas une navigation sans un humain.

#### 5. Répéter sans robot

Accueil : **Robot réel** avec **Répétition sans robot** : tout le déroulé ci-dessus (repérage, pont,
« Y aller », ARRÊT, pilotage) est joué avec un faux G1 dans Gazebo, qui répond comme le vrai (il
démarre en mode 501 et ne fait aucun pas sous 0,15 m/s). Les mêmes étapes en ligne de commande :

```bash
g1-monde simuler --lieu demo --etage rdc --sans-fenetre --jumeau        # terminal 1 : Gazebo et le faux G1
g1-slam faux-service --jumeau --lieu demo --etage rdc                    # terminal 2 : faux service de cartographie
g1-guide navigation --lieu demo --etage rdc --simu --localisation unitree   # terminal 3 : relais, pont, Nav2, guide
```

Puis « Repérer le robot » et « Y aller » dans l'Atelier. Le conteneur se répète aussi sur le PC :
`g1-jetson tester-local --lieu demo --etage rdc`, et les critères `tests_e2e/tout.sh 16 17 18 19 20`.

## Dépannage

| Message | Cause probable |
|---|---|
| « Aucune donnée du robot sur eno2 » | robot éteint, câble débranché, ou `robot.sh` pas lancé dans ce terminal |
| « Aucune donnée du robot sur lo » | `g1-sim` n'est pas lancé |
| Erreur 3104 (pas de réponse) | robot pas en mode marche, ou commande lancée sur le simulateur |
| Erreur 3102 (envoi impossible) | service absent : normal sur le simulateur |
| `selected interface "lo" is not multicast-capable` | normal, sans conséquence |
| « Aucune manette détectée » | brancher la manette en USB avant de lancer ; vérifier avec `ls /dev/input/js*` |
| Simulation saccadée | lancer avec la carte NVIDIA : `__NV_PRIME_RENDER_OFFLOAD=1 __GLX_VENDOR_LIBRARY_NAME=nvidia g1-sim` |
| `nvidia-smi` : « couldn't communicate with the NVIDIA driver » après une mise à jour d'Ubuntu | le pilote NVIDIA n'a pas suivi le nouveau noyau (vu le 13/12/2026). Tout marche quand même avec la carte Intel (YOLO passe sur le processeur, plus lent). Pour le remettre : `sudo apt update && sudo apt install linux-modules-nvidia-580-open-generic-hwe-22.04`, puis `sudo reboot` |

## Contenu du dossier

```
robot-g1/
├── bin/            commandes g1-*
├── sim/            scripts de simulation
├── robot/          scripts pour le vrai robot
├── outils/         modules communs (manette, connexion, état)
├── atelier/        Atelier G1 : lieu, monde, scan, serveur web, interface, diagnostic, boîte noire (seance), voix, tests
├── lieux/          paquets de lieu (demo : le lycée d'exemple)
├── tests_e2e/      critères de recette de l'Atelier (tout.sh)
├── docker/         conteneur de la navigation pour le Jetson du robot (g1-jetson)
├── docs/           plan de l'Atelier, journal, tutoriels des séances robot (tutoriel-seance-3.md : la prochaine),
│                   installation du Jetson, relevés (feuilles de résultats), word/ (fiches et documents Word)
├── setup/          installation et environnement (env.sh, robot.sh)
├── third_party/    dépôts Unitree, versions dans VERSIONS.txt
├── ws/            espace de travail ROS 2 : pilote LiDAR, FAST-LIO2, g1_sim, g1_nav, g1_bridge (pont), g1_jumeau (faux G1),
│                  g1_pilotage (pilotage, vague 4), g1_equipe (chatbot, personnalités, caméra de poitrine),
│                  g1_accueil (démo d'accueil, vague 6)
├── choregraphies/ chorégraphies du G1 (vague 4) ; musique/ : vos musiques, jamais dans Git
├── modeles/       YOLO, Vosk, voix Piper, Whisper
├── opt/           SDK C++ Unitree et SDK Livox compilés
├── .venv-sim/     Python de simulation (MuJoCo, PyTorch processeur)
└── .venv-projet/  Python du projet (YOLO, voix, Open3D, FastAPI, PyTorch CUDA), voit ROS 2
```

Tout réinstaller, dans l'ordre :

```bash
bash ~/robot-g1/setup/installer_pc.sh            # partie système, demande le mot de passe
bash ~/robot-g1/setup/installer_utilisateur.sh   # tout le reste, sans mot de passe
```
