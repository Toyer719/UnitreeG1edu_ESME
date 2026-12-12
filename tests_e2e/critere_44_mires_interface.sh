#!/usr/bin/env bash
# Critère 44, les mires ArUco dans l'interface (section 14.9 du plan) : agent ArUco. Sans robot, sans fenêtre :
# Firefox sans fenêtre avec WebGL, par la coque, sur une copie du demo (outils : tests_e2e/outils_mires_e2e.py) :
#   - Réel (répétition) › Placer, b204 choisie, « Ajouter une mire » : numéro 0, mire au sol à 0,8 m devant le point
#     (window.carte3d.etat().mires à 1 cm près), ✓ : salles.yaml la contient ;
#   - commande salles.mire : la mire glissée en 3D vers (21,0 ; 14,5) et tournée de 90° (versEcran), ✓ : salles.yaml
#     à 0,05 m et 2° près ; en Plan 2D, son marqueur est à ces coordonnées (lat = y, lng = x, 0,05 m) ; déplacée en 2D,
#     retrouvée en 3D (versEcran de sa nouvelle pose à 3 pixels près) ;
#   - « Le robot s'arrête par rapport à la mire », distance 0 : la pose du point devient la pose d'arrivée calculée
#     (1 cm), le trait mire–point et le fantôme de l'arrêt sont dessinés ; montage mur et distance 0,4 : refusé dans le
#     panneau ; 0,6 : accepté et enregistré ;
#   - salles.imprimer-mires et « Imprimer sa mire » ouvrent le PDF (window.open espionné ; l'URL répond 200
#     application/pdf) ; l'arbre montre « Mire n° 0 » ;
#   - en Simulation, les mêmes commandes ; la barre d'état et le ruban tiennent à 1366 px ; window.erreursAtelier vide ;
#     sans WebGL, le Plan 2D suffit pour poser et déplacer une mire ;
#   - en plus, les tests de l'interface des mires (atelier/tests/test_mires_js.py, test_mires_navigateur.py).
# Captures : CRITERE44_CAPTURES=dossier (facultatif).
# WebGL : Firefox sans fenêtre n'en a qu'avec un affichage X (DISPLAY, ex. :1 de la session graphique) ; commun.sh
# retire DISPLAY (Gazebo et RViz sans fenêtre) : on le rend à Firefox seul, qui n'ouvre toujours aucune fenêtre.
AFFICHAGE_X="${DISPLAY:-}"
source "$(dirname "$0")/commun.sh"
[ -n "$AFFICHAGE_X" ] || en_attente "WebGL indisponible : Firefox sans fenêtre a besoin d'un affichage X (DISPLAY, ex. DISPLAY=:1)"
export DISPLAY="$AFFICHAGE_X"
exiger_commande g1-atelier
command -v geckodriver > /dev/null && command -v firefox > /dev/null \
  || en_attente "Firefox sans fenêtre (firefox et geckodriver) n'est pas installé"

# 1. les tests de l'interface des mires (fonctions comparées à Python, la coque dans Firefox)
cd "$RACINE" || exit 1
SORTIE=$(PYTHONDONTWRITEBYTECODE=1 "$PY" -m pytest -q -rs -p no:cacheprovider atelier/tests/test_mires_js.py \
  atelier/tests/test_mires_navigateur.py 2>&1)
CODE=$?
echo "$SORTIE" | tail -n 4
[ $CODE -eq 0 ] || echoue "les tests de l'interface des mires échouent (atelier/tests/test_mires_js.py, test_mires_navigateur.py)"
echo "$SORTIE" | grep -E "^SKIPPED" | grep -qiE "firefox|geckodriver|webgl" \
  && echoue "des tests de l'interface des mires ont été sautés faute de Firefox sans fenêtre ou de WebGL"
dire "tests de l'interface des mires : $(echo "$SORTIE" | grep -oE '[0-9]+ passed' | tail -n 1)"

# 2. la copie du demo et son nuage de test (pour la vue 3D en Réel)
copier_demo demo
"$PY" "$E2E/outils_carte3d_e2e.py" nuage --lieu "$ATELIER_LIEUX/demo" || echoue "nuage de test non écrit"

# 3. l'Atelier (sans pont ROS 2), puis le parcours par la coque
export ATELIER_ROS=0
serveur
dire "Atelier sur $API"
ARGS_CAPTURES=()
[ -n "$CRITERE44_CAPTURES" ] && mkdir -p "$CRITERE44_CAPTURES" && ARGS_CAPTURES=(--captures "$CRITERE44_CAPTURES")
"$PY" "$E2E/outils_mires_e2e.py" parcours --api "$API" --lieu "$ATELIER_LIEUX/demo" "${ARGS_CAPTURES[@]}"
CODE=$?
[ $CODE -eq 77 ] && en_attente "parcours des mires par la coque : une pièce manque (voir ci-dessus)"
[ $CODE -eq 0 ] || echoue "le parcours des mires par la coque a échoué (voir ci-dessus)"

# 4. sans WebGL
"$PY" "$E2E/outils_mires_e2e.py" sans-webgl --api "$API" --lieu "$ATELIER_LIEUX/demo" "${ARGS_CAPTURES[@]}"
CODE=$?
[ $CODE -eq 77 ] && en_attente "sans WebGL : une pièce manque (voir ci-dessus)"
[ $CODE -eq 0 ] || echoue "sans WebGL, le Plan 2D ne suffit pas pour placer une mire (voir ci-dessus)"

reussi "mire ajoutée, glissée et tournée en 3D et en 2D, arrêt lié, mur refusé sous 0,6 m, PDF ouverts, arbre, Simulation, 1366 px, sans WebGL"
