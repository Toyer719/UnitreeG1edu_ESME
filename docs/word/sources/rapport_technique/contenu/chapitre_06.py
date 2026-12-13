"""Chapitre 6 : placer les points."""

BLOCS = [
    ("h1", "Placer les points dans la carte"),
    ("chapeau", "Une fois la carte faite, on y indique où sont l'accueil et les salles, par où le robot peut "
                "passer et où il ne doit jamais aller. Tout se fait à la souris, dans le nuage 3D ou sur le "
                "plan 2D, et s'enregistre dans de simples fichiers texte."),

    ("h2", "Placer dans le nuage de points 3D"),
    ("p", "La vue 3D affiche le nuage du scan, coloré selon la hauteur au-dessus du sol (vert au sol, rouge en "
          "haut) : on reconnaît les murs, les portes et les meubles. On clique sur le sol pour poser un point, "
          "on le glisse pour le déplacer, et sa poignée règle son orientation, c'est-à-dire le sens dans lequel "
          "le robot regardera en arrivant."),
    ("capture", ["v2_05_reel_placer.png"],
     "Placer une salle dans le nuage 3D du vrai scan : le point choisi, sa flèche d'orientation et ses coordonnées "
     "dans le panneau de droite", 16.0),
    ("puces", [
        "Le nuage (299 558 points pour le scan du 27/10) arrive au navigateur en un seul envoi binaire et "
        "s'affiche avec **three.js** (WebGL). La souris se manie comme dans SolidWorks : tourner, glisser, zoomer, "
        "vues de dessus, de face et isométrique.",
        "Un clic est transformé en position sur le sol par un **lancer de rayon** : la droite qui part de la "
        "caméra et passe par le pixel cliqué est coupée avec le plan du sol.",
        "Les coordonnées x et y de la vue 3D sont celles du repère `map` : un point placé en 3D est au même "
        "endroit sur le plan 2D et pour Nav2, sans conversion.",
    ]),

    ("h2", "Placer sur le plan 2D"),
    ("p", "Le plan 2D (bibliothèque **Leaflet**, une unité égale un mètre) affiche la carte de navigation. Il "
          "sert surtout à tracer les couloirs et les zones, plus faciles à dessiner vus de dessus."),
    ("capture", ["v2_14_plan2d.png"],
     "Le plan 2D du lieu de démonstration : murs, points et leurs mires, et à droite le panneau du point choisi",
     16.0),
    ("figure", "carte_seance_points.png",
     "La vraie carte du scan du 27/10 avec l'accueil (étoile, origine du scan), les points placés et un couloir",
     9.5, 12.5),

    ("h2", "Ce que l'on place"),
    ("table", {
        "legende": "Les objets d'un lieu",
        "entetes": ["Objet", "Ce que c'est", "Fichier"],
        "largeurs": [3.4, 9.6, 3.6],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["Accueil (point principal)", "le point de départ et de retour du robot, et le point où il se "
             "repère ; un seul par lieu", "`salles.yaml`"],
            ["Salle", "une destination : nom, autres noms, position devant la porte, orientation, phrase "
             "d'arrivée", "`salles.yaml`"],
            ["Nœud et couloir", "le graphe des passages : des points reliés par des segments en ligne droite "
             "dans l'espace libre", "`itineraires.yaml`"],
            ["Zone interdite", "un polygone où le robot n'entre jamais (escalier, vitrine) : elle devient un "
             "masque pour Nav2", "`zones.yaml`"],
            ["Zone lente", "un polygone avec une vitesse maximale", "`zones.yaml`"],
            ["Mire ArUco", "un marqueur imprimé, posé à côté d'un point, pour le recalage (chapitre 10)",
             "`salles.yaml`"],
        ],
    }),
    ("p", "Une salle, telle qu'elle est écrite dans `salles.yaml` (x et y en mètres, theta en radians) :"),
    ("code", "- id: b204\n"
             "  nom: Salle B204\n"
             "  alias: [b204, labo de physique]\n"
             "  etage: rdc\n"
             "  pose: {x: 21.0, y: 13.0, theta: 1.5708}\n"
             "  phrase_arrivee: Voici le labo de physique.\n"
             "  mire: {numero: 0, cote_mm: 150, montage: sol,\n"
             "         pose: {x: 21.0, y: 13.8, theta: 1.5708}, arret: libre}"),
    ("schema", "donnees_lieu", "Les fichiers d'un lieu : ce que l'on décrit, ce qui est fabriqué, qui s'en sert",
     14.0, 12.5),

    ("h2", "Les vérifications"),
    ("p", "« Vérifier le lieu » relit tout avant de naviguer et explique en français ce qu'il faut corriger : un "
          "point dans un mur ou trop près d'un obstacle, une salle sans chemin depuis l'accueil, un couloir qui "
          "traverse un mur ou une zone interdite, deux mires avec le même numéro. Les fichiers eux-mêmes sont "
          "contrôlés par des **schémas JSON** (champs obligatoires, types, valeurs permises)."),
]
