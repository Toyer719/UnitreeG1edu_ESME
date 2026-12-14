#!/usr/bin/env bash
# Critère 45, le recalage en simulation Gazebo, montage de la répétition (section 14.9 du plan, agent Recalage).
# Copie du demo avec des mires (b204 au sol, libre, 0,8 m devant ; cdi au sol, liée à 0 m ; accueil au sol, libre),
# guide: {delai_avant_retour_s: 5} ; POST /api/simulation/demarrer {mode: repetition} (Gazebo --jumeau avec la caméra de
# la tête, faux slam_operate, navigation, et le nœud recalage lancé par l'Atelier) ; vérité /g1_jumeau/odom :
#   - repérage, puis /faux_slam/decalage {x: 0.30, y: -0.20, theta: 0.087} : TF map → base_link faux de 0,36 m ;
#   - « Y aller » b204 : observation → correction (/reperage/demander près de la vérité) → placement → fini en moins
#     de 90 s ; TF à 0,1 m et 3° de la vérité ; le robot à 0,1 m et 5° de b204 ; précision cohérente ; le retour
#     automatique part après fini ; au retour à l'accueil, un recalage fini (déclencheur retour) ;
#   - « Y aller » cdi (arrêt sur la mire) : fini, le robot à 0,1 m du centre de la mire, tourné comme sa flèche,
#     aveugle_m au moins 0,7 ;
#   - « Recaler maintenant » (accueil) : fini ;
#   - la mire de b204 écrite avec une orientation fausse de 29,3° dans salles.yaml (la feuille de Gazebo ne bouge pas) :
#     « Y aller » b204 : refuse (ecart_enorme), aucune correction du repérage demandée, le robot reste repéré, le
#     retour automatique part quand même et le robot rentre à l'accueil (corrections après revue) ;
#   - /recalage/etat conforme tout du long ; dans Firefox, le petit état de la barre d'état dit « Recalé » ; aucun
#     processus restant.
# La caméra de la tête de Gazebo est celle de l'agent Caméra de la tête : sans elle, « en attente » (77), sauf avec
# E2E_CAMERA_TETE=fabriquee (une caméra fabriquée par projection depuis la vérité, pour essayer la chaîne).
source "$(dirname "$0")/commun.sh"
exiger_commande g1-monde g1-guide g1-atelier g1-slam g1-recalage
exiger_paquet_ros g1_sim g1_nav g1_bridge g1_jumeau unitree_api
python3 -c "import g1_jumeau.robot" 2>/dev/null || en_attente "le faux G1 n'a pas ses services (g1_jumeau.robot)"
"$PY" -c "import cv2; cv2.aruco.ArucoDetector" 2>/dev/null || en_attente "OpenCV ArUco absent de .venv-projet"
OUTILS_RECALAGE="$E2E/outils_recalage_e2e.py"
OUTILS18="$E2E/critere_18_outils.py"

copier_demo essai
sans_pieton_nord essai
"$PY" "$OUTILS_RECALAGE" preparer --lieu essai || echoue "mires de la copie"
generer essai
serveur

cd "$RACINE" || exit 1
"$PY" "$OUTILS_RECALAGE" critere-45 --api "$API" --lieu essai --journaux "$TRAVAIL/journaux" 2>&1 \
  | tee "$TRAVAIL/journaux/critere_45.log"
code=${PIPESTATUS[0]}
http POST /api/simulation/arreter > /dev/null || echoue "POST /api/simulation/arreter refusé"
serveur_pid=$(pgrep -f "uvicorn atelier.serveur.main:app .*--port $PORT" | tr '\n' ' ')
sleep 3
"$PY" "$OUTILS18" restes --lieux "$ATELIER_LIEUX" --sauf $serveur_pid || echoue "des processus restent après « Arrêter »"
case $code in
  0) reussi "recalage en répétition : repérage décalé de 0,36 m corrigé, b204 à moins de 0,1 m, cdi sur la mire, retour recalé, « Recaler maintenant » ; mire faussée de 29° : refusé, le robot reste repéré et la visite continue" ;;
  77) en_attente "$(grep 'EN ATTENTE' "$TRAVAIL/journaux/critere_45.log" | tail -n 1)" ;;
  *) echoue "$(grep -E 'ÉCHEC|Error|Traceback' "$TRAVAIL/journaux/critere_45.log" | tail -n 1 | cut -c1-500)" ;;
esac
