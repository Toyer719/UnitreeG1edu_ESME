"""La corbeille des lieux (atelier.lieu.fichiers) : un lieu supprimé n'est jamais effacé, son dossier est déplacé
dans <dossier des lieux>/.corbeille/<id>_<AAAA-MM-JJ_HHhMMSS>.

  ~/robot-g1/.venv-projet/bin/python -m pytest atelier/tests/test_lieu_corbeille.py -q -p no:cacheprovider

Les tests travaillent dans un dossier temporaire ($ATELIER_LIEUX), jamais dans ~/robot-g1/lieux.
"""
import os
import time

import pytest

import atelier
from atelier import lieu as L
from atelier.lieu import ErreurLieu

DEMO = atelier.RACINE / "lieux" / "demo"
QUAND = time.mktime((2026, 12, 15, 9, 5, 7, 0, 0, -1))      # le 15/12/2026 à 9 h 05 min 07 s, heure du PC


@pytest.fixture
def lieux(tmp_path, monkeypatch):
    """$ATELIER_LIEUX temporaire, avec une copie du demo."""
    dossier = tmp_path / "lieux"
    dossier.mkdir()
    L.copier_lieu(DEMO, dossier / "demo")
    monkeypatch.setenv("ATELIER_LIEUX", str(dossier))
    return dossier


def empreintes(dossier):
    """{chemin relatif: octets} de tous les fichiers d'un dossier."""
    return {str(p.relative_to(dossier)): p.read_bytes() for p in sorted(dossier.rglob("*")) if p.is_file()}


def test_la_corbeille_est_dans_le_dossier_des_lieux(lieux, tmp_path):
    assert L.dossier_corbeille() == lieux / ".corbeille"
    assert L.dossier_corbeille(tmp_path / "ailleurs") == tmp_path / "ailleurs" / ".corbeille"
    assert not L.dossier_corbeille().exists()           # elle n'existe qu'après une première suppression
    # son nom n'est pas un identifiant de lieu : aucune route ni commande ne peut la prendre pour un lieu
    assert not atelier.MOTIF_ID.match(L.dossier_corbeille().name)


def test_le_lieu_est_deplace_tel_quel(lieux):
    (lieux / "demo" / "scans" / "2026-12-01_10h00").mkdir(parents=True)
    (lieux / "demo" / "scans" / "2026-12-01_10h00" / "nuage.pcd").write_bytes(b"\x00\x01points du vrai robot\xff")
    avant = empreintes(lieux / "demo")
    range_dans = L.mettre_a_la_corbeille("demo", quand=QUAND)
    assert range_dans == lieux / ".corbeille" / "demo_2026-12-15_09h0507"
    assert not (lieux / "demo").exists()
    assert empreintes(range_dans) == avant and len(avant) > 5
    # ni la corbeille ni ce qu'elle contient ne sont des lieux
    assert L.lister_lieux() == []
    assert L.lister_lieux(lieux / ".corbeille") == [range_dans]      # on l'y retrouve, entier, avec son lieu.yaml
    # le remettre : redéplacer le dossier à sa place, sous son id
    os.rename(range_dans, lieux / "demo")
    assert L.lister_lieux() == [lieux / "demo"] and empreintes(lieux / "demo") == avant
    assert L.valider_lieu("demo").erreurs == []


def test_un_nom_deja_pris_n_est_jamais_ecrase(lieux):
    """Le même id supprimé plusieurs fois dans la même seconde : _2, _3… ; chaque dossier garde son contenu."""
    chemins = []
    for numero in (1, 2, 3):
        if numero > 1:
            L.creer_lieu("demo", f"Lieu numéro {numero}")
        chemins.append(L.mettre_a_la_corbeille(lieux / "demo", quand=QUAND))
    assert [c.name for c in chemins] == ["demo_2026-12-15_09h0507", "demo_2026-12-15_09h0507_2",
                                         "demo_2026-12-15_09h0507_3"]
    assert [L.charger_fiche(c).nom for c in chemins] == ["Lycée démo", "Lieu numéro 2", "Lieu numéro 3"]
    # un dossier vide du même nom n'est pas remplacé non plus (os.rename le ferait)
    (lieux / ".corbeille" / "demo_2026-12-15_09h0507_4").mkdir()
    L.creer_lieu("demo", "Lieu numéro 4")
    assert L.mettre_a_la_corbeille("demo", quand=QUAND).name == "demo_2026-12-15_09h0507_5"
    assert list((lieux / ".corbeille" / "demo_2026-12-15_09h0507_4").iterdir()) == []


def test_sans_date_donnee_c_est_maintenant(lieux):
    avant = time.strftime("%Y-%m-%d_%Hh%M%S")
    nom = L.mettre_a_la_corbeille("demo").name
    apres = time.strftime("%Y-%m-%d_%Hh%M%S")
    assert f"demo_{avant}" <= nom <= f"demo_{apres}"


def test_refus_sans_rien_deplacer(lieux, tmp_path):
    with pytest.raises(ErreurLieu, match="pas de lieu.yaml"):
        L.mettre_a_la_corbeille("inconnu")
    (lieux / "brouillon").mkdir()                       # un dossier qui n'est pas un lieu
    with pytest.raises(ErreurLieu, match="pas de lieu.yaml"):
        L.mettre_a_la_corbeille("brouillon")
    assert (lieux / "brouillon").is_dir() and not (lieux / ".corbeille").exists()
    # un lien vers un lieu rangé ailleurs : déplacé, un lien relatif ne mènerait plus nulle part
    L.copier_lieu(DEMO, tmp_path / "ailleurs" / "vrai")
    os.symlink(os.path.join("..", "ailleurs", "vrai"), lieux / "lien")
    assert L.lister_lieux() == [lieux / "demo", lieux / "lien"]
    with pytest.raises(ErreurLieu, match="est un lien"):
        L.mettre_a_la_corbeille("lien")
    assert (lieux / "lien" / "lieu.yaml").is_file() and not (lieux / ".corbeille").exists()
    # la corbeille ne peut pas être créée (un fichier porte son nom) : le lieu reste à sa place
    (lieux / ".corbeille").write_text("pas un dossier", encoding="utf-8")
    with pytest.raises(ErreurLieu, match="n'a pas pu être déplacé dans la corbeille"):
        L.mettre_a_la_corbeille("demo")
    assert (lieux / "demo" / "lieu.yaml").is_file()
