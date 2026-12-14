#!/usr/bin/env bash
# Critère 46, la sécurité du recalage (section 14.9 du plan, agent Recalage). Même montage que le 45 (répétition par
# l'Atelier, mires, caméra de la tête), plus l'infirmerie tournée vers le bloc du milieu, à 0,5 m de son mur, avec une
# mire murale ; une visite à chaque cas ; témoins : la vérité /g1_jumeau/odom, les ordres 7105 au faux G1 et le
# compteur des vitesses du nœud recalage (publiées sur /cmd_vel_smoothed, l'entrée de la surveillance des obstacles) :
#   - ARRÊT (POST /api/arret {mode: repetition}) pendant le placement : annule en moins de 1 s, robot arrêté ;
#     « Débloquer » : aucun mouvement pendant 15 s (vérité à moins de 5 cm, aucun 7105 non nul), aucun nouveau
#     recalage ;
#   - « Bloquer », faux G1 assis puis remis en marche, pilotage qui prend la main : chaque fois annule avec le bon
#     problème, et 15 s sans mouvement après la levée ;
#   - un « Y aller » pendant un recalage : annule (guide), plus aucune vitesse du recalage, le trajet arrive ;
#   - « Annuler » pendant le placement d'une visite (corrections après revue) : annule (demande), la phrase dit que
#     la visite continue, et le retour automatique à l'accueil part quand même (ce n'est pas un ARRÊT) ;
#   - quelqu'un tout près du robot (corrections après revue) : le robot recule de 0,3 m, une colonne est posée dans
#     Gazebo à 0,46 m de lui (dans le cercle d'arrêt de la surveillance des obstacles, hors de l'image de la caméra
#     de la tête), « Recaler maintenant » : le nœud publie ses petits pas, aucun 7105 non nul n'arrive au faux G1,
#     le robot ne bouge pas, echec (obstacle), la visite continue ; colonne retirée : le robot se recale ;
#   - mire absente (retirée du monde) : echec (mire_absente), aucun 7105 non nul après l'arrivée ; écart énorme
#     (/faux_slam/decalage de 1,2 m) : refuse (ecart_enorme), aucune /reperage/demander, aucun 7105 non nul ;
#   - la mire murale d'un point libre à 0,5 m du mur : le pas qui amènerait sous 0,45 m est refusé (echec,
#     trop_pres) ; jamais d'erreur 500 ; aucun processus restant.
# Sans la caméra de la tête de Gazebo : « en attente » (77), sauf avec E2E_CAMERA_TETE=fabriquee.
source "$(dirname "$0")/commun.sh"
exiger_commande g1-monde g1-guide g1-atelier g1-slam g1-recalage
exiger_paquet_ros g1_sim g1_nav g1_bridge g1_jumeau unitree_api
python3 -c "import g1_jumeau.robot" 2>/dev/null || en_attente "le faux G1 n'a pas ses services (g1_jumeau.robot)"
"$PY" -c "import cv2; cv2.aruco.ArucoDetector" 2>/dev/null || en_attente "OpenCV ArUco absent de .venv-projet"
OUTILS_RECALAGE="$E2E/outils_recalage_e2e.py"
OUTILS18="$E2E/critere_18_outils.py"

copier_demo essai
sans_pieton_nord essai
"$PY" "$OUTILS_RECALAGE" preparer --lieu essai --murale || echoue "mires de la copie"
generer essai
serveur

cd "$RACINE" || exit 1
"$PY" "$OUTILS_RECALAGE" critere-46 --api "$API" --lieu essai --journaux "$TRAVAIL/journaux" 2>&1 \
  | tee "$TRAVAIL/journaux/critere_46.log"
code=${PIPESTATUS[0]}
http POST /api/simulation/arreter > /dev/null || echoue "POST /api/simulation/arreter refusé"
serveur_pid=$(pgrep -f "uvicorn atelier.serveur.main:app .*--port $PORT" | tr '\n' ' ')
sleep 3
"$PY" "$OUTILS18" restes --lieux "$ATELIER_LIEUX" --sauf $serveur_pid || echoue "des processus restent après « Arrêter »"
case $code in
  0) reussi "sécurité du recalage : ARRÊT, Bloquer, faux G1 assis, pilotage, Y aller : annule et rien ne repart ; « Annuler » : la visite continue ; quelqu'un tout près : aucun petit pas ; mire absente, écart énorme : rien ne bouge ; jamais sous 0,45 m d'une mire murale" ;;
  77) en_attente "$(grep 'EN ATTENTE' "$TRAVAIL/journaux/critere_46.log" | tail -n 1)" ;;
  *) echoue "$(grep -E 'ÉCHEC|Error|Traceback' "$TRAVAIL/journaux/critere_46.log" | tail -n 1 | cut -c1-500)" ;;
esac
