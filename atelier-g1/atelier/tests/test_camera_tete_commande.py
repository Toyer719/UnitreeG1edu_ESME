"""Commande g1-camera-tete (vague 7, section 14.5 du plan) : la capture seule de la caméra de la tête.

Sans robot : un faux ssh en tête du PATH joue le Jetson (le conteneur de la navigation avec ou sans la
caméra de la tête, la capture seule, la RealSense) et note chaque appel. On vérifie que demarrer ne lance
rien en double quand g1-jetson demarrer a déjà lancé la capture, que etat montre l'une ou l'autre capture,
qu'arreter n'arrête que la capture seule, et que rien ne part vers le Jetson pendant les essais
(G1_SLAM_FAUX=1).
"""
import os
import subprocess
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[2]
COMMANDE = RACINE / "bin" / "g1-camera-tete"

FAUX_SSH = r"""#!/bin/bash
# Faux ssh : le Jetson simulé. FAUX_NAVIGATION=1 : g1-jetson tourne avec la caméra de la tête ;
# FAUX_NAVIGATION=2 : il tourne sans elle ; FAUX_SEULE=1 : la capture seule tourne.
echo "ssh $*" >> "$JOURNAL_SSH"
case "$*" in
  *"docker inspect"*)
    case "$FAUX_NAVIGATION" in
      1) echo "running PATH=/usr/bin ROS_DOMAIN_ID=0 G1_CAMERA_TETE=/dev/g1_camera_tete G1_LANCEMENT=navigation " ;;
      2) echo "running PATH=/usr/bin ROS_DOMAIN_ID=0 G1_LANCEMENT=navigation " ;;
      *) exit 1 ;;
    esac ;;
  *"python3 -"*) cat > /dev/null; echo /dev/video6 ;;
  *"docker ps"*) [ "$FAUX_SEULE" = 1 ] && echo "g1-camera-tete : Up 5 minutes" ;;
esac
exit 0
"""


@pytest.fixture
def jetson(tmp_path):
    """Lance g1-camera-tete avec le faux ssh ; renvoie (lancer, appels)."""
    dossier = tmp_path / "bin"
    dossier.mkdir()
    (dossier / "ssh").write_text(FAUX_SSH)
    (dossier / "ssh").chmod(0o755)
    journal = tmp_path / "ssh.txt"

    def lancer(*arguments, **env):
        e = {k: v for k, v in os.environ.items() if k not in ("G1_SLAM_FAUX", "G1_JETSON")}
        e.update(PATH=f"{dossier}:{os.environ['PATH']}", JOURNAL_SSH=str(journal), ROS_DOMAIN_ID="163",
                 ROS_LOCALHOST_ONLY="1", **env)
        return subprocess.run([str(COMMANDE), *arguments], capture_output=True, text=True, env=e, timeout=60)

    def appels():
        return journal.read_text().splitlines() if journal.exists() else []
    return lancer, appels


def test_demarrer_sans_doublon(jetson):
    """La navigation a déjà lancé la capture : demarrer le dit et ne lance rien."""
    lancer, appels = jetson
    r = lancer("demarrer", FAUX_NAVIGATION="1")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "la capture tourne déjà dans le conteneur de la navigation (g1-jetson)" in r.stdout
    assert not [a for a in appels() if "docker run" in a]


@pytest.mark.parametrize("navigation", ["0", "2"])
def test_demarrer_la_capture_seule(jetson, navigation):
    """Sans navigation, ou une navigation sans la caméra de la tête : la capture seule, nœud camera_tete."""
    lancer, appels = jetson
    r = lancer("demarrer", FAUX_NAVIGATION=navigation)
    assert r.returncode == 0, r.stdout + r.stderr
    lancement = [a for a in appels() if "docker run" in a]
    assert len(lancement) == 1
    assert "--device /dev/video6:/dev/g1_camera" in lancement[0] and "-r __node:=camera_tete" in lancement[0]
    assert "/camera_poitrine/image/compressed:=/camera_tete/image/compressed" in lancement[0]
    assert "capture lancée sur le Jetson (/dev/video6)" in r.stdout


def test_etat_montre_les_deux_captures(jetson):
    lancer, _appels = jetson
    r = lancer("etat", FAUX_NAVIGATION="1", FAUX_SEULE="1")
    assert "g1-camera-tete : Up 5 minutes" in r.stdout
    assert "capture de la navigation : conteneur g1-jetson" in r.stdout
    r = lancer("etat", FAUX_NAVIGATION="2")
    assert "la capture ne tourne pas (ni g1-camera-tete, ni la navigation)" in r.stdout


def test_arreter_ne_touche_pas_la_navigation(jetson):
    lancer, appels = jetson
    r = lancer("arreter", FAUX_NAVIGATION="1")
    assert r.returncode == 0
    assert "la capture de la navigation continue" in r.stdout
    assert [a for a in appels() if "docker rm -f g1-camera-tete" in a]
    assert not [a for a in appels() if "rm -f g1-jetson" in a or "docker stop" in a]


@pytest.mark.parametrize("commande", ["demarrer", "etat", "arreter"])
def test_rien_vers_le_jetson_pendant_les_essais(jetson, commande):
    lancer, appels = jetson
    r = lancer(commande, G1_SLAM_FAUX="1")
    assert r.returncode == 1 and "G1_SLAM_FAUX=1" in r.stderr
    assert appels() == []


def test_aide(jetson):
    lancer, appels = jetson
    r = lancer()
    assert r.returncode == 2 and "g1-camera-tete demarrer" in r.stdout and "g1-jetson demarrer" in r.stdout
    assert appels() == []
