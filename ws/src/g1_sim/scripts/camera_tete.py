#!/usr/bin/env python3
"""
Nœud camera_tete de g1_sim : l'image de la caméra de la tête de Gazebo, compressée en JPEG.

Vague 7 (section 14.5 du plan). Dans Gazebo, la caméra de la tête du robot proxy publie des images
brutes ; le pont ros_gz_bridge (config/pont_camera_tete.yaml) les passe à ROS 2 sur
/g1_sim/camera_tete/image (sensor_msgs/Image, rgb8). Ce nœud les compresse en JPEG (qualité 80,
Pillow) et les publie sur le même sujet que la vraie caméra du robot :

  /camera_tete/image/compressed   sensor_msgs/CompressedImage, format jpeg, frame_id camera_tete,
                                  QoS des capteurs (au mieux, profondeur 2), au rythme de Gazebo
                                  (10 Hz)

Paramètres : sujet_entree (/g1_sim/camera_tete/image), sujet_sortie
(/camera_tete/image/compressed), repere (camera_tete), qualite (80). Une image mal formée est
ignorée (une ligne dans le journal) ; jamais de plantage. Lancé par simulation.launch.py
(camera_tete:=auto|true), à côté de Gazebo.
"""
import array
import io
import signal
import sys

SUJET_ENTREE = '/g1_sim/camera_tete/image'
SUJET_SORTIE = '/camera_tete/image/compressed'
REPERE = 'camera_tete'
QUALITE = 80
# Encodages de sensor_msgs/Image que Gazebo peut donner → mode brut de Pillow, octets par pixel
ENCODAGES = {'rgb8': ('RGB', 3), 'bgr8': ('BGR', 3), 'rgba8': ('RGBA', 4), 'bgra8': ('BGRA', 4),
             'mono8': ('L', 1)}


class ImageMalFormee(ValueError):
    """Image brute impossible à compresser (encodage inconnu, taille fausse)."""


def jpeg_depuis_brut(donnees, largeur, hauteur, encodage, pas, qualite=QUALITE):
    """
    Octets JPEG d'une image brute de sensor_msgs/Image.

    donnees, largeur, hauteur, encodage et pas (octets par ligne) : les champs du message.
    ImageMalFormee si l'encodage est inconnu ou si les données sont trop courtes.
    """
    from PIL import Image
    if encodage not in ENCODAGES:
        raise ImageMalFormee(f'encodage « {encodage} » inconnu ({", ".join(ENCODAGES)})')
    mode, octets = ENCODAGES[encodage]
    largeur, hauteur, pas = int(largeur), int(hauteur), int(pas)
    if largeur <= 0 or hauteur <= 0:
        raise ImageMalFormee(f'taille {largeur} × {hauteur} impossible')
    pas = pas or largeur * octets
    if pas < largeur * octets or len(donnees) < pas * (hauteur - 1) + largeur * octets:
        raise ImageMalFormee(f'{len(donnees)} octets pour une image de {largeur} × {hauteur} '
                             f'({encodage}, pas {pas})')
    brut = bytes(donnees)
    if mode in ('BGR', 'BGRA', 'RGBA'):
        image = Image.frombuffer('RGBA' if octets == 4 else 'RGB', (largeur, hauteur), brut,
                                 'raw', mode, pas, 1).convert('RGB')
    else:
        image = Image.frombuffer(mode, (largeur, hauteur), brut, 'raw', mode, pas, 1)
    sortie = io.BytesIO()
    image.save(sortie, format='JPEG', quality=int(qualite))
    return sortie.getvalue()


def main(args=None):
    """Lance le nœud camera_tete (ros2 run g1_sim camera_tete)."""
    import rclpy
    from rclpy.executors import ExternalShutdownException
    from rclpy.node import Node
    from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
    from sensor_msgs.msg import CompressedImage, Image

    qos_capteurs = QoSProfile(depth=2, reliability=ReliabilityPolicy.BEST_EFFORT,
                              durability=DurabilityPolicy.VOLATILE,
                              history=HistoryPolicy.KEEP_LAST)
    # L'image brute (900 ko) part en des centaines de morceaux UDP : « au mieux », un seul morceau
    # perdu (tampon de réception plein) perd toute l'image, et plus rien n'arrivait après la
    # première (12/12). Le pont de Gazebo publie en « fiable » : on s'abonne en fiable, les
    # morceaux perdus sont renvoyés.
    qos_brute = QoSProfile(depth=2, reliability=ReliabilityPolicy.RELIABLE,
                           durability=DurabilityPolicy.VOLATILE, history=HistoryPolicy.KEEP_LAST)

    class CameraTete(Node):
        """Reçoit les images brutes de Gazebo et publie leurs JPEG."""

        def __init__(self):
            super().__init__('camera_tete')
            self.entree = self.declare_parameter('sujet_entree', SUJET_ENTREE).value
            self.sortie = self.declare_parameter('sujet_sortie', SUJET_SORTIE).value
            self.repere = self.declare_parameter('repere', REPERE).value
            self.qualite = int(self.declare_parameter('qualite', QUALITE).value)
            self.publiees = 0
            self.derniere_erreur = None
            self.pub = self.create_publisher(CompressedImage, self.sortie, qos_capteurs)
            self.create_subscription(Image, self.entree, self.recevoir, qos_brute)
            self.get_logger().info(f'caméra de la tête de Gazebo : {self.entree} → {self.sortie} '
                                   f'(JPEG qualité {self.qualite}, repère {self.repere})')

        def recevoir(self, msg):
            try:
                jpeg = jpeg_depuis_brut(msg.data, msg.width, msg.height, msg.encoding, msg.step,
                                        self.qualite)
            except ImageMalFormee as e:
                if str(e) != self.derniere_erreur:
                    self.get_logger().error(f'image de Gazebo ignorée : {e}')
                self.derniere_erreur = str(e)
                return
            sortie = CompressedImage()
            sortie.header.stamp = msg.header.stamp
            sortie.header.frame_id = self.repere
            sortie.format = 'jpeg'
            sortie.data = array.array('B', jpeg)
            self.pub.publish(sortie)
            self.publiees += 1
            if self.publiees == 1:
                self.get_logger().info(f'première image publiée ({msg.width} × {msg.height})')

    rclpy.init(args=args)

    def sur_sigterm(_numero, _cadre):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, sur_sigterm)
    noeud = None
    try:
        noeud = CameraTete()
        rclpy.spin(noeud)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if noeud is not None:
            noeud.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    return 0


if __name__ == '__main__':
    sys.exit(main())
