# Atlas Mobile — v0.6.0 (prototype Termux)

> Depuis la v0.48.0, « Mini-datacenter » (menu « Appareils connectés ») prête la puissance d'un téléphone Android à ton PC, sans suivre ce guide.
Le téléphone peut faire tourner lui-même un modèle GGUF, sans PC ni service IA cloud.
La branche Windows, le cluster NVIDIA et la formation neuronale PyTorch ne sont pas automatiquement disponibles sur Android.
Pas d'APK compilé dans cette version : le lanceur Termux est fourni mais n'a pas été testé sur un appareil Android réel. Android 7+ est la cible Termux actuelle (selon appareil/architecture), de préférence système encore maintenu et ARM64. Impossible de promettre toutes les versions : Android 5/6 n'ont plus les mises à jour de paquets Termux.

## Installation expérimentale
1. Installe Termux depuis sa [source officielle](https://github.com/termux/termux-app#installation).
2. Dans Termux : `pkg update`, puis `pkg install python llama-cpp`. Si le paquet n'existe pas pour ton ABI ou ta version, consulte la [documentation Android de llama.cpp](https://github.com/ggml-org/llama.cpp/blob/master/docs/android.md). N'installe pas d'APK modifiés inconnus.
3. Copie ce dossier Atlas dans le HOME privé Termux (pas directement dans le stockage partagé). Pour importer un GGUF depuis Téléchargements, utilise `termux-setup-storage` et copie le fichier dans HOME avec les permissions appropriées.
4. Télécharge puis copie un modèle GGUF quantifié provenant d'une source de confiance ; par exemple Qwen3 0.6B Q4_K_M (environ 0,5 Go ; [fichiers candidats](https://huggingface.co/tensorblock/Qwen_Qwen3-0.6B-GGUF/tree/main)). Vérifie le SHA-256 publié pour le fichier, conserve la licence. Pas de téléchargement automatique Android dans cette version.
5. Dans le dossier Atlas, `bash ATLAS_ANDROID.sh`. Renseigne le chemin du GGUF. Le lanceur estime la RAM libre, limite le moteur à 1–4 threads CPU, contexte 1024 ou 2048, et ouvre Atlas sur http://127.0.0.1:8765/.
6. Arrête avec Ctrl+C dans Termux. Android peut suspendre/arrêter Termux en arrière-plan. Ne force pas la batterie ni le refroidissement.

Les poids sont sur le téléphone. Mémoire SQLite et interface locales. La recherche web est facultative ; l'option Internet désactivé maintient les requêtes locales, certains modules facultatifs (ddgs, pypdf) peuvent nécessiter une installation compatible. Le petit modèle est nettement moins capable que le 30B. La consommation réelle dépend de l'appareil : mesure la puissance, la température et les tokens/s. Le CPU peut consommer davantage par token qu'un accélérateur spécialisé.
Ne lance pas l'entraînement massif ni des conteneurs Docker sur le téléphone. GPU/NPU Android, APK natif et mise à jour automatique restent des développements futurs. Le mode de contribution CPU/RAM à un même modèle GGUF est un prototype distinct : GUIDE_CERVEAU_PARTAGE.md.
Ancien Android : un navigateur et un tunnel authentifié vers le PC sont une option de client, pas un calcul sur le téléphone ; le PC doit rester allumé. Ne publie pas l'interface ni Ollama sur Internet. Par exemple, avec SSH sécurisé sur le PC et un client SSH compatible Android, redirige uniquement le port d'interface local : `ssh -L 8765:127.0.0.1:8765 utilisateur@IP_PC` ; démarre Atlas sur le PC avec `python lancer.py --port 8765`. Ouvre 127.0.0.1:8765 sur le téléphone. Un client strictement local ne doit jamais transférer de secrets à une machine non fiable.
