#!/usr/bin/env bash
# Console autonome, à lancer sur le robot avec ou sans session SSH.
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
model_pid=''
cleanup() {
  if [[ -n "$model_pid" ]]; then
    kill "$model_pid" 2>/dev/null || true
    wait "$model_pid" 2>/dev/null || true
  fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP
if [[ ! -f "$root/client/chat.py" || ! -x "$root/build/bin/llama-server" ]]; then
  echo 'Dialogue local incomplet : exécuter le déploiement depuis le PC.' >&2
  exit 1
fi
if [[ -f "$HOME/.config/systemd/user/remi-qwen.service" ]]; then
  systemctl --user start remi-qwen.service
elif ! python3 - <<'PY'
import socket
with socket.socket() as s:
    s.settimeout(1)
    raise SystemExit(0 if s.connect_ex(('127.0.0.1',18080))==0 else 1)
PY
then
  echo 'Démarrage de Qwen sur la Jetson…'
  bash "$root/scripts/servir-jetson.sh" >> "$root/journaux/console-serveur.log" 2>&1 &
  model_pid=$!
fi
python3 - <<'PY'
import json,time,urllib.request
for attempt in range(90):
    try:
        with urllib.request.urlopen('http://127.0.0.1:18080/health',timeout=2) as response:
            if json.load(response).get('status')=='ok':
                break
    except (OSError,ValueError):
        pass
    if attempt==0 or attempt%15==0:
        print('Attente du modèle local…',flush=True)
    time.sleep(1)
else:
    raise SystemExit('Qwen ne répond pas. Voir dialogue/journaux/console-serveur.log.')
PY
selected="$(cat "$root/modele-actif.txt" 2>/dev/null || echo 2b)"
python3 "$root/client/chat.py" --local-robot --api llamacpp --model "qwen3.5:$selected" \
  --url http://127.0.0.1:18080 --voix "$@"
