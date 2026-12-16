"""Couverture du rapport technique."""

COUVERTURE = {
    "surtitre": "Projet robot d'accueil · Unitree G1 EDU · du 21/10 au 18/12/2026",
    "titre": "Atelier G1",
    "sous_titre": "Rapport technique du logiciel : scan 3D au LiDAR, placement des points, navigation, "
                  "sécurité, mires ArUco",
    "resume": (
        "Ce rapport décrit le côté technique de l'« Atelier G1 », le logiciel qui fait d'un robot humanoïde "
        "Unitree G1 EDU un robot d'accueil : il scanne un bâtiment en 3D avec son LiDAR, on y place les salles, "
        "puis le robot y conduit les visiteurs en évitant les obstacles et les personnes. Le rapport présente "
        "les technologies utilisées (ROS 2, Nav2, Gazebo, les services d'Unitree, OpenCV ArUco), la façon dont "
        "chaque partie fonctionne, et les mesures faites sur le vrai robot, avec les schémas et les captures "
        "d'écran du logiciel."
    ),
    "fiche": [
        ["Robot", "Unitree G1 EDU, 29 articulations, sans mains ; LiDAR Livox MID-360 et caméra Intel RealSense "
                  "D435i dans la tête ; ordinateur embarqué Jetson."],
        ["Logiciel", "« Atelier G1 », un seul logiciel avec une interface web : [[commits]] commits Git, "
                     "[[lignes_python_code]] lignes de Python hors tests, [[lignes_js]] lignes de JavaScript, "
                     "[[paquets_ros]] paquets ROS 2, [[commandes]] commandes."],
        ["Technologies", "ROS 2 Humble, CycloneDDS, Nav2, Gazebo Fortress, FastAPI, three.js, Leaflet, Docker, "
                         "OpenCV (ArUco), YOLO, Piper, SDK et services d'Unitree."],
        ["État décrit", "Celui du [[date]] : scan, placement, simulation, navigation, sécurité, démo d'accueil, "
                        "mires ArUco et recalage sont faits. Le mode patrouille n'est pas encore fait "
                        "(section 11.5)."],
        ["Mise à jour du 13/12", "Nouvelle interface, façon logiciel de bureau, aux couleurs de l'équipe "
                                 "Sinan : toutes les captures d'écran sont refaites (section 1.3). Mires et "
                                 "recalage corrigés après les revues, recette des 48 critères réussie "
                                 "(chapitres 10 et 13)."],
        ["Essais sur le robot", "27/10 (scan du bâtiment, premier ordre de marche), 10/11 (seuils de vitesse, "
                                "sécurités), 19/11 (caméra de la tête, suivi d'une mire ArUco), 14/12 (premiers "
                                "trajets autonomes)."],
    ],
    "lecture_titre": "Comment lire ce rapport",
    "lecture": [
        "Chaque chapitre répond à une question : avec quoi (chapitres 2 à 4), puis comment marche chaque "
        "fonction, dans l'ordre où on s'en sert (chapitres 5 à 12), et enfin ce qui est vérifié (chapitre 13).",
        "- Le logiciel utilise-t-il Gazebo ? Oui, pour la simulation et la répétition sans robot : chapitre 7.",
        "- Le scan 3D : chapitre 5. Le placement des points : chapitre 6. Nav2 : chapitre 8.",
        "- Le pont vers le robot et la sécurité : chapitre 9. Les mires ArUco : chapitre 10.",
        "- Dans le texte, `ce style` désigne un nom de fichier, une commande ou un sujet ROS 2.",
    ],
}
