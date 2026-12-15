"""Chapitre 8 : navigation Nav2."""

BLOCS = [
    ("h1", "La navigation autonome avec Nav2"),
    ("chapeau", "Pour aller à une salle, le robot doit savoir où il est, choisir un chemin, puis marcher en "
                "évitant ce que la carte ne connaît pas : une chaise déplacée, une personne. C'est le travail "
                "du repérage, du guide et de Nav2."),

    ("h2", "Se repérer sur la carte"),
    ("p", "On ne devine pas la position du robot : on le pose à l'accueil, tourné dans le sens de la flèche, et "
          "on demande au SLAM d'Unitree de se repérer à partir de cette position."),
    ("schema", "reperage", "Le repérage : de « Repérer » au feu vert du pont", 15.0, 9.5),
    ("puces", [
        "L'ordre **1804** part avec la pose de l'accueil et le nom de la carte enregistrée pendant le scan.",
        "Si le robot se retrouve à moins de 1 m et 0,5 rad de la pose annoncée, le relais `odom_vers_tf` "
        "publie la correction `map → odom` : le robot est « repéré ».",
        "Si la position n'arrive plus pendant 3 s, le repérage est « perdu » : le pont arrête le robot.",
    ]),

    ("h2", "D'une salle demandée à un pas du robot"),
    ("schema", "chaine_trajet", "Le chemin d'un trajet : le guide, Nav2, le pont, le robot", 16.6, 9.0),
    ("num", [
        "**« Y aller »** vers une salle arrive au nœud **guide** (`g1_nav/guide.py`).",
        "Le guide cherche le plus court chemin dans le graphe des couloirs avec l'algorithme **A*** et annonce "
        "le départ (« Suivez-moi, je vous emmène à la salle B204 »).",
        "Il confie la suite des points de passage à **Nav2**, qui calcule les vitesses et les publie sur "
        "`/cmd_vel`.",
        "Le **pont** les vérifie et les envoie au robot par l'ordre 7105, dix fois par seconde (chapitre 9).",
        "À l'arrivée, le robot se tourne dans l'orientation de la salle, dit sa phrase, se recale sur la mire "
        "s'il y en a une (chapitre 10), puis revient seul à l'accueil 15 s plus tard.",
    ]),

    ("h2", "Les pièces de Nav2 utilisées"),
    ("table", {
        "legende": "Les composants de Nav2 et leurs réglages pour le G1",
        "entetes": ["Composant", "Rôle", "Réglage dans le projet"],
        "largeurs": [3.6, 6.6, 6.4],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["Planificateur Smac 2D", "trace le chemin sur la carte", "carte du scan et masque des zones interdites"],
            ["Contrôleur MPPI", "calcule les vitesses : il essaie 1 000 trajectoires possibles, 20 fois par "
             "seconde, et garde la meilleure", "modèle « Omni » (le G1 peut marcher de côté) ; il regarde 2,8 s "
             "en avant"],
            ["Cartes de coût", "ajoutent à la carte ce que voit le LiDAR, et gonflent les obstacles",
             "rayon du robot 0,35 m ; gonflement 0,9 à 1 m"],
            ["Lisseurs", "adoucissent le chemin et les vitesses", "vitesses maximales 0,4 m/s en avant, "
             "0,2 m/s de côté, 0,6 rad/s"],
            ["Collision Monitor", "dernier filet : ralentit ou arrête devant un obstacle proche",
             "ralentit de moitié à 1 m devant ou 0,7 m autour ; arrête à 0,4 m"],
        ],
    }),

    ("h2", "Éviter les personnes et les obstacles"),
    ("schema", "visite_etats", "Les états du guide pendant une visite", 16.6, 7.5),
    ("puces", [
        "**Obstacle fixe imprévu** : MPPI le contourne s'il y a la place.",
        "**Personne devant** (à moins de 2,5 m) : le robot attend et demande le passage (« Pardon, puis-je "
        "passer ? »), jusqu'à 20 s.",
        "**Couloir bouché** : sans progrès depuis 8 s, le couloir est marqué bloqué pour 2 minutes et A* "
        "cherche un autre chemin (détour).",
        "**Accompagnement** : avec la caméra de poitrine, le robot ralentit si le visiteur traîne et l'attend "
        "s'il ne le voit plus.",
    ]),
    ("capture", ["v2_06_reel_naviguer.png"],
     "L'onglet Naviguer avec le vrai lieu : état du repérage, liste des salles avec « Y aller », vue de la "
     "caméra en haut à droite", 16.0),
]
