"""Chapitre 11 : accueil, borne, voix, patrouille."""

BLOCS = [
    ("h1", "L'accueil des visiteurs et le mode patrouille"),
    ("chapeau", "La navigation est un moyen : le but est d'accueillir. Une borne laisse le visiteur choisir "
                "sa salle, le robot parle et l'accompagne. Le mode patrouille, lui, reste à faire."),

    ("h2", "La démo d'accueil"),
    ("p", "Un nœud ROS 2, `g1_accueil`, enchaîne tout seul les étapes d'une visite : attendre un visiteur à "
          "l'accueil, le saluer, recevoir son choix, l'accompagner, annoncer l'arrivée, revenir. À chaque "
          "empêchement (ARRÊT, verrou, robot assis, panne), il se met en **pause** et ne repart jamais seul."),
    ("schema", "demo_accueil", "La démo d'accueil : les états du nœud accueil, et la pause", 16.0, 11.5),
    ("capture", ["v2_14_demo.png"],
     "L'écran de la démo d'accueil : l'état en cours, l'adresse de la borne et les statistiques des visites", 16.0),

    ("h2", "La borne visiteur"),
    ("p", "La borne est une page web servie par l'Atelier, ouverte sur une tablette ou un téléphone du même "
          "Wi-Fi. Depuis le réseau, elle seule est permise : on ne peut ni piloter ni débloquer le robot depuis "
          "la tablette."),
    ("captures", [["v2_15_borne_telephone_choix.png"], ["v2_16_borne_telephone_suivi.png"], ["v2_17_borne_tablette.png"]],
     "La borne : choix de la salle au téléphone, suivi de la visite, et la même page sur une tablette", 16.6, 9.5),

    ("h2", "La voix du robot"),
    ("schema", "voix", "La voix : d'une phrase au haut-parleur du robot", 15.0, 9.5),
    ("p", "Les phrases sont fabriquées sur le PC par **Piper**, un programme libre de synthèse vocale, avec une "
          "voix française et sans Internet (environ 0,1 s de calcul par phrase). Le son est ramené à 16 000 Hz "
          "et envoyé au haut-parleur du robot par le service `voice` (ordre 1003), en morceaux de 3 s."),

    ("h2", "Voir les visiteurs"),
    ("p", "La caméra de poitrine est lue dans le conteneur ; sur le PC, **YOLO** (modèle « pose ») trouve les "
          "personnes dans l'image, les suit d'une image à l'autre et estime leur distance. Le guide s'en sert "
          "pour attendre un visiteur qui traîne ; la démo, pour savoir qu'un visiteur est devant le robot."),
    ("capture", ["v2_08_equipe_camera.png"],
     "La vue Caméra : chaque personne détectée est encadrée, avec sa distance estimée (image d'essai)", 15.0),

    ("h2", "Le mode patrouille : ce qui existe et ce qui reste à faire"),
    ("p", "Le mode patrouille, où le robot fait seul le tour des points du lieu, **n'est pas encore "
          "programmé**. Toutes les briques dont il a besoin existent et sont testées :"),
    ("table", {
        "entetes": ["Brique", "État"],
        "largeurs": [8.0, 8.6],
        "taille": 9.5,
        "premiere_col_gras": True,
        "lignes": [
            ["Aller à un point, éviter, faire un détour", "fait (guide et Nav2)"],
            ["Revenir seul à l'accueil", "fait"],
            ["Se recaler sur la mire de chaque point", "fait, vérifié en répétition ; à mesurer sur le robot"],
            ["S'arrêter et ne jamais repartir seul après un empêchement", "fait"],
            ["Enchaîner les points en boucle (la patrouille elle-même)", "à faire"],
        ],
    }),
    ("p", "La patrouille sera une liste de points à visiter dans l'ordre, confiée au guide l'un après l'autre. "
          "Le recalage à chaque étape est ce qui la rend possible sur la durée : sans lui, l'erreur de position "
          "grandirait d'un point au suivant. Une mire absente ou cachée ne l'arrêtera pas : le robot continuera "
          "vers le point suivant."),
]
