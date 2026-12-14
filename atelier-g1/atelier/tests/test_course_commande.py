"""g1-guide navigation --course oui|non|auto (vague 7, section 14.6 du plan) : agent Mode course.

bin/g1-guide retire --course des arguments (g1_nav.commande ne le connaît pas) et le transmet à navigation.launch.py
par la variable G1_COURSE (le défaut de course:=). Rien n'est lancé ici : une valeur fausse est refusée avant tout, et
l'aide le montre. Le lancement réel est vérifié par le critère 47 (paramètre modes_marche lu sur le nœud du pont).
"""
import os
import subprocess

import pytest

import atelier

G1_GUIDE = atelier.RACINE / "bin" / "g1-guide"


def lancer(*arguments, env=None):
    return subprocess.run([str(G1_GUIDE), *arguments], capture_output=True, text=True, timeout=60,
                          env=dict(os.environ, **(env or {})))


@pytest.mark.parametrize("valeur", ["peut-etre", "802", "OUI"])
def test_valeur_inconnue_refusee_en_francais(valeur):
    r = lancer("navigation", "--lieu", "demo", "--etage", "rdc", "--simu", "--course", valeur)
    assert r.returncode == 2
    assert f"--course {valeur} inconnu" in r.stderr and "oui (marche et course), non" in r.stderr
    assert "Traceback" not in r.stderr


def test_course_sans_valeur():
    r = lancer("navigation", "--lieu", "demo", "--course")
    assert r.returncode == 2 and "--course demande une valeur" in r.stderr


@pytest.mark.parametrize("valeur, variable", [("oui", "true"), ("non", "false"), ("auto", "auto"),
                                              ("true", "true"), ("false", "false")])
def test_valeur_transmise_par_g1_course(valeur, variable):
    """--course est retiré avant g1_nav.commande (qui ne le connaît pas) et posé dans G1_COURSE ; ici la commande
    échoue ensuite sur l'étage qui manque, sans rien lancer."""
    r = lancer("navigation", "--lieu", "demo", f"--course={valeur}" if valeur == "auto" else "--course", *(
        [] if valeur == "auto" else [valeur]))
    assert f"g1-guide : course : {valeur} (G1_COURSE={variable})" in r.stderr
    assert r.returncode == 2 and "--etage" in r.stderr                  # argparse de g1_nav.commande
    assert "arguments inconnus" not in r.stderr and "unrecognized" not in r.stderr


def test_aide_montre_course():
    r = lancer("navigation", "--help")
    assert r.returncode == 0, r.stderr
    assert "--course oui|non|auto" in r.stdout and "Réglages du robot" in r.stdout
    assert "--vitesse-max" in r.stdout                                   # l'aide de g1_nav.commande


def test_autres_commandes_inchangees():
    r = lancer("aller", "--help")
    assert r.returncode == 0 and "--course" not in r.stdout
