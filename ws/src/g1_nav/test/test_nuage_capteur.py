"""
Le nuage brut du LiDAR du vrai G1 (séance 3, 14/12/2026) et ce que le relais en fait.

Ce jour-là, la navigation lisait /unitree/slam_relocation/points : 300 points par mesure, aucun à
moins de 0,9 m. Une personne devant le robot n'était pas vue. Le relais lit maintenant le LiDAR
brut, /utlidar/cloud_livox_mid360, monté à l'envers dans la tête. L'échantillon
donnees/nuage_mid360_2026_12_14.npy est une mesure prise sur le robot, immobile près de l'accueil.
"""
import math
from pathlib import Path

import numpy as np
import pytest

from g1_nav import nuages

ECHANTILLON = Path(__file__).parent / 'donnees' / 'nuage_mid360_2026_12_14.npy'
# Pose du capteur donnée au relais par le lancement (navigation.launch.py, POSE_CAPTEUR_ROBOT)
ROULIS, TANGAGE = math.pi, 0.047
HAUTEUR = 1.245


@pytest.fixture(scope='module')
def brut():
    return np.load(ECHANTILLON).astype(float)


@pytest.fixture(scope='module')
def droit(brut):
    """L'échantillon dans le repère lidar : z vers le haut, origine au capteur."""
    return nuages.appliquer(nuages.matrice(0, 0, 0, ROULIS, TANGAGE, 0), brut)


def test_l_echantillon_est_un_vrai_nuage(brut):
    assert brut.shape[1] == 3 and len(brut) > 3000


def test_sans_rotation_le_sol_est_au_dessus_du_capteur(brut):
    """Le capteur est monté à l'envers : tel quel, le sol serait à 1,2 m AU-DESSUS de lui."""
    assert (brut[:, 2] > 0.9).mean() > 0.3          # le sol, vu « en haut » (incliné de 2,7°)
    assert (brut[:, 2] < -0.9).mean() < 0.02


def test_avec_la_pose_du_capteur_le_sol_est_plat_sous_le_robot(droit):
    """Roulis 180° et tangage 2,7° : la moitié des points sont le sol, à 1,23 m sous le capteur."""
    sol = np.abs(droit[:, 2] + 1.23) < 0.05
    assert sol.mean() > 0.4
    # plat : pas de pente d'avant en arrière ni de gauche à droite
    a, b, _ = np.linalg.lstsq(np.column_stack([droit[sol, 0], droit[sol, 1], np.ones(sol.sum())]),
                              droit[sol, 2], rcond=None)[0]
    assert abs(a) < 0.01 and abs(b) < 0.01


def test_le_mauvais_sens_ne_met_pas_le_sol_a_plat(brut):
    """Le tangage dans l'autre sens penche le sol de 5° : le test ci-dessus le verrait."""
    faux = nuages.appliquer(nuages.matrice(0, 0, 0, ROULIS, -TANGAGE, 0), brut)
    assert (np.abs(faux[:, 2] + 1.23) < 0.05).mean() < 0.2


def test_la_tete_du_robot_est_retiree(droit):
    """Les points du robot lui-même sont à moins de 0,20 m de l'axe du capteur."""
    proches = np.hypot(droit[:, 0], droit[:, 1]) < 0.25
    assert proches.sum() >= 2                     # ils existent dans le nuage brut
    filtre = nuages.filtrer_capteur(droit, HAUTEUR, rayon_corps=0.25)
    assert (np.hypot(filtre[:, 0], filtre[:, 1]) < 0.25).sum() == 0
    assert len(filtre) == len(droit) - proches.sum()


def test_rien_dans_le_cercle_d_arret_quand_la_voie_est_libre(droit):
    """Collision Monitor : cercle d'arrêt de 0,4 m, plus de 3 points entre 0,1 et 1,9 m de haut."""
    filtre = nuages.filtrer_capteur(droit, HAUTEUR, rayon_corps=0.25, portee=6.0, pas=0.05,
                                    pente_sol=0.052)
    hauteur = filtre[:, 2] + HAUTEUR
    pres = np.hypot(filtre[:, 0], filtre[:, 1]) < 0.4
    assert (pres & (hauteur > 0.1) & (hauteur < 1.9)).sum() == 0
    # sans le filtre du corps, la tête du robot arrêterait le robot pour toujours
    hauteur = droit[:, 2] + HAUTEUR
    pres = np.hypot(droit[:, 0], droit[:, 1]) < 0.4
    assert (pres & (hauteur > 0.1) & (hauteur < 1.9)).sum() > 3


def personne(distance, largeur=0.4, bas=0.75, haut=1.30):
    """Points d'un torse vu par le LiDAR, à « distance » devant le robot, dans le repère lidar."""
    y = np.linspace(-largeur / 2, largeur / 2, 9)
    z = np.linspace(bas, haut, 12) - HAUTEUR
    yy, zz = np.meshgrid(y, z)
    return np.column_stack([np.full(yy.size, distance), yy.ravel(), zz.ravel()])


@pytest.mark.parametrize('distance', [0.3, 0.35, 0.5, 0.9])
def test_une_personne_devant_le_robot_reste_dans_le_nuage(droit, distance):
    """Le défaut du 14/12 : une personne devant le robot doit être vue, et arrêter le robot."""
    avec = np.vstack([droit, personne(distance)])
    filtre = nuages.filtrer_capteur(avec, HAUTEUR, rayon_corps=0.25, portee=6.0, pas=0.05,
                                    pente_sol=0.052)
    hauteur = filtre[:, 2] + HAUTEUR
    devant = ((filtre[:, 0] > distance - 0.05) & (filtre[:, 0] < distance + 0.05)
              & (np.abs(filtre[:, 1]) < 0.25) & (hauteur > 0.1) & (hauteur < 1.9))
    assert devant.sum() > 3
    if distance < 0.4:
        assert ((np.hypot(filtre[:, 0], filtre[:, 1]) < 0.4) & (hauteur > 0.1)).sum() > 3


def test_le_sol_ne_devient_pas_un_obstacle_quand_la_tete_penche(droit):
    """Tête penchée de 2,5° en marchant : sans le filtre, le sol lointain dépasse 15 cm."""
    penche = nuages.appliquer(nuages.matrice(0, 0, 0, 0, math.radians(-2.5), 0), droit)
    hauteur = penche[:, 2] + HAUTEUR
    distance = np.hypot(penche[:, 0], penche[:, 1])
    loin_devant = (penche[:, 0] > 3.0) & (distance < 6.0)
    assert ((hauteur > 0.15) & (hauteur < 0.40) & loin_devant).sum() > 20      # le faux obstacle
    filtre = nuages.filtrer_capteur(penche, HAUTEUR, rayon_corps=0.25, portee=6.0, pente_sol=0.052)
    hauteur = filtre[:, 2] + HAUTEUR
    distance = np.hypot(filtre[:, 0], filtre[:, 1])
    bas = (hauteur > 0.15) & (hauteur < 0.15 + 0.052 * distance)
    assert bas.sum() == 0
    # ces points ne sont pas perdus : ramenés au sol, ils servent encore à effacer
    assert (np.abs(hauteur) < 1e-9).sum() > 1000


def test_portee_et_un_point_par_cube(droit):
    filtre = nuages.filtrer_capteur(droit, HAUTEUR, portee=6.0)
    assert np.hypot(filtre[:, 0], filtre[:, 1]).max() <= 6.0
    allege = nuages.filtrer_capteur(droit, HAUTEUR, pas=0.05)
    assert 0.3 * len(droit) < len(allege) < 0.9 * len(droit)
    cubes = np.floor(allege / 0.05).astype(int)
    assert len(np.unique(cubes, axis=0)) == len(allege)


def test_sans_filtre_rien_ne_change_sauf_les_points_absurdes():
    points = np.array([[1.0, 0.0, -1.0], [2.0, 1.0, 0.2], [0.05, 0.0, 0.0],
                       [3.0, 0.0, -2.5], [1.0, 1.0, 4.0]])
    filtre = nuages.filtrer_capteur(points, HAUTEUR)
    assert filtre.tolist() == points[:3].tolist()        # sous le sol et au plafond : retirés
    assert len(nuages.filtrer_capteur(np.zeros((0, 3)), HAUTEUR, pas=0.05)) == 0
