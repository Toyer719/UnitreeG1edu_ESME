"""Relais ROS 2 de navigation sur un canal SSH, avec une liste fixe de sujets."""

import base64
import json
import os
from pathlib import Path
import queue
import shlex
import signal
import subprocess
import sys
import threading
import time

COMMANDES = {"/guide/aller": "String", "/guide/stop": "Empty",
             "/reperage/demander": "String", "/pont/arret": "Bool"}
ETATS = {"/odom": "Odometry", "/guide/etat": "String", "/guide/evenement": "String",
         "/reperage/etat": "String", "/pont/etat": "String", "/mouvement/maitre": "String"}
DURABLES = {"/pont/arret", "/mouvement/maitre"}
MAX_LIGNE = 65536
INTERVALLE = 0.5
DELAI_LIAISON = 4.0


def lire(source, messages, ferme):
    try:
        for ligne in iter(lambda: source.readline(MAX_LIGNE + 1), b""):
            if len(ligne) > MAX_LIGNE or not ligne.endswith(b"\n"):
                break
            sujet, contenu = json.loads(ligne)
            messages.put_nowait((sujet, contenu))
    except (OSError, ValueError, queue.Full):
        pass
    finally:
        ferme.set()


def relayer(source, destination, robot):
    import rclpy
    from lifecycle_msgs.srv import GetState
    from nav_msgs.msg import Odometry
    from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
    from rclpy.serialization import deserialize_message, serialize_message
    from rclpy.signals import SignalHandlerOptions
    from std_msgs.msg import Bool, Empty, String

    types = {c.__name__: c for c in (Odometry, Bool, Empty, String)}
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    noeud = rclpy.create_node("atelier_relais_jetson" if robot else "atelier_relais_pc")
    durable = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
    messages = queue.Queue(maxsize=256)
    ferme = threading.Event()
    lecteur = threading.Thread(target=lire, args=(source, messages, ferme), daemon=True)
    lecteur.start()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: ferme.set())

    def envoyer(sujet, contenu=None):
        destination.write(json.dumps([sujet, contenu], separators=(",", ":")).encode() + b"\n")
        destination.flush()

    def transmettre(sujet):
        def envoyer_message(msg):
            envoyer(sujet, base64.b64encode(serialize_message(msg)).decode("ascii"))
        return envoyer_message

    publications = COMMANDES if robot else ETATS
    abonnements = ETATS if robot else COMMANDES
    pubs = {s: noeud.create_publisher(types[t], s, durable if s in DURABLES else 10)
            for s, t in publications.items()}
    for sujet, type_message in abonnements.items():
        qos = durable if sujet in DURABLES else qos_profile_sensor_data if robot else 10
        noeud.create_subscription(types[type_message], sujet, transmettre(sujet), qos)

    etat_nav2 = None
    if robot:
        nav2 = noeud.create_client(GetState, "/bt_navigator/get_state")
        requete_nav2 = None

        def sonder_nav2():
            nonlocal requete_nav2
            if not nav2.service_is_ready():
                envoyer("nav2")
            elif requete_nav2 is None or requete_nav2.done():
                requete_nav2 = nav2.call_async(GetState.Request())
                requete_nav2.add_done_callback(reponse_nav2)

        def reponse_nav2(futur):
            resultat = futur.result()
            if resultat is None:
                envoyer("nav2")
            else:
                courant = resultat.current_state
                envoyer("nav2", [courant.id, courant.label])

        noeud.create_timer(1.0, sonder_nav2)
    else:
        def etat_navigateur(_demande, reponse):
            if etat_nav2 is not None and time.monotonic() - etat_nav2[2] < DELAI_LIAISON:
                reponse.current_state.id, reponse.current_state.label = etat_nav2[:2]
            return reponse

        noeud.create_service(GetState, "/bt_navigator/get_state", etat_navigateur)

    dernier = temps_envoi = time.monotonic()
    try:
        while not ferme.is_set():
            maintenant = time.monotonic()
            if maintenant - dernier > DELAI_LIAISON:
                break
            if maintenant - temps_envoi >= INTERVALLE:
                envoyer(None)
                temps_envoi = maintenant
            for _ in range(32):
                try:
                    sujet, contenu = messages.get_nowait()
                except queue.Empty:
                    break
                if sujet is None:
                    dernier = time.monotonic()
                elif sujet == "nav2" and not robot:
                    etat_nav2 = (*contenu, time.monotonic()) if contenu is not None else None
                elif sujet in pubs:
                    msg = deserialize_message(base64.b64decode(contenu, validate=True), types[publications[sujet]])
                    pubs[sujet].publish(msg)
            rclpy.spin_once(noeud, timeout_sec=0.025)
    finally:
        if robot:
            pubs["/guide/stop"].publish(Empty())
            pubs["/pont/arret"].publish(Bool(data=True))
            for _ in range(5):
                rclpy.spin_once(noeud, timeout_sec=0.05)
        noeud.destroy_node()
        rclpy.shutdown()


def principal():
    if sys.argv[1:] == ["--jetson"]:
        relayer(sys.stdin.buffer, sys.stdout.buffer, robot=True)
        return
    script = Path(__file__).read_bytes()
    code = "import base64; exec(base64.b64decode(" + repr(base64.b64encode(script)) + "))"
    shell = ("source /opt/ros/humble/setup.bash && source /opt/g1/install/local_setup.bash && "
             "export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp CYCLONEDDS_URI=file:///tmp/cyclonedds.xml && "
             "exec python3 -c " + shlex.quote(code) + " --jetson")
    commande = shlex.join(["docker", "exec", "-i", "g1-jetson", "bash", "-c", shell])
    options = ["-F", os.environ["G1_JETSON_SSH_CONFIG"], "-o", "BatchMode=yes",
               "-o", "ConnectTimeout=5", "-o", "ServerAliveInterval=2", "-o", "ServerAliveCountMax=2"]
    with subprocess.Popen(["ssh", *options, os.environ["G1_JETSON"], commande],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as ssh:
        try:
            relayer(ssh.stdout, ssh.stdin, robot=False)
        finally:
            ssh.stdin.close()
            try:
                ssh.wait(timeout=6)
            except subprocess.TimeoutExpired:
                ssh.terminate()


if __name__ == "__main__":
    principal()
