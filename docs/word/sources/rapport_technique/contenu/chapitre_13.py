"""Chapitre 13 : validation, limites, suite."""

BLOCS = [
    ("h1", "Validation, limites et suite"),
    ("chapeau", "Un logiciel qui fait marcher un robot parmi des personnes doit être vérifié avant chaque "
                "essai. Ce chapitre dit comment il l'est, ce qui a été validé sur le vrai robot, et ce qui "
                "reste à faire."),

    ("h2", "Comment le logiciel est testé"),
    ("table", {
        "legende": "Les trois niveaux de tests",
        "entetes": ["Niveau", "Ce qui est vérifié", "Nombre"],
        "largeurs": [3.6, 9.6, 3.4],
        "taille": 9.5,
        "premiere_col_gras": True,
        "lignes": [
            ["Tests unitaires", "chaque fonction : géométrie des mires, règles du pont, traitement du scan, "
             "routes du serveur, interface dans Firefox sans fenêtre", "[[tests_atelier]] tests de l'Atelier ; "
             "[[fonctions_test_ros]] fonctions pour les paquets ROS 2"],
            ["Critères de bout en bout", "un scénario complet dans Gazebo, sans robot : scanner, placer, aller à "
             "une salle, ARRÊT, détour, démo, recalage sur une mire…", "[[criteres]] critères"],
            ["Séances sur le robot", "ce que la simulation ne peut pas dire : seuils de vitesse, glissement, "
             "horloges, caméras", "4 séances"],
        ],
    }),
    ("p", "À la fin de la vague 6 (10/11), les 42 critères de l'époque passaient tous. Les critères 43 à 48 "
          "ont été ajoutés le 12/12 pour les mires, le recalage, la caméra de la tête et le mode course. Le 13/12, "
          "la recette de la vague 7 a passé les 48 critères."),

    ("h2", "Les revues, les corrections et la recette du 13/12"),
    ("p", "Avant la recette, deux relectures indépendantes ont cherché les défauts des mires et du recalage : "
          "l'une sur l'interface, l'autre sur le code et la sécurité. Elles en ont trouvé 31 (17 et 14), dont "
          "un bloquant : quand la correction du repérage échouait pendant un recalage, le robot perdait son "
          "repérage et restait au point. Tous sont corrigés, chacun avec un test qui l'empêche de revenir."),
    ("p", "La recette a ensuite tout rejoué : les suites de tests, puis les 48 critères de bout en bout (3 heures "
          "environ). Elle a encore trouvé cinq défauts, corrigés à la cause avec un test chacun. Le dernier : le "
          "relais du repérage et le guide se fermaient parfois avec une erreur quand on les arrêtait, sans effet "
          "sur la marche du robot."),
    ("table", {
        "legende": "L'état des tests à la fin de la recette",
        "entetes": ["Tests", "Résultat"],
        "largeurs": [5.2, 11.4],
        "taille": 9.5,
        "premiere_col_gras": True,
        "lignes": [
            ["Tests de l'Atelier", "2 326 réussis, 0 échec ; 3 sautés, qui demandent les scans réels (rejoués sur "
             "le code final le 14/12)"],
            ["Paquets ROS 2", "948 réussis dans les 7 paquets du projet (cas multiples et contrôles de style "
             "compris), 0 échec ; 10 sautés"],
            ["Conteneur du Jetson", "79 réussis, 0 échec ; 1 sauté"],
            ["Critères de bout en bout", "48 réussis sur 48"],
            ["Défauts trouvés", "31 par les revues et 5 par la recette : tous corrigés, chacun avec son test"],
        ],
    }),

    ("h2", "Ce qui est validé sur le vrai robot"),
    ("table", {
        "entetes": ["Date", "Validé"],
        "largeurs": [2.4, 14.2],
        "taille": 9.5,
        "premiere_col_gras": True,
        "lignes": [
            ["27/10", "Scan complet du bâtiment (3 min 54 s, 69,8 m) ; ordre de marche 7105 ; démarrage des "
                      "services de cartographie depuis le PC."],
            ["10/11", "Diagnostic sur le robot ; lecture du mode ; seuils de vitesse en avant, de côté et en "
                      "rotation ; vitesses atteintes ; arrêt 1,5 à 2 s après le dernier ordre."],
            ["19/11", "Image de la caméra de la tête ; détection de la mire à 0,68 m ; le robot suit une mire "
                      "tenue à la main."],
            ["14/12", "Repérage par l'ordre 1804 ; **premiers trajets autonomes** en marche normale (2,5 m en "
                      "17 s) ; retour automatique. Défaut trouvé : le robot ne voyait pas les obstacles ; "
                      "correction écrite, à valider sur le robot (voir le dossier technique des outils)."],
        ],
    }),

    ("h2", "Les limites connues"),
    ("puces", [
        "**Pas encore essayé sur le vrai robot** : le recalage sur une mire (et la correction du repérage qu'il "
        "demande au SLAM d'Unitree), l'arrêt devant une personne avec le nouveau nuage du LiDAR, l'essai du "
        "pont tué en pleine marche. En mode course, le robot ne fait aucun pas à 0,2 m/s (mesuré le 14/12).",
        "**Précision du placement** : le robot glisse de 11 à 22 cm après un ordre ; la précision de 1 à 2 cm "
        "obtenue en simulation ne sera pas atteinte.",
        "**Orientation à l'arrivée** : Nav2 peut arriver tourné de 20° environ ; une mire au sol peut alors "
        "être au bord de l'image.",
        "**Zones lentes** : sous la vitesse minimale du robot, un ralentissement n'a pas d'effet ; seul "
        "l'arrêt devant l'obstacle protège.",
        "**Câble** : le PC reste relié au robot par Ethernet pendant la navigation.",
        "**Simulation** : Gazebo ne simule pas la marche sur deux jambes, seulement le déplacement du robot.",
    ]),

    ("h2", "La suite"),
    ("num", [
        "Avant la séance : envoyer au Jetson l'image du conteneur refaite le 13/12 (`g1-jetson envoyer`).",
        "Sur le robot, en suivant `docs/tutoriel-seance-3.md` : sécurité du pont, repérage, premier trajet "
        "autonome, seuils en mode course ; puis poser les mires et mesurer la précision du recalage.",
        "Programmer le mode patrouille (section 11.5).",
        "Démonstration finale du 18/12 : accueil d'un visiteur par la borne, visite accompagnée, retour.",
    ]),

    ("h2", "Glossaire"),
    ("table", {
        "entetes": ["Mot", "Signification"],
        "largeurs": [3.6, 13.0],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["A*", "algorithme qui cherche le plus court chemin dans un graphe"],
            ["ArUco", "famille de marqueurs carrés noir et blanc, lisibles par une caméra (bibliothèque OpenCV)"],
            ["Conteneur Docker", "boîte logicielle qui contient un programme et tout ce dont il a besoin"],
            ["Gazebo", "simulateur 3D pour la robotique"],
            ["LiDAR", "capteur qui mesure des distances au laser et produit des nuages de points"],
            ["MPPI", "contrôleur de Nav2 qui choisit la meilleure parmi des milliers de trajectoires essayées"],
            ["Nav2", "ensemble de programmes de navigation de ROS 2"],
            ["Nuage de points", "ensemble de points 3D mesurés par le LiDAR"],
            ["Odométrie", "position calculée par le robot à partir de ses propres mouvements ; elle dérive"],
            ["Pont", "nœud du projet qui traduit les vitesses de Nav2 en ordres pour le robot"],
            ["RANSAC", "méthode qui trouve un plan (ici le sol) dans un nuage malgré les points parasites"],
            ["Recalage", "correction de la position du robot à partir d'une mire dont la place est connue"],
            ["Repérage", "le robot retrouve sa position sur la carte"],
            ["ROS 2", "boîte à outils qui fait communiquer les programmes d'un robot"],
            ["SLAM", "localisation et cartographie simultanées"],
            ["solvePnP", "fonction d'OpenCV qui calcule la position d'un objet connu à partir de son image"],
            ["Sujet (topic)", "canal nommé par lequel les nœuds ROS 2 échangent des messages"],
        ],
    }),
]
