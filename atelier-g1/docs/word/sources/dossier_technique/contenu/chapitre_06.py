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
        "cherche alors un détour. Depuis le 15/12, s'il ne reste aucun chemin à cause de ces marques, le guide "
        "les oublie et le robot retourne voir (section 6.5).",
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
            ["Statique", "la carte du scan (murs, meubles du jour du scan), lue depuis le 15/12 sur le sujet "
             "`/carte_vivante`", "carte globale seulement ; seule la carte vivante en retire des obstacles "
             "(section 6.5)"],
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
    ("encadre", "Le LiDAR ajoute des obstacles, il n'en efface aucun",
     ["Dans Nav2, le LiDAR en direct peut **ajouter** des obstacles, mais il n'efface jamais ceux de la carte "
      "du scan. C'est voulu : il voit mal certaines choses (un pied de table fin, une vitre, un objet bas), et "
      "le robot ne doit pas marcher dans un obstacle qu'il ne voit pas à cet instant. La contrepartie, jusqu'au "
      "14/12 : la moindre tache de la carte pouvait bloquer le robot, et il fallait la gommer à la main. La "
      "section suivante décrit la correction du 15/12, qui garde cette règle."],
     "info"),

    # ------------------------------------------------------------------ section ajoutée le 15/12/2026
    ("h2", "La carte vivante : le robot se fie à ses capteurs avant la carte"),
    ("p", "Nettoyer la carte n'a pas suffi. Le même jour, à 14 h 20, en route vers le point « 2 », le robot "
          "s'est trouvé à 0,35 m exactement d'un obstacle de la carte (des tables), dans un passage d'un mètre. "
          "Nav2 a refusé 22 fois de calculer un chemin (« Starting point in lethal space »), sans regarder ce "
          "que voyait le LiDAR. Le guide a alors marqué deux couloirs « bouchés » et refusé une dizaine de "
          "« Y aller », dans une pièce dégagée."),
    ("p", "La correction du 15/12 part d'une idée simple : **la carte sert à se situer ; elle ne doit pas "
          "empêcher le robot de partir de l'endroit où il se tient**. Un nouveau nœud du projet, "
          "`carte_vivante`, se place entre la carte du lieu et le calcul du chemin."),
    ("schema", "carte_vivante",
     "La carte vivante : ce qui change (le calcul du chemin) et ce qui ne change pas (ce qui protège le robot)",
     16.6, 5.3),
    ("p", "Le fichier de la carte n'est jamais modifié, et le sujet `/map` non plus : l'Atelier et RViz le "
          "lisent toujours. Un seul réglage de Nav2 change : la couche statique de la carte de coût globale lit "
          "`/carte_vivante` au lieu de `/map`."),
    ("code", "# ws/src/g1_nav/config/nav2_g1_reel.yaml (carte de coût globale)\n"
             "static_layer:\n"
             "  plugin: \"nav2_costmap_2d::StaticLayer\"\n"
             "  map_subscribe_transient_local: True\n"
             "  map_topic: /carte_vivante      # ajouté le 15/12 : avant, la couche lisait /map"),
    ("table", {
        "legende": "Les trois règles de la carte vivante (`g1_nav/carte_vivante.py`, réglages `REGLAGES`)",
        "entetes": ["Règle", "Ce que le nœud retire de la carte", "Les chiffres"],
        "largeurs": [3.3, 6.3, 7.0],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["1. Là où le robot se tient",
             "les cases occupées autour du robot : il y est, donc la place est libre. Un mur ou un gros "
             "obstacle n'est ignoré que tant que le robot est là ; une petite tache le reste un moment après "
             "son passage",
             "un disque de 0,40 m (Nav2 refuse un départ à moins de 0,35 m : une case de plus) ; petite "
             "tache : 100 cases au plus (0,25 m²), ignorée 20 s après le passage ; position inconnue ou "
             "périmée : le disque se referme"],
            ["2. Là où le LiDAR voit le sol (désactivée par défaut)",
             "rien par défaut (réglage `ecarter_par_le_sol` du nœud : faux). Activée, elle écarte une petite "
             "tache là où le LiDAR voit le sol ; jamais un gros obstacle",
             "5 mesures, le sol vu sur la moitié des cases au moins, aucun obstacle vu ; la tache revient dès "
             "la première mesure où le LiDAR y revoit un obstacle, et rien ne l'écarte plus pendant 60 s"],
            ["3. Autour des points placés par l'utilisateur",
             "les cases occupées autour de chaque nœud des itinéraires et de chaque salle. Trop près d'un mur "
             "ou d'un gros obstacle, seules les petites taches sont dégagées",
             "le même disque ; trop près : à moins de 0,25 m (centre de la case), où le disque "
             "ouvrirait le mur : le journal demande de déplacer le point, et le chemin peut encore y être "
             "refusé"],
        ],
    }),
    ("encadre", "Pourquoi la règle 2 est désactivée",
     ["Dans `/points`, le relais ramène au sol tout ce qui est plus bas que 15 cm + 5,2 cm par mètre de "
      "distance : le sol paraît en hauteur quand la tête penche (section 7.6). Un objet bas, de 10 à 20 cm, "
      "est donc indiscernable du sol : la règle effacerait de la carte la tache qui le représente. Or ni la "
      "carte de coût locale (obstacles à partir de 15 cm) ni le Collision Monitor (à partir de 10 cm) ne le "
      "voient : **la carte du lieu est la seule protection contre ces objets**. La règle est écrite et "
      "testée, mais désactivée."],
     "attention"),
    ("p", "Pas de délai de 20 s pour un mur : le long d'un mur fin, il ouvrirait un passage. Les zones "
          "interdites de l'Atelier ne passent pas par ce nœud : elles restent des murs. Le nœud est lancé avec "
          "Nav2 (`navigation.launch.py`) ; s'il s'arrête, `ros2 launch` le relance après 2 s. Il corrige "
          "2 fois par seconde au plus et ne republie la carte que si elle change : la carte de coût globale "
          "ne la relit qu'une fois par seconde, et le calcul du chemin voit donc le disque du robot avec "
          "1,5 s de retard au plus. Il oublie tout quand la position du robot saute (plus de 1 m d'un coup, "
          "ou plus de 0,3 m à plus de 1,5 m/s), quand le compteur « sauts » de `/reperage/etat` augmente, ou "
          "quand le repérage est retrouvé après avoir été perdu. Son état sort chaque seconde sur "
          "`/carte_vivante/etat` (JSON : `version`, `cases_ignorees`, `taches_ecartees`, `cases_taches`, "
          "`cases_robot`, `cases_points`, `sol_vu`, `regle_sol`, `message`), enregistré dans la boîte noire "
          "des séances."),
    ("encadre", "Ce qui ne change pas : ce qui protège le robot",
     ["La carte de coût locale, qui fait dévier le robot (section 6.6), et le Collision Monitor, qui le "
      "ralentit et l'arrête (section 6.7), ne lisent que le LiDAR, jamais la carte du lieu : c'était déjà le "
      "cas. La carte vivante ne retire que des obstacles dessinés sur la carte, et seulement pour le calcul du "
      "chemin : elle ne touche pas à ce que le LiDAR voit en direct."]),
    ("p", "**L'arrivée en deux temps.** Chaque salle a une flèche : le sens dans lequel le robot doit se tenir "
          "une fois arrivé. Le 14/12, le robot est resté cinq minutes à 41 cm de l'accueil : à moins de 0,5 m "
          "du but, le contrôleur le tournait déjà vers la flèche, à l'opposé de son sens d'arrivée, puis ne "
          "demandait plus que 2 à 3 cm/s, des vitesses que le pont ne transmet pas (chapitre 8) ; le guide "
          "attendait sans conclure. Depuis le 15/12, le robot marche jusqu'au point dans le sens de la "
          "marche ; une fois au point, le guide le tourne sur place vers la flèche (par l'action Spin de Nav2, "
          "qui servait déjà à l'accueil), si l'écart dépasse 0,4 rad (environ 23°) dans une salle. Un simple "
          "point de passage n'a pas de flèche : le robot ne s'y tourne pas. Et s'il reste immobile 10 s à "
          "moins de 0,5 m du but, le guide accepte l'arrivée et l'écrit dans le journal, au lieu d'attendre "
          "sans fin."),
    ("p", "**Les couloirs oubliés.** Un couloir où le robot est resté coincé est marqué bouché pendant deux "
          "minutes (section 6.2). S'il existe un détour, le guide le prend, comme avant. Mais si tous les "
          "chemins vers la cible passent par des couloirs marqués, le guide ne refuse plus le « Y aller » : il "
          "oublie ces marques et le robot retourne voir. Une marque est un souvenir, pas ce que le robot voit "
          "maintenant."),
    ("table", {
        "legende": "Les corrections du 15/12 : ce qui est vérifié, ce qui ne l'est pas",
        "entetes": ["Vérification", "État"],
        "largeurs": [13.2, 3.4],
        "taille": 9,
        "lignes": [
            ["Les tests du paquet `g1_nav`, dont ceux des trois règles (règle 2 désactivée, puis activée)",
             "fait (PC)"],
            ["Le vrai nœud ROS rejoué avec la carte d'avant le nettoyage et dix vraies mesures du LiDAR du "
             "14/12. Par défaut : le LiDAR ne retire rien ; une tache n'est ignorée que près du robot. "
             "Règle 2 activée : cinq des six taches gommées à la main sont écartées (39 cases), rien d'autre",
             "fait (PC)"],
            ["En simulation (Gazebo), sur une carte abîmée exprès : l'ancien code échoue (15 « Starting point in lethal "
             "space », puis « Aucun autre chemin ») ; le nouveau arrive sans aucun refus, à 0,20 m du point et "
             "à 5° de la flèche (essai refait avec la version finale)", "fait (PC)"],
            ["Les scénarios de bout en bout rejoués après la correction sont listés dans le journal de "
             "l'Atelier (`docs/journal-atelier.md`, entrée du 15/12/2026)", "voir le journal"],
            ["Sur le robot : partir tout près d'un obstacle de la carte, passer par un point placé près d'un "
             "obstacle, arriver au point puis se tourner vers la flèche", "**à faire**"],
        ],
    }),
    ("encadre", "Les limites à connaître",
     ["- **Rien de tout cela n'a encore été essayé sur le vrai robot.** Les essais : simulation Gazebo, "
      "répétition, rejeu des mesures réelles du 14/12.",
      "- Ce qui est corrigé : le refus de calculer un chemin parce que le robot, ou un point placé, est près "
      "d'un obstacle de la carte (« Starting point in lethal space », 29 fois en tout le 14/12). Mais, "
      "règle 2 désactivée, une fausse tache loin du robot reste un obstacle pour le calcul du chemin : le "
      "robot la contourne ; si elle bouche un passage étroit, il faut la gommer à la main dans la carte.",
      "- Le calcul du contrôleur MPPI était un peu trop lent sur le Jetson (« Control loop missed its "
      "desired rate », section 6.6) : il a été allégé le 15/12 au soir, le gain reste à mesurer sur le robot."],
     "attention"),

    ("h2", "Le contrôleur MPPI"),
    ("p", "Le chemin calculé, il faut le suivre. Le contrôleur **MPPI** imagine 1 000 trajectoires possibles "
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
            ["`batch_size`", "1 000", "trajectoires essayées à chaque calcul (2 000 jusqu'au 15/12)"],
            ["`time_steps` × `model_dt`", "56 × 0,05 s", "il regarde 2,8 s en avant"],
            ["`controller_frequency`", "20 Hz", "un calcul toutes les 50 ms"],
            ["`vx_max`, `vy_max`, `wz_max`", "0,4 ; 0,2 ; 0,6", "m/s et rad/s ; le pont plafonne encore "
             "(0,2 m/s pour les premiers essais)"],
            ["`vx_min`", "0", "pas de marche arrière : un petit recul deviendrait 0,2 m/s vers le visiteur "
             "qui suit"],
            ["`xy_goal_tolerance`", "0,2 m", "le but est atteint à 20 cm"],
        ],
    }),
    ("encadre", "Mesuré le 14/12 : le Jetson peinait à suivre ; allégé le 15/12",
     ["Le 14/12, avec 2 000 trajectoires, le contrôleur a écrit 2 974 fois « Control loop missed its desired "
      "rate of 20 Hz » : un calcul durait 50 à 60 ms pour 50 ms prévus, 4 fois sur 10 environ. Le 15/12 au "
      "soir, `batch_size` passe à 1 000 (valeur par défaut de Nav2) ; cadence et prévision inchangées. Sur le "
      "PC, même trajet dans le même temps, et 21 % d'un cœur au lieu de 32 %. **Le gain sur le Jetson reste à "
      "mesurer** (compter ces messages dans `g1-jetson journal`)."],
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
