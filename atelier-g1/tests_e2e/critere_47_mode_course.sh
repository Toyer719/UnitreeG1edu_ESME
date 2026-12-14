#!/usr/bin/env bash
# Critère 47, le mode course (section 14.9 du plan, vague 7 : agent Mode course), sans fenêtre et sans robot.
#   1. Gazebo --jumeau (faux G1 avec son seuil de marche), le relais simple du critère 17 (repéré) et le pont avec
#      ses défauts : faux G1 en course (802) : /pont/etat reste pret, mode_robot.nom « course » ; /cmd_vel vx 0,3
#      pendant 3 s : 7105 envoyés, la vérité avance de 0,9 ± 0,25 m ; assis en pleine marche : un arrêt ; 3, 1 et
#      0 : pas_en_marche en moins de 2 s, aucun 7105 non nul, robot immobile ; retour en 802 : pret sans
#      mouvement, puis un /cmd_vel neuf le fait marcher ; aucun 7101 (le pont ne change jamais le mode) ;
#   2. navigation.launch.py (moteur factice, pont) : sans réglage, le pont reçoit modes_marche [500, 501, 801, 802]
#      (paramètre lu sur le nœud) ; un lieu avec robot: {course: false} : [500, 501, 801], et 802 → pas_en_marche
#      avec « mode course » ; g1-guide navigation --course oui l'emporte sur le lieu ; --course peut-etre refusé ;
#   3. l'Atelier : GET et PUT …/reglages-robot lisent et écrivent robot.course ; répétition (POST
#      /api/simulation/demarrer), faux G1 en course : /ws/etat montre « course » ; « Y aller » b204 en course :
#      arrivé à moins de 0,3 m ; pilotage : en 802, la danse 604 (zone libre confirmée) et exemple_kpop refusées
#      (409, MESSAGE_DANSE_EN_COURSE), aucun 7101 ; le joystick marche ; en 501, la danse part (7101 550604) ;
#      jamais de 7101 vers un mode de marche ; /pont/etat conforme ; aucun processus restant.
# Outils : tests_e2e/outils_course_e2e.py.
source "$(dirname "$0")/commun.sh"
OUTILS_PONT="$E2E/outils_pont_e2e.py"
OUTILS_COURSE="$E2E/outils_course_e2e.py"
OUTILS18="$E2E/critere_18_outils.py"
exiger_commande g1-monde g1-guide g1-atelier g1-slam g1-pilotage
exiger_paquet_ros g1_sim g1_nav g1_bridge g1_jumeau g1_pilotage unitree_api unitree_hg
g1-monde simuler --help 2>/dev/null | grep -q -- --jumeau || en_attente "g1-monde simuler n'a pas l'option --jumeau"
PONT_YAML="$(ros2 pkg prefix g1_bridge)/share/g1_bridge/config/pont.yaml"
grep -q "modes_marche: \[500, 501, 801, 802\]" "$PONT_YAML" \
  || en_attente "le pont compilé refuse encore la course par défaut (vague 7 : recompilez g1_bridge)"
LANCEMENT="$(ros2 pkg prefix g1_nav)/share/g1_nav/launch/navigation.launch.py"
grep -q "course" "$LANCEMENT" || en_attente "navigation.launch.py compilé n'a pas encore l'argument course:= (recompilez g1_nav)"
python3 -c "import g1_jumeau.robot" 2>/dev/null || en_attente "le faux G1 n'est pas étendu (g1_jumeau.robot)"

PORT_PILOTAGE=$("$PY" -c "import socket; s = socket.socket(); s.bind(('127.0.0.1', 0)); print(s.getsockname()[1])")
export G1_PILOTAGE_URL="http://127.0.0.1:$PORT_PILOTAGE"
export G1_PILOTAGE_JETON="jeton-e2e-$$-$RANDOM"
export ATELIER_CHOREGRAPHIES="$TRAVAIL/choregraphies"
mkdir -p "$ATELIER_CHOREGRAPHIES/musique"
cp "$RACINE/choregraphies/exemple_kpop.choregraphie.yaml" "$ATELIER_CHOREGRAPHIES/"
unset G1_COURSE

copier_demo essai
generer essai

dire "1. Gazebo --jumeau, relais simple et pont avec ses défauts"
lancer_fond simulation g1-monde simuler --lieu essai --etage rdc --sans-fenetre --jumeau
GROUPE_SIMULATION=$DERNIER
"$PY" "$OUTILS" attendre-sujets /g1_jumeau/odom /g1_jumeau/etat /clock --delai 60 \
  || echoue "la simulation --jumeau ne publie pas /g1_jumeau/odom et /g1_jumeau/etat"
lancer_fond relais "$PY" "$OUTILS_PONT" relais-simple --lieu essai --etage rdc
GROUPE_RELAIS=$DERNIER
lancer_fond pont ros2 run g1_bridge pont --ros-args --params-file "$PONT_YAML"
GROUPE_PONT=$DERNIER
"$PY" "$OUTILS" attendre-sujets /pont/etat /reperage/etat --delai 30 || echoue "le pont ou le relais ne publient pas"
sleep 2
"$PY" "$OUTILS_COURSE" pont-course || echoue "le pont en course : une vérification a échoué"
arreter_groupe "$GROUPE_PONT"

dire "2. navigation.launch.py donne au pont les modes du lieu (course:=auto), g1-guide navigation --course"
modes_du_pont() {
  local sortie
  for _ in $(seq 1 30); do
    sortie=$(ros2 param get --no-daemon /pont_g1 modes_marche 2>&1)
    echo "$sortie" | grep -q "values are" && { echo "$sortie"; return 0; }
    sleep 1
  done
  echo "$sortie"
  return 1
}
lancer_fond navigation ros2 launch g1_nav navigation.launch.py lieu:=essai etage:=rdc simu:=true moteur:=factice \
  localisation:=externe pont:=true personnes:=false
GROUPE_NAV=$DERNIER
valeur=$(modes_du_pont) || echoue "pas de paramètre modes_marche sur /pont_g1 : $valeur"
dire "   lieu sans réglage : /pont_g1 modes_marche → $valeur"
echo "$valeur" | grep -q "\[500, 501, 801, 802\]" || echoue "sans réglage, le pont devrait accepter la course : $valeur"
grep -q "marche normale et en mode course (réglage du lieu)" "$TRAVAIL/journaux/navigation.log" \
  || echoue "le lancement ne dit pas que la course est acceptée : $(grep 'g1_nav :' "$TRAVAIL/journaux/navigation.log" | tail -n 3)"
"$PY" "$OUTILS_COURSE" lancement --modes 500,501,801,802 || echoue "pont lancé sans réglage : la course n'est pas acceptée"
arreter_groupe "$GROUPE_NAV"
"$PY" - "$ATELIER_LIEUX/essai" <<'FIN' || echoue "impossible d'écrire robot.course: false dans la copie"
import sys
from atelier.lieu.recalage import ecrire_reglages
ecrire_reglages(sys.argv[1], robot={"course": False})
FIN
lancer_fond navigation_sans_course ros2 launch g1_nav navigation.launch.py lieu:=essai etage:=rdc simu:=true \
  moteur:=factice localisation:=externe pont:=true personnes:=false
GROUPE_NAV=$DERNIER
valeur=$(modes_du_pont) || echoue "pas de paramètre modes_marche sur /pont_g1 : $valeur"
dire "   lieu avec robot: {course: false} : /pont_g1 modes_marche → $valeur"
echo "$valeur" | grep -q "\[500, 501, 801\]" || echoue "robot.course faux : le pont devrait refuser la course : $valeur"
"$PY" "$OUTILS_COURSE" lancement --modes 500,501,801 || echoue "lieu qui refuse la course : 802 n'est pas refusé"
arreter_groupe "$GROUPE_NAV"
sortie=$(g1-guide navigation --lieu essai --etage rdc --simu --course peut-etre 2>&1)
code=$?
[ $code -eq 2 ] && echo "$sortie" | grep -q "oui (marche et course), non" \
  || echoue "g1-guide navigation --course peut-etre aurait dû être refusé (code $code) : $sortie"
dire "   g1-guide navigation --course peut-etre : refusé (code 2)"
lancer_fond navigation_course_oui g1-guide navigation --lieu essai --etage rdc --simu --moteur unitree \
  --localisation externe --pont oui --sans-personnes --course oui
GROUPE_NAV=$DERNIER
valeur=$(modes_du_pont) || echoue "pas de paramètre modes_marche sur /pont_g1 : $valeur"
dire "   lieu qui refuse la course, g1-guide navigation --course oui : /pont_g1 modes_marche → $valeur"
echo "$valeur" | grep -q "\[500, 501, 801, 802\]" || echoue "--course oui devrait l'emporter sur le lieu : $valeur"
grep -q "course:=true" "$TRAVAIL/journaux/navigation_course_oui.log" \
  || echoue "le lancement ne dit pas d'où vient le choix (course:=true)"
arreter_groupe "$GROUPE_NAV"
arreter_groupe "$GROUPE_RELAIS"
arreter_groupe "$GROUPE_SIMULATION"
sleep 3

dire "3. l'Atelier : réglages du robot, répétition en course, « Y aller », pilotage"
serveur
cd "$RACINE" || exit 1
"$PY" "$OUTILS_COURSE" repetition --api "$API" --lieu essai --choregraphies "$ATELIER_CHOREGRAPHIES" 2>&1 \
  | tee "$TRAVAIL/journaux/critere_47.log"
code=${PIPESTATUS[0]}
http POST /api/pilotage/arreter > /dev/null
http POST /api/simulation/arreter > /dev/null || echoue "POST /api/simulation/arreter refusé"
serveur_pid=$(pgrep -f "uvicorn atelier.serveur.main:app .*--port $PORT" | tr '\n' ' ')
sleep 3
"$PY" "$OUTILS18" restes --lieux "$ATELIER_LIEUX" --sauf $serveur_pid || echoue "des processus restent après « Arrêter »"
case $code in
  0) reussi "course acceptée par défaut (pont, faux G1, 0,9 m en 3 s), 0/1/3 refusés, réglage du lieu et --course, réglages par l'API, « Y aller » et /ws/etat en course, danses refusées en course et jouées en marche normale" ;;
  77) en_attente "$(grep 'EN ATTENTE' "$TRAVAIL/journaux/critere_47.log" | tail -n 1)" ;;
  *) echoue "$(grep -E 'ÉCHEC|Error|Traceback' "$TRAVAIL/journaux/critere_47.log" | tail -n 1 | cut -c1-500)" ;;
esac
