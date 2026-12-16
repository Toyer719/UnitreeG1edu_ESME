#!/usr/bin/env bash
# Sur REMI : bash Remi/lanceurs/robot/retablir-lidar.sh
# Démarre les services capteurs arrêtés, puis attend un vrai nuage LiDAR.
set -euo pipefail

dossier="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
export G1_HOST="${G1_HOST:-192.168.0.105}"
exec bash "$dossier/connecter-robot.sh" -o BatchMode=yes -o ConnectTimeout=5 '
    set -e
    commande="source /opt/g1/env.sh && exec python3 -u -"
    if [ "$(docker inspect -f "{{.State.Running}}" g1-jetson 2>/dev/null)" = true ]; then
        exec docker exec -i g1-jetson bash -c "$commande"
    fi
    exec docker run --rm -i --network host --entrypoint /bin/bash \
        -e ROS_DOMAIN_ID=0 -e ROS_LOG_DIR=/tmp/ros-log \
        g1-jetson:arm64 -c "$commande"
' <<'PY'
import json
import sys
import time

import rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import PointCloud2
from unitree_api.msg import Request, Response

LIVOX = "/utlidar/cloud_livox_mid360"
SERVICES = ("lidar_driver", "unitree_slam")

rclpy.init()
node = rclpy.create_node("remi_retour_lidar")
nuages = {}
reponses = {}
identite = None


def recevoir_nuage(sujet, message):
    if message.width and message.height and message.data:
        nuages[sujet] = time.monotonic()


def recevoir_reponse(message):
    if message.header.identity.id == identite:
        reponses[identite] = message


def attendre(condition, delai):
    fin = time.monotonic() + delai
    while not condition() and time.monotonic() < fin:
        rclpy.spin_once(node, timeout_sec=0.15)
    return condition()


def appeler(api, parametres):
    global identite
    identite = time.time_ns()
    requete = Request()
    requete.header.identity.id = identite
    requete.header.identity.api_id = api
    requete.parameter = json.dumps(parametres)
    publieur.publish(requete)
    if not attendre(lambda: identite in reponses, 5):
        raise RuntimeError(f"robot_state {api} ne répond pas.")
    reponse = reponses.pop(identite)
    if reponse.header.status.code:
        raise RuntimeError(f"robot_state {api} a renvoyé le code {reponse.header.status.code}.")
    return reponse.data


try:
    for sujet in (LIVOX, "/points"):
        node.create_subscription(PointCloud2, sujet, lambda msg, s=sujet: recevoir_nuage(s, msg),
                                 qos_profile_sensor_data)
    if not attendre(lambda: LIVOX in nuages, 4):
        publieur = node.create_publisher(Request, "/api/robot_state/request", 10)
        node.create_subscription(Response, "/api/robot_state/response", recevoir_reponse, 10)
        if not attendre(lambda: publieur.get_subscription_count() > 0, 5):
            raise RuntimeError("Service robot_state introuvable sur le réseau interne du G1.")
        services = {s["name"]: s["status"] for s in json.loads(appeler(1003, {}))}
        for nom in SERVICES:
            etat = services.get(nom)
            print(f"{nom} : {'absent' if etat is None else 'actif' if etat == 0 else f'statut {etat}'}")
            if etat == 1:
                appeler(1001, {"name": nom, "switch": 1})
                print(f"Démarrage demandé pour {nom}.")
        if not attendre(lambda: LIVOX in nuages, 15):
            raise RuntimeError("Aucun nuage LiDAR reçu après la tentative de récupération.")
    print(f"LiDAR OK, nuage reçu sur {LIVOX}.")
    if node.count_publishers("/points") or node.count_subscribers("/points") > 1:
        if not attendre(lambda: "/points" in nuages, 4):
            raise RuntimeError("Le LiDAR publie, mais le relais de navigation /points ne publie pas.")
        print("Navigation OK, nuage reçu sur /points.")
except (RuntimeError, ValueError, KeyError, TypeError) as erreur:
    print(f"Échec : {erreur}", file=sys.stderr)
    sys.exit(1)
finally:
    node.destroy_node()
    rclpy.shutdown()
PY
