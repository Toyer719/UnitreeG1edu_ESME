"""Le mode course dans le contrat et ses copies (vague 7, section 14.6 du plan) : agent Mode course, sans ROS.

Le pont (g1_bridge), le lancement de la navigation (g1_nav) et l'outil de mesure tournent sans atelier dans le
conteneur : leurs copies des modes restent celles d'atelier.lieu.pilotage ; config/pont.yaml accepte la course par
défaut ; les messages disent quoi faire ; aucun logiciel ne change le mode du robot.
"""
import ast

import yaml

from atelier import RACINE
from atelier.lieu import pilotage as D
from atelier.lieu import recalage as R

SOURCES = RACINE / "ws" / "src"


def constante(chemin, nom):
    """Valeur d'une constante écrite au premier niveau d'un fichier Python (sans l'importer)."""
    arbre = ast.parse(chemin.read_text(encoding="utf-8"))
    valeurs = {}
    for noeud in arbre.body:
        if isinstance(noeud, ast.Assign) and len(noeud.targets) == 1 and isinstance(noeud.targets[0], ast.Name):
            try:
                valeurs[noeud.targets[0].id] = ast.literal_eval(noeud.value)
            except ValueError:
                if isinstance(noeud.value, ast.BinOp) and isinstance(noeud.value.op, ast.Add):
                    valeurs[noeud.targets[0].id] = valeurs[noeud.value.left.id] + valeurs[noeud.value.right.id]
    return valeurs[nom]


def test_modes_du_contrat():
    assert D.MODES_NAVIGATION_DEFAUT == (500, 501, 801, 802) == tuple(R.modes_navigation())
    assert D.MODES_MARCHE == (500, 501, 801) and D.MODES_COURSE == (802,)
    assert R.modes_navigation(course=False) == [500, 501, 801]
    assert not {0, 1, 3} & set(D.MODES_NAVIGATION_DEFAUT)


def test_copies_dans_le_pont_le_lancement_et_la_mesure():
    logique = SOURCES / "g1_bridge" / "g1_bridge" / "logique.py"
    assert constante(logique, "MODES_NAVIGATION_DEFAUT") == D.MODES_NAVIGATION_DEFAUT
    assert set(constante(logique, "MODES_JAMAIS_EN_MARCHE")) == {0, 1, 3}
    lancement = SOURCES / "g1_nav" / "launch" / "navigation.launch.py"
    assert constante(lancement, "MODES_MARCHE_NORMALE") == D.MODES_MARCHE
    assert (constante(lancement, "MODE_COURSE"),) == D.MODES_COURSE
    mesure = SOURCES / "g1_bridge" / "g1_bridge" / "mesure.py"
    assert constante(mesure, "MODES_MARCHE") == D.MODES_MARCHE
    assert constante(mesure, "MODES_COURSE") == D.MODES_COURSE
    jumeau = SOURCES / "g1_jumeau" / "g1_jumeau" / "robot.py"
    assert constante(jumeau, "MODES_COURSE") == D.MODES_COURSE


def test_pont_yaml_accepte_la_course_par_defaut():
    pont = yaml.safe_load((SOURCES / "g1_bridge" / "config" / "pont.yaml").read_text(encoding="utf-8"))
    assert pont["pont_g1"]["ros__parameters"]["modes_marche"] == list(D.MODES_NAVIGATION_DEFAUT)


def test_messages_de_la_course():
    refus = D.message_pas_en_marche(802)
    # un lieu qui refuse la course : les deux façons d'en sortir (contrat de la vague 5 gardé)
    assert "mode course" in refus and "passez en marche normale à la télécommande" in refus
    assert "ce lieu refuse" in refus and "Réglages du robot" in refus and "prochain lancement" in refus
    assert D.MESSAGE_DANSE_EN_COURSE.endswith("Passez en marche normale à la télécommande, puis recommencez.")
    assert D.refus_danse_en_course(802) == D.MESSAGE_DANSE_EN_COURSE
    assert all(D.refus_danse_en_course(m) is None for m in (None, 0, 1, 3, 500, 501, 801, 550604, "802", True))
    assert "802" not in D.MESSAGE_DANSE_EN_COURSE                      # pas de jargon à l'écran


def test_aucun_changement_de_mode_par_logiciel():
    """C4 : 7101 vers la marche ou la course reste interdit au pilotage (seules les postures du contrat)."""
    for fsm in (501, 801, 802):
        assert D.refus_commande("sport", 7101, {"data": fsm}) is not None
    assert 802 not in D.POSTURES and 501 not in D.POSTURES
