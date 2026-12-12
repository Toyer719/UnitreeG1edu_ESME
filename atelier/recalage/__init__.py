"""Recalage du robot sur les mires ArUco des points (vague 7, section 14.4 du plan) : agent Recalage.

Squelette livré par l'agent Contrats ; l'agent Recalage écrit ce paquet (le nœud ROS 2 « recalage », sa logique sans
ROS testée à fausse horloge). Les formats, réglages et messages sont dans atelier.lieu.recalage ; la géométrie
(poses liées, repère de la mire, caméra de la tête) dans atelier.lieu.mires.

Contrat :
  python -m atelier.recalage --lieu L [--etage E] [-- --ros-args …]   (commande g1-recalage ; Python du projet,
      .venv-projet, avec ROS 2 chargé : OpenCV ArUco ; sur le PC, comme g1-visiteurs) : le nœud « recalage ».
      Paramètres ROS : lieu, etage (défaut : celui du point principal), sujet_image (/camera_tete/image/compressed),
      sujet_odom (vide : /state_estimator/odom_pelvis s'il est publié, sinon /odom), suivre_pont (vrai ; faux en
      simulation : pas de pont, /cmd_vel va à Gazebo), automatique (défaut : recalage.automatique du lieu).
      Il écoute SUJETS_RECALAGE (atelier.lieu.recalage) ; il publie /recalage/etat (schéma etat_recalage, 2 Hz et à
      chaque changement), /reperage/demander (correction du repérage, si le relais tourne) et /cmd_vel (les petits
      pas, seulement pendant un recalage). Ctrl+C ou SIGTERM : vitesse nulle (trois fois), puis il s'arrête.
"""

MESSAGE_PAS_ENCORE_FAIT = "Pas encore fait : {quoi} (vague 7, agent Recalage, section 14.4 du plan)."
