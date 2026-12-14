#!/usr/bin/env python3
"""Outils du critère 48, caméra de la tête (section 14.9 du plan, vague 7) : agent Caméra de la tête.

  outils_camera_tete_e2e.py lieu --dossier DIR
      ajoute deux mires à une copie du demo : au sol, 0,8 m devant l'accueil (n° 0, mire_par_defaut), et au
      mur, sur la face ouest du bloc fermé (x = 4,925 ; y = 10), centre à 0,40 m (n° 1, salle vie_scolaire) ;
      g1-lieu valider ne doit pas trouver d'erreur
  outils_camera_tete_e2e.py conteneur-a-blanc
      g1-jetson demarrer --local --dry-run avec une fausse RealSense (G1_SYSFS_VIDEO) : --device <nœud couleur>:
      /dev/g1_camera_tete, --group-add et G1_CAMERA_TETE ; avec la See3CAM en plus : les deux ; sans RealSense :
      ni --device de la tête ni échec ; G1_CAMERA_TETE=0 : rien ; g1-jetson verifier --dry-run cherche la RealSense
  outils_camera_tete_e2e.py image-a-jour [--image NOM]
      l'image du conteneur (g1-jetson:amd64, ou NOM) a-t-elle la capture de la caméra de la tête ? code 77 sinon
  outils_camera_tete_e2e.py images [--delai 30] [--frequence-min 8] [--etat]
      depuis l'hôte : /camera_tete/image/compressed à frequence-min Hz au moins (sur 3 s), JPEG de 640 × 480,
      frame_id camera_tete ; avec --etat : /camera_tete/etat conforme au schéma etat_camera, ouverte vrai
  outils_camera_tete_e2e.py presence
      g1-jetson etat --local --json : le conteneur tourne et /g1_jetson/etat dit camera_tete « mire »
  outils_camera_tete_e2e.py atelier --api URL
      GET /api/camera/image?source=tete : un JPEG de 640 × 480 de moins de 2 s
  outils_camera_tete_e2e.py diagnostic --api URL --attendu ok|attention [--delai 20]
      GET /api/robot/diagnostic?mode=repetition : la vérification camera_tete dans cet état (avec un conseil pour
      attention), au plus tard après delai secondes
  outils_camera_tete_e2e.py mire --lieu DIR --numero N [--placer X,Y,THETA] [--monde rdc]
      Gazebo --jumeau : (le robot posé en X, Y, THETA par le service set_pose du monde), puis dix images de la
      caméra de la tête : la mire n° N détectée par OpenCV (DICT_4X4_50, outils/mire.py), la pose du robot qu'on
      en tire (solvePnPGeneric IPPE, pose_robot_depuis_mire, réglages par défaut du lieu) à 0,05 m et 2° de la
      vérité (/g1_jumeau/odom) ; médiane des vues
  outils_camera_tete_e2e.py sans-camera [--delai 8]
      Gazebo lancé sur un lieu sans mire : personne ne publie /camera_tete/image/compressed
  outils_camera_tete_e2e.py restes --travail DOSSIER [--domaine N]
      aucun nœud camera_usb, camera_tete ni conteneur g1-jetson-e2e48-<domaine>* lancé par le critère ne reste

Code de sortie : 0 réussi, 1 échoué (le message dit pourquoi), 77 pas possible ici.
"""
import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
SUJET_IMAGE = "/camera_tete/image/compressed"
SUJET_ETAT = "/camera_tete/etat"
TOLERANCE_M = 0.05
TOLERANCE_DEG = 2.0
VUES = 10


class Echec(Exception):
    pass


class PasPossible(Exception):
    pass


def verifier(condition, message):
    if not condition:
        raise Echec(message)


def dire(texte):
    print(f"[outils_camera_tete] {texte}", flush=True)


# ---------------------------------------------------------------- le lieu d'essai

def lieu(args):
    from atelier import lieu as L
    from atelier.lieu import mires as M
    salles = L.charger_salles(args.dossier)
    accueil = next(s for s in salles if s.id == "accueil")
    accueil.mire = M.mire_par_defaut(accueil, salles)
    verifier(accueil.mire["numero"] == 0, f"numéro de la première mire : {accueil.mire['numero']}")
    murale = next(s for s in salles if s.id == "vie_scolaire")
    murale.mire = {"numero": M.prochain_numero(salles), "cote_mm": 150.0, "montage": "mur",
                   "pose": {"x": 4.925, "y": 10.0, "theta": math.pi}, "hauteur_m": 0.40, "arret": "libre"}
    L.enregistrer_salles(args.dossier, salles)
    rapport = L.verifier_lieu(L.charger_lieu(args.dossier))
    erreurs = [str(e) for e in getattr(rapport, "erreurs", [])]
    verifier(not erreurs, f"g1-lieu valider : {erreurs}")
    dire(f"mires : n° 0 au sol en ({accueil.mire['pose']['x']:.2f} ; {accueil.mire['pose']['y']:.2f}), 0,8 m devant "
         f"l'accueil ; n° {murale.mire['numero']} au mur (4,925 ; 10,0), centre à 40 cm")
    return 0


# ---------------------------------------------------------------- le conteneur, à blanc

def _jetson(env_plus, *arguments):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("G1_CAMERA", "G1_SYSFS")) and k not in ("G1_VITESSE_MAX", "G1_JETSON_IMAGE")}
    env.update(env_plus)
    return subprocess.run([str(RACINE / "bin" / "g1-jetson"), *arguments], capture_output=True, text=True,
                          env=env, timeout=120)


def _ligne_run(r, quoi):
    verifier(r.returncode == 0, f"{quoi} : code {r.returncode} {r.stderr[-300:]}")
    lignes = [x for x in r.stdout.splitlines() if "docker run -d" in x]
    verifier(lignes, f"{quoi} : pas de docker run affiché")
    return lignes[0]


def conteneur_a_blanc(args):
    lieux = os.environ.get("ATELIER_LIEUX") or str(RACINE / "lieux")
    verifier(Path(lieux, "essai", "lieu.yaml").is_file(), f"copie du demo « essai » absente de {lieux}")
    with tempfile.TemporaryDirectory(prefix="critere48_tete_") as dossier:
        d = Path(dossier)
        noeuds = {"video40": "Z16", "video41": "GREY Y8I", "video42": "YUYV", "video43": ""}
        for n, formats in noeuds.items():
            (d / "v4l" / n).mkdir(parents=True)
            (d / "v4l" / n / "name").write_text("Intel(R) RealSense(TM) Depth Ca\n")
            (d / "v4l" / n / "formats").write_text(formats + "\n")
            (d / "v4l" / n / "gid").write_text("44\n")
        (d / "v4l" / "video44").mkdir()
        (d / "v4l" / "video44" / "name").write_text("USB2.0 HD UVC WebCam\n")
        (d / "v4l" / "video44" / "formats").write_text("MJPG YUYV\n")
        (d / "vide").mkdir()
        realsense = {"G1_SYSFS_VIDEO": str(d / "v4l"), "G1_CAMERA": "0"}
        demarrer = ("demarrer", "--local", "--lieu", "essai", "--etage", "rdc", "--dry-run")
        ligne = _ligne_run(_jetson(realsense, *demarrer), "fausse RealSense")
        attendu = "--device /dev/video42:/dev/g1_camera_tete --group-add 44"
        verifier(attendu in ligne and "-e G1_CAMERA_TETE=/dev/g1_camera_tete" in ligne,
                 f"options de la caméra de la tête absentes : {ligne[:500]}")
        verifier(ligne.index("--memory 4g") < ligne.index("--device"), "--device n'est pas après --memory")
        dire(f"à blanc, fausse RealSense (profondeur, infrarouge, couleur, webcam) : {attendu}, "
             "-e G1_CAMERA_TETE=/dev/g1_camera_tete")
        # la See3CAM en plus : les deux caméras
        (d / "dev").mkdir()
        (d / "dev" / "video7").write_text("")
        (d / "by-id").mkdir()
        (d / "by-id" / "usb-e-con_Systems_See3CAM_11CUG_ESSAI-video-index0").symlink_to(d / "dev" / "video7")
        see3cam = {"G1_CAMERA_BY_ID": str(d / "by-id"), "G1_CAMERA_SYS": str(d / "vide")}
        ligne = _ligne_run(_jetson(dict(realsense, G1_CAMERA="", **see3cam), *demarrer), "RealSense et See3CAM")
        verifier(f"--device {d / 'dev' / 'video7'}:/dev/g1_camera " in ligne and attendu.split(" --group")[0] in ligne
                 and "-e G1_CAMERA=/dev/g1_camera " in ligne and "-e G1_CAMERA_TETE=/dev/g1_camera_tete" in ligne,
                 f"les deux caméras : {ligne[:600]}")
        dire("à blanc, avec la See3CAM en plus : les deux --device et G1_CAMERA, G1_CAMERA_TETE")
        r = _jetson({"G1_SYSFS_VIDEO": str(d / "vide"), "G1_CAMERA": "0"}, *demarrer)
        ligne = _ligne_run(r, "sans RealSense")
        verifier("g1_camera_tete" not in ligne and "G1_CAMERA_TETE" not in ligne, f"sans RealSense : {ligne[:400]}")
        verifier("conteneur lancé sans caméra de la tête" in r.stdout, "sans RealSense : pas de message")
        r = _jetson(dict(realsense, G1_CAMERA_TETE="0"), *demarrer)
        verifier("g1_camera_tete" not in _ligne_run(r, "G1_CAMERA_TETE=0"), "G1_CAMERA_TETE=0 : caméra passée")
        dire("à blanc, sans RealSense (ou G1_CAMERA_TETE=0) : ni --device de la tête ni échec")
        r = _jetson({}, "verifier", "--dry-run")
        verifier(r.returncode == 0 and "FIN_REALSENSE" in r.stdout and "VIDIOC_ENUM_FMT" in r.stdout,
                 f"g1-jetson verifier --dry-run ne cherche pas la RealSense : {r.stdout[-300:]} {r.stderr[-200:]}")
        dire("g1-jetson verifier --dry-run : la recherche de la RealSense est dans le script du Jetson")
    return 0


def image_a_jour(args):
    image = args.image or "g1-jetson:amd64"
    r = subprocess.run(["docker", "run", "--rm", "--network", "none", "--entrypoint", "bash", image, "-c",
                        "grep -c G1_CAMERA_TETE_SOURCE /opt/g1/demarrer.sh; grep -c camera_tete /opt/g1/presence.py"],
                       capture_output=True, text=True, timeout=120)
    lignes = r.stdout.split()
    if r.returncode != 0 or len(lignes) < 2 or "0" in lignes:
        raise PasPossible(f"l'image {image} n'a pas encore la capture de la caméra de la tête (vague 7) : "
                          "g1-jetson construire --arch amd64 (assemblage), ou E2E_IMAGE_JETSON=<image d'essai>")
    dire(f"l'image {image} a la capture de la caméra de la tête")
    return 0


# ---------------------------------------------------------------- ROS 2 : images et état

class Ecoute:
    """Nœud d'écoute dans un fil : images de la caméra de la tête, son état, la vérité terrain du faux G1."""

    def __init__(self, nom="critere_48"):
        import rclpy
        from nav_msgs.msg import Odometry
        from rclpy.executors import SingleThreadedExecutor
        from rclpy.qos import qos_profile_sensor_data
        from sensor_msgs.msg import CompressedImage
        from std_msgs.msg import String
        rclpy.init()
        self.rclpy = rclpy
        self.noeud = rclpy.create_node(nom)
        self.verrou = threading.Lock()
        self.images = []                # [(instant, message)]
        self.etats = []
        self.odom = None
        self.noeud.create_subscription(CompressedImage, SUJET_IMAGE, self._image, qos_profile_sensor_data)
        self.noeud.create_subscription(String, SUJET_ETAT, lambda m: self._ranger(self.etats, json.loads(m.data)), 10)
        self.noeud.create_subscription(Odometry, "/g1_jumeau/odom", self._odom, 10)
        self.executeur = SingleThreadedExecutor()
        self.executeur.add_node(self.noeud)
        self.fil = threading.Thread(target=self._tourner, daemon=True)
        self.fil.start()

    def _tourner(self):
        try:
            self.executeur.spin()
        except Exception:               # noqa: BLE001 : arrêt du nœud
            pass

    def _ranger(self, liste, valeur):
        with self.verrou:
            liste.append(valeur)
            del liste[:-200]

    def _image(self, msg):
        self._ranger(self.images, (time.monotonic(), msg))

    def _odom(self, msg):
        with self.verrou:
            self.odom = msg

    def attendre(self, condition, delai):
        fin = time.monotonic() + delai
        while time.monotonic() < fin:
            with self.verrou:
                if condition():
                    return True
            time.sleep(0.1)
        with self.verrou:
            return condition()

    def images_depuis(self, debut):
        with self.verrou:
            return [(t, m) for t, m in self.images if t >= debut]

    def verite(self):
        with self.verrou:
            p = self.odom.pose.pose
        q = p.orientation
        return p.position.x, p.position.y, math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))

    def fermer(self):
        """Arrête le fil qui fait tourner le nœud, puis le nœud, puis rclpy (dans cet ordre, comme outils_e2e)."""
        self.executeur.shutdown(timeout_sec=2.0)
        self.fil.join(timeout=2.0)
        self.noeud.destroy_node()
        self.rclpy.try_shutdown()


def _taille_jpeg(octets):
    from atelier.equipe.images import taille_jpeg
    return taille_jpeg(octets)


def images(args):
    ecoute = Ecoute()
    try:
        verifier(ecoute.attendre(lambda: len(ecoute.images) >= 3, args.delai),
                 f"aucune image sur {SUJET_IMAGE} en {args.delai:.0f} s")
        debut = time.monotonic()
        time.sleep(3.0)
        recues = ecoute.images_depuis(debut)
        verifier(len(recues) >= 2, f"{len(recues)} image(s) en 3 s")
        frequence = (len(recues) - 1) / (recues[-1][0] - recues[0][0])
        verifier(frequence >= args.frequence_min, f"{frequence:.1f} images par seconde (au moins {args.frequence_min})")
        msg = recues[-1][1]
        verifier(msg.format == "jpeg" and msg.header.frame_id == "camera_tete",
                 f"format {msg.format}, frame_id {msg.header.frame_id} (jpeg et camera_tete attendus)")
        taille = _taille_jpeg(bytes(msg.data))
        verifier(taille == (640, 480), f"taille du JPEG : {taille} (640 × 480 attendu)")
        texte = f"{SUJET_IMAGE} : {frequence:.1f} images par seconde, JPEG 640 × 480, frame_id camera_tete"
        if args.etat:
            from atelier.lieu import valider_message
            verifier(ecoute.attendre(lambda: ecoute.etats and ecoute.etats[-1].get("ouverte"), 10),
                     f"{SUJET_ETAT} : pas d'état « ouverte » ({ecoute.etats[-1:] or 'rien reçu'})")
            etat = ecoute.etats[-1]
            erreurs = valider_message("etat_camera", etat)
            verifier(not erreurs, f"{SUJET_ETAT} non conforme au schéma etat_camera : {erreurs}")
            texte += f" ; {SUJET_ETAT} conforme (source {etat['source']}, {etat.get('ips_mesuree')} images lues/s)"
        dire(texte)
    finally:
        ecoute.fermer()
    return 0


def presence(args):
    r = subprocess.run([str(RACINE / "bin" / "g1-jetson"), "etat", "--local", "--json"], capture_output=True,
                       text=True, timeout=120)
    try:
        bilan = json.loads(r.stdout)
    except ValueError:
        raise Echec(f"g1-jetson etat --local --json illisible : {r.stdout[-300:]} {r.stderr[-300:]}") from None
    verifier(bilan.get("en_marche"), f"le conteneur ne tourne pas : {bilan}")
    camera = (bilan.get("presence") or {}).get("camera_tete")
    verifier(camera == "mire", f"/g1_jetson/etat : camera_tete = {camera!r} (« mire » attendu)")
    r = subprocess.run([str(RACINE / "bin" / "g1-jetson"), "etat", "--local"], capture_output=True, text=True,
                       timeout=120)
    verifier("caméra de la tête mire" in r.stdout, f"g1-jetson etat --local ne la montre pas : {r.stdout[-400:]}")
    dire("g1-jetson etat --local : « caméra de la tête mire » (/g1_jetson/etat)")
    return 0


# ---------------------------------------------------------------- l'Atelier

def _lire(url, delai=15):
    with urllib.request.urlopen(url, timeout=delai) as r:
        return r.status, dict(r.headers), r.read()


def atelier(args):
    fin = time.monotonic() + 15
    while True:
        try:
            statut, entetes, corps = _lire(f"{args.api}/api/camera/image?source=tete")
            break
        except urllib.error.HTTPError as e:
            if time.monotonic() > fin:
                raise Echec(f"GET /api/camera/image?source=tete : {e.code} {e.read()[:300]!r}") from None
            time.sleep(0.5)
    verifier(statut == 200 and entetes.get("content-type", entetes.get("Content-Type")) == "image/jpeg",
             f"GET /api/camera/image?source=tete : {statut} {entetes}")
    verifier(_taille_jpeg(corps) == (640, 480), f"taille de l'image servie : {_taille_jpeg(corps)}")
    age = float(entetes.get("x-image-age-s", entetes.get("X-Image-Age-S", "9")))
    verifier(age < 2.0, f"image de {age} s")
    dire(f"GET /api/camera/image?source=tete : JPEG 640 × 480 de {age:.2f} s")
    return 0


def diagnostic(args):
    fin = time.monotonic() + args.delai
    dernier = None
    while time.monotonic() < fin:
        statut, _entetes, corps = _lire(f"{args.api}/api/robot/diagnostic?mode=repetition", delai=30)
        d = json.loads(corps)
        v = next((x for x in d["verifications"] if x["id"] == "camera_tete"), None)
        dernier = v or {"ignoree": [x for x in d["ignorees"] if x["id"] == "camera_tete"]}
        if v is not None and v["etat"] == args.attendu and (args.attendu == "ok" or v.get("conseil")):
            dire(f"« Vérifier le robot » en répétition : camera_tete {v['etat']} : {v['detail']}"
                 + (f" Conseil : {v['conseil']}" if v.get("conseil") else ""))
            return 0
        time.sleep(1.0)
    raise Echec(f"camera_tete n'est pas « {args.attendu} » en {args.delai:.0f} s : {dernier}")


# ---------------------------------------------------------------- Gazebo : détection de la mire et pose

def _placer(monde, x, y, theta):
    requete = (f'name: "g1_proxy", position: {{x: {x}, y: {y}, z: 0.0}}, '
               f'orientation: {{z: {math.sin(theta / 2)}, w: {math.cos(theta / 2)}}}')
    r = subprocess.run(["ign", "service", "-s", f"/world/{monde}/set_pose", "--reqtype", "ignition.msgs.Pose",
                        "--reptype", "ignition.msgs.Boolean", "--timeout", "5000", "--req", requete],
                       capture_output=True, text=True, timeout=30)
    verifier(r.returncode == 0 and "true" in r.stdout, f"set_pose du robot impossible : {r.stdout} {r.stderr}")


def _ecart_angle(a, b):
    return abs(math.degrees(math.atan2(math.sin(a - b), math.cos(a - b))))


def pose_depuis_image(image, mire, camera, cv2, np, M, detecter):
    """(pose du robot (x, y, theta) tirée de la mire, côté en pixels, erreur de reprojection) ou None."""
    vus = detecter(image, cv2)
    coins = vus.get(int(mire["numero"]))
    if coins is None:
        return None, sorted(vus)
    objet = M.coins_mire_local(float(mire["cote_mm"]) / 1000.0)
    K = M.intrinseques(camera)
    _n, rvecs, tvecs, erreurs = cv2.solvePnPGeneric(objet, coins.astype(np.float64), K, np.zeros(5),
                                                    flags=cv2.SOLVEPNP_IPPE)
    i = int(np.argmin(np.asarray(erreurs).reshape(-1)))
    R, _ = cv2.Rodrigues(rvecs[i])
    pose = M.pose_robot_depuis_mire(R, np.asarray(tvecs[i]).reshape(3), mire, camera)
    cote = float(np.mean(np.linalg.norm(coins - np.roll(coins, 1, axis=0), axis=1)))
    return (pose, cote, float(np.asarray(erreurs).reshape(-1)[i])), sorted(vus)


def mire(args):
    try:
        import cv2
        import numpy as np
    except ImportError:
        raise PasPossible("OpenCV absent de .venv-projet") from None
    from atelier import lieu as L
    from atelier.lieu import mires as M
    from outils.mire import detecter
    lieu_charge = L.charger_lieu(args.lieu)
    mires = {s.mire["numero"]: M.mire_complete(s.mire) for s in lieu_charge.salles if s.mire}
    verifier(args.numero in mires, f"le lieu n'a pas de mire n° {args.numero}")
    la_mire = mires[args.numero]
    camera = M.camera_tete(lieu_charge)
    ecoute = Ecoute(f"critere_48_mire_{args.numero}")
    try:
        verifier(ecoute.attendre(lambda: ecoute.odom is not None and len(ecoute.images) >= 2, 30),
                 "ni /g1_jumeau/odom ni image de la caméra de la tête en 30 s")
        if args.placer:
            x, y, theta = (float(v) for v in args.placer.split(","))
            _placer(args.monde, x, y, theta)
            verifier(ecoute.attendre(lambda: math.hypot(ecoute.odom.pose.pose.position.x - x,
                                                        ecoute.odom.pose.pose.position.y - y) < 0.01, 10),
                     f"le robot n'est pas arrivé en ({x} ; {y})")
            time.sleep(1.0)                    # les images rendues après le déplacement
        debut = time.monotonic()
        verifier(ecoute.attendre(lambda: len([1 for t, _ in ecoute.images if t >= debut]) >= VUES, 15),
                 f"moins de {VUES} images en 15 s")
        verite = ecoute.verite()
        vues, autres = [], set()
        for _t, msg in ecoute.images_depuis(debut)[:VUES]:
            image = cv2.imdecode(np.frombuffer(bytes(msg.data), np.uint8), cv2.IMREAD_COLOR)
            resultat, vus = pose_depuis_image(image, la_mire, camera, cv2, np, M, detecter)
            autres |= set(vus)
            if resultat is not None:
                vues.append(resultat)
        verifier(len(vues) >= VUES // 2, f"mire n° {args.numero} détectée dans {len(vues)} image(s) sur {VUES} "
                                         f"(marqueurs vus : {sorted(autres)})")
        xs = np.median([v[0][0] for v in vues])
        ys = np.median([v[0][1] for v in vues])
        thetas = [v[0][2] for v in vues]
        theta = math.atan2(np.median(np.sin(thetas)), np.median(np.cos(thetas)))
        ecart_m = math.hypot(xs - verite[0], ys - verite[1])
        ecart_deg = _ecart_angle(theta, verite[2])
        texte = (f"mire n° {args.numero} ({la_mire['montage']}) détectée dans {len(vues)}/{VUES} images, "
                 f"{np.median([v[1] for v in vues]):.0f} px de côté, reprojection {np.median([v[2] for v in vues]):.2f}"
                 f" px ; pose tirée de la mire ({xs:.3f} ; {ys:.3f} ; {math.degrees(theta):.1f}°), vérité "
                 f"({verite[0]:.3f} ; {verite[1]:.3f} ; {math.degrees(verite[2]):.1f}°) : écart {ecart_m * 100:.1f} cm "
                 f"et {ecart_deg:.2f}°")
        verifier(ecart_m <= TOLERANCE_M and ecart_deg <= TOLERANCE_DEG,
                 f"{texte} (au plus {TOLERANCE_M * 100:.0f} cm et {TOLERANCE_DEG:.0f}°)")
        dire(texte)
    finally:
        ecoute.fermer()
    return 0


def sans_camera(args):
    import rclpy
    rclpy.init()
    noeud = rclpy.create_node("critere_48_sans_camera")
    try:
        fin = time.monotonic() + args.delai
        while time.monotonic() < fin:
            rclpy.spin_once(noeud, timeout_sec=0.2)
            publieurs = noeud.get_publishers_info_by_topic(SUJET_IMAGE)
            verifier(not publieurs, f"{SUJET_IMAGE} est publié sans mire dans le lieu "
                                    f"({[p.node_name for p in publieurs]})")
            verifier(not noeud.get_publishers_info_by_topic("/g1_sim/camera_tete/image"),
                     "le pont de la caméra de Gazebo tourne sans mire dans le lieu")
    finally:
        noeud.destroy_node()
        rclpy.try_shutdown()
    dire(f"lieu sans mire : personne ne publie {SUJET_IMAGE} ({args.delai:.0f} s)")
    return 0


# ---------------------------------------------------------------- restes

def restes(args):
    exclus = {os.getpid(), os.getppid()}
    motifs = (b"camera_usb", b"__node:=camera_tete", b"g1_sim/camera_tete", b"ign gazebo")
    trouves = []
    for d in Path("/proc").iterdir():
        if not d.name.isdigit() or int(d.name) in exclus:
            continue
        try:
            ligne = (d / "cmdline").read_bytes().replace(b"\0", b" ")
            if not any(m in ligne for m in motifs):
                continue
            environ = (d / "environ").read_bytes().split(b"\0")
            if f"ATELIER_LIEUX={args.travail}/lieux".encode() not in environ and args.travail.encode() not in ligne:
                continue
            etat = (d / "stat").read_text().split(") ")[-1].split()[0]
            if etat != "Z":
                trouves.append(f"{d.name} {ligne.decode(errors='replace').strip()[:150]}")
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            continue
    conteneurs = subprocess.run(["docker", "ps", "-aq", "--filter", f"name=^g1-jetson-e2e48-{args.domaine}"],
                                capture_output=True, text=True).stdout.split()
    if trouves or conteneurs:
        print("Restes :\n  " + "\n  ".join(trouves + [f"conteneur {c}" for c in conteneurs]))
        return 1
    print("Aucun processus ni conteneur restant (camera_usb, camera_tete, Gazebo, g1-jetson-e2e48).")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description="Outils du critère 48 (caméra de la tête)")
    sous = p.add_subparsers(dest="commande", required=True)
    s = sous.add_parser("lieu")
    s.add_argument("--dossier", required=True)
    sous.add_parser("conteneur-a-blanc")
    s = sous.add_parser("image-a-jour")
    s.add_argument("--image")
    s = sous.add_parser("images")
    s.add_argument("--delai", type=float, default=30.0)
    s.add_argument("--frequence-min", type=float, default=8.0)
    s.add_argument("--etat", action="store_true")
    sous.add_parser("presence")
    s = sous.add_parser("atelier")
    s.add_argument("--api", required=True)
    s = sous.add_parser("diagnostic")
    s.add_argument("--api", required=True)
    s.add_argument("--attendu", choices=["ok", "attention"], required=True)
    s.add_argument("--delai", type=float, default=20.0)
    s = sous.add_parser("mire")
    s.add_argument("--lieu", required=True)
    s.add_argument("--numero", type=int, required=True)
    s.add_argument("--placer")
    s.add_argument("--monde", default="rdc")
    s = sous.add_parser("sans-camera")
    s.add_argument("--delai", type=float, default=8.0)
    s = sous.add_parser("restes")
    s.add_argument("--travail", required=True)
    s.add_argument("--domaine", default=os.environ.get("ROS_DOMAIN_ID", "36"))
    args = p.parse_args(argv)
    actions = {"lieu": lieu, "conteneur-a-blanc": conteneur_a_blanc, "image-a-jour": image_a_jour, "images": images,
               "presence": presence, "atelier": atelier, "diagnostic": diagnostic, "mire": mire,
               "sans-camera": sans_camera, "restes": restes}
    try:
        return actions[args.commande](args)
    except Echec as e:
        print(f"ÉCHEC : {e}", flush=True)
        return 1
    except PasPossible as e:
        print(f"PAS POSSIBLE : {e}", flush=True)
        return 77


if __name__ == "__main__":
    sys.exit(main())
