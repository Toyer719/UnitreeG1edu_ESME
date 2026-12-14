"""
Caméra de la tête et mires dans Gazebo sans fenêtre (vague 7, section 14.5 du plan).

Le couloir de test (worlds/couloir.sdf), avec un salles.yaml : une mire au sol à 0,8 m devant le
départ du robot (1 ; 0) et une mire murale sur le mur nord, à 0,40 m de haut. On vérifie :
  - /camera_tete/image/compressed : JPEG de 640 × 480, frame_id camera_tete, 5 Hz au moins ;
  - depuis le départ, la mire au sol est dans l'image là où atelier.lieu.mires.projeter_mire
    l'attend, avec ses 36 cellules dans le bon sens (noir et blanc échantillonnés au centre de
    chaque cellule) : la texture est le vrai marqueur DICT_4X4_50, bien posé ;
  - le robot posé face au mur à 1 m (service set_pose du monde) : la mire murale de même ;
  - la mire au sol retirée par le service /world/couloir/remove : elle n'est plus dans l'image.
Sans OpenCV (Python du système) : la détection par OpenCV et la pose tirée de la mire sont au
critère 48 (tests_e2e/critere_48_camera_tete.sh). Gazebo met 5 à 10 s à démarrer ; compter 1 min.
"""
import io
import math
import shutil
import subprocess
import threading
import time

import pytest
import yaml

from outils_sim import Simulation, cap, lieu_couloir

M = pytest.importorskip('atelier.lieu.mires')
np = pytest.importorskip('numpy')
Image = pytest.importorskip('PIL.Image')

import rclpy  # noqa: E402
from nav_msgs.msg import Odometry  # noqa: E402
from rclpy.executors import SingleThreadedExecutor  # noqa: E402
from rclpy.qos import qos_profile_sensor_data  # noqa: E402
from sensor_msgs.msg import CompressedImage  # noqa: E402

MONDE = 'couloir'
MIRE_SOL = {'numero': 0, 'cote_mm': 150.0, 'montage': 'sol',
            'pose': {'x': 1.8, 'y': 0.0, 'theta': 0.0}}
# Mur nord : centré sur y = 1, épais de 0,15 m ; sa face sud est en y = 0,925, normale vers -y
MIRE_MUR = {'numero': 7, 'cote_mm': 150.0, 'montage': 'mur',
            'pose': {'x': 3.0, 'y': 0.925, 'theta': -math.pi / 2}, 'hauteur_m': 0.4}
FACE_AU_MUR = (3.0, -0.075, math.pi / 2)        # le robot tourné vers le mur, à 1 m de lui
NOIR_MAX = 90                                    # niveaux de gris d'une cellule noire (0 à 255)
BLANC_MIN = 140


def _salles():
    salle = {'nom': 'Essai', 'etage': 'rdc', 'pose': {'x': 1.0, 'y': 0.0, 'theta': 0.0}}
    return [dict(salle, id='depart', mire=MIRE_SOL, etiquettes=['principal']),
            dict(salle, id='mur', pose={'x': 3.0, 'y': -0.075, 'theta': math.pi / 2},
                 mire=MIRE_MUR)]


class Camera:
    """Nœud d'écoute : images de la caméra de la tête (JPEG) et vérité terrain (/odom)."""

    def __init__(self):
        if not rclpy.ok():
            rclpy.init()
        self.noeud = rclpy.create_node('test_camera_tete')
        self.verrou = threading.Lock()
        self.images = []         # [(heure murale, CompressedImage)]
        self.odom = None
        self.noeud.create_subscription(CompressedImage, '/camera_tete/image/compressed',
                                       self._image, qos_profile_sensor_data)
        self.noeud.create_subscription(Odometry, '/odom', self._odom, 10)
        self.executeur = SingleThreadedExecutor()
        self.executeur.add_node(self.noeud)
        self.fil = threading.Thread(target=self.executeur.spin, daemon=True)
        self.fil.start()

    def _image(self, msg):
        with self.verrou:
            self.images.append((time.monotonic(), msg))
            del self.images[:-100]

    def _odom(self, msg):
        with self.verrou:
            self.odom = msg

    def attendre(self, condition, delai):
        fin = time.monotonic() + delai
        while time.monotonic() < fin:
            if condition():
                return True
            time.sleep(0.1)
        return condition()

    def derniere(self, apres=0.0):
        """La dernière image reçue après l'instant apres (heure murale), en niveaux de gris."""
        with self.verrou:
            recues = [m for t, m in self.images if t > apres]
        if not recues:
            return None, None
        msg = recues[-1]
        with Image.open(io.BytesIO(bytes(msg.data))) as image:
            return msg, np.array(image.convert('L'), dtype=float)

    def pose(self):
        with self.verrou:
            p = self.odom.pose.pose
        return p.position.x, p.position.y, cap(p.orientation)

    def fermer(self):
        self.executeur.shutdown()
        self.noeud.destroy_node()


def cellules_vues(gris, coins):
    """
    Les 6 × 6 cellules du marqueur lues dans l'image, et la marge blanche autour.

    1 = noir, 0 = blanc, -1 = douteux. Chaque cellule est échantillonnée en son centre, par
    interpolation bilinéaire des 4 coins attendus (haut-gauche, haut-droite, bas-droite,
    bas-gauche).
    """
    hg, hd, bd, bg = (np.array(c, dtype=float) for c in coins)

    def point(u, v):
        return (1 - u) * (1 - v) * hg + u * (1 - v) * hd + u * v * bd + (1 - u) * v * bg

    def niveau(u, v):
        x, y = point(u, v)
        i, j = int(round(y)), int(round(x))
        return float(gris[max(0, i - 1):i + 2, max(0, j - 1):j + 2].mean())

    lues = [[(1 if n < NOIR_MAX else 0 if n > BLANC_MIN else -1)
             for n in (niveau((c + 0.5) / 6, (r + 0.5) / 6) for c in range(6))] for r in range(6)]
    marge = [niveau(u, v) for u, v in ((-1 / 12, 0.5), (13 / 12, 0.5), (0.5, -1 / 12),
                                       (0.5, 13 / 12))]
    return lues, marge


@pytest.fixture(scope='module')
def sim(tmp_path_factory):
    """Le couloir avec ses deux mires, la caméra de la tête (auto) et un nœud d'écoute."""
    lieu = lieu_couloir(tmp_path_factory.mktemp('lieu_couloir_tete'))
    (lieu / 'salles.yaml').write_text(yaml.safe_dump(_salles(), allow_unicode=True),
                                      encoding='utf-8')
    simulation = Simulation(lieu, 'rdc', nom='camera_tete')
    simulation.demarrer()
    camera = Camera()
    try:
        if not camera.attendre(lambda: len(camera.images) >= 5 and camera.odom is not None, 90.0):
            raise RuntimeError('pas d\'image de la caméra de la tête en 90 s :\n'
                               + simulation.texte_journal())
        yield simulation, camera
    finally:
        camera.fermer()
        simulation.arreter()


def _service(nom, requete, type_requete, type_reponse='ignition.msgs.Boolean'):
    r = subprocess.run(['ign', 'service', '-s', nom, '--reqtype', type_requete, '--reptype',
                        type_reponse, '--timeout', '5000', '--req', requete],
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and 'true' in r.stdout, r.stdout + r.stderr


def _verifier_mire(camera, mire, apres):
    msg, gris = camera.derniere(apres)
    assert msg is not None, 'plus d\'image de la caméra de la tête'
    vue = M.projeter_mire(camera.pose(), mire, M.camera_tete())
    assert vue['visible'], vue
    lues, marge = cellules_vues(gris, vue['coins_px'])
    assert lues == M.cellules_marqueur(mire['numero']), (lues, vue)
    assert min(marge) > BLANC_MIN, marge
    return vue


@pytest.mark.skipif(shutil.which('ign') is None, reason='Gazebo (ign) absent')
def test_images_de_la_camera(sim):
    """JPEG de 640 × 480, repère camera_tete, au moins 5 images par seconde."""
    _simulation, camera = sim
    debut = time.monotonic()
    time.sleep(3.0)
    with camera.verrou:
        recues = [(t, m) for t, m in camera.images if t >= debut]
    frequence = (len(recues) - 1) / (recues[-1][0] - recues[0][0])
    assert frequence >= 5.0, frequence
    msg, gris = camera.derniere()
    assert msg.format == 'jpeg' and msg.header.frame_id == 'camera_tete'
    assert gris.shape == (480, 640)


@pytest.mark.skipif(shutil.which('ign') is None, reason='Gazebo (ign) absent')
def test_mire_au_sol_vue_du_depart(sim):
    """Depuis le départ, la mire au sol est là où on l'attend, ses cellules dans le bon sens."""
    _simulation, camera = sim
    x, y, theta = camera.pose()
    assert math.hypot(x - 1.0, y) < 0.05 and abs(theta) < 0.05
    vue = _verifier_mire(camera, M.mire_complete(MIRE_SOL), 0.0)
    assert 40 < vue['cote_px'] < 90


@pytest.mark.skipif(shutil.which('ign') is None, reason='Gazebo (ign) absent')
def test_mire_murale_vue_de_face(sim):
    """Le robot posé face au mur à 1 m : la mire murale est vue, dans le bon sens."""
    _simulation, camera = sim
    x, y, theta = FACE_AU_MUR
    _service(f'/world/{MONDE}/set_pose',
             f'name: "g1_proxy", position: {{x: {x}, y: {y}, z: 0.0}}, '
             f'orientation: {{z: {math.sin(theta / 2)}, w: {math.cos(theta / 2)}}}',
             'ignition.msgs.Pose')
    assert camera.attendre(lambda: abs(camera.pose()[1] - y) < 0.01, 10.0)
    time.sleep(1.0)
    _verifier_mire(camera, M.mire_complete(MIRE_MUR), time.monotonic() - 0.3)


@pytest.mark.skipif(shutil.which('ign') is None, reason='Gazebo (ign) absent')
def test_mire_retiree_du_monde(sim):
    """La mire au sol retirée par le service du monde (critère 46) : elle n'est plus vue."""
    _simulation, camera = sim
    _service(f'/world/{MONDE}/set_pose',
             'name: "g1_proxy", position: {x: 1.0, y: 0.0, z: 0.0}, orientation: {w: 1.0}',
             'ignition.msgs.Pose')
    assert camera.attendre(lambda: abs(camera.pose()[0] - 1.0) < 0.01, 10.0)
    time.sleep(1.0)
    _verifier_mire(camera, M.mire_complete(MIRE_SOL), time.monotonic() - 0.3)
    _service(f'/world/{MONDE}/remove', 'name: "mire_0", type: MODEL', 'ignition.msgs.Entity')
    time.sleep(1.5)
    _msg, gris = camera.derniere(time.monotonic() - 0.3)
    vue = M.projeter_mire(camera.pose(), M.mire_complete(MIRE_SOL), M.camera_tete())
    lues, _marge = cellules_vues(gris, vue['coins_px'])
    assert sum(v == 1 for ligne in lues for v in ligne) == 0, lues    # plus une cellule noire
