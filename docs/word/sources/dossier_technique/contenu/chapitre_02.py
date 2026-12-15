"""Chapitre 2 : ROS 2."""

BLOCS = [
    ("h1", "ROS 2 : faire parler les programmes entre eux"),
    ("chapeau", "ROS 2 n'est pas un système d'exploitation : c'est une boîte à outils qui permet à des "
                "programmes séparés d'échanger des messages. Tout le logiciel du robot repose dessus."),

    ("h2", "Quatre mots à connaître"),
    ("table", {
        "entetes": ["Mot", "Ce que c'est", "Un exemple dans le projet"],
        "largeurs": [2.8, 6.6, 7.2],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["Nœud", "un programme qui tourne", "`pont_g1`, le pont de marche ; `guide` ; `odom_vers_tf`, "
             "le relais"],
            ["Sujet (topic)", "un canal nommé : un nœud y publie, d'autres écoutent", "`/cmd_vel` : la vitesse "
             "voulue par la navigation"],
            ["Service", "une question et sa réponse", "`slam_operate` d'Unitree : « repère-toi ici » (ordre "
             "1804)"],
            ["Action", "une tâche longue, que l'on peut suivre et annuler", "`navigate_through_poses` de Nav2 : "
             "« va par ces points »"],
        ],
    }),
    ("p", "Un nœud ne connaît pas les autres : il connaît seulement des noms de sujets. C'est ce qui permet de "
          "remplacer le vrai robot par un robot simulé sans changer le reste : il suffit que le remplaçant "
          "publie sur les mêmes sujets."),

    ("h2", "Un nœud du projet : le pont de marche"),
    ("p", "Voici les lignes qui branchent le pont sur ROS 2. Il écoute la vitesse demandée par Nav2 et publie "
          "des ordres pour le robot."),
    ("code", "# ws/src/g1_bridge/g1_bridge/pont.py\n"
             "self.pub_requete = self.create_publisher(Request, sujet_requete, fiable)\n"
             "self.pub_etat = self.create_publisher(String, '/pont/etat', 10)\n"
             "self.create_subscription(Response, sujet_reponse, self._sur_reponse, reponses)\n"
             "self.create_subscription(Twist, '/cmd_vel', self._sur_cmd_vel, 10)\n"
             "self.create_subscription(String, '/reperage/etat', self._sur_reperage, 10)\n"
             "self.create_subscription(Bool, '/pont/arret', self._sur_verrou, verrou)\n"
             "self.create_timer(PERIODE_PAS_S, self._pas, clock=mural)"),
    ("puces", [
        "`create_subscription(Twist, '/cmd_vel', ...)` : à chaque message de vitesse, ROS 2 appelle la fonction "
        "`_sur_cmd_vel`.",
        "`create_publisher(Request, ...)` : le pont publie ses ordres sur `/api/sport/request`, le sujet écouté "
        "par le service de marche d'Unitree.",
        "`create_timer(...)` : dix fois par seconde, la fonction `_pas` décide de l'ordre à envoyer (chapitre 8).",
        "Le dernier argument est la **qualité de service** : `10` garde les dix derniers messages ; `verrou` "
        "est un réglage « fiable et gardé », pour qu'un pont qui redémarre retrouve le verrou d'arrêt.",
    ]),

    ("h2", "Les sujets principaux, mesurés sur le robot"),
    ("table", {
        "legende": "Les sujets du trajet autonome du 14/12 (cadence mesurée dans l'enregistrement)",
        "entetes": ["Sujet", "Type de message", "Publié par", "Cadence"],
        "largeurs": [5.6, 4.6, 4.2, 2.2],
        "taille": 8.5,
        "premiere_col_gras": True,
        "lignes": [
            ["`/utlidar/cloud_livox_mid360`", "PointCloud2", "LiDAR (Unitree)", "10 Hz"],
            ["`/unitree/slam_relocation/odom`", "Odometry", "SLAM d'Unitree", "10 Hz"],
            ["`/state_estimator/odom_pelvis`", "Odometry", "robot (jambes)", "10 Hz"],
            ["`/points`", "PointCloud2", "relais `odom_vers_tf`", "10 Hz"],
            ["`/tf`", "TFMessage", "relais", "20 Hz"],
            ["`/plan`", "Path", "planificateur de Nav2", "à chaque calcul"],
            ["`/cmd_vel`", "Twist", "Nav2 (Collision Monitor)", "20 Hz"],
            ["`/api/sport/request`", "unitree_api/Request", "pont `pont_g1`", "10 Hz"],
            ["`/guide/aller`", "String (JSON)", "Atelier", "à chaque « Y aller »"],
            ["`/guide/etat`, `/reperage/etat`", "String (JSON)", "guide, relais", "5 Hz"],
            ["`/pont/etat`", "String (JSON)", "pont", "2 Hz"],
        ],
    }),

    ("h2", "Les repères : où est le robot ?"),
    ("p", "Une position n'a de sens que dans un **repère**. ROS 2 garde un arbre de repères, appelé **TF** : "
          "chaque nœud peut demander « où est le LiDAR dans la carte ? » sans savoir qui calcule quoi."),
    ("schema", "reperes_tf", "Les repères du projet et qui publie chaque transformation", 12.5, 9.5),
    ("puces", [
        "`map` → `odom` : la correction du repérage. Elle vient du SLAM d'Unitree, relayée par notre nœud "
        "`odom_vers_tf`.",
        "`odom` → `base_link` : la position que le robot calcule avec ses jambes. Elle est fluide, mais elle "
        "dérive.",
        "`base_link` → `lidar` : la place du LiDAR sur le robot, à 1,245 m du sol.",
    ]),

    ("h3", "Les commandes pour regarder"),
    ("code", "ros2 node list                         # les programmes qui tournent\n"
             "ros2 topic list -t                     # les sujets et leur type\n"
             "ros2 topic hz /points                  # la cadence d'un sujet\n"
             "ros2 topic echo --once /pont/etat      # un message, en clair\n"
             "ros2 run tf2_tools view_frames         # l'arbre des repères, en PDF"),
    ("p", "C'est avec `ros2 topic hz` et un petit programme d'écoute que le défaut du LiDAR a été trouvé le "
          "14/12 : le sujet utilisé publiait bien à 10 Hz, mais avec 300 points seulement (chapitre 7)."),
]
