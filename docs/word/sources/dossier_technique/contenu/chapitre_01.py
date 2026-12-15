"""Chapitre 1 : les outils en un coup d'œil."""

BLOCS = [
    ("h1", "Les outils en un coup d'œil"),
    ("chapeau", "Le logiciel n'est pas un seul programme : c'est une vingtaine de programmes qui se parlent, "
                "répartis sur trois ordinateurs. Ce chapitre dit qui fait quoi, avant d'entrer dans le détail."),

    ("h2", "Trois ordinateurs, une vingtaine de programmes"),
    ("schema", "outils", "Les outils du logiciel et la machine où chacun tourne", 15.5, 6.6),
    ("p", "**Le PC du projet** porte ce qui sert à l'utilisateur et au développeur. **Le Jetson**, deuxième "
          "ordinateur du robot, porte la navigation, dans un conteneur Docker : une boîte qui contient nos "
          "programmes et ROS 2, sans rien installer dans le robot. **Le PC1 d'Unitree** fait marcher le robot ; "
          "il est fermé : on lui envoie seulement des ordres."),

    ("h2", "À quoi sert chaque outil"),
    ("table", {
        "legende": "Les outils, leur rôle et leur version",
        "entetes": ["Outil", "Ce qu'il fait dans le projet", "Où", "Version"],
        "largeurs": [3.0, 8.4, 2.6, 2.6],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["ROS 2", "fait communiquer les programmes par des messages (chapitre 2)", "PC et Jetson",
             "Humble"],
            ["CycloneDDS", "transporte les messages de ROS 2 sur le réseau (chapitre 3)", "PC et Jetson",
             "RMW 1.3.5"],
            ["Gazebo", "simule le bâtiment, le robot et son LiDAR, pour essayer sans robot (chapitre 4)", "PC",
             "Fortress 6.18"],
            ["RViz 2", "affiche ce que le robot voit et calcule : nuage, cartes, chemin (chapitre 5)", "PC",
             "11.2.29"],
            ["Nav2", "calcule le chemin et les vitesses, évite les obstacles (chapitre 6)", "Jetson", "1.1.20"],
            ["rosbag2", "enregistre les messages : c'est la boîte noire des séances (chapitre 9)", "PC",
             "0.15.17"],
            ["Docker", "emballe la navigation pour le Jetson, sans toucher à son système", "Jetson", "24"],
            ["OpenCV", "trouve les mires ArUco dans l'image de la caméra de la tête", "PC", "4.5.4"],
            ["FastAPI, three.js", "le serveur et la page web de l'Atelier", "PC", "0.159, r160"],
        ],
    }),
    ("p", "**D'Unitree** : la marche, le repérage, le pilote du LiDAR, commandés par des ordres numérotés. "
          "**Logiciels libres**, réglés mais non modifiés : ROS 2, Nav2, Gazebo, RViz, OpenCV. **Du projet** : "
          "l'Atelier, le guide, le pont, le relais du LiDAR, la carte vivante, le recalage, le robot simulé : "
          "le code cité ici."),
]
