#!/usr/bin/env bash
# À lancer sur le G1 depuis camera/scripts/, SDK isolé déjà installé pour l'audio.
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
sdk="$root/../audio/outils/unitree_sdk2"
mkdir -p "$root/build"
g++ -std=c++17 -O2 -I"$sdk/include" -I"$sdk/thirdparty/include" \
  -I"$sdk/thirdparty/include/ddscxx" "$root/sources/lire-videohub.cpp" \
  -L"$sdk/lib/aarch64" -L"$sdk/thirdparty/lib/aarch64" \
  -Wl,-rpath,"$sdk/thirdparty/lib/aarch64" \
  -lunitree_sdk2 -lddscxx -lddsc -lpthread -o "$root/build/lire-videohub"
