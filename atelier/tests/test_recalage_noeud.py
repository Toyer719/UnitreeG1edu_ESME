"""Le nœud ROS 2 « recalage » en vrai (vague 7, section 14.4 du plan) : agent Recalage.

python -m atelier.recalage lancé dans son domaine ROS 2 (162 par défaut), sur une copie du demo avec des mires,
contre un petit monde ROS 2 du test : le robot (il suit /cmd_vel_smoothed, l'entrée de la surveillance des obstacles :
le nœud ne publie plus rien directement sur /cmd_vel), son odométrie (/state_estimator/odom_pelvis), le
TF map → base_link (décalé exprès), la caméra de la tête (images rendues par projection, en JPEG), le guide, le pont
et le relais du repérage. On vérifie le câblage : déclenchement par /guide/evenement, correction du repérage par
/reperage/demander, petits pas sur /cmd_vel_smoothed, /recalage/etat conforme, « Recaler maintenant » et demande refusée,
ARRÊT (/guide/stop) et verrou transient_local (/pont/arret posé avant le lancement), Ctrl+C pendant un pas (vitesse
nulle), relecture de salles.yaml. Sauté sans ROS 2 ou sans OpenCV ArUco.
"""
import json
import math
import os
import signal
import subprocess
import threading
import time

import pytest

os.environ.setdefault("ROS_DOMAIN_ID", "162")
rclpy = pytest.importorskip("rclpy", reason="ROS 2 n'est pas chargé : source ~/robot-g1/setup/env.sh")
cv2 = pytest.importorskip("cv2")
if not hasattr(cv2, "aruco"):
    pytest.skip("OpenCV sans ArUco : lancer avec .venv-projet", allow_module_level=True)

import atelier  # noqa: E402
from atelier import lieu as L  # noqa: E402
from atelier.lieu import mires as M  # noqa: E402
from atelier.lieu import recalage as R  # noqa: E402
from atelier.lieu import valider_message  # noqa: E402
from atelier.recalage import vision as V  # noqa: E402
from atelier.recalage.logique import angle, relative  # noqa: E402

from .test_recalage_communs import mires_du_critere, poser_mires  # noqa: E402

PYTHON = atelier.RACINE / ".venv-projet" / "bin" / "python"


def env_projet():
    chemin = os.pathsep.join(x for x in (str(atelier.RACINE), os.environ.get("PYTHONPATH")) if x)
    return dict(os.environ, PYTHONPATH=chemin, PYTHONDONTWRITEBYTECODE="1", PYTHONUNBUFFERED="1")


@pytest.fixture
def lieu(tmp_path):
    dossier = L.copier_lieu(atelier.RACINE / "lieux" / "demo", tmp_path / "essai")
    salles = [s.vers_dict() for s in L.charger_salles(dossier)]
    rapport = poser_mires(dossier, mires_du_critere(salles))
    assert rapport.ok, rapport.texte()
    return dossier


def lancer_noeud(dossier, *parametres):
    commande = [str(PYTHON), "-m", "atelier.recalage", "--lieu", str(dossier), "--", "--ros-args",
                "-p", "modele:=simulation"]
    for p in parametres:
        commande += ["-p", p]
    return subprocess.Popen(commande, env=env_projet(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            start_new_session=True, cwd=str(atelier.RACINE))


def arreter_noeud(p, sig=signal.SIGINT):
    try:
        os.killpg(p.pid, sig)
    except ProcessLookupError:
        pass
    try:
        sortie, _ = p.communicate(timeout=15)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        sortie, _ = p.communicate()
    return sortie


class MondeRos:
    """Le robot simulé et ce que voit le nœud recalage, dans un nœud ROS 2 du test (20 Hz)."""

    def __init__(self, dossier, depart, decalage=(0.0, 0.0, 0.0), verrou=None):
        from geometry_msgs.msg import TransformStamped, Twist
        from nav_msgs.msg import Odometry
        from rclpy.executors import SingleThreadedExecutor
        from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
        from rclpy.signals import SignalHandlerOptions
        from sensor_msgs.msg import CompressedImage
        from std_msgs.msg import Bool, Empty, String
        import tf2_ros
        self.contexte = rclpy.Context()
        rclpy.init(context=self.contexte, signal_handler_options=SignalHandlerOptions.NO)
        self.noeud = n = rclpy.create_node("essai_monde_recalage", context=self.contexte)
        self.String, self.Empty, self.Odometry, self.TransformStamped = String, Empty, Odometry, TransformStamped
        self.CompressedImage = CompressedImage
        self.verrou = threading.Lock()
        self.verite = tuple(depart)
        self.decalage = tuple(decalage)
        self.origine_odom = (0.5, -1.0, 0.2)
        self.consigne, self.t_consigne = (0.0, 0.0, 0.0), 0.0
        self.cmd_vel, self.etats, self.demandes = [], [], []      # demandes : (demande, vérité à cet instant)
        self.guide = {"version": 1, "etat": "attente", "cible": None, "reste_m": None, "itineraire": []}
        self.pont = {"version": 1, "etat": "pret", "verrou": False, "message": "",
                     "minimums": {"vitesse_min_lin": 0.2, "vitesse_min_rot": 0.3},
                     "mode_robot": {"fsm": 501, "nom": "marche", "en_marche": True,
                                    "modes_marche": [500, 501, 801, 802]}}
        self.reperage = {"version": 1, "etat": "repere", "repere": True, "demande": "atelier-1"}
        self._reperage_fin = None
        self.mires = [s.mire for s in L.charger_salles(dossier) if s.mire]
        fiable = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                            durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.pub_verrou = n.create_publisher(Bool, "/pont/arret", fiable)
        if verrou is not None:
            self.pub_verrou.publish(Bool(data=verrou))
        self.pub_maitre = n.create_publisher(String, "/mouvement/maitre", fiable)
        self.pub_guide = n.create_publisher(String, "/guide/etat", 10)
        self.pub_evenement = n.create_publisher(String, "/guide/evenement", 10)
        self.pub_aller = n.create_publisher(String, "/guide/aller", 10)
        self.pub_stop = n.create_publisher(Empty, "/guide/stop", 10)
        self.pub_pont = n.create_publisher(String, "/pont/etat", 10)
        self.pub_reperage = n.create_publisher(String, "/reperage/etat", 10)
        self.pub_demande = n.create_publisher(String, "/recalage/demande", 10)
        self.pub_odom = n.create_publisher(Odometry, "/state_estimator/odom_pelvis", 20)
        self.pub_image = n.create_publisher(CompressedImage, "/camera_tete/image/compressed", 2)
        self.tf = tf2_ros.TransformBroadcaster(n)
        n.create_subscription(Twist, R.SUJET_VITESSE, self._sur_cmd, 50)
        self.cmd_vel_directs = []       # rien ne doit arriver sur /cmd_vel sans passer par la surveillance
        n.create_subscription(Twist, "/cmd_vel", lambda m: self.cmd_vel_directs.append(m), 50)
        n.create_subscription(String, "/recalage/etat", self._sur_etat, 50)
        n.create_subscription(String, "/reperage/demander", self._sur_demande, 10)
        self._tic = 0
        n.create_timer(0.05, self._pas)
        self.executeur = SingleThreadedExecutor(context=self.contexte)
        self.executeur.add_node(n)
        self.fil = threading.Thread(target=self.executeur.spin, daemon=True)
        self.fil.start()

    def _sur_cmd(self, m):
        with self.verrou:
            self.cmd_vel.append((time.monotonic(), m.linear.x, m.linear.y, m.angular.z))
            self.consigne, self.t_consigne = (m.linear.x, m.linear.y, m.angular.z), time.monotonic()

    def _sur_etat(self, m):
        with self.verrou:
            self.etats.append((time.monotonic(), json.loads(m.data)))

    def _sur_demande(self, m):
        d = json.loads(m.data)
        with self.verrou:
            self.demandes.append((d, self.verite))
            self.reperage = {"version": 1, "etat": "en_cours", "repere": False, "demande": d["id"]}
            self._reperage_fin = (time.monotonic() + 1.0, d)

    def _pas(self):
        from atelier.lieu import cap_vers_quaternion
        maintenant = time.monotonic()
        with self.verrou:
            vx, vy, wz = self.consigne if maintenant - self.t_consigne < 0.3 else (0.0, 0.0, 0.0)
            x, y, th = self.verite
            c, s = math.cos(th), math.sin(th)
            self.verite = (x + (c * vx - s * vy) * 0.05, y + (s * vx + c * vy) * 0.05, angle(th + wz * 0.05))
            if self._reperage_fin is not None and maintenant >= self._reperage_fin[0]:
                d = self._reperage_fin[1]
                self._reperage_fin = None
                self.decalage = (0.0, 0.0, 0.0)
                self.reperage = {"version": 1, "etat": "repere", "repere": True, "demande": d["id"]}
            verite, decalage = self.verite, self.decalage
            guide, pont, reperage = dict(self.guide), dict(self.pont), dict(self.reperage)
        stamp = self.noeud.get_clock().now().to_msg()
        o = relative(self.origine_odom, verite)
        odom = self.Odometry()
        odom.header.stamp, odom.header.frame_id, odom.child_frame_id = stamp, "odom", "base_link"
        odom.pose.pose.position.x, odom.pose.pose.position.y = o[0], o[1]
        q = cap_vers_quaternion(o[2])
        odom.pose.pose.orientation.x, odom.pose.pose.orientation.y = q[0], q[1]
        odom.pose.pose.orientation.z, odom.pose.pose.orientation.w = q[2], q[3]
        self.pub_odom.publish(odom)
        t = self.TransformStamped()
        t.header.stamp, t.header.frame_id, t.child_frame_id = stamp, "map", "base_link"
        t.transform.translation.x, t.transform.translation.y = verite[0] + decalage[0], verite[1] + decalage[1]
        q = cap_vers_quaternion(verite[2] + decalage[2])
        t.transform.rotation.x, t.transform.rotation.y, t.transform.rotation.z, t.transform.rotation.w = q
        self.tf.sendTransform(t)
        self._tic += 1
        if self._tic % 2 == 0:
            image = V.rendre_vue(verite, self.mires)
            ok, jpeg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 80])
            m = self.CompressedImage()
            m.header.stamp, m.header.frame_id, m.format = stamp, "camera_tete", "jpeg"
            m.data = jpeg.tobytes()
            self.pub_image.publish(m)
            if pont.get("etat") == "pret" and (vx or vy or wz):
                pont["etat"] = "en_mouvement"
            self.pub_pont.publish(self.String(data=json.dumps(pont)))
        if self._tic % 4 == 0:
            self.pub_guide.publish(self.String(data=json.dumps(guide)))
            self.pub_reperage.publish(self.String(data=json.dumps(reperage)))

    # ------------------------------------------------ outils du test

    def evenement(self, code, salle):
        self.pub_evenement.publish(self.String(data=json.dumps({"version": 1, "code": code, "texte": "",
                                                                "salle": salle})))

    def dernier(self):
        with self.verrou:
            return self.etats[-1][1] if self.etats else None

    def attendre(self, condition, delai, message):
        fin = time.monotonic() + delai
        while time.monotonic() < fin:
            v = condition()
            if v:
                return v
            time.sleep(0.05)
        raise AssertionError(f"{message} (dernier état : {self.dernier()})")

    def non_nuls(self, depuis=0.0):
        with self.verrou:
            return [c for c in self.cmd_vel if c[0] >= depuis and any(abs(v) > 1e-9 for v in c[1:])]

    def conformes(self):
        with self.verrou:
            etats = [e for _, e in self.etats]
        assert etats
        for e in etats:
            assert valider_message("etat_recalage", e) == [], e

    def fermer(self):
        self.executeur.shutdown()
        self.noeud.destroy_node()
        rclpy.try_shutdown(context=self.contexte)


def arrivee_de(dossier, ident, ecart=(0.0, 0.0, 0.0)):
    from atelier.recalage.logique import composer
    salle = next(s for s in L.charger_salles(dossier) if s.id == ident).vers_dict()
    a = (M.poses_de_la_mire(salle) or {"arrivee": salle["pose"]})["arrivee"]
    return composer((a["x"], a["y"], a["theta"]), ecart), salle


def test_recalage_complet_par_ros(lieu):
    depart, salle = arrivee_de(lieu, "b204", (0.10, -0.08, math.radians(10)))
    monde = MondeRos(lieu, depart, decalage=(0.30, -0.20, 0.087))
    noeud = lancer_noeud(lieu)
    try:
        monde.attendre(lambda: monde.dernier(), 30.0, "le nœud ne publie pas /recalage/etat")
        assert monde.dernier()["etat"] == "repos" and monde.dernier()["automatique"] is True
        monde.attendre(lambda: monde.pub_evenement.get_subscription_count(), 10.0, "pas d'abonné à /guide/evenement")
        time.sleep(1.0)
        with monde.verrou:
            monde.guide = dict(monde.guide, etat="arrive", cible="b204")
        time.sleep(0.4)
        monde.evenement("arrivee", "b204")
        e = monde.attendre(lambda: monde.dernier()["etat"] in ("fini", "echec", "refuse", "annule")
                           and monde.dernier(), 90.0, "le recalage ne finit pas")
        assert e["etat"] == "fini" and e["salle"] == "b204" and e["reperage_corrige"] is True, \
            json.dumps(e, ensure_ascii=False)
        assert len(monde.demandes) == 1
        demande, verite = monde.demandes[0]
        assert valider_message("demande_reperage", demande) == []
        assert math.hypot(demande["x"] - verite[0], demande["y"] - verite[1]) < 0.03       # la pose tirée de la mire
        cible = M.pose_cible(salle)
        assert math.hypot(monde.verite[0] - cible[0], monde.verite[1] - cible[1]) < 0.08
        assert abs(math.degrees(angle(monde.verite[2] - cible[2]))) < 5
        assert monde.non_nuls() and min(abs(c[1]) or abs(c[2]) or 1 for c in monde.non_nuls()) >= 0.2 - 1e-9
        etats = [x["etat"] for _, x in monde.etats]
        for etat in ("observation", "correction", "placement", "verification", "fini"):
            assert etat in etats, etats
        monde.conformes()
        # « Recaler maintenant » (sans point : le plus proche) puis une demande non conforme, ignorée
        n = len(monde.etats)
        monde.pub_demande.publish(monde.String(data=json.dumps({"version": 1, "id": "essai-1", "action": "recaler"})))
        monde.attendre(lambda: any(x["declencheur"] == "manuel" for _, x in monde.etats[n:]), 10.0,
                       "« Recaler maintenant » sans effet")
        e = monde.attendre(lambda: monde.dernier()["etat"] in ("fini", "echec") and monde.dernier(), 60.0,
                           "le recalage manuel ne finit pas")
        assert e["etat"] == "fini" and e["declencheur"] == "manuel" and e["salle"] == "b204", e
        monde.pub_demande.publish(monde.String(data=json.dumps({"id": "x", "action": "danser"})))
        time.sleep(1.0)
        assert monde.dernier()["etat"] == "fini"
        # corrections après revue : les petits pas passent par la surveillance des obstacles, jamais droit à /cmd_vel
        assert monde.cmd_vel_directs == []
    finally:
        sortie = arreter_noeud(noeud)
        monde.fermer()
    assert "Traceback" not in sortie, sortie
    assert "recalage prêt" in sortie and "3 mire(s)" in sortie, sortie
    assert "vitesses /cmd_vel_smoothed" in sortie, sortie


def test_arret_pendant_un_pas_et_rien_ne_repart(lieu):
    depart, salle = arrivee_de(lieu, "b204", (-0.45, 0.0, 0.0))
    monde = MondeRos(lieu, depart)
    noeud = lancer_noeud(lieu)
    try:
        monde.attendre(lambda: monde.dernier() and monde.pub_stop.get_subscription_count(), 30.0, "nœud muet")
        time.sleep(1.0)
        with monde.verrou:
            monde.guide = dict(monde.guide, etat="arrive", cible="b204")
        time.sleep(0.4)
        monde.evenement("arrivee", "b204")
        monde.attendre(lambda: monde.non_nuls(), 30.0, "aucun pas")
        t = time.monotonic()
        monde.pub_stop.publish(monde.Empty())
        e = monde.attendre(lambda: monde.dernier()["etat"] == "annule" and monde.dernier(), 2.0, "pas d'annulation")
        assert e["probleme"] == "arret"
        assert time.monotonic() - t < 1.0
        time.sleep(0.5)
        libre = time.monotonic()
        x0 = monde.verite
        time.sleep(5.0)
        assert not monde.non_nuls(libre), "le robot repart seul"
        assert math.hypot(monde.verite[0] - x0[0], monde.verite[1] - x0[1]) < 0.02
        assert monde.dernier()["etat"] == "annule"
        with monde.verrou:
            nuls = [c for c in monde.cmd_vel if c[0] >= t and not any(c[1:])]
        assert len(nuls) >= 3                                          # vitesse nulle trois fois
    finally:
        arreter_noeud(noeud)
        monde.fermer()


def test_verrou_pose_avant_le_lancement_et_ctrl_c_pendant_un_pas(lieu):
    depart, salle = arrivee_de(lieu, "b204", (-0.45, 0.0, 0.0))
    monde = MondeRos(lieu, depart, verrou=True)
    noeud = lancer_noeud(lieu)
    try:
        monde.attendre(lambda: monde.dernier() and monde.pub_evenement.get_subscription_count(), 30.0, "nœud muet")
        time.sleep(1.5)
        with monde.verrou:
            monde.guide = dict(monde.guide, etat="arrive", cible="b204")
        time.sleep(0.4)
        monde.evenement("arrivee", "b204")
        e = monde.attendre(lambda: monde.dernier()["etat"] == "annule" and monde.dernier(), 5.0,
                           "le verrou (transient_local) n'est pas vu")
        assert e["probleme"] == "verrou" and not monde.non_nuls()
        from std_msgs.msg import Bool
        monde.pub_verrou.publish(Bool(data=False))
        time.sleep(1.0)
        monde.pub_demande.publish(monde.String(data=json.dumps({"version": 1, "id": "essai-2", "action": "recaler",
                                                                "salle": "b204"})))
        monde.attendre(lambda: monde.non_nuls(), 30.0, "aucun pas après « Recaler maintenant »")
        t = time.monotonic()
        sortie = arreter_noeud(noeud)
        time.sleep(0.3)
        with monde.verrou:
            nuls = [c for c in monde.cmd_vel if c[0] >= t - 0.05 and not any(c[1:])]
        assert len(nuls) >= 3, sortie                                  # Ctrl+C : vitesse nulle avant de sortir
        assert "Traceback" not in sortie, sortie
    finally:
        arreter_noeud(noeud)
        monde.fermer()


def test_mires_relues_quand_salles_yaml_change(lieu):
    depart, _ = arrivee_de(lieu, "infirmerie")
    monde = MondeRos(lieu, depart)
    noeud = lancer_noeud(lieu, "automatique:=false")
    try:
        monde.attendre(lambda: monde.dernier(), 30.0, "nœud muet")
        assert monde.dernier()["automatique"] is False
        salles = [s.vers_dict() for s in L.charger_salles(lieu)]
        infirmerie = next(s for s in salles if s["id"] == "infirmerie")
        poser_mires(lieu, {"infirmerie": M.mire_par_defaut(infirmerie, salles)})
        time.sleep(3.0)
        with monde.verrou:
            monde.mires = [s.mire for s in L.charger_salles(lieu) if s.mire]
        monde.pub_demande.publish(monde.String(data=json.dumps({"version": 1, "id": "essai-3", "action": "recaler",
                                                                "salle": "infirmerie"})))
        e = monde.attendre(lambda: monde.dernier()["salle"] == "infirmerie" and monde.dernier()["etat"] in (
            "fini", "echec", "refuse", "annule") and monde.dernier(), 40.0, "infirmerie pas recalée")
        assert e["etat"] == "fini", e
    finally:
        sortie = arreter_noeud(noeud)
        monde.fermer()
    assert "points relus : 4 mire(s)" in sortie, sortie
