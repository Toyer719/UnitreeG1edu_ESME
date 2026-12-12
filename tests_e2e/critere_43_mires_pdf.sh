#!/usr/bin/env bash
# Critère 43, les mires ArUco des points et leur PDF (section 14.9 du plan) : agent ArUco. Sans robot, sans fenêtre,
# sur des copies du demo (outils : tests_e2e/outils_mires_e2e.py pdf) :
#   - mires ajoutées par l'API à b204, cdi et l'accueil (PUT …/salles?synchroniser=true, numéros de prochain_numero :
#     0, 1, 2 ; jamais 13 à 18) : g1-lieu valider sans erreur ; refus en 422, en français : une mire n° 14
#     (« réservée »), deux mires n° 1 (« même mire »), une mire murale liée à 0,4 m (« 0,6 m au moins ») ; une mire au
#     sol sous la table t1 du monde : erreur de g1-lieu valider ; le demo sans mire relu puis réécrit : salles.yaml
#     identique octet pour octet ;
#   - GET …/mires.pdf : application/pdf, 3 pages A4 (210 × 297 mm à 0,5 mm près) dans l'ordre (accueil d'abord) ;
#     GET …/mires/b204.pdf : 1 page ; 404 pour un point sans mire ;
#   - chaque page rendue par pdftoppm -r 300 : exactement un marqueur DICT_4X4_50 détecté par OpenCV, du bon numéro,
#     son côté mesuré à cote_mm à 0,5 mm près (150 mm, et 100 mm pour b204) ; le trait de 100 mm mesure 100 mm à
#     0,5 mm près ; pdftotext y trouve le nom du point, « n° N », « au sol » ou « au mur » (et la hauteur en cm),
#     « 100 % » ;
#   - g1-mire imprimer --lieu L --sortie F.pdf : le même PDF ; --salle cdi : une page ; sans --lieu : la mire
#     « origine » d'avant (marqueurs 13 à 18) ;
#   - le cdi en arrêt lié à 0 m : salles.yaml a la pose d'arrivée (à 0,8 m de la mire, tournée vers elle, nœud
#     synchronisé), GET …/mires donne poses.arret au centre de la mire et aveugle_m 0,8 ;
#   - en plus, les tests des mires (atelier/tests/test_mires_pdf.py, test_mires_routes.py).
# En attente (77) si une pièce manque : poppler-utils (pdftoppm, pdftotext, pdfinfo), OpenCV avec ArUco.
source "$(dirname "$0")/commun.sh"
exiger_commande g1-atelier g1-lieu g1-mire
for c in pdftoppm pdftotext pdfinfo; do
  command -v "$c" > /dev/null || en_attente "$c (poppler-utils) n'est pas installé"
done
"$PY" -c "import cv2; cv2.aruco.ArucoDetector" 2> /dev/null || en_attente "OpenCV avec ArUco manque dans .venv-projet"

# 1. les tests des mires (PDF, routes, commande en ligne)
cd "$RACINE" || exit 1
SORTIE=$(PYTHONDONTWRITEBYTECODE=1 "$PY" -m pytest -q -rs -p no:cacheprovider atelier/tests/test_mires_pdf.py \
  atelier/tests/test_mires_routes.py 2>&1)
CODE=$?
echo "$SORTIE" | tail -n 4
[ $CODE -eq 0 ] || echoue "les tests des mires échouent (atelier/tests/test_mires_pdf.py, test_mires_routes.py)"
echo "$SORTIE" | grep -E "^SKIPPED" | grep -qiE "poppler|opencv|cv2" \
  && echoue "des tests des mires ont été sautés faute de poppler-utils ou d'OpenCV"
dire "tests des mires : $(echo "$SORTIE" | grep -oE '[0-9]+ passed' | tail -n 1)"

# 2. trois copies du demo : demo (les mires), demo_table (la table t1), demo_brut (sans mire)
copier_demo demo
copier_demo demo_table
copier_demo demo_brut

# 3. l'Atelier (sans pont ROS 2 : rien de ROS dans ce critère), puis le parcours par l'API et les PDF
export ATELIER_ROS=0
serveur
dire "Atelier sur $API"
"$PY" "$E2E/outils_mires_e2e.py" pdf --api "$API" --lieux "$ATELIER_LIEUX"
CODE=$?
[ $CODE -eq 77 ] && en_attente "mires et PDF : une pièce manque (voir ci-dessus)"
[ $CODE -eq 0 ] || echoue "les mires ou leur PDF ne sont pas conformes (voir ci-dessus)"

reussi "mires par l'API (0, 1, 2), refus en français, PDF A4 à la taille réelle (marqueurs et trait mesurés), g1-mire imprimer, arrêt lié à 0 m"
