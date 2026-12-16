#!/usr/bin/env bash
set -euo pipefail
root="${REMI_SSH_DIR:-$HOME/Projets/Remi/.ssh-g1}"
exec ssh -i "$root/id_ed25519" \
  -o IdentitiesOnly=yes \
  -o HostKeyAlias=192.168.123.164 \
  -o UserKnownHostsFile="$root/known_hosts" \
  -o StrictHostKeyChecking=yes \
  -o UpdateHostKeys=no \
  -o ConnectTimeout=8 \
  "unitree@${G1_HOST:-192.168.123.164}" "$@"
