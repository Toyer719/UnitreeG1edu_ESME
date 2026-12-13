"""Chapitre 5 : le scan 3D."""

BLOCS = [
    ("h1", "Le scan 3D du bâtiment avec le LiDAR"),
    ("chapeau", "Avant de naviguer, le robot doit avoir une carte. On le promène dans le bâtiment à la "
                "télécommande ; son LiDAR mesure les murs et les meubles, et le logiciel en tire un nuage de "
                "points 3D et une carte 2D pour la navigation."),

    ("h2", "Le principe : LiDAR et SLAM"),
    ("puces", [
        "**Le LiDAR** Livox MID-360 envoie des rayons laser tout autour de la tête du robot et mesure la "
        "distance de chaque point touché : il produit des nuages de points 3D, dix fois par seconde.",
        "**Le SLAM** (localisation et cartographie simultanées) assemble ces nuages : il estime le déplacement "
        "du robot entre deux balayages et place chaque point dans un repère commun. Le G1 a son propre SLAM, "
        "dans le PC1 ; le logiciel s'en sert par le service `slam_operate`.",
        "**Notre logiciel** enregistre les nuages déjà placés par le SLAM, puis les nettoie et les transforme "
        "en carte.",
    ]),

    ("h2", "La chaîne du scan, étape par étape"),
    ("schema", "chaine_scan", "Du scan au lieu : enregistrement, traitement en trois étapes, adoption", 13.5, 14.5),
    ("num", [
        "Le robot est debout, en mode marche, sur le point de départ. Ce point devient l'**origine de la "
        "carte** : on y met l'accueil.",
        "**Scanner › Scan** lance `g1-scan demarrer`. L'ordre **1801** démarre la cartographie d'Unitree, et le "
        "logiciel enregistre (rosbag) `/unitree/slam_mapping/points` et `/unitree/slam_mapping/odom`.",
        "Pendant le scan, l'écran montre le nuage qui se remplit, le trajet, la durée, la distance et le nombre "
        "de points, rafraîchis toutes les 2 s.",
        "**Fin** envoie l'ordre **1802** (le robot enregistre sa carte), puis le traitement démarre seul.",
        "Étape **carte 3D** : chaque nuage est placé avec la position du même instant ; les points des "
        "passants sont retirés ; le sol est trouvé comme un plan ; le nuage est réduit à une grille de 5 cm.",
        "Étape **carte 2D** : les points entre 0,1 et 1,5 m au-dessus du sol sont projetés sur une image de "
        "5 cm par pixel. Une case est occupée si elle contient au moins 2 points ; les taches de moins de "
        "4 cases sont du bruit. Le résultat est au format de Nav2 (`carte.pgm` et `carte.yaml`).",
        "**Utiliser cette carte** copie la carte et le nuage dans le lieu et fabrique le monde de simulation "
        "correspondant (la carte « extrudée » en murs de 1,5 m), pour pouvoir répéter dans Gazebo sur le vrai "
        "plan.",
    ]),
    ("capture", ["v2_02_pendant_le_scan_2.png"],
     "L'écran pendant un scan (ici une répétition sans robot) : le nuage se construit en direct, avec la durée, la "
     "distance, le nombre de points et le bouton « Fin »", 16.0),
    ("capture", ["v2_04_reel_scanner.png"],
     "Le résultat du scan du 27/10 : 3 min 54 s, 69,8 m parcourus, 2,7 millions de points mesurés, et la carte 2D "
     "obtenue", 16.0),

    ("h2", "Les trois traitements qui font la qualité du scan"),
    ("p", "Le premier scan paraissait moins bon que celui de l'application d'Unitree. L'analyse a montré que "
          "l'enregistrement était bon mais que le traitement l'abîmait. Trois défauts ont été corrigés :"),
    ("table", {
        "legende": "Les trois défauts du traitement et leur correction",
        "entetes": ["Sujet", "Ce qui se passait", "Correction"],
        "largeurs": [2.6, 7.6, 6.4],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["L'horloge", "Les nuages portent l'heure du PC, l'odométrie celle du robot, en retard. 59 % des "
             "nuages étaient jetés, et les autres placés avec une position fausse (8,2 m d'erreur en médiane).",
             "Une seule base de temps : chaque nuage est apparié à la position reçue au même instant."],
            ["Les passants", "Une personne qui traverse laisse des points fantômes. Le filtre partait d'une "
             "mauvaise position du capteur et retirait aussi des murs.",
             "Tracé de rayons : une case traversée par les rayons bien plus souvent qu'elle n'est touchée est "
             "un obstacle qui a bougé. On la retire, entre 0,08 et 2 m de haut seulement."],
            ["Le sol", "Le sol n'est pas horizontal dans le repère du robot (penché de 0,58°, soit 1 cm par "
             "mètre). Il entrait dans la tranche de la carte : un « damier » noir.",
             "Le sol est cherché comme un plan par **RANSAC** (on tire au hasard des trios de points et on "
             "garde le plan qui en contient le plus) ; les hauteurs sont mesurées au-dessus de ce plan."],
        ],
    }),
    ("capture", ["cartes2d_avant_apres*.png"],
     "La carte 2D du même scan : chaîne d'origine, carte nettoyée à la main, chaîne corrigée (plus nette, sans "
     "retouche)", 16.6, 10.5),
    ("capture", ["nuage_dessus_avant_apres*.png"],
     "Le nuage vu de dessus, avant et après correction : les murs sont complets et le sol ne fait plus de damier",
     15.0, 10.0),
    ("table", {
        "legende": "Le scan du 27/10 avant et après correction du traitement",
        "entetes": ["", "Avant", "Après"],
        "largeurs": [7.0, 4.8, 4.8],
        "taille": 9.5,
        "premiere_col_gras": True,
        "lignes": [
            ["Nuages assemblés (sur 2 327 reçus)", "953", "2 327"],
            ["Points du nuage final (grille de 5 cm)", "158 791", "299 558"],
            ["Points de passants retirés", "mal placés", "106 371"],
            ["Sol", "un seul niveau, damier", "plan penché de 0,58°, trouvé par RANSAC"],
            ["Durée du traitement", "", "4 secondes"],
        ],
    }),

    ("h2", "Les fichiers produits"),
    ("table", {
        "entetes": ["Fichier", "Contenu", "Lu par"],
        "largeurs": [4.6, 7.6, 4.4],
        "taille": 9,
        "lignes": [
            ["`rdc.pgm` + `rdc.yaml`", "la carte de navigation : 5 cm par pixel ; occupé, libre ou inconnu", "Nav2"],
            ["`rdc.pcd`", "le nuage 3D complet (format PCD)", "Open3D"],
            ["`rdc.nuage.bin` + `.json`", "le nuage d'affichage : x, y et hauteur au-dessus du sol, 12 octets "
             "par point", "la vue 3D (three.js)"],
            ["`rdc_carte.stl`", "la carte extrudée en murs de 1,5 m", "Gazebo"],
        ],
    }),
]
