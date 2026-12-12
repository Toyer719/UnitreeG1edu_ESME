"""Chapitre 10 : les mires ArUco et le recalage."""

BLOCS = [
    ("h1", "Les mires ArUco et le recalage sur chaque point"),
    ("chapeau", "Au fil des trajets, la position que le robot croit avoir peut s'écarter de la réalité. Une "
                "mire ArUco imprimée, posée à côté d'un point, lui donne un repère sûr : en arrivant, il la "
                "regarde avec la caméra de sa tête, corrige sa position et se place précisément."),

    ("h2", "Qu'est-ce qu'un marqueur ArUco ?"),
    ("p", "Un marqueur ArUco est un carré noir qui contient une grille de cases noires et blanches. Chaque "
          "motif porte un numéro. Une caméra le trouve facilement dans une image et, comme sa taille réelle est "
          "connue, on calcule sa position et son orientation par rapport à la caméra à partir de ses quatre "
          "coins."),
    ("figure", "aruco_dictionnaire.png",
     "Des marqueurs du dictionnaire DICT_4X4_50 (4 × 4 cases, 50 motifs). Les numéros 13 à 18 sont réservés à la "
     "mire « origine » ; les 44 autres servent aux points", 15.0),
    ("capture", ["mire_origine_6aruco*.png"],
     "La mire « origine » à six marqueurs (exemple fourni par un enseignant), utilisée pour les premiers essais",
     8.5, 7.5),
    ("p", "Le calcul utilise **OpenCV** : `detectMarkers` trouve les marqueurs et leurs coins ; `solvePnP` "
          "(méthode IPPE, faite pour les carrés plans) donne la position de la mire dans le repère de la "
          "caméra. On passe ensuite au repère du robot, connaissant la place de la caméra sur la tête."),

    ("h2", "Premiers essais : se placer devant une mire et la suivre"),
    ("p", "Un outil en ligne de commande, `g1-mire`, a d'abord validé la méthode sur le vrai robot (19/11) :"),
    ("puces", [
        "`g1-mire voir` : mire vue à 0,68 m par la caméra de la tête, 4 marqueurs, position stable au "
        "centimètre.",
        "`g1-mire aller` : le robot se place à une distance choisie devant la mire, par petits pas, un axe à "
        "la fois (il tourne d'abord, puis avance ou se décale).",
        "`g1-mire suivre` : on tient la mire à la main et le robot se replace par rapport à elle quand on "
        "bouge. Essai réussi sur le robot.",
    ]),
    ("p", "Le robot ne bouge jamais sans l'option `--armer`, et s'arrête dès que la mire n'est plus vue."),

    ("h2", "Une mire par point, placée dans la carte"),
    ("p", "Dans l'Atelier, chaque point (salle ou accueil) peut recevoir une mire. C'est un seul grand marqueur "
          "de 150 mm, plus facile à voir de loin qu'une planche de petits marqueurs. Son numéro est attribué "
          "automatiquement. La mire a **sa propre position dans la carte, à côté du point** et non dessus : un "
          "point placé contre un mur n'envoie donc pas le robot dans le mur."),
    ("capture", ["02_b204_mire_ajoutee*.png"],
     "Une mire ajoutée à la salle B204 : par défaut au sol, à 0,8 m devant le point, là où la caméra de la tête la "
     "voit bien", 16.0),
    ("capture", ["12_mire_iso_zoom*.png"],
     "La mire dans la vue 3D : on la glisse pour la déplacer, sa poignée la tourne ; un trait la relie à son point",
     16.0),
    ("table", {
        "legende": "Les réglages d'une mire",
        "entetes": ["Réglage", "Choix", "Effet"],
        "largeurs": [3.0, 4.6, 9.0],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["Montage", "au sol ou au mur", "au sol : à plat, une flèche imprimée donne le sens ; au mur : "
             "verticale, à une hauteur choisie (40 cm par défaut)"],
            ["Arrêt", "libre ou lié à la mire", "libre : le point garde sa place, la mire sert de repère ; lié : "
             "la place du point est calculée à partir de la mire"],
            ["Distance", "0 m ou plus", "arrêt lié : distance entre le robot et la mire ; **0 m au sol : le robot "
             "finit sur la mire**"],
            ["Sens", "face ou dos", "arrêt lié : robot tourné vers la mire ou dos à elle"],
            ["Côté", "150 mm par défaut", "côté du carré noir, mesuré sur la feuille imprimée"],
        ],
    }),
    ("figure", "poses_mire.png",
     "Les quatre cas, vus de dessus : arrêt libre, arrêt lié à 1 m, arrêt lié à 0 m (sur la mire), mire au mur",
     16.6),
    ("capture", ["02_cdi_arret_sur_la_mire*.png"],
     "Un arrêt lié à 0 m : le robot s'arrêtera sur la mire ; la navigation l'amène à 0,8 m, puis il finit seul",
     16.0),
    ("capture", ["03_infirmerie_mire_murale*.png"],
     "Une mire au mur, à 40 cm du sol : le robot s'arrête en face", 16.0),
    ("capture", ["04_refus_mur_0_4*.png"],
     "Une sécurité : l'Atelier refuse un arrêt à moins de 0,6 m d'une mire murale, pour que le robot n'aille pas "
     "dans le mur", 16.0),
    ("capture", ["17b_plan2d_tourne*.png"],
     "La même mire sur le plan 2D : le point, la mire et le trait qui les relie", 8.0, 7.5),

    ("h2", "Les PDF à imprimer"),
    ("p", "Le bouton « Imprimer les mires » produit un PDF : une page A4 par mire, à la taille réelle. Le "
          "marqueur est dessiné case par case en dessin vectoriel (bibliothèque reportlab), donc net à toute "
          "taille."),
    ("capture", ["07_pdf_planche*.png"],
     "Le PDF des mires du lieu de démonstration : une page par point, avec le nom, le numéro, le sens de pose et "
     "un trait de contrôle de 100 mm", 16.6),
    ("puces", [
        "Chaque page indique le nom du point, le numéro de la mire, comment la poser (« à poser au sol, la "
        "flèche vers le nord de la carte » ou « à coller au mur, centre à 40 cm du sol ») et sa position.",
        "Un **trait de 100 mm** permet de vérifier à la règle que l'imprimante n'a pas changé l'échelle "
        "(« imprimer à 100 % »). Si le carré ne fait pas 150 mm, on note sa vraie mesure dans le panneau du "
        "point.",
        "Un test automatique relit le PDF comme une image et y retrouve chaque marqueur avec OpenCV, à 0,5 mm "
        "près.",
    ]),

    ("h2", "La caméra de la tête"),
    ("p", "La caméra RealSense D435i de la tête regarde nettement vers le bas. Le service vidéo d'Unitree ne "
          "répondant pas sur ce robot, notre conteneur lit directement la caméra sur le Jetson et publie "
          "l'image sur `/camera_tete/image/compressed` (640 × 480, 10 images par seconde). Elle démarre avec la "
          "navigation."),
    ("figure", "camera_tete_geometrie.png",
     "Ce que voit la caméra de la tête (valeurs par défaut, réglables dans l'Atelier) : le sol entre 0,4 m et "
     "2,2 m devant le robot", 15.0),
    ("p", "C'est pour cela que la mire au sol est le choix par défaut, à 0,8 m devant le point. C'est aussi "
          "pour cela que l'arrêt « sur la mire » se termine à l'aveugle : à moins de 0,4 m, la mire est sous "
          "les pieds du robot et sort de l'image."),
    ("figure", "aruco_detection.png",
     "Détection dans l'image de la caméra de la tête simulée dans Gazebo : la mire est trouvée, numérotée, et "
     "ses axes et sa distance sont calculés", 16.0),

    ("h2", "Le recalage, étape par étape"),
    ("schema", "recalage", "Le recalage sur la mire d'un point", 12.5, 15.0),
    ("num", [
        "**Attendre** que le robot soit arrêté (depuis 0,5 s), que le guide n'ait plus de trajet et que le pont "
        "soit prêt.",
        "**Observer** la mire pendant 1 s et prendre la médiane d'au moins 5 mesures, pour écarter une mesure "
        "aberrante.",
        "**Comparer** : la position de la mire dans la carte est connue, donc la position vraie du robot s'en "
        "déduit. On la compare à celle que donne le repérage.",
        "**Corriger la carte** si l'écart dépasse 5 cm ou 2° : le repérage d'Unitree est relancé (ordre 1804) "
        "depuis la position vue.",
        "**Se placer** au point par petits pas, un axe à la fois, comme `g1-mire aller`. Le robot s'arrête et "
        "revoit la mire entre deux pas. La durée de chaque pas tient compte de la vitesse réellement atteinte "
        "et du glissement mesurés sur le robot.",
        "**Finir à l'aveugle** pour un arrêt « sur la mire » : le dernier tronçon se fait avec l'odométrie des "
        "jambes, sur une distance bornée.",
    ]),
    ("captures", [["02_fenetre_en_cours*.png"], ["03_fenetre_fini*.png"]],
     "La fenêtre du recalage dans l'Atelier : en cours (écart mesuré, pas déjà faits), puis terminé (« Recalé à "
     "4 cm »)", 16.6, 9.0),

    ("h2", "Les sécurités du recalage"),
    ("puces", [
        "**La mire est un plus, jamais une condition.** Point sans mire, mire pas vue, tombée ou cachée, caméra "
        "coupée : rien ne bouge et la visite continue normalement, comme sans mire.",
        "**Écart énorme** (plus de 1 m ou 30° entre le repérage et la mire) : rien ne bouge, l'Atelier affiche "
        "« repérage douteux ». Une mire déplacée par erreur ne peut donc pas envoyer le robot ailleurs.",
        "**ARRÊT, Bloquer, robot assis, nouveau « Y aller », joystick** : le recalage est annulé tout de suite "
        "et rien ne repart seul.",
        "**Limites** : jamais à moins de 0,45 m d'une mire murale, jamais plus de 1,5 m de déplacement en "
        "tout, 12 pas et 90 s au plus.",
    ]),
    ("capture", ["04_fenetre_refuse*.png"],
     "Un refus : la mire dit que le robot est à 1,5 m de l'endroit où le repérage le place ; rien ne bouge", 16.0),
    ("table", {
        "legende": "Le recalage mesuré en répétition (robot simulé, faux G1, caméra de Gazebo)",
        "entetes": ["Essai", "Résultat"],
        "largeurs": [6.6, 10.0],
        "taille": 9.5,
        "premiere_col_gras": True,
        "lignes": [
            ["Position faussée exprès de 36 cm", "corrigée ; le robot finit à 1,4 cm et 0,2° du point, en 3 pas "
             "et 19,6 s"],
            ["Arrêt sur la mire (0 m)", "robot à 1,4 cm du centre de la mire ; 0,82 m faits à l'aveugle"],
            ["ARRÊT pendant le recalage", "annulé en 0,22 s ; 0,0 cm parcouru après « Débloquer »"],
            ["Mire retirée du monde", "échec « mire absente », rien ne bouge"],
            ["Mire murale", "le robot n'est jamais allé à moins de 0,96 m du mur"],
        ],
    }),
    ("p", "Sur le vrai robot, la précision sera moins bonne qu'en simulation : il glisse de 11 à 22 cm après "
          "chaque ordre. La tolérance du placement (6 cm par défaut) se règle dans l'Atelier ; elle sera "
          "mesurée à la prochaine séance."),
    ("capture", ["06_vue_ensemble_3d*.png"],
     "Vue d'ensemble : les mires des points du lieu de démonstration, au sol et au mur", 16.0),
]
