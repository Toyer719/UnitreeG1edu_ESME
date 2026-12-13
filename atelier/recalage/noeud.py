"""Le nœud ROS 2 « recalage » (vague 7, section 14.4 du plan) : agent Recalage.

Il ne fait que passer les messages à la logique (logique.Recalage) et publier ce qu'elle demande ; la vision
(vision.py) tourne ici, seulement pendant une observation. Sujets : SUJETS_RECALAGE de atelier.lieu.recalage.

Paramètres ROS : lieu, etage (défaut : celui du point principal), sujet_image (/camera_tete/image/compressed),
sujet_odom (vide : /state_estimator/odom_pelvis s'il est publié, sinon /odom), sujet_vitesse (défaut
SUJET_VITESSE, /cmd_vel_smoothed : les petits pas passent par la surveillance des obstacles de la navigation,
qui les ralentit ou les arrête comme ceux d'un trajet, avant /cmd_vel), suivre_pont (vrai ; faux en simulation :
pas de pont, /cmd_vel va à Gazebo), automatique (défaut : recalage.automatique du lieu), modele (robot ou
simulation : vitesses atteintes et glissement des petits pas), repere_carte (map), repere_robot (base_link),
frequence (20 Hz). Les points et leurs mires sont relus quand salles.yaml change (pas pendant un recalage).

La position sur la carte (TF carte → robot) n'est donnée à la logique que tant qu'elle avance (FraicheurTf) : le
tampon TF rend encore la dernière transformation quand le repérage s'est arrêté, et la logique ne déplace jamais
un robot sans position.
"""
import json
import time

try:
    import rclpy
    from rclpy.node import Node
except ImportError:      # logique et vision seules, sans ROS (tests)
    rclpy = None
    Node = object

from atelier.lieu import mires as M
from atelier.lieu import recalage as R

from .logique import Recalage

SUJET_ODOM_ROBOT = "/state_estimator/odom_pelvis"
SUJET_ODOM_SIMU = "/odom"
FREQUENCE_ETAT_HZ = 2.0
PERIODE_RELECTURE_S = 2.0
DELAI_TF_S = 1.0                # TF carte → robot dont l'heure n'avance plus depuis ce délai : plus de position


class FraicheurTf:
    """Dit si la TF carte → robot avance encore. Le tampon TF rend la dernière transformation connue même quand
    plus personne ne la publie (repérage perdu, relais arrêté) : on compare son heure d'une lecture à l'autre. Une
    heure nulle est une transformation fixe (toujours bonne)."""

    def __init__(self, delai=DELAI_TF_S):
        self.delai = float(delai)
        self._heure = None
        self._vue = 0.0

    def fraiche(self, heure, maintenant):
        """heure : (secondes, nanosecondes) de la transformation lue ; maintenant : horloge monotone (s)."""
        heure = tuple(heure)
        if heure != self._heure:
            self._heure, self._vue = heure, float(maintenant)
            return True
        return heure == (0, 0) or float(maintenant) - self._vue <= self.delai


def charger_points(lieu, etage=None):
    """(dossier, etage, fiche, salles de l'étage en dicts) d'un lieu (id ou chemin) ; etage None : celui du point
    principal (sinon le premier étage)."""
    from atelier import chemin_lieu
    from atelier.lieu import charger_fiche, charger_salles
    from atelier.lieu.principal import point_principal
    dossier = chemin_lieu(lieu)
    fiche = charger_fiche(dossier)
    if not etage:
        principal = point_principal(dossier)
        etage = principal.etage if principal is not None else fiche.etages[0].id
    salles = [s.vers_dict() for s in charger_salles(dossier) if s.etage == etage]
    return dossier, etage, fiche, salles


class NoeudRecalage(Node):
    """Nœud ROS 2 du recalage sur les mires des points."""

    def __init__(self, parametres=None):
        super().__init__(R.NOEUD_RECALAGE, parameter_overrides=parametres or [])
        from geometry_msgs.msg import Twist
        from nav_msgs.msg import Odometry
        from rcl_interfaces.msg import ParameterDescriptor
        from rclpy.clock import Clock, ClockType
        from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
        from sensor_msgs.msg import CompressedImage
        from std_msgs.msg import Bool, Empty, String
        import tf2_ros

        lieu = self.declare_parameter("lieu", "").value
        etage = self.declare_parameter("etage", "").value
        self.sujet_image = self.declare_parameter("sujet_image", R.SUJET_IMAGE_TETE).value
        sujet_odom = self.declare_parameter("sujet_odom", "").value
        self.sujet_vitesse = self.declare_parameter("sujet_vitesse", R.SUJET_VITESSE).value or R.SUJET_VITESSE
        self.suivre_pont = bool(self.declare_parameter("suivre_pont", True).value)
        libre = ParameterDescriptor(dynamic_typing=True)
        automatique = self.declare_parameter("automatique", None, libre).value
        modele = self.declare_parameter("modele", "robot").value
        self.repere_carte = self.declare_parameter("repere_carte", "map").value
        self.repere_robot = self.declare_parameter("repere_robot", "base_link").value
        frequence = float(self.declare_parameter("frequence", 20.0).value)
        if not lieu:
            raise ValueError("paramètre lieu obligatoire (g1-recalage --lieu L)")
        self.dossier, self.etage, fiche, salles = charger_points(lieu, etage or None)
        self.camera = M.camera_tete(fiche)
        self._fichiers = self._dates_fichiers()
        self.String, self.Twist = String, Twist
        self.pub_etat = self.create_publisher(String, R.SUJET_ETAT, 10)
        self.pub_reperage = self.create_publisher(String, "/reperage/demander", 10)
        # les petits pas entrent dans la chaîne des vitesses AVANT la surveillance des obstacles (collision_monitor)
        self.pub_cmd = self.create_publisher(Twist, self.sujet_vitesse, 10)
        self.cmd_vel_publies = 0
        self.logique = Recalage(salles, reglages=fiche.recalage, camera=self.camera, suivre_pont=self.suivre_pont,
                                modele=modele, automatique=None if automatique is None else bool(automatique),
                                publier_vitesse=self._vitesse, arreter=self._arreter,
                                demander_reperage=self._demander_reperage, publier_etat=self._publier_etat,
                                journal=self.get_logger().info)
        image_qos = QoSProfile(depth=2, reliability=ReliabilityPolicy.BEST_EFFORT, history=HistoryPolicy.KEEP_LAST)
        self.create_subscription(CompressedImage, self.sujet_image, self._sur_image, image_qos)
        self.create_subscription(String, "/guide/etat", self._json(self.logique.sur_guide_etat), 10)
        self.create_subscription(String, "/guide/evenement", self._json(self.logique.sur_guide_evenement), 10)
        self.create_subscription(String, "/guide/aller", self._sur_aller, 10)
        self.create_subscription(Empty, "/guide/stop", self._sur_stop, 10)
        verrou = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                            durability=DurabilityPolicy.TRANSIENT_LOCAL, history=HistoryPolicy.KEEP_LAST)
        self.create_subscription(String, "/mouvement/maitre", self._json(self.logique.sur_maitre), verrou)
        if self.suivre_pont:
            self.create_subscription(Bool, "/pont/arret", self._sur_verrou, verrou)
            self.create_subscription(String, "/pont/etat", self._json(self.logique.sur_pont_etat), 10)
        self.create_subscription(String, "/reperage/etat", self._json(self.logique.sur_reperage), 10)
        self.create_subscription(String, R.SUJET_DEMANDE, self._sur_demande, 10)
        self._odom_robot = 0.0               # instant du dernier /state_estimator/odom_pelvis
        if sujet_odom:
            self.create_subscription(Odometry, sujet_odom, self._odometrie(None), 20)
        else:
            self.create_subscription(Odometry, SUJET_ODOM_ROBOT, self._odometrie("robot"), 20)
            self.create_subscription(Odometry, SUJET_ODOM_SIMU, self._odometrie("simu"), 20)
        self.fraicheur_tf = FraicheurTf()
        self.tampon_tf = tf2_ros.Buffer()
        self.ecoute_tf = tf2_ros.TransformListener(self.tampon_tf, self)
        horloge = Clock(clock_type=ClockType.STEADY_TIME)      # même si la simulation est en pause
        self.create_timer(1.0 / frequence, self._sur_minuterie, clock=horloge)
        self.create_timer(1.0 / FREQUENCE_ETAT_HZ, self._publier_etat_periodique, clock=horloge)
        self.create_timer(PERIODE_RELECTURE_S, self._relire, clock=horloge)
        mires = [f"{s['id']} (n° {s['mire']['numero']})" for s in salles if s.get("mire")]
        self.get_logger().info(
            f"recalage prêt : lieu {self.dossier.name}, étage {self.etage}, {len(mires)} mire(s) "
            f"{', '.join(mires) or '(aucune)'} ; image {self.sujet_image} ; vitesses {self.sujet_vitesse} ; "
            + ("pont suivi" if self.suivre_pont else "sans pont (simulation)")
            + f" ; modèle des pas {modele} ; automatique {self.logique.reglages['automatique']}.")
        self._publier_etat(self.logique.etat())

    # ------------------------------------------------------------ sorties

    def _vitesse(self, vx, vy, wz):
        m = self.Twist()
        m.linear.x, m.linear.y, m.angular.z = float(vx), float(vy), float(wz)
        self.pub_cmd.publish(m)
        self.cmd_vel_publies += 1

    def _arreter(self):
        for _ in range(3):
            self._vitesse(0.0, 0.0, 0.0)

    def _demander_reperage(self, demande):
        self.pub_reperage.publish(self.String(data=json.dumps(demande)))

    def _publier_etat(self, etat):
        self.pub_etat.publish(self.String(data=json.dumps(etat, ensure_ascii=False)))

    def _publier_etat_periodique(self):
        self._publier_etat(self.logique.etat())

    # ------------------------------------------------------------ entrées

    def _json(self, fonction):
        def recevoir(msg):
            try:
                d = json.loads(msg.data)
            except (TypeError, ValueError):
                d = msg.data
            fonction(d)
        return recevoir

    def _sur_aller(self, msg):
        self.logique.sur_aller(msg.data)

    def _sur_stop(self, _msg):
        self.logique.sur_stop()

    def _sur_verrou(self, msg):
        self.logique.sur_pont_arret(bool(msg.data))

    def _sur_demande(self, msg):
        from atelier.lieu import valider_message
        try:
            d = json.loads(msg.data)
        except (TypeError, ValueError):
            self.get_logger().warn(f"{R.SUJET_DEMANDE} : JSON illisible ({msg.data[:80]!r})")
            return
        erreurs = valider_message("demande_recalage", d)
        if erreurs:
            self.get_logger().warn(f"{R.SUJET_DEMANDE} refusée : {' ; '.join(erreurs)}")
            return
        self.logique.sur_demande(d)

    def _odometrie(self, genre):
        from atelier.lieu import quaternion_vers_cap

        def recevoir(msg):
            maintenant = time.monotonic()
            if genre == "robot":
                self._odom_robot = maintenant
            elif genre == "simu" and maintenant - self._odom_robot < 1.0:
                return                      # l'odométrie du robot (ou du faux G1) passe d'abord
            p = msg.pose.pose
            self.logique.sur_odometrie(p.position.x, p.position.y, quaternion_vers_cap(p.orientation))
        return recevoir

    def _sur_image(self, msg):
        if not self.logique.veut_images():
            self.logique.sur_image()
            return
        from .vision import decoder_jpeg, voir_mire
        mire = self.logique.mire_cherchee()
        try:
            image = decoder_jpeg(msg.data.tobytes() if hasattr(msg.data, "tobytes") else bytes(msg.data))
            vue = voir_mire(image, mire, self.camera) if image is not None and mire is not None else None
        except Exception as e:      # noqa: BLE001 : une image abîmée ne doit pas arrêter le nœud
            self.get_logger().warn(f"image de la caméra de la tête illisible : {e}")
            vue = None
        self.logique.sur_vue(vue)

    def _sur_minuterie(self):
        self._lire_tf()
        self.logique.pas()

    def _lire_tf(self):
        from rclpy.time import Time
        from atelier.lieu import quaternion_vers_cap
        try:
            tf = self.tampon_tf.lookup_transform(self.repere_carte, self.repere_robot, Time())
        except Exception:      # noqa: BLE001 : pas de TF (repérage) : la logique voit « pas de position » après 1 s
            return
        heure = (tf.header.stamp.sec, tf.header.stamp.nanosec)
        if not self.fraicheur_tf.fraiche(heure, time.monotonic()):
            return                  # la TF n'avance plus : repérage perdu ou relais arrêté
        t, q = tf.transform.translation, tf.transform.rotation
        self.logique.sur_pose_carte((t.x, t.y, quaternion_vers_cap(q)))

    # ------------------------------------------------------------ relecture des mires

    def _dates_fichiers(self):
        dates = []
        for nom in ("salles.yaml", "lieu.yaml"):
            try:
                dates.append((self.dossier / nom).stat().st_mtime_ns)
            except OSError:
                dates.append(None)
        return dates

    def _relire(self):
        if self.logique.en_cours:
            return
        dates = self._dates_fichiers()
        if dates == self._fichiers:
            return
        self._fichiers = dates
        try:
            _, _, fiche, salles = charger_points(self.dossier, self.etage)
        except Exception as e:      # noqa: BLE001 : fichier en cours d'écriture, ou faux : on garde l'ancien
            self.get_logger().warn(f"points du lieu non relus : {e}")
            return
        self.logique.changer_salles(salles)
        self.camera = M.camera_tete(fiche)
        self.logique.camera = self.camera
        mires = [f"{s['id']} (n° {s['mire']['numero']})" for s in salles if s.get("mire")]
        self.get_logger().info(f"points relus : {len(mires)} mire(s) {', '.join(mires) or '(aucune)'}")

    def arreter(self):
        """Ctrl+C ou SIGTERM : vitesse nulle (trois fois) si un recalage faisait bouger le robot."""
        self.logique.arreter_tout()


def main(args=None, lieu=None, etage=None):
    """Lance le nœud ; lieu et etage (ligne de commande) passent avant les paramètres ROS."""
    import signal
    from rclpy.parameter import Parameter
    from rclpy.signals import SignalHandlerOptions

    def sur_signal(_signum, _frame):
        raise KeyboardInterrupt
    # Ctrl+C et SIGTERM gérés ici : le contexte ROS reste valable pour envoyer la vitesse nulle avant de sortir
    signal.signal(signal.SIGINT, sur_signal)
    signal.signal(signal.SIGTERM, sur_signal)
    rclpy.init(args=args, signal_handler_options=SignalHandlerOptions.NO)
    parametres = []
    if lieu:
        parametres.append(Parameter("lieu", value=str(lieu)))
    if etage:
        parametres.append(Parameter("etage", value=str(etage)))
    noeud = None
    code = 0
    try:
        noeud = NoeudRecalage(parametres)
        rclpy.spin(noeud)
    except KeyboardInterrupt:
        pass
    except Exception as e:      # noqa: BLE001 : message en français, code 1
        print(f"g1-recalage : erreur : {e}", flush=True)
        code = 1
    finally:
        if noeud is not None:
            noeud.arreter()
            noeud.destroy_node()
        if rclpy.ok():
            rclpy.try_shutdown()
    return code


__all__ = ["FraicheurTf", "NoeudRecalage", "charger_points", "main"]
