#!/usr/bin/env bash
# La page reste disponible pendant le changement du moteur Qwen séparé.
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
host="$(ip -4 -o address show wlan0 | awk '{split($4,a,"/"); print a[1]; exit}')"
[[ -n "$host" ]] || { echo 'Wi-Fi sans adresse IPv4.' >&2; exit 1; }
exec python3 "$root/client/web.py" --host "$host" "$@"
