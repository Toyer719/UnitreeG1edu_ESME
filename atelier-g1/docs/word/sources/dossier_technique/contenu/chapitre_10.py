"""Chapitre 10 : annexes."""

BLOCS = [
    ("h1", "Annexes : commandes, fichiers et glossaire"),
    ("chapeau", "Ce qu'il faut avoir sous la main pour regarder le logiciel tourner, et où trouver le code cité "
                "dans ce dossier."),

    ("h2", "Les commandes utiles"),
    ("table", {
        "entetes": ["Pour…", "Commande"],
        "largeurs": [6.0, 10.6],
        "taille": 8.5,
        "premiere_col_gras": True,
        "lignes": [
            ["parler au robot (dans chaque terminal)", "`source ~/robot-g1/setup/robot.sh`"],
            ["lancer l'interface", "`g1-atelier`"],
            ["voir les programmes et les sujets", "`ros2 node list` ; `ros2 topic list -t`"],
            ["mesurer la cadence d'un sujet", "`ros2 topic hz /points`"],
            ["lire un message", "`ros2 topic echo --once /pont/etat`"],
            ["voir l'état du conteneur du Jetson", "`g1-jetson etat`"],
            ["lire le journal de la navigation", "`g1-jetson journal`"],
            ["vérifier que le robot voit", "`g1-jetson journal 2>&1 | grep -i nuage`"],
            ["voir ce que la carte vivante ignore en ce moment", "`ros2 topic echo --once /carte_vivante/etat`"],
            ["mettre la nouvelle version sur le robot", "`g1-jetson construire` puis `g1-jetson envoyer`"],
            ["ouvrir RViz", "`rviz2 -d ~/robot-g1/outils/rviz/navigation.rviz`"],
            ["ouvrir Gazebo sur un lieu", "`g1-monde simuler --lieu demo --etage rdc`"],
            ["lancer les tests de la navigation", "`cd ws/src/g1_nav && python3 -m pytest -q test`"],
            ["lancer les 48 scénarios", "`tests_e2e/tout.sh`"],
        ],
    }),

    ("h2", "Où est le code"),
    ("table", {
        "entetes": ["Fichier ou dossier", "Ce qu'il contient"],
        "largeurs": [7.4, 9.2],
        "taille": 8.5,
        "lignes": [
            ["`atelier/`", "l'Atelier : serveur (`serveur/`), page web (`web/`), lieux (`lieu/`), recalage"],
            ["`ws/src/g1_nav/g1_nav/guide.py`, `routeur.py`", "le guide et le plus court chemin (A*)"],
            ["`ws/src/g1_nav/g1_nav/odom_vers_tf.py`, `nuages.py`", "le relais : position, repères, nuage du "
             "LiDAR"],
            ["`ws/src/g1_nav/g1_nav/carte_vivante.py`", "la carte vivante : la carte du lieu donnée au calcul "
             "du chemin, sans ses obstacles là où le robot se tient et autour des points placés"],
            ["`ws/src/g1_nav/launch/navigation.launch.py`", "le lancement de la navigation et ses réglages"],
            ["`ws/src/g1_nav/config/nav2_g1_reel.yaml`", "les réglages de Nav2 pour le vrai robot"],
            ["`ws/src/g1_bridge/g1_bridge/`", "le pont de marche : `pont.py`, `logique.py`, `requete.py`"],
            ["`ws/src/g1_sim/`", "le robot et les capteurs simulés pour Gazebo"],
            ["`ws/src/g1_jumeau/`", "le faux G1 de la répétition"],
            ["`docker/`", "l'image du Jetson, le réseau du conteneur (`reseau.py`)"],
            ["`setup/robot.sh`", "le réglage du réseau du PC pour parler au robot"],
            ["`outils/rviz/`", "les configurations de RViz"],
            ["`tests_e2e/`", "les 48 scénarios de bout en bout"],
            ["`journaux/seances/`", "les boîtes noires des séances (hors Git)"],
        ],
    }),

    ("h2", "Glossaire"),
    ("table", {
        "entetes": ["Mot", "Signification"],
        "largeurs": [3.6, 13.0],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["A*", "algorithme qui cherche le plus court chemin dans un graphe"],
            ["Carte de coût", "grille où chaque case reçoit un nombre : libre, proche d'un obstacle, interdit"],
            ["Carte vivante", "la carte du lieu donnée au calcul du chemin, sans ses obstacles là où le robot "
             "se tient et autour des points placés"],
            ["Collision Monitor", "programme de Nav2 qui ralentit ou arrête le robot devant un obstacle proche"],
            ["Conteneur Docker", "boîte logicielle qui contient un programme et tout ce dont il a besoin"],
            ["DDS", "le système qui transporte les messages de ROS 2 sur le réseau"],
            ["Domaine", "numéro qui sépare des groupes de programmes ROS 2 sur un même réseau"],
            ["Gazebo", "simulateur 3D pour la robotique"],
            ["Gonflement", "zone de coût ajoutée autour de chaque obstacle"],
            ["LiDAR", "capteur qui mesure des distances au laser et produit des nuages de points"],
            ["MPPI", "contrôleur qui choisit la meilleure parmi des milliers de trajectoires essayées"],
            ["Multicast", "message envoyé à toutes les machines du réseau à la fois"],
            ["Nœud", "un programme ROS 2"],
            ["Nuage de points", "ensemble de points 3D mesurés par le LiDAR"],
            ["Odométrie", "position que le robot calcule à partir de ses propres mouvements ; elle dérive"],
            ["Qualité de service", "réglage d'un sujet : fiable ou non, gardé ou non"],
            ["Repérage", "le robot retrouve sa position sur la carte"],
            ["rosbag2", "outil qui enregistre les messages de ROS 2 dans un fichier"],
            ["Roulis, tangage, lacet", "les trois rotations : autour de l'axe avant, de l'axe de côté, de l'axe "
             "vertical"],
            ["RViz", "fenêtre 3D qui dessine le contenu des sujets ROS 2"],
            ["SDF", "format de fichier qui décrit un monde ou un robot pour Gazebo"],
            ["SLAM", "localisation et cartographie simultanées"],
            ["Sujet (topic)", "canal nommé par lequel les nœuds échangent des messages"],
            ["TF", "l'arbre des repères de ROS 2, et les transformations entre eux"],
        ],
    }),
]
