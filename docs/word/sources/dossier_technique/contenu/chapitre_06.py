"""Chapitre 6 : Nav2."""

BLOCS = [
    ("h1", "Nav2 : du but aux vitesses"),
    ("chapeau", "Nav2 est l'ensemble de programmes de navigation de ROS 2. On lui donne un but ; il calcule un "
                "chemin, puis, vingt fois par seconde, la vitesse à demander au robot. Ce chapitre suit cette "
                "chaîne, avec les réglages choisis pour le G1."),

    ("h2", "La chaîne, d'un bout à l'autre"),
    ("schema", "chaine_vitesse", "D'un chemin à un pas : la chaîne des vitesses et ses sujets", 16.6, 4.5),
    ("p", "Avant Nav2, notre nœud **guide** choisit par quels couloirs passer. Après Nav2, notre **pont** "
          "traduit la vitesse en ordre de marche (chapitre 8). Entre les deux, Nav2 fait le calcul."),

    ("h2", "Le guide : le plus court chemin dans les couloirs (A*)"),
    ("p", "Dans l'Atelier, on relie les points par des couloirs : cela forme un graphe. Pour aller d'un point à "
          "un autre, le guide y cherche le plus court chemin avec l'algorithme **A*** : il explore d'abord les "
          "nœuds qui semblent rapprocher du but."),
    ("code", "# ws/src/g1_nav/g1_nav/routeur.py\n"
             "# File de priorité : (coût estimé total, coût depuis le départ, nœud)\n"
             "ouverts = [(self.distance(depart, arrivee), 0.0, depart)]\n"
             "meilleurs = {depart: 0.0}\n"
             "precedents = {}\n"
             "while ouverts:\n"
             "    _, cout, noeud = heapq.heappop(ouverts)\n"
             "    if noeud == arrivee:\n"
             "        chemin = [noeud]\n"
             "        while chemin[-1] in precedents:\n"
             "            chemin.append(precedents[chemin[-1]])\n"
             "        return chemin[::-1]\n"
             "    if cout > meilleurs.get(noeud, math.inf):\n"
             "        continue    # entrée périmée de la file\n"
             "    for voisin in sorted(self.voisins[noeud]):\n"
             "        if self.est_bloque(noeud, voisin):\n"
             "            continue\n"
             "        nouveau = cout + self.distance(noeud, voisin)\n"
             "        if nouveau < meilleurs.get(voisin, math.inf):\n"
             "            meilleurs[voisin] = nouveau\n"
             "            precedents[voisin] = noeud\n"
             "            heapq.heappush(ouverts,\n"
             "                (nouveau + self.distance(voisin, arrivee), nouveau, voisin))\n"
             "return None"),
    ("puces", [
        "« coût estimé total » = le chemin déjà fait + la distance à vol d'oiseau jusqu'au but. C'est cette "
        "estimation qui rend A* plus rapide qu'une recherche à l'aveugle.",
        "`est_bloque` : un couloir où le robot est resté coincé est marqué bloqué pendant deux minutes ; A* "
        "cherche alors un détour.",
        "`return None` : aucun chemin. Le 14/12, « Y aller » vers le point « 1 » a d'abord échoué ainsi : "
        "aucun couloir ne le reliait aux autres points.",
    ]),

    ("h2", "Les cartes de coût"),
    ("p", "Nav2 ne travaille pas sur la carte brute, mais sur une **carte de coût** : une grille de cases de "
          "5 cm, où chaque case reçoit un nombre de 0 (libre) à 254 (obstacle). Elle est faite de couches "
          "superposées."),
    ("table", {
        "legende": "Les couches des cartes de coût",
        "entetes": ["Couche", "D'où viennent ses obstacles", "Remarque"],
        "largeurs": [3.4, 6.4, 6.8],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["Statique", "la carte du scan (murs, meubles du jour du scan)", "carte globale seulement ; rien ne "
             "l'efface"],
            ["Voxel", "le nuage du LiDAR en direct (`/points`)", "ajoute ce qui n'est pas sur la carte, et "
             "l'efface quand cela disparaît"],
            ["Gonflement", "calculée : chaque obstacle est entouré d'une zone de coût", "éloigne le robot des "
             "murs"],
            ["Zones interdites", "les zones dessinées dans l'Atelier", "un filtre posé sur la carte globale"],
        ],
    }),
    ("p", "Il y a deux cartes : la **globale** (tout l'étage, pour calculer le chemin) et la **locale** (un "
          "carré de 7 m qui suit le robot, pour calculer les vitesses)."),
    ("figure", "inflation.png",
     "Le gonflement : coût d'une case selon sa distance à l'obstacle le plus proche (réglages du vrai robot)",
     14.5),
    ("code", "# ws/src/g1_nav/config/nav2_g1_reel.yaml (carte locale)\n"
             "robot_radius: 0.35\n"
             "plugins: [\"voxel_layer\", \"inflation_layer\"]\n"
             "inflation_layer:\n"
             "  plugin: \"nav2_costmap_2d::InflationLayer\"\n"
             "  inflation_radius: 0.9\n"
             "  cost_scaling_factor: 4.0"),
    ("puces", [
        "À moins de **0,35 m** d'un obstacle (le rayon du robot), le coût vaut 253 : le robot toucherait. "
        "Aucun chemin ne peut partir de là, ni y arriver.",
        "Au-delà, le coût baisse en exponentielle : coût = 252 × exp(−facteur × (distance − 0,35)).",
        "Un grand rayon de gonflement fait passer le robot au milieu des couloirs.",
    ]),

    ("h2", "Quand la carte bloque le robot"),
    ("p", "Le 14/12, le premier « Y aller » a été refusé avec le message « Starting point in lethal space » : "
          "pour Nav2, le robot était déjà dans un obstacle. La carte du scan contenait six petites taches de 4 "
          "à 9 cases sur la ligne de marche, sans doute des jambes ou des pieds de chaise présents le jour du "
          "scan."),
    ("figure", "carte_avant_apres.png",
     "La carte autour de l'accueil, avant et après nettoyage. En rouge : la zone où le centre du robot ne peut "
     "pas se trouver (à moins de 0,35 m d'un obstacle)", 16.6),
    ("table", {
        "entetes": ["Point", "Obstacle le plus proche, avant", "Après nettoyage"],
        "largeurs": [5.0, 5.8, 5.8],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["Accueil", "0,41 m (à 6 cm de l'interdit)", "0,66 m"],
            ["« Essai à 2,5 m »", "0,32 m : point interdit", "1,30 m"],
            ["Passage vers 2 m", "76 cm de large pour un robot de 70 cm", "libre"],
        ],
    }),
    ("encadre", "Pourquoi le LiDAR n'efface pas la carte",
     ["Le LiDAR en direct peut **ajouter** des obstacles, mais il n'efface jamais ceux de la carte du scan. "
      "C'est voulu : il voit mal certaines choses (un pied de table fin, une vitre). S'il pouvait effacer la "
      "carte, le robot pourrait marcher dans un obstacle qu'il ne voit pas à cet instant. La contrepartie : une "
      "carte doit être scannée dans un lieu rangé, ou nettoyée ensuite."],
     "info"),

    ("h2", "Le contrôleur MPPI"),
    ("p", "Le chemin calculé, il faut le suivre. Le contrôleur **MPPI** imagine 2 000 trajectoires possibles "
          "pour les 2,8 secondes à venir, note chacune (reste-t-elle près du chemin ? loin des obstacles ? "
          "vers le but ?), et garde un mélange des meilleures."),
    ("table", {
        "legende": "Les réglages du contrôleur pour le G1 (`nav2_g1_reel.yaml`)",
        "entetes": ["Réglage", "Valeur", "Pourquoi"],
        "largeurs": [4.2, 3.4, 9.0],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["`motion_model`", "Omni", "le G1 peut marcher de côté"],
            ["`batch_size`", "2 000", "trajectoires essayées à chaque calcul"],
            ["`time_steps` × `model_dt`", "56 × 0,05 s", "il regarde 2,8 s en avant"],
            ["`controller_frequency`", "20 Hz", "un calcul toutes les 50 ms"],
            ["`vx_max`, `vy_max`, `wz_max`", "0,4 ; 0,2 ; 0,6", "m/s et rad/s ; le pont plafonne encore "
             "(0,2 m/s pour les premiers essais)"],
            ["`vx_min`", "0", "pas de marche arrière : un petit recul deviendrait 0,2 m/s vers le visiteur "
             "qui suit"],
            ["`xy_goal_tolerance`", "0,2 m", "le but est atteint à 20 cm"],
        ],
    }),
    ("encadre", "Mesuré le 14/12 : le Jetson peine à suivre",
     ["Pendant la séance, le contrôleur a écrit 2 974 fois « Control loop missed its desired rate of 20 Hz » : "
      "il n'arrive pas à faire ses 20 calculs par seconde sur le Jetson. Le robot a tout de même suivi ses "
      "chemins, mais c'est une cause probable de ses hésitations. Pistes : moins de trajectoires (1 000), ou "
      "une cadence de 10 Hz."],
     "attention"),

    ("h2", "Le Collision Monitor : le dernier filet"),
    ("p", "Dernier maillon de Nav2 : le Collision Monitor regarde le nuage du LiDAR autour du robot et réduit "
          "ou coupe la vitesse, quel que soit le chemin prévu."),
    ("figure", "zones_collision.png",
     "Les zones du Collision Monitor autour du robot, vues de dessus", 12.5),
    ("code", "# ws/src/g1_nav/config/nav2_g1_reel.yaml\n"
             "collision_monitor:\n"
             "  ros__parameters:\n"
             "    cmd_vel_in_topic: \"cmd_vel_smoothed\"\n"
             "    cmd_vel_out_topic: \"cmd_vel\"\n"
             "    polygons: [\"ralentir\", \"ralentir_pres\", \"arret\"]\n"
             "    arret:\n"
             "      type: \"circle\"\n"
             "      radius: 0.4\n"
             "      action_type: \"stop\"\n"
             "      max_points: 3\n"
             "    observation_sources: [\"points\"]\n"
             "    points:\n"
             "      type: \"pointcloud\"\n"
             "      topic: \"/points\"\n"
             "      min_height: 0.1\n"
             "      max_height: 1.9"),
    ("p", "`max_points: 3` : il faut plus de trois points du LiDAR dans le cercle pour arrêter le robot, ce qui "
          "évite les arrêts sur un point parasite. Mais ce filet ne vaut que ce que vaut le nuage `/points` : "
          "c'est le sujet du chapitre suivant."),
]
