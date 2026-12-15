"""Chapitre 9 : la séance du 14/12."""

BLOCS = [
    ("h1", "La séance du 14/12 : mesures et enseignements"),
    ("chapeau", "Le 14/12/2026, le robot a fait ses premiers trajets autonomes. Tout ce qui suit vient des "
                "enregistrements de cette séance : rien n'est estimé."),

    ("h2", "La boîte noire : rosbag2"),
    ("p", "Dès qu'on ouvre l'espace « Robot réel », l'Atelier enregistre les sujets légers avec **rosbag2** : "
          "vitesses demandées, ordres envoyés, réponses du robot, positions, états du guide et du pont. Les "
          "nuages et les images, trop lourds, ne sont pas gardés. L'enregistrement est une base de données "
          "SQLite : on peut la relire avec quelques lignes de Python, sans relancer ROS 2."),
    ("code", "# extraire.py : relire les vitesses demandées dans l'enregistrement d'une séance\n"
             "c = sqlite3.connect(f\"file:{bag}?mode=ro\", uri=True)          # lecture seule\n"
             "sujets = {nom: i for i, nom in c.execute(\"select id, name from topics\")}\n"
             "requete = \"select timestamp, data from messages where topic_id=?\"\n"
             "for instant, donnees in c.execute(requete, (sujets[\"/cmd_vel\"],)):\n"
             "    # un message Twist : 6 nombres de 8 octets, après 4 octets d'en-tête\n"
             "    vx, vy, vz, wx, wy, wz = struct.unpack_from(\"<6d\", donnees, 4)"),
    ("p", "Toutes les courbes de ce dossier sont tracées ainsi. C'est aussi cette boîte noire qui a permis de "
          "comprendre chaque blocage pendant la séance, quelques minutes après qu'il s'est produit."),

    ("h2", "Les premiers trajets autonomes"),
    ("figure", "trajet_reel.png",
     "Les trajets du 14/12 sur la carte du lieu (position donnée par le repérage). En noir : les obstacles de "
     "la carte ; en couleur chaude : le gonflement. La ligne ondule parce que le robot se balance en marchant",
     12.0),
    ("table", {
        "legende": "Chronologie (marche normale, vitesse plafonnée à 0,2 m/s)",
        "entetes": ["Heure", "Événement", "Mesure"],
        "largeurs": [2.0, 7.2, 7.4],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["14 h 18", "« Repérer » : le robot se situe sur la carte", "à 12 cm du point d'accueil"],
            ["14 h 18", "« Y aller » vers « Essai à 2,5 m »", "**arrivé en 17 s**, 2,5 m parcourus, à 18 cm du "
             "point"],
            ["14 h 19", "« Y aller » vers « 1 »", "4,2 m en 51 s ; s'arrête à 46 cm du point, après 30 s de "
             "rotation sur place"],
            ["14 h 20", "« Y aller » vers « 2 »", "5,3 m en 36 s, puis arrêt : « départ dans un obstacle » (des "
             "tables de la carte, à moins de 0,35 m)"],
            ["14 h 21", "retour automatique vers l'accueil", "revient à 41 cm de l'accueil, puis reste 5 min "
             "sans dire « arrivé » ni « échec »"],
            ["14 h 27", "le repérage d'Unitree décroche", "la position file de 7,7 m en 25 s, les jambes n'ont "
             "bougé que de 9 cm ; le pont arrête le robot"],
        ],
    }),

    ("h2", "Ce qui a bloqué, et pourquoi"),
    ("table", {
        "legende": "Les défauts vus pendant la séance",
        "entetes": ["Ce qu'on a vu", "La cause, trouvée dans les enregistrements", "État"],
        "largeurs": [4.0, 8.2, 4.4],
        "taille": 8.5,
        "premiere_col_gras": True,
        "lignes": [
            ["« Y aller » refusé, alors que rien ne gêne", "la carte du scan avait six petites taches sur la "
             "ligne de marche : le départ était « dans un obstacle »", "corrigé : carte nettoyée (voir aussi "
             "la section 6.5)"],
            ["Le robot ne part pas, en mode course", "à 0,2 m/s, le mode course ne fait aucun pas (100 ordres "
             "acceptés, 1 cm parcouru)", "contourné : marche normale ; seuil à mesurer"],
            ["Après une danse, le robot ne part plus", "à la fin d'un geste (mode 550), le robot revient en "
             "course, pas en marche normale", "à signaler dans l'Atelier"],
            ["**Le robot ne s'arrête pas devant une personne**", "le nuage donné à Nav2 n'avait que 300 points, "
             "aucun à moins de 0,94 m (chapitre 7)", "corrigé et testé sur le PC ; **à valider sur le robot**"],
            ["Arrêt à 41 cm de l'accueil, sans fin", "près du but, le robot se tournait déjà vers la flèche du "
             "point, puis Nav2 ne demandait plus que 2 à 3 cm/s, que le pont ne transmet pas ; le guide "
             "attendait", "corrigé le 15/12 (section 6.5) ; **à valider sur le robot**"],
            ["30 s de rotation au point « 1 »", "même cause ; la rotation finale se fait par à-coups (minimum "
             "de 0,3 rad/s)", "arrivée corrigée le 15/12 ; rotation **à observer**"],
            ["Arrêt en route vers « 2 »", "robot à 0,35 m des tables de la carte : 22 refus de Nav2, puis une "
             "dizaine de « Y aller » refusés par le guide",
             "corrigé le 15/12 (section 6.5) ; **à valider sur le robot**"],
            ["Hésitations", "le contrôleur manque sa cadence de 20 Hz sur le Jetson (2 974 fois)", "à alléger "
             "(non traité)"],
            ["Le repérage décroche", "cause inconnue ; le robot était immobile", "à observer"],
        ],
    }),

    ("h2", "Ce que la séance a validé"),
    ("puces", [
        "Le repérage par l'ordre 1804, depuis le point d'accueil : réussi du premier coup une fois les services "
        "démarrés.",
        "Toute la chaîne du trajet autonome sur le vrai robot : Atelier, guide, Nav2 dans le conteneur du "
        "Jetson, pont, ordres 7105, marche.",
        "Le retour automatique vers l'accueil (arrivé à 41 cm du point).",
        "L'arrêt du robot par le pont quand le repérage est perdu.",
    ]),

    ("h2", "La suite"),
    ("num", [
        "Envoyer au Jetson l'image qui contient la correction du LiDAR et celles du 15/12, puis faire l'essai "
        "de la personne devant le robot : d'abord robot à l'arrêt, puis en marche lente, télécommande en main.",
        "Essayer sur le robot les corrections du 15/12 (section 6.5), puis alléger le contrôleur.",
        "Mesurer le seuil du mode course au portique ; ensuite, les mires ArUco, puis le Wi-Fi.",
    ]),
]
