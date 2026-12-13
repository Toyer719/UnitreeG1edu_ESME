"""Chapitre 1 : le projet et le logiciel."""

BLOCS = [
    ("h1", "Le projet et le logiciel"),
    ("chapeau", "Le but du projet est un robot d'accueil : un visiteur choisit une salle, le robot l'y conduit "
                "en marchant, puis revient à l'accueil. Ce chapitre présente le robot, ce que fait le logiciel, "
                "et son interface."),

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
    ("capture", ["v2_01_accueil.png"],
     "L'écran de départ de l'Atelier : on choisit de travailler en simulation ou avec le robot réel, puis le lieu",
     15.0),

    ("h2", "L'interface"),
    ("p", "L'interface a été refaite le 13/12 pour ressembler à un logiciel de bureau professionnel, dans la "
          "famille de SolidWorks, CATIA ou MATLAB : sobre, dense, lisible d'un coup d'œil quand on est debout "
          "à côté du robot. Elle a deux espaces de travail, **Simulation** et **Robot réel**, où les mêmes "
          "outils sont rangés de la même façon :"),
    ("puces", [
        "**la barre de titre**, bleu nuit : retour à l'écran de départ, lieu, étage, mode, annuler et refaire, "
        "enregistrer, états de ROS 2 et du robot, et le bouton **ARRÊT** rouge, toujours visible ;",
        "**le ruban** : un onglet par étape (Dessiner, Placer, Simuler, Équipe en simulation ; Scanner, Placer, "
        "Naviguer, Piloter, Équipe avec le robot) ; les commandes y sont rangées par groupes, le nom du groupe "
        "écrit dessous ;",
        "**l'arbre du lieu**, à gauche : étages, carte, points et leurs mires, itinéraires, zones, scans ;",
        "**la vue**, au centre : le nuage 3D, le plan 2D ou la caméra ;",
        "**le panneau**, à droite : l'état et les propriétés de l'objet choisi ;",
        "**la barre d'état**, en bas : la consigne de l'outil, le dernier message et les programmes qui "
        "tournent.",
    ]),
    ("captures", [["v2_09_dessiner_clair.png"], ["v2_09_dessiner_sombre.png"]],
     "L'onglet Dessiner dans les deux thèmes : clair (par défaut) et sombre", 16.6, 6.0),
    ("table", {
        "legende": "Les règles de l'interface",
        "entetes": ["Règle", "Ce que cela donne"],
        "largeurs": [4.6, 12.0],
        "taille": 9.5,
        "premiere_col_gras": True,
        "lignes": [
            ["Le mode se voit sans lire", "avec le vrai robot ou en répétition, un liseré orange surmonte la "
             "fenêtre et l'étiquette du mode devient orange ; en simulation, elle reste discrète"],
            ["Deux thèmes", "clair par défaut (salle éclairée), sombre au choix ; la vue 3D reste bleu nuit "
             "dans les deux"],
            ["Les couleurs de l'équipe", "les cinq couleurs de la charte de l'équipe Sinan (bleu nuit, bleu "
             "Sinan, bleu glacier, gris argent, blanc brume) ; son logo est sur l'écran de départ"],
            ["Des couleurs qui ont un sens", "le rouge est réservé à ARRÊT et aux erreurs, l'orange au vrai "
             "robot et aux avertissements, le vert à « tout va bien »"],
            ["Lisible", "une seule police (Source Sans 3), des icônes au trait, un contraste d'au moins 4,5:1 "
             "entre un texte et son fond, vérifié par des tests automatiques"],
            ["Sobre", "pas de dégradé, pas de halo, pas de flou ; une ombre seulement sous ce qui flotte "
             "(menus, fenêtres)"],
        ],
    }),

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
