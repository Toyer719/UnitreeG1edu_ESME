"""
Mesures de la séance 2 (g1_bridge/mesure.py) : calculs sans ROS, puis la commande en vrai.

Le robot simulé du test répond aux 7105 du pont avec un retard pur et un premier ordre, et publie
son odométrie : la mesure doit retrouver le retard, la vitesse et le dépassement.
"""
import json
import math
import os
import subprocess
import sys
import threading
import time

import pytest

from g1_bridge import mesure
from g1_bridge.mesure import (analyser, angle_normal, consignes_seuil, ligne_journal, marche_vue,
                              nom_du_mode, parcouru, refus_minimums, texte_mesures, texte_seuil,
                              verifier_mode, vitesses)


def robot_simule(consigne, debut, fin, retard, tau, duree=6.0, pas=0.02, rotation=False):
    """Poses [(t, x, y, cap)] d'un robot qui suit un échelon (retard pur, puis premier ordre)."""
    poses, x, cap, v = [], 0.0, 0.0, 0.0
    t = 0.0
    while t < duree:
        commande = consigne if debut + retard <= t < fin + retard else 0.0
        v += (commande - v) * (1.0 - math.exp(-pas / tau))
        if rotation:
            cap = angle_normal(cap + v * pas)
        else:
            x += v * pas
        poses.append((t, x, 0.0, cap))
        t += pas
    return poses


def test_retard_montee_vitesse_et_depassement():
    retard, tau = 0.3, 0.2
    poses = robot_simule(0.2, 1.0, 3.0, retard, tau)
    m = analyser(poses, t_ordre=1.0, t_fin_ordre=3.0, t_dernier_envoi=3.0)
    assert m['vitesse'] == pytest.approx(0.2, abs=0.01)
    assert m['retard_s'] == pytest.approx(retard + tau * math.log(2), abs=0.05)
    assert m['montee_s'] == pytest.approx(tau * math.log(9), abs=0.06)
    # après le dernier ordre : retard puis décroissance, environ v × (retard + tau)
    assert m['depassement'] == pytest.approx(0.2 * (retard + tau), abs=0.02)
    assert m['arret_s'] == pytest.approx(retard + tau * math.log(10), abs=0.08)
    assert m['parcouru'] == pytest.approx(0.4, abs=0.03)


def test_rotation():
    poses = robot_simule(0.3, 0.5, 2.5, 0.2, 0.2, rotation=True)
    m = analyser(poses, 0.5, 2.5, 2.5, rotation=True)
    assert m['vitesse'] == pytest.approx(0.3, abs=0.015)
    assert m['depassement'] == pytest.approx(0.3 * 0.4, abs=0.02)
    assert m['parcouru'] == pytest.approx(0.6, abs=0.03)


def test_robot_qui_ne_bouge_pas():
    """Sous le seuil de marche : aucune vitesse, retard inconnu, rien ne plante."""
    poses = [(i * 0.02, 0.0, 0.0, 0.0) for i in range(200)]
    m = analyser(poses, 1.0, 2.0, 2.0)
    assert m['vitesse'] == 0.0 and m['retard_s'] is None and m['parcouru'] == 0.0
    texte = texte_mesures(m, consigne=0.1)
    assert 'retard (premier ordre → moitié de la vitesse) : inconnu\n' in texte
    assert 'inconnu s' not in texte and 'inconnu m' not in texte     # pas d'unité sans valeur
    assert 'consigne demandée : 0,10 m/s' in texte
    assert texte_mesures(m, rotation=True).endswith('parcouru en tout : 0,000 rad (0,0°)')


def test_vitesses_et_parcouru():
    poses = [(i * 0.02, 0.01 * i, 0.0, 0.0) for i in range(100)]          # 0,5 m/s
    assert all(v == pytest.approx(0.5) and w == 0.0 for _, v, w in vitesses(poses))
    assert parcouru(poses, 1.0) == pytest.approx(0.99 - 0.5, abs=0.011)
    tour = [(i * 0.1, 0.0, 0.0, angle_normal(0.1 * i)) for i in range(80)]  # passe par ±π
    assert parcouru(tour, 0.0, rotation=True) == pytest.approx(7.9, abs=1e-6)


def test_texte_en_francais():
    m = {'vitesse': 0.2, 'retard_s': 0.43, 'montee_s': 0.4, 'arret_s': 0.75,
         'depassement': 0.1, 'parcouru': 0.5}
    texte = texte_mesures(m, rotation=True, consigne=0.3)
    assert 'vitesse atteinte : 0,200 rad/s' in texte and '(5,7°)' in texte
    assert 'arrêt (dernier /cmd_vel → arrêté) : 0,75 s' in texte


# ---------------------------------------------------------------- vague 7 : mesures en course

def etat_pont(fsm, nom=None, minimums=None):
    """Un /pont/etat réduit à ce que la mesure lit."""
    return {'etat': 'pret', 'mode_robot': None if fsm == 'aucun' else
            {'fsm': fsm, 'nom': nom or {802: 'course', 501: 'marche', 3: 'assis'}.get(fsm, '?')},
            'minimums': minimums or {'vitesse_min_lin': 0.2, 'vitesse_min_rot': 0.3,
                                     'zone_morte_lin': 0.05, 'zone_morte_rot': 0.1}}


def test_modes_copies_du_contrat():
    pilotage = pytest.importorskip('atelier.lieu.pilotage')
    assert mesure.MODES_MARCHE == pilotage.MODES_MARCHE
    assert mesure.MODES_COURSE == pilotage.MODES_COURSE


def test_nom_du_mode():
    assert nom_du_mode({'fsm': 802, 'nom': 'course'}) == 'course (802)'
    assert nom_du_mode({'fsm': 501, 'nom': 'marche'}) == 'marche normale (501)'
    assert nom_du_mode({'fsm': 3, 'nom': 'assis'}) == 'assis (3)'
    assert nom_du_mode({'fsm': None}) == nom_du_mode(None) == 'inconnu'


def test_verifier_mode():
    assert verifier_mode(etat_pont(802), 'course') == (True, 'mode du robot : course (802)')
    assert verifier_mode(etat_pont(501), None) == (True, 'mode du robot : marche normale (501)')
    assert verifier_mode(etat_pont(501), 'marche')[0]
    ok, message = verifier_mode(etat_pont(501), 'course')
    assert not ok and 'pas en course' in message and 'télécommande' in message
    assert 'jamais le mode' in message
    ok, message = verifier_mode(etat_pont(802), 'marche')
    assert not ok and 'pas en marche normale' in message
    for etat in (etat_pont('aucun'), etat_pont(None)):
        ok, message = verifier_mode(etat, 'course')
        assert not ok and 'mode du robot inconnu' in message
    assert verifier_mode(etat_pont(None), None) == (True, 'mode du robot : inconnu')


def test_consignes_seuil():
    assert consignes_seuil(0.1, 0.3, 0.05, 'vx') == [0.1, 0.15, 0.2, 0.25, 0.3]
    assert consignes_seuil(0.15, 0.15, 0.05, 'vy') == [0.15]
    assert consignes_seuil(0.1, 0.6, 0.1, 'wz') == [0.1, 0.2, 0.3, 0.4, 0.5, 0.6]
    for de, a, pas, axe, mot in ((0.1, 0.4, 0.05, 'vx', '0,3 m/s'),
                                 (0.0, 0.2, 0.05, 'vx', '0 < de'),
                                 (0.3, 0.2, 0.05, 'vx', '0 < de ≤ a'),
                                 (0.1, 0.2, 0.0, 'vx', 'pas'),
                                 (0.1, 0.3, 0.01, 'vx', 'au plus'),
                                 (math.nan, 0.2, 0.05, 'vx', 'nombres'),
                                 (0.1, 0.7, 0.1, 'wz', '0,6 rad/s')):
        with pytest.raises(ValueError) as erreur:
            consignes_seuil(de, a, pas, axe)
        assert mot in str(erreur.value), (de, a, pas, axe, str(erreur.value))


def test_refus_minimums():
    defauts = etat_pont(802)
    refus = refus_minimums(defauts, 'vx', 0.1)
    assert refus and 'vitesse minimale du pont (0,20 m/s)' in refus
    assert 'vitesse_min_lin:=0.0' in refus and 'exiger_reperage:=false' in refus
    assert refus_minimums(defauts, 'vx', 0.2) is None
    assert 'rad/s' in refus_minimums(defauts, 'wz', 0.2)
    assert refus_minimums(defauts, 'wz', 0.3) is None
    bruts = etat_pont(802, minimums={'vitesse_min_lin': 0.0, 'vitesse_min_rot': 0.0,
                                     'zone_morte_lin': 0.0, 'zone_morte_rot': 0.0})
    assert refus_minimums(bruts, 'vx', 0.05) is None and refus_minimums(bruts, 'wz', 0.05) is None
    zone = etat_pont(802, minimums={'vitesse_min_lin': 0.0, 'zone_morte_lin': 0.05})
    assert 'zone morte' in refus_minimums(zone, 'vy', 0.04)
    assert refus_minimums(zone, 'vy', 0.05) is None


def test_marche_vue():
    assert marche_vue({'vitesse': 0.18, 'parcouru': 0.4}, 0.2)
    assert not marche_vue({'vitesse': 0.0, 'parcouru': 0.0}, 0.1)
    assert not marche_vue({'vitesse': None, 'parcouru': 0.01}, 0.1)
    assert not marche_vue({'vitesse': 0.02, 'parcouru': 0.06}, 0.2)        # glisse, ne marche pas
    assert marche_vue({'vitesse': 0.25, 'parcouru': 0.5}, 0.3, rotation=True)
    assert not marche_vue({'vitesse': 0.25, 'parcouru': 0.05}, 0.3, rotation=True)


def test_texte_seuil():
    immobile = {'vitesse': 0.0, 'parcouru': 0.002}
    lignes = [(0.1, immobile, False), (0.15, immobile, False),
              (0.2, {'vitesse': 0.19, 'parcouru': 0.41}, True),
              (0.25, {'vitesse': 0.24, 'parcouru': 0.5}, True)]
    texte = texte_seuil(lignes, mode='course (802)')
    assert texte.startswith('seuil de marche, robot en course (802) :')
    assert texte.splitlines()[-1] == 'seuil : 0,20 m/s (aucun pas à 0,15 m/s)'
    assert texte.count('non') == 2 and texte.count('oui') == 2
    assert '0,190' in texte and 'attention' not in texte
    assert texte_seuil([(0.1, immobile, False)]).splitlines()[-1] == \
        "le robot n'a marché à aucune consigne (jusqu'à 0,10 m/s) : seuil au-dessus"
    texte = texte_seuil([(0.2, {'vitesse': 0.2, 'parcouru': 0.4}, True), (0.3, immobile, False)],
                        rotation=True)
    assert 'seuil de rotation' in texte and 'rad/s' in texte
    assert 'il marchait déjà à la plus petite consigne' in texte and 'attention' in texte


def test_ligne_journal():
    import datetime
    quand = datetime.datetime(2026, 12, 15, 14, 3, 5, tzinfo=datetime.timezone.utc)
    ligne = ligne_journal('seuil', {'fsm': 802, 'nom': 'course'}, (0.15, 0.0, 0.0),
                          {'vitesse': 0.0, 'parcouru': 0.0}, (0.15, 0.0, 0.0), False, quand)
    assert ligne == {'date': '2026-12-15T14:03:05+00:00', 'action': 'seuil',
                     'mode': {'fsm': 802, 'nom': 'course (802)'}, 'consigne': [0.15, 0.0, 0.0],
                     'mesures': {'vitesse': 0.0, 'parcouru': 0.0}, 'envoye': [0.15, 0.0, 0.0],
                     'marche': False}
    json.dumps(ligne)
    assert 'marche' not in ligne_journal('marche', None, (0.2, 0, 0), {}, quand=quand)


def test_enregistrer_ajoute_des_lignes(tmp_path):
    fichier = tmp_path / 'mesures.jsonl'
    mesure.enregistrer(str(fichier), [{'a': 1}])
    mesure.enregistrer(str(fichier), [{'b': 'é'}, {'c': 3}])
    mesure.enregistrer(None, [{'d': 4}])
    assert [json.loads(x) for x in fichier.read_text(encoding='utf-8').splitlines()] == \
        [{'a': 1}, {'b': 'é'}, {'c': 3}]


# ---------------------------------------------------------------- en vrai, avec le pont

def test_mesure_d_un_echelon_par_le_pont():
    """Pont (portique) + robot simulé du test : la commande retrouve le retard et la vitesse."""
    pytest.importorskip('rclpy')
    from outils_pont import FauxRobot, NoeudLance
    from nav_msgs.msg import Odometry
    from rclpy.qos import qos_profile_sensor_data
    robot = FauxRobot(nom='robot_mesure')
    pub = robot.noeud.create_publisher(Odometry, '/state_estimator/odom_pelvis',
                                       qos_profile_sensor_data)
    actif, etat = [True], {'x': 0.0, 'v': 0.0}
    retard, tau = 0.25, 0.15

    def simuler():
        while actif[0]:
            t = time.monotonic()
            with robot.verrou:
                requetes = list(robot.requetes)
            consigne = 0.0
            for t_req, m in requetes:
                p = json.loads(m.parameter)
                if t_req + retard <= t < t_req + retard + p['duration']:
                    consigne = p['velocity'][0]
            etat['v'] += (consigne - etat['v']) * (1.0 - math.exp(-0.02 / tau))
            etat['x'] += etat['v'] * 0.02
            o = Odometry()
            o.pose.pose.position.x = etat['x']
            o.pose.pose.orientation.w = 1.0
            pub.publish(o)
            time.sleep(0.02)
    fil = threading.Thread(target=simuler, daemon=True)
    fil.start()
    pont = NoeudLance('pont_mesure', ['-p', 'exiger_reperage:=false']).demarrer()
    try:
        robot.attendre_etat('pret', delai=10.0)
        env = dict(os.environ)
        sortie = subprocess.run([sys.executable, '-m', 'g1_bridge.mesure', 'marche', '--vx', '0.1',
                                 '--duree', '1.5'], capture_output=True, text=True, timeout=40,
                                env=env)
        texte = sortie.stdout + sortie.stderr
        assert sortie.returncode == 0, texte
        assert "7105 envoyé par le pont : (0.2, 0.0, 0.0)" in texte          # vitesse minimale
        ligne = next(x for x in texte.splitlines() if x.startswith('vitesse atteinte'))
        assert abs(float(ligne.split(':')[1].split()[0].replace(',', '.')) - 0.2) < 0.03, texte
        ligne = next(x for x in texte.splitlines() if x.startswith('retard'))
        retard_mesure = float(ligne.split(':')[1].split()[0].replace(',', '.'))
        assert retard + 0.05 <= retard_mesure <= retard + tau + 0.25, texte
        # trop vite : refusé sans rien envoyer
        refus = subprocess.run([sys.executable, '-m', 'g1_bridge.mesure', 'marche', '--vx', '0.5'],
                               capture_output=True, text=True, timeout=20, env=env)
        assert refus.returncode == 2 and 'mesure refusée' in refus.stderr
    finally:
        actif[0] = False
        fil.join(timeout=2.0)
        pont.arreter()
        robot.fermer()


def test_seuil_et_mode_course_par_le_pont(tmp_path):
    """
    Vague 7 : un pont au portique sans vitesse minimale, un robot simulé en course (802).

    Il ne fait aucun pas sous 0,15 m/s : « seuil » le retrouve et l'enregistre ; --mode marche est
    refusé sans rien envoyer (le robot est en course).
    """
    pytest.importorskip('rclpy')
    from outils_pont import FauxRobot, NoeudLance
    from nav_msgs.msg import Odometry
    from rclpy.qos import qos_profile_sensor_data
    robot = FauxRobot(nom='robot_seuil')
    robot.fsm = 802
    pub = robot.noeud.create_publisher(Odometry, '/state_estimator/odom_pelvis',
                                       qos_profile_sensor_data)
    actif, etat = [True], {'x': 0.0, 'v': 0.0}

    def simuler():
        while actif[0]:
            t = time.monotonic()
            with robot.verrou:
                requetes = list(robot.requetes[-20:])
            consigne = 0.0
            for t_req, m in requetes:
                p = json.loads(m.parameter)
                if t_req + 0.1 <= t < t_req + 0.1 + p['duration']:
                    consigne = p['velocity'][0]
            consigne = consigne if abs(consigne) >= 0.15 - 1e-9 else 0.0     # seuil de marche
            etat['v'] += (consigne - etat['v']) * (1.0 - math.exp(-0.02 / 0.1))
            etat['x'] += etat['v'] * 0.02
            o = Odometry()
            o.pose.pose.position.x = etat['x']
            o.pose.pose.orientation.w = 1.0
            pub.publish(o)
            time.sleep(0.02)
    fil = threading.Thread(target=simuler, daemon=True)
    fil.start()
    pont = NoeudLance('pont_seuil', ['-p', 'exiger_reperage:=false', '-p', 'vitesse_min_lin:=0.0',
                                     '-p', 'vitesse_min_rot:=0.0', '-p', 'zone_morte_lin:=0.0',
                                     '-p', 'zone_morte_rot:=0.0']).demarrer()
    journal = tmp_path / 'course.jsonl'
    try:
        robot.attendre_etat('pret', delai=10.0)
        env = dict(os.environ)
        refus = subprocess.run([sys.executable, '-m', 'g1_bridge.mesure', 'marche', '--mode',
                                'marche'], capture_output=True, text=True, timeout=40, env=env)
        assert refus.returncode == 1, refus.stdout + refus.stderr
        assert 'le robot est en course (802), pas en marche normale' in refus.stderr
        sortie = subprocess.run([sys.executable, '-m', 'g1_bridge.mesure', 'seuil', '--de', '0.1',
                                 '--a', '0.2', '--pas', '0.05', '--duree', '1', '--pause', '1',
                                 '--mode', 'course', '--enregistrer', str(journal)],
                                capture_output=True, text=True, timeout=90, env=env)
        texte = sortie.stdout + sortie.stderr
        assert sortie.returncode == 0, texte
        assert 'mode du robot : course (802)' in texte
        assert 'seuil : 0,15 m/s (aucun pas à 0,10 m/s)' in texte, texte
        lignes = [json.loads(x) for x in journal.read_text(encoding='utf-8').splitlines()]
        assert [(x['consigne'][0], x['marche']) for x in lignes] == \
            [(0.1, False), (0.15, True), (0.2, True)]
        assert all(x['mode']['fsm'] == 802 and x['action'] == 'seuil' for x in lignes)
        assert lignes[0]['envoye'] == [0.1, 0.0, 0.0]                   # consigne brute
        with robot.verrou:
            avant = [m for _, m in robot.requetes]
        assert all(json.loads(m.parameter)['velocity'][0] <= 0.2 + 1e-9 for m in avant)
    finally:
        actif[0] = False
        fil.join(timeout=2.0)
        pont.arreter()
        robot.fermer()
