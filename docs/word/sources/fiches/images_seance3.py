#!/usr/bin/env python3
"""
Images des fiches Word de la séance robot n° 3 : morceaux des captures de la NOUVELLE interface (vague 7,
1600 × 900, thème clair) et une feuille de mire du lieu « Séance robot ». Aucune capture de l'ancienne interface.

    ~/robot-g1/.venv-projet/bin/python images_seance3.py        (Pillow ; le venv des documents ne l'a pas)

Lit (hors du dépôt, lecture seule) :
    ~/robot-g1-donnees/vague7/captures/22_arret_lie.png                       panneau « Mire ArUco » d'un point
    ~/robot-g1-donnees/rapport_technique/captures/v2_25_reglages_robot.png    fenêtre « Réglages du robot »
    ~/robot-g1-donnees/rapport_technique/captures/v2_31_recalage_fini_fenetre.png   fenêtre « Recalage sur les mires »
    ~/robot-g1-donnees/vague7/travail/documents/mires_essai.pdf               les 3 mires de la séance (g1-mire imprimer,
                                                                              sur une copie du lieu « seance »)
Écrit, à côté de ce fichier : images_seance3/*.png
"""
import subprocess
from pathlib import Path

from PIL import Image, ImageOps

ICI = Path(__file__).resolve().parent
SORTIE = ICI / "images_seance3"
DONNEES = Path.home() / "robot-g1-donnees"
CAPTURES_V7 = DONNEES / "vague7" / "captures"
CAPTURES_RAPPORT = DONNEES / "rapport_technique" / "captures"
MIRES_PDF = DONNEES / "vague7" / "travail" / "documents" / "mires_essai.pdf"
GRIS = (166, 166, 166)


def cadre(image, epaisseur=2):
    return ImageOps.expand(image.convert("RGB"), border=epaisseur, fill=GRIS)


def morceau(source, boite):
    return cadre(Image.open(source).convert("RGB").crop(boite))


def cote_a_cote(gauche, droite, espace=40):
    """Deux images de même hauteur (la plus petite est agrandie), posées côte à côte sur fond blanc."""
    hauteur = max(gauche.height, droite.height)
    images = []
    for image in (gauche, droite):
        if image.height != hauteur:
            largeur = round(image.width * hauteur / image.height)
            image = image.resize((largeur, hauteur), Image.LANCZOS)
        images.append(image)
    total = Image.new("RGB", (images[0].width + espace + images[1].width, hauteur), "white")
    total.paste(images[0], (0, 0))
    total.paste(images[1], (images[0].width + espace, 0))
    return total


def main():
    SORTIE.mkdir(parents=True, exist_ok=True)
    # 1) le panneau « Mire ArUco » d'un point (colonne de droite de l'espace de travail)
    panneau = morceau(CAPTURES_V7 / "22_arret_lie.png", (1282, 138, 1600, 876))
    # 2) la feuille de la mire n° 1 du lieu « Séance robot » (page 2 du PDF des mires)
    subprocess.run(["pdftoppm", "-png", "-r", "90", "-f", "2", "-l", "2", "-singlefile", str(MIRES_PDF),
                    str(SORTIE / "_feuille")], check=True)
    feuille = cadre(Image.open(SORTIE / "_feuille.png"))
    (SORTIE / "_feuille.png").unlink()
    cote_a_cote(panneau, feuille).save(SORTIE / "mire_panneau_et_feuille.png")
    # 3) la fenêtre « Réglages du robot »
    morceau(CAPTURES_RAPPORT / "v2_25_reglages_robot.png", (1068, 50, 1592, 798)).save(SORTIE / "reglages_robot.png")
    # 4) la fenêtre « Recalage sur les mires », après un recalage réussi
    morceau(CAPTURES_RAPPORT / "v2_31_recalage_fini_fenetre.png", (70, 244, 516, 616)).save(
        SORTIE / "fenetre_recalage.png")
    for fichier in sorted(SORTIE.glob("*.png")):
        print("écrit :", fichier, Image.open(fichier).size)


if __name__ == "__main__":
    main()
