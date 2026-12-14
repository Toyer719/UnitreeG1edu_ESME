"""Chapitre 2 : architecture."""

BLOCS = [
    ("h1", "L'architecture : les pièces et qui tourne où"),
    ("chapeau", "Le logiciel est réparti entre le PC du projet et le robot. Les mêmes programmes servent en "
                "simulation, en répétition sans robot et sur le vrai robot : seul change ce qui reçoit les "
                "vitesses."),

    ("h2", "Les grandes pièces"),
    ("schema", "vue_ensemble", "Les pièces du logiciel, sur le PC et sur le robot", 15.0, 17.5),
    ("puces", [
        "**Le navigateur** affiche l'interface (HTML, CSS, JavaScript). Il parle au serveur par **HTTP** (des "
        "demandes et des réponses) et par un **WebSocket** (un canal ouvert, par lequel l'état du robot arrive "
        "dix fois par seconde).",
        "**Le serveur de l'Atelier** (Python, FastAPI) lit et écrit les fichiers du lieu, lance les commandes "
        "`g1-…` et contient un nœud ROS 2, `atelier_pont`, qui écoute le robot et lui transmet les demandes "
        "(« Y aller », ARRÊT, repérage).",
        "**ROS 2** relie les programmes de robotique : Nav2, le guide, le pont de marche, la simulation, le "
        "recalage sur les mires.",
        "**Le robot** a deux ordinateurs. Le **PC1** d'Unitree fait la marche, l'équilibre et la cartographie : "
        "on ne le modifie jamais. Le **Jetson** reçoit notre **conteneur Docker** « g1-jetson » : navigation, "
        "pont de marche, pilotage, caméras.",
    ]),

    ("h2", "Trois modes avec le même logiciel"),
    ("schema", "trois_modes", "Le chemin de la vitesse dans les trois modes", 15.5, 10.0),
    ("table", {
        "legende": "Qui tourne où, selon le mode",
        "entetes": ["Pièce", "Simulation", "Répétition (sans robot)", "Robot réel"],
        "largeurs": [3.6, 3.7, 4.6, 4.7],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["Le robot", "robot simulé de Gazebo", "robot simulé, commandé par un faux G1", "le vrai G1"],
            ["Gazebo", "oui", "oui", "non"],
            ["Service de marche (ordre 7105)", "aucun", "faux G1 (`g1_jumeau`)", "PC1 du robot"],
            ["Service de cartographie (1801, 1804)", "aucun", "faux service", "PC1 du robot"],
            ["Nav2, guide, pont", "sur le PC, sans pont", "sur le PC, avec le pont", "dans le conteneur du Jetson"],
            ["Recalage ArUco", "sur le PC (caméra de Gazebo)", "sur le PC (caméra de Gazebo)",
             "sur le PC (caméra de la tête)"],
            ["Atelier", "PC", "PC", "PC, relié par le câble"],
        ],
    }),
    ("p", "La **répétition sans robot** est le mode le plus utile du projet : tout le déroulé du vrai robot "
          "(repérage, pont, ordres de marche, ARRÊT) se joue contre un **faux G1** qui répond comme le vrai. "
          "Chaque fonction a ainsi été essayée avant d'aller sur le robot, dont le temps d'accès est compté."),

    ("h2", "Le réseau du robot"),
    ("table", {
        "entetes": ["Machine", "Adresse", "Rôle"],
        "largeurs": [4.0, 3.4, 9.2],
        "taille": 9.5,
        "lignes": [
            ["PC du projet", "192.168.123.99", "l'Atelier, la simulation, la vision, la voix ; port Ethernet `eno2`"],
            ["PC1 d'Unitree", "192.168.123.161", "marche, équilibre, SLAM ; services `sport`, `slam_operate`, "
             "`voice`, `arm`, `robot_state`"],
            ["Jetson", "192.168.123.164", "notre conteneur ; Ubuntu 20.04, L4T R35.3.1, Docker 24"],
            ["LiDAR Livox MID-360", "192.168.123.120", "le capteur laser 3D, lu par le SLAM d'Unitree"],
        ],
    }),
    ("p", "Le PC est relié au robot par un **câble Ethernet**, sur le réseau interne du robot. ROS 2 passe par "
          "ce câble (domaine 0, celui du robot). Sur le robot, on n'ajoute qu'une image Docker d'environ 2 Go "
          "sur le Jetson : rien n'est installé ni remplacé dans les programmes d'Unitree."),
]
