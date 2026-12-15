"""
Test du relais odom_vers_tf : odométrie → transformation au sol (section 10.5 du plan).

La logique du repérage est testée sans ROS dans test_reperage.py ; le nœud complet, avec le faux
service slam_operate de la répétition, dans atelier/tests/test_robot_reperage_ros.py.
Il faut les messages ROS 2 (source ~/robot-g1/setup/env.sh) ; sinon le test est sauté.

  python3 -m pytest ~/robot-g1/ws/src/g1_nav/test/test_odom_vers_tf.py -v
"""
import math
import os
import signal
import time

import numpy as np
import pytest

pytest.importorskip('nav_msgs.msg')
from geometry_msgs.msg import TransformStamped  # noqa: E402
from g1_nav.odom_vers_tf import (arret_demande, odom_vers_transformation,  # noqa: E402
                                 SuiviArret, tourner)
from nav_msgs.msg import Odometry  # noqa: E402


def test_odometrie_vers_transformation():
    odom = Odometry()
    odom.header.frame_id = 'map'
    odom.header.stamp.sec = 12
    odom.pose.pose.position.x, odom.pose.pose.position.y = 3.5, -1.25
    odom.pose.pose.position.z = 0.75
    odom.pose.pose.orientation.z, odom.pose.pose.orientation.w = 0.7071, 0.7071
    t = odom_vers_transformation(odom, TransformStamped())
    assert (t.header.frame_id, t.child_frame_id) == ('odom', 'base_link')
    assert t.header.stamp.sec == 12
    assert (t.transform.translation.x, t.transform.translation.y) == (3.5, -1.25)
    # au sol : z oublié, quaternion normé autour de z
    assert t.transform.translation.z == 0.0
    assert t.transform.rotation.z == pytest.approx(math.sqrt(0.5))
    assert t.transform.rotation.w == pytest.approx(math.sqrt(0.5))


def test_capteur_retourne_garde_le_cap():
    """Roulis de π (MID-360 monté à l'envers) : le cap de l'axe x reste le bon."""
    odom = Odometry()
    cap = 0.8
    # rotation lacet 0,8 puis roulis π : q = q_lacet · q_roulis
    cz, sz = math.cos(cap / 2), math.sin(cap / 2)
    q = odom.pose.pose.orientation
    q.x, q.y, q.z, q.w = cz * 1.0, sz * 1.0, 0.0, 0.0
    t = odom_vers_transformation(odom, TransformStamped())
    lacet = 2 * math.atan2(t.transform.rotation.z, t.transform.rotation.w)
    assert lacet == pytest.approx(cap, abs=1e-6)


# ------------------------------------------------------------ arrêt propre (recette de la vague 7)
# Le 13/12/2026, le relais a fini deux fois avec une trace et le code 1 dans
# atelier/tests/test_robot_reperage_ros.py : un Ctrl+C reçu pendant que rclpy lit un message
# ressort en RuntimeError à la place de KeyboardInterrupt (2 arrêts sur 60 à l'essai).

class FinDeRos(Exception):
    """Tient lieu d'ExternalShutdownException."""


def _boucle_qui_leve(erreur):
    def boucle(noeud):
        raise erreur
    return boucle


def test_tourner_finit_sans_erreur_sur_un_arret():
    assert tourner('noeud', lambda noeud: None, lambda: False) is None
    assert tourner('noeud', _boucle_qui_leve(KeyboardInterrupt()), lambda: False) is None
    assert tourner('noeud', _boucle_qui_leve(FinDeRos()), lambda: False,
                   fin_de_ros=(FinDeRos,)) is None


def test_tourner_prend_l_erreur_de_rclpy_pour_un_arret_seulement_s_il_est_demande():
    erreur = RuntimeError('Unable to convert call argument to Python object')
    appels = []

    def demande():
        appels.append(1)
        return True
    assert tourner('noeud', _boucle_qui_leve(erreur), demande) is None
    assert appels == [1]
    # sans arrêt demandé, c'est une vraie erreur : elle remonte, comme toute autre erreur
    with pytest.raises(RuntimeError, match='Unable to convert'):
        tourner('noeud', _boucle_qui_leve(erreur), lambda: False)
    with pytest.raises(ValueError):
        tourner('noeud', _boucle_qui_leve(ValueError('autre')), lambda: True)
    with pytest.raises(FinDeRos):
        tourner('noeud', _boucle_qui_leve(FinDeRos()), lambda: True)


def test_tourner_accepte_le_ctrl_c_qui_n_arrive_que_pendant_la_verification():
    """L'erreur de rclpy d'abord, le KeyboardInterrupt du même Ctrl+C ensuite : fin normale."""
    def demande():
        raise KeyboardInterrupt
    erreur = RuntimeError('failed to initialize wait set: the given context is not valid')
    assert tourner('noeud', _boucle_qui_leve(erreur), demande) is None


def test_arret_demande_par_ctrl_c_ou_contexte_ferme():
    siestes = []
    suivi = SuiviArret()
    suivi.demande = True
    assert arret_demande(suivi, lambda: True, dormir=siestes.append) is True
    assert arret_demande(SuiviArret(), lambda: False, dormir=siestes.append) is True
    assert siestes == []
    # rclpy ferme le contexte dans un autre fil : on l'attend un peu
    etats = [True, True, True, False]
    assert arret_demande(SuiviArret(), lambda: etats.pop(0), dormir=siestes.append) is True
    assert siestes == [0.05, 0.05, 0.05]
    # jamais fermé, pas de Ctrl+C : pas d'arrêt demandé, après une seconde d'attente au plus
    siestes.clear()
    assert arret_demande(SuiviArret(), lambda: True, dormir=siestes.append) is False
    assert 19 <= len(siestes) <= 21 and sum(siestes) == pytest.approx(1.0, abs=0.06)


def test_suivi_arret_note_le_ctrl_c_et_leve_keyboardinterrupt():
    ancien = signal.getsignal(signal.SIGINT)
    # comme dans un terminal ; lancés en arrière-plan par un script, les tests ignorent SIGINT
    signal.signal(signal.SIGINT, signal.default_int_handler)
    suivi = SuiviArret().installer()
    try:
        assert suivi.lever is True
        assert suivi.demande is False
        with pytest.raises(KeyboardInterrupt):
            os.kill(os.getpid(), signal.SIGINT)
            time.sleep(2.0)          # le signal arrive pendant cette attente
        assert suivi.demande is True
    finally:
        signal.signal(signal.SIGINT, ancien)


def test_suivi_arret_ne_leve_rien_si_sigint_etait_ignore():
    """Lancé en arrière-plan par un script (SIGINT ignoré) : pas de KeyboardInterrupt."""
    ancien = signal.getsignal(signal.SIGINT)
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    try:
        suivi = SuiviArret().installer()
        assert suivi.lever is False and suivi.demande is False
        os.kill(os.getpid(), signal.SIGINT)
        fin = time.monotonic() + 2.0
        while not suivi.demande and time.monotonic() < fin:
            time.sleep(0.01)
        assert suivi.demande is True
    finally:
        signal.signal(signal.SIGINT, ancien)

def test_masque_livox_conserve_obstacles_proches_hors_du_corps():
    from g1_nav.odom_vers_tf import filtrer_retours_corps_livox
    retours_corps = [[0.0, -0.10, 0.11], [0.0, 0.10, 0.11],
                     [0.11, 0.12, 0.07], [0.08, -0.10, 0.01]]
    obstacles = [[0.13, 0.10, 0.11], [0.0, 0.22, 0.11], [0.0, -0.20, 0.11],
                 [0.0, 0.10, -0.20], [0.0, 0.10, 0.17], [-0.08, 0.10, 0.11],
                 [0.07, 0.0, 0.11]]
    points = np.array(retours_corps + obstacles, dtype=np.float32)
    np.testing.assert_array_equal(filtrer_retours_corps_livox(points), points[len(retours_corps):])
