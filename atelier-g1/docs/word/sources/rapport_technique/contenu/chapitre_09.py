"""Chapitre 9 : le pont et la sécurité."""

BLOCS = [
    ("h1", "Le pont vers le robot et la sécurité"),
    ("chapeau", "Nav2 calcule des vitesses ; le robot d'Unitree attend des ordres 7105. Entre les deux, un "
                "nœud du projet, le pont `g1_bridge`, traduit les unes en les autres. C'est aussi là que sont "
                "placées la plupart des sécurités : rien n'atteint les jambes du robot sans passer par lui."),

    ("h2", "Ce que fait le pont"),
    ("puces", [
        "Il reçoit `/cmd_vel` (la vitesse voulue par Nav2 ou par le recalage, après la surveillance des "
        "obstacles) et envoie l'**ordre 7105** au "
        "service `sport`, 10 fois par seconde. Chaque ordre ne vaut que 0,5 s.",
        "Il **plafonne** les vitesses, et monte les trop petites à la **vitesse minimale** que le robot sait "
        "faire (section 4.3).",
        "Il lit le **mode du robot** chaque seconde (ordre 7001) et n'envoie rien si le robot est assis, "
        "amorti ou pas démarré.",
        "Il exige que le robot soit **repéré** sur la carte.",
        "Il publie son état deux fois par seconde sur `/pont/etat` ; l'Atelier l'affiche (« Prêt, en mode "
        "course », « Robot bloqué »…).",
    ]),

    ("h2", "Les barrières de sécurité"),
    ("schema", "securite", "Les barrières entre une demande de mouvement et les jambes du robot", 11.5, 16.0),
    ("table", {
        "legende": "Les sécurités du logiciel",
        "entetes": ["Barrière", "Ce qu'elle fait"],
        "largeurs": [3.6, 13.0],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["Télécommande", "Elle parle directement au robot et reste prioritaire : c'est l'arrêt d'urgence. "
             "Une personne la tient pendant tout essai."],
            ["ARRÊT unique", "Le bouton rouge ou la touche Échap arrête le guide, le pilotage et le recalage en "
             "moins d'une seconde, et pose le verrou."],
            ["Verrou du pont", "Tant qu'il est posé, aucun mouvement ne passe. Il est gardé même si le pont est "
             "relancé."],
            ["Aucune reprise seule", "Quand un empêchement cesse (verrou retiré, robot relevé, pont relancé), "
             "rien ne repart : il faut une nouvelle demande."],
            ["Homme mort", "Chaque ordre de marche ne vaut que 0,5 s. Si le pont, le conteneur, le câble ou le "
             "PC s'arrête, le robot s'arrête seul."],
            ["Plafonds", "0,4 m/s en avant, 0,25 m/s de côté, 0,6 rad/s. Une valeur absurde donne un arrêt."],
            ["Repérage exigé", "Pas de mouvement si le robot n'est pas repéré ou si le repérage est perdu "
             "depuis 3 s."],
            ["Mode du robot", "Assis, amorti ou pas démarré : aucun ordre de marche."],
            ["Robot muet", "Plus de réponse du robot depuis 1 s : arrêt, et il faut une demande neuve."],
            ["Un seul maître", "Le guide ou le pilotage au joystick, jamais les deux à la fois."],
            ["Collision Monitor", "Nav2 arrête le robot à 0,4 m d'un obstacle vu par le LiDAR, pendant un trajet "
             "comme pendant les petits pas du recalage."],
            ["Ordres interdits", "Les ordres dangereux (commande bas niveau des moteurs, certaines danses) sont "
             "refusés sans rien envoyer ; d'autres demandent une confirmation."],
            ["Conteneur", "Il ne redémarre jamais seul : pas de navigation sans un humain."],
            ["Réseau", "Depuis le Wi-Fi, seule la borne visiteur est permise ; l'Atelier ne répond qu'au PC."],
        ],
    }),

    ("h2", "Les états du pont"),
    ("table", {
        "entetes": ["État", "Quand", "Le robot bouge-t-il ?"],
        "largeurs": [3.6, 9.4, 3.6],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["arret_verrouille", "le verrou est posé (ARRÊT, Bloquer)", "non"],
            ["robot_muet", "le robot ne répond plus depuis 1 s", "non"],
            ["pas_en_marche", "le mode lu ne permet pas de marcher", "non"],
            ["refus", "le robot a refusé l'ordre", "non"],
            ["pilotage", "le joystick a la main : le pont ignore Nav2", "non (par le pont)"],
            ["attente_reperage", "le robot n'est pas repéré", "non"],
            ["en_mouvement", "une consigne fraîche est envoyée", "oui"],
            ["pret", "tout va bien, aucune consigne en cours", "non"],
        ],
    }),

    ("h2", "Un déblocage ne relance jamais un mouvement"),
    ("p", "En répétition, un défaut grave a été trouvé : « Bloquer » posait le verrou, mais Nav2 gardait son "
          "but ; à « Débloquer », le robot repartait seul vers l'ancienne destination (3,5 m en 15 s, sans "
          "aucune demande). La règle est maintenant écrite et testée : **aucune levée d'un empêchement ne "
          "relance un mouvement**. Le guide annule lui-même son trajet et le robot attend un nouveau "
          "« Y aller »."),
    ("p", "Deux relectures du code ont ensuite cherché les cas voisins (pont tué puis relancé, joystick resté "
          "tenu, chorégraphie en cours, retour automatique prévu) : onze défauts ont été corrigés, chacun avec "
          "un test qui échoue sans la correction. Après correction, le robot simulé parcourt 0,0 cm dans les "
          "15 s qui suivent chaque déblocage. Sur le vrai robot, on a mesuré le 10/11 qu'il s'arrête 1,5 à 2 s "
          "après le dernier ordre ; l'essai du pont tué en pleine marche reste à faire."),
    ("encadre", "Les règles d'une séance avec le robot",
     ["- Deux personnes : l'une tient la télécommande, l'autre est au PC.",
      "- « Vérifier le robot » au début : câble, services du robot, mode, batterie, caméras.",
      "- Vitesses réduites pour les premiers trajets.",
      "- On arrête tout si un mouvement part sans avoir été demandé."],
     "attention"),
]
