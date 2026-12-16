# Localisation AMCL et Navigation ROS 2 Nav2 – Unitree G1 EDU (ESME)

Démonstration autonome de la navigation du G1 dans une maquette de l’ESME. Les prototypes Python illustrent la localisation par filtre particulaire. La simulation associe Gazebo, Nav2 et RViz2 pour choisir une salle et suivre le trajet.

## Démarrage rapide

Utiliser un poste de simulation déconnecté du robot réel. Depuis la racine du dépôt, ouvrir le dossier avec `cd g1_localization_navigation`, puis choisir un mode. Le lanceur utilise le domaine ROS 92 sur la machine locale. Il décompresse la bibliothèque du pont Gazebo dans un répertoire temporaire.

### Mode 3D (recommandé : murs 3D + 47 noms de salles + trajectoire bleue + G1 qui marche)
```bash
bash start.sh 3d
```
*(Avec départ automatique vers `M06` dès l'ouverture : `bash start.sh 3d M06`)*

### Mode 2D (carte plane annotée + 47 salles + trajectoire bleue)
```bash
bash start.sh 2d
```
*(Avec départ automatique vers `M06` dès l'ouverture : `bash start.sh 2d M06`)*

### Mode 2D + 3D ensemble (deux fenêtres séparées, chacune avec sa propre caméra)
```bash
bash start.sh all
```
*(Avec départ automatique vers `M06` : `bash start.sh all M06`)*

**Comment piloter une fois ouvert :**
- Une petite fenêtre **« Choisir une salle – Rémi (ESME) »** s'affiche en haut à droite : choisissez une des 47 salles (`M06`, `Bureau`, `M02`, `B17`, `Atelier`…), cliquez sur **« Démarrer »** pour lancer le robot et sur **« Arrêter »** pour l'arrêter immédiatement.
- Vous pouvez aussi cliquer sur **« 2D Goal Pose »** dans la barre d'outils de RViz2 pour placer une destination à la souris.
- Fermer la fenêtre RViz2 arrête automatiquement toute la simulation.

---

## Tester les prototypes Python AMCL (sans ROS 2)

```bash
python3 amcl_1d_simple.py
python3 amcl_2d_simple.py
```

---

## Prérequis (si le PC n'a pas encore ROS 2 / Nav2)

1. **Ubuntu 22.04** avec **ROS 2 Humble**, **Nav2**, **RViz2** et **Gazebo Fortress** :
   ```bash
   sudo apt update
   sudo apt install xz-utils ros-humble-robot-state-publisher ros-humble-navigation2 ros-humble-nav2-bringup ros-humble-nav2-simple-commander ros-humble-rviz2 ignition-fortress
   ```
2. **Python 3** avec `numpy` et `matplotlib` (uniquement pour `amcl_1d_simple.py` et `amcl_2d_simple.py`) :
   ```bash
   pip install numpy matplotlib
   ```

---

Le pont fourni dans `sim_files/bridge/` cible Linux x86-64 et ROS 2 Humble. Ses notices figurent dans `sim_files/bridge/licenses/`. La licence du modèle G1 se trouve dans `sim_files/g1/LICENSE`.

## Contenu du dossier

- `amcl_1d_simple.py` : exemple de localisation par filtre particulaire en une dimension.
- `amcl_2d_simple.py` : filtre particulaire 2D `(x, y, theta)` avec marqueurs ArUco et graphique Matplotlib.
- `go_to_room.py` : contient les **47 salles** de la carte (`esme_rooms.png`) et envoie le robot vers la salle choisie via ROS 2 Nav2.
- `esme_r0.pgm`, `esme_r0.yaml` et `esme_rooms.png` : carte 2D du rez-de-chaussée de l'ESME (résolution 5 cm) et plan annoté de toutes les salles.
- `nav2_params.yaml` : réglages essentiels de ROS 2 Nav2 (AMCL, A*, Pure Pursuit, vitesse G1 entre 0,20 et 0,40 m/s, marges 0,30 m / 0,65 m).
- `start.sh` : lance Gazebo + Nav2 officiel ROS 2 + RViz2 + fenêtre de choix de salle en une seule commande (`2d`, `3d` ou `all`).
- `sim_files/` : fichiers 3D du bâtiment, modèle officiel G1, vues RViz2 et fenêtre de choix de salle (`room_menu.py`).

## Bibliothèques, paquets et versions utilisés

| Logiciel / Bibliothèque | Version testée | Fichiers qui l'utilisent |
| :--- | :--- | :--- |
| **Ubuntu** | `22.04.5 LTS` (Jammy) | Tout le projet |
| **Python** | `3.10.12` | `amcl_1d_simple.py`, `amcl_2d_simple.py`, `go_to_room.py`, `sim_files/g1_posture.py`, `sim_files/room_menu.py` |
| **ROS 2** (`rclpy`) | `Humble Hawksbill` | `start.sh`, `go_to_room.py`, `sim_files/g1_posture.py`, `sim_files/room_menu.py` |
| **Nav2** (`ros-humble-navigation2`, `ros-humble-nav2-bringup`) | `1.1.20` | `start.sh`, `nav2_params.yaml`, `esme_r0.pgm`, `esme_r0.yaml` |
| **`ros-humble-nav2-simple-commander`** | `1.1.20` | `go_to_room.py` |
| **RViz2** (`ros-humble-rviz2`) | `Humble` | `start.sh`, `sim_files/rviz_simple.rviz`, `sim_files/rviz_3d.rviz` |
| **`ros-humble-robot-state-publisher`** | `3.0.3` | `start.sh`, `sim_files/g1/g1.urdf` |
| **`ros-humble-tf2-ros`** | `0.25.24` | `start.sh` |
| **Ignition Gazebo Fortress** | `6.18.0` | `start.sh`, `sim_files/school.sdf`, `sim_files/school.stl`, `sim_files/bridge.sh`, `sim_files/gazebo.config` |
| **`numpy`** | `1.26.4` | `amcl_1d_simple.py`, `amcl_2d_simple.py` |
| **`matplotlib`** | `3.8.4` | `amcl_2d_simple.py` |
| **PyGObject / GTK 3** *(inclus dans Ubuntu)* | `3.42.1` / `GTK 3.24.33` | `sim_files/room_menu.py` |
