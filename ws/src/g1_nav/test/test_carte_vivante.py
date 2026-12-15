"""
Tests de la carte vivante (g1_nav/carte_vivante.py), sans ROS.

La carte du lieu corrigée par ce que le robot voit (correction du 15/12/2026, après la séance 3
sur le vrai robot). La règle 2 (« le LiDAR voit le sol ») est désactivée par défaut depuis la
relecture du même jour : ses tests l'activent (fixture carte_sol).

Les derniers tests rejouent les mesures réelles du 14/12/2026 (donnees/
seance_2026_12_14_carte_et_nuages.npz) : la carte du lieu avant son nettoyage à la main, et dix
mesures du LiDAR du robot, immobile près de l'accueil.

  python3 -m pytest ~/robot-g1/ws/src/g1_nav/test/test_carte_vivante.py -v
"""
import math
from pathlib import Path

from g1_nav import nuages
from g1_nav.carte_vivante import (CarteVivante, elargir, etiqueter, message_etat, REGLAGES,
                                  SUJET_CARTE)
import numpy as np
import pytest

DONNEES = Path(__file__).resolve().parent / 'donnees'
RES = 0.05
AVEC_SOL = {'ecarter_par_le_sol': True}      # la règle 2, désactivée par défaut
RAYON_PLANIFICATEUR = 0.35                   # robot_radius de la carte de coût globale


def carte_vide(largeur=120, hauteur=80):
    """6 × 4 m, origine (0 ; 0), tout libre."""
    return np.zeros((hauteur, largeur), dtype=np.int8)


def poser(carte, x0, y0, x1, y1, valeur=100):
    """Remplit le rectangle [x0, x1[ × [y0, y1[ (mètres)."""
    carte[int(round(y0 / RES)):int(round(y1 / RES)), int(round(x0 / RES)):int(round(x1 / RES))] \
        = valeur
    return carte


def sol(x0, y0, x1, y1, pas=0.025):
    """Renvoie des points à la hauteur 0 sur le rectangle, un tous les pas mètres."""
    xs, ys = np.meshgrid(np.arange(x0, x1, pas), np.arange(y0, y1, pas))
    return np.column_stack([xs.ravel(), ys.ravel(), np.zeros(xs.size)])


def grille_d_essai():
    """Un mur (120 cases), une table (300 cases) et une tache de 9 cases au milieu du passage."""
    grille = carte_vide()
    poser(grille, 0.0, 3.9, 6.0, 4.0)        # mur du haut : 120 × 2 cases
    poser(grille, 4.0, 1.0, 5.0, 1.75)       # table : 20 × 15 cases
    poser(grille, 2.0, 2.0, 2.15, 2.15)      # tache : 3 × 3 cases
    return grille


@pytest.fixture
def carte():
    """La carte d'essai, avec les réglages par défaut (règle 2 désactivée)."""
    return CarteVivante(grille_d_essai(), RES, (0.0, 0.0))


@pytest.fixture
def carte_sol():
    """La carte d'essai, avec la règle 2 (« le LiDAR voit le sol »)."""
    return CarteVivante(grille_d_essai(), RES, (0.0, 0.0), AVEC_SOL)


def largeur_du_passage(corrigee, ligne):
    """Plus longue suite de cases libres d'une ligne de mur, en mètres."""
    plus_longue = suite = 0
    for libre in (corrigee[ligne, :] < 65).tolist():
        suite = suite + 1 if libre else 0
        plus_longue = max(plus_longue, suite)
    return plus_longue * RES


def test_etiqueter_et_elargir():
    occupe = np.zeros((6, 8), dtype=bool)
    occupe[1, 1] = occupe[2, 2] = True       # deux cases qui se touchent par un coin : un groupe
    occupe[4, 6] = True
    etiquettes, tailles = etiqueter(occupe)
    assert etiquettes[1, 1] == etiquettes[2, 2] != 0
    assert etiquettes[4, 6] not in (0, etiquettes[1, 1])
    assert sorted(tailles.tolist()) == [0, 1, 2] and tailles[0] == 0
    larges = elargir(etiquettes)
    assert larges[0, 0] == etiquettes[1, 1] and larges[3, 3] == etiquettes[1, 1]
    assert larges[5, 7] == etiquettes[4, 6] and larges[0, 7] == 0
    assert (larges[occupe] == etiquettes[occupe]).all()


def test_sans_correction_la_carte_est_celle_du_lieu(carte):
    assert (carte.carte(0.0) == carte.origine_carte).all()
    resume = carte.resume(0.0)
    assert resume == {'version': 1, 'cases_ignorees': 0, 'taches_ecartees': 0, 'cases_taches': 0,
                      'cases_robot': 0, 'cases_points': 0, 'sol_vu': False, 'regle_sol': False}
    assert message_etat(resume) == 'Rien à corriger sur la carte en ce moment.'
    assert len(carte.tailles) - 1 == 3 and int(carte.petite.sum()) == 1
    assert SUJET_CARTE == '/carte_vivante'


def test_valeurs_inconnues_gardees():
    grille = carte_vide()
    grille[:5, :] = -1
    poser(grille, 1.0, 1.0, 1.1, 1.1)
    c = CarteVivante(grille, RES, (0.0, 0.0))
    c.noter_robot(1.05, 1.05, 0.0)
    corrigee = c.carte(1.0)
    assert (corrigee[:5, :] == -1).all() and (corrigee[5:, :] == 0).all()
    assert corrigee.dtype == np.int8 and corrigee.shape == grille.shape


# ------------------------------------------------------- règle 1 : là où le robot se tient

def test_le_robot_pres_d_une_table_le_depart_est_libre(carte):
    """Séance du 14/12 : à 35 cm d'une table de la carte, le calcul du chemin était refusé."""
    x, y = 3.70, 1.40                        # à 30 cm du bord gauche de la table (x = 4)
    assert carte.distance_obstacle(x, y) == pytest.approx(0.325, abs=0.03)
    assert carte.noter_robot(x, y, 10.0) is None
    corrigee = carte.carte(10.0)
    rayon_planificateur = RAYON_PLANIFICATEUR
    lignes, colonnes = np.nonzero(corrigee >= 65)
    xs, ys = (colonnes + 0.5) * RES, (lignes + 0.5) * RES
    # plus aucun obstacle de la carte à moins de 0,35 m du centre de la case du robot
    cx = (math.floor(x / RES) + 0.5) * RES
    cy = (math.floor(y / RES) + 0.5) * RES
    assert np.hypot(xs - cx, ys - cy).min() > rayon_planificateur
    # le reste de la table est toujours là
    assert corrigee[int(1.4 / RES), int(4.5 / RES)] == 100
    assert 0 < carte.resume(10.0)['cases_robot'] < 60
    assert 'tout près d\'un obstacle' in message_etat(carte.resume(10.0))


def test_un_gros_obstacle_revient_des_que_le_robot_s_eloigne(carte):
    """Relecture du 15/12 : pas de trace sur les murs ni les tables, le disque suit le robot."""
    carte.noter_robot(3.70, 1.40, 10.0)
    assert carte.resume(10.0)['cases_robot'] > 0
    carte.noter_robot(3.30, 1.40, 11.0)                  # 40 cm plus loin, une seconde après
    assert carte.resume(11.0)['cases_robot'] == 0
    assert (carte.carte(11.0) == carte.origine_carte).all()


def test_la_trace_du_robot_sur_une_petite_tache_s_efface(carte):
    """Une petite tache reste ignorée duree_trace_s après le passage du robot, pas plus."""
    carte.noter_robot(1.80, 2.07, 10.0)                  # à 20 cm de la tache de 9 cases
    assert carte.resume(10.0)['cases_robot'] == 9
    carte.noter_robot(1.20, 2.07, 12.0)                  # reparti : 0,3 m/s
    duree = REGLAGES['duree_trace_s']
    assert carte.resume(10.0 + duree - 0.1)['cases_robot'] == 9
    assert (carte.carte(10.0 + duree - 0.1)[40:43, 40:43] == 0).all()
    assert carte.resume(10.0 + duree + 0.1)['cases_robot'] == 0
    assert (carte.carte(10.0 + duree + 0.1) == carte.origine_carte).all()


def test_le_disque_n_ouvre_pas_un_mur():
    """Robot à 25 cm d'un mur fin : le trou fait moins de 0,70 m, aucun chemin n'y passe."""
    grille = poser(carte_vide(), 0.0, 2.0, 6.0, 2.05)        # une seule case d'épaisseur
    c = CarteVivante(grille, RES, (0.0, 0.0))
    c.noter_robot(3.0, 1.75, 0.0)
    assert 0 < largeur_du_passage(c.carte(0.0), int(2.0 / RES)) < 2 * RAYON_PLANIFICATEUR


def test_longer_un_mur_fin_n_y_ouvre_pas_de_passage():
    """
    Relecture du 15/12 : la trace de 20 s, additionnée le long d'un mur, l'ouvrait sur 4 m.

    Le robot longe un mur d'une case d'épaisseur, à 25 cm, à 0,5 m/s : à chaque instant, le trou
    reste plus étroit que le robot (0,70 m), et le mur est entier derrière lui.
    """
    grille = poser(carte_vide(), 0.0, 2.0, 6.0, 2.05)
    c = CarteVivante(grille, RES, (0.0, 0.0))
    ligne = int(2.0 / RES)
    for pas in range(41):                                # 4 m, une position tous les 10 cm
        x, instant = 1.0 + 0.1 * pas, 0.2 * pas
        assert c.noter_robot(x, 1.75, instant) is None
        corrigee = c.carte(instant)
        assert largeur_du_passage(corrigee, ligne) < 2 * RAYON_PLANIFICATEUR
        ouvertes = np.nonzero(corrigee[ligne, :] < 65)[0]
        assert ((ouvertes + 0.5) * RES > x - 0.45).all()         # rien d'ouvert derrière lui
    c.robot_inconnu()
    assert (c.carte(8.2) == c.origine_carte).all()


def test_position_perdue_le_disque_se_referme(carte):
    """Position inconnue ou périmée : plus rien n'est ignoré « là où le robot se tient »."""
    carte.noter_robot(3.70, 1.40, 10.0)
    carte.robot_inconnu()
    assert carte.resume(10.5)['cases_robot'] == 0
    assert (carte.carte(10.5) == carte.origine_carte).all()
    assert carte.noter_robot(3.72, 1.40, 11.0) is None           # retrouvée au même endroit
    assert carte.resume(11.0)['cases_robot'] > 0


def test_saut_de_position_tout_est_oublie(carte_sol):
    carte = carte_sol
    carte.noter_robot(1.80, 2.07, 10.0)
    carte.noter_robot(1.20, 2.07, 12.0)
    assert carte.resume(12.0)['cases_robot'] == 9                # la trace sur la tache
    # 14/12 à 14 h 27 : la position du repérage d'Unitree a filé de 7,7 m en 25 s
    assert carte.noter_robot(5.0, 3.0, 12.5) == 'saut'
    assert carte.resume(12.5)['cases_robot'] == 0
    assert carte.noter_robot(5.05, 3.0, 13.0) is None
    for i in range(6):
        carte.noter_nuage(sol(1.9, 1.9, 2.3, 2.3), (1.0, 2.0), 13.0 + i)
    assert carte.resume(19.0)['taches_ecartees'] == 1
    carte.noter_robot(5.05, 3.0, 19.0)
    assert carte.noter_robot(0.5, 3.0, 19.5) == 'saut'
    assert carte.resume(19.5)['taches_ecartees'] == 0


def test_saut_court_mais_trop_rapide(carte):
    """
    Relecture du 15/12 : un repérage qui dérive par sauts de moins de 1 m passait inaperçu.

    Plus de 0,3 m à plus de 1,5 m/s : ce n'est pas le robot qui marche, c'est le repérage.
    """
    carte.noter_robot(1.80, 2.07, 10.0)
    assert carte.noter_robot(1.70, 2.07, 10.2) is None           # 0,5 m/s : il marche
    assert carte.noter_robot(1.45, 2.07, 10.4) is None           # 1,25 m/s sur 25 cm : toléré
    assert carte.resume(10.4)['cases_robot'] == 9
    assert carte.noter_robot(2.05, 2.60, 10.6) == 'saut'         # 80 cm en 0,2 s
    assert carte.resume(10.6)['cases_robot'] == 0                # la trace est oubliée
    # la même distance en deux secondes : une marche normale, après une pause des mesures
    assert carte.noter_robot(2.45, 2.60, 11.0) is None
    assert carte.noter_robot(3.05, 2.60, 13.0) is None


def test_position_invalide_ignoree(carte):
    assert carte.noter_robot(math.nan, 1.0, 0.0) is None
    assert carte.noter_robot(-50.0, -50.0, 0.0) is None          # hors de la carte
    assert carte.resume(0.0)['cases_robot'] == 0


# ------------------------------------------------------- règle 2 : là où le LiDAR voit le sol

def test_tache_ecartee_quand_le_lidar_voit_le_sol(carte_sol):
    carte = carte_sol
    robot = (1.0, 2.0)
    for i in range(REGLAGES['observations_min'] - 1):
        assert carte.noter_nuage(sol(1.9, 1.9, 2.3, 2.3), robot, float(i)) == []
    assert (carte.carte(5.0) == carte.origine_carte).all()
    (evenement,) = carte.noter_nuage(sol(1.9, 1.9, 2.3, 2.3), robot, 5.0)
    assert evenement[0] == 'ecartee' and carte.tailles[evenement[1]] == 9
    assert carte.centre(evenement[1]) == pytest.approx((2.075, 2.075))
    corrigee = carte.carte(5.0)
    assert (corrigee[40:43, 40:43] == 0).all()
    assert int((corrigee != carte.origine_carte).sum()) == 9
    resume = carte.resume(5.0)
    assert resume['taches_ecartees'] == 1 and resume['cases_taches'] == 9 and resume['sol_vu']
    assert '1 tache de la carte écartée' in message_etat(resume)
    # elle reste écartée ensuite, sans nouvelle mesure
    assert carte.resume(500.0)['taches_ecartees'] == 1 and not carte.resume(500.0)['sol_vu']


def test_tache_gardee_si_le_lidar_y_voit_un_obstacle(carte_sol):
    carte = carte_sol
    """Une chaise : le LiDAR voit le sol dessous, mais aussi l'assise, à 45 cm."""
    assise = np.array([[2.05, 2.05, 0.45]])
    for i in range(12):
        points = np.vstack([sol(1.9, 1.9, 2.3, 2.3), assise])
        assert carte.noter_nuage(points, (1.0, 2.0), float(i)) == []
    assert carte.resume(12.0)['taches_ecartees'] == 0


def test_obstacle_vu_a_une_case_de_la_tache_la_garde(carte_sol):
    carte = carte_sol
    a_cote = np.array([[2.17, 2.05, 0.8]])        # dans la case voisine
    for i in range(12):
        carte.noter_nuage(np.vstack([sol(1.9, 1.9, 2.3, 2.3), a_cote]), (1.0, 2.0), float(i))
    assert carte.resume(12.0)['taches_ecartees'] == 0


def test_sol_vu_sur_trop_peu_de_cases(carte_sol):
    carte = carte_sol
    """Le sol vu sur 2 cases sur 9 seulement : pas assez pour écarter la tache."""
    for i in range(12):
        carte.noter_nuage(sol(2.0, 2.0, 2.1, 2.05), (1.0, 2.0), float(i))
    assert carte.resume(12.0)['taches_ecartees'] == 0


def test_regle_du_sol_desactivee_par_defaut(carte):
    """
    Relecture du 15/12 : un objet bas passe pour du sol, la règle l'effacerait de la carte.

    Dans /points, tout ce qui est plus bas que 15 cm + 5,2 cm par mètre est ramené à la hauteur
    0 : un carton de 12 cm posé là où la carte a une tache donne exactement ces mesures.
    """
    assert REGLAGES['ecarter_par_le_sol'] is False
    for i in range(20):
        assert carte.noter_nuage(sol(1.9, 1.9, 2.3, 2.3), (1.0, 2.0), float(i)) == []
    assert (carte.carte(20.0) == carte.origine_carte).all()
    resume = carte.resume(20.0)
    assert resume['taches_ecartees'] == 0 and resume['regle_sol'] is False


def test_tache_retablie_des_qu_un_obstacle_y_revient(carte_sol):
    carte = carte_sol
    for i in range(5):
        carte.noter_nuage(sol(1.9, 1.9, 2.3, 2.3), (1.0, 2.0), float(i))
    assert carte.resume(5.0)['taches_ecartees'] == 1 and carte.resume(5.0)['regle_sol'] is True
    obstacle = np.array([[2.05, 2.05, 0.9], [2.1, 2.1, 1.2]])
    (evenement,) = carte.noter_nuage(obstacle, (1.0, 2.0), 6.0)      # une seule mesure suffit
    assert evenement[0] == 'retablie'
    assert (carte.carte(7.0) == carte.origine_carte).all()
    # et rien ne l'écarte de nouveau avant delai_apres_obstacle_s, même si le sol est revu
    delai = REGLAGES['delai_apres_obstacle_s']
    for i in range(40):
        assert carte.noter_nuage(sol(1.9, 1.9, 2.3, 2.3), (1.0, 2.0), 7.0 + i) == []
    assert 6.0 + delai > 47.0
    (evenement,) = carte.noter_nuage(sol(1.9, 1.9, 2.3, 2.3), (1.0, 2.0), 6.0 + delai + 0.5)
    assert evenement[0] == 'ecartee'


def test_obstacle_fin_vu_une_mesure_sur_quatre(carte_sol):
    """
    Relecture du 15/12 : un pied de panneau, touché par le LiDAR une mesure sur quatre.

    Avant : les mesures « sol seul » remettaient le compte à zéro, la tache était écartée et ne
    revenait jamais. Maintenant : tant qu'il est revu de temps en temps, elle reste.
    """
    carte = carte_sol
    pied = np.array([[2.07, 2.07, 0.6]])
    for i in range(240):                                 # deux minutes à 2 mesures par seconde
        points = sol(1.9, 1.9, 2.3, 2.3)
        if i % 4 == 0:
            points = np.vstack([points, pied])
        assert carte.noter_nuage(points, (1.0, 2.0), 0.5 * i) == []
    assert carte.resume(120.0)['taches_ecartees'] == 0


def test_les_grands_obstacles_ne_sont_jamais_ecartes(carte_sol):
    carte = carte_sol
    """Le sol « vu » sur toute la table et tout le mur (verre, repérage faux) : ils restent."""
    partout = sol(0.0, 0.0, 6.0, 4.0, pas=0.05)
    for i in range(20):
        carte.noter_nuage(partout, (3.0, 2.5), float(i))
    corrigee = carte.carte(20.0)
    assert (corrigee[20:35, 80:100] == 100).all()         # la table
    assert (corrigee[78:80, :] == 100).all()              # le mur
    assert carte.resume(20.0)['cases_taches'] == 9        # seule la tache est partie


def test_points_trop_loin_ignores(carte_sol):
    carte = carte_sol
    """Au-delà de 3,5 m, le relais ramène au sol des objets de 30 cm : on ne s'y fie pas."""
    for i in range(12):
        carte.noter_nuage(sol(1.9, 1.9, 2.3, 2.3), (5.9, 2.0), float(i))
    assert carte.resume(12.0)['taches_ecartees'] == 0


def test_points_ni_sol_ni_obstacle_et_hors_carte(carte_sol):
    carte = carte_sol
    entre_deux = sol(1.9, 1.9, 2.3, 2.3) + (0.0, 0.0, 0.10)       # 10 cm : ni sol ni obstacle
    dehors = np.array([[-3.0, 2.0, 0.0], [9.0, 9.0, 1.0], [2.0, -0.2, 0.0]])
    for i in range(12):
        assert carte.noter_nuage(np.vstack([entre_deux, dehors]), (1.0, 2.0), float(i)) == []
    assert carte.noter_nuage(np.zeros((0, 3)), (1.0, 2.0), 13.0) == []
    assert carte.resume(13.0)['taches_ecartees'] == 0


# ---------------------------------------------------------------- règle 3 : les points placés

def test_points_places_degages(carte):
    proches = carte.noter_points([('milieu', 3.0, 3.0), ('pres_de_la_table', 3.75, 1.4),
                                  ('pres_du_mur', 1.0, 3.65), ('dehors', -20.0, 0.0)])
    assert sorted(nom for nom, _ in proches) == ['pres_de_la_table', 'pres_du_mur']
    assert all(distance == pytest.approx(0.275, abs=0.03) for _, distance in proches)
    corrigee = carte.carte(0.0)
    assert corrigee[int(1.4 / RES), int(4.05 / RES)] == 0          # bord de la table dégagé
    assert corrigee[int(1.4 / RES), int(4.5 / RES)] == 100         # pas son milieu
    resume = carte.resume(0.0)
    assert resume['cases_points'] > 0 and resume['cases_ignorees'] == resume['cases_points']
    # reste vrai sans limite de temps, et après un saut de position
    carte.noter_robot(1.0, 1.0, 0.0)
    carte.noter_robot(5.0, 3.0, 1.0)
    assert carte.resume(1e6)['cases_points'] == resume['cases_points']


def test_point_trop_pres_d_un_mur_non_degage(carte):
    """
    Relecture du 15/12 : à 10 cm d'un mur fin, le disque y ouvrait un passage, pour toujours.

    À moins de distance_min_mur (centre de la case), le mur reste entier ; une petite tache à
    côté du même point est dégagée quand même, et le point est signalé.
    """
    grille = grille_d_essai()
    poser(grille, 1.2, 3.6, 1.3, 3.7)                    # petite tache de 4 cases, près du point
    c = CarteVivante(grille, RES, (0.0, 0.0))
    proches = c.noter_points([('colle_au_mur', 1.0, 3.75), ('a_30_cm', 3.0, 3.60)])
    assert [nom for nom, _ in c.points_pres_d_un_mur] == ['colle_au_mur']
    assert c.points_pres_d_un_mur[0][1] == pytest.approx(0.175, abs=0.03)
    assert sorted(nom for nom, _ in proches) == ['a_30_cm', 'colle_au_mur']
    corrigee = c.carte(0.0)
    assert (corrigee[78:80, :40] == 100).all()           # le mur est entier près du premier
    assert (corrigee[72:74, 24:26] == 0).all()           # la petite tache, elle, est dégagée
    # autour du second (à 32,5 cm du centre des cases du mur), le mur est ouvert, mais sur
    # moins que la largeur du robot : aucun chemin n'y passe
    assert 0 < largeur_du_passage(corrigee, 78) < 2 * RAYON_PLANIFICATEUR
    assert REGLAGES['distance_min_mur'] < REGLAGES['rayon_libre']


# ---------------------------------------------------------------- mesures réelles du 14/12/2026

def test_mesures_reelles_du_14_12_avec_la_regle_du_sol():
    """
    La carte d'avant le nettoyage à la main, et dix mesures du LiDAR du vrai robot (règle 2).

    Le 14/12, six taches (43 cases) ont été gommées à la main pour que « Y aller » marche. Avec
    cinq mesures (2,5 s), le LiDAR écarte les cinq qu'il voit, et rien d'autre ; la sixième, à
    0,5 m du robot (là où le LiDAR, dans la tête, ne voit pas le sol), ne gêne plus le départ.
    """
    d = np.load(DONNEES / 'seance_2026_12_14_carte_et_nuages.npz')
    carte = CarteVivante(d['carte'], float(d['resolution']), d['origine'], AVEC_SOL)
    pose = d['pose']
    m_carte_lidar = nuages.matrice_sol(pose) @ nuages.matrice(z=float(d['hauteur_lidar']))
    gommees = d['gommees']
    groupes_gommes = set(carte.etiquettes[gommees].tolist())
    assert len(groupes_gommes) == 6 and int(gommees.sum()) == 43
    debut = 0
    evenements = []
    for i, taille in enumerate(d['tailles'].tolist()):
        points = nuages.appliquer(m_carte_lidar, d['nuages'][debut:debut + taille])
        debut += taille
        evenements += carte.noter_nuage(points, pose[:2], 0.5 * i)
        if i == 3:
            assert evenements == []                       # pas avant la cinquième mesure
    assert all(genre == 'ecartee' for genre, _ in evenements)
    ecartes = {numero for _, numero in evenements}
    assert ecartes < groupes_gommes and len(ecartes) == 5
    (restant,) = groupes_gommes - ecartes
    assert math.dist(carte.centre(restant), pose[:2]) < 0.6
    # aucun mur, aucune table n'a bougé : les seules cases retirées sont des cases gommées
    corrigee = carte.carte(5.0)
    retirees = (d['carte'] >= 65) & (corrigee < 65)
    assert int(retirees.sum()) == 39 and not (retirees & ~gommees).any()
    # le départ : plus aucun obstacle de la carte à moins de 0,35 m du robot
    carte.noter_robot(pose[0], pose[1], 5.0)
    lignes, colonnes = np.nonzero(carte.carte(5.0) >= 65)
    xs = d['origine'][0] + (colonnes + 0.5) * float(d['resolution'])
    ys = d['origine'][1] + (lignes + 0.5) * float(d['resolution'])
    assert np.hypot(xs - pose[0], ys - pose[1]).min() > 0.35


def test_mesures_reelles_du_14_12_reglages_par_defaut():
    """
    Les mêmes mesures avec les réglages livrés (règle 2 désactivée) : le LiDAR ne retire rien.

    À cette position, l'obstacle de la carte le plus proche est à 0,43 m : le robot n'a rien à
    ignorer non plus, la carte donnée au calcul du chemin est celle du lieu.
    """
    d = np.load(DONNEES / 'seance_2026_12_14_carte_et_nuages.npz')
    carte = CarteVivante(d['carte'], float(d['resolution']), d['origine'])
    pose = d['pose']
    m_carte_lidar = nuages.matrice_sol(pose) @ nuages.matrice(z=float(d['hauteur_lidar']))
    debut = 0
    for i, taille in enumerate(d['tailles'].tolist()):
        points = nuages.appliquer(m_carte_lidar, d['nuages'][debut:debut + taille])
        debut += taille
        assert carte.noter_nuage(points, pose[:2], 0.5 * i) == []
        assert carte.noter_robot(pose[0], pose[1], 0.5 * i) is None
    assert carte.distance_obstacle(pose[0], pose[1]) == pytest.approx(0.43, abs=0.02)
    assert (carte.carte(5.0) == d['carte']).all()
    assert carte.resume(5.0)['cases_ignorees'] == 0
    # le robot avance vers la tache qui gênait le départ : ignorée tant qu'il est là
    restante = [n for n in set(carte.etiquettes[d['gommees']].tolist())
                if math.dist(carte.centre(n), pose[:2]) < 0.6]
    (numero,) = restante
    x, y = carte.centre(numero)
    carte.noter_robot(pose[0] + 0.4 * (x - pose[0]), pose[1] + 0.4 * (y - pose[1]), 6.0)
    corrigee = carte.carte(6.0)
    assert (corrigee[carte.etiquettes == numero] == 0).all()
    changees = corrigee != d['carte']
    assert not (changees & (carte.etiquettes != numero)).any()
