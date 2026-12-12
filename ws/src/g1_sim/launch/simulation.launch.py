"""
Simulation Gazebo d'un étage d'un lieu de l'Atelier G1 (contrat : section 4.5 du plan).

  ros2 launch g1_sim simulation.launch.py lieu:=DOSSIER etage:=ID sans_fenetre:=true|false
      [monde:=FICHIER.sdf] [jumeau:=true|false] [pietons:=corps|acteurs]
      [camera_tete:=auto|true|false]

Ce que lance ce fichier :
  - Gazebo Fortress sur <lieu>/mondes/<etage>.sdf (ou sur monde:=FICHIER.sdf) ;
    sans_fenetre:=true : « ign gazebo -s -r --headless-rendering », serveur seul ;
  - le robot proxy g1_proxy (models/g1_proxy/model.sdf), posé à depart_robot,
    lu dans <lieu>/mondes/<etage>.monde.yaml ;
  - le pont ros_gz_bridge (config/pont_gz.yaml) : /cmd_vel, /odom, /tf, /clock et /points ;
  - robot_state_publisher : le repère fixe base_link → lidar.

jumeau:=true (répétition du vrai robot, section 10.4 du plan ; défaut false : rien ne change) :
  - le robot proxy n'est plus relié à /cmd_vel, /odom ni /tf : sur le vrai robot, ce sont le pont
    et le relais qui les tiennent. Le pont ros_gz_bridge lit config/pont_gz_jumeau.yaml :
    /g1_jumeau/cmd_vel (vitesses), /g1_jumeau/odom (vérité terrain, repère du monde = map),
    /g1_jumeau/points (nuage, repère lidar) et /clock ;
  - le nœud g1_jumeau (paquet g1_jumeau), faux service « sport » du G1 : il reçoit les ordres
    7105 sur /api/sport/request et pilote le robot proxy par /g1_jumeau/cmd_vel.

pietons:=corps (vague 4, section 11.3 du plan ; le défaut) : piétons crédibles. Chaque piéton du
monde qui a un corps (corps: true, le défaut) devient dans Gazebo un cylindre solide, que le LiDAR
voit et que le robot ne traverse pas (atelier.monde.sdf.sdf_simulation : le monde simulé est
écrit dans un dossier temporaire, le .sdf du lieu ne change pas). Le nœud pietons (scripts/
pietons.py) les conduit sur leur trajet, avec leur réaction au robot, et publie /pietons/etat ;
un pont ros_gz_bridge à part (pont_pietons) relie leurs vitesses, leurs positions vraies et le
service set_pose du monde. pietons:=acteurs : les <actor> de la vague 1, traversables, sans nœud.

camera_tete:=auto|true|false (vague 7, section 14.5 du plan ; défaut auto : seulement si l'étage
a au moins une mire ArUco, pour que les autres essais ne paient pas le rendu) :
  - une caméra sur le robot proxy, à la position et avec le champ de robot.camera_tete de lieu.yaml
    (atelier.lieu.mires.camera_tete : défauts 1,20 m, 50° vers le bas, 55° en 640 × 480), 10 Hz,
    rendue sans fenêtre ; le modèle du robot avec sa caméra est écrit dans un dossier temporaire ;
  - le pont ros_gz_bridge config/pont_camera_tete.yaml (image brute sur /g1_sim/camera_tete/image)
    et le nœud camera_tete de g1_sim (scripts/camera_tete.py), qui la compresse en JPEG (qualité
    80) sur /camera_tete/image/compressed (frame_id camera_tete), le sujet de la vraie caméra ;
  - les mires des salles de l'étage (champ mire de salles.yaml) posées dans le monde simulé : un
    modèle statique mire_<numero> chacune, une plaque de 2 mm sans collision placée par
    transformation_mire (au sol à z = 0,001 ; au mur, 5 mm devant le plan du mur), avec la
    texture du vrai marqueur DICT_4X4_50 et sa marge blanche (image_marqueur(numero, 20, 1), PNG
    du dossier temporaire). Les mires sont posées même avec camera_tete:=false ; une mire se
    retire par le service /world/<etage>/remove.

Le repère map → odom n'est pas publié ici : c'est le lancement de g1_nav qui s'en charge
(identité en simulation, car le repère odom de Gazebo est le repère du monde, donc de la carte).
Les variables ROS_DOMAIN_ID et IGN_PARTITION de l'environnement sont respectées.
"""
import math
import os
import shutil
import struct
import tempfile
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

import yaml
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, EmitEvent, ExecuteProcess, LogInfo,
                            OpaqueFunction, RegisterEventHandler)
from launch.event_handlers import OnProcessExit, OnShutdown
from launch.events import Shutdown
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

NOM_ROBOT = 'g1_proxy'

# Hauteur à laquelle le robot apparaît : 1 cm au-dessus du sol, pour ne pas le toucher au départ
Z_DEPART = 0.01

# Vague 7 (section 14.5 du plan) : la caméra de la tête et les mires ArUco des points
CHOIX_CAMERA_TETE = ('auto', 'true', 'false')
CAPTEUR_TETE = 'camera_tete'             # nom du capteur dans le modèle, frame_id des images
SUJET_GZ_TETE = f'/model/{NOM_ROBOT}/camera_tete/image'     # config/pont_camera_tete.yaml
SUJET_IMAGE_TETE = '/camera_tete/image/compressed'
FREQUENCE_TETE_HZ = 10
LOIN_TETE_M = 40.0                       # plan de coupe lointain de la caméra
MASQUE_SANS_ROBOT = 4294967293           # comme le LiDAR : tout sauf le robot (drapeau 0x2)
PIXELS_PAR_CELLULE = 20                  # texture des mires : image_marqueur(numero, 20, 1)
MARGE_CELLULES = 1
EPAISSEUR_MIRE_M = 0.002                 # une plaque de 2 mm, sans collision
DEVANT_MUR_M = 0.005                     # face imprimée d'une mire murale : 5 mm devant le mur
# Défauts de atelier.lieu.mires.CAMERA_TETE_DEFAUT, si le paquet atelier est absent
CAMERA_TETE_SECOURS = {
    'position': {'x': 0.06, 'y': 0.0, 'z': 1.20, 'roulis': 0.0, 'tangage': 0.8727, 'lacet': 0.0},
    'champ_horizontal_deg': 55.0, 'largeur': 640, 'hauteur': 480}


class ErreurSimulation(RuntimeError):
    """Erreur qui arrête le lancement ; son message dit à l'utilisateur quoi corriger."""

    def __init__(self, message):
        super().__init__(f'g1_sim : {message}')


def dossier_partage():
    """Dossier share/g1_sim installé (modèles, mondes de test, réglages du pont)."""
    return Path(get_package_share_directory('g1_sim'))


def chemin_lieu(texte):
    """Dossier du lieu, comme atelier.chemin_lieu ; repli si le paquet atelier est absent."""
    try:
        import atelier
        return atelier.chemin_lieu(texte)
    except ImportError:
        texte = str(texte).strip()
        if texte and '/' not in texte:
            racine = os.environ.get('ATELIER_LIEUX') or Path.home() / 'robot-g1' / 'lieux'
            return Path(racine).expanduser() / texte
        return Path(texte).expanduser().resolve()


def fichier_monde(dossier, etage, monde=''):
    """Monde .sdf à charger : monde:= s'il est donné, sinon <lieu>/mondes/<etage>.sdf."""
    if monde:
        sdf = Path(monde).expanduser().resolve()
        if not sdf.is_file():
            raise ErreurSimulation(f'le monde {sdf} n\'existe pas : vérifiez monde:=')
        return sdf
    sdf = Path(dossier) / 'mondes' / f'{etage}.sdf'
    if not sdf.is_file():
        raise ErreurSimulation(
            f'le monde {sdf} n\'existe pas. Fabriquez-le d\'abord avec : '
            f'g1-monde generer --lieu {dossier} --etage {etage}')
    return sdf


def nom_du_monde(sdf):
    """Nom du <world> d'un fichier SDF (il sert aux services Gazebo /world/<nom>/...)."""
    monde = ET.parse(sdf).getroot().find('world')
    if monde is None or not monde.get('name'):
        raise ErreurSimulation(f'{sdf} ne contient pas de <world name="...">')
    return monde.get('name')


def fichier_monde_yaml(dossier, etage, sdf=None):
    """Fichier monde.yaml qui décrit le monde lancé (même ordre que depart_robot), ou None."""
    candidats = [Path(dossier) / 'mondes' / f'{etage}.monde.yaml']
    if sdf is not None:
        sdf = Path(sdf)
        candidats.append(sdf.with_name(sdf.stem + '.monde.yaml'))
    return next((c for c in candidats if c.is_file()), None)


def depart_robot(dossier, etage, sdf=None):
    """
    Pose de départ (x, y, theta) du robot, et d'où elle vient.

    Ordre : <lieu>/mondes/<etage>.monde.yaml (lu par atelier.lieu s'il est disponible,
    ce qui le valide), sinon le fichier <nom>.monde.yaml à côté du monde .sdf,
    sinon l'origine (0, 0, 0).
    """
    candidats = [Path(dossier) / 'mondes' / f'{etage}.monde.yaml']
    if sdf is not None:
        sdf = Path(sdf)
        candidats.append(sdf.with_name(sdf.stem + '.monde.yaml'))
    for chemin in candidats:
        if chemin.is_file():
            return _lire_depart(chemin), str(chemin)
    return (0.0, 0.0, 0.0), 'aucun monde.yaml trouvé : départ en (0, 0, 0)'


def _lire_depart(chemin):
    """depart_robot d'un fichier monde.yaml, en (x, y, theta)."""
    try:
        from atelier.lieu import fichiers
    except ImportError:
        fichiers = None
    if fichiers is not None:
        # Validation complète du fichier (schéma JSON), avec des messages en français
        try:
            donnees = fichiers.charger_fichier(chemin, 'monde')
        except Exception as erreur:  # ErreurLieu : on la montre telle quelle
            raise ErreurSimulation(str(erreur)) from erreur
    else:
        with open(chemin, encoding='utf-8') as f:
            donnees = yaml.safe_load(f) or {}
    depart = donnees.get('depart_robot')
    if not isinstance(depart, dict) or 'x' not in depart or 'y' not in depart:
        raise ErreurSimulation(f'{chemin} : il manque depart_robot (x, y, theta)')
    return float(depart['x']), float(depart['y']), float(depart.get('theta', 0.0))


def pose_lidar(modele_sdf):
    """Position (x, y, z, roulis, tangage, lacet) du LiDAR dans base_link, lue dans model.sdf."""
    racine = ET.parse(modele_sdf).getroot()
    for capteur in racine.iter('sensor'):
        if capteur.get('type') in ('gpu_lidar', 'gpu_ray', 'lidar'):
            pose = capteur.findtext('pose', default='0 0 0 0 0 0').split()
            return tuple(float(v) for v in pose)
    raise ErreurSimulation(f'{modele_sdf} : pas de capteur gpu_lidar')


def description_urdf(modele_sdf):
    """URDF minimal pour robot_state_publisher : base_link, lidar et la boîte du robot."""
    x, y, z, roulis, tangage, lacet = pose_lidar(modele_sdf)
    return f"""<?xml version="1.0"?>
<robot name="{NOM_ROBOT}">
  <link name="base_link">
    <visual>
      <origin xyz="0 0 0.65" rpy="0 0 0"/>
      <geometry><box size="0.45 0.30 1.30"/></geometry>
    </visual>
  </link>
  <link name="lidar"/>
  <joint name="base_link_vers_lidar" type="fixed">
    <parent link="base_link"/>
    <child link="lidar"/>
    <origin xyz="{x} {y} {z}" rpy="{roulis} {tangage} {lacet}"/>
  </joint>
</robot>
"""


def fichier_pont(partage, jumeau):
    """
    Réglages de ros_gz_bridge : config/pont_gz.yaml, ou pont_gz_jumeau.yaml avec jumeau.

    Repli pour pont_gz_jumeau.yaml : le dossier config/ à côté du vrai fichier de lancement,
    tant que le paquet installé avec --symlink-install n'a pas été recompilé depuis l'ajout.
    """
    if not jumeau:
        return partage / 'config' / 'pont_gz.yaml'
    installe = partage / 'config' / 'pont_gz_jumeau.yaml'
    if installe.is_file():
        return installe
    source = Path(__file__).resolve().parent.parent / 'config' / 'pont_gz_jumeau.yaml'
    if source.is_file():
        return source
    raise ErreurSimulation(f'{installe} est introuvable : recompilez g1_sim (cd ~/robot-g1/ws && '
                           'colcon build --symlink-install --packages-select g1_sim)')


def noeud_jumeau():
    """Le faux service sport du G1 (paquet g1_jumeau) ; ErreurSimulation s'il n'est pas compilé."""
    from ament_index_python.packages import PackageNotFoundError, get_package_prefix
    try:
        get_package_prefix('g1_jumeau')
    except PackageNotFoundError:
        raise ErreurSimulation(
            'jumeau:=true, mais le paquet g1_jumeau est introuvable. Compilez-le, puis rechargez '
            "l'environnement : cd ~/robot-g1/ws && colcon build --symlink-install "
            '--packages-select g1_bridge g1_jumeau && source ~/robot-g1/setup/env.sh') from None
    return Node(package='g1_jumeau', executable='jumeau', name='g1_jumeau', output='screen')


def executable_pietons():
    """
    Commande du nœud pietons, ou None pour l'exécutable installé.

    Sinon le script des sources (paquet pas encore recompilé depuis son ajout, comme pour
    pont_gz_jumeau.yaml).
    """
    from ament_index_python.packages import get_package_prefix
    installe = Path(get_package_prefix('g1_sim')) / 'lib' / 'g1_sim' / 'pietons'
    if installe.is_file():
        return None
    source = Path(__file__).resolve().parent.parent / 'scripts' / 'pietons.py'
    if source.is_file():
        return ['python3', str(source)]
    raise ErreurSimulation(f'{installe} est introuvable : recompilez g1_sim (cd ~/robot-g1/ws && '
                           'colcon build --symlink-install --packages-select g1_sim)')


def parametres_pietons(monde_yaml, nom, ids, jumeau):
    """
    Paramètres du nœud pietons : monde, nom du monde Gazebo, piétons-corps, vérité du robot.

    Pas de use_sim_time : le nœud lit le temps simulé sur les odométries (moins cher que /clock).
    """
    return {'monde': str(monde_yaml), 'monde_gz': nom, 'corps': ','.join(ids),
            'sujet_robot': '/g1_jumeau/odom' if jumeau else '/odom'}


def preparer_pietons(sdf, monde_yaml, nom, mode, jumeau):
    """
    Piétons crédibles (pietons:=corps) : (monde .sdf à lancer, actions, message).

    Écrit dans un dossier temporaire le monde simulé (les <actor> des piétons-corps remplacés par
    leur corps) et les réglages du pont des piétons ; renvoie aussi le nœud pietons et ce pont.
    Sans piéton, avec pietons:=acteurs, ou sans le paquet atelier : le .sdf du lieu, tel quel.
    """
    if mode == 'acteurs' or monde_yaml is None:
        return sdf, [], 'piétons : <actor> de la vague 1 (pietons:=acteurs ou pas de monde.yaml)'
    try:
        from atelier.lieu import Monde
        from atelier.lieu import fichiers
        from atelier.monde.sdf import sdf_simulation, texte_pont_pietons
    except ImportError:
        return sdf, [], 'piétons : <actor> de la vague 1 (paquet atelier introuvable)'
    try:
        monde = Monde.depuis_dict(fichiers.charger_fichier(monde_yaml, 'monde'))
    except Exception as erreur:  # ErreurLieu : on la montre telle quelle
        raise ErreurSimulation(str(erreur)) from erreur
    if not monde.pietons:
        return sdf, [], 'piétons : aucun dans ce monde'
    texte, ids = sdf_simulation(Path(sdf).read_text(encoding='utf-8'), monde, Path(sdf).parent,
                                mode)
    dossier = Path(tempfile.mkdtemp(prefix='g1_sim_pietons_'))
    sdf_simule = dossier / Path(sdf).name
    sdf_simule.write_text(texte, encoding='utf-8')
    actions = [RegisterEventHandler(OnShutdown(on_shutdown=[OpaqueFunction(
        function=lambda _contexte: shutil.rmtree(dossier, ignore_errors=True))]))]
    parametres = parametres_pietons(monde_yaml, nom, ids, jumeau)
    if ids:
        pont = dossier / 'pont_pietons.yaml'
        pont.write_text(texte_pont_pietons(ids), encoding='utf-8')
        actions.append(Node(
            package='ros_gz_bridge', executable='parameter_bridge', name='pont_pietons',
            output='screen',
            arguments=[f'/world/{nom}/set_pose@ros_gz_interfaces/srv/SetEntityPose'],
            parameters=[{'config_file': str(pont)}]))
    commande = executable_pietons()
    if commande is None:
        actions.append(Node(package='g1_sim', executable='pietons', name='pietons',
                            output='screen', parameters=[parametres]))
    else:
        arguments = ['--ros-args', '-r', '__node:=pietons']
        for cle, valeur in parametres.items():
            texte = str(valeur).lower() if isinstance(valeur, bool) else valeur
            arguments += ['-p', f'{cle}:={texte}']
        actions.append(ExecuteProcess(cmd=commande + arguments, output='screen', name='pietons'))
    message = (f'piétons : {len(ids)} piéton(s)-corps ({", ".join(ids) or "aucun"}), '
               f'{len(monde.pietons) - len(ids)} <actor>, nœud pietons ; '
               f'monde simulé {sdf_simule}')
    return sdf_simule, actions, message


# -------------------------------------------------------- vague 7 : caméra de la tête, mires

def mires_du_lieu(dossier, etage):
    """
    Réglages de la caméra de la tête, mires de l'étage et remarque, d'après le lieu.

    Réglages : atelier.lieu.mires.camera_tete (robot.camera_tete de lieu.yaml complété par les
    défauts). Mires : [(id de la salle, mire complétée par ses défauts)] des salles de cet étage,
    dans l'ordre de salles.yaml. Sans le paquet atelier : les défauts et aucune mire (remarque qui
    le dit). Un lieu.yaml ou un salles.yaml faux lève ErreurSimulation (message de « Vérifier le
    lieu »).
    """
    try:
        from atelier.lieu import ErreurLieu, fichiers
        from atelier.lieu import mires as M
    except ImportError:
        return (dict(CAMERA_TETE_SECOURS), [],
                'paquet atelier introuvable : réglages par défaut, aucune mire')
    dossier = Path(dossier)
    try:
        fiche = (fichiers.charger_fichier(dossier / 'lieu.yaml', 'lieu')
                 if (dossier / 'lieu.yaml').is_file() else None)
        salles = (fichiers.charger_fichier(dossier / 'salles.yaml', 'salles')
                  if (dossier / 'salles.yaml').is_file() else [])
    except ErreurLieu as erreur:
        raise ErreurSimulation(f'caméra de la tête et mires : {erreur}') from erreur
    mires = [(s['id'], M.mire_complete(s['mire'])) for s in salles
             if s.get('mire') and s.get('etage') == etage]
    return M.camera_tete(fiche), mires, None


def camera_voulue(argument, mires):
    """camera_tete:= → vrai si la caméra de la tête est lancée (auto : si l'étage a une mire)."""
    texte = str(argument).strip().lower()
    if texte not in CHOIX_CAMERA_TETE:
        raise ErreurSimulation(f'camera_tete:={argument} : auto, true ou false')
    return bool(mires) if texte == 'auto' else texte == 'true'


def _nombre(v):
    return f'{float(v):.6g}'


def capteur_camera(camera, frequence=FREQUENCE_TETE_HZ):
    """
    L'élément <sensor> de la caméra de la tête, d'après les réglages camera_tete du lieu.

    Repère de ROS : x devant, tangage positif vers le bas.
    """
    p = camera['position']
    capteur = ET.Element('sensor', name=CAPTEUR_TETE, type='camera')
    ET.SubElement(capteur, 'pose').text = ' '.join(
        _nombre(p[k]) for k in ('x', 'y', 'z', 'roulis', 'tangage', 'lacet'))
    ET.SubElement(capteur, 'topic').text = SUJET_GZ_TETE
    ET.SubElement(capteur, 'ignition_frame_id').text = CAPTEUR_TETE
    ET.SubElement(capteur, 'update_rate').text = _nombre(frequence)
    ET.SubElement(capteur, 'always_on').text = 'true'
    ET.SubElement(capteur, 'visualize').text = 'false'
    objectif = ET.SubElement(capteur, 'camera', name='tete')
    champ = math.radians(float(camera['champ_horizontal_deg']))
    ET.SubElement(objectif, 'horizontal_fov').text = _nombre(champ)
    image = ET.SubElement(objectif, 'image')
    ET.SubElement(image, 'width').text = str(int(camera['largeur']))
    ET.SubElement(image, 'height').text = str(int(camera['hauteur']))
    ET.SubElement(image, 'format').text = 'R8G8B8'
    coupe = ET.SubElement(objectif, 'clip')
    ET.SubElement(coupe, 'near').text = '0.05'
    ET.SubElement(coupe, 'far').text = _nombre(LOIN_TETE_M)
    # La caméra ne voit pas le corps du robot (ses pièces ont le drapeau 0x2, comme pour le LiDAR)
    ET.SubElement(objectif, 'visibility_mask').text = str(MASQUE_SANS_ROBOT)
    return capteur


def modele_avec_camera(modele_sdf, camera, dossier):
    """
    Écrit dans dossier le modèle du robot proxy avec la caméra de la tête ; renvoie son chemin.

    Les maillages du G1 restent ceux du paquet (lien meshes vers le vrai dossier) : model.sdf ne
    change pas.
    """
    racine = ET.parse(modele_sdf).getroot()
    lien = racine.find("model/link[@name='base_link']")
    if lien is None:
        raise ErreurSimulation(f'{modele_sdf} : pas de maillon base_link pour la caméra de la '
                               'tête')
    lien.append(capteur_camera(camera))
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    maillages = (Path(modele_sdf).parent / 'meshes').resolve()
    lien_maillages = dossier / 'meshes'
    if maillages.is_dir() and not lien_maillages.exists():
        lien_maillages.symlink_to(maillages, target_is_directory=True)
    sortie = dossier / 'model.sdf'
    sortie.write_text('<?xml version="1.0"?>\n<!-- Robot proxy avec la caméra de la tête : écrit '
                      'par g1_sim au lancement, ne pas modifier. -->\n'
                      + ET.tostring(racine, encoding='unicode') + '\n', encoding='utf-8')
    return sortie


def ecrire_png(chemin, gris):
    """
    Écrit une image en niveaux de gris en PNG RGB 8 bits, sans dépendance (zlib).

    gris : liste de lignes d'entiers de 0 à 255, ou tableau numpy (la texture d'une mire).
    """
    lignes = [bytes(int(v) for v in ligne) for ligne in gris]
    if not lignes or not lignes[0] or any(len(ligne) != len(lignes[0]) for ligne in lignes):
        raise ValueError('image vide ou lignes de longueurs différentes')
    hauteur, largeur = len(lignes), len(lignes[0])
    brut = b''.join(b'\x00' + bytes(v for v in ligne for _ in range(3)) for ligne in lignes)

    def bloc(type_bloc, donnees):
        return (struct.pack('>I', len(donnees)) + type_bloc + donnees
                + struct.pack('>I', zlib.crc32(type_bloc + donnees) & 0xFFFFFFFF))
    entete = struct.pack('>IIBBBBB', largeur, hauteur, 8, 2, 0, 0, 0)
    texte = (b'\x89PNG\r\n\x1a\n' + bloc(b'IHDR', entete)
             + bloc(b'IDAT', zlib.compress(brut, 9)) + bloc(b'IEND', b''))
    Path(chemin).write_bytes(texte)
    return Path(chemin)


def rpy_depuis_matrice(R):
    """
    (roulis, tangage, lacet) d'une rotation 3 × 3 (liste de lignes).

    Convention de SDF et de ROS : R = Rz(lacet) · Ry(tangage) · Rx(roulis).
    """
    tangage = math.asin(max(-1.0, min(1.0, -float(R[2][0]))))
    if abs(math.cos(tangage)) < 1e-9:              # cardan bloqué : le roulis porte tout
        return math.atan2(-float(R[1][2]), float(R[1][1])), tangage, 0.0
    return (math.atan2(float(R[2][1]), float(R[2][2])), tangage,
            math.atan2(float(R[1][0]), float(R[0][0])))


def pose_plaque(mire):
    """
    (x, y, z, roulis, tangage, lacet) du centre de la plaque d'une mire dans le monde.

    Le repère de la plaque : x à droite de la feuille, y vers le haut de la feuille, z sort de la
    face imprimée (la texture est sur sa face +z) ; d'après transformation_mire (x à droite, y vers
    le bas, z dans la feuille), puis tourné pour la texture de Gazebo (voir ci-dessous). Au sol :
    la plaque est posée sur le sol (centre à z = 0,001), lacet = theta de la mire ; au mur : sa
    face imprimée est à 5 mm devant la pose de la mire, le long de la normale.
    """
    from atelier.lieu import mires as M
    R, t = M.transformation_mire(mire)
    colonnes = [[float(R[i][j]) for i in range(3)] for j in range(3)]   # axes X, Y, Z de la mire
    x_p, y_p, z_p = colonnes[0], [-v for v in colonnes[1]], [-v for v in colonnes[2]]
    # Sur la face +z d'une boîte, Gazebo (ogre2) pose la texture tournée d'un quart de tour : le
    # haut de l'image le long de +x de la boîte, sa droite le long de -y (vu dans l'image de la
    # caméra, 12/12). Le repère de la boîte est donc celui de la plaque tourné de +90° autour de
    # z : (y_p, -x_p, z_p).
    R_p = [[y_p[i], -x_p[i], z_p[i]] for i in range(3)]
    if M.mire_complete(mire)['montage'] == 'sol':
        centre = [float(t[0]), float(t[1]), EPAISSEUR_MIRE_M / 2.0]
    else:
        recul = DEVANT_MUR_M - EPAISSEUR_MIRE_M / 2.0
        centre = [float(t[i]) + recul * z_p[i] for i in range(3)]
    return tuple(centre) + rpy_depuis_matrice(R_p)


def cote_plaque(mire):
    """Côté (m) de la plaque d'une mire : le carré noir (cote_mm) et sa marge blanche."""
    from atelier.lieu import mires as M
    m = M.mire_complete(mire)
    return float(m['cote_mm']) / 1000.0 * (M.CELLULES + 2 * MARGE_CELLULES) / M.CELLULES


def modele_mire(mire, texture):
    """L'élément <model> statique mire_<numero> : une plaque de 2 mm, sans collision, texturée."""
    from atelier.lieu import mires as M
    m = M.mire_complete(mire)
    modele = ET.Element('model', name=f'{M.PREFIXE_MODELE}{int(m["numero"])}')
    ET.SubElement(modele, 'static').text = 'true'
    ET.SubElement(modele, 'pose').text = ' '.join(_nombre(v) for v in pose_plaque(m))
    lien = ET.SubElement(modele, 'link', name='lien')
    visuel = ET.SubElement(lien, 'visual', name='feuille')
    ET.SubElement(visuel, 'cast_shadows').text = 'false'
    cote = _nombre(cote_plaque(m))
    boite = ET.SubElement(ET.SubElement(visuel, 'geometry'), 'box')
    ET.SubElement(boite, 'size').text = f'{cote} {cote} {_nombre(EPAISSEUR_MIRE_M)}'
    matiere = ET.SubElement(visuel, 'material')
    for nom, valeur in (('ambient', '1 1 1 1'), ('diffuse', '1 1 1 1'), ('specular', '0 0 0 1'),
                        ('emissive', '0.35 0.35 0.35 1')):
        ET.SubElement(matiere, nom).text = valeur
    metal = ET.SubElement(ET.SubElement(matiere, 'pbr'), 'metal')
    ET.SubElement(metal, 'albedo_map').text = str(texture)
    ET.SubElement(metal, 'emissive_map').text = str(texture)     # éclairée : détectée à coup sûr
    ET.SubElement(metal, 'metalness').text = '0'
    ET.SubElement(metal, 'roughness').text = '1'
    return modele


def _uri_absolue(texte, dossier):
    """Une uri relative (maillage à côté du .sdf du lieu) devient absolue ; model://… reste."""
    valeur = (texte or '').strip()
    if not valeur or '://' in valeur or Path(valeur).is_absolute():
        return texte
    return str(Path(dossier) / valeur)


def monde_avec_mires(texte, mires, dossier_textures, dossier_lieu):
    """
    Le texte du monde simulé avec un modèle mire_<numero> par mire.

    Les textures sont écrites dans dossier_textures. Les chemins relatifs du monde (maillages des
    <actor>, uri) deviennent absolus (dossier_lieu : le dossier du .sdf du lieu), car le monde
    simulé est écrit ailleurs.
    """
    from atelier.lieu import mires as M
    racine = ET.fromstring(texte)
    monde = racine.find('world')
    if monde is None:
        raise ErreurSimulation('le monde ne contient pas de <world> : impossible d\'y poser les '
                               'mires')
    for acteur in monde.findall('actor'):
        for chemin in ('skin/filename', 'animation/filename'):
            element = acteur.find(chemin)
            if element is not None:
                element.text = _uri_absolue(element.text, dossier_lieu)
    for uri in monde.iter('uri'):
        uri.text = _uri_absolue(uri.text, dossier_lieu)
    Path(dossier_textures).mkdir(parents=True, exist_ok=True)
    for _salle, mire in mires:
        numero = int(mire['numero'])
        texture = ecrire_png(Path(dossier_textures) / f'mire_{numero}.png',
                             M.image_marqueur(numero, PIXELS_PAR_CELLULE, MARGE_CELLULES))
        monde.append(modele_mire(mire, texture.resolve()))
    return ('<?xml version="1.0" ?>\n<!-- Monde simulé par g1_sim (mires ArUco des points) : '
            'écrit au lancement, ne pas modifier. -->\n'
            + ET.tostring(racine, encoding='unicode') + '\n')


def fichier_pont_camera(partage):
    """config/pont_camera_tete.yaml, ou celui des sources (paquet pas encore recompilé)."""
    installe = partage / 'config' / 'pont_camera_tete.yaml'
    if installe.is_file():
        return installe
    source = Path(__file__).resolve().parent.parent / 'config' / 'pont_camera_tete.yaml'
    if source.is_file():
        return source
    raise ErreurSimulation(f'{installe} est introuvable : recompilez g1_sim (cd ~/robot-g1/ws && '
                           'colcon build --symlink-install --packages-select g1_sim)')


def executable_camera_tete():
    """
    Commande du nœud camera_tete, ou None pour l'exécutable installé.

    Sinon le script des sources, tant que le paquet n'est pas recompilé.
    """
    from ament_index_python.packages import get_package_prefix
    installe = Path(get_package_prefix('g1_sim')) / 'lib' / 'g1_sim' / 'camera_tete'
    if installe.is_file():
        return None
    source = Path(__file__).resolve().parent.parent / 'scripts' / 'camera_tete.py'
    if source.is_file():
        return ['python3', str(source)]
    raise ErreurSimulation(f'{installe} est introuvable : recompilez g1_sim (cd ~/robot-g1/ws && '
                           'colcon build --symlink-install --packages-select g1_sim)')


def texte_camera(camera):
    """« à 1.20 m, 50° vers le bas, champ 55° en 640 × 480 » : les réglages de la caméra."""
    p = camera['position']
    return (f'à {float(p["z"]):.2f} m, {math.degrees(float(p["tangage"])):.0f}° vers le bas, '
            f'champ {float(camera["champ_horizontal_deg"]):g}° en {int(camera["largeur"])} × '
            f'{int(camera["hauteur"])}')


def preparer_camera_tete(dossier, etage, sdf, sdf_lieu, modele, argument, partage):
    """
    Caméra de la tête et mires (vague 7) : (monde .sdf, modèle du robot, actions, messages).

    Sans mire et sans caméra : tout reste tel quel (rien n'est écrit). Sinon, un dossier
    temporaire (effacé à l'arrêt) reçoit le monde avec ses mires et leurs textures, et le modèle
    du robot avec sa caméra ; les actions : le pont de la caméra et le nœud camera_tete.
    """
    camera, mires, remarque = mires_du_lieu(dossier, etage)
    avec_camera = camera_voulue(argument, mires)
    messages = [f'caméra de la tête : {remarque}'] if remarque else []
    if not mires and not avec_camera:
        return sdf, modele, [], messages + [
            f'caméra de la tête : non (camera_tete:={argument}, aucune mire sur l\'étage {etage})']
    temporaire = Path(tempfile.mkdtemp(prefix='g1_sim_tete_'))
    actions = [RegisterEventHandler(OnShutdown(on_shutdown=[OpaqueFunction(
        function=lambda _contexte: shutil.rmtree(temporaire, ignore_errors=True))]))]
    if mires:
        texte = monde_avec_mires(Path(sdf).read_text(encoding='utf-8'), mires,
                                 temporaire / 'textures', Path(sdf_lieu).parent)
        sdf = temporaire / Path(sdf_lieu).name
        sdf.write_text(texte, encoding='utf-8')
        liste = ', '.join(f'n° {m["numero"]} ({salle}, {m["montage"]})' for salle, m in mires)
        messages.append(f'mires : {len(mires)} posée(s) dans le monde simulé ({liste}) ; '
                        f'monde {sdf}')
    if not avec_camera:
        return sdf, modele, actions, messages + [
            f'caméra de la tête : non (camera_tete:={argument})']
    modele = modele_avec_camera(modele, camera, temporaire / 'robot')
    actions.append(Node(package='ros_gz_bridge', executable='parameter_bridge',
                        name='pont_camera_tete', output='screen',
                        parameters=[{'config_file': str(fichier_pont_camera(partage))}]))
    commande = executable_camera_tete()
    if commande is None:
        actions.append(Node(package='g1_sim', executable='camera_tete', name='camera_tete',
                            output='screen'))
    else:
        actions.append(ExecuteProcess(cmd=commande + ['--ros-args', '-r', '__node:=camera_tete'],
                                      output='screen', name='camera_tete'))
    messages.append(f'caméra de la tête : oui, {texte_camera(camera)}, {FREQUENCE_TETE_HZ} Hz → '
                    f'{SUJET_IMAGE_TETE}')
    return sdf, modele, actions, messages


def commande_gazebo(sdf, sans_fenetre):
    """Commande ign gazebo : serveur seul sans fenêtre, ou serveur et fenêtre."""
    if sans_fenetre:
        return ['ign', 'gazebo', '-s', '-r', '--headless-rendering', str(sdf)]
    return ['ign', 'gazebo', '-r', str(sdf)]


def _lancer(context):
    """Lit les arguments, vérifie les fichiers, puis renvoie les actions à lancer."""
    lieu = LaunchConfiguration('lieu').perform(context)
    etage = LaunchConfiguration('etage').perform(context)
    sans_fenetre = LaunchConfiguration('sans_fenetre').perform(context) == 'true'
    monde = LaunchConfiguration('monde').perform(context)
    jumeau = LaunchConfiguration('jumeau').perform(context) == 'true'
    mode_pietons = LaunchConfiguration('pietons').perform(context)
    # défaut aussi ici : un appel direct de _lancer (tests d'autres paquets) sans cet argument
    # reste valable
    camera_tete = LaunchConfiguration('camera_tete', default='auto').perform(context)

    partage = dossier_partage()
    modele = partage / 'models' / NOM_ROBOT / 'model.sdf'
    pont = fichier_pont(partage, jumeau)

    dossier = chemin_lieu(lieu)
    sdf = fichier_monde(dossier, etage, monde)
    nom = nom_du_monde(sdf)
    (x, y, theta), origine = depart_robot(dossier, etage, sdf)
    sdf_lieu = sdf
    sdf, pietons, message_pietons = preparer_pietons(
        sdf, fichier_monde_yaml(dossier, etage, sdf_lieu), nom, mode_pietons, jumeau)
    # Vague 7 : caméra de la tête (camera_tete:=auto : si l'étage a une mire) et mires du monde
    sdf, modele, tete, messages_tete = preparer_camera_tete(dossier, etage, sdf, sdf_lieu, modele,
                                                            camera_tete, partage)

    gazebo = ExecuteProcess(cmd=commande_gazebo(sdf, sans_fenetre), output='screen',
                            name='gazebo')
    apparition = Node(
        package='ros_gz_sim', executable='create', name='apparition_g1_proxy', output='screen',
        arguments=['-file', str(modele), '-name', NOM_ROBOT,
                   '-x', f'{x}', '-y', f'{y}', '-z', f'{Z_DEPART}', '-Y', f'{theta}'])
    pont_gz = Node(
        package='ros_gz_bridge', executable='parameter_bridge', name='pont_gz', output='screen',
        parameters=[{'config_file': str(pont)}])
    etat_robot = Node(
        package='robot_state_publisher', executable='robot_state_publisher',
        name='robot_state_publisher', output='screen',
        parameters=[{'robot_description': description_urdf(modele), 'use_sim_time': True}])

    # Répétition : le faux G1 tient la place du service de marche du robot
    jumeaux = []
    if jumeau:
        jumeaux = [LogInfo(msg='g1_sim : répétition (jumeau:=true) : vitesses par le faux G1 '
                               '(/api/sport/request → /g1_jumeau/cmd_vel), vérité terrain sur '
                               '/g1_jumeau/odom, rien sur /cmd_vel, /odom ni /tf'),
                   noeud_jumeau()]

    return [
        LogInfo(msg=f'g1_sim : monde {sdf_lieu} (« {nom} »)'),
        LogInfo(msg=f'g1_sim : {message_pietons}'),
    ] + [LogInfo(msg=f'g1_sim : {m}') for m in messages_tete] + [
        LogInfo(msg=f'g1_sim : robot en x={x:.2f} y={y:.2f} theta={theta:.2f} '
                    f'({math.degrees(theta):.0f}°), d\'après {origine}'),
        gazebo,
        apparition,
        pont_gz,
        etat_robot,
    ] + jumeaux + pietons + tete + [
        # Gazebo fermé (fenêtre fermée, plantage) : on arrête tout le lancement
        RegisterEventHandler(OnProcessExit(
            target_action=gazebo,
            on_exit=[EmitEvent(event=Shutdown(reason='Gazebo s\'est arrêté'))])),
        # Robot qui n'a pas pu apparaître : inutile de continuer sans lui
        RegisterEventHandler(OnProcessExit(target_action=apparition, on_exit=_apparition_finie)),
    ]


def _apparition_finie(evenement, context):
    """Après « create » : rien si le robot est apparu, sinon arrêt avec un message."""
    if evenement.returncode == 0:
        return None
    raison = ('g1_sim : le robot g1_proxy n\'a pas pu apparaître dans Gazebo '
              f'(code {evenement.returncode}) ; voir les messages de create ci-dessus')
    return [LogInfo(msg=raison), EmitEvent(event=Shutdown(reason=raison))]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument(
            'lieu',
            description='Dossier du lieu. Un id seul (ex. demo) désigne ~/robot-g1/lieux/<id>.'),
        DeclareLaunchArgument('etage', description="Id de l'étage (ex. rdc)."),
        DeclareLaunchArgument(
            'sans_fenetre', default_value='false', choices=['true', 'false'],
            description='true : Gazebo en serveur seul, sans fenêtre (-s --headless-rendering).'),
        DeclareLaunchArgument(
            'monde', default_value='',
            description='Monde .sdf à charger. Vide : <lieu>/mondes/<etage>.sdf.'),
        # Argument de la vague 3 (sections 4.5 et 10.4) ; défaut false : rien ne change
        DeclareLaunchArgument(
            'jumeau', default_value='false', choices=['true', 'false'],
            description='true : répétition du vrai robot. Le faux G1 (g1_jumeau) reçoit les '
                        'ordres 7105 et pilote le robot proxy ; rien sur /cmd_vel, /odom '
                        'ni /tf.'),
        # Argument de la vague 4 (section 11.3) ; défaut corps : piétons crédibles
        DeclareLaunchArgument(
            'pietons', default_value='corps', choices=['corps', 'acteurs'],
            description='corps : piétons crédibles (un corps solide que le robot ne traverse pas, '
                        'une réaction au robot, /pietons/etat). acteurs : les <actor> de la '
                        'vague 1, traversables, sans nœud.'),
        # Argument de la vague 7 (section 14.5) ; défaut auto : la caméra si l'étage a une mire
        DeclareLaunchArgument(
            'camera_tete', default_value='auto', choices=list(CHOIX_CAMERA_TETE),
            description='auto : la caméra de la tête du robot seulement si l\'étage a au moins '
                        'une mire ArUco (salles.yaml) ; true : toujours ; false : jamais. Image '
                        'JPEG sur /camera_tete/image/compressed (10 Hz, 640 × 480 par défaut). '
                        'Les mires de l\'étage sont posées dans le monde dans tous les cas.'),
        OpaqueFunction(function=_lancer),
    ])
