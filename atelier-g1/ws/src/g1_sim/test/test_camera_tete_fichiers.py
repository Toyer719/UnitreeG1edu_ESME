"""
Tests rapides de la caméra de la tête et des mires de g1_sim (vague 7, section 14.5), sans Gazebo.

Fonctions du lancement (choix de la caméra, capteur, modèle du robot avec sa caméra, texture PNG,
pose et modèle des mires, monde avec ses mires, réglages du lieu) et compression du nœud
camera_tete.
"""
import copy
import importlib.util
import io
import math
import random
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
import yaml

PAQUET = Path(__file__).resolve().parent.parent
MODELE = PAQUET / 'models' / 'g1_proxy' / 'model.sdf'
LANCEMENT = PAQUET / 'launch' / 'simulation.launch.py'
NOEUD = PAQUET / 'scripts' / 'camera_tete.py'
RACINE = PAQUET.parents[2]                      # ~/robot-g1
DEMO = RACINE / 'lieux' / 'demo'


def _module(nom, chemin):
    spec = importlib.util.spec_from_file_location(nom, chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope='module')
def lancement():
    return _module('simulation_launch_tete', LANCEMENT)


@pytest.fixture(scope='module')
def noeud():
    return _module('camera_tete_noeud', NOEUD)


@pytest.fixture(scope='module')
def M():
    return pytest.importorskip('atelier.lieu.mires')


MIRE_SOL = {'numero': 0, 'cote_mm': 150.0, 'montage': 'sol',
            'pose': {'x': 3.3, 'y': 10.0, 'theta': 0.0}}
MIRE_MUR = {'numero': 1, 'cote_mm': 150.0, 'montage': 'mur',
            'pose': {'x': 4.925, 'y': 10.0, 'theta': math.pi}, 'hauteur_m': 0.4}


def _ecrire_yaml(chemin, donnees):
    chemin.write_text(yaml.safe_dump(donnees, allow_unicode=True, sort_keys=False),
                      encoding='utf-8')


def _lieu_avec_mires(tmp_path, mires=None, robot=None):
    """Lieu d'essai : une copie du demo (sans scans ni nuages) et des mires {salle: mire}."""
    dossier = tmp_path / 'essai'
    shutil.copytree(DEMO, dossier, ignore=shutil.ignore_patterns('scans', '*.pcd'))
    salles = yaml.safe_load((dossier / 'salles.yaml').read_text(encoding='utf-8'))
    for salle in salles:
        if salle['id'] in (mires or {}):
            salle['mire'] = copy.deepcopy(mires[salle['id']])
    _ecrire_yaml(dossier / 'salles.yaml', salles)
    if robot is not None:
        fiche = yaml.safe_load((dossier / 'lieu.yaml').read_text(encoding='utf-8'))
        fiche['robot'] = robot
        _ecrire_yaml(dossier / 'lieu.yaml', fiche)
    return dossier


def _sdf_valide(chemin):
    if shutil.which('ign'):
        r = subprocess.run(['ign', 'sdf', '-k', str(chemin)], capture_output=True, text=True)
        assert r.returncode == 0 and 'Valid' in r.stdout, r.stdout + r.stderr


# ---------------------------------------------------------------- choix et capteur

def test_camera_voulue(lancement):
    """Choix : auto si l'étage a une mire ; true, false : imposé ; autre chose : refusé."""
    assert lancement.camera_voulue('auto', []) is False
    assert lancement.camera_voulue('auto', [('accueil', MIRE_SOL)]) is True
    assert lancement.camera_voulue('true', []) is True
    assert lancement.camera_voulue('false', [('accueil', MIRE_SOL)]) is False
    with pytest.raises(lancement.ErreurSimulation, match='auto, true ou false'):
        lancement.camera_voulue('peut-etre', [])


def test_capteur_camera(lancement, M):
    """
    Le capteur de la caméra de la tête, d'après robot.camera_tete.

    Pose (tangage positif = vers le bas), champ en radians, 640 × 480, 10 Hz, le sujet du pont,
    sans voir le corps du robot.
    """
    camera = M.camera_tete()
    capteur = lancement.capteur_camera(camera)
    assert capteur.get('type') == 'camera' and capteur.get('name') == 'camera_tete'
    pose = [float(v) for v in capteur.findtext('pose').split()]
    assert pose == pytest.approx([0.06, 0.0, 1.20, 0.0, math.radians(50.0), 0.0], abs=1e-4)
    assert capteur.findtext('topic') == '/model/g1_proxy/camera_tete/image'
    assert float(capteur.findtext('update_rate')) == 10.0
    champ = float(capteur.findtext('camera/horizontal_fov'))
    assert champ == pytest.approx(math.radians(55.0), abs=1e-5)
    assert capteur.findtext('camera/image/width') == '640'
    assert capteur.findtext('camera/image/height') == '480'
    assert capteur.findtext('camera/image/format') == 'R8G8B8'
    assert int(capteur.findtext('camera/visibility_mask')) & 0x2 == 0   # le robot : drapeau 0x2
    autre = dict(camera, champ_horizontal_deg=60.0, largeur=320, hauteur=240,
                 position=dict(camera['position'], z=1.1, tangage=0.7))
    capteur = lancement.capteur_camera(autre)
    pose = [float(v) for v in capteur.findtext('pose').split()]
    assert pose[2:5] == pytest.approx([1.1, 0.0, 0.7])
    assert capteur.findtext('camera/image/width') == '320'
    # le pont de la caméra relie ce sujet à l'image brute de ROS 2
    pont = yaml.safe_load((PAQUET / 'config' / 'pont_camera_tete.yaml').read_text())
    assert pont == [{'ros_topic_name': '/g1_sim/camera_tete/image',
                     'gz_topic_name': '/model/g1_proxy/camera_tete/image',
                     'ros_type_name': 'sensor_msgs/msg/Image',
                     'gz_type_name': 'ignition.msgs.Image', 'direction': 'GZ_TO_ROS'}]


def test_modele_avec_camera(lancement, M, tmp_path):
    """Le modèle du robot écrit ailleurs : la caméra dans base_link, le reste inchangé."""
    chemin = lancement.modele_avec_camera(MODELE, M.camera_tete(), tmp_path / 'robot')
    assert chemin == tmp_path / 'robot' / 'model.sdf'
    lien = ET.parse(chemin).getroot().find("model/link[@name='base_link']")
    assert lien.find("sensor[@name='camera_tete']") is not None
    assert lien.find("sensor[@type='gpu_lidar']") is not None
    origine = ET.parse(MODELE).getroot().find("model/link[@name='base_link']")
    assert len(lien.findall('visual')) == len(origine.findall('visual'))
    assert lancement.pose_lidar(chemin) == lancement.pose_lidar(MODELE)
    maillages = (MODELE.parent / 'meshes').resolve()
    if maillages.is_dir():                                   # les maillages du paquet
        assert (tmp_path / 'robot' / 'meshes').resolve() == maillages
    assert 'camera_tete' not in MODELE.read_text()           # model.sdf ne change pas
    _sdf_valide(chemin)


# ---------------------------------------------------------------- textures et poses des mires

def test_png_de_la_texture(lancement, M, tmp_path):
    """La texture PNG (RGB, sans dépendance) relue par Pillow : le marqueur exact et sa marge."""
    Image = pytest.importorskip('PIL.Image')
    np = pytest.importorskip('numpy')
    gris = M.image_marqueur(7, 20, 1)
    chemin = lancement.ecrire_png(tmp_path / 'mire_7.png', gris)
    with Image.open(chemin) as image:
        assert image.mode == 'RGB' and image.size == (160, 160)
        pixels = np.array(image)
    assert (pixels[:, :, 0] == gris).all() and (pixels[:, :, 1] == gris).all()
    assert (pixels[:20] == 255).all()                        # la marge blanche
    assert (pixels[20:40, 20:140] == 0).all()                # puis le bord noir du marqueur
    with pytest.raises(ValueError):
        lancement.ecrire_png(tmp_path / 'vide.png', [])


def test_rpy_depuis_matrice(lancement, M):
    """Retour exact des angles de SDF (Rz · Ry · Rx), cardan bloqué compris."""
    np = pytest.importorskip('numpy')
    hasard = random.Random(7)
    for _ in range(50):
        angles = [hasard.uniform(-math.pi, math.pi), hasard.uniform(-1.5, 1.5),
                  hasard.uniform(-math.pi, math.pi)]
        R = M.rotation_rpy(*angles)
        retour = M.rotation_rpy(*lancement.rpy_depuis_matrice(R.tolist()))
        assert np.allclose(retour, R, atol=1e-9)
    bloque = M.rotation_rpy(0.3, -math.pi / 2, 0.0)
    retour = M.rotation_rpy(*lancement.rpy_depuis_matrice(bloque.tolist()))
    assert np.allclose(retour, bloque, atol=1e-9)


def _coin_haut_gauche(lancement, M, mire):
    """
    Où Gazebo pose le coin haut-gauche du carré noir de la mire.

    Sur la face +z d'une boîte, la texture a son coin haut-gauche en (+x, +y) de la boîte (haut
    de l'image le long de +x, sa droite le long de -y : vu le 12/12 dans l'image de la caméra) ;
    le carré noir commence une cellule plus à l'intérieur.
    """
    np = pytest.importorskip('numpy')
    x, y, z, roulis, tangage, lacet = lancement.pose_plaque(mire)
    R = M.rotation_rpy(roulis, tangage, lacet)
    cote = float(M.mire_complete(mire)['cote_mm']) / 1000.0
    local = np.array([cote / 2.0, cote / 2.0, lancement.EPAISSEUR_MIRE_M / 2.0])
    return np.array([x, y, z]) + R @ local


@pytest.mark.parametrize('mire', [
    MIRE_SOL, MIRE_MUR,
    dict(MIRE_SOL, pose={'x': 23.0, 'y': 6.2, 'theta': -1.5708}, cote_mm=100.0),
    dict(MIRE_MUR, pose={'x': 1.0, 'y': -2.0, 'theta': 0.7}, hauteur_m=1.2)])
def test_pose_de_la_plaque(lancement, M, mire):
    """
    La plaque est là où transformation_mire met la mire.

    Le coin haut-gauche du carré noir texturé tombe sur coins_mire(mire)[0] (à 2 mm au sol, 5 mm
    au mur : l'épaisseur et le recul de la plaque).
    """
    np = pytest.importorskip('numpy')
    attendu = M.coins_mire(mire)[0]
    ecart = np.linalg.norm(_coin_haut_gauche(lancement, M, mire) - attendu)
    assert ecart <= (0.0025 if mire['montage'] == 'sol' else 0.0055), (ecart, mire)
    x, y, z, roulis, tangage, lacet = lancement.pose_plaque(mire)
    if mire['montage'] == 'sol':
        assert (z, roulis, tangage) == pytest.approx((0.001, 0.0, 0.0), abs=1e-9)
        assert math.cos(lacet - mire['pose']['theta']) == pytest.approx(1.0)   # lacet = theta
    else:
        theta = mire['pose']['theta']
        normale = np.array([math.cos(theta), math.sin(theta), 0.0])
        centre = np.array([mire['pose']['x'], mire['pose']['y'], mire['hauteur_m']])
        assert np.array([x, y, z]) - centre == pytest.approx(0.004 * normale, abs=1e-9)
        axe_z = M.rotation_rpy(roulis, tangage, lacet)[:, 2]
        assert axe_z == pytest.approx(normale, abs=1e-9)
    assert lancement.cote_plaque(mire) == pytest.approx(mire['cote_mm'] / 1000.0 * 8 / 6)


def test_modele_de_la_mire(lancement, M, tmp_path):
    """Le modèle mire_<numero> : statique, une plaque de 2 mm sans collision, la texture."""
    modele = lancement.modele_mire(MIRE_MUR, tmp_path / 'mire_1.png')
    assert modele.get('name') == 'mire_1' and modele.findtext('static') == 'true'
    assert modele.find('.//collision') is None
    taille = [float(v) for v in modele.findtext('link/visual/geometry/box/size').split()]
    assert taille == pytest.approx([0.2, 0.2, 0.002])
    texture = modele.findtext('link/visual/material/pbr/metal/albedo_map')
    assert texture == str(tmp_path / 'mire_1.png')
    pose = [float(v) for v in modele.findtext('pose').split()]
    assert pose == pytest.approx(list(lancement.pose_plaque(MIRE_MUR)), abs=1e-5)


def test_monde_avec_mires(lancement, M, tmp_path):
    """Le monde du demo avec deux mires : leurs modèles, leurs textures, des chemins absolus."""
    texte = (DEMO / 'mondes' / 'rdc.sdf').read_text(encoding='utf-8')
    mires = [('accueil', M.mire_complete(MIRE_SOL)), ('vie_scolaire', M.mire_complete(MIRE_MUR))]
    simule = lancement.monde_avec_mires(texte, mires, tmp_path / 'textures', DEMO / 'mondes')
    monde = ET.fromstring(simule.split('\n', 2)[2]).find('world')
    assert monde.find("model[@name='mire_0']") is not None
    assert monde.find("model[@name='mire_1']") is not None
    assert (tmp_path / 'textures' / 'mire_0.png').is_file()
    assert (tmp_path / 'textures' / 'mire_1.png').is_file()
    for acteur in monde.findall('actor'):
        assert Path(acteur.findtext('skin/filename')).is_absolute()
    for uri in monde.iter('uri'):
        assert '://' in uri.text or Path(uri.text).is_absolute()
    avant = ET.parse(DEMO / 'mondes' / 'rdc.sdf').getroot().findall('world/model')
    assert len(monde.findall('model')) == len(avant) + 2
    assert lancement._uri_absolue('model://banc', '/x') == 'model://banc'
    assert lancement._uri_absolue('pieton.dae', '/x/mondes') == '/x/mondes/pieton.dae'
    with pytest.raises(lancement.ErreurSimulation):
        lancement.monde_avec_mires('<sdf version="1.9"/>', mires, tmp_path, DEMO)
    chemin = tmp_path / 'rdc.sdf'
    chemin.write_text(simule, encoding='utf-8')
    _sdf_valide(chemin)


# ---------------------------------------------------------------- réglages du lieu et lancement

def test_mires_du_lieu(lancement, M, tmp_path):
    """Les mires de l'étage (salles.yaml) et robot.camera_tete de lieu.yaml (défauts sinon)."""
    camera, mires, remarque = lancement.mires_du_lieu(DEMO, 'rdc')
    assert camera == M.CAMERA_TETE_DEFAUT and mires == [] and remarque is None
    position = dict(M.CAMERA_TETE_DEFAUT['position'], z=1.1)
    dossier = _lieu_avec_mires(tmp_path, {'accueil': MIRE_SOL, 'vie_scolaire': MIRE_MUR},
                               robot={'camera_tete': {'position': position,
                                                      'champ_horizontal_deg': 60.0}})
    camera, mires, _ = lancement.mires_du_lieu(dossier, 'rdc')
    assert [s for s, _ in mires] == ['accueil', 'vie_scolaire']
    assert mires[0][1] == M.mire_complete(MIRE_SOL) and mires[1][1]['hauteur_m'] == 0.4
    assert camera['position']['z'] == 1.1 and camera['champ_horizontal_deg'] == 60.0
    assert camera['position']['tangage'] == M.CAMERA_TETE_DEFAUT['position']['tangage']
    assert lancement.mires_du_lieu(dossier, 'etage1')[1] == []        # autre étage : aucune mire
    assert lancement.mires_du_lieu(tmp_path / 'rien', 'rdc')[1] == []  # sans fichier : défauts
    (dossier / 'salles.yaml').write_text('- {id: x}\n', encoding='utf-8')
    with pytest.raises(lancement.ErreurSimulation, match='salles.yaml'):
        lancement.mires_du_lieu(dossier, 'rdc')


def test_preparer_sans_mire(lancement, tmp_path, monkeypatch):
    """
    Sans mire, camera_tete:=auto ou false : rien n'est écrit ni lancé, le monde du lieu.

    Avec camera_tete:=true : la caméra quand même (le monde du lieu, le robot avec sa caméra).
    """
    from launch.actions import ExecuteProcess
    from launch_ros.actions import Node
    sdf = DEMO / 'mondes' / 'rdc.sdf'
    for argument in ('auto', 'false'):
        resultat = lancement.preparer_camera_tete(DEMO, 'rdc', sdf, sdf, MODELE, argument, PAQUET)
        assert resultat[:3] == (sdf, MODELE, [])
        assert 'caméra de la tête : non' in resultat[3][-1]
    (tmp_path / 'temporaires').mkdir()
    monkeypatch.setattr(tempfile, 'tempdir', str(tmp_path / 'temporaires'))
    monkeypatch.setattr(lancement, 'executable_camera_tete', lambda: None)
    simule, modele, actions, messages = lancement.preparer_camera_tete(
        DEMO, 'rdc', sdf, sdf, MODELE, 'true', PAQUET)
    assert simule == sdf and modele != MODELE and 'caméra de la tête : oui' in messages[-1]
    assert len([a for a in actions if isinstance(a, (Node, ExecuteProcess))]) == 2


def test_preparer_avec_mires(lancement, tmp_path, monkeypatch):
    """
    Avec des mires : le monde et le robot écrits ailleurs, le pont et le nœud de la caméra.

    Avec camera_tete:=false : les mires seules.
    """
    from launch.actions import ExecuteProcess, RegisterEventHandler
    from launch_ros.actions import Node
    (tmp_path / 'temporaires').mkdir()
    monkeypatch.setattr(tempfile, 'tempdir', str(tmp_path / 'temporaires'))
    monkeypatch.setattr(lancement, 'executable_camera_tete', lambda: None)
    dossier = _lieu_avec_mires(tmp_path, {'accueil': MIRE_SOL})
    sdf = dossier / 'mondes' / 'rdc.sdf'
    simule, modele, actions, messages = lancement.preparer_camera_tete(
        dossier, 'rdc', sdf, sdf, MODELE, 'auto', PAQUET)
    assert simule != sdf and simule.name == 'rdc.sdf'
    assert modele.name == 'model.sdf' and modele != MODELE
    assert ET.parse(simule).getroot().find("world/model[@name='mire_0']") is not None
    noeuds = [a for a in actions if isinstance(a, (Node, ExecuteProcess))]
    assert len(noeuds) == 2 and any(isinstance(a, RegisterEventHandler) for a in actions)
    assert any('mires : 1 posée(s)' in m for m in messages)
    assert any('caméra de la tête : oui, à 1.20 m, 50° vers le bas, champ 55° en 640 × 480' in m
               for m in messages)
    simule, modele, actions, messages = lancement.preparer_camera_tete(
        dossier, 'rdc', sdf, sdf, MODELE, 'false', PAQUET)
    assert simule != sdf and modele == MODELE
    assert not [a for a in actions if isinstance(a, (Node, ExecuteProcess))]


def test_noeud_camera_tete_installe():
    """Le nœud est installé sous le nom camera_tete (lib/g1_sim), exécutable, avec son pont."""
    cmake = (PAQUET / 'CMakeLists.txt').read_text()
    assert 'install(PROGRAMS scripts/camera_tete.py' in cmake and 'RENAME camera_tete' in cmake
    assert NOEUD.stat().st_mode & 0o111
    assert NOEUD.read_text().startswith('#!/usr/bin/env python3')
    assert (PAQUET / 'config' / 'pont_camera_tete.yaml').is_file()


# ---------------------------------------------------------------- compression du nœud camera_tete

PIXELS_ROUGES = {'rgb8': b'\xff\x00\x00', 'bgr8': b'\x00\x00\xff', 'rgba8': b'\xff\x00\x00\xff',
                 'bgra8': b'\x00\x00\xff\xff', 'mono8': b'\x80'}


@pytest.mark.parametrize('encodage', sorted(PIXELS_ROUGES))
def test_jpeg_depuis_brut(noeud, encodage):
    """Une image brute de Gazebo devient un JPEG de même taille et de mêmes couleurs."""
    Image = pytest.importorskip('PIL.Image')
    largeur, hauteur = 64, 48
    pixel = PIXELS_ROUGES[encodage]
    pas = largeur * len(pixel) + 4                         # avec un bourrage en fin de ligne
    brut = (pixel * largeur + b'\x00' * 4) * hauteur
    jpeg = noeud.jpeg_depuis_brut(brut, largeur, hauteur, encodage, pas, 80)
    with Image.open(io.BytesIO(jpeg)) as image:
        assert image.format == 'JPEG' and image.size == (largeur, hauteur)
        r, g, b = image.convert('RGB').getpixel((10, 10))
    if encodage == 'mono8':
        assert abs(r - 128) < 8 and abs(g - 128) < 8
    else:
        assert r > 200 and g < 50 and b < 50                # le rouge reste rouge


def test_jpeg_refuse_une_image_mal_formee(noeud):
    with pytest.raises(noeud.ImageMalFormee, match='encodage'):
        noeud.jpeg_depuis_brut(b'\x00' * 12, 2, 2, '16UC1', 4)
    with pytest.raises(noeud.ImageMalFormee, match='octets'):
        noeud.jpeg_depuis_brut(b'\x00' * 10, 2, 2, 'rgb8', 6)
    with pytest.raises(noeud.ImageMalFormee, match='taille'):
        noeud.jpeg_depuis_brut(b'', 0, 2, 'rgb8', 0)
