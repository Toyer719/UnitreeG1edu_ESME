#!/usr/bin/env bash
# Critère 48, caméra de la tête (section 14.9 du plan, vague 7) : agent Caméra de la tête. Sans robot ni fenêtre :
#   1. conteneur, à blanc (g1-jetson demarrer --local --dry-run) avec une fausse RealSense (G1_SYSFS_VIDEO) :
#      --device <nœud couleur>:/dev/g1_camera_tete, --group-add et G1_CAMERA_TETE ; avec la See3CAM en plus : les
#      deux ; sans RealSense : ni --device de la tête ni échec ; G1_CAMERA_TETE=0 : rien ; g1-jetson verifier
#      --dry-run cherche la RealSense ;
#   2. le conteneur amd64 (g1-jetson demarrer --local --veille, source d'essai G1_CAMERA_TETE_SOURCE=mire) : depuis
#      l'hôte, /camera_tete/image/compressed à 8 Hz au moins, JPEG 640 × 480, /camera_tete/etat conforme
#      (etat_camera, ouverte) ; g1-jetson etat la montre ; GET /api/camera/image?source=tete rend un JPEG ;
#      « Vérifier le robot » en répétition : camera_tete ok, puis attention avec un conseil quand l'image cesse
#      (conteneur arrêté) ;
#   3. Gazebo sur une copie du demo avec une mire au sol à 0,8 m devant l'accueil et une mire murale à 0,40 m de
#      haut (g1-monde simuler --sans-fenetre --jumeau) : /camera_tete/image/compressed à 5 Hz au moins, 640 × 480 ;
#      depuis l'accueil, la mire au sol est détectée par OpenCV (bon numéro) et la pose du robot qu'on en tire
#      (pose_robot_depuis_mire, réglages par défaut) est à 0,05 m et 2° de la vérité ; le robot posé face au mur à
#      1 m : la mire murale de même ; sans mire dans le lieu : pas de caméra ;
#   4. aucun processus ni conteneur restant.
# L'image du conteneur doit avoir la capture de la tête (vague 7) : sinon « en attente » (77), sauf avec
# E2E_IMAGE_JETSON=<image locale d'essai> (G1_JETSON_IMAGE). Jamais de ssh (faux ssh et scp qui notent tout appel).
source "$(dirname "$0")/commun.sh"
OUTILS48="$E2E/outils_camera_tete_e2e.py"
export G1_JETSON_NOM="g1-jetson-e2e48-$ROS_DOMAIN_ID"
exiger_commande g1-jetson g1-monde g1-atelier
exiger_paquet_ros g1_sim g1_jumeau
grep -q "camera_tete" "$(ros2 pkg prefix g1_sim)/share/g1_sim/launch/simulation.launch.py" 2>/dev/null \
  || en_attente "le paquet g1_sim compilé n'a pas encore la caméra de la tête (colcon build, ou E2E_OVERLAY)"
"$PY" -c "import cv2; cv2.aruco" 2> /dev/null || en_attente "OpenCV ArUco absent de .venv-projet"

# Jamais de ssh ni de scp : de faux programmes en tête du PATH notent tout appel
mkdir -p "$TRAVAIL/faux_bin"
for p in ssh scp; do
  printf '#!/bin/sh\necho "%s $*" >> "%s"\nexit 255\n' "$p" "$TRAVAIL/appels_ssh.txt" > "$TRAVAIL/faux_bin/$p"
  chmod +x "$TRAVAIL/faux_bin/$p"
done
export PATH="$TRAVAIL/faux_bin:$PATH"

nettoyer_conteneurs() {
  local restes
  restes=$(docker ps -aq --filter "name=^g1-jetson-e2e48-$ROS_DOMAIN_ID" 2>/dev/null)
  [ -n "$restes" ] && docker rm -f $restes > /dev/null 2>&1
}
trap 'code=$?; nettoyer_conteneurs; (exit $code); nettoyer' EXIT

copier_demo essai
"$PY" "$OUTILS48" lieu --dossier "$ATELIER_LIEUX/essai" || echoue "mires de la copie du demo"

# --- 1. Le conteneur, à blanc ----------------------------------------------------------------
dire "1. conteneur à blanc : fausse RealSense, See3CAM, sans RealSense, G1_CAMERA_TETE=0"
"$PY" "$OUTILS48" conteneur-a-blanc || echoue "g1-jetson demarrer à blanc (caméra de la tête)"

# --- 2. Le conteneur amd64, source d'essai (mire) --------------------------------------------
dire "2. conteneur amd64 (veille, G1_CAMERA_TETE_SOURCE=mire), vu de l'hôte et de l'Atelier"
command -v docker > /dev/null && docker info > /dev/null 2>&1 || en_attente "Docker inutilisable"
IMAGE_ESSAI="${E2E_IMAGE_JETSON:-g1-jetson:amd64}"
"$PY" "$OUTILS48" image-a-jour --image "$IMAGE_ESSAI"
code=$?
[ $code -eq 77 ] && en_attente "l'image $IMAGE_ESSAI n'a pas encore la caméra de la tête (g1-jetson construire --arch amd64)"
[ $code -eq 0 ] || echoue "image $IMAGE_ESSAI illisible"
[ -n "$E2E_IMAGE_JETSON" ] && export G1_JETSON_IMAGE="$E2E_IMAGE_JETSON"
nettoyer_conteneurs
G1_CAMERA=0 G1_CAMERA_TETE_SOURCE=mire g1-jetson demarrer --local --veille > "$TRAVAIL/journaux/demarrer.log" 2>&1 \
  || echoue "g1-jetson demarrer --local --veille a échoué ($(tail -n 3 "$TRAVAIL/journaux/demarrer.log" | tr '\n' ' '))"
grep -q "caméra de la tête image de test" "$TRAVAIL/journaux/demarrer.log" \
  || echoue "la ligne de démarrage ne dit pas « caméra de la tête image de test » ($(grep 'g1-jetson : domaine' "$TRAVAIL/journaux/demarrer.log"))"
dire "   $(grep 'g1-jetson : domaine' "$TRAVAIL/journaux/demarrer.log" | cut -c1-220)…"
"$PY" "$OUTILS48" images --etat --frequence-min 8 --delai 40 || echoue "images du conteneur (docker logs $G1_JETSON_NOM)"
"$PY" "$OUTILS48" presence || echoue "g1-jetson etat --local"
serveur
"$PY" "$OUTILS48" atelier --api "$API" || echoue "GET /api/camera/image?source=tete"
"$PY" "$OUTILS48" diagnostic --api "$API" --attendu ok || echoue "« Vérifier le robot » : camera_tete ok"
g1-jetson arreter --local > "$TRAVAIL/journaux/arreter.log" 2>&1 || echoue "g1-jetson arreter --local"
"$PY" "$OUTILS48" diagnostic --api "$API" --attendu attention --delai 20 \
  || echoue "« Vérifier le robot » : camera_tete en attention quand l'image cesse"
[ -z "$(docker ps -aq --filter "name=^g1-jetson-e2e48-$ROS_DOMAIN_ID")" ] || echoue "un conteneur g1-jetson-e2e48 reste"
unset G1_JETSON_IMAGE

# --- 3. Gazebo : la caméra de la tête et les mires ---------------------------------------------
dire "3. Gazebo --jumeau sur la copie avec deux mires : images, mire au sol depuis l'accueil, mire murale à 1 m"
lancer_fond simulation g1-monde simuler --lieu essai --etage rdc --sans-fenetre --jumeau
SIMULATION=$DERNIER
"$PY" "$OUTILS" attendre-sujets /g1_jumeau/odom /camera_tete/image/compressed --delai 90 \
  || echoue "Gazebo --jumeau ne publie pas /g1_jumeau/odom et /camera_tete/image/compressed"
grep -q "caméra de la tête : oui" "$TRAVAIL/journaux/simulation.log" || echoue "g1_sim ne lance pas la caméra de la tête"
"$PY" "$OUTILS48" images --frequence-min 5 --delai 30 || echoue "images de la caméra de Gazebo"
"$PY" "$OUTILS48" mire --lieu "$ATELIER_LIEUX/essai" --numero 0 || echoue "mire au sol depuis l'accueil"
"$PY" "$OUTILS48" mire --lieu "$ATELIER_LIEUX/essai" --numero 1 --placer 3.925,10.0,0.0 \
  || echoue "mire murale, le robot face au mur à 1 m"
arreter_groupe "$SIMULATION"

dire "   sans mire dans le lieu : pas de caméra de la tête"
copier_demo sans_mire
lancer_fond simulation_sans_mire g1-monde simuler --lieu sans_mire --etage rdc --sans-fenetre --jumeau
SANS_MIRE=$DERNIER
"$PY" "$OUTILS" attendre-sujets /g1_jumeau/odom --delai 90 || echoue "Gazebo sans mire ne publie pas /g1_jumeau/odom"
grep -q "caméra de la tête : non" "$TRAVAIL/journaux/simulation_sans_mire.log" \
  || echoue "g1_sim ne dit pas « caméra de la tête : non » sans mire"
"$PY" "$OUTILS48" sans-camera --delai 8 || echoue "une caméra de la tête tourne sans mire"
arreter_groupe "$SANS_MIRE"

# --- 4. Tout s'arrête --------------------------------------------------------------------------
for p in "${GROUPES[@]}"; do arreter_groupe "$p"; done
sleep 1
"$PY" "$OUTILS48" restes --travail "$TRAVAIL" --domaine "$ROS_DOMAIN_ID" || echoue "des processus ou conteneurs restent"
[ ! -s "$TRAVAIL/appels_ssh.txt" ] || echoue "ssh ou scp a été appelé : $(cat "$TRAVAIL/appels_ssh.txt")"
reussi "conteneur à blanc et sur la mire (8 Hz, Atelier, diagnostic), Gazebo (mires au sol et au mur détectées, pose à 5 cm et 2°), sans mire : pas de caméra"
