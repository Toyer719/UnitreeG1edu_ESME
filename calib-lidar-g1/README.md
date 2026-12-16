# LiDAR du G1 EDU · Essai statique du 14 décembre 2026

Pendant 120 s en équilibre debout, le tangage a varié de **0,49° crête à crête**. Sur `/scan`, 12 intervalles entre trames ont dépassé 150 ms, avec un maximum de 301 ms. Le nuage du Mid-360 n’a franchi ce seuil à aucun moment.

| Représentation | Écart-type médian | Directions en anomalie par trame |
|---|---:|---:|
| `/scan` natif | 295 mm | 129,25 sur 360 (35,90 %) |
| Coupe horizontale, 90 secteurs | 123 mm | 21,93 sur 90 (24,37 %) |
| Coupe horizontale, 136 secteurs | 161 mm | 36,32 sur 136 (26,71 %) |

Le [rapport technique](rapport_calibration_lidar.md) décrit le calcul, les [deux figures](figures/) et les limites de la comparaison. Les [mesures agrégées](mesures.csv) permettent de réutiliser les résultats sans transférer les enregistrements bruts.

## Enregistrer en lecture seule

Les deux scripts s’abonnent aux flux ROS 2 déjà actifs et écrivent sur le disque local. Ils n’envoient aucune commande au robot. Utiliser ROS 2 Humble, `rosbag2_py`, SQLite3, PyYAML et les messages Unitree adaptés au G1. Vérifier le domaine ROS et l’interface réseau avant de lancer une acquisition.

### Mesure courte

Depuis ce dossier, copier le script hors du dépôt. Exécuter uniquement la commande correspondant à la mesure souhaitée.

```bash
mkdir -p "$HOME/g1_paper_bags"
cp -n record_calib.py "$HOME/g1_paper_bags/"
cd "$HOME/g1_paper_bags"
python3 record_calib.py 0.80m
```

- **LiDAR, 30 s.** Le script détecte le nuage Mid-360, son IMU, `/scan`, `/points`, `/lowstate`, les autres flux de balayage dont le nom contient `scan` et les deux flux TF. Il exclut les images et compresse le fichier à la fin avec `zstd`. Prévoir de la place pour le fichier temporaire.
- **ArUco, 20 s.** Utiliser `python3 record_calib.py aruco_0.50m --cam`. Seuls `/camera_tete/image/compressed`, `/tf` et `/tf_static` sont admis. À haut débit, le script espace les images conservées pour viser 20 Mo et affiche le nombre d’images écartées.

Le script charge Humble, puis les messages de `.g1_ros2_humble` si ce dossier existe. Il utilise par défaut Cyclone DDS et privilégie `enp130s0` si cette interface est active. Sur un autre poste, charger les messages Unitree et préciser la configuration DDS si nécessaire. Chaque prise crée un dossier horodaté à côté du script. Vérifier les compteurs de `ros2 bag info`, y compris après un arrêt par Ctrl+C. Refaire la prise si le flux à mesurer est absent ou vide.

### Reproduire la session de 120 s

`record_static.py` est le script du 14 décembre. Il attend les 42 topics de [la sélection](config/selected_topics.json) et les profils de qualité de service de [la session](config/publishers.json). Depuis ce dossier, dans un terminal où Humble et les messages `unitree_hg` et `unitree_go` sont chargés, prévoir plus de 10 Gio libres et un répertoire neuf.

```bash
mkdir -p "$HOME/g1_paper_bags"
export D="$(mktemp -d "$HOME/g1_paper_bags/static_XXXXXXXX")"
cp config/{selected_topics,publishers}.json "$D/"
python3 record_static.py && ros2 bag info "$D/bag_static_120s"
```

## Prochaine séance

Après les congés, placer une cible plane à 0,80, 1,00, 2,00 et 3,00 m, distances vérifiées au mètre ruban depuis un repère documenté. Ces essais permettront d’estimer le biais absolu. La session du 14 décembre mesure la répétabilité.
