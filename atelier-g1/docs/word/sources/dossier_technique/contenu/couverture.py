"""Couverture du dossier technique."""

COUVERTURE = {
    "surtitre": "Projet robot d'accueil · Unitree G1 EDU · équipe Sinan",
    "titre": "Atelier G1",
    "sous_titre": "Dossier technique : les outils (ROS 2, Gazebo, RViz, Nav2), le réseau et le code important",
    "resume": (
        "Ce dossier explique, outil par outil, comment le logiciel du robot d'accueil est fait : ce que fait "
        "chaque outil, où il tourne, comment il est réglé, et le code qui compte. Chaque chapitre s'appuie sur "
        "des extraits du vrai code et sur des mesures prises sur le robot, surtout pendant la séance du "
        "14/12/2026, celle des premiers trajets autonomes. Il complète le rapport technique, qui décrit le "
        "logiciel fonction par fonction."
    ),
    "fiche": [
        ["Les outils", "ROS 2 Humble et CycloneDDS (communication), Gazebo Fortress (simulation), RViz 2 "
                       "(visualisation), Nav2 (navigation), rosbag2 (enregistrement), Docker (sur le Jetson), "
                       "OpenCV (mires ArUco)."],
        ["Le code cité", "Le pont de marche, le relais du LiDAR, la carte vivante, le guide, le modèle du robot "
                         "dans Gazebo, les réglages de Nav2 et du réseau. Chaque extrait porte le nom de son "
                         "fichier."],
        ["Les courbes", "Débit des données, gonflement des obstacles, zones de sécurité, nuage du LiDAR, vitesse "
                        "demandée et vitesse réelle, premiers trajets sur la carte : tracées à partir des "
                        "enregistrements du robot."],
        ["État décrit", "Celui du [[date]] ([[commits]] commits Git). La correction du LiDAR du 14/12 "
                        "(chapitre 7) et celles du 15/12, la carte vivante et la nouvelle arrivée (section 6.5), "
                        "sont écrites et testées sur le PC, pas encore essayées sur le robot."],
    ],
    "lecture_titre": "Comment lire ce dossier",
    "lecture": [
        "Les chapitres 1 à 3 posent le décor : les outils, ROS 2 et le réseau. Les chapitres 4 et 5 montrent les "
        "deux fenêtres du développeur, Gazebo et RViz. Les chapitres 6 à 8 suivent une commande, du but choisi "
        "jusqu'au pas du robot. Le chapitre 9 donne les mesures de la séance du 14/12.",
        "- Dans le texte, `ce style` désigne un nom de fichier, une commande ou un sujet ROS 2.",
        "- Les blocs gris sont du code ou des commandes. Les extraits viennent du dépôt ; ils sont parfois "
        "raccourcis, et quelques commentaires d'explication y sont ajoutés.",
        "- Les mots techniques sont expliqués à leur première apparition et dans le glossaire (chapitre 10).",
    ],
}
