"""Chapitre 1 : le projet et le logiciel."""

BLOCS = [
    ("h1", "Le projet et le logiciel"),
    ("chapeau", "Le but du projet est un robot d'accueil : un visiteur choisit une salle, le robot l'y conduit "
                "en marchant, puis revient à l'accueil. Ce chapitre présente le robot, ce que fait le logiciel, "
                "et son écran de départ."),

    ("h2", "Le robot"),
    ("table", {
        "legende": "Le matériel utilisé",
        "entetes": ["Élément", "Modèle", "Rôle dans le projet"],
        "largeurs": [3.6, 4.6, 8.4],
        "taille": 9.5,
        "premiere_col_gras": True,
        "lignes": [
            ["Robot", "Unitree G1 EDU, 29 articulations, sans mains", "il marche et tient debout seul, grâce au "
             "contrôleur d'Unitree ; on lui envoie des vitesses"],
            ["LiDAR", "Livox MID-360, dans la tête", "mesure les distances en 3D tout autour : scan du bâtiment, "
             "repérage, obstacles"],
            ["Caméra de la tête", "Intel RealSense D435i", "regarde le sol devant le robot : lecture des mires "
             "ArUco"],
            ["Caméra de poitrine", "See3CAM_11CUG (USB 3, ajoutée)", "voit les visiteurs (détection par YOLO)"],
            ["Ordinateur du robot n° 1 (PC1)", "fermé, géré par Unitree", "marche, équilibre, cartographie "
             "(SLAM) ; jamais modifié"],
            ["Ordinateur du robot n° 2", "Nvidia Jetson, Ubuntu 20.04", "reçoit notre conteneur Docker : "
             "navigation, pont de marche, caméras"],
            ["PC du projet", "portable, Ubuntu 22.04, carte RTX 3060", "l'Atelier, la simulation, la vision, la "
             "voix ; relié au robot par un câble Ethernet"],
            ["Télécommande", "Unitree", "choix du mode du robot et arrêt d'urgence, toujours prioritaire"],
        ],
    }),

    ("h2", "Ce que fait le logiciel"),
    ("p", "Tout passe par un seul logiciel, l'**Atelier G1**, qui s'ouvre dans un navigateur web. Il suit le "
          "déroulé réel du travail :"),
    ("num", [
        "**Scanner** : le robot est promené dans le bâtiment ; son LiDAR en fait un nuage de points 3D et une "
        "carte 2D (chapitre 5).",
        "**Placer** : on pose l'accueil et les salles dans le nuage 3D ou sur le plan 2D, on trace les couloirs "
        "et les zones interdites, et on ajoute si l'on veut une mire ArUco à côté d'un point (chapitres 6 et 10).",
        "**Simuler** : avant d'aller sur le robot, tout s'essaie sur l'ordinateur, dans le simulateur Gazebo "
        "(chapitre 7).",
        "**Naviguer** : le robot se repère sur sa carte, puis « Y aller » le conduit à une salle avec Nav2, en "
        "contournant les obstacles (chapitre 8). Un pont logiciel, avec ses sécurités, transmet les vitesses au "
        "robot (chapitre 9).",
        "**Accueillir** : une borne sur tablette laisse le visiteur choisir sa salle ; le robot parle, "
        "l'accompagne et revient (chapitre 11).",
    ]),
    ("capture", ["01_accueil*.png"],
     "L'écran de départ de l'Atelier : on choisit de travailler en simulation ou avec le robot réel, puis le lieu",
     15.0),
    ("p", "L'interface a deux espaces de travail, **Simulation** et **Robot réel**, avec les mêmes outils : une "
          "barre d'onglets (Scanner, Placer, Naviguer, Piloter, Équipe), l'arbre du lieu à gauche, la vue 3D ou "
          "le plan 2D au centre, le panneau de l'objet choisi à droite, et un bouton **ARRÊT** rouge toujours "
          "visible."),

    ("h2", "Le logiciel en chiffres"),
    ("table", {
        "entetes": ["Mesure", "Valeur (mesurée dans le dépôt le [[date]])"],
        "largeurs": [6.0, 10.6],
        "taille": 9.5,
        "premiere_col_gras": True,
        "lignes": [
            ["Historique Git", "[[commits]] commits ; [[fichiers]] fichiers suivis"],
            ["Python", "[[lignes_python_code]] lignes de code et [[lignes_python_tests]] lignes de tests"],
            ["Interface web", "[[lignes_js]] lignes de JavaScript, [[lignes_css]] lignes de CSS, sans compilation"],
            ["ROS 2", "[[paquets_ros]] paquets du projet (`g1_nav`, `g1_bridge`, `g1_sim`, `g1_jumeau`, "
                      "`g1_pilotage`, `g1_equipe`, `g1_accueil`)"],
            ["Serveur", "[[routes]] routes HTTP et WebSocket"],
            ["Commandes", "[[commandes]] commandes `g1-…` (scan, monde, guide, conteneur, mires…)"],
            ["Tests", "[[tests_atelier]] tests de l'Atelier, [[fonctions_test_ros]] fonctions de test des paquets "
                      "ROS 2, [[criteres]] critères de bout en bout"],
        ],
    }),
]
