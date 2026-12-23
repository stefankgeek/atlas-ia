# Guide de démarrage Atlas-MoE Ultimate v0.6

## Un seul PC Windows suffit
1. Extrais l'archive dans un dossier de ton choix.
2. Installe Python et [Ollama Windows](https://ollama.com/download/windows) si absents. Lance INSTALLER.bat puis DEMARRER.bat.
3. Dans Catalogue IA locales, Atlas détecte CPU, RAM, GPU NVIDIA et espace disque. Clique sur Installer le généraliste conseillé (ou le codeur conseillé). Confirme la taille estimée. Le moteur télécharge les poids localement en arrière-plan, avec suivi. Le modèle devient sélectionnable dans le chat.
4. Si tu veux l'identité Atlas-MoE avec alias vérifié, utilise également la rubrique Atlas-MoE & évolution. Sinon, le modèle brut local est utilisable normalement.
5. Pour changer de modèle, sélectionne-en un dans le menu. Exécute le benchmark et observe les tokens/s. Le plus grand modèle n'est pas forcément le plus judicieux pour chaque tâche. La sélection est une heuristique de taille et de spécialisation, pas un classement universel des intelligences.

## Modèles locaux (Ollama)
- 0.6B (~0,523 Go) ou 1.7B (~1,4 Go) : économie/matériel faible.
- Qwen3 4B (2,5 Go), 8B (5,2 Go), 14B (9,3 Go) : polyvalence.
- Qwen3 30B (19 Go) : MoE, environ 3B paramètres actifs par token.
- Qwen3-Coder 30B (~19 Go) et Qwen2.5-Coder 7B (~4,7 Go) : programmation.
- GPT-OSS 20B (~14 Go) et 120B (~65 Go) : raisonnement.
- Qwen3 235B MoE (~142 Go) : matériel important.
Sources : https://ollama.com/library/qwen3/tags ; https://ollama.com/library/qwen3-coder/tags ; https://ollama.com/library/qwen2.5-coder/tags ; https://ollama.com/library/gpt-oss/tags .
Les tailles sont approximatives et désignent les fichiers de poids quantifiés ; RAM/VRAM, cache KV, runtime et espace disque supplémentaire sont nécessaires.
Ollama utilise plusieurs GPU dans un **même PC** quand nécessaire : https://docs.ollama.com/faq . Atlas estime cette possibilité mais n'attribue pas la VRAM de PC distants à Ollama. Aucune installation automatique de modèles cloud ou de code GitHub arbitraire.
Ollama utilise son dossier de modèles par défaut ou la variable d'environnement OLLAMA_MODELS. Les checkpoints de la branche distribuée sont dans le dossier configuré dans Cluster intelligent ; il peut se trouver sur SSD/HDD/NAS monté. Préfère un SSD local pour la vitesse. Les limites du rig ne sont pas un quota système appliqué à Ollama.
Pour installer plus léger que la recommandation, clique sur le modèle de ton choix.

## Quand tu auras des rigs (facultatif, expérimental)
- INSTALLER_DISTRIBUE.bat sur le coordinateur et chaque PC participant. Ne l'installe pas sur Android.
- Dans Catalogue IA locales, prépare le checkpoint complet choisi. Budget disque différent du GGUF (par exemple 95 Gio conseillés pour Qwen3-30B, 650 Gio pour 235B). Choisis le même checkpoint, même révision, mêmes poids sur tous les PC. Pour changer l'emplacement, renseigne le dossier absolu dans Cluster intelligent.
- Un rig à quatre GPU de 24 Go a 96 Go de VRAM **brute**, pas 96 Go uniformément utilisables. Il faut prendre en compte marges, tailles de couches, RAM hôte, bus PCIe/réseau. Un CPU partagé n'est compté qu'une fois pour la RAM et les threads.
- Dans Rig GPU, enregistre les GPU, la RAM totale dédiée, la VRAM par GPU, les threads, l'IPv4 privée et le checkpoint. ATLAS_RIG.bat option 2 inventaire, 3 plan, 4 lance le superviseur ; il démarre un processus TLS par GPU (CPU optionnel) et publie température, consommation et VRAM si nvidia-smi est disponible.
- Pour chaque PC distant, importe sur le coordinateur le manifeste privé produit par le rig (ATLAS_RIG.bat option 5). Vérifie les empreintes directement et protège les secrets du manifeste. Pas d'IP publique : LAN privé/VPN de confiance uniquement. Les ports doivent être autorisés sur les pare-feu privés délibérément. Le port est base + indice CUDA, CPU base + 64. 16 ressources par rig, 32 nœuds maximum par coordinateur.
- ATLAS_CLUSTER_AUTO.bat sur le coordinateur : sélectionne le checkpoint et la précision. Il répartit les couches en vérifiant les tailles réelles et la connectivité. En cas de changement, le routage est recalculé **entre** les requêtes. Les experts déportés, INT4 et offload disque sont expérimentaux. LoRA distribuée sur couches résidentes seulement. Les budgets sont heuristiques, pas des limites électriques ni des quotas absolus.
- Sur un seul PC, un GGUF via llama.cpp peut aussi répartir les poids sur GPU : installe un llama-server officiel local et utilise ATLAS_GGUF_LOCAL.bat. Précisions et flags selon version de llama.cpp.

## Atlas-Natif : apprendre sans poids téléchargés
ENTRAINER_ATLAS_NATIF.bat entraîne un petit Transformer Qwen3 initialisé aléatoirement avec tokenizer construit sur ton corpus UTF-8 TXT/JSONL. Aucun accès aux poids pré-entraînés, aucune IA professorale distante. C'est un prototype de recherche et **pas** un assistant performant ; construire une intelligence compétente de zéro exige énormément de données, calcul et évaluations. Il sauvegarde une base native autonome localement et distingue entraînement et validation. Reprise dans une nouvelle destination via --resume. Rigs Linux CUDA d'un seul hôte : DDP local avec torchrun ; pas de pré-entraînement intégral inter-PC dans cette version. Le moteur pipeline expérimental peut lire les poids natifs préparés. Le script batch utilise le dossier neuronal local par défaut ; CLI --output pour choisir un autre volume.

## Téléphones et tablettes
Lire GUIDE_ANDROID.md. Le téléphone peut exécuter un petit modèle local via Termux/llama.cpp (profil éco), pas besoin de maintenir le PC allumé. Compatibilité réelle selon version Android, ABI et RAM. Aucun APK natif disponible pour le moment. Le prototype GGUF partagé avec les téléphones via RPC et tunnels SSH est décrit dans GUIDE_CERVEAU_PARTAGE.md. Pas de participation Android au pipeline LoRA Atlas ni de validation sur un téléphone réel.
