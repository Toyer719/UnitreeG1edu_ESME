"""Chapitre 3 : technologies."""

BLOCS = [
    ("h1", "Les technologies utilisées"),
    ("chapeau", "Le logiciel assemble des outils libres et reconnus. Ce chapitre les liste avec leur rôle, puis "
                "explique les deux notions de ROS 2 dont le reste du rapport a besoin : les nœuds et les "
                "repères."),

    ("h2", "Le tableau d'ensemble"),
    ("table", {
        "legende": "Les technologies du projet et leur rôle",
        "entetes": ["Technologie", "Version", "Rôle", "Où dans le code"],
        "largeurs": [3.3, 3.2, 5.0, 5.1],
        "taille": 8.5,
        "premiere_col_gras": True,
        "lignes": [
            ["Ubuntu", "22.04 (PC) ; 20.04 (Jetson)", "système d'exploitation", "`setup/`"],
            ["ROS 2", "Humble", "fait parler entre eux les programmes du robot", "`ws/src/`"],
            ["CycloneDDS", "0.10.5", "transport réseau de ROS 2, le même que le robot", "`setup/env.sh`"],
            ["Nav2", "1.1.20", "navigation : chemin, vitesses, évitement", "`ws/src/g1_nav/config/`"],
            ["Gazebo Fortress", "6.18", "simulateur 3D (bâtiment, robot, LiDAR, caméra, piétons)",
             "`ws/src/g1_sim/`, `atelier/monde/`"],
            ["SDK et messages Unitree", "unitree_sdk2, unitree_ros2", "parler au robot (marche, SLAM, voix)",
             "`g1_bridge`, `g1_pilotage`, `atelier/scan/`"],
            ["SLAM d'Unitree", "micrologiciel du G1", "carte 3D du scan et repérage du robot", "`atelier/scan/`"],
            ["OpenCV (module ArUco)", "4.11", "détection des mires et calcul de leur position",
             "`atelier/recalage/`, `outils/mire.py`"],
            ["reportlab", "", "PDF des mires à imprimer, à la taille exacte", "`atelier/mires/pdf.py`"],
            ["Open3D, numpy", "0.20 ; 1.26", "nuages de points, calcul", "`atelier/scan/`"],
            ["Python", "3.10", "langage principal", "`atelier/`, `ws/src/g1_*/`"],
            ["FastAPI + uvicorn", "0.159 + 0.54", "serveur web de l'Atelier", "`atelier/serveur/`"],
            ["HTML, CSS, JavaScript", "ES2017, sans compilation", "l'interface", "`atelier/web/`"],
            ["three.js", "r160", "vue 3D : nuage de points, points, mires", "`atelier/web/js/carte3d/`"],
            ["Leaflet", "1.9.4", "plan 2D en mètres", "`atelier/web/js/plan.js`"],
            ["Docker", "24 (Jetson)", "ROS 2 Humble sur le Jetson sans rien y changer", "`docker/`"],
            ["YOLO (ultralytics)", "yolo11n-pose", "voir les visiteurs à la caméra", "`outils/visiteurs.py`"],
            ["Piper", "1.8", "voix française du robot, sans Internet", "`atelier/voix/`"],
            ["rosbag2", "Humble", "boîte noire : enregistrement de chaque séance", "`atelier/seance/`"],
            ["YAML et JSON Schema", "draft-07", "fichiers des lieux, vérifiés par des schémas",
             "`atelier/lieu/schemas/`"],
            ["pytest, colcon, Git", "", "tests, compilation des paquets ROS 2, historique", "`atelier/tests/`, `ws/`"],
        ],
    }),

    ("h2", "ROS 2 : des nœuds qui se parlent par des sujets"),
    ("p", "Dans ROS 2, chaque programme est un **nœud**. Les nœuds échangent des messages sur des canaux nommés, "
          "les **sujets** (par exemple `/cmd_vel`, la vitesse demandée au robot). Un nœud publie, d'autres "
          "écoutent, sans se connaître. C'est ce qui permet de remplacer le vrai robot par un faux sans changer "
          "le reste."),
    ("schema", "ros2_noeuds", "Les nœuds ROS 2 du projet et leurs principaux sujets", 16.6, 13.0),

    ("h2", "Les repères : map, odom, base_link"),
    ("p", "Une position n'a de sens que dans un **repère**. Le projet en utilise trois, reliés par les "
          "« transformations » (TF) de ROS 2 :"),
    ("puces", [
        "**`map`** : le repère de la carte de l'étage. Les salles, les couloirs et les mires y sont placés. Son "
        "origine est le point de départ du scan.",
        "**`odom`** : le repère de l'odométrie, c'est-à-dire la position que le robot calcule en comptant ses "
        "pas. Elle est continue mais dérive peu à peu.",
        "**`base_link`** : le repère attaché au robot.",
    ]),
    ("schema", "reperes_tf", "Les repères et qui publie chaque transformation", 13.0, 9.0),
    ("p", "La transformation `map → odom` corrige la dérive : c'est le **repérage** (chapitre 8), que le "
          "recalage sur une mire ArUco peut rafraîchir à chaque arrivée (chapitre 10)."),
]
