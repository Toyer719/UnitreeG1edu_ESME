#!/usr/bin/env bash
# Ouvre un accès opérateur à la page Qwen pour la session Atelier de ce PC.
set -euo pipefail

dossier="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
export G1_HOST="${G1_HOST:-192.168.0.105}"
python3 -c 'import ipaddress,sys; ipaddress.IPv4Address(sys.argv[1])' "$G1_HOST"
curl --silent --show-error --fail --max-time 3 http://127.0.0.1:8000/api/robot/etat >/dev/null
cle="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
printf 'Page opérateur : http://127.0.0.1:18083/#navigation=%s\n' "$cle"
printf 'Garde ce terminal ouvert pendant la navigation.\n'
{ printf '%s\n' "$cle"; while sleep 5; do printf '\n'; done; } \
  | bash "$dossier/connecter-robot.sh" -T -o BatchMode=yes \
    -o ExitOnForwardFailure=yes -o ServerAliveInterval=5 -o ServerAliveCountMax=3 \
    -L "127.0.0.1:18083:$G1_HOST:18082" -R '127.0.0.1:18084:127.0.0.1:8000' \
    'set -e
     umask 077
     cd /home/unitree/Projets/esme-g1/dialogue
     fichier=$(mktemp .navigation-operateur.XXXXXX)
     trap '\''unlink "$fichier"'\'' EXIT
     head -n 1 > "$fichier"
     mv "$fichier" navigation-operateur.token
     trap '\''unlink navigation-operateur.token'\'' EXIT
     cat >/dev/null'
