#!/usr/bin/env python3
"""
Commande g1-jetson : le conteneur ROS 2 Humble du Jetson du G1 (section 10.2 du plan).

  g1-jetson construire [--arch arm64|amd64] [--sans-cache] [--incomplet]
      construit l'image g1-jetson:<arch> (arm64 par défaut, par émulation : 5 à 30 min la
      première fois ; amd64 pour les essais sur le PC). Une image à jour est réutilisée.
      --contexte DOSSIER : prépare seulement le contexte, pour construire sur le Jetson (plan B).
  g1-jetson envoyer
      robot : docker save g1-jetson:arm64 | gzip, copie par scp, puis docker load sur le Jetson
  g1-jetson lieu --lieu L
      robot : copie le dossier du lieu, sans scans/, dans ~/robot-g1/lieux/<id> du Jetson
  g1-jetson demarrer --lieu L --etage E [--local] [--localisation unitree|amcl] [--veille]
                     [--wifi IFACE --pair IP]
      lance le conteneur (sur le robot, le lieu est d'abord copié) ; rend la main quand il
      tourne (30 s au plus)
  g1-jetson tester-local --lieu L --etage E
      essai sur le PC : demarrer --local (image amd64, réseau de l'hôte, lieu monté), puis
      lecture de /g1_jetson/etat ; g1-jetson arreter --local pour finir
  g1-jetson arreter [--local]       docker stop (arrêt propre, 20 s au plus), puis docker rm
  g1-jetson etat [--local] [--json] conteneur, image, lieu, interfaces, dernier /g1_jetson/etat ;
                                    code 0 s'il tourne, 1 sinon
  g1-jetson journal [--local] [-f]  docker logs
  g1-jetson shell [--local]         un terminal dans le conteneur, environnement ROS 2 chargé
  g1-jetson verifier                robot : Docker, architecture, place, mémoire, interface
                                    192.168.123.x, caméra See3CAM (USB 3 ?), puis un conteneur qui
                                    doit voir les sujets du robot

Caméra de poitrine (vague 5, section 12.7 du plan) : si une See3CAM est branchée (le « peripherique »
/dev/v4l/by-id/… de camera.yaml du lieu, sinon /dev/v4l/by-id/*See3CAM*-video-index0), demarrer
ajoute --device <chemin résolu>:/dev/g1_camera, --group-add <groupe du périphérique> et
-e G1_CAMERA=/dev/g1_camera ; sinon le conteneur démarre sans, avec un message. G1_CAMERA=0 : pas de
caméra ; G1_CAMERA=/dev/… : celle-là. Jamais d'échec à cause de la caméra.

Caméra de la tête (vague 7, section 14.5 du plan) : demarrer (navigation et --veille) cherche la RealSense
D435i comme g1-camera-tete : un /dev/videoN dont le nom (/sys/class/video4linux/videoN/name) contient
« RealSense » et qui donne du YUYV (VIDIOC_ENUM_FMT) ; trouvée : --device <nœud>:/dev/g1_camera_tete,
--group-add <groupe> et -e G1_CAMERA_TETE=/dev/g1_camera_tete (le conteneur lance alors la capture
camera_tete : /camera_tete/image/compressed, 640 × 480 à 10 Hz) ; absente : démarrage sans, avec un
message, jamais d'échec. G1_CAMERA_TETE=0 : pas de caméra de la tête ; G1_CAMERA_TETE=/dev/… : celle-là.
Sur le robot, la capture seule de g1-camera-tete (conteneur g1-camera-tete) est arrêtée d'abord : elle
tiendrait la caméra. Essais sans caméra : G1_CAMERA_TETE_SOURCE=mire (image de test) ou fichier (avec
G1_CAMERA_TETE_FICHIER, --local seulement) ; G1_SYSFS_VIDEO : un faux dossier video4linux (videoN/name,
et videoN/formats à la place de VIDIOC_ENUM_FMT, ex. « YUYV Z16 ») pour les tests.

--dry-run (toutes les commandes) : affiche ce qui serait lancé, sans rien lancer ni rien envoyer.
Le Jetson est joint par ssh : unitree@192.168.123.164, ou la variable G1_JETSON. Avec
G1_SLAM_FAUX=1 (tous les tests), toute commande vers le Jetson est refusée, sauf à blanc.
Essai sur le PC (--local) : image amd64, conteneur g1-jetson-local (G1_JETSON_NOM le change ;
G1_JETSON_IMAGE : une autre image locale, par exemple une image d'essai dérivée de g1-jetson:amd64),
ROS_DOMAIN_ID du terminal, G1_INTERFACES=defaut, lieux de $ATELIER_LIEUX, journaux dans
~/robot-g1/journaux/jetson_local/. G1_SIMU, G1_INTERFACES et G1_CYCLONEDDS_URI du terminal sont
transmis au conteneur s'ils sont définis ; G1_JETSON_ARCH=arm64 essaie l'image du robot sur le PC,
par émulation (lent, pour vérifier l'image avant de l'envoyer). G1_JETSON_RUNTIME=runc ajoute
--runtime runc au lancement (si le runtime nvidia par défaut du Jetson gêne).

Code de sortie : 0 réussi, 1 échec (message en français qui dit quoi faire), 2 commande mal tapée.
Python du système, sans ROS : seuls docker, ssh, scp, tar et gzip sont appelés.
"""
import argparse
import datetime
import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent          # ~/robot-g1/docker
RACINE = DOSSIER.parent                             # ~/robot-g1
sys.path.insert(0, str(DOSSIER))
sys.dont_write_bytecode = True       # pas de __pycache__ dans docker/
import reseau  # noqa: E402  (module voisin, sans dépendance)

IMAGE = 'g1-jetson'
BASE = 'ros:humble-ros-base-jammy'     # image officielle multi-architecture (section 10.2)
NOM_ROBOT = 'g1-jetson'
NOM_LOCAL = 'g1-jetson-local'
HOTE_DEFAUT = 'unitree@192.168.123.164'
ARCHS = ('arm64', 'amd64')
ETIQUETTE = 'fr.robot-g1.image=g1-jetson'
CLE_EMPREINTE = 'fr.robot-g1.empreinte'

# Lancement du conteneur (fixé par le contrat, section 10.2)
ARRET_S = 20                    # --stop-timeout : docker stop attend 20 s avant SIGKILL
CPUS = '4'
MEMOIRE = '4g'
JOURNAL_DOCKER = ['--log-opt', 'max-size=20m', '--log-opt', 'max-file=5']  # le Jetson a peu de place
DELAI_DEMARRAGE_S = 30
GARDE_DEMARRAGE_S = 3.0         # après la ligne de démarrage, le conteneur doit encore tourner
LIGNE_DEMARRAGE = 'g1-jetson : domaine'

# Fichiers de l'image (le contexte de construction n'est jamais le dépôt entier)
FICHIERS_DOCKER = ['demarrer.sh', 'env.sh', 'reseau.py', 'presence.py', 'cyclonedds.xml.modele']
UNITREE_API = RACINE / 'third_party' / 'unitree_ros2' / 'cyclonedds_ws' / 'src' / 'unitree' / 'unitree_api'
UNITREE_HG = UNITREE_API.parent / 'unitree_hg'          # vague 4 : rt/arm_sdk et /lowstate (pilotage)
PAQUETS_WS = ['g1_nav', 'g1_bridge', 'g1_pilotage', 'g1_equipe']   # g1_equipe : à l'assemblage
# Pilotage (vague 4, section 11.5 du plan) : nœud lancé dans le conteneur avec G1_PILOTAGE=1 (défaut
# avec le robot), joint par l'Atelier sur le Wi-Fi avec un jeton partagé
FICHIER_JETON = RACINE / 'opt' / 'jetson' / 'jeton_pilotage'
PORT_PILOTAGE = '8010'
PYTHON_ATELIER = ['atelier/__init__.py', 'atelier/lieu', 'atelier/scan/__init__.py',
                  'atelier/scan/slam_client.py',
                  'atelier/equipe']     # chatbot d'exemple et relais (nœuds de g1_equipe), sans ROS
IGNORES = shutil.ignore_patterns('__pycache__', '*.pyc', '.pytest_cache', 'test', 'tests',
                                 '*.egg-info', '.gitkeep')
DOSSIER_ARCHIVES = RACINE / 'opt' / 'jetson'

# Côté Jetson (chemins relatifs au dossier personnel de unitree)
LIEUX_JETSON = 'robot-g1/lieux'
JOURNAUX_JETSON = 'robot-g1/journaux/jetson'
ARCHIVES_JETSON = 'robot-g1/opt/jetson'
SUJETS_ROBOT = ['/state_estimator/odom_pelvis', '/lf/sportmodestate']
# Caméra de poitrine (vague 5, section 12.7 du plan) : passée au conteneur seulement si elle est là
CAMERA_CONTENEUR = '/dev/g1_camera'   # atelier.lieu.equipe.CAMERA_CONTENEUR (comparé par les tests)
MOTIF_CAMERA = '*See3CAM*-video-index0'
DOSSIER_BY_ID = '/dev/v4l/by-id'      # G1_CAMERA_BY_ID le remplace (tests)
DOSSIER_SYS_VIDEO = '/sys/class/video4linux'   # G1_CAMERA_SYS le remplace (tests)
USB3_MBPS = 5000
# Caméra de la tête (vague 7, section 14.5 du plan) : la RealSense D435i du Jetson, son nœud couleur YUYV
CAMERA_TETE_CONTENEUR = '/dev/g1_camera_tete'
SOURCES_ESSAI_TETE = ('mire', 'fichier')        # G1_CAMERA_TETE_SOURCE : essais sans caméra
FICHIER_TETE_CONTENEUR = '/camera_tete_essai'   # source fichier : le fichier monté en lecture seule
CONTENEUR_CAMERA_SEULE = 'g1-camera-tete'       # la capture seule de bin/g1-camera-tete
# Recherche de la RealSense, la même sur le PC et sur le Jetson (Python du système, sans outil) : une
# ligne camera_tete=<nœud>|<groupe>|<formats>|<nom> par nœud vidéo RealSense (ou pour le nœud donné en
# argument). G1_SYSFS_VIDEO : faux dossier video4linux (tests ; videoN/formats au lieu de l'ioctl).
SCRIPT_REALSENSE = r'''
import fcntl, grp, os, struct, sys
VIDIOC_ENUM_FMT = 0xc0405602          # struct v4l2_fmtdesc (64 octets), pixelformat : octet 44
sysfs = os.environ.get("G1_SYSFS_VIDEO") or "/sys/class/video4linux"
faux = bool(os.environ.get("G1_SYSFS_VIDEO"))

def lire(nom, fichier):
    try:
        with open(os.path.join(sysfs, nom, fichier)) as f:
            return f.read().strip()
    except OSError:
        return ""

def formats(nom):
    if faux:
        return lire(nom, "formats").split()
    try:
        fd = os.open("/dev/" + nom, os.O_RDWR | os.O_NONBLOCK)
    except OSError:
        return []
    trouves = []
    try:
        for i in range(64):
            tampon = bytearray(struct.pack("II", i, 1) + bytes(56))
            try:
                fcntl.ioctl(fd, VIDIOC_ENUM_FMT, tampon)
            except OSError:
                break
            trouves.append(bytes(tampon[44:48]).decode("ascii", "replace"))
    finally:
        os.close(fd)
    return trouves

def groupe(nom):
    try:
        return os.stat("/dev/" + nom).st_gid
    except OSError:
        pass
    if lire(nom, "gid").isdigit():
        return int(lire(nom, "gid"))
    try:
        return grp.getgrnam("video").gr_gid
    except KeyError:
        return 44

voulu = os.path.basename(os.path.realpath(sys.argv[1])) if len(sys.argv) > 1 else ""
try:
    noms = [voulu] if voulu else os.listdir(sysfs)
except OSError:
    noms = []
for n in sorted((n for n in noms if n.startswith("video") and n[5:].isdigit()), key=lambda n: int(n[5:])):
    nom = lire(n, "name")
    if voulu or "RealSense" in nom:
        print("camera_tete=/dev/%s|%d|%s|%s" % (n, groupe(n), ",".join(formats(n)), nom))
'''
# Vitesse maximale des premiers essais (atelier.lieu.robot.VITESSE_MAX_MIN et MESSAGE_VITESSE_MAX_BASSE,
# copiés ici : g1-jetson tourne avec le Python du système, sans l'Atelier ; comparés par les tests)
VITESSE_MAX_MIN = 0.2
VITESSE_MAX_PLAFOND = 0.4
# Marche (16/12/2026) : copie de MARCHES de ws/src/g1_nav/launch/navigation.launch.py (qui lit G1_MARCHE)
MARCHES = ('droite', 'diagonale')
MESSAGE_VITESSE_MAX_BASSE = 'le robot ne marche pas sous 0,2 m/s'
PLACE_MIN_GO = 4.0              # archive (0,45 Go) + image décompressée (1,5 Go) + journaux, avec de la marge
MEMOIRE_MIN_GO = 4.0            # --memory 4g
MOTIF_ID = re.compile(r'^[a-z0-9][a-z0-9_-]{0,39}$')

# Messages d'argparse les plus courants, en français
TRADUCTIONS = [('the following arguments are required:', 'il manque :'),
               ('invalid choice:', 'choix inconnu :'), ('choose from', 'possibles :'),
               ('unrecognized arguments:', 'arguments inconnus :'),
               ('expected one argument', 'il faut une valeur'),
               ('not allowed with argument', 'impossible avec')]


class Erreur(Exception):
    """Échec qui arrête la commande (code 1) ; le message dit à l'utilisateur quoi faire."""


class Analyseur(argparse.ArgumentParser):
    """ArgumentParser qui parle français : aide, titres et messages d'erreur."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, add_help=False, **kwargs)
        self._positionals.title = 'arguments'
        self._optionals.title = 'options'
        self.add_argument('-h', '--help', action='help', help='affiche cette aide et quitte')

    def error(self, message):
        for anglais, francais in TRADUCTIONS:
            message = message.replace(anglais, francais)
        self.print_usage(sys.stderr)
        self.exit(2, f'erreur : {message}\nAide : {self.prog} --help\n')


def dire(texte=''):
    print(texte, flush=True)


# --- Commandes affichées et lancées --------------------------------------------------------

class Brut(str):
    """Morceau de commande à passer tel quel au shell du Jetson (contient $HOME ou $(id -u))."""


def texte_commande(cmd):
    """Une commande (liste) écrite comme dans un terminal ; les Brut ne sont pas protégés."""
    return ' '.join(m if isinstance(m, Brut) else shlex.quote(str(m)) for m in cmd)


def hote_jetson():
    return os.environ.get('G1_JETSON') or HOTE_DEFAUT


def options_ssh():
    # BatchMode : jamais de mot de passe demandé au milieu d'une commande (clé ssh obligatoire)
    options = ['-o', 'BatchMode=yes', '-o', 'ConnectTimeout=5', '-o', 'ServerAliveInterval=5',
               '-o', 'ServerAliveCountMax=3']
    if config := os.environ.get('G1_JETSON_SSH_CONFIG'):
        options.extend(['-F', config])
    return options


def commande_ssh(script, tty=False):
    """ssh vers le Jetson, qui lance « script » (texte du shell distant)."""
    return ['ssh'] + options_ssh() + (['-t'] if tty else []) + [hote_jetson(), script]


class Executeur:
    """Lance les commandes, ou les affiche seulement (--dry-run, « à blanc »)."""

    def __init__(self, a_blanc=False):
        self.a_blanc = a_blanc
        self.affichees = []

    def montrer(self, texte, entree=None):
        self.affichees.append(texte)
        dire(f'  $ {texte}')
        if entree:
            for ligne in entree.rstrip('\n').splitlines():
                dire(f'  | {ligne}')

    def lancer(self, cmd, capturer=True, entree=None, delai=None, toujours=False):
        """subprocess.run ; à blanc, affiche la commande et renvoie un résultat vide (code 0).

        toujours=True : lancée même à blanc (commandes locales qui ne changent rien).
        """
        if self.a_blanc and not toujours:
            self.montrer(texte_commande(cmd), entree)
            return subprocess.CompletedProcess(cmd, 0, '', '')
        try:
            return subprocess.run(cmd, capture_output=capturer, text=True, input=entree,
                                  timeout=delai)
        except FileNotFoundError:
            raise Erreur(f'programme {cmd[0]} introuvable : installez-le') from None
        except subprocess.TimeoutExpired:
            raise Erreur(f'« {texte_commande(cmd)[:120]} » ne répond pas en {delai:.0f} s') from None

    def interactif(self, cmd):
        """Commande qui garde le terminal (journal -f, shell) ; renvoie son code."""
        if self.a_blanc:
            self.montrer(texte_commande(cmd))
            return 0
        try:
            return subprocess.call(cmd)
        except KeyboardInterrupt:
            return 0


def refuser_robot_si_essai(executeur):
    """Aucune commande vers le Jetson pendant les tests (G1_SLAM_FAUX=1), sauf à blanc."""
    if os.environ.get('G1_SLAM_FAUX') == '1' and not executeur.a_blanc:
        raise Erreur('G1_SLAM_FAUX=1 (essais sans robot) : aucune commande n\'est envoyée au '
                     'Jetson. Utilisez --dry-run pour voir ce qui serait lancé, ou --local pour '
                     'le conteneur du PC')


class Cible:
    """Où tourne Docker : sur le PC (local) ou sur le Jetson (par ssh)."""

    def __init__(self, local, executeur):
        self.local = local
        self.executeur = executeur
        if not local:
            refuser_robot_si_essai(executeur)

    @property
    def nom_hote(self):
        return 'le PC' if self.local else f'le Jetson ({hote_jetson()})'

    def docker(self, *args, tty=False):
        if self.local:
            return ['docker', *args]
        return commande_ssh(texte_commande(['docker', *args]), tty=tty)

    def lancer_docker(self, *args, delai=60, toujours=False):
        return self.executeur.lancer(self.docker(*args), delai=delai, toujours=toujours)

    def ssh_script(self, script, delai=60):
        """Script shell lancé sur le Jetson par « bash -s » (texte passé sur l'entrée)."""
        return self.executeur.lancer(commande_ssh('bash -s'), entree=script, delai=delai)


def verifier_ssh(cible):
    """Le Jetson répond-il par ssh, avec une clé ? Sinon, dit quoi faire."""
    if cible.local or cible.executeur.a_blanc:
        return
    r = cible.executeur.lancer(commande_ssh('true'), delai=20)
    if r.returncode != 0:
        message = (r.stderr or '').strip().splitlines()
        detail = message[-1] if message else f'code {r.returncode}'
        raise Erreur(
            f'le Jetson ne répond pas par ssh ({hote_jetson()} : {detail}). Vérifiez le câble et '
            '« source ~/robot-g1/setup/robot.sh » ; la première fois, installez la clé : '
            f'ssh-copy-id {hote_jetson()} (mot de passe 123)')


# --- Le lieu --------------------------------------------------------------------------------

def dossier_lieux():
    """$ATELIER_LIEUX, sinon ~/robot-g1/lieux (comme atelier.dossier_lieux)."""
    return Path(os.environ.get('ATELIER_LIEUX') or RACINE / 'lieux').expanduser()


def resoudre_lieu(texte, etage=None):
    """(dossier du lieu, id) depuis --lieu (id ou chemin) ; vérifie lieu.yaml et la carte."""
    texte = str(texte).strip()
    dossier = dossier_lieux() / texte if MOTIF_ID.match(texte) else Path(texte).expanduser().resolve()
    if not (dossier / 'lieu.yaml').is_file():
        raise Erreur(f'lieu {dossier} introuvable (pas de lieu.yaml) : vérifiez --lieu '
                     '(un id de ~/robot-g1/lieux, ou un chemin)')
    ident = dossier.name
    if not MOTIF_ID.match(ident):
        raise Erreur(f'le dossier du lieu « {ident} » n\'a pas la forme d\'un id (minuscules, '
                     'chiffres, « _ » et « - ») : le conteneur ne pourrait pas le trouver. '
                     'Renommez-le, ou copiez-le avec un id')
    if etage is not None:
        if not MOTIF_ID.match(etage):
            raise Erreur(f'étage « {etage} » : il faut l\'id d\'un étage du lieu (ex. rdc)')
        carte = dossier / 'cartes' / f'{etage}.yaml'
        if not carte.is_file():
            raise Erreur(f'pas de carte {carte} : fabriquez-la d\'abord avec '
                         f'g1-monde generer --lieu {texte} --etage {etage} (ou un scan adopté)')
    return dossier, ident


# --- construire ----------------------------------------------------------------------------

def arch_hote():
    machine = platform.machine().lower()
    return {'x86_64': 'amd64', 'amd64': 'amd64', 'aarch64': 'arm64', 'arm64': 'arm64'}.get(machine, machine)


def emulation_prete(arch):
    """True si l'architecture tourne ici : la même que le PC, ou qemu enregistré dans binfmt."""
    if arch == arch_hote():
        return True
    nom = {'arm64': 'qemu-aarch64', 'amd64': 'qemu-x86_64'}[arch]
    try:
        return Path(f'/proc/sys/fs/binfmt_misc/{nom}').read_text().startswith('enabled')
    except OSError:
        return False


def paquets_ws(racine=RACINE):
    """{paquet: dossier} des paquets de l'image présents dans ws/src (g1_nav, g1_bridge)."""
    return {p: racine / 'ws' / 'src' / p for p in PAQUETS_WS
            if (racine / 'ws' / 'src' / p / 'package.xml').is_file()}


def assembler_contexte(destination, racine=RACINE, incomplet=False):
    """Copie dans « destination » ce que l'image contient. Renvoie la liste des paquets copiés."""
    destination = Path(destination)
    (destination / 'docker').mkdir(parents=True)
    shutil.copy2(racine / 'docker' / 'Dockerfile', destination / 'Dockerfile')
    for nom in FICHIERS_DOCKER:
        shutil.copy2(racine / 'docker' / nom, destination / 'docker' / nom)
    source_api = racine / UNITREE_API.relative_to(RACINE)
    if not (source_api / 'package.xml').is_file():
        raise Erreur(f'messages Unitree introuvables ({source_api}) : relancez '
                     'setup/installer_utilisateur.sh (dépôt unitree_ros2)')
    shutil.copytree(source_api, destination / 'unitree_api', ignore=IGNORES)
    source_hg = racine / UNITREE_HG.relative_to(RACINE)
    if not (source_hg / 'package.xml').is_file():
        raise Erreur(f'messages du G1 introuvables ({source_hg}) : relancez '
                     'setup/installer_utilisateur.sh (dépôt unitree_ros2)')
    shutil.copytree(source_hg, destination / 'unitree_hg', ignore=IGNORES)
    for chemin in PYTHON_ATELIER:
        source = racine / chemin
        cible = destination / 'python' / chemin
        cible.parent.mkdir(parents=True, exist_ok=True)
        if not source.exists():
            raise Erreur(f'{chemin} absent du dépôt ({source}) : il fait partie de l\'image du Jetson')
        if source.is_dir():
            shutil.copytree(source, cible, ignore=IGNORES)
        else:
            shutil.copy2(source, cible)
    trouves = paquets_ws(racine)
    manquants = [p for p in PAQUETS_WS if p not in trouves]
    if manquants and not incomplet:
        raise Erreur(f'paquet {", ".join(manquants)} absent de ws/src : l\'image doit contenir '
                     'g1_nav, g1_bridge et g1_pilotage. Attendez qu\'il soit écrit, ou --incomplet '
                     '(mise au point seulement : sans g1_bridge, le robot ne peut pas marcher)')
    (destination / 'ws').mkdir()
    for paquet, source in trouves.items():
        shutil.copytree(source, destination / 'ws' / paquet, ignore=IGNORES)
    return sorted(trouves)


def empreinte_contexte(dossier, base=''):
    """Empreinte (sha256, 16 caractères) des fichiers du contexte, sauf VERSION, et de l'image de base."""
    dossier = Path(dossier)
    h = hashlib.sha256(base.encode() + b'\0')
    for chemin in sorted(p for p in dossier.rglob('*') if p.is_file()):
        relatif = chemin.relative_to(dossier).as_posix()
        if relatif == 'VERSION':
            continue
        h.update(relatif.encode() + b'\0')
        h.update(oct(chemin.stat().st_mode & 0o111).encode() + b'\0')
        h.update(chemin.read_bytes() + b'\0')
    return h.hexdigest()[:16]


def commit_git(racine=RACINE):
    """« 3f2c1ab », avec « +modifié » si l'arbre a changé depuis ; « inconnu » sans Git."""
    try:
        commit = subprocess.run(['git', '-C', str(racine), 'rev-parse', '--short', 'HEAD'],
                                capture_output=True, text=True, timeout=10)
        if commit.returncode != 0:
            return 'inconnu'
        # --no-optional-locks : lecture seule, l'index n'est pas réécrit
        etat = subprocess.run(['git', '--no-optional-locks', '-C', str(racine), 'status',
                               '--porcelain', '--untracked-files=no'],
                              capture_output=True, text=True, timeout=30)
        return commit.stdout.strip() + ('+modifié' if etat.stdout.strip() else '')
    except (OSError, subprocess.TimeoutExpired):
        return 'inconnu'


def texte_version(arch, empreinte, paquets, commit, date=None):
    date = date or datetime.datetime.now().astimezone().isoformat(timespec='seconds')
    return (f'date={date}\ncommit={commit}\nempreinte={empreinte}\narch={arch}\n'
            f'image={IMAGE}:{arch}\npaquets={" ".join(["unitree_api", "unitree_hg"] + paquets)}\n')


def _descripteur_base(arch):
    """Descripteur (dict) de l'image de base pour cette architecture, ou None."""
    r = subprocess.run(['docker', 'image', 'inspect', '--platform', f'linux/{arch}', BASE,
                        '--format', '{{json .Descriptor}}'], capture_output=True, text=True)
    if r.returncode != 0:
        return None
    try:
        descripteur = json.loads(r.stdout)
    except ValueError:
        return None
    return descripteur if isinstance(descripteur, dict) else None


def base_pour(arch, executeur):
    """Image de base de l'architecture, désignée par l'empreinte de son manifeste.

    Avec le magasin containerd (Docker 29 sur le PC), « ros:humble-ros-base-jammy » désigne les deux
    architectures, et le constructeur classique prenait celle du PC même avec --platform. Un Docker
    plus ancien (le Jetson) ne donne pas ce descripteur : le nom seul suffit, il n'y a qu'une
    architecture.
    """
    descripteur = _descripteur_base(arch)
    if descripteur is None:
        present = subprocess.run(['docker', 'image', 'inspect', BASE], capture_output=True).returncode == 0
        if present and arch == arch_hote():
            return BASE
        commande = ['docker', 'pull', '--platform', f'linux/{arch}', BASE]
        if executeur.a_blanc:
            executeur.montrer(texte_commande(commande))
            return BASE
        dire(f'téléchargement de l\'image de base {BASE} ({arch}) : quelques minutes')
        if subprocess.run(commande).returncode != 0:
            raise Erreur(f'téléchargement de {BASE} ({arch}) impossible : il faut Internet sur ce PC')
        descripteur = _descripteur_base(arch)
    plateforme = (descripteur or {}).get('platform') or {}
    empreinte = (descripteur or {}).get('digest', '')
    if empreinte.startswith('sha256:') and plateforme.get('architecture') == arch:
        return f'{BASE}@{empreinte}'
    return BASE


def commande_build(arch, contexte, empreinte, sans_cache=False, cpus=None, base=BASE):
    cmd = ['docker', 'build', '--platform', f'linux/{arch}', '-t', f'{IMAGE}:{arch}',
           '--build-arg', f'BASE={base}', '--build-arg', f'G1_EMPREINTE={empreinte}']
    if sans_cache:
        cmd.append('--no-cache')
    if cpus:
        cmd += ['--cpuset-cpus', cpus]
    return cmd + [str(contexte)]


def empreinte_image(cible, arch):
    """Empreinte notée dans l'image g1-jetson:<arch> de la cible, ou None si elle n'existe pas."""
    r = cible.lancer_docker('image', 'inspect', '-f', '{{index .Config.Labels "%s"}}' % CLE_EMPREINTE,
                            f'{IMAGE}:{arch}', delai=60, toujours=cible.local)
    if r.returncode != 0:
        return None
    return r.stdout.strip() or None


# Vérifications de l'image (critère 16) : paquets, RMW, Python de l'Atelier, architecture
SCRIPT_VERIFICATION_IMAGE = (
    'source /opt/g1/env.sh >/dev/null && '
    'echo "arch=$(uname -m)" && echo "rmw=$RMW_IMPLEMENTATION" && '
    'for p in g1_nav g1_bridge g1_pilotage unitree_api unitree_hg nav2_bt_navigator rmw_cyclonedds_cpp; do '
    'echo "paquet_$p=$(ros2 pkg prefix $p 2>/dev/null || echo absent)"; done && '
    'python3 -c "import atelier.lieu, atelier.scan.slam_client; print(\'python=ok\')" && '
    'python3 -c "import tornado, atelier.lieu.pilotage; print(\'pilotage=ok\')" && '
    'echo "camera=$(python3 -c \'import PIL, numpy\' 2>/dev/null && command -v v4l2-ctl >/dev/null '
    '&& echo ok || echo absent)" && '
    'echo "camera_usb=$(ros2 pkg executables g1_equipe 2>/dev/null | grep -c camera_usb)" && '
    'echo "version=$(tr \'\\n\' \' \' < /opt/g1/VERSION)"')


def verifier_image(executeur, arch, image=None):
    """Lance les vérifications dans l'image ; renvoie le dict des résultats (Erreur si problème)."""
    image = image or f'{IMAGE}:{arch}'
    cmd = ['docker', 'run', '--rm', '--platform', f'linux/{arch}', '--network', 'none',
           '--entrypoint', 'bash', image, '-c', SCRIPT_VERIFICATION_IMAGE]
    r = executeur.lancer(cmd, delai=300)
    if executeur.a_blanc:
        return {}
    resultats = dict(ligne.split('=', 1) for ligne in r.stdout.splitlines() if '=' in ligne)
    problemes = []
    attendue = {'amd64': 'x86_64', 'arm64': 'aarch64'}[arch]
    if resultats.get('arch') != attendue:
        problemes.append(f'architecture {resultats.get("arch")} au lieu de {attendue}')
    if resultats.get('rmw') != 'rmw_cyclonedds_cpp':
        problemes.append(f'RMW_IMPLEMENTATION={resultats.get("rmw")}')
    for paquet in ['g1_nav', 'unitree_api', 'nav2_bt_navigator', 'rmw_cyclonedds_cpp']:
        if resultats.get(f'paquet_{paquet}', 'absent') == 'absent':
            problemes.append(f'paquet {paquet} absent')
    if resultats.get('python') != 'ok':
        problemes.append('import atelier.lieu, atelier.scan.slam_client impossible')
    if 'paquet_g1_pilotage' in resultats and resultats['paquet_g1_pilotage'] != 'absent':
        # image de la vague 4 : le pilotage aussi (une image plus ancienne n'a pas ces lignes)
        if resultats.get('paquet_unitree_hg', 'absent') == 'absent':
            problemes.append('paquet unitree_hg absent (pilotage des bras)')
        if resultats.get('pilotage') != 'ok':
            problemes.append('import tornado, atelier.lieu.pilotage impossible (nœud pilotage)')
    if 'camera' in resultats:
        # vague 5 : caméra de poitrine (couche 2d : Pillow et v4l2-ctl ; exécutable camera_usb)
        if resultats['camera'] != 'ok':
            problemes.append('Pillow ou v4l2-ctl absent (caméra de poitrine, couche 2d du Dockerfile)')
        if resultats.get('camera_usb', '0') in ('', '0'):
            problemes.append('exécutable camera_usb absent du paquet g1_equipe (caméra de poitrine)')
    if r.returncode != 0 or problemes:
        detail = '; '.join(problemes) or (r.stderr or '').strip()[-300:]
        raise Erreur(f'l\'image {image} ne passe pas ses vérifications : {detail}')
    return resultats


def taille_image(arch):
    r = subprocess.run(['docker', 'image', 'inspect', '-f', '{{.Size}}', f'{IMAGE}:{arch}'],
                       capture_output=True, text=True)
    try:
        return int(r.stdout.strip())
    except ValueError:
        return None


def preparer_contexte_seul(args):
    """--contexte DOSSIER : le contexte de construction, pour construire ailleurs (sur le Jetson)."""
    dossier = Path(args.contexte).expanduser().resolve()
    if dossier.exists() and any(dossier.iterdir()):
        raise Erreur(f'{dossier} existe et n\'est pas vide : donnez un dossier nouveau')
    if dossier.exists():
        dossier.rmdir()
    paquets = assembler_contexte(dossier, incomplet=args.incomplet)
    empreinte = empreinte_contexte(dossier, BASE)
    (dossier / 'VERSION').write_text(texte_version(args.arch, empreinte, paquets, commit_git()),
                                     encoding='utf-8')
    dire(f'contexte de construction de {IMAGE}:{args.arch} prêt dans {dossier} '
         f'({sum(f.stat().st_size for f in dossier.rglob("*") if f.is_file()) / 1e6:.1f} Mo).')
    dire('Pour construire sur une machine de cette architecture (le Jetson, avec Internet) :')
    dire(f'  docker build -t {IMAGE}:{args.arch} --build-arg G1_EMPREINTE={empreinte} {dossier.name}')
    return 0


def construire(args, executeur):
    arch = args.arch
    if args.contexte:
        return preparer_contexte_seul(args)
    if not emulation_prete(arch):
        raise Erreur(f'ce PC ne sait pas faire tourner des programmes {arch} : installez '
                     'l\'émulation (sudo apt install qemu-user-static binfmt-support), puis '
                     'recommencez')
    contexte = Path(tempfile.mkdtemp(prefix=f'g1_jetson_contexte_{arch}_'))
    try:
        paquets = assembler_contexte(contexte, incomplet=args.incomplet)
        if 'g1_bridge' not in paquets:
            dire('attention : g1_bridge absent de ws/src, image incomplète (pas de pont vers la marche)')
        base = base_pour(arch, executeur)
        empreinte = empreinte_contexte(contexte, base)
        dire(f'g1-jetson construire : image {IMAGE}:{arch}, paquets unitree_api {" ".join(paquets)}, '
             f'empreinte {empreinte}, base {base}')
        cible = Cible(local=True, executeur=executeur)
        existante = empreinte_image(cible, arch)
        if existante == empreinte and not args.sans_cache:
            dire(f'image {IMAGE}:{arch} déjà à jour (même empreinte) : elle est réutilisée')
            if not executeur.a_blanc:
                verifier_image(executeur, arch)
                dire('vérifications de l\'image : réussies')
            return 0
        (contexte / 'VERSION').write_text(texte_version(arch, empreinte, paquets, commit_git()),
                                          encoding='utf-8')
        cmd = commande_build(arch, contexte, empreinte, args.sans_cache,
                             os.environ.get('G1_JETSON_CPUS_CONSTRUCTION'), base)
        if executeur.a_blanc:
            executeur.montrer(texte_commande(cmd))
            executeur.montrer(texte_commande(['docker', 'run', '--rm', '--platform', f'linux/{arch}',
                                              '--network', 'none', '--entrypoint', 'bash',
                                              f'{IMAGE}:{arch}', '-c', '…vérifications…']))
            return 0
        if arch != arch_hote():
            dire(f'construction par émulation ({arch} sur {arch_hote()}) : 5 à 30 min la première '
                 'fois selon le PC et Internet (4 min sur le PC du projet), 1 à 2 min ensuite')
        journal = RACINE / 'journaux' / f'jetson_construire_{arch}.log'
        journal.parent.mkdir(parents=True, exist_ok=True)
        debut = time.monotonic()
        code = construire_avec_journal(cmd, journal)
        duree = time.monotonic() - debut
        if code != 0:
            raise Erreur(f'la construction a échoué (code {code}) après {duree / 60:.1f} min : '
                         f'voir {journal}. Sans Internet, les paquets apt ne peuvent pas être '
                         'téléchargés')
        # Les anciennes versions de l'image, devenues sans étiquette, sont effacées
        subprocess.run(['docker', 'image', 'prune', '-f', '--filter', f'label={ETIQUETTE}'],
                       capture_output=True, text=True)
        taille = taille_image(arch)
        dire(f'image {IMAGE}:{arch} construite en {duree / 60:.1f} min'
             + (f', {taille / 1e9:.2f} Go' if taille else '') + f' (journal : {journal})')
        verifier_image(executeur, arch)
        dire('vérifications de l\'image : réussies (architecture, paquets, RMW, Python)')
        return 0
    finally:
        shutil.rmtree(contexte, ignore_errors=True)


def construire_avec_journal(cmd, journal):
    """docker build, sortie à l'écran et dans le journal ; renvoie le code."""
    with open(journal, 'w', encoding='utf-8') as sortie:
        sortie.write(f'$ {texte_commande(cmd)}\n')
        processus = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     text=True, errors='replace')
        try:
            for ligne in processus.stdout:
                sortie.write(ligne)
                sortie.flush()
                if ligne.startswith(('Step ', 'Successfully', ' ---> Running', 'ERROR', 'error')) \
                        or 'Setting up ros-humble-navigation2' in ligne or 'Finished <<<' in ligne:
                    dire('  ' + ligne.rstrip())
        except KeyboardInterrupt:
            processus.terminate()
            raise
        return processus.wait()


# --- envoyer -------------------------------------------------------------------------------

def chemin_archive(arch='arm64'):
    return DOSSIER_ARCHIVES / f'{IMAGE}_{arch}.tar.gz'


def commandes_envoi(archive):
    """Commandes de l'envoi, dans l'ordre : (texte, liste ou None pour un tube)."""
    distante = f'{ARCHIVES_JETSON}/{archive.name}'
    return {
        'save': f'docker save {IMAGE}:arm64 | gzip -1 > {shlex.quote(str(archive))}',
        'mkdir': commande_ssh(f'mkdir -p {ARCHIVES_JETSON} {LIEUX_JETSON} {JOURNAUX_JETSON}'),
        'scp': ['scp'] + options_ssh() + [str(archive), f'{hote_jetson()}:{distante}'],
        'load': commande_ssh(f'gunzip -c {distante} | docker load && rm -f {distante}'),
    }


def envoyer(args, executeur):
    cible = Cible(local=False, executeur=executeur)
    locale = Cible(local=True, executeur=executeur)
    empreinte = empreinte_image(locale, 'arm64')
    if empreinte is None:
        if not executeur.a_blanc:
            raise Erreur(f'pas d\'image {IMAGE}:arm64 sur ce PC : g1-jetson construire')
        dire(f'attention : pas d\'image {IMAGE}:arm64 sur ce PC (à construire d\'abord)')
    archive = chemin_archive()
    cmds = commandes_envoi(archive)
    verifier_ssh(cible)
    marque = archive.with_name(archive.name + '.empreinte')
    a_jour = archive.is_file() and marque.is_file() and marque.read_text().strip() == empreinte
    if executeur.a_blanc:
        dire('1/4 archive de l\'image')
        executeur.montrer(cmds['save'])
    elif a_jour:
        dire(f'archive {archive} déjà à jour : elle est réutilisée')
    else:
        dire(f'1/4 archive de l\'image : {archive} (quelques minutes)')
        DOSSIER_ARCHIVES.mkdir(parents=True, exist_ok=True)
        temporaire = archive.with_name(archive.name + '.tmp')
        with open(temporaire, 'wb') as fichier:
            save = subprocess.Popen(['docker', 'save', f'{IMAGE}:arm64'], stdout=subprocess.PIPE)
            gzip = subprocess.run(['gzip', '-1'], stdin=save.stdout, stdout=fichier)
            save.stdout.close()
            if save.wait() != 0 or gzip.returncode != 0:
                temporaire.unlink(missing_ok=True)
                raise Erreur('docker save | gzip a échoué : place libre sur le PC ?')
        temporaire.replace(archive)
        marque.write_text(empreinte + '\n')
    taille = archive.stat().st_size if archive.is_file() else 0
    if not executeur.a_blanc:
        place = place_jetson(cible)
        besoin = 4.5 * taille
        if place is not None and place < besoin:
            raise Erreur(f'le Jetson n\'a que {place / 1e9:.1f} Go libres, il en faut environ '
                         f'{besoin / 1e9:.1f} (archive et image). Faites de la place : '
                         'docker image prune, anciens fichiers')
    dire('2/4 dossiers sur le Jetson')
    r = executeur.lancer(cmds['mkdir'], delai=30)
    if r.returncode != 0:
        raise Erreur(f'création des dossiers sur le Jetson impossible : {r.stderr.strip()}')
    dire(f'3/4 copie de l\'archive ({taille / 1e9:.2f} Go) par scp : une minute environ au câble'
         if taille else '3/4 copie de l\'archive par scp')
    r = executeur.lancer(cmds['scp'], capturer=False, delai=3600)
    if r.returncode != 0:
        raise Erreur('la copie par scp a échoué : câble, place libre sur le Jetson ?')
    dire('4/4 docker load sur le Jetson (une à quelques minutes)')
    r = executeur.lancer(cmds['load'], capturer=False, delai=3600)
    if r.returncode != 0:
        raise Erreur('docker load a échoué sur le Jetson : voir le message ci-dessus. Plan B : '
                     'docs/jetson.md, « construire sur le Jetson »')
    if executeur.a_blanc:
        return 0
    distante = empreinte_image(cible, 'arm64')
    if distante != empreinte:
        raise Erreur(f'l\'image du Jetson ({distante}) n\'est pas celle du PC ({empreinte})')
    dire(f'image {IMAGE}:arm64 chargée sur le Jetson (empreinte {empreinte}). '
         'Ensuite : g1-jetson demarrer --lieu L --etage E')
    return 0


def place_jetson(cible):
    """Octets libres dans le dossier personnel du Jetson (None si inconnu)."""
    r = cible.executeur.lancer(commande_ssh("df -Pk \"$HOME\" | awk 'NR==2 {print $4}'"), delai=30)
    try:
        return int(r.stdout.strip()) * 1024
    except ValueError:
        return None


# --- lieu ----------------------------------------------------------------------------------

def commandes_lieu(dossier, ident):
    """Copie du lieu sur le Jetson : tar local (sans scans/) | ssh qui remplace l'ancien dossier."""
    tar = ['tar', '-C', str(dossier.parent), '--exclude', f'{ident}/scans', '-czf', '-', ident]
    nouveau = f'.{ident}.nouveau'
    script = (f'set -e; mkdir -p {LIEUX_JETSON}; cd {LIEUX_JETSON}; rm -rf {nouveau}; '
              f'mkdir {nouveau}; tar -xzf - -C {nouveau}; rm -rf {ident}; mv {nouveau}/{ident} {ident}; '
              f'rmdir {nouveau}')
    return tar, commande_ssh(script)


def copier_lieu(executeur, dossier, ident):
    tar, ssh = commandes_lieu(dossier, ident)
    if executeur.a_blanc:
        executeur.montrer(f'{texte_commande(tar)} | {texte_commande(ssh)}')
        return
    emballage = subprocess.Popen(tar, stdout=subprocess.PIPE)
    r = subprocess.run(ssh, stdin=emballage.stdout, capture_output=True, text=True, timeout=600)
    emballage.stdout.close()
    if emballage.wait() != 0 or r.returncode != 0:
        raise Erreur(f'copie du lieu {ident} sur le Jetson impossible : {r.stderr.strip()}')
    dire(f'lieu {ident} copié dans ~/{LIEUX_JETSON}/{ident} du Jetson (sans scans/)')


def lieu(args, executeur):
    cible = Cible(local=False, executeur=executeur)
    dossier, ident = resoudre_lieu(args.lieu)
    verifier_ssh(cible)
    copier_lieu(executeur, dossier, ident)
    return 0


# --- demarrer, arreter, etat, journal, shell -----------------------------------------------

def arch_conteneur(local):
    """arm64 sur le robot ; sur le PC, celle du PC, ou G1_JETSON_ARCH (image du robot par émulation)."""
    if not local:
        return 'arm64'
    arch = os.environ.get('G1_JETSON_ARCH') or arch_hote()
    if arch not in ARCHS:
        raise Erreur(f'G1_JETSON_ARCH={arch} : arm64 ou amd64')
    if not emulation_prete(arch):
        raise Erreur(f'ce PC ne fait pas tourner l\'architecture {arch} : installez qemu-user-static')
    return arch


def image_conteneur(local, arch):
    """g1-jetson:<arch>, ou sur le PC G1_JETSON_IMAGE (essais : une image locale dérivée, par exemple)."""
    autre = (os.environ.get('G1_JETSON_IMAGE') or '').strip()
    if not local or not autre:
        return f'{IMAGE}:{arch}'
    if not re.fullmatch(r'[a-z0-9][a-z0-9._/-]{0,127}(:[A-Za-z0-9._-]{1,128})?', autre):
        raise Erreur(f'G1_JETSON_IMAGE={autre} : un nom d\'image Docker (ex. g1-jetson-essai:amd64)')
    return autre


def nom_conteneur(local):
    return (os.environ.get('G1_JETSON_NOM') or NOM_LOCAL) if local else NOM_ROBOT


def arguments_run(nom, image, utilisateur, lieux, journaux, environnement, runtime=None, peripheriques=()):
    """docker run du contrat (section 10.2) : réseau de l'hôte, pas de redémarrage, lieux en lecture seule.

    runtime : G1_JETSON_RUNTIME (ex. runc), si le runtime par défaut du Jetson (nvidia ?) gêne.
    peripheriques : options de la caméra (options_camera, vague 5), après --memory.
    """
    cmd = ['docker', 'run', '-d', '--name', nom, '--network', 'host', '--init', '--restart', 'no',
           '--stop-timeout', str(ARRET_S), '--user', utilisateur, '--cpus', CPUS, '--memory', MEMOIRE]
    cmd += list(peripheriques)
    if runtime:
        if not re.fullmatch(r'[a-z][a-z0-9_.-]{0,30}', runtime):
            raise Erreur(f'G1_JETSON_RUNTIME={runtime} : un nom de runtime Docker (ex. runc)')
        cmd += ['--runtime', runtime]
    cmd += JOURNAL_DOCKER
    for cle, valeur in environnement:
        cmd += ['-e', f'{cle}={valeur}']
    cmd += ['-v', lieux, '-v', journaux, image]
    return cmd


def environnement_conteneur(args, local, ident):
    """Variables du conteneur, dans l'ordre du contrat ; puis celles transmises du terminal."""
    domaine = os.environ.get('ROS_DOMAIN_ID', '0') if local else '0'
    if not re.fullmatch(r'\d{1,3}', domaine) or int(domaine) > 232:
        raise Erreur(f'ROS_DOMAIN_ID={domaine} : il faut un nombre de 0 à 232')
    interfaces = os.environ.get('G1_INTERFACES') or ('defaut' if local else 'auto')
    env = [('ROS_DOMAIN_ID', domaine), ('G1_INTERFACES', interfaces)]
    if args.veille:
        env.append(('G1_LANCEMENT', 'veille'))
    else:
        env += [('G1_LIEU', ident), ('G1_ETAGE', args.etage), ('G1_LANCEMENT', 'navigation')]
    if args.localisation:
        env.append(('G1_LOCALISATION', args.localisation))
    if args.wifi:
        reseau._noms(args.wifi, '--wifi')
        env.append(('G1_WIFI', args.wifi))
    if args.pair:
        env.append(('G1_PAIRS', ','.join(reseau.lire_pairs(','.join(args.pair)))))
    simu = os.environ.get('G1_SIMU')
    if simu:
        if simu not in ('true', 'false'):
            raise Erreur(f'G1_SIMU={simu} : true ou false')
        env.append(('G1_SIMU', simu))
    vitesse = (getattr(args, 'vitesse_max', None) or os.environ.get('G1_VITESSE_MAX') or '').strip()
    if vitesse:             # navigation (pont) et pilotage (joystick, pas des chorégraphies), même en veille
        env.append(('G1_VITESSE_MAX', lire_vitesse_max(vitesse)))
    marche = (getattr(args, 'marche', None) or os.environ.get('G1_MARCHE') or '').strip().lower()
    if marche:              # 16/12/2026 : droite (défaut du lancement) ou diagonale (la marche d'avant, en secours)
        env.append(('G1_MARCHE', lire_marche(marche)))
    if os.environ.get('G1_CYCLONEDDS_URI'):
        env.append(('G1_CYCLONEDDS_URI', os.environ['G1_CYCLONEDDS_URI']))
    env += environnement_pilotage(local)
    return env


def environnement_pilotage(local):
    """Variables du nœud pilotage (vague 4) : G1_PILOTAGE (1 par défaut avec le robot, 0 sur le PC),
    G1_PILOTAGE_PORT et le jeton G1_PILOTAGE_JETON (exigé sur le Wi-Fi : sans lui, le nœud n'accepte
    que le Jetson lui-même)."""
    pilotage = os.environ.get('G1_PILOTAGE') or ('0' if local else '1')
    if pilotage not in ('0', '1'):
        raise Erreur(f'G1_PILOTAGE={pilotage} : 1 (nœud pilotage lancé dans le conteneur) ou 0')
    env = [('G1_PILOTAGE', pilotage)]
    if pilotage == '0':
        return env
    port = os.environ.get('G1_PILOTAGE_PORT') or PORT_PILOTAGE
    if not re.fullmatch(r'\d{4,5}', port) or not 1024 <= int(port) <= 65535:
        raise Erreur(f'G1_PILOTAGE_PORT={port} : un port de 1024 à 65535 (8010 par défaut)')
    env.append(('G1_PILOTAGE_PORT', port))
    jeton = lire_jeton_pilotage()
    if jeton:
        env.append(('G1_PILOTAGE_JETON', jeton))      # sans jeton : le nœud n'accepte que 127.0.0.1
    return env


def lire_jeton_pilotage():
    """Jeton partagé du pilotage : $G1_PILOTAGE_JETON, sinon le fichier opt/jetson/jeton_pilotage."""
    if os.environ.get('G1_PILOTAGE_JETON'):
        return os.environ['G1_PILOTAGE_JETON'].strip()
    fichier = Path(os.environ.get('G1_PILOTAGE_JETON_FICHIER') or FICHIER_JETON)
    try:
        return fichier.read_text(encoding='utf-8').strip()
    except OSError:
        return ''


def creer_jeton_pilotage(executeur):
    """Crée le jeton du pilotage (robot) s'il n'existe pas ; l'Atelier le relit dans le même fichier."""
    if lire_jeton_pilotage() or (os.environ.get('G1_PILOTAGE') or '1') == '0':
        return
    fichier = Path(os.environ.get('G1_PILOTAGE_JETON_FICHIER') or FICHIER_JETON)
    if executeur.a_blanc:
        executeur.montrer(f'(jeton du pilotage créé dans {fichier})')
        os.environ['G1_PILOTAGE_JETON'] = 'jeton-du-pilotage'
        return
    import secrets
    fichier.parent.mkdir(parents=True, exist_ok=True)
    fichier.write_text(secrets.token_urlsafe(24) + '\n', encoding='utf-8')
    fichier.chmod(0o600)
    dire(f'jeton du pilotage créé : {fichier} (l\'Atelier le lit pour joindre le nœud pilotage par le Wi-Fi)')


def lire_marche(texte):
    """--marche ou G1_MARCHE : diagonale (la marche d'avant le 16/12/2026, avec le pas de côté : défaut du lancement)
    ou droite (le robot pivote sur place vers son chemin, puis avance face à lui). Le lancement de la navigation
    lit G1_MARCHE."""
    marche = str(texte).strip().lower()
    if marche not in MARCHES:
        raise Erreur(f'marche « {texte} » inconnue : droite (le robot avance face à son chemin) ou diagonale '
                     '(la marche d\'avant le 16/12, avec le pas de côté)')
    return marche


def lire_vitesse_max(texte):
    """--vitesse-max ou G1_VITESSE_MAX : vitesse en m/s, de 0,2 (le robot ne fait aucun pas en dessous,
    mesuré le 27/10) à 0,4 (plafond du pont)."""
    try:
        vitesse = float(texte.replace(',', '.'))
    except ValueError:
        vitesse = float('nan')
    if 0.0 < vitesse < VITESSE_MAX_MIN:
        raise Erreur(f'vitesse maximale « {texte} » : {MESSAGE_VITESSE_MAX_BASSE} (mesuré le 27/10) ; '
                     f'mettez au moins {VITESSE_MAX_MIN:g}')
    if not VITESSE_MAX_MIN <= vitesse <= VITESSE_MAX_PLAFOND:
        raise Erreur(f'vitesse maximale « {texte} » : il faut une vitesse en m/s, de {VITESSE_MAX_MIN:g} '
                     f'(le robot ne marche pas en dessous) à {VITESSE_MAX_PLAFOND:g} (plafond du pont), '
                     'par exemple 0.2')
    return f'{vitesse:g}'


# --- Caméra de poitrine (vague 5, section 12.7 du plan) --------------------------------------

def _debit_usb(nom_video):
    """Débit du lien USB (Mbit/s) de /dev/videoN, lu dans /sys (ou G1_CAMERA_SYS), ou None."""
    dossier = Path(os.environ.get('G1_CAMERA_SYS') or DOSSIER_SYS_VIDEO)
    try:
        return int(float((dossier / nom_video / 'device' / '..' / 'speed').read_text().strip()))
    except (OSError, ValueError):
        return None


def camera_locale(chemin):
    """{by_id, chemin (résolu, /dev/videoN), gid, usb_mbps} d'un périphérique de ce PC, ou None."""
    try:
        resolu = os.path.realpath(chemin)
        gid = os.stat(resolu).st_gid
    except OSError:
        return None
    return {'by_id': str(chemin), 'chemin': resolu, 'gid': gid, 'usb_mbps': _debit_usb(Path(resolu).name)}


def cameras_locales():
    """Les See3CAM branchées sur ce PC (dossier by-id : /dev/v4l/by-id, ou G1_CAMERA_BY_ID)."""
    dossier = Path(os.environ.get('G1_CAMERA_BY_ID') or DOSSIER_BY_ID)
    try:
        liens = sorted(dossier.glob(MOTIF_CAMERA))
    except OSError:
        return []
    return [c for c in (camera_locale(lien) for lien in liens if lien.exists()) if c]


def script_camera(voulue=None):
    """Script shell du Jetson : une ligne camera=<by-id>|<résolu>|<gid>|<débit USB> par See3CAM
    (ou pour le chemin « voulue »)."""
    motif = shlex.quote(voulue) if voulue else f'{DOSSIER_BY_ID}/{MOTIF_CAMERA}'
    return (f'for d in {motif}; do [ -e "$d" ] || continue; v=$(readlink -f "$d"); n=${{v##*/}}; '
            'echo "camera=$d|$v|$(stat -L -c %g "$d")|$(cat /sys/class/video4linux/$n/device/../speed '
            '2>/dev/null)"; done; true')


def lire_cameras(texte):
    """Caméras de la sortie de script_camera : [{by_id, chemin, gid, usb_mbps}]."""
    cameras = []
    for ligne in str(texte).splitlines():
        if not ligne.startswith('camera='):
            continue
        morceaux = ligne[len('camera='):].split('|')
        if len(morceaux) != 4 or not morceaux[1].startswith('/dev/') or not morceaux[2].isdigit():
            continue
        try:
            debit = int(float(morceaux[3])) if morceaux[3].strip() else None
        except ValueError:
            debit = None
        cameras.append({'by_id': morceaux[0], 'chemin': morceaux[1], 'gid': int(morceaux[2]), 'usb_mbps': debit})
    return cameras


def camera_du_lieu(dossier):
    """Le « peripherique » de camera.yaml du lieu s'il est un nom stable (/dev/v4l/by-id/…), sinon None.
    (Un /dev/videoN du PC ne dit rien du Jetson.)"""
    if dossier is None:
        return None
    try:
        texte = (Path(dossier) / 'camera.yaml').read_text(encoding='utf-8')
    except OSError:
        return None
    m = re.search(r'^\s*peripherique:\s*["\']?(/dev/v4l/by-id/[^\s"\'#]+)', texte, re.M)
    return m.group(1) if m else None


def options_camera(camera):
    """(options de docker run, variables du conteneur) pour une caméra trouvée."""
    return (['--device', f'{camera["chemin"]}:{CAMERA_CONTENEUR}', '--group-add', str(camera['gid'])],
            [('G1_CAMERA', CAMERA_CONTENEUR)])


def texte_usb(camera):
    """Avertissement si la caméra n'est pas sur un port USB 3, sinon ''."""
    debit = camera.get('usb_mbps')
    if debit is not None and debit < USB3_MBPS:
        return (f'attention : la caméra est branchée en USB 2 ({debit} Mbit/s) : 1280 × 720 à 30 images par '
                'seconde ne passe pas ; branchez-la sur un port USB 3 (bleu)')
    return ''


def choisir_camera(cible, dossier_lieu=None):
    """La caméra à passer au conteneur : (caméra ou None, message). G1_CAMERA=0 : aucune ;
    G1_CAMERA=/dev/… : celle-là ; sinon le nom stable de camera.yaml, puis la première See3CAM.
    Ne lève jamais d'erreur : sans caméra, le conteneur démarre sans."""
    demande = (os.environ.get('G1_CAMERA') or '').strip()
    if demande == '0':
        return None, 'caméra : non (G1_CAMERA=0)'
    if demande and not demande.startswith('/dev/'):
        return None, f'caméra : G1_CAMERA={demande} ignoré (0, ou un chemin /dev/…) : conteneur sans caméra'
    voulue = demande or camera_du_lieu(dossier_lieu)
    if cible.local:
        cameras = [c for c in [camera_locale(voulue)] if c] if voulue else cameras_locales()
    elif cible.executeur.a_blanc:
        cible.executeur.montrer(texte_commande(commande_ssh(script_camera(voulue))))
        return None, ('caméra : à blanc, la caméra du Jetson n\'est pas cherchée ; branchée, elle ajouterait '
                      f'--device <…>:{CAMERA_CONTENEUR} --group-add <groupe> -e G1_CAMERA={CAMERA_CONTENEUR}')
    else:
        r = cible.executeur.lancer(commande_ssh(script_camera(voulue)), delai=30)
        cameras = lire_cameras(r.stdout) if r.returncode == 0 else []
    if not cameras:
        quoi = voulue or f'{DOSSIER_BY_ID}/{MOTIF_CAMERA}'
        return None, f'caméra : pas de caméra See3CAM sur {cible.nom_hote} ({quoi}) : conteneur lancé sans caméra'
    camera = cameras[0]
    message = f'caméra : {camera["by_id"]} → {camera["chemin"]} (dans le conteneur : {CAMERA_CONTENEUR})'
    usb = texte_usb(camera)
    return camera, message + (f'\n{usb}' if usb else '')


# --- Caméra de la tête (vague 7, section 14.5 du plan) ----------------------------------------

def lire_realsenses(texte):
    """Nœuds vidéo de la sortie de SCRIPT_REALSENSE : [{chemin, gid, formats, nom, yuyv}] ; et l'état du
    conteneur de la capture seule (ligne capture_seule=…, sur le Jetson), ou ''."""
    noeuds, capture_seule = [], ''
    for ligne in str(texte).splitlines():
        if ligne.startswith('capture_seule='):
            capture_seule = ligne[len('capture_seule='):].strip()
            continue
        if not ligne.startswith('camera_tete='):
            continue
        morceaux = ligne[len('camera_tete='):].split('|', 3)
        if len(morceaux) != 4 or not re.fullmatch(r'/dev/video\d+', morceaux[0]) or not morceaux[1].isdigit():
            continue
        formats = [f for f in morceaux[2].split(',') if f]
        noeuds.append({'chemin': morceaux[0], 'gid': int(morceaux[1]), 'formats': formats,
                       'nom': morceaux[3].strip(), 'yuyv': 'YUYV' in formats})
    return noeuds, capture_seule


def realsenses_locales(voulue=None):
    """Les nœuds vidéo RealSense de ce PC (ou le nœud voulu), par SCRIPT_REALSENSE (G1_SYSFS_VIDEO : faux)."""
    try:
        r = subprocess.run([sys.executable, '-c', SCRIPT_REALSENSE] + ([voulue] if voulue else []),
                           capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return lire_realsenses(r.stdout)[0] if r.returncode == 0 else []


def script_realsense_jetson(voulue=None):
    """Script shell du Jetson : la recherche de la RealSense (python3 du Jetson), puis l'état du conteneur
    de la capture seule (g1-camera-tete demarrer), qui tiendrait la caméra."""
    return (texte_commande(['python3', '-c', SCRIPT_REALSENSE] + ([voulue] if voulue else []))
            + f"; echo \"capture_seule=$(docker inspect -f '{{{{.State.Status}}}}' {CONTENEUR_CAMERA_SEULE} "
            '2>/dev/null)"; true')


def options_camera_tete(noeud):
    """(options de docker run, variables du conteneur) pour le nœud couleur de la RealSense."""
    return (['--device', f'{noeud["chemin"]}:{CAMERA_TETE_CONTENEUR}', '--group-add', str(noeud['gid'])],
            [('G1_CAMERA_TETE', CAMERA_TETE_CONTENEUR)])


def source_essai_tete(local):
    """G1_CAMERA_TETE_SOURCE (mire ou fichier) : (options, variables, message), ou None sans essai.
    Erreur pour une valeur inconnue, ou pour fichier sans G1_CAMERA_TETE_FICHIER (ou sur le robot)."""
    source = (os.environ.get('G1_CAMERA_TETE_SOURCE') or '').strip()
    if not source:
        return None
    if source not in SOURCES_ESSAI_TETE:
        raise Erreur(f'G1_CAMERA_TETE_SOURCE={source} : mire ou fichier (essais sans la RealSense)')
    if source == 'mire':
        return [], [('G1_CAMERA_TETE_SOURCE', 'mire')], \
            'caméra de la tête : image de test (G1_CAMERA_TETE_SOURCE=mire), sans la RealSense'
    fichier = Path(os.environ.get('G1_CAMERA_TETE_FICHIER') or '').expanduser()
    if not local:
        raise Erreur('G1_CAMERA_TETE_SOURCE=fichier : seulement avec --local (le fichier est sur le PC)')
    if not str(fichier) or not fichier.is_file():
        raise Erreur('G1_CAMERA_TETE_SOURCE=fichier : il faut G1_CAMERA_TETE_FICHIER, un fichier d\'images '
                     '(YUYV, photo ou vidéo) de ce PC')
    return (['-v', f'{fichier.resolve()}:{FICHIER_TETE_CONTENEUR}:ro'],
            [('G1_CAMERA_TETE_SOURCE', 'fichier'), ('G1_CAMERA_TETE_FICHIER', FICHIER_TETE_CONTENEUR)],
            f'caméra de la tête : images du fichier {fichier} (G1_CAMERA_TETE_SOURCE=fichier)')


def choisir_camera_tete(cible):
    """La caméra de la tête à passer au conteneur : {options, env, message, capture_seule}.

    G1_CAMERA_TETE=0 : aucune ; G1_CAMERA_TETE_SOURCE=mire|fichier : une source d'essai ;
    G1_CAMERA_TETE=/dev/… : ce nœud ; sinon le premier nœud RealSense qui donne du YUYV. Ne lève jamais
    d'erreur pour une caméra absente : le conteneur démarre sans (seule une variable d'essai fausse est
    refusée). capture_seule : le conteneur de g1-camera-tete tourne sur le Jetson (à arrêter)."""
    rien = {'options': [], 'env': [], 'capture_seule': False}
    demande = (os.environ.get('G1_CAMERA_TETE') or '').strip()
    if demande == '0':
        return dict(rien, message='caméra de la tête : non (G1_CAMERA_TETE=0)')
    essai = source_essai_tete(cible.local)
    if essai is not None:
        return dict(rien, options=essai[0], env=essai[1], message=essai[2])
    if demande and not demande.startswith('/dev/'):
        return dict(rien, message=f'caméra de la tête : G1_CAMERA_TETE={demande} ignoré (0, ou un chemin /dev/…) : '
                                  'conteneur sans caméra de la tête')
    capture_seule = ''
    if cible.local:
        noeuds = realsenses_locales(demande or None)
    elif cible.executeur.a_blanc:
        cible.executeur.montrer(texte_commande(commande_ssh(script_realsense_jetson(demande or None))))
        return dict(rien, message=('caméra de la tête : à blanc, la RealSense du Jetson n\'est pas cherchée ; '
                                   f'trouvée, elle ajouterait --device <nœud couleur>:{CAMERA_TETE_CONTENEUR} '
                                   f'--group-add <groupe> -e G1_CAMERA_TETE={CAMERA_TETE_CONTENEUR}'))
    else:
        r = cible.executeur.lancer(commande_ssh(script_realsense_jetson(demande or None)), delai=30)
        noeuds, capture_seule = lire_realsenses(r.stdout) if r.returncode == 0 else ([], '')
    couleur = next((n for n in noeuds if n['yuyv']), None)
    seule = capture_seule in ('running', 'restarting', 'paused', 'created')
    if couleur is None:
        if noeuds:
            vus = ', '.join(f'{n["chemin"]} ({"/".join(n["formats"]) or "aucun format"})' for n in noeuds)
            quoi = f'aucun nœud de la RealSense ne donne du YUYV ({vus})'
        else:
            quoi = f'pas de RealSense sur {cible.nom_hote}' + (f' ({demande})' if demande else '')
        return dict(rien, message=f'caméra de la tête : {quoi} : conteneur lancé sans caméra de la tête '
                                  '(pas de recalage sur les mires)')
    options, env = options_camera_tete(couleur)
    return {'options': options, 'env': env, 'capture_seule': seule,
            'message': (f'caméra de la tête : {couleur["nom"] or "nœud imposé"} {couleur["chemin"]} '
                        f'(couleur YUYV) → {CAMERA_TETE_CONTENEUR} (dans le conteneur)')}


def ajouter_peripheriques(peripheriques, options):
    """Ajoute les options d'une caméra à celles du lancement, sans répéter un même --group-add (la
    See3CAM et la RealSense sont toutes deux dans le groupe video)."""
    resultat = list(peripheriques)
    i = 0
    while i < len(options):
        option, valeur = options[i], options[i + 1]
        if option != '--group-add' or not any(resultat[j] == '--group-add' and resultat[j + 1] == valeur
                                              for j in range(len(resultat) - 1)):
            resultat += [option, valeur]
        i += 2
    return resultat


def etat_docker(cible, nom):
    """{'status', 'code', 'image', 'debut', 'env'} du conteneur, ou None s'il n'existe pas."""
    r = cible.lancer_docker('inspect', nom, delai=30, toujours=cible.local)
    if r.returncode != 0 or not r.stdout.strip():
        return None
    try:
        infos = json.loads(r.stdout)[0]
    except (ValueError, IndexError):
        return None
    env = dict(e.split('=', 1) for e in infos.get('Config', {}).get('Env', []) if '=' in e)
    etat = infos.get('State', {})
    return {'status': etat.get('Status'), 'code': etat.get('ExitCode'),
            'image': infos.get('Config', {}).get('Image'), 'debut': etat.get('StartedAt'),
            'env': env}


def demarrer(args, executeur):
    local = args.local
    if not args.veille and (not args.lieu or not args.etage):
        raise Erreur('il faut --lieu et --etage (ou --veille, sans navigation)')
    if args.pair and not args.wifi:
        raise Erreur('--pair va avec --wifi IFACE (l\'interface Wi-Fi du Jetson)')
    cible = Cible(local=local, executeur=executeur)
    if not local:
        creer_jeton_pilotage(executeur)
    nom = nom_conteneur(local)
    arch = arch_conteneur(local)
    image = image_conteneur(local, arch)
    ident = None
    if not args.veille:
        dossier, ident = resoudre_lieu(args.lieu, args.etage)
    env = environnement_conteneur(args, local, ident)
    verifier_ssh(cible)
    # Caméra de poitrine (vague 5) : passée seulement si elle est branchée ; jamais d'échec à cause d'elle
    camera, message_camera = choisir_camera(cible, dossier if ident is not None else None)
    peripheriques = []
    if camera is not None:
        peripheriques, env_camera = options_camera(camera)
        env += env_camera
    dire(message_camera)
    # Caméra de la tête (vague 7) : la RealSense, seulement si elle est là ; jamais d'échec à cause d'elle
    tete = choisir_camera_tete(cible)
    peripheriques = ajouter_peripheriques(peripheriques, tete['options'])
    env += tete['env']
    dire(tete['message'])
    if local:
        if ident is not None:
            lieux = f'{dossier.parent}:/lieux:ro'
        else:
            lieux = f'{dossier_lieux()}:/lieux:ro'
        dossier_journaux = RACINE / 'journaux' / 'jetson_local'
        if not executeur.a_blanc:
            dossier_journaux.mkdir(parents=True, exist_ok=True)
        journaux = f'{dossier_journaux}:/journaux'
        utilisateur = f'{os.getuid()}:{os.getgid()}'
    else:
        lieux = Brut(f'"$HOME/{LIEUX_JETSON}:/lieux:ro"')
        journaux = Brut(f'"$HOME/{JOURNAUX_JETSON}:/journaux"')
        utilisateur = Brut('"$(id -u):$(id -g)"')
    # Calibration mesurée sur Rémi, réservée au parcours bomboclat sur REMI.
    masque_remi = (not local and ident == 'bomboclat' and args.etage == 'rdc'
                   and hote_jetson() == 'unitree@192.168.0.105')
    if (args.nuage == '/utlidar/cloud_livox_mid360'
            and os.environ.get('G1_MASQUE_CORPS_LIVOX', '1' if masque_remi else '0') == '1'):
        env.append(('G1_MASQUE_CORPS_LIVOX', '1'))
    run = arguments_run(nom, image, utilisateur, lieux, journaux, env, os.environ.get('G1_JETSON_RUNTIME'),
                        peripheriques)
    if args.nuage:
        if args.localisation != 'amcl' or args.veille or not re.fullmatch(r'/[A-Za-z0-9_/]+', args.nuage):
            raise Erreur('--nuage est réservé à la navigation AMCL et attend un sujet ROS absolu')
        run.append(f'nuage:={args.nuage}')

    if not executeur.a_blanc:
        existant = etat_docker(cible, nom)
        if existant and existant['status'] in ('running', 'restarting', 'paused'):
            e = existant['env']
            raise Erreur(f'le conteneur {nom} tourne déjà sur {cible.nom_hote} (lieu '
                         f'{e.get("G1_LIEU", "aucun")}, étage {e.get("G1_ETAGE", "-")}) : '
                         f'g1-jetson arreter{" --local" if local else ""}, puis recommencez')
        if image != f'{IMAGE}:{arch}':
            if cible.lancer_docker('image', 'inspect', image, delai=60).returncode != 0:
                raise Erreur(f'pas d\'image {image} sur {cible.nom_hote} (G1_JETSON_IMAGE)')
        elif empreinte_image(cible, arch) is None:
            conseil = (f'g1-jetson construire --arch {arch}' if local else
                       'g1-jetson construire, puis g1-jetson envoyer')
            raise Erreur(f'pas d\'image {image} sur {cible.nom_hote} : {conseil}')
        if existant:            # arrêté : on garde son journal jusqu'au démarrage suivant
            cible.lancer_docker('rm', '-f', nom, delai=60)
    if not local and tete['capture_seule']:
        # La capture seule de g1-camera-tete tiendrait la caméra : la navigation lance la sienne
        cible.lancer_docker('rm', '-f', CONTENEUR_CAMERA_SEULE, delai=60)
        dire(f'la capture seule de g1-camera-tete ({CONTENEUR_CAMERA_SEULE}) est arrêtée : la navigation '
             'lance la sienne')
    if not local and args.nuage == '/utlidar/cloud_livox_mid360':
        # Le conteneur Humble existant peut charger le relais LiDAR corrigé sans reconstruction.
        dossier_relais = '/home/unitree/Projets/esme-g1/atelier-g1/navigation'
        source = RACINE / 'ws/src/g1_nav/g1_nav/odom_vers_tf.py'
        destination = f'{dossier_relais}/odom_vers_tf.py'
        module = '/opt/g1/install/g1_nav/lib/python3.10/site-packages/g1_nav/odom_vers_tf.py'
        script = (f'set -e; mkdir -p {dossier_relais}; fichier=$(mktemp {dossier_relais}/.odom.XXXXXX); '
                  f'cat > "$fichier"; mv -T -- "$fichier" {destination}')
        if executeur.lancer(commande_ssh(script), entree=source.read_text(), delai=30).returncode:
            raise Erreur('Impossible de copier le relais LiDAR dans le dossier Atelier G1 sur la Jetson')
        run[-2:-2] = ['--mount', f'type=bind,source={destination},target={module},readonly']
    if not local and ident is not None:
        copier_lieu(executeur, dossier, ident)
    if not local:
        r = executeur.lancer(commande_ssh(f'mkdir -p {JOURNAUX_JETSON} {LIEUX_JETSON}'), delai=30)
    if local:
        r = executeur.lancer(run, delai=120)
    else:
        r = executeur.lancer(commande_ssh(texte_commande(run)), delai=120)
    if executeur.a_blanc:
        return 0
    if r.returncode != 0:
        raise Erreur(f'docker run a échoué sur {cible.nom_hote} : {(r.stderr or "").strip()[-400:]}')
    return attendre_demarrage(cible, nom, args)


def attendre_demarrage(cible, nom, args):
    """Attend la ligne de démarrage (30 s au plus) ; code 1 si le conteneur s'arrête avant."""
    fin = time.monotonic() + DELAI_DEMARRAGE_S
    while time.monotonic() < fin:
        etat = etat_docker(cible, nom)
        journal = cible.lancer_docker('logs', nom, delai=30)    # tout : Nav2 écrit vite beaucoup
        texte = (journal.stdout or '') + (journal.stderr or '')
        if etat is None or etat['status'] not in ('running', 'created'):
            code = etat['code'] if etat else '?'
            # La dernière ligne est la plus utile (l'Atelier n'affiche que celle-là) : le refus du conteneur
            raise Erreur(f'le conteneur {nom} s\'est arrêté au démarrage (code {code}) ; journal complet : '
                         f'g1-jetson journal{" --local" if cible.local else ""}\n  '
                         + (dernieres_lignes(texte) or 'pas de message'))
        if LIGNE_DEMARRAGE in texte:
            ligne = [x for x in texte.splitlines() if LIGNE_DEMARRAGE in x][-1]
            # Encore quelques secondes : une erreur du lancement (carte illisible…) arrête tout tôt
            time.sleep(GARDE_DEMARRAGE_S)
            etat = etat_docker(cible, nom)
            if etat is None or etat['status'] != 'running':
                journal = cible.lancer_docker('logs', nom, delai=30)
                texte = (journal.stdout or '') + (journal.stderr or '')
                raise Erreur(f'le conteneur {nom} s\'est arrêté juste après son démarrage (code '
                             f'{etat["code"] if etat else "?"}) ; journal complet : '
                             f'g1-jetson journal{" --local" if cible.local else ""}\n  '
                             + (dernieres_lignes(texte) or 'pas de message'))
            dire(ligne)
            quoi = 'en veille' if args.veille else f'navigation sur {args.lieu}, étage {args.etage}'
            dire(f'conteneur {nom} démarré sur {cible.nom_hote} : {quoi}. '
                 f'Suivre : g1-jetson journal{" --local" if cible.local else ""} -f')
            return 0
        time.sleep(0.5)
    raise Erreur(f'le conteneur {nom} ne s\'est pas annoncé en {DELAI_DEMARRAGE_S} s : '
                 f'g1-jetson journal{" --local" if cible.local else ""}')


def dernieres_lignes(texte, n=6):
    """Les lignes utiles de la fin du journal ; la plus parlante en dernier (l'Atelier n'affiche que
    celle-là) : le refus du conteneur, ou l'erreur du lancement plutôt que « s'est arrêté seul »."""
    lignes = [x for x in texte.strip().splitlines() if x.strip()]
    motif = re.compile(r'g1-jetson :|g1_nav :|\[ERROR\]|[Ee]rreur')
    utiles = [x for x in lignes if motif.search(x)][-n:] or lignes[-n:]
    fins = [x for x in utiles if 's\'est arrêté seul' in x]
    utiles = fins + [x for x in utiles if x not in fins]
    return '\n  '.join(utiles)


def tester_local(args, executeur):
    """demarrer --local, puis lecture de /g1_jetson/etat : le conteneur tourne et parle DDS sur le PC."""
    args.local = True
    code = demarrer(args, executeur)
    if code != 0 or executeur.a_blanc:
        return code
    cible = Cible(local=True, executeur=executeur)
    nom = nom_conteneur(True)
    dernier, source = presence(cible, nom)
    if dernier is None:
        raise Erreur(f'le conteneur {nom} tourne, mais /g1_jetson/etat ne passe pas : g1-jetson journal --local')
    dire(f'/g1_jetson/etat ({source}) : {json.dumps(dernier, ensure_ascii=False)}')
    dire(f'Depuis ce terminal (domaine {os.environ.get("ROS_DOMAIN_ID", "0")}) : ros2 node list --no-daemon ; '
         'arrêter : g1-jetson arreter --local')
    return 0


def arreter(args, executeur):
    cible = Cible(local=args.local, executeur=executeur)
    nom = nom_conteneur(args.local)
    verifier_ssh(cible)
    if executeur.a_blanc:
        cible.lancer_docker('stop', '-t', str(ARRET_S), nom)
        cible.lancer_docker('rm', nom)
        return 0
    etat = etat_docker(cible, nom)
    if etat is None:
        dire(f'aucun conteneur {nom} sur {cible.nom_hote} : rien à arrêter')
        return 0
    debut = time.monotonic()
    if etat['status'] in ('running', 'restarting', 'paused', 'created'):
        dire(f'arrêt de {nom} sur {cible.nom_hote} (navigation arrêtée proprement, {ARRET_S} s au plus)')
        r = cible.lancer_docker('stop', '-t', str(ARRET_S), nom, delai=ARRET_S + 30)
        if r.returncode != 0:
            raise Erreur(f'docker stop a échoué : {r.stderr.strip()}')
    journal = cible.lancer_docker('logs', '--tail', '3', nom, delai=30)
    r = cible.lancer_docker('rm', '-f', nom, delai=60)
    if r.returncode != 0:
        raise Erreur(f'docker rm a échoué : {r.stderr.strip()}')
    fin = dernieres_lignes((journal.stdout or '') + (journal.stderr or ''), 2)
    dire(f'conteneur {nom} arrêté et retiré en {time.monotonic() - debut:.1f} s'
         + (f'\n  {fin}' if fin else ''))
    return 0


def presence(cible, nom):
    """Dernier /g1_jetson/etat (dict) lu dans le conteneur, et sa source ; (None, None) sinon."""
    script = ('source /opt/g1/env.sh >/dev/null 2>&1; '
              'python3 /opt/g1/presence.py --lire --delai 5 2>/dev/null')
    r = cible.lancer_docker('exec', nom, 'bash', '-c', script, delai=40)
    for ligne in reversed((r.stdout or '').strip().splitlines()):
        try:
            return json.loads(ligne), 'reçu par DDS'
        except ValueError:
            continue
    r = cible.lancer_docker('exec', nom, 'cat', '/tmp/g1_jetson_etat.json', delai=20)
    try:
        return json.loads(r.stdout), 'fichier du nœud (rien reçu par DDS en 5 s)'
    except ValueError:
        return None, None


def etat(args, executeur):
    cible = Cible(local=args.local, executeur=executeur)
    nom = nom_conteneur(args.local)
    verifier_ssh(cible)
    if executeur.a_blanc:
        cible.lancer_docker('inspect', nom)
        cible.lancer_docker('exec', nom, 'bash', '-c',
                            'source /opt/g1/env.sh; python3 /opt/g1/presence.py --lire --delai 5')
        return 0
    infos = etat_docker(cible, nom)
    en_marche = bool(infos and infos['status'] == 'running')
    dernier, source = presence(cible, nom) if en_marche else (None, None)
    env = infos['env'] if infos else {}
    bilan = {
        'nom': nom, 'hote': 'local' if args.local else hote_jetson(), 'existe': infos is not None,
        'en_marche': en_marche, 'statut': infos['status'] if infos else None,
        'code_sortie': infos['code'] if infos and not en_marche else None,
        'image': infos['image'] if infos else None, 'demarre': infos['debut'] if infos else None,
        'lancement': env.get('G1_LANCEMENT'), 'lieu': env.get('G1_LIEU'), 'etage': env.get('G1_ETAGE'),
        'domaine': env.get('ROS_DOMAIN_ID'),
        'interfaces': (dernier or {}).get('interfaces', env.get('G1_INTERFACES')),
        'presence': dernier, 'source_presence': source,
    }
    if args.json:
        print(json.dumps(bilan, ensure_ascii=False))
        return 0 if en_marche else 1
    if infos is None:
        dire(f'aucun conteneur {nom} sur {cible.nom_hote}')
        return 1
    dire(f'conteneur {nom} sur {cible.nom_hote} : {infos["status"]}'
         + ('' if en_marche else f' (code {infos["code"]})'))
    dire(f'  image {infos["image"]}, démarré {infos["debut"]}')
    dire(f'  lancement {env.get("G1_LANCEMENT")}, lieu {env.get("G1_LIEU", "aucun")}, '
         f'étage {env.get("G1_ETAGE", "-")}, domaine {env.get("ROS_DOMAIN_ID")}, '
         f'interfaces {bilan["interfaces"]}')
    if dernier:
        dire(f'  /g1_jetson/etat ({source}) : version {dernier.get("version")}, '
             f'{dernier.get("arch")}, depuis {dernier.get("depuis_s")} s, '
             f'caméra {dernier.get("camera") or "non"}, caméra de la tête {dernier.get("camera_tete") or "non"}')
    elif en_marche:
        dire('  /g1_jetson/etat : rien reçu (le nœud de présence démarre, ou DDS ne passe pas)')
    return 0 if en_marche else 1


def journal(args, executeur):
    cible = Cible(local=args.local, executeur=executeur)
    nom = nom_conteneur(args.local)
    verifier_ssh(cible)
    options = ['logs', '--tail', str(args.lignes)] + (['-f'] if args.suivre else [])
    return executeur.interactif(cible.docker(*options, nom, tty=args.suivre))


def shell(args, executeur):
    cible = Cible(local=args.local, executeur=executeur)
    nom = nom_conteneur(args.local)
    verifier_ssh(cible)
    if not executeur.a_blanc:
        infos = etat_docker(cible, nom)
        if not infos or infos['status'] != 'running':
            raise Erreur(f'le conteneur {nom} ne tourne pas sur {cible.nom_hote} : '
                         f'g1-jetson demarrer{" --local" if args.local else ""} d\'abord')
    return executeur.interactif(cible.docker('exec', '-it', nom, 'bash', '--rcfile',
                                             '/opt/g1/env.sh', '-i', tty=True))


# --- verifier ------------------------------------------------------------------------------

SCRIPT_VERIFIER = r'''
echo "arch=$(uname -m)"
echo "noyau=$(uname -r)"
echo "l4t=$(head -n 1 /etc/nv_tegra_release 2>/dev/null | cut -c1-60)"
echo "systeme=$(. /etc/os-release 2>/dev/null; echo "$PRETTY_NAME")"
echo "docker=$(docker version --format '{{.Server.Version}}' 2>/dev/null)"
echo "docker_ok=$(docker info >/dev/null 2>&1 && echo oui || echo non)"
echo "runtime=$(docker info --format '{{.DefaultRuntime}}' 2>/dev/null)"
echo "racine_docker=$(docker info --format '{{.DockerRootDir}}' 2>/dev/null)"
echo "place_ko=$(df -Pk "$HOME" | awk 'NR==2 {print $4}')"
racine=$(docker info --format '{{.DockerRootDir}}' 2>/dev/null); racine=${racine:-/var/lib/docker}
echo "place_docker_ko=$(df -Pk "$racine" 2>/dev/null | awk 'NR==2 {print $4}')"
echo "memoire_ko=$(awk '/MemAvailable/ {print $2}' /proc/meminfo)"
echo "memoire_totale_ko=$(awk '/MemTotal/ {print $2}' /proc/meminfo)"
echo "processeurs=$(nproc)"
echo "heure=$(date +%s.%N)"
echo "image=$(docker image inspect -f '{{index .Config.Labels "fr.robot-g1.empreinte"}}' g1-jetson:arm64 2>/dev/null)"
echo "conteneur=$(docker inspect -f '{{.State.Status}}' g1-jetson 2>/dev/null)"
echo "internet=$(timeout 5 bash -c 'exec 3<>/dev/tcp/registry-1.docker.io/443' 2>/dev/null && echo oui || echo non)"
for d in /dev/v4l/by-id/*See3CAM*-video-index0; do [ -e "$d" ] || continue; v=$(readlink -f "$d"); n=${v##*/}
  echo "camera=$d|$v|$(stat -L -c %g "$d")|$(cat /sys/class/video4linux/$n/device/../speed 2>/dev/null)"; done
''' + "python3 - <<'FIN_REALSENSE'\n" + SCRIPT_REALSENSE + "FIN_REALSENSE\n" + r'''echo "---ip"
ip -o -4 addr
'''


def lire_verification(texte):
    """(champs, sortie de ip) depuis la sortie de SCRIPT_VERIFIER."""
    avant, _, ip = texte.partition('---ip')
    champs = dict(x.split('=', 1) for x in avant.splitlines()
                  if '=' in x and not x.startswith(('camera=', 'camera_tete=')))
    champs['cameras'] = lire_cameras(avant)
    champs['cameras_tete'] = lire_realsenses(avant)[0]          # vague 7 : la RealSense de la tête
    return champs, ip


def bilan_verification(champs, ip, heure_pc):
    """[(niveau, texte)] : niveau « ok », « probleme » ou « info »."""
    lignes = []

    def ko(nom):
        try:
            return int(champs.get(nom, '')) * 1024
        except ValueError:
            return None

    arch = champs.get('arch')
    lignes.append(('ok' if arch == 'aarch64' else 'probleme',
                   f'architecture {arch or "?"} (attendu : aarch64), noyau {champs.get("noyau", "?")}'))
    lignes.append(('info', f'système {champs.get("systeme") or "?"}, {champs.get("l4t") or "L4T ?"}'))
    if champs.get('docker_ok') == 'oui':
        lignes.append(('ok', f'Docker {champs.get("docker")} utilisable sans sudo, runtime par défaut '
                             f'{champs.get("runtime") or "?"}'))
    else:
        lignes.append(('probleme', 'Docker inutilisable sans sudo : sudo usermod -aG docker $USER '
                                   '(mot de passe 123), puis se reconnecter'))
    for nom, quoi in (('place_ko', 'dossier personnel'), ('place_docker_ko', 'dossier de Docker')):
        place = ko(nom)
        if place is None:
            lignes.append(('info', f'place libre ({quoi}) inconnue'))
        else:
            assez = place >= PLACE_MIN_GO * 1e9
            lignes.append(('ok' if assez else 'probleme',
                           f'place libre ({quoi}) : {place / 1e9:.1f} Go (il en faut {PLACE_MIN_GO:.0f})'))
    memoire = ko('memoire_ko')
    if memoire is not None:
        totale = ko('memoire_totale_ko') or 0
        lignes.append(('ok' if memoire >= MEMOIRE_MIN_GO * 1e9 else 'probleme',
                       f'mémoire disponible : {memoire / 1e9:.1f} Go sur {totale / 1e9:.1f} '
                       f'(le conteneur en prend {MEMOIRE_MIN_GO:.0f} au plus), '
                       f'{champs.get("processeurs", "?")} processeurs'))
    adresses = reseau.lire_adresses(ip)
    robot = reseau.interfaces_robot(adresses)
    if robot:
        detail = ', '.join(f'{n} ({a})' for n, a in adresses if n in robot)
        lignes.append(('ok', f'réseau interne du robot : {detail}'))
    else:
        vues = ', '.join(f'{n} ({a})' for n, a in adresses if n != 'lo') or 'aucune'
        lignes.append(('probleme', f'aucune interface en 192.168.123.x (vues : {vues})'))
    autres = [f'{n} ({a})' for n, a in adresses if n != 'lo' and n not in robot]
    if autres:
        lignes.append(('info', f'autres interfaces : {", ".join(autres)}'))
    try:
        ecart = float(champs['heure']) - heure_pc
        lignes.append(('info' if abs(ecart) < 1.0 else 'probleme',
                       f'horloge du Jetson : {ecart:+.2f} s par rapport au PC (temps de ssh compris)'))
    except (KeyError, ValueError):
        pass
    lignes.append(('info', f'Internet depuis le Jetson : {champs.get("internet", "?")} '
                           '(oui : on peut aussi construire l\'image sur le Jetson)'))
    image = champs.get('image')
    lignes.append(('ok' if image else 'info',
                   f'image g1-jetson:arm64 : {"empreinte " + image if image else "absente (g1-jetson envoyer)"}'))
    if champs.get('conteneur'):
        lignes.append(('info', f'conteneur g1-jetson : {champs["conteneur"]}'))
    # vague 5 : la caméra de poitrine (facultative : son absence n'est pas un problème)
    cameras = champs.get('cameras') or []
    if not cameras:
        lignes.append(('info', 'caméra See3CAM : non branchée (le conteneur démarrera sans caméra)'))
    for camera in cameras:
        debit = camera.get('usb_mbps')
        if debit is not None and debit < USB3_MBPS:
            lignes.append(('probleme', f'caméra See3CAM {camera["chemin"]} en USB 2 ({debit} Mbit/s) : '
                                       'branchez-la sur un port USB 3 (bleu)'))
        else:
            vitesse = f'USB {debit} Mbit/s' if debit else 'débit USB inconnu'
            lignes.append(('ok', f'caméra See3CAM : {camera["by_id"]} → {camera["chemin"]} ({vitesse}, groupe '
                                 f'{camera["gid"]})'))
    # vague 7 : la caméra de la tête (RealSense), qui sert au recalage sur les mires
    lignes.append(bilan_camera_tete(champs.get('cameras_tete') or []))
    return lignes


def bilan_camera_tete(noeuds):
    """(niveau, texte) de la caméra de la tête vue sur le Jetson (nœuds de SCRIPT_REALSENSE). Sans elle, le niveau
    est « attention », jamais « probleme » : la mire est un plus, la navigation marche sans (décision D4 de la
    vague 7) ; g1-jetson verifier dit quand même « Jetson prêt. » et g1-jetson demarrer démarre sans elle."""
    couleur = next((n for n in noeuds if n['yuyv']), None)
    if couleur is not None:
        return ('ok', f'caméra de la tête : RealSense {couleur["chemin"]} (couleur YUYV, groupe {couleur["gid"]}) ; '
                      'g1-jetson demarrer lance sa capture')
    if noeuds:
        vus = ', '.join(f'{n["chemin"]} ({"/".join(n["formats"]) or "aucun format"})' for n in noeuds)
        return ('attention', f'caméra de la tête : la RealSense est vue, mais aucun de ses nœuds ne donne d\'image '
                             f'couleur YUYV ({vus}). La navigation marche sans elle ; seul le recalage sur les mires '
                             'est coupé. Pour la retrouver : redémarrez le robot')
    return ('attention', 'caméra de la tête : RealSense introuvable sur le Jetson. La navigation marche sans elle ; '
                         'seul le recalage sur les mires est coupé. Pour la retrouver : redémarrez le robot (la '
                         'caméra est dans sa tête)')


def commande_verification_robot():
    """Conteneur jetable qui doit voir les sujets du robot (domaine 0, interface 192.168.123.x)."""
    run = ['docker', 'run', '--rm', '--name', 'g1-jetson-verification', '--network', 'host',
           '--init', '--user', Brut('"$(id -u):$(id -g)"'), '-e', 'ROS_DOMAIN_ID=0',
           '-e', 'G1_INTERFACES=auto', '-e', 'G1_LANCEMENT=commande', f'{IMAGE}:arm64',
           'bash', '-c', 'python3 /opt/g1/presence.py --sujets ' + ' '.join(SUJETS_ROBOT) +
           ' --delai 20 && ros2 interface show unitree_api/msg/Request > /dev/null '
           '&& echo "unitree_api=ok"']
    return commande_ssh(texte_commande(run))


def verifier(args, executeur):
    cible = Cible(local=False, executeur=executeur)
    verifier_ssh(cible)
    dire(f'Vérification du Jetson {hote_jetson()}')
    heure_pc = time.time()
    r = cible.ssh_script(SCRIPT_VERIFIER, delai=60)
    if executeur.a_blanc:
        executeur.lancer(commande_verification_robot(), delai=120)
        return 0
    if r.returncode != 0 and '---ip' not in r.stdout:
        raise Erreur(f'vérification impossible sur le Jetson : {r.stderr.strip()[-300:]}')
    champs, ip = lire_verification(r.stdout)
    lignes = bilan_verification(champs, ip, (heure_pc + time.time()) / 2)
    marques = {'ok': 'OK      ', 'probleme': 'PROBLÈME', 'attention': 'ATTENTION', 'info': 'info    '}
    for niveau, texte in lignes:
        dire(f'  {marques[niveau]} {texte}')
    problemes = sum(1 for niveau, _ in lignes if niveau == 'probleme')
    # « attention » : à savoir, mais rien n'empêche de lancer la navigation (caméra de la tête absente, D4)
    attentions = sum(1 for niveau, _ in lignes if niveau == 'attention')
    if champs.get('image') and champs.get('docker_ok') == 'oui':
        dire(f'Conteneur de vérification : il doit voir {" et ".join(SUJETS_ROBOT)} (20 s au plus)')
        r = executeur.lancer(commande_verification_robot(), delai=180)
        sortie = (r.stdout or '').strip().splitlines()
        bilan = None
        for ligne in sortie:
            try:
                bilan = json.loads(ligne)
            except ValueError:
                pass
        if r.returncode == 0 and bilan and not bilan['manquants']:
            types = ', '.join(f'{s} ({"/".join(t or [])})' for s, t in bilan['vus'].items())
            dire(f'  OK       sujets du robot vus depuis le conteneur Humble : {types} ; '
                 f'{bilan["nombre_de_sujets"]} sujets en tout ; type unitree_api/msg/Request connu')
        else:
            problemes += 1
            manquants = ', '.join(bilan['manquants']) if bilan else '?'
            dire(f'  PROBLÈME sujets du robot invisibles depuis le conteneur : {manquants}. '
                 'Robot allumé ? Bonne interface (G1_INTERFACES) ? '
                 + ((r.stderr or '').strip().splitlines() or [''])[-1])
    else:
        dire('  info     pas de conteneur de vérification (image absente ou Docker inutilisable)')
    if problemes:
        dire(f'{problemes} problème(s) : voir ci-dessus et docs/jetson.md')
        return 1
    dire('Jetson prêt.' if not attentions else
         f'Jetson prêt ({attentions} point(s) « ATTENTION » ci-dessus : la navigation marche quand même).')
    return 0


# --- Ligne de commande ---------------------------------------------------------------------

def analyseur():
    principal = Analyseur(prog='g1-jetson', description='Conteneur ROS 2 Humble du Jetson du G1 '
                          '(Nav2, guide, relais, pont), section 10.2 du plan.',
                          epilog='Guide pas à pas : docs/jetson.md')
    sous = principal.add_subparsers(dest='commande', required=True, parser_class=Analyseur,
                                    metavar='COMMANDE')

    def ajouter(nom, aide, local=True):
        p = sous.add_parser(nom, help=aide, description=aide)
        p.add_argument('--dry-run', action='store_true',
                       help='affiche les commandes sans rien lancer (à blanc)')
        if local:
            p.add_argument('--local', action='store_true',
                           help='le conteneur du PC (essais), au lieu de celui du Jetson')
        return p

    p = ajouter('construire', 'construit l\'image g1-jetson:<arch>', local=False)
    p.add_argument('--arch', choices=ARCHS, default='arm64',
                   help='arm64 (Jetson, par émulation, défaut) ou amd64 (essais sur le PC)')
    p.add_argument('--sans-cache', action='store_true', help='tout reconstruire (docker build --no-cache)')
    p.add_argument('--incomplet', action='store_true',
                   help='mise au point : construit même si g1_nav ou g1_bridge manque dans ws/src')
    p.add_argument('--contexte', metavar='DOSSIER',
                   help='prépare seulement le contexte de construction dans DOSSIER (nouveau), pour '
                        'construire ailleurs, par exemple sur le Jetson (docs/jetson.md, plan B)')
    ajouter('envoyer', 'copie l\'image arm64 sur le Jetson (docker save, scp, docker load)', local=False)
    p = ajouter('lieu', 'copie un lieu (sans scans/) sur le Jetson', local=False)
    p.add_argument('--lieu', required=True, help='id du lieu (dossier de ~/robot-g1/lieux) ou chemin')
    p = ajouter('demarrer', 'lance le conteneur (navigation, ou veille)')
    p.add_argument('--lieu', help='id du lieu ou chemin (obligatoire sans --veille)')
    p.add_argument('--etage', help='id de l\'étage (obligatoire sans --veille)')
    p.add_argument('--localisation', choices=['unitree', 'amcl'],
                   help='unitree (relocalisation d\'Unitree, défaut) ou amcl (secours : notre carte et le LiDAR)')
    p.add_argument('--veille', action='store_true', help='sans navigation : le nœud de présence seul')
    p.add_argument('--nuage', help='sujet ROS du LiDAR pour le repérage AMCL')
    p.add_argument('--wifi', metavar='IFACE', help='interface Wi-Fi du Jetson, pour joindre l\'Atelier sans câble')
    p.add_argument('--pair', metavar='IP', action='append',
                   help='adresse du PC de l\'Atelier sur le Wi-Fi (plusieurs --pair possibles)')
    p.add_argument('--vitesse-max', metavar='M_PAR_S',
                   help='premiers essais : vitesse maximale en m/s (ex. 0.2), les plafonds du pont '
                        'baissent d\'autant (défaut : $G1_VITESSE_MAX, sinon 0,4 / 0,25 / 0,6)')
    p.add_argument('--marche', choices=MARCHES,
                   help='droite : le robot pivote sur place vers son chemin, puis avance face à lui ; diagonale : la '
                        'marche d\'avant le 16/12, avec le pas de côté (défaut : $G1_MARCHE, sinon diagonale)')
    p = ajouter('tester-local', 'essai sur le PC : demarrer --local (image amd64, réseau de l\'hôte, lieu '
                'monté), puis lecture de /g1_jetson/etat', local=False)
    p.add_argument('--lieu', help='id du lieu ou chemin (obligatoire sans --veille)')
    p.add_argument('--etage', help='id de l\'étage (obligatoire sans --veille)')
    p.add_argument('--localisation', choices=['unitree', 'amcl'], help='unitree (défaut) ou amcl')
    p.add_argument('--veille', action='store_true', help='sans navigation : le nœud de présence seul')
    p.set_defaults(wifi=None, pair=None)
    ajouter('arreter', 'arrête proprement le conteneur, puis le retire')
    p = ajouter('etat', 'état du conteneur et dernier /g1_jetson/etat (code 0 s\'il tourne)')
    p.add_argument('--json', action='store_true', help='seulement le bilan en JSON')
    p = ajouter('journal', 'journal du conteneur (docker logs)')
    p.add_argument('-f', '--suivre', action='store_true', help='suit le journal (Ctrl+C pour quitter)')
    p.add_argument('--lignes', type=int, default=200, help='nombre de lignes (200 par défaut)')
    ajouter('shell', 'terminal dans le conteneur, avec ROS 2 chargé (exit pour sortir)')
    ajouter('verifier', 'vérifie le Jetson : Docker, place, mémoire, réseau, sujets du robot', local=False)
    return principal


ACTIONS = {'construire': construire, 'envoyer': envoyer, 'lieu': lieu, 'demarrer': demarrer,
           'tester-local': tester_local,
           'arreter': arreter, 'etat': etat, 'journal': journal, 'shell': shell, 'verifier': verifier}


def main(argv=None):
    args = analyseur().parse_args(argv)
    executeur = Executeur(a_blanc=args.dry_run)
    if args.dry_run:
        dire(f'(à blanc : rien n\'est lancé{"" if getattr(args, "local", False) else " ni envoyé au Jetson"})')
    try:
        return ACTIONS[args.commande](args, executeur)
    except Erreur as erreur:
        print(f'g1-jetson {args.commande} : {erreur}', file=sys.stderr)
        return 1
    except reseau.ErreurReseau as erreur:
        print(f'g1-jetson {args.commande} : {erreur}', file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print(f'g1-jetson {args.commande} : interrompu', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
