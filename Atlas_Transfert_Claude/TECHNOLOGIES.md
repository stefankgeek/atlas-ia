# Veille technique GitHub — Atlas-MoE v0.5 (20 décembre 2026)

Recherche ciblée sur les projets de référence ; aucun inventaire exhaustif et
permanent de tous les dépôts d'IA GitHub n'est possible. Un dépôt GitHub n'est
pas automatiquement un modèle complet ni une source fiable de poids. Les versions
et conditions de licences sont à vérifier pour chaque modèle/moteur choisi.

## Modèles et architectures

| Projet | Intérêt | État dans Atlas v0.5 |
|---|---|---|
| Qwen3 — https://github.com/QwenLM/Qwen3 | Dense et MoE, 1.7B à 235B-A22B | Catalogue natif, 235B ajouté expérimental |
| Qwen3-Coder — https://github.com/QwenLM/Qwen3-Coder | Famille dédiée code, jusqu'au modèle 480B-A35B documenté | Moteur externe compatible, non validé nativement |
| DeepSeek-V3 — https://github.com/deepseek-ai/DeepSeek-V3 | 671B totaux, environ 37B actifs, MLA/MoE | Architecture différente, externe uniquement |
| DeepSeek-R1 — https://github.com/deepseek-ai/DeepSeek-R1 | Modèle de raisonnement, variantes/distillations | Selon moteur externe ou Ollama |
| gpt-oss — https://github.com/openai/gpt-oss | Modèles open-weight 20B et 120B | Selon moteur externe compatible |
| Mistral/Mixtral — https://github.com/mistralai/mistral-inference | Familles dense/MoE, spécialisation | Moteur externe/Ollama ; dépôt historique archivé |
| Meta Llama — https://github.com/meta-llama | Familles de modèles texte et autres | Selon licences/compatibilité du moteur externe |

Les nombres indiquent des **paramètres** (poids), pas des neurones biologiques,
et aucun mélange arithmétique arbitraire de paramètres ne fusionne les intelligences.
MoE active certains experts par token ; tous les paramètres doivent être accessibles.
Le modèle 235B de la famille Qwen3 est compatible au niveau de son architecture
déclarée, mais pas validé sur une machine réelle.
Source config : https://huggingface.co/Qwen/Qwen3-235B-A22B/raw/main/config.json .
Les modèles de 480B ou 671B demandent plusieurs centaines de Gio de mémoire/stockage
même avec quantification, des kernels adaptés et des réseaux performants.

## Moteurs et méthodes

| Projet/méthode | Bénéfice | Décision Atlas |
|---|---|---|
| https://github.com/ggml-org/llama.cpp | GGUF quantifié, CPU/GPU, offload, serveurs locaux | Connecteur local HTTP. RPC natif non activé : le projet avertit de son caractère expérimental et insecure. |
| https://github.com/exo-explore/exo | Adaptation à la topologie, répartition de mémoire et des appareils | Inspiration pour le planificateur et les changements de nœuds ; pas dépendance exo |
| https://github.com/vllm-project/vllm | Tensor/pipeline/expert/data parallel, débit de service et caches | Connecteur local externe ; pas intégration directe des kernels |
| https://github.com/sgl-project/sglang | Optimisations d'inférence et expert parallel, all-to-all | Connecteur local, démonstrateur d'experts entiers via TLS dans Atlas |
| https://github.com/huggingface/transformers | Architectures et poids de modèles | Dépendance native, version fixée |
| https://github.com/huggingface/accelerate | Initialisation sans allocation, dispatch/offload | Dépendance native ; Atlas charge explicitement les couches |
| https://github.com/huggingface/peft | Adaptations LoRA/QLoRA | Branche locale v0.3 ; LoRA distribuée Atlas séparée |
| https://github.com/deepspeedai/DeepSpeed | ZeRO, sharding, CPU/NVMe offload pour apprentissage | Priorité d'un futur backend Linux/CUDA ; non installé |
| PyTorch autograd / pipeline | Propagation des activations et gradients, micro-batches | Calcul de couches réel dans Atlas ; recouvrement de demandes d'inférence, pas entraînement optimisé micro-batch |
| SQLite FTS5 + mémoire documentaire | Connaissances externes, citations, recherche locale | Index local, archives HDD/NAS et snapshots cohérents |

Références : 
- https://github.com/ggml-org/llama.cpp/blob/master/tools/rpc/README.md
- https://github.com/vllm-project/vllm/blob/main/docs/configuration/optimization.md
- https://github.com/huggingface/peft/blob/main/docs/source/accelerate/deepspeed.md
- https://huggingface.co/docs/accelerate/package_reference/big_modeling
- https://sqlite.org/wal.html

## Priorités suivantes (non livrées comme opérationnelles)
1. Mesures réelles sur le parc de l'utilisateur : RAM/VRAM, GPU, disques, débit réseau,
   temps de chargement et tokens/s sur 2+ PC ; comparer modèles sur mêmes tests.
2. KV cache distribué, protocole binaire compact, ordonnancement par débit et latence,
   batch/micro-batches d'entraînement, checkpoint d'optimiseur, reprise sur panne.
3. Kernels INT4/GGUF optimisés et QLoRA partitionnée, support AMD/Intel,
   intégration maîtrisée DeepSpeed/FSDP et vLLM/SGLang selon le matériel.
4. Index vectoriel local extensible et stockage documentaire externe sans duplication
   locale complète, tests de charge, replication et NAS snapshots.
5. Des tests scientifiques de précision, raisonnement, code et régression ; aucun
   score d'intelligence générale ne peut être déduit du nombre de poids.

## Mise à jour v0.6
- Catalogue local : Qwen3, Qwen3-Coder et GPT-OSS ajoutés aux poids sélectionnables Ollama. Référence https://ollama.com/library .
- Multi-GPU dans un PC : superviseur Atlas de processus TLS et intégration de llama-server GGUF local via son API compatible OpenAI. Référence https://github.com/ggml-org/llama.cpp .
- Android : Termux / llama.cpp (https://github.com/ggml-org/llama.cpp/blob/master/docs/android.md ; https://github.com/termux/termux-app#installation ). Lanceur CPU éco, pas d'APK ni de GPU/NPU Android validés.
- TensorRT-LLM (https://github.com/NVIDIA/TensorRT-LLM), DeepSpeed (https://github.com/deepspeedai/DeepSpeed) et Axolotl (https://github.com/axolotl-ai-cloud/axolotl) sont à étudier comme backends optimisés Linux/CUDA pour parallélisme expert, offload, entraînement FSDP/QLoRA ; pas intégrés automatiquement.
- Atlas-Natif : poids aléatoires et tokenizer sur corpus privé, DDP d'un hôte expérimental, distinct de la LoRA inter-PC.
