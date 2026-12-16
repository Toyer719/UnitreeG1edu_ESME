#!/usr/bin/env bash
# Dossier technique : une simulation (lieu « demo ») avec la fenêtre de Gazebo et RViz, et leurs captures.
# Tout est isolé : domaine ROS 170, partition Gazebo rapport_v2, Atelier d'essai du port 8170, copies des lieux.
D=$HOME/robot-g1-donnees/dossier_technique
V=$HOME/robot-g1-donnees/rapport_technique/v2
PY=$HOME/robot-g1/.venv-projet/bin/python
source $V/scripts/env.sh >/dev/null 2>&1
export DISPLAY=:0 QT_QPA_PLATFORM=xcb; unset WAYLAND_DISPLAY EGL_PLATFORM
API=http://127.0.0.1:8170
MODE=${1:-rviz}            # rviz : RViz seul (sans fenêtre de Gazebo) ; gazebo : la fenêtre de Gazebo seule
FENETRE=false; [ "$MODE" = gazebo ] && FENETRE=true
dire() { echo "[$(date +%H:%M:%S)] $*"; }
capturer() {   # capturer MOTIF_DU_TITRE NOM
  local id
  id=$($PY $D/rviz/fenetre.py "$1")
  if [ -z "$id" ]; then dire "fenêtre « $1 » introuvable"; return 1; fi
  xwd -silent -id "$id" -display :0 -out $D/travail/$2.xwd && $PY $D/rviz/xwd_vers_png.py $D/travail/$2.xwd $D/captures/$2.png
}
lancer_atelier normal a | tail -n 1
dire "simulation : $(curl -s -m 120 -X POST $API/api/simulation/demarrer -H 'Content-Type: application/json' -d "{\"lieu\": \"demo\", \"etage\": \"rdc\", \"fenetre\": $FENETRE, \"navigation\": true, \"mode\": \"simu\"}" | cut -c1-160)"
# attendre le guide
for i in $(seq 1 90); do
  e=$(curl -s -m 5 $API/api/simulation/etat)
  echo "$e" | grep -q -E '"guide_ecoute": *(true|[1-9])' && break
  sleep 2
done
dire "état : $(echo "$e" | grep -o '"ros".*' | cut -c1-160)"
sleep 20
echo 0 > $D/travail/rviz.pid
if [ "$MODE" = rviz ]; then
  ( source $HOME/robot-g1/setup/env.sh >/dev/null 2>&1; export ROS_DOMAIN_ID=170 ROS_LOCALHOST_ONLY=0 LIBGL_ALWAYS_SOFTWARE=1
    setsid rviz2 -d $D/rviz/${CONFIG:-navigation}.rviz --ros-args -p use_sim_time:=true > $D/travail/rviz.log 2>&1 & echo $! > $D/travail/rviz.pid )
  sleep 10
else
  sleep 12
  # caméra de la fenêtre de Gazebo : vue d'ensemble du bâtiment, depuis le sud-est
  ign service -s /gui/move_to/pose --reqtype ignition.msgs.GUICamera --reptype ignition.msgs.Boolean --timeout 3000 \
    --req 'pose: {position: {x: 27.0, y: -4.0, z: 13.0}, orientation: {x: -0.2747, y: 0.1264, z: 0.8660, w: 0.3983}}' 2>&1 | head -n 2
fi
for i in 1 2 3 4 5 6; do
  r=$(curl -s -m 20 -X POST $API/api/guide/aller -H 'Content-Type: application/json' -d '{"cible": "b204"}')
  dire "aller b204 : $(echo "$r" | cut -c1-140)"
  echo "$r" | grep -q -i -E "detail|erreur|refus" || break
  sleep 8
done
sleep 14
if [ "$MODE" = rviz ]; then capturer "\.rviz" ${NOM:-rviz_navigation}_1; else capturer "^Gazebo" ${NOM:-gazebo_fenetre}_1; fi
sleep 12
if [ "$MODE" = rviz ]; then capturer "\.rviz" ${NOM:-rviz_navigation}_2; else capturer "^Gazebo" ${NOM:-gazebo_fenetre}_2; fi
dire "arrêt : $(curl -s -m 90 -X POST $API/api/simulation/arreter | cut -c1-80)"
P=$(cat $D/travail/rviz.pid); [ "$P" != 0 ] && { kill -INT -$P 2>/dev/null; sleep 2; kill -9 -$P 2>/dev/null; }
sleep 4
arreter_atelier | tail -n 1
