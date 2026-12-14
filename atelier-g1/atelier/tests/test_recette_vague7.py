"""Ce que la recette de la vague 7 a corrigé dans les tests de bout en bout, avec son test.

Le 13/12/2026, après une mise à jour du noyau, le pilote NVIDIA ne se chargeait plus : la session graphique du PC est
passée de X11 à Wayland. Dans une session Wayland, VS Code met EGL_PLATFORM=wayland dans l'environnement de ses
terminaux. tests_e2e/commun.sh retirait DISPLAY et WAYLAND_DISPLAY (aucune fenêtre) mais gardait EGL_PLATFORM : la
sonde graphique de Firefox sans fenêtre plantait (elle cherchait un affichage Wayland qui n'était plus là), Firefox
n'avait plus WebGL et le critère 32 échouait (« tests sautés faute de WebGL »). commun.sh retire maintenant les
trois ; les critères 32 et 44 rendent DISPLAY à Firefox seul, comme avant.
"""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from .test_carte3d_communs import fermer_firefox, ouvrir_firefox, webgl_disponible

RACINE = Path(__file__).resolve().parents[2]
E2E = RACINE / "tests_e2e"
CRITERES_WEBGL = ("critere_32_carte3d.sh", "critere_44_mires_interface.sh")


def test_commun_sh_retire_tout_l_affichage_de_la_session(tmp_path):
    """Chargé depuis une session Wayland, commun.sh ne laisse ni DISPLAY, ni WAYLAND_DISPLAY, ni EGL_PLATFORM ; son
    dossier de travail est effacé à la sortie."""
    if shutil.which("bash") is None:
        pytest.skip("bash absent")
    # partition propre au test : à la sortie, commun.sh arrête les Gazebo de SA partition (jamais ceux d'un autre)
    env = dict(os.environ, DISPLAY=":1", WAYLAND_DISPLAY="wayland-0", EGL_PLATFORM="wayland", TMPDIR=str(tmp_path),
               E2E_PARTITION=f"test_commun_{os.getpid()}")
    script = (f'source "{E2E / "commun.sh"}" > /dev/null 2>&1; '
              'echo "AFFICHAGE=[${DISPLAY-}][${WAYLAND_DISPLAY-}][${EGL_PLATFORM-}] NAVIGATEUR=$BROWSER '
              'PARTITION=$IGN_PARTITION TRAVAIL=$TRAVAIL"')
    r = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=120)
    ligne = [x for x in r.stdout.splitlines() if x.startswith("AFFICHAGE=")]
    assert ligne, (r.stdout[-500:], r.stderr[-500:])
    assert ligne[0].startswith("AFFICHAGE=[][][] NAVIGATEUR=true "), ligne[0]
    assert f"PARTITION=test_commun_{os.getpid()} " in ligne[0], ligne[0]
    # le dossier de travail a été créé dans TMPDIR, puis effacé à la sortie
    assert f"TRAVAIL={tmp_path}/atelier_e2e_" in ligne[0], ligne[0]
    assert list(tmp_path.iterdir()) == []


def test_les_criteres_webgl_rendent_l_affichage_x_a_firefox():
    """Les critères 32 et 44 gardent DISPLAY avant commun.sh (qui le retire) et le rendent ensuite à Firefox."""
    for nom in CRITERES_WEBGL:
        texte = (E2E / nom).read_text(encoding="utf-8")
        garde = texte.index('AFFICHAGE_X="${DISPLAY:-}"')
        commun = texte.index('source "$(dirname "$0")/commun.sh"')
        rendu = texte.index('export DISPLAY="$AFFICHAGE_X"')
        assert garde < commun < rendu, nom
        assert "WAYLAND_DISPLAY" not in texte and "EGL_PLATFORM" not in texte, nom


def test_firefox_sans_fenetre_a_webgl_avec_le_seul_affichage_x(monkeypatch):
    """L'environnement que commun.sh et les critères 32 et 44 donnent à Firefox (DISPLAY seul, ni WAYLAND_DISPLAY ni
    EGL_PLATFORM) suffit pour WebGL, que la session du PC soit X11 ou Wayland."""
    if not os.environ.get("DISPLAY"):
        pytest.skip("pas d'affichage X (DISPLAY) : Firefox sans fenêtre n'a pas WebGL")
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    monkeypatch.delenv("EGL_PLATFORM", raising=False)
    nav, gecko = ouvrir_firefox()
    try:
        assert webgl_disponible(nav), "Firefox sans fenêtre n'a pas WebGL avec DISPLAY seul"
    finally:
        fermer_firefox(nav, gecko)
