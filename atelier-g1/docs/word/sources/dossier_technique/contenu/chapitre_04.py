"""Chapitre 4 : Gazebo."""

BLOCS = [
    ("h1", "Gazebo : essayer sans le robot"),
    ("chapeau", "Le robot n'est disponible que quelques heures. Gazebo le remplace le reste du temps : il simule "
                "le bâtiment, le déplacement du robot et son LiDAR, et le reste du logiciel ne voit pas la "
                "différence."),

    ("h2", "Ce que Gazebo simule, et ce qu'il ne simule pas"),
    ("table", {
        "entetes": ["Élément", "Dans Gazebo", "Limite"],
        "largeurs": [3.2, 7.6, 5.8],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["Le bâtiment", "les murs, les meubles et les piétons du lieu dessiné dans l'Atelier, ou la carte "
             "d'un vrai scan « extrudée » en murs de 1,5 m", "pas de portes qui s'ouvrent"],
            ["Le robot", "un « robot proxy » : un volume de la taille du G1, avec son apparence, qui se "
             "déplace à la vitesse demandée", "**la marche sur deux jambes n'est pas simulée**"],
            ["Le LiDAR", "5 760 rayons (360 × 16), 10 fois par seconde", "voir l'encadré plus bas"],
            ["La caméra de la tête", "une caméra à la même place, qui voit les mires ArUco du monde", "image "
             "sans flou ni reflet"],
            ["Le temps", "une horloge simulée (`/clock`), que les nœuds suivent avec `use_sim_time`", "peut "
             "tourner plus lentement que le temps réel"],
        ],
    }),

    ("h2", "Le robot dans Gazebo : trois extraits du modèle"),
    ("p", "Le robot simulé est décrit dans un fichier SDF. Trois blocs font l'essentiel : le déplacement, "
          "l'odométrie et le LiDAR."),
    ("code", "<!-- ws/src/g1_sim/models/g1_proxy/model.sdf -->\n"
             "<!-- Suit /model/g1_proxy/cmd_vel : vx et vy dans le repère du robot,\n"
             "     wz autour de z -->\n"
             "<plugin filename=\"ignition-gazebo-velocity-control-system\"\n"
             "        name=\"ignition::gazebo::systems::VelocityControl\">\n"
             "  <topic>/model/g1_proxy/cmd_vel</topic>\n"
             "</plugin>\n"
             "<!-- Odométrie parfaite dans le plan (x, y, cap) : odom → base_link, 50 Hz -->\n"
             "<plugin filename=\"ignition-gazebo-odometry-publisher-system\"\n"
             "        name=\"ignition::gazebo::systems::OdometryPublisher\">\n"
             "  <odom_frame>odom</odom_frame>\n"
             "  <robot_base_frame>base_link</robot_base_frame>\n"
             "  <odom_publish_frequency>50</odom_publish_frequency>\n"
             "</plugin>"),
    ("code", "<sensor name=\"lidar\" type=\"gpu_lidar\">\n"
             "  <pose>-0.004 0.000 1.245 0 0 0</pose>          <!-- dans la tête, à 1,245 m -->\n"
             "  <update_rate>10</update_rate>\n"
             "  <lidar><scan>\n"
             "    <horizontal><samples>360</samples>\n"
             "      <min_angle>-3.13286601</min_angle>\n"
             "      <max_angle>3.13286601</max_angle></horizontal>\n"
             "    <vertical><samples>16</samples>\n"
             "      <min_angle>-0.12217305</min_angle>            <!-- 7° vers le bas -->\n"
             "      <max_angle>0.90757121</max_angle></vertical>  <!-- 52° vers le haut -->\n"
             "  </scan>\n"
             "  <range><min>0.1</min><max>40.0</max></range>\n"
             "  <!-- Ne voit que ce qui n'a pas le drapeau 0x2 : tout sauf le robot lui-même -->\n"
             "  <visibility_mask>4294967293</visibility_mask></lidar>\n"
             "</sensor>"),
    ("puces", [
        "Le robot proxy **obéit parfaitement** : pas de seuil de vitesse, pas de glissement. Les défauts du "
        "vrai robot sont ajoutés par un autre programme, le « faux G1 », en mode répétition.",
        "Le commentaire du LiDAR garde la trace d'un défaut trouvé en chemin : les rayons qui tombaient pile "
        "sur une couture du capteur simulé donnaient de fausses distances, d'où le décalage d'un demi-degré.",
        "`visibility_mask` : le LiDAR simulé ne voit pas le corps du robot. Sur le vrai robot, il le voit : "
        "c'est notre relais qui retire ces points (chapitre 7).",
    ]),

    ("h3", "Le pont entre Gazebo et ROS 2"),
    ("p", "Gazebo a ses propres sujets. Un programme, `ros_gz_bridge`, fait la correspondance avec ceux de "
          "ROS 2, dans un sens ou dans l'autre."),
    ("code", "# ws/src/g1_sim/config/pont_gz.yaml (extrait)\n"
             "- ros_topic_name: \"/cmd_vel\"                    # Nav2 → le robot simulé\n"
             "  gz_topic_name: \"/model/g1_proxy/cmd_vel\"\n"
             "  ros_type_name: \"geometry_msgs/msg/Twist\"\n"
             "  gz_type_name: \"ignition.msgs.Twist\"\n"
             "  direction: ROS_TO_GZ\n"
             "- ros_topic_name: \"/points\"                     # le LiDAR simulé → Nav2\n"
             "  gz_topic_name: \"/model/g1_proxy/lidar/points\"\n"
             "  ros_type_name: \"sensor_msgs/msg/PointCloud2\"\n"
             "  gz_type_name: \"ignition.msgs.PointCloudPacked\"\n"
             "  direction: GZ_TO_ROS"),

    ("h2", "Trois façons de lancer le logiciel"),
    ("schema", "trois_modes", "Le chemin de la vitesse dans les trois modes", 15.5, 9.5),
    ("puces", [
        "**Simulation** : Nav2 commande directement le robot de Gazebo. Sert à dessiner un lieu et à essayer "
        "les trajets.",
        "**Répétition** : on ajoute le **faux G1**, qui répond aux ordres 7105 comme le vrai, avec ses seuils "
        "et son glissement. Le pont, le guide et Nav2 sont les vrais programmes.",
        "**Robot réel** : les mêmes programmes tournent dans le conteneur du Jetson.",
    ]),
    ("capture", ["gazebo_proche_2.png"],
     "La fenêtre de Gazebo pendant une simulation : le monde « Lycée démo », généré à partir du lieu dessiné "
     "dans l'Atelier", 15.0, 11.0),
    ("code", "g1-atelier                       # usage normal : Simulation › Simuler › Lancer\n"
             "g1-monde simuler --lieu demo --etage rdc    # avec la fenêtre de Gazebo\n"
             "tests_e2e/tout.sh                # les 48 scénarios automatiques, sans fenêtre"),

    ("encadre", "Deux écarts connus entre Gazebo et le vrai robot",
     ["- **Le sens du LiDAR.** Le modèle le fait regarder de 7° sous l'horizontale à 52° au-dessus, comme un "
      "MID-360 posé à l'endroit. Sur le vrai robot il est monté à l'envers : il regarde vers le bas. Le robot "
      "simulé voit donc mal ce qui est bas et près de lui. À corriger dans le modèle. Conséquence : la "
      "règle de la carte vivante qui a besoin de voir le sol (désactivée par défaut) ne peut pas s'essayer "
      "dans Gazebo (section 6.5).",
      "- **Le nuage de points.** En répétition, le faux service de cartographie donne un nuage complet. Sur "
      "le vrai robot, le sujet équivalent n'a que 300 points : la simulation ne pouvait pas révéler le "
      "défaut trouvé le 14/12 (chapitre 7)."],
     "attention"),
]
