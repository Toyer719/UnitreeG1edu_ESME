"""Chapitre 5 : RViz."""

BLOCS = [
    ("h1", "RViz : voir ce que le robot voit et calcule"),
    ("chapeau", "RViz est la loupe de ROS 2 : une fenêtre 3D qui dessine le contenu des sujets. Il ne calcule "
                "rien et ne commande rien ; il montre. C'est l'outil qui permet de comprendre pourquoi le robot "
                "prend un chemin, ralentit ou refuse de partir."),

    ("h2", "La place de RViz dans le projet"),
    ("table", {
        "entetes": ["", "L'Atelier (notre interface)", "RViz"],
        "largeurs": [3.4, 6.6, 6.6],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["Pour qui", "l'utilisateur, tous les jours", "le développeur, pour chercher une panne"],
            ["Ce qu'il montre", "le lieu, les points, le robot, l'état de la visite", "les données internes : "
             "cartes de coût, nuage du LiDAR, zones de sécurité, repères"],
            ["Ce qu'il fait", "il lance, arrête et commande", "rien : il écoute seulement"],
            ["Où il tourne", "sur le PC, dans un navigateur", "sur le PC ; il n'est pas installé dans le robot"],
        ],
    }),

    ("h2", "Une vue d'ensemble"),
    ("capture", ["rviz_navigation_2.png"],
     "RViz pendant un trajet en simulation dans le « Lycée démo » : la carte, les cartes de coût, le chemin et "
     "le robot", 16.6, 11.0),
    ("p", "À gauche, la liste des **affichages** : chacun dessine un sujet. On les coche et on les décoche pour "
          "isoler ce que l'on cherche. À droite, la vue de dessus."),
    ("table", {
        "legende": "Lire les couleurs d'une carte de coût dans RViz",
        "entetes": ["Couleur", "Signification"],
        "largeurs": [4.0, 12.6],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["Violet vif", "un obstacle (coût 254) : mur, meuble, zone interdite"],
            ["Bleu clair (cyan)", "à moins de 0,35 m d'un obstacle : le centre du robot ne peut pas s'y trouver"],
            ["Dégradé du rouge au bleu", "le gonflement : coût fort près de l'obstacle, faible plus loin"],
            ["Blanc", "libre : le robot y passe sans pénalité"],
        ],
    }),

    ("h2", "De près : le robot en route"),
    ("capture", ["rviz_de_pres_2.png"],
     "La même simulation, vue de près : la vue suit le robot (repère `base_link`)", 16.6, 11.0),
    ("table", {
        "legende": "Ce que l'on voit sur la capture, et le sujet correspondant",
        "entetes": ["À l'écran", "Affichage de RViz", "Sujet"],
        "largeurs": [5.6, 5.4, 5.6],
        "taille": 9,
        "lignes": [
            ["La ligne bleue", "Chemin calculé", "`/plan`"],
            ["Les points roses, le long des murs", "Nuage du LiDAR", "`/points`"],
            ["Le cercle rouge autour du robot", "Zone d'arrêt (0,4 m)", "`/collision_arret`"],
            ["Le cercle orange", "Zone de ralentissement (0,7 m)", "`/collision_ralentir_pres`"],
            ["Le demi-disque jaune, devant", "Zone de ralentissement (1 m devant)", "`/collision_ralentir`"],
            ["Le rectangle plus sombre", "Carte de coût locale (7 m autour du robot)", "`/local_costmap/costmap`"],
            ["Le reste des couleurs", "Carte de coût globale", "`/global_costmap/costmap`"],
            ["Les petits axes et le nom `base_link`", "Repères (TF)", "`/tf`"],
        ],
    }),
    ("p", "On vérifie ici d'un coup d'œil ce que les chapitres 6 et 7 décrivent : les points du LiDAR tombent "
          "bien sur les murs de la carte, le chemin reste dans la zone blanche, et les zones de sécurité "
          "entourent le robot."),

    ("h2", "La configuration"),
    ("p", "Ce que RViz affiche est décrit dans un fichier `.rviz`. Celui du projet est dans le dépôt : "
          "`outils/rviz/navigation.rviz` (vue d'ensemble) et `navigation_de_pres.rviz` (vue qui suit le robot). "
          "Un affichage, c'est un type, un nom et un sujet :"),
    ("code", "# outils/rviz/navigation.rviz (extrait)\n"
             "- Class: rviz_default_plugins/Map\n"
             "  Name: Carte de coût globale\n"
             "  Color Scheme: costmap\n"
             "  Alpha: 0.55\n"
             "  Topic: {Value: /global_costmap/costmap, Durability Policy: Transient Local,\n"
             "          Reliability Policy: Reliable}\n"
             "- Class: rviz_default_plugins/PointCloud2\n"
             "  Name: Nuage du LiDAR (/points)\n"
             "  Style: Flat Squares\n"
             "  Size (m): 0.05\n"
             "  Topic: {Value: /points, Reliability Policy: Best Effort}\n"
             "- Class: rviz_default_plugins/Polygon\n"
             "  Name: Zone d'arrêt (0,4 m)\n"
             "  Color: 255; 0; 0\n"
             "  Topic: {Value: /collision_arret}\n"
             "Global Options:\n"
             "  Fixed Frame: map"),
    ("puces", [
        "`Fixed Frame: map` : tout est dessiné dans le repère de la carte. RViz se sert des transformations "
        "(TF) pour y placer le nuage, qui arrive dans le repère du LiDAR.",
        "`Reliability Policy` : la qualité de service doit correspondre à celle de l'émetteur. Le nuage est "
        "publié en « Best Effort » (on tolère de perdre une mesure) ; avec « Reliable », RViz ne recevrait "
        "rien, sans message d'erreur. C'est le piège le plus courant.",
        "`Transient Local` : une carte n'est publiée qu'une fois ; ce réglage permet de la recevoir même si "
        "RViz démarre après.",
    ]),

    ("h3", "Lancer RViz"),
    ("code", "# En simulation : lancer d'abord une simulation dans l'Atelier, puis\n"
             "source ~/robot-g1/setup/env.sh\n"
             "rviz2 -d ~/robot-g1/outils/rviz/navigation.rviz --ros-args -p use_sim_time:=true\n"
             "\n"
             "# Avec le vrai robot (câble branché, navigation lancée)\n"
             "source ~/robot-g1/setup/robot.sh\n"
             "rviz2 -d ~/robot-g1/outils/rviz/navigation_de_pres.rviz\n"
             "\n"
             "# Le nuage du LiDAR seul, quel que soit le programme qui le publie\n"
             "g1-nuage"),
    ("p", "`use_sim_time:=true` fait suivre à RViz l'horloge de Gazebo. Avec le vrai robot, on ne le met pas."),
    ("encadre", "Les captures de ce chapitre",
     ["Elles viennent d'une simulation : le 14/12, RViz n'était pas ouvert pendant la séance avec le robot. Avec "
      "le vrai robot, la même configuration montrera le vrai nuage du LiDAR : c'est le moyen le plus direct de "
      "vérifier la correction du chapitre 7, en regardant si une personne apparaît dans le cercle rouge."],
     "info"),
]
