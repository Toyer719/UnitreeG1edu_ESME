#!/usr/bin/env bash
# Lance l'Atelier pour naviguer sur REMI. Arguments : IPv4 du Jetson, puis options g1-atelier.
set -euo pipefail

jetson="${1:-192.168.0.105}"
if (( $# > 0 )); then shift; fi
racine="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
identite="${G1_WIFI_IDENTITE:-$racine/../../Remi/.ssh-g1/id_ed25519}"
hotes="${G1_WIFI_HOTES:-$racine/../../Remi/.ssh-g1/known_hosts}"

read -r interface adresse < <(python3 - "$jetson" <<'PY'
import ipaddress
import json
import re
import subprocess
import sys

cible = str(ipaddress.IPv4Address(sys.argv[1]))
route = json.loads(subprocess.check_output(["ip", "-j", "route", "get", cible]))[0]
interface = route["dev"]
if not re.fullmatch(r"[a-zA-Z0-9_.-]+", interface):
    sys.exit("Nom d’interface réseau invalide.")
if subprocess.check_output(["iwgetid", interface, "--raw"], text=True).strip() != "REMI":
    sys.exit("Connectez le PC au Wi-Fi REMI.")
print(interface, ipaddress.IPv4Address(route["prefsrc"]))
PY
)
config="$(mktemp)"
trap 'unlink "$config"' EXIT
cat > "$config" <<SSH
Host $jetson
    IdentityFile "$identite"
    IdentitiesOnly yes
    HostKeyAlias 192.168.123.164
    UserKnownHostsFile "$hotes"
    StrictHostKeyChecking yes
    UpdateHostKeys no
SSH
export G1_JETSON="unitree@$jetson" G1_JETSON_SSH_CONFIG="$config"
ssh -F "$config" -o BatchMode=yes -o ConnectTimeout=5 "$G1_JETSON" true
export ATELIER_WIFI_PC="$interface" ATELIER_WIFI_IP_PC="$adresse" ATELIER_WIFI_JETSON=wlan0
# Les messages de navigation sont relayés par SSH entre deux graphes ROS 2.
export ATELIER_RELAIS_SSH=1 ATELIER_JETSON="$jetson" ROS_DOMAIN_ID=0 ROS_LOCALHOST_ONLY=0
export CYCLONEDDS_URI='<CycloneDDS><Domain><General><Interfaces><NetworkInterface name="lo"/></Interfaces></General><Discovery><ParticipantIndex>auto</ParticipantIndex><MaxAutoParticipantIndex>100</MaxAutoParticipantIndex><Peers><Peer address="127.0.0.1"/></Peers></Discovery></Domain></CycloneDDS>'
unset G1_CYCLONEDDS_URI
G1_VITESSE_MAX="${G1_VITESSE_MAX:-0.2}" bash "$racine/bin/g1-atelier" "$@"
