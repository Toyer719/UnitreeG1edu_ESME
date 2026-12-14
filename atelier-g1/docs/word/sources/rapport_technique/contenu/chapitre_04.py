"""Chapitre 4 : ce qu'on utilise d'Unitree."""

BLOCS = [
    ("h1", "Ce que le logiciel utilise d'Unitree"),
    ("chapeau", "Le G1 marche seul : son contrôleur d'équilibre est dans le PC1, fermé. Notre logiciel ne "
                "commande jamais les moteurs. Il utilise les services de haut niveau du robot : « avance à "
                "telle vitesse », « commence un scan », « repère-toi ici »."),

    ("h2", "Les services et les sujets du robot"),
    ("schema", "unitree_services", "Les services d'Unitree utilisés, et la pièce du logiciel qui s'en sert", 16.6, 9.5),
    ("p", "Chaque service reçoit des messages `unitree_api/Request` sur un sujet ROS 2 "
          "(`/api/<service>/request`) et répond sur `/api/<service>/response`. Un message porte un numéro "
          "d'ordre (`api_id`) et des paramètres en JSON."),
    ("table", {
        "legende": "Les ordres d'Unitree utilisés par le logiciel",
        "entetes": ["Service", "Ordre", "Ce qu'il fait", "Utilisé par"],
        "largeurs": [2.8, 1.6, 7.4, 4.8],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["sport", "7105", "SetVelocity : marcher à une vitesse (avant, côté, rotation) pendant une durée",
             "pont `g1_bridge`, pilotage"],
            ["sport", "7001", "GetFsmId : lire le mode du robot (assis, marche, course…)", "pont, diagnostic"],
            ["slam_operate", "1801", "commencer la cartographie (scan)", "`g1-scan`"],
            ["slam_operate", "1802", "finir la cartographie et enregistrer la carte sur le robot", "`g1-scan`"],
            ["slam_operate", "1804", "se repérer sur une carte à partir d'une pose annoncée",
             "repérage, recalage ArUco"],
            ["robot_state", "1003", "lister les services du robot et leur état", "« Vérifier le robot »"],
            ["robot_state", "1001", "démarrer un service (`lidar_driver`, `unitree_slam`)", "« Vérifier le robot »"],
            ["voice", "1003", "jouer un son sur le haut-parleur (morceaux de 96 000 octets)", "nœud voix"],
            ["arm", "gestes", "gestes des bras (saluer, applaudir…)", "pilotage"],
        ],
    }),
    ("p", "Un ordre de marche, tel que le pont le remplit (vitesses en m/s et rad/s) :"),
    ("code", "header.identity.api_id : 7105\n"
             "parameter (marche)     : {\"velocity\": [0.2, 0.0, 0.0], \"duration\": 0.5}\n"
             "parameter (arrêt)      : {\"velocity\": [0.0, 0.0, 0.0], \"duration\": 1.0}"),
    ("table", {
        "legende": "Les sujets du robot écoutés par le logiciel",
        "entetes": ["Sujet", "Contenu", "Sert à"],
        "largeurs": [6.4, 5.4, 4.8],
        "taille": 9,
        "lignes": [
            ["`/unitree/slam_mapping/points`", "balayages du LiDAR, déjà placés dans la carte, 10 par seconde",
             "le scan 3D"],
            ["`/unitree/slam_mapping/odom`", "position du robot pendant le scan", "le scan 3D"],
            ["`/unitree/slam_relocation/odom`", "position du robot sur sa carte", "le repérage"],
            ["`/state_estimator/odom_pelvis`", "odométrie des jambes (bassin)", "la navigation, le recalage"],
            ["`/api/sport/response`", "réponses aux ordres de marche", "le pont (robot muet, refus)"],
        ],
    }),

    ("h2", "Les modes du robot"),
    ("p", "Le mode se choisit à la télécommande. Le logiciel le lit chaque seconde (ordre 7001) mais ne le "
          "change jamais : l'ordre de changement de mode n'a pas été vérifié, et c'est une sécurité de plus."),
    ("table", {
        "entetes": ["Mode lu", "Signification", "Le pont laisse-t-il naviguer ?"],
        "largeurs": [2.6, 7.0, 7.0],
        "taille": 9.5,
        "premiere_col_gras": True,
        "lignes": [
            ["0", "pas démarré", "non"],
            ["1", "amorti (moteurs relâchés)", "non"],
            ["3", "assis", "non : le robot accepte l'ordre mais ne bouge pas"],
            ["500, 501, 801", "marche normale", "oui"],
            ["802", "course", "oui depuis le 12/12 : marche plus fluide et plus silencieuse ; les danses "
             "restent refusées dans ce mode"],
        ],
    }),

    ("h2", "Ce que les essais sur le robot ont appris"),
    ("p", "Le robot réel ne se comporte pas comme un robot idéal. Les mesures du 10/11 (outil "
          "`g1_bridge.mesure`, robot en mode marche) ont fixé les réglages du pont et du recalage :"),
    ("figure", "seuils_vitesse.png",
     "Mesures du 10/11 sur le G1 : sous un seuil, le robot ne fait aucun pas ; au-dessus, il va moins vite que "
     "demandé", 15.5),
    ("table", {
        "legende": "Les mesures faites sur le vrai robot",
        "entetes": ["Mesure", "Résultat", "Conséquence dans le logiciel"],
        "largeurs": [4.2, 5.6, 6.8],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["Seuil en avant et de côté", "aucun pas sous 0,12 m/s, sur chaque axe séparément",
             "le pont monte les petites vitesses de Nav2 à une vitesse minimale (0,2 m/s)"],
            ["Seuil en rotation", "faible à 0,15 rad/s, franche à partir de 0,3 rad/s",
             "rotation sur place demandée à 0,3 rad/s au moins"],
            ["Vitesse réellement atteinte", "environ 75 % de la demande de côté, 65 à 70 % en rotation",
             "le recalage calcule la durée de ses pas avec ces rapports"],
            ["Arrêt en translation", "1,5 à 2 s et 11 à 22 cm après le dernier ordre",
             "le recalage arrête ses pas en avance (15 cm de glissement prévus)"],
            ["Arrêt en rotation", "0,4 s et 1 à 2°", "les rotations sont précises"],
            ["Horloges", "le Jetson et le PC1 retardent de 49,7 s sur le PC",
             "le scan n'utilise qu'une seule base de temps (section 5.3)"],
            ["Caméra de la tête", "le service vidéo d'Unitree ne répond pas sur ce robot",
             "la caméra est lue directement par notre conteneur (section 10.5)"],
        ],
    }),
]
