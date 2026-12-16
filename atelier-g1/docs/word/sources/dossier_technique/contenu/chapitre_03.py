"""Chapitre 3 : le réseau."""

BLOCS = [
    ("h1", "Le réseau : comment le PC et le robot se parlent"),
    ("chapeau", "Les messages de ROS 2 voyagent sur le réseau. Ce chapitre dit par où ils passent, à quel débit, "
                "pourquoi le câble Ethernet est encore obligatoire, et ce que veulent dire les messages d'erreur "
                "du réseau."),

    ("h2", "Le plan du réseau"),
    ("schema", "reseau", "Le réseau interne du robot (câble) et le Wi-Fi", 16.6, 7.5),
    ("table", {
        "legende": "Les adresses et les ports",
        "entetes": ["Machine", "Adresse", "Ce qui y répond"],
        "largeurs": [3.6, 4.2, 8.8],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["PC du projet", "192.168.123.99 (câble)", "l'Atelier, sur le port 8000 ; il ne répond qu'au PC "
             "lui-même (127.0.0.1), sauf la borne visiteur"],
            ["Jetson", "192.168.123.164", "ssh (port 22) pour installer et lancer le conteneur ; le pilotage à "
             "la main (port 8010, avec un jeton secret)"],
            ["PC1 d'Unitree", "192.168.123.161", "les services du robot : marche, SLAM, voix"],
            ["LiDAR MID-360", "192.168.123.120", "le capteur, lu par le PC1"],
        ],
    }),

    ("h2", "DDS : le transport de ROS 2"),
    ("p", "ROS 2 ne transporte pas lui-même les messages : il les confie à **DDS**, ici la version "
          "**CycloneDDS**. Trois réglages suffisent à comprendre son comportement."),
    ("puces", [
        "**Le domaine** (`ROS_DOMAIN_ID`) : un numéro. Deux programmes ne se voient que s'ils ont le même. Le "
        "robot est sur le domaine 0 ; nos tests automatiques en prennent un autre pour ne jamais lui parler.",
        "**La découverte** : en arrivant, chaque programme s'annonce à tous par un message « multicast ». "
        "Personne ne tient de liste : c'est pratique, mais cela demande un réseau qui laisse passer ces "
        "messages.",
        "**L'interface** : la prise réseau à utiliser. Le PC en a deux, le câble du robot et le Wi-Fi : on "
        "attache DDS au câble.",
    ]),
    ("code", "# setup/robot.sh : à charger dans chaque terminal qui parle au robot\n"
             "IFACE_ROBOT=eno2\n"
             "nmcli connection add type ethernet ifname \"$IFACE_ROBOT\" con-name robot-g1 \\\n"
             "    ipv4.method manual ipv4.addresses 192.168.123.99/24 ipv4.never-default yes\n"
             "export ROS_DOMAIN_ID=0\n"
             "export CYCLONEDDS_URI=\"<CycloneDDS><Domain><General><Interfaces>\n"
             "  <NetworkInterface name=\\\"$IFACE_ROBOT\\\" priority=\\\"default\\\"\n"
             "                    multicast=\\\"default\\\"/>\n"
             "</Interfaces></General></Domain></CycloneDDS>\""),
    ("p", "`ipv4.never-default yes` laisse Internet sur le Wi-Fi : le câble ne sert qu'au robot."),

    ("h2", "Le débit : ce qui pèse lourd"),
    ("figure", "debits.png",
     "Débit des principaux sujets (taille d'un message × cadence, mesurés le 14/12). L'échelle est "
     "logarithmique : chaque graduation vaut dix fois la précédente", 15.5),
    ("p", "Le nuage brut du LiDAR pèse **4,5 Mo par seconde** : 20 352 points de 22 octets, dix fois par "
          "seconde. Tout le reste réuni pèse cent fois moins. C'est pour cela que :"),
    ("puces", [
        "le scan d'un bâtiment, qui enregistre les nuages sur le PC, ne passe que par le câble ;",
        "la navigation tourne **dans le robot** (sur le Jetson) : le nuage n'a pas à traverser le réseau, et le "
        "PC n'échange que de petits messages (un but, des états) ;",
        "notre relais allège le nuage avant de le donner à Nav2 : 228 ko par seconde au lieu de 4,5 Mo.",
    ]),

    ("h2", "Câble ou Wi-Fi ?"),
    ("table", {
        "legende": "Ce qui passe par le câble et par le Wi-Fi (état du 14/12)",
        "entetes": ["Fonction", "Câble", "Wi-Fi"],
        "largeurs": [5.2, 4.6, 6.8],
        "taille": 9,
        "premiere_col_gras": True,
        "lignes": [
            ["« Y aller », repérage", "oui, validé le 14/12", "prévu (option `--wifi`), jamais essayé"],
            ["« Vérifier le robot », scan", "oui", "non : le PC doit voir le PC1, qui n'est que sur le câble"],
            ["Pilotage à la main", "oui", "prévu : c'est une liaison web (port 8010), pas DDS"],
            ["Recalage sur une mire", "oui (calcul sur le PC)", "dépendrait de la qualité du Wi-Fi"],
        ],
    }),
    ("p", "Le 14/12, on a vérifié que le Jetson a bien une carte Wi-Fi, branchée sur le même réseau que le PC "
          "(trois réponses sur trois, en 10 à 57 ms). Pour naviguer sans câble, il reste à dire à DDS d'utiliser "
          "le Wi-Fi **sans multicast**, en lui donnant l'adresse de l'autre machine :"),
    ("code", "<!-- docker/reseau.py écrit ce fichier quand on lance : -->\n"
             "<!--   g1-jetson demarrer ... --wifi wlan0 --pair <adresse Wi-Fi du PC> -->\n"
             "<CycloneDDS><Domain Id=\"any\">\n"
             "  <General><Interfaces>\n"
             "    <NetworkInterface name=\"eth0\"  priority=\"default\" multicast=\"default\"/>\n"
             "    <NetworkInterface name=\"wlan0\" priority=\"default\" multicast=\"false\"/>\n"
             "  </Interfaces></General>\n"
             "  <Discovery>\n"
             "    <ParticipantIndex>auto</ParticipantIndex>\n"
             "    <MaxAutoParticipantIndex>100</MaxAutoParticipantIndex>\n"
             "    <Peers><Peer address=\"192.168.0.106\"/></Peers>\n"
             "  </Discovery>\n"
             "</Domain></CycloneDDS>"),
    ("encadre", "Deux limites du Wi-Fi à connaître",
     ["- Par le Wi-Fi, le PC ne voit que **notre conteneur**, pas le robot lui-même : le PC1 n'est relié qu'au "
      "câble.",
      "- Le bouton ARRÊT de l'Atelier passerait par le Wi-Fi. S'il coupe pendant un trajet, la navigation "
      "continue dans le robot : la télécommande devient le seul arrêt sûr. À essayer d'abord au portique."],
     "attention"),

    ("h2", "Lire les messages d'erreur du réseau"),
    ("table", {
        "entetes": ["Message", "Ce qu'il veut dire", "Que faire"],
        "largeurs": [5.6, 6.2, 4.8],
        "taille": 8.5,
        "lignes": [
            ["`ddsi_udp_conn_write to udp/192.168.123.99 failed with retcode -1`, chaque seconde",
             "DDS essaie d'écrire sur une prise réseau qui n'existe plus : câble débranché ou robot éteint "
             "pendant qu'un programme tournait encore", "rien de grave : fermer le programme (Ctrl+C)"],
            ["`robot.sh` : « Câble non détecté »", "aucun signal sur le port Ethernet du PC",
             "rebrancher le câble des deux côtés"],
            ["`selected interface \"lo\" is not multicast-capable`", "un test tourne en local seulement "
             "(`ROS_LOCALHOST_ONLY=1`)", "rien : c'est voulu"],
            ["L'heure du Jetson a 50 s d'écart avec le PC", "les horloges du robot et du PC ne sont pas "
             "synchronisées ; le Jetson et le PC1 sont d'accord entre eux", "ne pas y toucher : le logiciel "
             "date ses messages avec une seule horloge"],
        ],
    }),
    ("encadre", "Une règle de sécurité liée au réseau",
     ["Pendant que le robot est branché, **aucune simulation ne tourne sur le PC** : elle publierait sur le même "
      "domaine 0 des positions et des vitesses que le vrai robot pourrait prendre pour les siennes."],
     "attention"),
]
