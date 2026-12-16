"""Chapitre 8 : le pont de marche."""

BLOCS = [
    ("h1", "Le pont : des vitesses aux pas"),
    ("chapeau", "Nav2 demande une vitesse. Le robot d'Unitree, lui, attend des ordres numérotés. Entre les "
                "deux, notre nœud `pont_g1` traduit, et tient compte de ce que le vrai robot sait faire."),

    ("h2", "L'ordre de marche"),
    ("p", "Le service `sport` du robot accepte l'ordre **7105** : « marche à telle vitesse pendant telle "
          "durée ». C'est un message ROS 2 dont le contenu est un petit texte JSON."),
    ("code", "# ws/src/g1_bridge/g1_bridge/requete.py\n"
             "SUJET_REQUETE = '/api/sport/request'\n"
             "API_SET_VELOCITY = 7105\n"
             "\n"
             "# marche : avant 0,2 m/s, de côté 0,06 m/s, rotation 0,065 rad/s, valable 0,5 s\n"
             "{\"velocity\": [0.2, 0.06, 0.065], \"duration\": 0.5}\n"
             "# arrêt\n"
             "{\"velocity\": [0.0, 0.0, 0.0], \"duration\": 1.0}"),
    ("puces", [
        "Le pont envoie cet ordre **10 fois par seconde**, et chaque ordre ne vaut que **0,5 s**. Si le pont, "
        "le conteneur ou le Jetson s'arrête, les ordres cessent et le robot s'arrête de lui-même.",
        "Le robot répond à chaque demande par un code (0 : accepté). Pendant la séance du 14/12 : 10 922 "
        "demandes envoyées au service, 10 922 réponses reçues.",
    ]),

    ("h2", "Le robot ne sait pas marcher lentement"),
    ("p", "Mesuré le 10/11 : en marche normale, sous 0,12 m/s, le robot ne fait **aucun pas**. Au-dessus, il "
          "va moins vite que demandé (environ 75 %)."),
    ("figure", "seuils_vitesse.png",
     "Mesures du 10/11 sur le G1 en marche normale : vitesse demandée et vitesse atteinte", 15.5),
    ("p", "Or Nav2 demande souvent de petites vitesses, pour finir un trajet ou corriger sa route. Sans "
          "précaution, le robot resterait planté à quelques centimètres du but. Le pont applique donc une "
          "règle : une petite consigne est soit portée au minimum, soit annulée."),
    ("p", "Cette règle a une limite, vue le 14/12 à 41 cm de l'accueil : quand Nav2 ne demande plus que 2 à "
          "3 cm/s, le pont annule la consigne et le robot reste où il est. Depuis le 15/12, c'est le guide qui "
          "tranche : il accepte l'arrivée (section 6.5)."),
    ("code", "# ws/src/g1_bridge/g1_bridge/logique.py (extrait de vitesse_effective)\n"
             "smin, wmin = m['lin'], m['rot']          # minimums : 0,2 m/s et 0,3 rad/s\n"
             "n, a = math.hypot(vx, vy), abs(wz)\n"
             "if (smin > 0 and n >= smin) or (wmin > 0 and a >= wmin):\n"
             "    return (vx, vy, wz)                  # le robot marche déjà franchement\n"
             "if n < z['lin'] or (smin > 0 and n < SEUIL_NUL):\n"
             "    vx = vy = n = 0.0                    # zone morte : sous 0,05 m/s, rien\n"
             "if a < z['rot'] or (wmin > 0 and a < SEUIL_NUL):\n"
             "    wz = a = 0.0                         # zone morte : sous 0,1 rad/s, rien\n"
             "...\n"
             "if lin_petit and (not rot_petit or n / smin >= a / wmin):\n"
             "    k = smin / n                         # marche : portée au minimum,\n"
             "    ...                                  # même direction, sous les plafonds\n"
             "    return (vx * k, vy * k, wz)\n"
             "return (0.0, 0.0, math.copysign(min(wmin, p['wz']), wz))    # rotation seule"),
    ("table", {
        "legende": "La règle sur quelques exemples (plafonds du 14/12 : 0,2 m/s, 0,125 m/s, 0,3 rad/s)",
        "entetes": ["Nav2 demande (vx ; vy ; wz)", "Le pont envoie", "Pourquoi"],
        "largeurs": [4.8, 4.2, 7.6],
        "taille": 9,
        "lignes": [
            ["(0,03 ; 0 ; 0)", "(0 ; 0 ; 0)", "sous la zone morte : un arrêt"],
            ["(0,08 ; 0 ; 0)", "(0,20 ; 0 ; 0)", "petite marche : portée au minimum"],
            ["(0,20 ; 0,06 ; 0,065)", "inchangé", "marche franche : les petites corrections passent"],
            ["(0 ; 0 ; 0,15)", "(0 ; 0 ; 0,30)", "petite rotation : portée au minimum"],
            ["(0,02 ; 0 ; 0,20)", "(0 ; 0 ; 0,30)", "l'intention dominante est de tourner"],
            ["(0,10 ; 0,10 ; 0)", "(0,125 ; 0,125 ; 0)", "en biais : porté au minimum, borné par le plafond de "
             "côté"],
        ],
    }),
    ("p", "La même fonction existe en deux exemplaires, dans le pont et dans l'Atelier. Un test les compare sur "
          "des milliers de consignes tirées au hasard, pour qu'elles ne divergent jamais."),

    ("h2", "Mode course ou marche normale : la mesure du 14/12"),
    ("p", "Le robot a plusieurs modes de marche, choisis à la télécommande. Le pont lit le mode chaque seconde "
          "(ordre 7001) et l'accepte ou non."),
    ("table", {
        "entetes": ["Mode lu", "Nom", "Le pont laisse-t-il marcher ?"],
        "largeurs": [2.6, 4.6, 9.4],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["501", "marche normale", "oui"],
            ["802", "course", "oui depuis le 12/12, mais voir la mesure ci-dessous"],
            ["550", "danse ou geste en cours", "non ; **à la fin, le robot revient en course (802)**, pas en "
             "marche normale"],
            ["706, 3, 1", "accroupi, assis, amorti", "non"],
        ],
    }),
    ("figure", "course_marche.png",
     "Vitesse demandée et vitesse réelle, le 14/12 : en mode course (à gauche) et en marche normale (à droite)",
     16.6),
    ("puces", [
        "**En mode course**, le robot a reçu 100 ordres de marche à 0,2 m/s en 10 secondes, les a tous "
        "acceptés, et n'a parcouru que **1 cm**. Le guide a conclu « bloqué » et a abandonné.",
        "**En marche normale**, le même ordre le fait marcher à 0,15 à 0,17 m/s : c'est le premier trajet "
        "autonome, de l'accueil au point « Essai à 2,5 m », en 17 secondes.",
        "Le seuil de vitesse du mode course n'est pas encore mesuré. En attendant, la navigation se fait en "
        "marche normale, et l'Atelier affiche le mode dans sa barre de titre (« Robot prêt, marche »).",
    ]),

    ("h2", "Les sécurités du pont, en bref"),
    ("puces", [
        "**Plafonds** : jamais plus que la vitesse maximale choisie (0,2 m/s pour les premiers essais).",
        "**Repérage exigé** : pas de mouvement si le robot ne sait plus où il est. Vu le 14/12 : à 14 h 27, le "
        "repérage d'Unitree a décroché (la position a filé de 7,7 m en 25 secondes alors que les jambes "
        "n'avaient bougé que de 9 cm) ; le pont a arrêté le robot.",
        "**Verrou** : après ARRÊT, plus aucun ordre ne passe jusqu'à « Débloquer », et rien ne repart seul.",
        "**Mode** : assis, amorti ou en pleine danse, aucun ordre de marche.",
    ]),
    ("p", "Le détail de ces barrières est dans le rapport technique (chapitre 9)."),
]
