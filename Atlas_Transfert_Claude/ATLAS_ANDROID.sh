#!/data/data/com.termux/files/usr/bin/bash
# À lancer depuis Termux, projet extrait dans son HOME.
set -euo pipefail
cd "$(dirname "$0")"
if ! command -v python >/dev/null || ! command -v llama-server >/dev/null; then
  echo "Installe d'abord Python et llama.cpp dans Termux : pkg install python llama-cpp"
  echo "Si le paquet llama-cpp n'est pas compatible avec ton téléphone, vois GUIDE_ANDROID.md."
  exit 1
fi
echo "Atlas Mobile : choisis un petit fichier GGUF quantifié stocké sur ton téléphone."
echo "Conseillé pour débuter : Qwen3 0.6B Q4_K_M (~0,5 Go) ; 1.7B si RAM suffisante."
read -r -p "Chemin du fichier GGUF : " MODEL
python -m atlas.mobile --model "$MODEL"
