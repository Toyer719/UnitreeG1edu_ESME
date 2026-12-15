"""
Test du nœud ROS 2 carte_vivante, avec les mesures réelles du 14/12/2026.

Le nœud tourne dans un sous-processus, sur ROS_DOMAIN_ID (33 par défaut). Le test lui donne la
carte du lieu d'avant le nettoyage à la main (/map), la position du robot (TF) et les dix mesures
du LiDAR du vrai robot (/points), puis regarde /carte_vivante et /carte_vivante/etat.
La règle 2 (« le LiDAR voit le sol ») est désactivée par défaut : le premier test l'active, le
deuxième vérifie le nœud tel qu'il est lancé avec la navigation.
Il faut rclpy (source ~/robot-g1/setup/env.sh) ; sinon le test est sauté.

  ROS_DOMAIN_ID=33 python3 -m pytest ~/robot-g1/ws/src/g1_nav/test/test_noeud_carte_vivante.py -v
"""
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from atelier import RACINE
from atelier.lieu import copier_lieu
import numpy as np
import pytest

rclpy = pytest.importorskip('rclpy')
from geometry_msgs.msg import TransformStamped  # noqa: E402
from g1_nav import nuages  # noqa: E402
from nav_msgs.msg import OccupancyGrid  # noqa: E402
from rclpy.qos import (DurabilityPolicy, HistoryPolicy, qos_profile_sensor_data,  # noqa: E402
                       QoSProfile, ReliabilityPolicy)
from sensor_msgs.msg import PointCloud2  # noqa: E402
from std_msgs.msg import String  # noqa: E402
import tf2_ros  # noqa: E402

PAQUET = Path(__file__).resolve().parent.parent
DONNEES = Path(__file__).resolve().parent / 'donnees'
DOMAINE = int(os.environ.get('ROS_DOMAIN_ID') or 33)
GARDEE = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                    durability=DurabilityPolicy.TRANSIENT_LOCAL, history=HistoryPolicy.KEEP_LAST)


AVEC_SOL = ('ecarter_par_le_sol:=true',)


def lancer_noeud(dossier, parametres=()):
    env = dict(os.environ, ROS_DOMAIN_ID=str(DOMAINE), PYTHONUNBUFFERED='1')
    env['PYTHONPATH'] = os.pathsep.join([str(PAQUET), str(RACINE), env.get('PYTHONPATH', '')])
    commande = [sys.executable, '-m', 'g1_nav.carte_vivante', '--ros-args',
                '-p', f'lieu:={dossier}', '-p', 'etage:=rdc']
    for parametre in parametres:
        commande += ['-p', parametre]
    return subprocess.Popen(commande, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, start_new_session=True)


class Robot:
    """Nœud de test : la carte du lieu, la position du robot, son LiDAR ; garde les réponses."""

    def __init__(self, donnees):
        self.d = donnees
        self.contexte = rclpy.Context()
        rclpy.init(context=self.contexte, domain_id=DOMAINE)
        self.noeud = rclpy.create_node('test_carte_vivante', context=self.contexte)
        self.executeur = rclpy.executors.SingleThreadedExecutor(context=self.contexte)
        self.executeur.add_node(self.noeud)
        self.pub_carte = self.noeud.create_publisher(OccupancyGrid, '/map', GARDEE)
        self.pub_points = self.noeud.create_publisher(PointCloud2, '/points',
                                                      qos_profile_sensor_data)
        self.pub_reperage = self.noeud.create_publisher(String, '/reperage/etat', 10)
        self.cartes, self.etats = [], []
        self.noeud.create_subscription(OccupancyGrid, '/carte_vivante', self.cartes.append,
                                       GARDEE)
        self.noeud.create_subscription(String, '/carte_vivante/etat',
                                       lambda m: self.etats.append(json.loads(m.data)), 10)
        self.reperes = tf2_ros.StaticTransformBroadcaster(self.noeud)

    def publier_carte(self):
        carte = self.d['carte']
        msg = OccupancyGrid()
        msg.header.frame_id = 'map'
        msg.info.resolution = float(self.d['resolution'])
        msg.info.height, msg.info.width = carte.shape
        msg.info.origin.position.x = float(self.d['origine'][0])
        msg.info.origin.position.y = float(self.d['origine'][1])
        msg.info.origin.orientation.w = 1.0
        msg.data = carte.reshape(-1).tolist()
        self.pub_carte.publish(msg)

    def publier_reperes(self, pose):
        x, y, cap = (float(v) for v in pose)
        robot = TransformStamped()
        robot.header.frame_id, robot.child_frame_id = 'map', 'base_link'
        robot.transform.translation.x, robot.transform.translation.y = x, y
        robot.transform.rotation.z, robot.transform.rotation.w = math.sin(cap / 2), \
            math.cos(cap / 2)
        lidar = TransformStamped()
        lidar.header.frame_id, lidar.child_frame_id = 'base_link', 'lidar'
        lidar.transform.translation.z = float(self.d['hauteur_lidar'])
        lidar.transform.rotation.w = 1.0
        self.reperes.sendTransform([robot, lidar])

    def publier_mesure(self, i):
        debut = int(self.d['tailles'][:i].sum())
        points = self.d['nuages'][debut:debut + int(self.d['tailles'][i])]
        self.pub_points.publish(nuages.creer_nuage(points, 'lidar',
                                                   self.noeud.get_clock().now().to_msg()))

    def attendre(self, condition, delai_s):
        fin = time.monotonic() + delai_s
        while time.monotonic() < fin:
            self.executeur.spin_once(timeout_sec=0.05)
            if condition():
                return True
        return False

    def grille(self, msg):
        return np.array(msg.data, dtype=np.int8).reshape(msg.info.height, msg.info.width)

    def fermer(self):
        self.executeur.shutdown()
        self.noeud.destroy_node()
        rclpy.shutdown(context=self.contexte)


@pytest.fixture
def banc(tmp_path, request):
    """(robot de test, processus du nœud). Paramètre indirect : des paramètres ROS en plus."""
    dossier = copier_lieu(RACINE / 'lieux' / 'demo', tmp_path / 'demo')
    donnees = np.load(DONNEES / 'seance_2026_12_14_carte_et_nuages.npz')
    processus = lancer_noeud(dossier, getattr(request, 'param', ()))
    robot = Robot(donnees)
    yield robot, processus
    robot.fermer()
    if processus.poll() is None:
        os.killpg(processus.pid, signal.SIGINT)
        try:
            processus.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(processus.pid, signal.SIGKILL)


def arreter(processus):
    """Arrête le nœud (SIGINT) et renvoie son journal."""
    os.killpg(processus.pid, signal.SIGINT)
    _, journal = processus.communicate(timeout=10)
    return journal


@pytest.mark.parametrize('banc', [AVEC_SOL], indirect=True)
def test_les_mesures_du_14_12_passent_par_le_noeud(banc):
    robot, processus = banc
    d = robot.d
    robot.publier_carte()
    # 1. la carte du lieu ressort tout de suite, telle quelle : Nav2 n'attend ni TF ni LiDAR
    assert robot.attendre(lambda: robot.cartes, 15.0), 'pas de /carte_vivante'
    premiere = robot.cartes[0]
    assert premiere.header.frame_id == 'map'
    assert premiere.info.resolution == pytest.approx(float(d['resolution']))
    assert premiere.info.origin.position.x == pytest.approx(float(d['origine'][0]))
    assert (robot.grille(premiere) == d['carte']).all()
    # 2. robot pas repéré : les mesures ne corrigent rien
    robot.publier_reperes(d['pose'])
    for i in range(6):
        robot.pub_reperage.publish(String(data=json.dumps({'repere': False, 'sauts': 0})))
        robot.publier_mesure(i)
        robot.attendre(lambda: False, 0.3)
    assert len(robot.cartes) == 1
    assert robot.attendre(lambda: robot.etats, 3.0)
    assert robot.etats[-1]['taches_ecartees'] == 0
    # 3. robot repéré : en quelques mesures, les cinq taches que le LiDAR voit sont écartées
    robot.cartes.clear()
    for tour in range(4):
        for i in range(10):
            robot.pub_reperage.publish(String(data=json.dumps({'repere': True, 'sauts': 0})))
            robot.publier_mesure(i)
            robot.attendre(lambda: False, 0.25)
        if robot.etats and robot.etats[-1]['taches_ecartees'] == 5:
            break
    assert robot.etats[-1]['taches_ecartees'] == 5, robot.etats[-1]
    etat = robot.etats[-1]
    assert etat['version'] == 1 and etat['sol_vu'] is True and etat['cases_taches'] == 39
    assert etat['regle_sol'] is True
    assert '5 taches de la carte écartées' in etat['message']
    assert robot.cartes, 'la carte corrigée n\'a pas été publiée'
    corrigee = robot.grille(robot.cartes[-1])
    retirees = (d['carte'] >= 65) & (corrigee < 65)
    assert int(retirees.sum()) == 39 and not (retirees & ~d['gommees']).any()
    assert ((corrigee == d['carte']) | retirees).all()          # rien d'autre n'a changé
    # 4. le repérage saute (compteur du relais) : tout ce qui a été corrigé est oublié
    robot.pub_reperage.publish(String(data=json.dumps({'repere': True, 'sauts': 1})))
    assert robot.attendre(lambda: robot.etats[-1]['taches_ecartees'] == 0, 5.0), robot.etats[-1]
    assert robot.attendre(lambda: (robot.grille(robot.cartes[-1]) == d['carte']).all(), 3.0)
    assert processus.poll() is None
    journal = arreter(processus)
    assert 'le repérage du robot a sauté' in journal, journal
    assert journal.count('tache de la carte écartée') == 5, journal


@pytest.mark.parametrize('banc', [('duree_trace_s:=2.0',)], indirect=True)
def test_reglages_par_defaut_le_lidar_ne_retire_rien(banc):
    """
    Le nœud tel qu'il est lancé avec la navigation : règle 2 désactivée, règle 1 en marche.

    Le robot s'approche d'une petite tache de la carte : ignorée tant qu'il est là ; position
    perdue : elle revient après la durée de la trace (2 s ici, 20 s par défaut) ; position
    retrouvée : ignorée de nouveau.
    """
    robot, processus = banc
    d = robot.d
    robot.publier_carte()
    assert robot.attendre(lambda: robot.cartes, 15.0), 'pas de /carte_vivante'
    robot.publier_reperes(d['pose'])
    for tour in range(2):
        for i in range(10):
            robot.pub_reperage.publish(String(data=json.dumps({'repere': True, 'sauts': 0})))
            robot.publier_mesure(i)
            robot.attendre(lambda: False, 0.2)
    assert len(robot.cartes) == 1                    # à 0,43 m du premier obstacle : rien
    etat = robot.etats[-1]
    assert etat['regle_sol'] is False and etat['taches_ecartees'] == 0
    assert etat['cases_ignorees'] == 0
    assert etat['message'] == 'Rien à corriger sur la carte en ce moment.'
    # le robot à 30 cm d'un groupe de cases gommé à la main le 14/12
    from g1_nav.carte_vivante import CarteVivante
    logique = CarteVivante(d['carte'], float(d['resolution']), d['origine'])
    (numero,) = [n for n in set(logique.etiquettes[d['gommees']].tolist())
                 if math.dist(logique.centre(n), d['pose'][:2]) < 0.6]
    tache = logique.etiquettes == numero
    x, y = logique.centre(numero)
    pres = (d['pose'][0] + 0.4 * (x - d['pose'][0]), d['pose'][1] + 0.4 * (y - d['pose'][1]),
            d['pose'][2])
    robot.publier_reperes(pres)

    def tache_ignoree():
        return (robot.grille(robot.cartes[-1])[tache] == 0).all()

    assert robot.attendre(tache_ignoree, 5.0), 'la tache sous le robot n\'est pas ignorée'
    corrigee = robot.grille(robot.cartes[-1])
    assert ((corrigee == d['carte']) | tache).all()
    assert robot.attendre(lambda: robot.etats[-1]['cases_robot'] == int(tache.sum()), 3.0)
    assert 'tout près d\'un obstacle' in robot.etats[-1]['message']
    # position perdue (le relais dit « pas repéré ») : la tache revient, la trace passée
    debut = time.monotonic()
    while time.monotonic() < debut + 8.0 and tache_ignoree():
        robot.pub_reperage.publish(String(data=json.dumps({'repere': False, 'sauts': 0})))
        robot.attendre(lambda: False, 0.2)
    assert (robot.grille(robot.cartes[-1]) == d['carte']).all()
    assert 1.5 < time.monotonic() - debut < 4.0
    # position retrouvée : de nouveau ignorée
    robot.pub_reperage.publish(String(data=json.dumps({'repere': True, 'sauts': 0})))
    assert robot.attendre(tache_ignoree, 5.0)
    assert processus.poll() is None
    journal = arreter(processus)
    assert 'la règle « le LiDAR voit le sol » est désactivée' in journal, journal
    assert 'le repérage du robot a été retrouvé' in journal, journal
    assert 'tache de la carte écartée' not in journal, journal
    assert 'Traceback' not in journal, journal


def test_arret_propre_sur_ctrl_c(banc):
    """Arrêt de la navigation (SIGINT de ros2 launch) : code 0, aucune trace d'erreur."""
    robot, processus = banc
    robot.publier_carte()
    assert robot.attendre(lambda: robot.cartes, 15.0), 'pas de /carte_vivante'
    os.killpg(processus.pid, signal.SIGINT)
    _, erreurs = processus.communicate(timeout=10)
    assert processus.returncode == 0, erreurs
    assert 'Traceback' not in erreurs, erreurs
