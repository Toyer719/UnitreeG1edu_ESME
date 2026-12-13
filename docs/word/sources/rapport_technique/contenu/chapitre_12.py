"""Chapitre 12 : diagnostic, boîte noire, pilotage."""

BLOCS = [
    ("h1", "Les outils de séance : diagnostic, boîte noire, pilotage"),
    ("chapeau", "Le temps passé avec le robot est rare. Trois outils servent à ne pas le perdre : vérifier en "
                "un clic que tout est prêt, enregistrer ce qui se passe, et piloter le robot à la main."),

    ("h2", "« Vérifier le robot » : le diagnostic en un clic"),
    ("p", "Avant de commencer, un bouton contrôle toute la chaîne : le câble et l'adresse du PC, les réglages "
          "de ROS 2, la réponse du robot, les services de cartographie, le mode, la batterie, le conteneur du "
          "Jetson, les caméras. Chaque ligne dit ce qui ne va pas et comment le corriger."),
    ("captures", [["v2_10_diagnostic_fenetre.png"], ["v2_11_diagnostic_problemes_fenetre.png"]],
     "Le diagnostic : tout est prêt (à gauche) ; un problème, avec le bouton qui le règle (à droite)", 16.6, 8.0),
    ("p", "Le diagnostic ne fait jamais bouger le robot. Ses actions passent par une liste blanche : il peut "
          "lire, et démarrer les services `lidar_driver` et `unitree_slam`, rien d'autre. Ce cas s'est présenté "
          "dès la première séance : le scan échouait parce que ces deux services étaient arrêtés."),

    ("h2", "La boîte noire et le rapport de séance"),
    ("schema", "boite_noire", "La boîte noire : de l'ouverture de la séance à son rapport", 14.0, 10.0),
    ("p", "Dès qu'on ouvre l'espace « Robot réel », une **boîte noire** enregistre (rosbag2) les sujets légers : "
          "état du guide et du pont, ordres de marche, odométrie, recalages, actions faites dans l'Atelier. À "
          "la fin, un **rapport** est fabriqué : durée, trajets tracés sur la carte, arrêts d'urgence, erreurs. "
          "Il signale de lui-même un mouvement sans demande."),
    ("capture", ["13_rapport_seance*.png"],
     "Le rapport d'une séance : chiffres clés, points à regarder en premier, trajets du robot sur la carte", 15.0),

    ("h2", "Le pilotage à la main"),
    ("schema", "pilotage", "Le pilotage : du joystick de l'Atelier au nœud du conteneur", 14.0, 9.5),
    ("puces", [
        "Deux joysticks à l'écran envoient un ordre toutes les 0,1 s. Sans ordre depuis 0,5 s, ou si la page "
        "se ferme, le robot s'arrête (homme mort).",
        "Les postures et les gestes (saluer, applaudir) passent par les services `sport` et `arm`.",
        "Les sécurités sont au plus près du robot, dans le nœud du conteneur : elles tiennent même si le PC ou "
        "le réseau tombe.",
    ]),
    ("capture", ["v2_07_reel_piloter.png"],
     "L'onglet Piloter : joysticks, postures, gestes, et l'aperçu 3D du G1", 16.0),
]
