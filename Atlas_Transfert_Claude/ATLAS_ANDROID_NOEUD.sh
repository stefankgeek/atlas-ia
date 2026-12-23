#!/data/data/com.termux/files/usr/bin/bash
# Production expérimentale : nœud CPU/RAM participant à UN modèle partagé.
set -euo pipefail
cd "$(dirname "$0")"
python -m atlas.rpc_worker "$@"
