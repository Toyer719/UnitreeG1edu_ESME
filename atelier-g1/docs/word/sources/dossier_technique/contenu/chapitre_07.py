"""Chapitre 7 : le LiDAR et le nuage de points."""

BLOCS = [
    ("h1", "Le LiDAR et le nuage de points"),
    ("chapeau", "Le LiDAR est l'œil du robot : il sert à se repérer et à voir les obstacles. Le 14/12, un essai "
                "tout simple a montré que le robot ne voyait presque rien. Ce chapitre explique pourquoi, et la "
                "correction."),

    ("h2", "Le capteur"),
    ("puces", [
        "Un **Livox MID-360**, dans la tête du robot, à 1,23 m du sol. Il mesure des distances au laser tout "
        "autour de lui (360°), dix fois par seconde.",
        "Son champ vertical va de 7° d'un côté de l'horizontale à 52° de l'autre. Sur le G1, il est monté **à "
        "l'envers** : il regarde donc surtout **vers le bas**, ce qui convient pour voir le sol et les "
        "obstacles bas.",
        "Conséquence : il ne voit pas le sol à moins de 0,96 m du robot (c'est sous lui), et à 40 cm il ne "
        "voit que ce qui dépasse 72 cm de haut. Une personne debout tout près reste visible par son torse.",
    ]),

    ("h2", "Deux nuages très différents"),
    ("p", "Le robot publie plusieurs nuages de points. Notre relais doit en donner un à Nav2, sous le nom "
          "`/points`. Jusqu'au 14/12, il prenait celui du repérage d'Unitree."),
    ("table", {
        "legende": "Les deux nuages, mesurés sur le robot le 14/12",
        "entetes": ["", "Nuage du repérage d'Unitree", "Nuage brut du LiDAR"],
        "largeurs": [3.6, 6.4, 6.6],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["Sujet", "`/unitree/slam_relocation/points`", "`/utlidar/cloud_livox_mid360`"],
            ["Cadence", "10 Hz", "10 Hz"],
            ["Points par mesure", "**300**", "**20 352**, dont environ 3 500 valides"],
            ["Point le plus proche", "0,94 m", "0,10 m"],
            ["Repère", "`map` (la carte)", "`livox_frame` (le capteur)"],
            ["Ce qu'il contient", "les points que le SLAM garde pour se repérer (avec leur normale et leur "
             "courbure)", "tout ce que le laser a touché"],
            ["Devant le robot", "quelques points, au sol", "le sol, les meubles, les personnes"],
        ],
    }),
    ("encadre", "Le défaut de sécurité du 14/12",
     ["Pendant les premiers trajets, l'utilisateur s'est placé devant le robot : **le robot ne s'est pas "
      "arrêté**. Avec 300 points par mesure, aucun à moins de 0,94 m, une personne est invisible : le "
      "Collision Monitor ne s'est pas déclenché une seule fois de toute la séance.",
      "Ce défaut ne pouvait pas se voir en simulation, où le nuage équivalent est complet. Il figurait dans la "
      "liste des points « à vérifier sur le robot », jamais encore vérifié."],
     "attention"),

    ("h2", "Remettre le nuage à l'endroit"),
    ("p", "Le nuage brut est exprimé dans le repère du capteur. Comme le capteur est à l'envers, le sol y "
          "apparaît au-dessus de lui. Il faut le retourner (un demi-tour autour de l'axe avant, le « roulis ») "
          "et corriger une petite inclinaison de 2,7°."),
    ("figure", "nuage_cote.png",
     "Une mesure du LiDAR du robot, vue de côté : telle que le capteur l'envoie, puis remise à l'endroit",
     16.6),
    ("code", "# ws/src/g1_nav/launch/navigation.launch.py\n"
             "NUAGE_ROBOT = '/utlidar/cloud_livox_mid360'\n"
             "# Le MID-360 est monté à l'envers dans la tête (roulis 180°) et incliné de 2,7°\n"
             "POSE_CAPTEUR_ROBOT = [0.0, 0.0, 0.0, math.pi, 0.047, 0.0]\n"
             "FILTRE_NUAGE_ROBOT = {'rayon_corps': 0.25, 'portee_nuage': 6.0, 'pas_nuage': 0.05,\n"
             "                      'pente_sol': 0.052}\n"
             "\n"
             "def reglages_nuage(simu, nuage, repetition):\n"
             "    \"\"\"Paramètres du relais pour la source du nuage : sujet, repère et filtres.\"\"\"\n"
             "    source = nuage or (repetition if simu else NUAGE_ROBOT)\n"
             "    if source == NUAGE_ROBOT and not simu:\n"
             "        return dict(nuage=source, points_repere='capteur',\n"
             "                    pose_capteur=POSE_CAPTEUR_ROBOT, **FILTRE_NUAGE_ROBOT)\n"
             "    return dict(nuage=source)"),
    ("p", "Ces deux angles ne sont pas devinés : ils ont été calculés sur un échantillon pris sur le robot. On "
          "cherche le plan du sol dans le nuage ; sa direction donne le sens et l'inclinaison du capteur."),

    ("h2", "La preuve par la carte"),
    ("p", "Pour vérifier le sens gauche-droite et avant-arrière, on pose le nuage sur la carte du lieu, à "
          "l'endroit où se trouvait le robot. Si l'orientation est bonne, les points en hauteur tombent sur les "
          "murs de la carte."),
    ("figure", "nuage_dessus.png",
     "Le nuage du robot posé sur la carte du lieu : les obstacles vus par le LiDAR (rouge) retrouvent les "
     "murs et les meubles de la carte (gris). Cercle rouge : arrêt à 0,4 m ; tirets : ralentissement à 1 m",
     14.0),
    ("table", {
        "entetes": ["Orientation essayée", "Sol à plat sous le robot", "Obstacles à moins de 15 cm d'un mur de la carte"],
        "largeurs": [6.0, 4.6, 6.0],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["Roulis 180°, tangage +2,7° (retenue)", "53 % des points", "**97 %**"],
            ["Roulis 180° seul", "12 %", "90 %"],
            ["Tangage 180° (retourné dans l'autre sens)", "12 %", "24 %"],
            ["Aucune rotation", "0 %", "sans objet : le sol est au-dessus"],
        ],
    }),

    ("h2", "Filtrer le nuage : le code"),
    ("code", "# ws/src/g1_nav/g1_nav/nuages.py\n"
             "def filtrer_capteur(points, hauteur_capteur, rayon_corps=0.0, portee=0.0, pas=0.0,\n"
             "                    pente_sol=0.0, seuil_sol=0.15):\n"
             "    points = np.asarray(points, dtype=float).reshape(-1, 3)\n"
             "    if not len(points):\n"
             "        return points\n"
             "    distance = np.hypot(points[:, 0], points[:, 1])\n"
             "    hauteur = points[:, 2] + hauteur_capteur\n"
             "    garde = (hauteur > -0.5) & (hauteur < 2.5)\n"
             "    if rayon_corps > 0:\n"
             "        garde &= distance >= rayon_corps\n"
             "    if portee > 0:\n"
             "        garde &= distance <= portee\n"
             "    points, distance, hauteur = points[garde], distance[garde], hauteur[garde]\n"
             "    if pente_sol > 0 and len(points):\n"
             "        au_sol = hauteur < seuil_sol + pente_sol * distance\n"
             "        points = points.copy()\n"
             "        points[au_sol, 2] = -hauteur_capteur\n"
             "    if pas > 0 and len(points):\n"
             "        cubes = np.floor(points / pas).astype(np.int64)\n"
             "        _, premiers = np.unique(cubes, axis=0, return_index=True)\n"
             "        points = points[np.sort(premiers)]\n"
             "    return points"),
    ("table", {
        "legende": "Les quatre filtres, dans l'ordre",
        "entetes": ["Filtre", "Réglage", "À quoi il sert"],
        "largeurs": [3.4, 3.4, 9.8],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["La tête du robot", "`rayon_corps` 0,25 m", "le LiDAR voit sa propre coque (des points à moins de "
             "0,20 m). Sans ce filtre, ils rempliraient le cercle d'arrêt et le robot ne partirait jamais"],
            ["La portée", "`portee_nuage` 6 m", "au-delà, les points sont trop rares pour être utiles"],
            ["Le sol", "`pente_sol` 5,2 cm par m", "voir la section 7.6"],
            ["Un point par cube", "`pas_nuage` 5 cm", "3 500 points deviennent 1 900 : moins de calcul pour le "
             "Jetson, sans perdre d'obstacle (les cases de Nav2 font aussi 5 cm)"],
        ],
    }),

    ("h3", "La chaîne complète"),
    ("schema", "chaine_nuage", "Du LiDAR aux obstacles : le chemin du nuage de points", 13.0, 12.5),
    ("p", "Le relais écrit aussi dans le journal ce qu'il reçoit, et donne l'alerte s'il ne reçoit plus rien :"),
    ("code", "nuage du LiDAR reçu (/utlidar/cloud_livox_mid360, repère « livox_frame », lu comme :\n"
             "capteur) : 3519 points, 1801 donnés à la navigation, dont 272 à plus de 15 cm du sol\n"
             "\n"
             "aucun nuage du LiDAR sur /utlidar/cloud_livox_mid360 depuis 5 s : le robot ne voit\n"
             "pas les obstacles (service lidar_driver du robot arrêté ?)"),

    ("h2", "Le sol ne doit pas devenir un obstacle"),
    ("figure", "sol_distance.png",
     "Hauteur des points mesurés selon leur distance (robot immobile). Le sol est la bande autour de 0 ; "
     "au-dessus de 15 cm, Nav2 voit un obstacle", 15.5),
    ("p", "Robot immobile, le sol est mesuré à quelques centimètres près. Mais en marchant, la tête penche "
          "d'avant en arrière : pour 3° d'inclinaison, un point du sol situé à 4 m paraît 21 cm trop haut, et "
          "Nav2 y verrait un obstacle. Le relais ramène donc au niveau du sol tout point situé sous la ligne "
          "rouge. Ces points ne sont pas jetés : ils servent encore à effacer les obstacles disparus. Le "
          "revers, relevé le 15/12 : un objet bas, de 10 à 20 cm, passe lui aussi sous la ligne rouge, et Nav2 "
          "ne le voit plus. C'est pourquoi la carte vivante n'efface pas, par défaut, les taches de la carte "
          "là où le LiDAR voit le sol (section 6.5)."),


    ("h2", "Ce qui est vérifié, ce qui ne l'est pas"),
    ("table", {
        "entetes": ["Vérification", "État"],
        "largeurs": [10.4, 6.2],
        "taille": 9,
        "lignes": [
            ["14 tests sur une vraie mesure du robot : sol à plat, tête retirée, cercle d'arrêt vide quand la "
             "voie est libre, une personne à 0,3, 0,35, 0,5 et 0,9 m reste dans le nuage", "fait (PC)"],
            ["Le relais lancé pour de bon avec la mesure du robot : 1 800 à 1 900 points publiés, 108 points "
             "sur une personne à 0,5 m", "fait (PC)"],
            ["Sur le robot : une personne immobile à 2 m, robot en marche lente ; ralentissement à 1 m, arrêt à "
             "40 cm", "**à faire**"],
            ["Les bras du robot pendant la marche : faux arrêts ?", "à observer"],
            ["La charge du Jetson avec 1 900 points au lieu de 300", "à mesurer"],
        ],
    }),
]
