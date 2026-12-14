#!/usr/bin/env python3
"""
Fiches Word de la séance robot n° 3 (Atelier G1, vague 7 : 13/12/2026 ; les mires, le recalage, le mode course ;
section 14 du plan). Dernière séance avant la démo du 18/12/2026.

    ~/robot-g1/.venv-projet/bin/python images_seance3.py              (une fois : les morceaux de captures)
    ~/robot-g1-donnees/venv-docx/bin/python generer_fiches_seance3.py

Écrit, dans le dossier de ce fichier :
    Seance3_A_faire.docx        « Ce qu'il faut faire » : le déroulé pas à pas, commandes exactes
    Seance3_A_remplir.docx      « Feuille de résultats à remplir »
    schemas_seance3/*.dot, *.png    les schémas (Graphviz, 200 dpi, police DejaVu Sans)

La mise en page (classe Fiche, encadrés, blocs de commandes, tableaux à remplir) est celle de la séance n° 2 :
generer_fiches.py, dans le même dossier, importé tel quel. Le contenu de la séance n° 3 est dans
seance3_commun.py (schémas, avancement du projet), seance3_a_faire.py et seance3_a_remplir.py.

Sources (lecture seule) : ~/robot-g1/docs/tutoriel-seance-3.md et docs/releves/seance-3.md ; commandes vérifiées
dans bin/, ws/src, docker/ et atelier/, et essayées contre le faux G1 (mesures en course, recalage sur une copie
du lieu « seance »).
"""
from seance3_a_faire import fiche_a_faire
from seance3_a_remplir import fiche_a_remplir
from seance3_commun import ICI, fabriquer_schemas, images


def main():
    schemas = fabriquer_schemas()
    a = fiche_a_faire(schemas, images())
    a.enregistrer(ICI / "Seance3_A_faire.docx")
    b = fiche_a_remplir()
    b.enregistrer(ICI / "Seance3_A_remplir.docx")
    print("écrit :", ICI / "Seance3_A_faire.docx")
    print("écrit :", ICI / "Seance3_A_remplir.docx")


if __name__ == "__main__":
    main()
