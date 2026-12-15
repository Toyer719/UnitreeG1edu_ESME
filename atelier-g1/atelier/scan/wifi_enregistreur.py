"""Processus autonome du conteneur de scan, sur le réseau interne du G1."""

from pathlib import Path
import signal
import subprocess
import sys
import time

from atelier.scan import slam_client as slam
import rclpy
from rclpy.qos import qos_profile_sensor_data
from rclpy.signals import SignalHandlerOptions
from unitree_api.msg import Request, Response

DOSSIER = Path("/scan")


def etat(texte):
    fichier = DOSSIER / "etat.tmp"
    fichier.write_text(texte)
    fichier.replace(DOSSIER / "etat")


def appeler(noeud, api, parametres):
    identite = time.time_ns()
    recues = []
    pub = noeud.create_publisher(Request, slam.SUJET_REQUETE_ROS, 10)
    abonne = noeud.create_subscription(
        Response, slam.SUJET_REPONSE_ROS,
        lambda msg: recues.append(msg) if msg.header.identity.id == identite else None, qos_profile_sensor_data)
    try:
        fin = time.monotonic() + 8
        while not (pub.get_subscription_count() and noeud.count_publishers(slam.SUJET_REPONSE_ROS)) and time.monotonic() < fin:
            rclpy.spin_once(noeud, timeout_sec=0.1)
        if not (pub.get_subscription_count() and noeud.count_publishers(slam.SUJET_REPONSE_ROS)):
            raise RuntimeError("Service de cartographie Unitree indisponible sur le réseau interne du G1. "
                               "Vérifiez que le LiDAR et la cartographie sont actifs dans Unitree Explore.")
        pub.publish(slam.remplir_requete_ros(Request(), api, parametres, identite))
        fin = time.monotonic() + 15
        while not recues and time.monotonic() < fin:
            rclpy.spin_once(noeud, timeout_sec=0.1)
        if not recues:
            raise RuntimeError(f"Pas de réponse du service de cartographie pour {api}")
        msg = recues[0]
        resultat = slam.lire_reponse(msg.header.status.code, msg.data)
        if not resultat.ok:
            raise RuntimeError(resultat.message)
    finally:
        noeud.destroy_publisher(pub)
        noeud.destroy_subscription(abonne)


def enregistrer(carte):
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    noeud = rclpy.create_node("atelier_scan_wifi")
    fin = DOSSIER / "fin"

    def demander_fin(*_):
        fin.touch()

    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, demander_fin)
    bag = subprocess.Popen(["ros2", "bag", "record", "-s", "sqlite3", "-o", str(DOSSIER / "enregistrement"),
                            "/unitree/slam_mapping/points", "/unitree/slam_mapping/odom"])
    try:
        appeler(noeud, slam.API_DEBUT_SCAN, slam.parametres_debut_scan("indoor"))
        try:
            if bag.poll() is not None:
                raise RuntimeError("L’enregistreur ROS 2 s’est arrêté")
            etat("enregistrement")
            while not fin.exists() and bag.poll() is None:
                time.sleep(0.25)
        finally:
            appeler(noeud, slam.API_FIN_SCAN, slam.parametres_fin_scan(carte))
    finally:
        if bag.poll() is None:
            bag.send_signal(signal.SIGINT)
            bag.wait(timeout=45)
        noeud.destroy_node()
        rclpy.shutdown()
    if not (DOSSIER / "enregistrement/metadata.yaml").is_file():
        raise RuntimeError("Enregistrement ROS 2 incomplet")
    etat("termine" if (DOSSIER / Path(carte).name).is_file() else "termine_sans_pcd")


if __name__ == "__main__":
    try:
        enregistrer(sys.argv[1])
    except Exception as exc:
        etat(f"echec: {exc}")
        raise
