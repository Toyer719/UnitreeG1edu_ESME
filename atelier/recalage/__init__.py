"""Recalage du robot sur les mires ArUco des points (vague 7, section 14.4 du plan) : agent Recalage.

En arrivant à un point qui a une mire (fin de « Y aller », retour à l'accueil) ou sur « Recaler maintenant », le
robot regarde la mire avec la caméra de sa tête : il en tire sa position sur la carte, corrige le repérage si
l'écart est réel (relance du repérage d'Unitree par le relais, /reperage/demander), puis se place à petits pas sur
la pose du point (ou sur la mire elle-même, la fin à l'aveugle avec l'odométrie). Tout doute l'arrête et rien ne
repart seul (règle 12.15).

  logique.py   la machine à états, sans ROS (testée à fausse horloge, atelier/tests/test_recalage_logique.py)
  vision.py    OpenCV ArUco : la mire dans l'image (solvePnP IPPE), et des vues fabriquées par projection
  noeud.py     le nœud ROS 2 « recalage » : les sujets de SUJETS_RECALAGE (atelier.lieu.recalage)

Contrat :
  python -m atelier.recalage --lieu L [--etage E] [-- --ros-args …]   (commande g1-recalage ; Python du projet,
      .venv-projet, avec ROS 2 chargé : OpenCV ArUco ; sur le PC, comme g1-visiteurs) : le nœud « recalage ».
      Paramètres ROS : lieu, etage (défaut : celui du point principal), sujet_image (/camera_tete/image/compressed),
      sujet_odom (vide : /state_estimator/odom_pelvis s'il est publié, sinon /odom), suivre_pont (vrai ; faux en
      simulation : pas de pont, /cmd_vel va à Gazebo), automatique (défaut : recalage.automatique du lieu), modele
      (robot ou simulation : vitesses atteintes et glissement des petits pas).
      Il écoute SUJETS_RECALAGE (atelier.lieu.recalage) ; il publie /recalage/etat (schéma etat_recalage, 2 Hz et à
      chaque changement), /reperage/demander (correction du repérage, si le relais tourne) et /cmd_vel (les petits
      pas, seulement pendant un recalage). Ctrl+C ou SIGTERM : vitesse nulle (trois fois) si un recalage faisait
      bouger le robot, puis il s'arrête.
  L'Atelier le lance avec la navigation (atelier/serveur/routes/recalage.py, demarrer_avec_navigation) quand
  l'étage a au moins une mire.
"""

MESSAGE_PAS_ENCORE_FAIT = "Pas encore fait : {quoi} (vague 7, agent Recalage, section 14.4 du plan)."
