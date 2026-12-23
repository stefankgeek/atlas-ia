# Transfert de projet — Atlas-MoE Ultimate
**Version de référence : 0.6.0 — 20 décembre 2026**

## 1. Vision du propriétaire

L'utilisateur veut une IA personnelle à 100 % locale pour l'inférence, polyvalente, capable de coder dans tous les domaines et de nombreux langages, de créer des projets, de les tester, les corriger et de progresser. Il accepte qu'un modèle puisse être téléchargé une première fois localement ; Atlas doit détecter les ressources, recommander les bons modèles et les installer sans intervention technique inutile après autorisation. Il ne veut pas dépendre de ChatGPT, Claude ou d'une autre API IA durant le fonctionnement de son IA.

Il a insisté sur :
- L'accès Internet pour rechercher documentation/connaissances, avec apprentissage documentaire autonome en arrière-plan.
- La possibilité de s'améliorer, d'apprendre de corrections, de tester des versions et de revenir en arrière.
- Une IA généraliste extrêmement polyvalente et un assistant développeur autonome.
- La détection automatique et le choix manuel des budgets CPU, GPU, RAM, VRAM, HDD, SSD et stockage NAS.
- Un serveur NAS Synology dédié comme bibliothèque de modèles, connaissances, corpus et sauvegardes, avec choix entre disque local et NAS. Ne pas assimiler le NAS à de la RAM vive.
- Un réseau local et/ou VPN privé d'appareils authentifiés pouvant contribuer aux ressources d'un **même** modèle neuronal, et non exclusivement héberger leurs propres assistants indépendants.
- La possibilité de construire plus tard des rigs GPU comme pour le calcul de cryptomonnaie, mais dédiés à l'IA. Aucun rig pour l'instant.
- La possibilité de réutiliser téléphones et tablettes Android, y compris anciens autant que possible, pour additionner leur RAM et leur puissance de calcul. Android universel est une ambition et non une promesse techniquement établie.
- La priorité donnée à la **capacité neuronale** (faire tenir des modèles de très grande taille, éventuellement MoE), avant la vitesse. L'utilisateur comprend que des appareils distribués peuvent ralentir une réponse, et souhaite quand même cumuler la capacité.
- Tous les appareils compatibles et autorisés devraient pouvoir contribuer ; cela inclut potentiellement PC, mini-PC et cartes ARM, mais pas les équipements fermés ou dépourvus de runtime compatible. L'utilisateur n'a donné ni inventaire matériel ni configuration exacte.
- Utiliser les travaux open source GitHub pertinents et les architectures performantes, vérifier les licences et la faisabilité. Il ne s'agit pas de télécharger/exécuter automatiquement du code arbitraire ni de prétendre avoir étudié tous les dépôts existants.

Le but n'est pas de faire croire qu'Atlas connaît tout ou n'a aucune limite. Expliquer concrètement les limites de RAM, calcul, latence, qualité du modèle, compatibilité, données, licences et évaluation. L'augmentation de la RAM permet de charger davantage de poids, elle ne crée pas de nouveaux neurones à elle seule. Une architecture MoE compte des paramètres totaux et sélectionne certains experts pour chaque token ; tous les poids à utiliser doivent rester accessibles. Un nouveau modèle exige entraînement, acquisition licite des données et évaluation.

## 2. Situation actuelle du projet

Le code complet de v0.6.0 est fourni sans modification dans ce paquet. Toutes les versions v0.1 à v0.5 sont sauvegardées dans `historique_versions/`. L'archive v0.6.0 d'origine a été intégralement vérifiée et décompressée à la racine. Il n'y a pas d'API cloud obligatoire, pas de poids de modèles dans l'archive, pas d'APK Android compilé, pas de bases personnelles, clés de sécurité, mots de passe ni corpus utilisateur inclus.

Chronologie :
| Version | Orientation |
|---|---|
| 0.1.0 | Assistant local, chat français et mémoire |
| 0.2.0 | Studio code, sandbox de tests, veille documentaire, premiers experts réseau et profilage |
| 0.3.0 | Alias Atlas Qwen3, vraie variante MoE lorsque le modèle le permet, LoRA/QLoRA locale expérimentale, évaluation/versionnement |
| 0.4.0 | Pipeline neuronal Qwen3 entre PC : couches réelles, TLS, activations et gradients LoRA |
| 0.5.0 | Plan adaptatif du cluster, budgets de ressources, expérimentation INT4/disque, experts distants, NAS et scheduler LoRA |
| 0.6.0 | Catalogue modèles, gestion rig multi-GPU, GGUF, poids natifs depuis corpus, Android Termux, expérimentation partage GGUF via SSH |

Les sections historiques du README et des anciens guides utilisent parfois le présent pour décrire une ancienne version. Lire d'abord README (section v0.6), GUIDE_V06.md, GUIDE_CERVEAU_PARTAGE.md et VALIDATION.txt pour l'état réel.

## 3. Architecture existante et chemins

Atlas est une application Python avec interface web HTML/CSS/JavaScript locale, non une nouvelle intelligence déjà pré-entraînée. Le serveur écoute en boucle locale, utilise un token de session et contrôle l'origine. Un autre moteur IA local peut être choisi, aucune API commerciale obligatoire.

| Sous-système | Fichiers principaux | État |
|---|---|---|
| Interface et API | lancer.py, atlas/server.py, atlas/static/index.html, app.js, style.css | Code fourni, tests HTTP loopback ; rendu navigateur à valider |
| Modèles locaux | atlas/ollama.py, brain.py, brain_config.py, resources.py, model_catalog.py | Catalogue, sélection selon budget, téléchargement autorisé, aliases Qwen3 ; vrais modèles non téléchargés/testés ici |
| Mémoire / Internet | atlas/assistant.py, memory.py, web.py, learner.py | SQLite, recherche documentaire, veille opt-in, sources, filtrage domaines/IP ; tests/mocks |
| Code autonome | atlas/studio.py, sandbox.py | Génération de tests et code, correction jusqu'aux essais max, export ; Docker isolé, 9 runtimes prédéfinis ; vrais conteneurs non validés ici |
| Adaptation neuronale | atlas/evolution.py, experience.py, neural_runtime.py | Corrections validées, évaluation, versionnement, LoRA/QLoRA optionnelle ; modèles réels non validés |
| Experts indépendants | atlas/cluster.py, worker.py | Pool de réponses, HTTPS et empreinte de certificat épinglée ; distinct de la répartition neuronale |
| Partition d'un même Qwen3 | atlas/pipeline.py, pipeline_plan.py, pipeline_stage.py, pipeline_bridge.py | Experimental : sharding couches réelles sur PC CPU/GPU, activation/gradient LoRA, TLS ; entraînement miniatures non exécuté dans le conteneur |
| Cluster adaptatif | atlas/managed.py, limits.py, int4.py, expert_stage.py | Adaptation entre requêtes, plan mémoire, LoRA programmée, offload, experts entiers ; pas de migration à chaud, entraînement expert déporté non pris en charge |
| Rig | atlas/rig.py, ATLAS_RIG.bat | Processus par GPU, partage RAM/threads, télémétrie NVIDIA, identité, TLS ; pas de validation physique |
| Stockage | atlas/vault.py | Archive/snapshot externe, stockage local/NAS monté, déduplication et restauration ; tests sur disque local simulant NAS |
| GGUF | atlas/gguf.py, local_backend.py, ATLAS_GGUF_LOCAL.bat | Serveur llama.cpp loopback, modèle externe local, choix GPU/split ; non validé sur vrai serveur |
| Android autonome (secondaire) | atlas/mobile.py, ATLAS_ANDROID.sh | Lanceur Termux + GGUF, CPU 1–4 threads, contexte court, appareil autonome ; non testé sur Android |
| Android et GGUF partagé (prioritaire) | atlas/rpc_worker.py, ATLAS_ANDROID_NOEUD.sh, ATLAS_GGUF_PARTAGE.bat | Prototype RPC via SSH inverse, vrai déport de modèle prévu par llama.cpp ; commandes validées, pas de connexion physique ni test GGML réel |
| Entraînement natif | atlas/native.py, ENTRAINER_ATLAS_NATIF.bat | Petit Transformer Qwen3 et tokenizer formés depuis corpus local, poids initialisés aléatoires ; DDP Linux mono-hôte expérimental, non testé avec Torch |

Voir `TECHNOLOGIES.md` pour les projets open source et liens techniques déjà examinés (llama.cpp, Ollama, Qwen3, vLLM, exo, SGLang, TensorRT-LLM, DeepSpeed, Accelerate, PEFT, Axolotl, PyTorch). Ils ne sont pas tous intégrés. Sources et versions doivent être revalidées lors d'une nouvelle intégration.

## 4. Utiliser et tester la v0.6.0

Sur Windows : Python 3.10+ (3.12 conseillé), Ollama installé, extraire le code dans un nouveau dossier, double-cliquer INSTALLER.bat puis DEMARRER.bat. Dans Catalogue IA locales, choisir le modèle conseillé et autoriser son téléchargement. Commencer petit. Choix indicatifs : Qwen3 0.6B/1.7B (petits appareils), 4B/8B/14B (PC modeste), Qwen3 30B MoE (plus de RAM/VRAM), Qwen3-Coder 30B ou Qwen2.5-Coder 7B pour code ; GPT-OSS 20B/120B ou Qwen3 235B si matériel très puissant. Ne pas sélectionner ces grands modèles sans inventaire.

Utiliser INSTALLER_NEURONAL.bat uniquement pour la branche LoRA locale, INSTALLER_DISTRIBUE.bat pour le pipeline. Les dépendances sont distinctes : requirements.txt, requirements-neural.txt et requirements-pipeline.txt. PyTorch installé à part avec l'index officiel adapté au matériel, pas dans la branche légère.

Test général : `python -m unittest discover -s tests -v`.
Test neuronal optionnel après installation : `python -m unittest discover -s tests -p test_pipeline_neural.py -v`.
Syntaxe Python : `python -m compileall -q atlas`.
Syntaxe JS : `node --check atlas/static/app.js`.
Syntaxe shell : `bash -n ATLAS_ANDROID.sh ATLAS_ANDROID_NOEUD.sh`.

Rapport de livraison v0.6.0 : **85 tests recensés, 80 réussis, 5 ignorés** faute de dépendances neuronales dans l'environnement de développement. Ils couvrent notamment validation HTTP/TLS loopback, planification, simulations, archivage sur un répertoire local, sélection des modèles, validation des paramètres RPC et commandes SSH. Les tests de miniatures neuronaux, les vrais modèles Ollama/llama.cpp, les GPU, les Android, les rigs, le réseau physique, le NAS Synology et les scripts Windows n'ont pas été exécutés/validés ici. Voir VALIDATION.txt.

Données utilisateur : le profil Windows par défaut contient `%LOCALAPPDATA%\Atlas IA Local\` (SQLite conversations/notes, configuration, projets, checkpoints selon configuration). Les poids Ollama sont séparés. Les secrets/certificats appartiennent aux appareils inscrits. Ne pas les exporter automatiquement dans les archives source. Avant migration, arrêter Atlas et sauvegarder le dossier de données ; ne pas ouvrir simultanément deux instances qui se disputent le port dédié Ollama 11435.

## 5. Priorité : un seul cerveau sur réseau hétérogène

Architecture cible (direction à développer, non présentée comme déjà opérationnelle) :

```mermaid
flowchart TD
    UI[Interface Atlas - locale] --> C[Coordinateur Atlas]
    C --> R[Registre authentifié / inventaire / heartbeats]
    C --> P[Planificateur capacité et topologie]
    P --> M[Runtime du modèle neuronal partagé]
    M --> PC[PC Windows/Linux CPU/GPU]
    M --> RIG[Rigs multi GPU]
    M --> A[Android CPU/RAM]
    M --> ARM[Mini PC ARM et SBC compatibles]
    C --> N[NAS / checkpoints / bibliothèque]
    C --> L[Apprentissage validé et évaluation]
    L --> N
```

Les appareils ne sont pas supposés avoir la même architecture. Décrire précisément les capacités sur chaque nœud : OS/version/ABI, CPU et threads, RAM totale/libre/budget, GPU/VRAM (par périphérique), backend/precision supportés, espace disque, débit/latence, état de charge, température si accessible et état d'alimentation. Ne jamais double-compter la RAM hôte entre processus GPU. Un nœud ne partage pas automatiquement tout ce dont il dispose ; il doit être inscrit et choisir ses limites.

Séparer :
- **plan de placement du modèle** : taille réelle des couches/tensors + cache KV + paramètres/experts + mémoire runtime et marge, contraintes moteur, ressources locales et distantes distinctes ;
- **plan de tâches auxiliaires** : déduplication, indexation, préparation corpus, compression, tests, tâches indépendantes ; elles utilisent utilement un vieux appareil mais ne sont pas une contribution directe aux poids ;
- **entraînement** : gradient, état optimiseur, validation, checkpoint, consommation, reprise ; le besoin mémoire est différent de l'inférence et Android peut ne pas être adapté.

Les deux mécanismes existants doivent rester distingués : pipeline Qwen3 sécurisé propre à Atlas et GGUF RPC expérimental. Ne pas affirmer que le premier fonctionne déjà sur Android. Ne pas remplacer un vrai sharding par un simple réseau de chatbots. Ne pas tenter de concaténer les poids de modèles incompatibles.

### Sécurité et téléphones

Le protocole RPC expérimental de llama.cpp n'est pas sûr en lui-même. Les lanceurs actuels n'acceptent que des ports loopback au coordinateur, et le worker propose un tunnel SSH inverse avec clé et empreinte vérifiées ; aucun port RPC brut publié. Même ainsi, rester dans un environnement isolé avec appareils de confiance, données non sensibles. Ne pas dire que SSH supprime les failles de RPC. La solution à long terme souhaitée est un runtime distribué authentifié, validé, et moins fragile. Évaluer les solutions existantes et les compatibilités réelles.

Le système Android peut tuer les processus en arrière-plan, les anciennes versions et CPU 32 bits limitent les binaires disponibles, la RAM et la dissipation limitent le calcul. Version 0.6 : pas d'APK, pas de NPU universel, pas de GPU Android validé, pas de migration automatique GGUF en cas de perte d'un téléphone. Commencer Android Termux compatible, CPU, puis application APK avec ABI et niveau API documentés. Les téléphones ne doivent pas être surchauffés ni forcés à rester actifs en contournant les protections système. Le meilleur indicateur d'efficacité est le travail utile par énergie réellement mesurée, pas le seul nombre de nœuds.

## 6. Feuille de route recommandée

### v0.7 — gestionnaire universel (priorité)
1. Audit et inventaire : reproduire tests, valider dépendances, clarifier docs historiques vs état actuel.
2. Schéma commun versionné des nœuds et de leurs capacités (identité persistante, backend, ressources, budgets, heartbeat, version protocole, confiance, disponibilité).
3. Contrôle depuis l'interface : inscrire/révoquer, tester connexion, afficher les capacités totales/brutes et budgets utiles par nœud ; permettre RAM/CPU/GPU/VRAM/stockage configurables ; historique des événements sans secrets.
4. Adapters de backends : pool tâches, pipeline TLS, GGUF expérimental ; distinguer capacités et mode effectivement actif. Auto-sélection uniquement de chemins compatibles et contrôlés.
5. Ordonnanceur fiable : nœud indisponible = retrait, replanification aux frontières de requête, reprise explicite, statuts clairs. Ne pas prétendre "à chaud" sans test.
6. Tests reproductibles : 2 nœuds loopback avec budgets différents, identités incompatibles, perte/reconnexion, refus des connexions non autorisées, placement/surcharge, ressources insuffisantes, vérification d'une même inférence de référence.

### v0.8 — nœuds Android et ARM réels
- Sélectionner une technologie maintenue, CPU/GGUF ou backend natif, ABI Android réelles et niveau API ; tester un vrai appareil. Créer une application APK locale si faisable, avec QR/identifiant de liaison et paramètres énergie/température.
- Participation au **même modèle** démontrée par poids effectivement hébergés et calcul exécuté sur le téléphone. Éviter les pseudo-démonstrations par API distincte.
- Mesurer RAM/processus, débit, joules/tokens, délai, températures, arrêt du nœud. Connexion privée uniquement, mode local si hors réseau.
- Consigner compatibilité réellement testée, appareil/version et limites. Pas de garantie « tous Android » sans preuves.

### v0.9 — stockage, connaissances et apprentissage distribué
- Dossiers configurables SSD/HDD/NAS, chemins réels et intégrité des modèles/corpus/checkpoints, synchronisation/versionnement, cache local, backup/restore testés sur Synology.
- RAG documentaire amélioré, provenance des données, déduplication, scheduler à budget, protections contre contenus web non fiables ; apprentissage des poids distinct, validation/rollback.
- LoRA distribuée sur PC GPU avec mêmes poids et tokenizer, comparaison à une référence, reprise après interruption, mesure de mémoire.
- Étudier stratégies d'entraînement distribué adaptées (FSDP/ZeRO, tensor/pipeline/expert parallel) avec systèmes existants au lieu de réécrire imprudemment tous les kernels.

### Suites
Studio multi-langages extensible (compilation/test réels, gestion de dépôts, environnements isolés, rapports). Multimodalité et voix éventuelles. Meilleurs backends spécialisés et benchmarks. Vraie progression de l'intelligence mesurée avec tests séparés, un modèle plus grand uniquement si bénéfices et ressources vérifiés. Ne pas présenter toutes les options comme indispensables.

## 7. Critères d'acceptation pour la reprise

- Le démarrage sur un seul PC reste simple et sans rig/NAS obligatoire.
- Les fonctionnalités déjà implémentées restent utilisables. Nouveaux tests automatisés, aucun test déclaré réussi s'il ne l'a pas réellement été.
- Le partage d'un modèle est prouvé par un calcul de référence et des logs d'affectation/activation, pas seulement une somme de RAM dans l'interface.
- Les budgets mémoire affichés et ceux réellement alloués sont distincts. Aucune promesse de vitesse, compatibilité, consommation ou intelligence non mesurée.
- Nœuds inscrits volontairement, réseau privé/VPN de confiance, authentification, révocation, secrets non divulgués, arrêt possible.
- Tout téléchargement de modèles important est transparent et autorisé. L'inférence reste locale.
- Livrer à chaque étape un ZIP source installable, guide en français, scripts Windows/Linux/Android selon le support réellement validé, tests, changelog, limites et chemin de migration.

Demande de départ à Claude :
« Lis CLAUDE.md et ce dossier de transfert. Reprends le code Atlas-MoE Ultimate v0.6.0 et fais un audit technique suivi du développement de v0.7.0. La priorité est le gestionnaire universel de ressources permettant à tous mes appareils compatibles et autorisés d'héberger une partie d'un même cerveau neuronal local. Ne remplace pas le projet par une présentation ni par un réseau de chatbots indépendants. Démarre sur un PC, puis rends le cluster extensible. Exécute les tests disponibles, corrige les problèmes constatés, livre le code et documente les limitations restantes. »
