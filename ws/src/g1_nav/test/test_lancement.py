"""
Tests de launch/navigation.launch.py : arguments du contrat et nœuds lancés.

Arguments de la section 4.5 du plan, et nœuds lancés selon simu et moteur. Rien n'est lancé :
on regarde seulement la liste des actions.

Il faut les paquets launch de ROS 2 (source ~/robot-g1/setup/env.sh) ; sinon les tests sont
sautés.

  python3 -m pytest ~/robot-g1/ws/src/g1_nav/test/test_lancement.py -v
"""
import importlib.util
from pathlib import Path

from atelier import RACINE
from atelier.lieu import copier_lieu
import pytest
import yaml

pytest.importorskip('launch_ros')
from launch import LaunchContext  # noqa: E402
from launch.actions import DeclareLaunchArgument, LogInfo  # noqa: E402
from launch_ros.actions import Node  # noqa: E402

PAQUET = Path(__file__).resolve().parent.parent


@pytest.fixture
def lancement(monkeypatch):
    spec = importlib.util.spec_from_file_location(
        'navigation_launch', PAQUET / 'launch' / 'navigation.launch.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    # Les réglages sont lus dans les sources, sans avoir besoin de compiler g1_nav
    monkeypatch.setattr(module, 'get_package_share_directory', lambda paquet: str(PAQUET))
    return module


@pytest.fixture
def dossier(tmp_path):
    from atelier.monde import generer
    dossier = copier_lieu(RACINE / 'lieux' / 'demo', tmp_path / 'demo')
    generer(dossier, 'rdc')
    return dossier


def actions(module, lieu, etage='rdc', simu='true', moteur='nav2', localisation='', pont='auto',
            nuage='', vitesse_max='', personnes=None, course=None, marche=None):
    contexte = LaunchContext()
    contexte.launch_configurations.update(
        {'lieu': str(lieu), 'etage': etage, 'simu': simu, 'moteur': moteur,
         'localisation': localisation, 'pont': pont, 'nuage': nuage, 'vitesse_max': vitesse_max})
    if personnes is not None:
        contexte.launch_configurations['personnes'] = personnes
    if course is not None:          # vague 7 ; absent : comme avant (défaut G1_COURSE ou auto)
        contexte.launch_configurations['course'] = course
    if marche is not None:          # 16/12/2026 ; absent : défaut G1_MARCHE ou droite
        contexte.launch_configurations['marche'] = marche
    return module._lancer(contexte)


def noeuds(liste):
    """Nœuds lancés, rangés par nom (ou par exécutable s'ils n'ont pas de name=)."""
    return {a._Node__node_name or a._Node__node_executable: a
            for a in liste if isinstance(a, Node)}


def parametres(noeud):
    """Dictionnaires de paramètres d'un nœud, fusionnés (les fichiers sont ignorés)."""
    fusion = {}
    for p in noeud._Node__parameters:
        if isinstance(p, dict):
            fusion.update({str(k[0].text if isinstance(k, tuple) else k): v for k, v in p.items()})
    return fusion


def texte(valeur):
    """Valeur de paramètre : chaîne simple, liste de substitutions, ou fichier de paramètres."""
    if isinstance(valeur, str):
        return valeur
    if hasattr(valeur, '_ParameterFile__param_file'):
        return texte(valeur._ParameterFile__param_file)
    t = ''.join(getattr(s, 'text', str(s)) for s in valeur)
    # launch_ros range certaines chaînes en YAML (« ...\n...\n ») : on les relit
    return yaml.safe_load(t) if t.endswith('\n...\n') else t


def test_arguments_du_contrat(lancement):
    description = lancement.generate_launch_description()
    arguments = {a.name: a for a in description.entities if isinstance(a, DeclareLaunchArgument)}
    # sections 4.5 et 10.7 ; nuage et vitesse_max : ajouts (source du nuage du relais, premiers
    # essais à vitesse réduite)
    assert set(arguments) == {'lieu', 'etage', 'simu', 'moteur', 'localisation', 'pont', 'nuage',
                              'vitesse_max', 'personnes', 'course', 'marche'}
    # vague 4 (section 11.4 du plan) : détecteur de personnes au LiDAR, lancé par défaut
    assert texte(arguments['personnes'].default_value) == 'true'
    assert texte(arguments['vitesse_max'].default_value) == ''
    assert texte(arguments['simu'].default_value) == 'false'
    assert texte(arguments['moteur'].default_value) == 'nav2'
    assert {'nav2', 'unitree'} <= set(arguments['moteur'].choices)
    assert texte(arguments['localisation'].default_value) == ''
    assert texte(arguments['pont'].default_value) == 'auto'
    assert set(arguments['pont'].choices) == {'auto', 'true', 'false'}


def test_simulation_avec_nav2(lancement, dossier):
    n = noeuds(actions(lancement, dossier, simu='true', moteur='nav2'))
    for nom in ['map_server', 'filter_mask_server', 'costmap_filter_info_server',
                'lifecycle_manager_carte', 'repere_map_odom', 'controller_server',
                'planner_server', 'behavior_server', 'bt_navigator', 'velocity_smoother',
                'collision_monitor', 'lifecycle_manager_navigation', 'guide']:
        assert nom in n, f'{nom} manque'
    assert 'odom_vers_tf' not in n
    assert texte(parametres(n['map_server'])['yaml_filename']) == \
        str(dossier / 'cartes' / 'rdc.yaml')
    assert texte(parametres(n['filter_mask_server'])['yaml_filename']) == \
        str(dossier / 'cartes' / 'rdc_interdit.yaml')
    fichiers = [p for p in n['controller_server']._Node__parameters if not isinstance(p, dict)]
    assert any('nav2_g1_simu.yaml' in texte(f) for f in fichiers)
    guide = parametres(n['guide'])
    assert texte(guide['moteur']) == 'nav2' and texte(guide['lieu']) == str(dossier)
    assert parametres(n['controller_server'])['use_sim_time'] is True
    # map → odom fixe, identité
    assert [texte(a) for a in n['repere_map_odom']._Node__arguments] == \
        ['--frame-id', 'map', '--child-frame-id', 'odom']
    # Arbre de comportement du guide (nœuds passés à 1,5 m, carte locale vidée chaque seconde)
    arbre = Path(texte(parametres(n['bt_navigator'])['default_nav_through_poses_bt_xml']))
    assert arbre.name == 'naviguer_par_poses.xml' and arbre.is_file()
    # Le Collision Monitor est géré par le lifecycle_manager de la navigation
    gestion = parametres(n['lifecycle_manager_navigation'])
    assert 'collision_monitor' in [texte(nom) for nom in gestion['node_names']]


def test_vrai_robot_avec_moteur_unitree(lancement, dossier):
    n = noeuds(actions(lancement, dossier, simu='false', moteur='unitree'))
    assert {'map_server', 'odom_vers_tf', 'repere_base_lidar', 'guide'} <= set(n)
    # map → odom vient du relais (relocalisation d'Unitree), plus d'identité fixe
    assert 'repere_map_odom' not in n
    for nom in ['controller_server', 'bt_navigator', 'collision_monitor', 'filter_mask_server']:
        assert nom not in n, f'{nom} ne devrait pas être lancé avec moteur:=unitree'
    # sans Nav2, pas de pont (pont:=auto)
    assert 'pont_g1' not in n
    assert texte(parametres(n['guide'])['moteur']) == 'unitree'
    assert parametres(n['guide'])['use_sim_time'] is False


def test_reglages_du_vrai_robot(lancement, dossier):
    n = noeuds(actions(lancement, dossier, simu='false', moteur='nav2'))
    fichiers = [p for p in n['planner_server']._Node__parameters if not isinstance(p, dict)]
    assert any('nav2_g1_reel.yaml' in texte(f) for f in fichiers)


def test_lieu_par_son_id(lancement, dossier, monkeypatch):
    monkeypatch.setenv('ATELIER_LIEUX', str(dossier.parent))
    n = noeuds(actions(lancement, 'demo'))
    assert texte(parametres(n['guide'])['lieu']) == str(dossier)


def test_carte_absente(lancement, tmp_path):
    dossier = copier_lieu(RACINE / 'lieux' / 'demo', tmp_path / 'sans_carte')
    for fichier in (dossier / 'cartes').glob('rdc.*'):
        fichier.unlink()
    with pytest.raises(lancement.ErreurNavigation, match='g1-monde generer'):
        actions(lancement, dossier)
    with pytest.raises(lancement.ErreurNavigation, match="n'existe pas"):
        actions(lancement, tmp_path / 'lieu_absent')


def test_masque_absent_remplace_par_un_masque_vide(lancement, dossier):
    (dossier / 'cartes' / 'rdc_interdit.yaml').unlink()
    liste = actions(lancement, dossier)
    masque = Path(texte(parametres(noeuds(liste)['filter_mask_server'])['yaml_filename']))
    assert masque.is_file() and masque.parent != dossier / 'cartes'
    from atelier.lieu import charger_carte
    info, image = charger_carte(masque)
    assert image.shape == (402, 602) and (image == 254).all()
    messages = [texte(a.msg) for a in liste if isinstance(a, LogInfo)]
    assert any('aucune zone interdite' in m for m in messages)


# ---------------------------------------------------------------- vague 3 : localisation et pont

def _fichiers(noeud):
    return [texte(f) for f in noeud._Node__parameters if not isinstance(f, dict)]


def test_simulation_sans_relais_ni_pont(lancement, dossier):
    n = noeuds(actions(lancement, dossier, simu='true'))
    assert 'repere_map_odom' in n
    for nom in ('odom_vers_tf', 'pont_g1', 'amcl', 'repere_base_lidar'):
        assert nom not in n


def test_repetition_unitree(lancement, dossier):
    """Répétition : temps simulé, relais avec le repère du lieu, pont, réglages du vrai robot."""
    n = noeuds(actions(lancement, dossier, simu='true', localisation='unitree'))
    assert {'odom_vers_tf', 'pont_g1', 'bt_navigator', 'guide'} <= set(n)
    assert 'repere_map_odom' not in n
    # base_link → lidar : publié par g1_sim en répétition
    assert 'repere_base_lidar' not in n
    relais = parametres(n['odom_vers_tf'])
    assert texte(relais['localisation']) == 'unitree'
    assert [float(v) for v in relais['repere_unitree']] == [2.5, 10.0, 0.0]   # départ du robot
    assert texte(relais['carte']) == 'repetition.pcd'
    assert texte(relais['nuage']) == '/unitree/slam_relocation/points'
    assert relais['use_sim_time'] is True
    assert any('nav2_g1_reel.yaml' in f for f in _fichiers(n['controller_server']))
    assert parametres(n['controller_server'])['use_sim_time'] is True
    # le pont compte en temps mural : pas de use_sim_time
    assert 'use_sim_time' not in parametres(n['pont_g1'])


def test_repetition_repere_unitree_tourne(lancement, dossier):
    from atelier.lieu import charger_fiche, enregistrer_fiche, Pose
    fiche = charger_fiche(dossier)
    fiche.etages[0].repere_unitree = Pose(3.0, 9.0, 0.5)
    fiche.carte_unitree = 'rdc_e2e.pcd'
    enregistrer_fiche(fiche)
    n = noeuds(actions(lancement, dossier, localisation='unitree'))
    relais = parametres(n['odom_vers_tf'])
    assert [float(v) for v in relais['repere_unitree']] == [3.0, 9.0, 0.5]
    assert texte(relais['carte']) == 'rdc_e2e.pcd'


def test_robot_unitree(lancement, dossier):
    """Vrai robot : relais, base_link → lidar fixe, pont, sans carte_unitree le relais le dira."""
    liste = actions(lancement, dossier, simu='false')
    n = noeuds(liste)
    assert {'odom_vers_tf', 'repere_base_lidar', 'pont_g1'} <= set(n)
    assert yaml.safe_load(texte(parametres(n['odom_vers_tf'])['carte'])) in ('', None)
    arguments = [texte(a) for a in n['repere_base_lidar']._Node__arguments]
    assert arguments[arguments.index('--z') + 1] == '1.245'
    assert arguments[-4:] == ['--frame-id', 'base_link', '--child-frame-id', 'lidar']
    messages = [texte(a.msg) for a in liste if isinstance(a, LogInfo)]
    assert any('pas de carte_unitree' in m for m in messages)


def test_robot_le_nuage_est_le_lidar_brut(lancement, dossier):
    """
    Sur le vrai robot, le relais lit le LiDAR brut, monté à l'envers, avec ses filtres.

    Séance 3 (14/12/2026) : /unitree/slam_relocation/points n'a que 300 points par mesure et le
    robot ne voyait pas une personne devant lui.
    """
    for localisation in ('unitree', 'amcl'):
        relais = parametres(noeuds(actions(lancement, dossier, simu='false',
                                           localisation=localisation))['odom_vers_tf'])
        assert texte(relais['nuage']) == '/utlidar/cloud_livox_mid360'
        assert texte(relais['points_repere']) == 'capteur'
        pose = [float(v) for v in relais['pose_capteur']]
        assert pose[:3] == [0.0, 0.0, 0.0] and pose[5] == 0.0
        assert pose[3] == pytest.approx(3.14159, abs=1e-4)          # à l'envers : roulis 180°
        assert 0.03 < pose[4] < 0.06                                 # incliné de 2,7°
        assert float(relais['rayon_corps']) == 0.25                  # la tête du robot
        assert 0.2 <= float(relais['rayon_corps']) < 0.4             # sous le cercle d'arrêt
        assert float(relais['portee_nuage']) >= 5.0                  # obstacle_max_range de Nav2
        assert 0.0 < float(relais['pas_nuage']) <= 0.05              # cases de 5 cm des cartes
        assert float(relais['pente_sol']) > 0.0


def test_robot_nuage_donne_a_la_main(lancement, dossier):
    """nuage:= garde la main : un autre sujet est lu tel quel (repère deviné), sans filtre."""
    relais = parametres(noeuds(actions(lancement, dossier, simu='false',
                                       nuage='/unitree/slam_relocation/points'))['odom_vers_tf'])
    assert texte(relais['nuage']) == '/unitree/slam_relocation/points'
    for cle in ('points_repere', 'pose_capteur', 'rayon_corps', 'portee_nuage', 'pente_sol'):
        assert cle not in relais
    # le LiDAR brut donné à la main : mêmes réglages que par défaut
    relais = parametres(noeuds(actions(lancement, dossier, simu='false',
                                       nuage='/utlidar/cloud_livox_mid360'))['odom_vers_tf'])
    assert texte(relais['points_repere']) == 'capteur' and 'pose_capteur' in relais


def test_repetition_le_nuage_ne_change_pas(lancement, dossier):
    """En répétition, le faux service donne un nuage complet dans le repère de la carte."""
    relais = parametres(noeuds(actions(lancement, dossier, simu='true',
                                       localisation='unitree'))['odom_vers_tf'])
    assert texte(relais['nuage']) == '/unitree/slam_relocation/points'
    for cle in ('points_repere', 'pose_capteur', 'rayon_corps'):
        assert cle not in relais


def test_amcl_en_repetition(lancement, dossier):
    n = noeuds(actions(lancement, dossier, simu='true', localisation='amcl'))
    assert {'odom_vers_tf', 'nuage_vers_scan', 'amcl', 'lifecycle_manager_localisation',
            'pont_g1'} <= set(n)
    relais = parametres(n['odom_vers_tf'])
    assert texte(relais['localisation']) == 'amcl'
    assert texte(relais['nuage']) == '/g1_jumeau/points'
    assert texte(relais['points_repere']) == 'capteur'
    scan = parametres(n['nuage_vers_scan'])
    assert (scan['min_height'], scan['max_height']) == (0.1, 1.5)
    assert texte(scan['target_frame']) == 'base_link'
    assert dict((texte(a), texte(b)) for a, b in n['nuage_vers_scan']._Node__remappings) == \
        {'cloud_in': '/points', 'scan': '/scan'}
    assert any(f.endswith('amcl_g1.yaml') and Path(f).is_file() for f in _fichiers(n['amcl']))
    gestion = parametres(n['lifecycle_manager_localisation'])
    assert [texte(x) for x in gestion['node_names']] == ['amcl']


def test_externe(lancement, dossier):
    n = noeuds(actions(lancement, dossier, simu='true', localisation='externe', pont='true'))
    for nom in ('odom_vers_tf', 'repere_map_odom', 'amcl'):
        assert nom not in n
    assert 'pont_g1' in n


def test_pont_force(lancement, dossier):
    assert 'pont_g1' not in noeuds(actions(lancement, dossier, localisation='unitree',
                                           pont='false'))
    assert 'pont_g1' in noeuds(actions(lancement, dossier, localisation='simu', pont='true'))


def test_pont_absent(lancement, dossier, monkeypatch):
    monkeypatch.setattr(lancement, 'partage', lambda paquet: None)
    with pytest.raises(lancement.ErreurNavigation, match='g1_bridge'):
        actions(lancement, dossier, localisation='unitree')
    # sans pont, rien ne manque
    assert 'odom_vers_tf' in noeuds(actions(lancement, dossier, localisation='unitree',
                                            pont='false'))


@pytest.mark.parametrize('localisation, simu, message', [
    ('gps', 'true', 'inconnue'), ('simu', 'false', 'simu:=true')])
def test_localisation_refusee(lancement, dossier, localisation, simu, message):
    with pytest.raises(lancement.ErreurNavigation, match=message):
        actions(lancement, dossier, simu=simu, localisation=localisation)


def test_vitesse_reduite(lancement, dossier):
    """vitesse_max:=0.2 : plafonds du pont abaissés dans la même proportion (premiers essais)."""
    sans = parametres(noeuds(actions(lancement, dossier, localisation='unitree'))['pont_g1'])
    assert not {'vx_max', 'vy_max', 'wz_max'} & set(sans)      # ceux de config/pont.yaml
    pont = noeuds(actions(lancement, dossier, localisation='unitree',
                          vitesse_max='0.2'))['pont_g1']
    assert {k: parametres(pont)[k] for k in ('vx_max', 'vy_max', 'wz_max')} == {
        'vx_max': 0.2, 'vy_max': 0.125, 'wz_max': 0.3}
    assert lancement.plafonds_pont('0,25') == {'vx_max': 0.25, 'vy_max': 0.156, 'wz_max': 0.375}
    assert lancement.plafonds_pont('0.4') == {'vx_max': 0.4, 'vy_max': 0.25, 'wz_max': 0.6}
    assert lancement.plafonds_pont(' ') is None


@pytest.mark.parametrize('valeur', ['0', '-0.1', '0.5', '1e9', 'nan', 'inf', 'vite', '0.15',
                                    '0,1', '0.199'])
def test_vitesse_reduite_refusee(lancement, dossier, valeur):
    """Jamais au-delà des plafonds du contrat, jamais nulle, négative, illisible ou sous 0,2."""
    with pytest.raises(lancement.ErreurNavigation, match='vitesse_max'):
        actions(lancement, dossier, localisation='unitree', vitesse_max=valeur)


def test_vitesse_sous_0_2_refusee_avec_le_message_du_contrat(lancement):
    from atelier.lieu.robot import MESSAGE_VITESSE_MAX_BASSE
    with pytest.raises(lancement.ErreurNavigation, match=MESSAGE_VITESSE_MAX_BASSE):
        lancement.plafonds_pont('0.15')
    assert lancement.plafonds_pont('0.2')['vx_max'] == 0.2


def test_vitesse_reduite_aussi_pour_nav2(lancement, dossier):
    """Vague 5 (section 12.6) : vitesse_max:=0.25 baisse aussi le contrôleur et le lisseur."""
    liste = actions(lancement, dossier, localisation='unitree', vitesse_max='0.25',
                    marche='droite')
    n = noeuds(liste)
    controleur = parametres(n['controller_server'])
    assert {k: controleur[k] for k in ('FollowPath.vx_max', 'FollowPath.vy_max',
                                       'FollowPath.wz_max')} == {
        'FollowPath.vx_max': 0.25, 'FollowPath.vy_max': 0.0, 'FollowPath.wz_max': 0.375}
    # 16/12/2026 : le pivot sur place de la marche droite baisse comme wz_max
    assert controleur['FollowPath.rotate_to_heading_angular_vel'] == 0.375
    # marche par défaut (diagonale) : le pas de côté vaut la moitié de la vitesse d'avance
    defaut = parametres(noeuds(actions(lancement, dossier, localisation='unitree',
                                       vitesse_max='0.25'))['controller_server'])
    assert defaut['FollowPath.vx_max'] == 0.25 and defaut['FollowPath.vy_max'] == 0.125
    # 16/12/2026 : marche droite, vy_max 0 dans le fichier ; le lisseur garde son plafond
    lisseur = parametres(n['velocity_smoother'])
    assert list(lisseur['max_velocity']) == [0.25, 0.125, 0.375]       # launch_ros : un tuple
    assert list(lisseur['min_velocity']) == [0.0, -0.125, -0.375]
    guide = parametres(n['guide'])
    assert guide['vitesse_max_nav2'] == pytest.approx(0.25)
    assert guide['pourcentage_min'] == pytest.approx(80.0)      # 0,2 m/s sur 0,25
    # sans vitesse_max : rien d'ajouté, les fichiers de réglages font foi
    n = noeuds(actions(lancement, dossier, localisation='unitree'))
    assert 'FollowPath.vx_max' not in parametres(n['controller_server'])
    assert 'max_velocity' not in parametres(n['velocity_smoother'])
    # sans pont (simulation) : vitesse_max ignorée, comme avant
    liste = actions(lancement, dossier, simu='true', vitesse_max='0.25')
    assert 'FollowPath.vx_max' not in parametres(noeuds(liste)['controller_server'])
    assert any('vitesse_max ignorée' in texte(a.msg) for a in liste if isinstance(a, LogInfo))


def test_zones_ralentir_sans_effet_avec_le_pont(lancement, dossier):
    """
    Revue de la vague 5 : les zones « ralentir » sous la vitesse minimale du pont.

    Avec le pont, une zone « ralentir » (×0,5) qui descend sous la vitesse minimale (0,2 m/s) ne
    ralentit plus le robot ; le lancement le dit (et ce qui protège encore).
    """
    reglages = str(PAQUET / 'config' / 'nav2_g1_reel.yaml')
    # Nav2 à 0,4 m/s : ×0,5 → 0,2 m/s, au minimum : les zones agissent encore
    assert lancement.zones_ralentir_sans_effet(reglages, 0.4, 0.2) == []
    # vitesse_max:=0.2 (premiers essais) : 0,1 m/s, remonté à 0,2 par le pont
    assert lancement.zones_ralentir_sans_effet(reglages, 0.2, 0.2) == [
        ('ralentir', 0.1), ('ralentir_pres', 0.1)]
    assert lancement.zones_ralentir_sans_effet(reglages, 0.2, 0.0) == []    # minimum désactivé
    liste = actions(lancement, dossier, localisation='unitree', vitesse_max='0.2')
    messages = [texte(a.msg) for a in liste if isinstance(a, LogInfo)]
    assert any('ne ralentissent plus' in m and 'ralentir_pres' in m and 'télécommande' in m
               for m in messages), messages
    # vitesse par défaut : rien à dire ; simulation sans pont : rien non plus
    liste = actions(lancement, dossier, localisation='unitree')
    assert not any('ne ralentissent plus' in texte(a.msg) for a in liste if isinstance(a, LogInfo))
    liste = actions(lancement, dossier, simu='true')
    assert not any('ne ralentissent plus' in texte(a.msg) for a in liste if isinstance(a, LogInfo))


def test_reglages_du_guide_avec_le_pont(lancement, dossier):
    """Avec le pont : tolérance de cap relevée, ralenti jamais sous la vitesse minimale."""
    guide = parametres(noeuds(actions(lancement, dossier, localisation='unitree'))['guide'])
    assert guide['tolerance_orientation_rad'] == lancement.TOLERANCE_ORIENTATION_PONT_RAD == 0.4
    assert guide['pourcentage_min'] == pytest.approx(50.0)      # 0,2 m/s sur 0,4
    assert guide['vitesse_max_nav2'] == pytest.approx(0.4)
    # simulation sans pont : les valeurs du guide (0,09 rad, 10 %), rien n'est passé
    guide = parametres(noeuds(actions(lancement, dossier, simu='true'))['guide'])
    assert 'tolerance_orientation_rad' not in guide and 'pourcentage_min' not in guide
    # répétition par le pont (localisation externe) : comme le vrai robot
    guide = parametres(noeuds(actions(lancement, dossier, simu='true', localisation='externe',
                                      pont='true'))['guide'])
    assert guide['tolerance_orientation_rad'] == 0.4


def test_guide_suit_le_pont_seulement_avec_le_pont(lancement, dossier):
    """
    Section 12.15 : avec le pont, le guide suit son verrou et son état (suivre_pont).

    Sans pont (simulation), un verrou resté posé par une répétition ne doit pas le bloquer.
    """
    for simu, localisation, pont, attendu in (('true', '', 'auto', False),
                                              ('true', 'unitree', 'auto', True),
                                              ('false', '', 'auto', True),
                                              ('true', 'externe', 'true', True),
                                              ('true', 'unitree', 'false', False)):
        guide = parametres(noeuds(actions(lancement, dossier, simu=simu, localisation=localisation,
                                          pont=pont))['guide'])
        assert guide['suivre_pont'] is attendu, (simu, localisation, pont)


def detecteur(liste):
    """
    Renvoie le détecteur de personnes et ses paramètres en texte, ou (None, None).

    Un Node, ou un ExecuteProcess (python3 -m) si g1_nav a été compilé avant son ajout.
    """
    from launch.actions import ExecuteProcess
    for a in liste:
        if isinstance(a, Node):
            if a._Node__node_name == 'detecteur_personnes':
                return a, {k: v if isinstance(v, (bool, int, float)) else texte(v)
                           for k, v in parametres(a).items()}
        elif isinstance(a, ExecuteProcess) and a.name and texte(a.name) == 'detecteur_personnes':
            cmd = [texte(c) for c in a.cmd]
            assert 'g1_nav.personnes' in cmd and '__node:=detecteur_personnes' in cmd
            p = dict(cmd[i + 1].split(':=', 1) for i, c in enumerate(cmd) if c == '-p')
            return a, p
    return None, None


def noeud_de_g1_nav(liste, nom, module):
    """Renvoie (action, paramètres) d'un nœud de g1_nav, installé (Node) ou non (python3 -m)."""
    from launch.actions import ExecuteProcess
    for a in liste:
        if isinstance(a, Node):
            if a._Node__node_name == nom:
                return a, {k: v if isinstance(v, (bool, int, float)) else texte(v)
                           for k, v in parametres(a).items()}
        elif isinstance(a, ExecuteProcess) and a.name and texte(a.name) == nom:
            cmd = [texte(c) for c in a.cmd]
            assert module in cmd and f'__node:={nom}' in cmd
            return a, dict(cmd[i + 1].split(':=', 1) for i, c in enumerate(cmd) if c == '-p')
    return None, None


def test_carte_vivante_avec_nav2(lancement, dossier):
    """Correction du 15/12/2026 : la carte du lieu corrigée par le LiDAR, pour Nav2 seulement."""
    for simu in ('true', 'false'):
        liste = actions(lancement, dossier, simu=simu, moteur='nav2')
        action, p = noeud_de_g1_nav(liste, 'carte_vivante', 'g1_nav.carte_vivante')
        assert action is not None, f'carte_vivante manque (simu:={simu})'
        assert str(p['lieu']) == str(dossier) and p['etage'] == 'rdc'
        assert str(p['use_sim_time']).lower() == simu
        # lancée avant Nav2 : la carte de coût globale attend /carte_vivante pour démarrer
        ordre = [a for a in liste if a is action or (isinstance(a, Node)
                                                     and a._Node__node_name == 'planner_server')]
        assert ordre[0] is action
        # relancée si elle s'arrête (relecture du 15/12) : sans elle, le calcul du chemin
        # garderait la dernière carte corrigée, ou attendrait la carte pour toujours
        assert action._ExecuteLocal__respawn is True
        assert 0.0 < action._ExecuteLocal__respawn_delay <= 5.0
        # elle seule : le détecteur de personnes, lancé de la même façon, ne l'est pas
        autre, _ = noeud_de_g1_nav(liste, 'detecteur_personnes', 'g1_nav.personnes')
        assert autre is not None and autre._ExecuteLocal__respawn is False
    for moteur in ('unitree', 'factice'):
        liste = actions(lancement, dossier, simu='true', moteur=moteur)
        assert noeud_de_g1_nav(liste, 'carte_vivante', 'g1_nav.carte_vivante') == (None, None)


def test_detecteur_de_personnes(lancement, dossier):
    """Vague 4 (section 11.4) : personnes:=true par défaut, avec le lieu pour la carte."""
    liste = actions(lancement, dossier, simu='true', moteur='nav2')
    action, p = detecteur(liste)
    assert action is not None, 'detecteur_personnes manque'
    assert str(p['lieu']) == str(dossier) and p['etage'] == 'rdc'
    guide = parametres(noeuds(liste)['guide'])
    assert 'accompagnement' not in guide and 'passants' not in guide
    assert guide['vitesse_max_nav2'] == pytest.approx(0.5)      # vx_max de nav2_g1_simu.yaml
    # personnes:=false : ni détecteur, ni accompagnement, ni attente des passants
    liste = actions(lancement, dossier, simu='true', moteur='nav2', personnes='false')
    assert detecteur(liste) == (None, None)
    guide = parametres(noeuds(liste)['guide'])
    assert guide['accompagnement'] is False and guide['passants'] is False
    # Aussi sur le vrai robot
    action, p = detecteur(actions(lancement, dossier, simu='false', moteur='nav2'))
    assert action is not None


# ---------------------------------------------------------------- vague 7 : le mode course

def modes_du_pont(liste):
    return [int(m) for m in parametres(noeuds(liste)['pont_g1'])['modes_marche']]


def test_course_acceptee_par_defaut(lancement, dossier, monkeypatch):
    """Section 14.6 : sans réglage, le pont reçoit modes_marche [500, 501, 801, 802]."""
    monkeypatch.delenv('G1_COURSE', raising=False)
    liste = actions(lancement, dossier, localisation='unitree')
    assert modes_du_pont(liste) == [500, 501, 801, 802]
    messages = [texte(a.msg) for a in liste if isinstance(a, LogInfo)]
    assert any('marche normale et en mode course (réglage du lieu)' in m for m in messages)
    description = lancement.generate_launch_description()
    arguments = {a.name: a for a in description.entities if isinstance(a, DeclareLaunchArgument)}
    contexte = LaunchContext()
    assert ''.join(s.perform(contexte) for s in arguments['course'].default_value) == 'auto'
    monkeypatch.setenv('G1_COURSE', 'false')
    assert ''.join(s.perform(contexte) for s in arguments['course'].default_value) == 'false'


def test_course_refusee_par_le_lieu(lancement, dossier, monkeypatch):
    """robot.course: false dans lieu.yaml : marche normale seulement ; course:= l'emporte."""
    from atelier.lieu.recalage import ecrire_reglages
    monkeypatch.delenv('G1_COURSE', raising=False)
    ecrire_reglages(dossier, robot={'course': False})
    liste = actions(lancement, dossier, localisation='unitree')
    assert modes_du_pont(liste) == [500, 501, 801]
    messages = [texte(a.msg) for a in liste if isinstance(a, LogInfo)]
    assert any('marche normale seulement (réglage du lieu)' in m for m in messages)
    assert modes_du_pont(actions(lancement, dossier, localisation='unitree', course='true')) == \
        [500, 501, 801, 802]
    assert modes_du_pont(actions(lancement, dossier, localisation='unitree', course='auto')) == \
        [500, 501, 801]


@pytest.mark.parametrize('valeur, attendu', [('false', [500, 501, 801]), ('non', [500, 501, 801]),
                                             ('true', [500, 501, 801, 802]),
                                             ('oui', [500, 501, 801, 802]),
                                             ('', [500, 501, 801, 802]),
                                             (' AUTO ', [500, 501, 801, 802])])
def test_course_par_argument(lancement, dossier, valeur, attendu):
    assert modes_du_pont(actions(lancement, dossier, localisation='unitree', course=valeur)) == \
        attendu


def test_course_par_la_variable_g1_course(lancement, dossier, monkeypatch):
    """g1-guide navigation --course non pose G1_COURSE=false : le défaut de course:=."""
    monkeypatch.setenv('G1_COURSE', 'false')
    assert modes_du_pont(actions(lancement, dossier, localisation='unitree')) == [500, 501, 801]
    monkeypatch.setenv('G1_COURSE', '')
    assert modes_du_pont(actions(lancement, dossier, localisation='unitree')) == \
        [500, 501, 801, 802]


@pytest.mark.parametrize('valeur', ['peut-etre', '802', 'course'])
def test_course_inconnue_refusee(lancement, dossier, valeur):
    with pytest.raises(lancement.ErreurNavigation, match='auto .*true .*false'):
        actions(lancement, dossier, localisation='unitree', course=valeur)


def test_course_sans_pont_rien_ne_change(lancement, dossier):
    """Simulation sans pont : course:= ne sert à rien et ne gêne rien."""
    from atelier.lieu.recalage import ecrire_reglages
    ecrire_reglages(dossier, robot={'course': False})
    n = noeuds(actions(lancement, dossier, simu='true', course='false'))
    assert 'pont_g1' not in n and 'guide' in n


def test_course_copies_du_contrat(lancement):
    from atelier.lieu import pilotage
    assert lancement.MODES_MARCHE_NORMALE == pilotage.MODES_MARCHE
    assert (lancement.MODE_COURSE,) == pilotage.MODES_COURSE


# --- Marche droite ou diagonale (correction du 16/12/2026) -----------------------------------

DIAGONALE = {'FollowPath.plugin': 'nav2_mppi_controller::MPPIController',
             'progress_checker.plugin': 'nav2_controller::SimpleProgressChecker',
             'FollowPath.TwirlingCritic.cost_weight': 10.0,
             'FollowPath.PathAngleCritic.cost_weight': 2.0,
             'FollowPath.PathAngleCritic.max_angle_to_furthest': 1.0,
             'FollowPath.PathAlignCritic.offset_from_furthest': 20,
             'FollowPath.GoalAngleCritic.threshold_to_consider': 0.5}


def test_marche_diagonale_par_defaut(lancement, dossier, monkeypatch):
    """
    Sans marche:= ni G1_MARCHE : la marche d'avant le 16/12 (MARCHE_PAR_DEFAUT).

    La marche droite réussit tous les critères lancés le 16/12 sauf le 24 (pire cas des
    passants : le robot avançait encore au contact) : elle se demande, elle ne s'impose pas.
    """
    monkeypatch.delenv('G1_MARCHE', raising=False)
    assert lancement.MARCHE_PAR_DEFAUT == 'diagonale'
    for options in ({}, {'marche': 'diagonale'}, {'marche': ''}):
        liste = actions(lancement, dossier, **options)
        controleur = parametres(noeuds(liste)['controller_server'])
        assert controleur['FollowPath.vy_max'] == pytest.approx(0.25), options
        assert texte(controleur['FollowPath.plugin']) == 'nav2_mppi_controller::MPPIController'
        assert texte(controleur['progress_checker.plugin']) == (
            'nav2_controller::SimpleProgressChecker')
        # le guide du 15/12 : un pivot sur place n'y compte pas comme un progrès
        assert parametres(noeuds(liste)['guide'])['pivot_progres'] is False
        assert any(isinstance(a, LogInfo) and 'marche diagonale' in texte(a.msg) for a in liste)


def test_marche_droite_sur_demande(lancement, dossier, monkeypatch):
    """marche:=droite : les fichiers de réglages font foi, rien n'est ajouté au contrôleur."""
    monkeypatch.delenv('G1_MARCHE', raising=False)
    for options in ({'marche': 'droite'}, {'marche': ' Droite '}):
        liste = actions(lancement, dossier, **options)
        controleur = parametres(noeuds(liste)['controller_server'])
        assert not [k for k in controleur if k.startswith('FollowPath.')], options
        # le vérificateur de progrès du fichier, où la rotation compte
        assert 'progress_checker.plugin' not in controleur
        assert parametres(noeuds(liste)['guide'])['pivot_progres'] is True
        assert any(isinstance(a, LogInfo) and 'marche droite' in texte(a.msg) for a in liste)


def test_marche_diagonale_rend_le_controleur_d_avant(lancement, dossier, monkeypatch):
    """marche:=diagonale : pas de côté, frein à la rotation et critères d'avant le 16/12."""
    monkeypatch.delenv('G1_MARCHE', raising=False)
    liste = actions(lancement, dossier, marche='diagonale')                 # simulation : vx 0,5
    controleur = parametres(noeuds(liste)['controller_server'])
    # MPPI seul, sans le pivot sur place (launch_ros range les chaînes en substitutions)
    for cle in ('FollowPath.plugin', 'progress_checker.plugin'):
        controleur[cle] = texte(controleur[cle])
    assert {k: v for k, v in controleur.items()
            if k.startswith(('FollowPath.', 'progress_checker.'))} == dict(
        DIAGONALE, **{'FollowPath.vy_max': 0.25})
    assert isinstance(controleur['FollowPath.PathAlignCritic.offset_from_furthest'], int)
    assert any(isinstance(a, LogInfo) and 'marche diagonale' in texte(a.msg) for a in liste)
    # vrai robot (vx 0,4) : vy 0,2 ; avec vitesse_max:=0.2 : vy 0,1, la moitié de vx comme avant
    controleur = parametres(noeuds(actions(lancement, dossier, localisation='unitree',
                                           marche='diagonale'))['controller_server'])
    assert controleur['FollowPath.vy_max'] == pytest.approx(0.2)
    assert 'FollowPath.vx_max' not in controleur
    controleur = parametres(noeuds(actions(lancement, dossier, localisation='unitree',
                                           marche='diagonale',
                                           vitesse_max='0.2'))['controller_server'])
    assert {k: controleur[k] for k in ('FollowPath.vx_max', 'FollowPath.vy_max',
                                       'FollowPath.wz_max')} == {
        'FollowPath.vx_max': 0.2, 'FollowPath.vy_max': 0.1, 'FollowPath.wz_max': 0.3}
    for cle in ('FollowPath.plugin', 'progress_checker.plugin'):
        controleur[cle] = texte(controleur[cle])
    assert {k: controleur[k] for k in DIAGONALE} == DIAGONALE


def test_marche_diagonale_remet_les_valeurs_d_avant_le_16_12(lancement):
    """Les réglages remplacés existent dans les fichiers, aux valeurs de la marche droite."""
    for nom, vy in (('nav2_g1_reel.yaml', 0.2), ('nav2_g1_simu.yaml', 0.25)):
        chemin = PAQUET / 'config' / nom
        controleur = yaml.safe_load(chemin.read_text(encoding='utf-8'))[
            'controller_server']['ros__parameters']
        suivi = controleur['FollowPath']
        assert suivi['vy_max'] == 0.0 and suivi['TwirlingCritic']['cost_weight'] == 0.0
        for cle in DIAGONALE:
            valeur = controleur
            for nom_cle in cle.split('.'):      # FollowPath.plugin, progress_checker.plugin...
                assert nom_cle in valeur, cle
                valeur = valeur[nom_cle]
            assert valeur != DIAGONALE[cle], cle
        en_plus = lancement.reglages_marche('diagonale', str(chemin))['controller_server']
        assert en_plus == dict(DIAGONALE, **{'FollowPath.vy_max': vy})
        assert lancement.reglages_marche('droite', str(chemin)) == {}


def test_marche_par_la_variable_g1_marche(lancement, dossier, monkeypatch):
    """G1_MARCHE=droite (g1-jetson --marche, ou avant g1-atelier) : défaut de marche:=."""
    monkeypatch.setenv('G1_MARCHE', 'droite')
    liste = actions(lancement, dossier)
    assert 'FollowPath.vy_max' not in parametres(noeuds(liste)['controller_server'])
    assert any(isinstance(a, LogInfo) and 'marche droite' in texte(a.msg) for a in liste)
    # l'argument l'emporte sur la variable
    controleur = parametres(
        noeuds(actions(lancement, dossier, marche='diagonale'))['controller_server'])
    assert controleur['FollowPath.vy_max'] == pytest.approx(0.25)
    monkeypatch.setenv('G1_MARCHE', 'diagonale')
    assert parametres(noeuds(actions(lancement, dossier))['controller_server'])[
        'FollowPath.vy_max'] == pytest.approx(0.25)
    # variable vide : la marche par défaut
    monkeypatch.setenv('G1_MARCHE', '')
    assert parametres(noeuds(actions(lancement, dossier))['controller_server'])[
        'FollowPath.vy_max'] == pytest.approx(0.25)


@pytest.mark.parametrize('valeur', ['crabe', 'tout droit', '1'])
def test_marche_inconnue_refusee(lancement, dossier, valeur):
    with pytest.raises(lancement.ErreurNavigation, match='droite .*diagonale'):
        actions(lancement, dossier, marche=valeur)


def test_marche_sans_nav2_rien_ne_change(lancement, dossier):
    """moteur:=unitree : pas de contrôleur de Nav2, marche:= ne sert à rien et ne gêne rien."""
    n = noeuds(actions(lancement, dossier, simu='false', moteur='unitree', marche='diagonale'))
    assert 'controller_server' not in n and 'guide' in n


def test_fusionner_parametres(lancement):
    assert lancement.fusionner_parametres({}, None) == {}
    a = {'controller_server': {'FollowPath.vx_max': 0.2, 'FollowPath.vy_max': 0.0},
         'velocity_smoother': {'max_velocity': [0.2, 0.1, 0.3]}}
    b = {'controller_server': {'FollowPath.vy_max': 0.1}}
    assert lancement.fusionner_parametres(a, b) == {
        'controller_server': {'FollowPath.vx_max': 0.2, 'FollowPath.vy_max': 0.1},
        'velocity_smoother': {'max_velocity': [0.2, 0.1, 0.3]}}
    assert a['controller_server']['FollowPath.vy_max'] == 0.0      # entrées inchangées
