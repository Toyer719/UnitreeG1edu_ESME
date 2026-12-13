"""Chapitre 7 : Gazebo."""

BLOCS = [
    ("h1", "La simulation avec Gazebo"),
    ("chapeau", "Oui, le logiciel utilise Gazebo : c'est le simulateur 3D dans lequel tout est essayé avant "
                "d'aller sur le robot. Sur le vrai robot, Gazebo ne tourne pas : il est remplacé par le robot "
                "lui-même."),

    ("h2", "À quoi sert Gazebo dans le projet"),
    ("puces", [
        "**Essayer sans robot** : le robot n'est disponible que quelques heures. Gazebo permet de développer "
        "et de vérifier la navigation tous les jours.",
        "**Essayer sans risque** : un défaut de sécurité se découvre sur un robot simulé, pas sur un humanoïde "
        "de 35 kg au milieu de personnes.",
        "**Tester automatiquement** : Gazebo tourne sans fenêtre ; les [[criteres]] critères de bout en bout le "
        "lancent, envoient le robot à une salle et mesurent le résultat.",
    ]),

    ("h2", "Ce qui est simulé"),
    ("table", {
        "entetes": ["Élément", "Dans Gazebo"],
        "largeurs": [4.0, 12.6],
        "taille": 9.5,
        "premiere_col_gras": True,
        "lignes": [
            ["Le bâtiment", "soit un bâtiment dessiné dans l'Atelier (murs, meubles), soit la carte d'un vrai "
             "scan extrudée en murs de 1,5 m"],
            ["Le robot", "un « robot proxy » : un volume de la taille du G1 (0,21 × 0,48 × 1,32 m) qui se "
             "déplace dans toutes les directions, avec l'apparence du G1. La marche sur deux jambes n'est pas "
             "simulée : sur le vrai robot, c'est le contrôleur d'Unitree qui la fait."],
            ["Le LiDAR", "un LiDAR simulé à 1,245 m de haut, comme sur la tête du G1"],
            ["La caméra de la tête", "une caméra simulée à la même place et avec le même champ que la vraie "
             "(1,20 m, 50° vers le bas, 55°)"],
            ["Les mires ArUco", "les mires du lieu, posées dans le monde avec la texture des vrais marqueurs"],
            ["Les piétons", "des personnages qui suivent un trajet et réagissent au robot (s'écartent ou "
             "s'arrêtent)"],
        ],
    }),
    ("capture", ["v2_02_simulation_placer.png"],
     "Le lieu de démonstration, un lycée dessiné dans l'Atelier : murs, meubles, piétons (en bleu clair) et les "
     "six points", 16.0),
    ("capture", ["v2_03_simulation_simuler.png"],
     "Une visite en simulation : le robot de Gazebo est en route vers la salle B204, le panneau donne le chemin "
     "et la distance restante", 16.0),

    ("h2", "La répétition sans robot : le faux G1"),
    ("p", "La simulation simple envoie les vitesses de Nav2 directement à Gazebo. La **répétition** va plus "
          "loin : elle ajoute les pièces qui imitent le robot d'Unitree, pour essayer exactement le logiciel "
          "qui tournera sur le vrai robot."),
    ("puces", [
        "**Le faux G1** (`g1_jumeau`) répond à l'ordre 7105 comme le vrai et fait bouger le robot de Gazebo. Il "
        "imite ses défauts mesurés : aucun pas sous le seuil de vitesse, des modes (assis, marche, course), une "
        "odométrie qui dérive (2 % trop longue).",
        "**Le faux service de cartographie** répond aux ordres 1801 et 1804 et publie la position du robot "
        "avec un peu de bruit.",
        "**Le pont, le guide, Nav2 et le recalage** sont les vrais programmes, sans modification.",
    ]),
    ("p", "C'est en répétition qu'un défaut grave a été trouvé et corrigé avant tout essai réel : après un "
          "blocage, « Débloquer » faisait repartir le robot seul vers son ancien but (section 9.4)."),
]
