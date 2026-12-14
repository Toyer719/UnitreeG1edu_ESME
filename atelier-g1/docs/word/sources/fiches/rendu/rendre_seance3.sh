#!/usr/bin/env bash
# Rend les deux fiches de la séance n° 3 en PDF puis en images (vérification de la mise en page).
# À lancer depuis le dossier de travail : ~/robot-g1-donnees/vague7/travail/documents/fiches/rendu/rendre_seance3.sh
# (la copie de ~/robot-g1/docs/word/sources/ sert de sauvegarde : lancée là, elle écrirait dans le dépôt).
# Polices : rendu/fonts.conf (Calibri → Lato, comme pour la séance n° 2) ; profil LibreOffice à part, dans le
# dossier de travail persistant (pas dans /tmp).
set -e
ICI="$(cd "$(dirname "$0")/.." && pwd)"
PROFIL="file://$ICI/rendu/profil_libreoffice"
cd "$ICI"
if [ ! -f images_seance3/fenetre_recalage.png ]; then
  /home/joonho/robot-g1/.venv-projet/bin/python images_seance3.py
fi
PYTHONDONTWRITEBYTECODE=1 /home/joonho/robot-g1-donnees/venv-docx/bin/python generer_fiches_seance3.py
for nom in Seance3_A_faire Seance3_A_remplir; do
  FONTCONFIG_FILE="$ICI/rendu/fonts.conf" soffice -env:UserInstallation="$PROFIL" --headless --convert-to pdf \
    --outdir rendu "$nom.docx" >/dev/null 2>&1
  rm -f rendu/"$nom"-*.png
  pdftoppm -png -r 70 rendu/"$nom".pdf rendu/"$nom"
  echo "$nom : $(pdfinfo rendu/$nom.pdf | grep Pages)"
done
