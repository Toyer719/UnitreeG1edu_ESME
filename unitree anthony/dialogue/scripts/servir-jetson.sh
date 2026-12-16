#!/usr/bin/env bash
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
selected="$(cat "$root/modele-actif.txt" 2>/dev/null || echo 2b)"
case "$selected" in
  2b) weights=qwen3.5-2b-q8_0.gguf; alias=qwen3.5:2b;;
  4b) weights=qwen3.5-4b-q4_k_m.gguf; alias=qwen3.5:4b;;
  *) echo 'Modèle sélectionné inconnu.' >&2; exit 1;;
esac
exec > >(tee -a "$root/journaux/serveur.log") 2>&1
exec "$root/build/bin/llama-server" \
  --model "$root/modeles/$weights" \
  --alias "$alias" \
  --host 127.0.0.1 --port 18080 \
  --ctx-size 4096 --parallel 1 --threads 4 \
  --n-gpu-layers 99 \
  --chat-template-kwargs '{"enable_thinking":false}'
