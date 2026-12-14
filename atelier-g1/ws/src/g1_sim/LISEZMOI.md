# g1_sim : la simulation Gazebo d'un étage

```bash
ros2 launch g1_sim simulation.launch.py lieu:=DOSSIER etage:=ID sans_fenetre:=true|false \
    [monde:=FICHIER.sdf] [jumeau:=true|false] [pietons:=corps|acteurs] [camera_tete:=auto|true|false]
```

Gazebo Fortress sur le monde de l'étage (`<lieu>/mondes/<etage>.sdf`), le robot proxy `g1_proxy` (taille du
G1, LiDAR à 1,245 m) posé à `depart_robot`, le pont `ros_gz_bridge` (`/cmd_vel`, `/odom`, `/tf`, `/clock`,
`/points`), `robot_state_publisher` (base_link → lidar). `jumeau:=true` : répétition du vrai robot avec le
faux G1 (`g1_jumeau`, section 10.4 du plan).

## Les piétons crédibles (vague 4, section 11.3 du plan)

`pietons:=corps` (le défaut) : chaque piéton du monde qui a un corps (`corps: true`, le défaut) devient dans
Gazebo un cylindre solide de `rayon_m` et 1,7 m de haut, que le LiDAR voit et que le robot ne traverse pas.
Le `.sdf` du lieu ne change pas : le monde simulé est écrit au lancement dans un dossier temporaire
(`atelier.monde.sdf.sdf_simulation`). Le nœud `pietons` (`scripts/pietons.py`, logique dans
`atelier.monde.foule`) conduit chaque corps 20 fois par seconde (plugin VelocityControl) sur son horaire
(trajet, pauses, départ, un seul parcours), avec sa réaction au robot :

| `reaction` | Quand le robot est à moins de `distance_reaction_m` bord à bord, devant lui (±60°) |
|---|---|
| `ecart` (défaut) | il ralentit à 0,5 m/s et s'écarte de 0,6 m au plus du côté opposé au robot, dans l'espace libre ; sinon il s'arrête ; si son écart ne laisse pas 0,15 m pour passer (robot arrêté droit devant), il n'avance plus tant que le robot est devant lui (8 s au plus) ; il revient sur son trajet 1 s après que le robot s'est éloigné |
| `arret` | il s'arrête, et repart 1 s après que le robot s'est éloigné |
| `aucune` | il ne voit pas le robot (scènes « pire cas ») |

Les corps ne se cognent pas entre eux (un bit de masque de collision chacun, 15 au plus), mais cognent le
robot, les murs et les objets. Un corps pèse 70 kg (le robot proxy 35 kg) : il pousse le robot plus qu'il
n'est poussé, puis revient sur son trajet. `pietons:=acteurs` : les `<actor>` de la vague 1, traversables,
sans nœud ; un piéton `corps: false` reste toujours un `<actor>`.

| Sujet | Type | Rôle |
|---|---|---|
| `/pietons/etat` | std_msgs/String (JSON, schéma `pietons_etat`), 10 Hz | positions et vitesses vraies (repère map), `etat`, `reaction`, `corps` ; en plus `temps_scene` |
| `/pietons/consigne` | std_msgs/String (JSON, schéma `pietons_consigne`) | vitesse d'un piéton `pilote: externe` (le faux visiteur), valable 0,5 s, 1,5 m/s au plus ; il s'arrête devant un mur |
| `/pietons/reinitialiser` | std_msgs/Empty | ajout : tous les piétons-corps reviennent à `trajet[0]` (service `set_pose` de Gazebo) et la scène repart de zéro (`g1-banc --scene`, avant chaque essai) ; les `<actor>` ne sont pas remis au début |
| `/pietons/corps/<id>/cmd_vel`, `/pietons/corps/<id>/odom` | Twist, Odometry | usage interne (pont `pont_pietons`) |

La position vraie du robot vient de `/odom` (ou `/g1_jumeau/odom` avec `jumeau:=true`). Le facteur temps réel
reste à 1,0 avec 5 piétons-corps (0,95 à 0,98 avec Nav2 et les autres essais de la machine).

## La caméra de la tête et les mires ArUco (vague 7, section 14.5 du plan)

`camera_tete:=auto` (le défaut) : seulement si l'étage a au moins une mire (champ `mire` d'une salle de
`salles.yaml`) ; `true` : toujours ; `false` : jamais. Sans mire, rien ne change (aucun fichier écrit, aucun nœud
de plus) : les autres essais ne paient pas le rendu.

- **La caméra** : un capteur `camera` ajouté au robot proxy dans un modèle écrit au lancement (dossier temporaire
  `g1_sim_tete_*`, effacé à l'arrêt ; `models/g1_proxy/model.sdf` ne change pas, les maillages sont ceux du
  paquet), à la position et avec le champ de `robot.camera_tete` de `lieu.yaml` (`atelier.lieu.mires.camera_tete`
  : défauts x 0,06 m, z 1,20 m, 50° vers le bas, champ horizontal 55°, 640 × 480), 10 Hz, rendu sans fenêtre ; elle
  ne voit pas le corps du robot (masque de visibilité, comme le LiDAR).
- **L'image** : le pont `pont_camera_tete` (`config/pont_camera_tete.yaml`) passe l'image brute sur
  `/g1_sim/camera_tete/image` (sensor_msgs/Image) ; le nœud `camera_tete` (`scripts/camera_tete.py`, Pillow) la
  compresse en JPEG (qualité 80) sur **`/camera_tete/image/compressed`** (`frame_id: camera_tete`, QoS des
  capteurs), le même sujet que sur le robot. Il s'abonne à l'image brute en « fiable » : en « au mieux », un
  morceau UDP perdu perdait toute l'image de 900 ko, et plus rien n'arrivait après la première (12/12).
- **Les mires** : chaque mire de l'étage devient un modèle statique `mire_<numero>` du monde simulé (écrit dans le
  même dossier temporaire, chemins relatifs du monde rendus absolus) : une plaque de 2 mm sans collision (le
  robot marche dessus), de côté `cote_mm` × 8/6 (le carré noir et sa marge blanche d'une cellule), placée par
  `transformation_mire` (au sol, centre à z = 0,001 ; au mur, face imprimée 5 mm devant la pose de la mire), avec
  la texture du vrai marqueur `DICT_4X4_50` (`image_marqueur(numero, 20, 1)`, PNG écrit sans dépendance) et une
  lumière propre (`emissive_map`) pour être vue même sur un mur à l'ombre. Sur la face +z d'une boîte, Gazebo
  pose la texture tournée d'un quart de tour : `pose_plaque` en tient compte (vérifié dans l'image : la mire
  détectée par OpenCV donne la pose du robot à 7 mm et 0,05° près, au sol depuis l'accueil et au mur à 1 m).
  Les mires sont posées même avec `camera_tete:=false`.
- **Retirer une mire** en cours de route (critère 46, mire absente) :
  `ign service -s /world/<etage>/remove --reqtype ignition.msgs.Entity --reptype ignition.msgs.Boolean
  --timeout 3000 --req 'name: "mire_0", type: MODEL'`.
- **Placer le robot** (essais) : `ign service -s /world/<etage>/set_pose --reqtype ignition.msgs.Pose
  --reptype ignition.msgs.Boolean --timeout 3000 --req 'name: "g1_proxy", position: {x: 3.9, y: 10.0, z: 0.0},
  orientation: {w: 1.0}'`.

## Le LiDAR du robot proxy

360 × 16 points (de −7° à +52°), 10 Hz, 0,1 à 40 m. Les rayons sont décalés d'un demi-degré (de −179,5° à
+179,5°) : le gpu_lidar de Fortress assemble quatre caméras, et un rayon pile sur une couture (±45°, ±135°)
rendait une distance fausse de 10 à 90 % (points fantômes au milieu des couloirs).

## Tests

`colcon test --packages-select g1_sim`, ou `python3 -m pytest test` (avec l'environnement ROS) :
`test_fichiers.py` et `test_camera_tete_fichiers.py` sans Gazebo, `test_simulation.py`, `test_pietons.py`,
`test_demo.py` et `test_camera_tete_gazebo.py` (la caméra de la tête dans le couloir : images, mires au sol et au
mur vues cellule par cellule là où on les attend, mire retirée ; 15 s) avec Gazebo sans fenêtre (environ 3 min en
tout). La détection par OpenCV et la pose tirée de la mire : critère 48 (`tests_e2e/critere_48_camera_tete.sh`).
