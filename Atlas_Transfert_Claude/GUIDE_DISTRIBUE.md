# Atlas-MoE v0.4 — un seul modèle, plusieurs ordinateurs (expérimental)

> Depuis la v0.48.0, « Mini-datacenter » (menu « Appareils connectés ») répartit une IA GGUF entre plusieurs appareils depuis l'interface. Ce guide décrit l'ancien moteur Safetensors, qui marche toujours.

## Ce que réalise le nouveau moteur

Un modèle transformer est composé d'un embedding initial, d'une succession de couches
et d'une normalisation/tête de sortie. Le coordinateur lit le checkpoint Safetensors
et mesure les tailles des vrais tenseurs. Il vérifie l'empreinte complète des poids
sur chaque PC et interroge la mémoire libre. Il calcule ensuite des plages de couches
contiguës qui respectent une réserve mémoire conservatrice. Chaque machine réserve
une plage et charge seulement les poids de cette plage dans sa RAM ou VRAM.

Exemple de principe pour le Qwen3-30B-A3B (48 couches, 128 experts par couche,
8 experts sélectionnés par token) :

    Tokens -> PC 1 [embedding + couches 0..15]
           -> PC 2 [couches 16..31]
           -> PC 3 [couches 32..47 + tête]
           -> prochain token -> nouvelle passe

Les plages réelles dépendent du matériel, et ce découpage illustratif peut ne pas tenir
en mémoire sur trois PC. Le coordinateur transmet les activations d'un stage au suivant
par HTTPS, puis les gradients dans le sens inverse pour l'entraînement. Les experts MoE
restent dans leurs couches d'origine ; il ne s'agit pas encore d'expert-parallelism.
Chaque token utilise le même modèle, et non plusieurs IA répondant séparément.
La v0.2/v0.3 conserve en parallèle son ancien réseau d'experts indépendants.

Les poids sont BF16 (2 octets/paramètre) ou FP32 (4), sans quantification distribuée.
Un 30B de l'ordre de 30,5 milliards de paramètres représente environ 61 Go décimaux
(57 Gio) de poids BF16, **plus les réserves de calcul**; le GGUF de 19 Go d'Ollama
est un autre format et n'est pas utilisé ici. A titre indicatif, quatre PC avec
24 Gio *réellement libres chacun* peuvent avoir un budget suffisant pour l'inférence
BF16 ; l'entraînement demande davantage, par exemple cinq PC de cette capacité selon
le profil. Ce ne sont pas des configurations testées ni des minima garantis.
Le budget est calculé à partir de la mémoire libre, pas des capacités commerciales des GPU.

Le pipeline v0.4 traite une séquence à la fois, sans recouvrement de micro-batches ni cache
KV. Il distribue réellement le travail et agrandit la mémoire accessible au modèle ;
la génération d'un seul token est encore séquentielle. La latence réseau et les CPU/GPU
lents peuvent rendre l'ensemble plus lent qu'un GPU unique. Le débit réel est mesuré
en tokens/s. Le contexte est limité à 1 024 tokens (entrée + sortie), avec jusqu'à
256 tokens générés dans le moteur, 128 depuis l'interface et 96 depuis la console.

## 1. Démarrage conseillé : deux PC et un petit modèle

1. Extrais le ZIP dans un **nouveau dossier** sur le coordinateur et chaque PC participant.
   Sauvegarde d'abord le dossier de données de la version précédente. N'efface pas Ollama
   ni la base de connaissances.
2. Sur Windows 10/11 x64, installe Python 3.12 64 bits. Sur chaque machine, y compris
   le coordinateur, lance `INSTALLER_DISTRIBUE.bat`. Choisis une roue CUDA adaptée au
   pilote NVIDIA (voir https://pytorch.org/get-started/locally/) ou CPU. L'environnement
   `.venv_pipeline` est indépendant de l'environnement Ollama et de la branche QLoRA v0.3.
   L'installation lance un test Qwen3 dense et un test Qwen3 MoE miniatures. En cas d'échec,
   **n'utilise pas le grand modèle**. Garde le journal et corrige l'installation.
3. Choisis d'abord **mini** (1.7B dense) pour valider la communication. Dans
   `ATLAS_DISTRIBUE.bat`, option 1, prépare le checkpoint HF complet. Pour le 30B
   ensuite, choisis **moe**. Le téléchargement est explicite et nécessite Internet ;
   aucune API IA cloud n'est appelée. Après téléchargement, fonctionne hors ligne/via LAN.
4. Copie le dossier complet
   `%LOCALAPPDATA%\Atlas IA Local\neuronal\bases\mini`
   (ou `moe`) sur les autres PC au même emplacement, notamment les métadonnées,
   l'index et tous les shards. Le coordinateur a besoin du checkpoint aussi pour calculer
   le plan exact et charger le tokenizer, mais ne charge pas automatiquement les poids
   en RAM. Tu peux reprendre les checkpoints préparés en v0.3. Les machines doivent
   avoir rigoureusement les mêmes fichiers de poids et config. Le calcul SHA-256 complet
   au démarrage peut prendre quelques minutes ; il lit les fichiers en flux continu.
   Chaque PC nécessite donc une copie **sur disque**, mais pas une copie en mémoire GPU
   ou RAM de tout le modèle. Vérifie la place disque (profil 95 Gio conseillé pour moe).
5. Sur chacun des PC de calcul, lance `NOEUD_MODELE.bat`, indique la même variante,
   son adresse IPv4 LAN/VPN (par ex. 192.168.1.x) et le périphérique `auto` (GPU NVIDIA
   CUDA avec le plus de VRAM libre, sinon CPU). Tu peux aussi forcer `cpu` ou `cuda:0`.
   Si le coordinateur participe aux calculs, lance également ce script dessus ;
   son adresse 127.0.0.1 est valable uniquement pour lui-même.
6. Sur le coordinateur, lance `ATLAS_DISTRIBUE.bat`, option 2, pour inscrire chaque
   nœud avec son URL, identifiant, secret et empreinte TLS affichés dans sa console.
   Compare l'empreinte par un canal de confiance. Inscris au moins deux nœuds.
   Les identifiants sont enregistrés dans le dossier utilisateur Atlas
   (`%LOCALAPPDATA%\Atlas IA Local\noeuds_modele.json`), jamais dans la base de chat
   ni dans le ZIP livré. Conserve ce fichier privé.
7. Option 3 : observe le **plan réel** (intervalles de couches, poids, budget, GPU/CPU).
   L'ordre d'inscription est l'ordre de calcul. Si aucun plan ne tient, change le nombre
   de machines, leur ordre (modifier ce JSON privé avec Atlas arrêté), le modèle ou le
   périphérique; ne désactive pas les marges. La précision BF16 est recommandée sur GPU
   compatible. Utilise FP32 si BF16 n'est pas utilisable sur un CPU/GPU ancien (double
   taille de poids). Libère Ollama, les jeux ou autres charges GPU avant le plan.
8. Option 5 : réalise un premier chat court en console. `/reset` efface l'historique
   local de la console, `/quit` libère les machines. Surveille les erreurs et le débit.
9. Option 4 : réserve les nœuds et active le pont vers l'interface Atlas. Lance
   `DEMARRER.bat` normalement dans une autre fenêtre (après INSTALLER.bat si nécessaire).
   Dans le sélecteur de modèle, choisis explicitement `atlas-shared:mini` ou
   `atlas-shared:moe`. Le modèle apparaît seulement quand le pont est actif.
   Commence une nouvelle conversation courte ; désactive Internet, mémoire et experts
   indépendants pour la première vérification afin de respecter le contexte réduit.
   Le chat standard peut dépasser ce contexte avec un long historique ou des documents ;
   il refusera la requête plutôt que d'amputer silencieusement le contexte. Les fonctions
   de studio et de recherche longues sont mieux adaptées à Ollama pour le moment.
   Arrête le pont par Ctrl+C. Le modèle redevient indisponible dans l'interface.

Pour Linux x64, installation manuelle avec python 3.10–3.12, venv et roues
PyTorch officielles adaptées, puis `pip install -r requirements-pipeline.txt`.
Lance ensuite `python -m atlas.pipeline --help` avec cet environnement.
Linux/Windows sont visés, mais les scripts Windows et les GPU ne sont pas testés ici.

## 2. Entraînement neuronal réparti (LoRA)

Le modèle de base et ses experts sont gelés. Chaque stage installe des matrices LoRA
(A/B FP32, rang 8, alpha 16) sur les projections q/v de ses couches. Les mini-batches
contiennent un exemple ; le dernier stage calcule la perte causale avec les tokens de
la réponse comme labels. Il calcule par autograd les gradients de son entrée et de ses
adaptateurs. Le coordinateur renvoie les gradients vers les autres stages et utilise
ensuite AdamW sur **chacun**. Le gradient traverse donc les frontières entre PC ;
il ne s'agit pas d'entraînements indépendants suivis d'une moyenne de modèles.

1. En v0.3/v0.4, dans Atlas-MoE & évolution, enregistre des corrections approuvées.
2. Arrête le pont de raisonnement et toute autre session réservant ces nœuds.
3. Option 6 d'ATLAS_DISTRIBUE.bat : exporte la base de corrections validées dans le
   fichier `corrections_approuvees.json` (à conserver privé). Le découpage train/valid
   de la v0.3 est conservé. Il faut au moins 20 exemples d'entraînement et 5 de validation,
   tous compatibles avec le contexte 1024, dédupliqués. Ne valide pas aveuglément le Web.
4. Option 7 : charge le modèle avec le profil de mémoire d'entraînement, confirme le
   plan et le transfert des activations/gradients. 20 étapes par défaut ; apprentissage
   et évaluation peuvent durer très longtemps, surtout sur CPU ou VPN.
5. Le candidat doit réduire d'au moins 2 % la perte de validation et ne pas dégrader
   les réponses correctes de la petite batterie de 8 questions. Il n'est jamais promu
   silencieusement. La suite est petite et ne prouve pas une amélioration générale.
6. Si accepté, le candidat apparaît dans `adaptateur_distribue` (manifest et un fichier
   Safetensors par stage, avec empreintes). S'il est refusé ou si un calcul échoue, aucun
   candidat valide n'est enregistré ; le modèle de base reste inchangé. Pour restaurer
   un candidat, le système reprend les mêmes plages de couches, contrôle les empreintes
   et la mémoire libre. Le nombre de stages et la précision doivent être identiques.
   Les adaptateurs distribués ne sont pas directement des checkpoints Ollama/PEFT.

Commandes depuis **cmd.exe** dans le dossier du projet (variantes et chemins au choix) :

    .venv_pipeline\Scripts\python.exe -m atlas.pipeline plan --base moe --training
    .venv_pipeline\Scripts\python.exe -m atlas.pipeline train --base moe --steps 40 --output candidat_02
    .venv_pipeline\Scripts\python.exe -m atlas.pipeline serve --base moe --adapter candidat_02
    .venv_pipeline\Scripts\python.exe -m atlas.pipeline train --base moe --adapter candidat_02 --output candidat_03 --steps 40

Le dernier exemple poursuit l'adaptation précédente ; l'optimiseur est réinitialisé
à chaque session. Pour revenir au modèle initial, redémarre la session sans --adapter.
Le dossier de sortie doit être neuf. Pas de modification des poids d'origine.
L'apprentissage distribué est manuel dans la v0.4 ; la veille Web et la mémoire automatique
existantes continuent de fonctionner indépendamment. Il n'y a pas d'entraînement autonome
sur tous les textes trouvés en ligne, ni de répartition d'un modèle en cours d'inférence.

## 3. Réseau privé, PC distant et confidentialité

- Les nœuds acceptent IPv4 privée/VPN et loopback uniquement ; utilise un LAN de confiance
  ou un VPN privé authentifié (par exemple WireGuard, adresse privée) pour les PC distants.
  Ne publie pas les ports 9553, Ollama ou le pont sur Internet. Autorise le port 9553
  dans le pare-feu **seulement** depuis le coordinateur autorisé, si besoin. VPN et
  pare-feu restent nécessaires ; le protocole n'est pas conçu pour des clients hostiles.
- TLS 1.2+ et certificat SHA-256 épinglé AVANT transmission des secrets ; identifiant +
  jeton par nœud et réservation par session. Pas de pickle de tenseurs ni de commande
  distante arbitraire. Activations et gradients sont encodés en float32 dans le canal TLS.
- Un nœud voit des données intermédiaires pouvant révéler des informations sensibles ;
  le chiffrement ne protège pas de son propriétaire. N'inscris que tes machines ou celles
  de personnes de confiance. Un PC distant ne doit pas recevoir de conversations
  sensibles sans consentement. Les premiers/derniers stages voient tokens/labels.
- Le serveur du pont n'écoute que 127.0.0.1, avec un secret local et une URL éphémère.
  Il n'est pas exposé via le VPN. Les sessions ne survivent pas à un redémarrage.
- Si une machine disparaît pendant une passe, la session échoue ; le candidat
  d'entraînement est abandonné. Le coordinateur tente de libérer toutes les machines.
  Si une machine était inaccessible, redémarre son nœud avant de relancer. Aucun
  basculement automatique en cours de token, réplication ou checkpoint d'optimiseur.

## 4. Tests et sources techniques

Le planificateur et les empreintes complètes sont testés. Deux serveurs TLS locaux
indépendants exécutent un petit réseau numérique à deux stages : le test compare la
sortie, l'erreur, les gradients et la mise à jour des poids à des résultats analytiques.
Il vérifie aussi la réservation, le rejet des secrets et certificats incorrects,
et la libération après erreur. Ce **n'est pas** un test GPU ou Qwen3 30B.
Le pont Atlas est également testé avec un moteur factice.

Deux tests neuronaux supplémentaires comparent la sortie d'un tout petit vrai Qwen3
dense/MoE monolithique à la sortie en deux stages, vérifient la perte, la mise à jour
LoRA des deux stages et le rechargement. Ces tests sont livrés ; ils n'ont pas pu être
exécutés dans l'environnement de développement sans PyTorch/Transformers.
INSTALLER_DISTRIBUE.bat les exécute avant utilisation. Le grand modèle, la vitesse réelle
sur plusieurs PC, le GPU et le LAN/VPN entre machines physiques restent à valider.

Références : https://huggingface.co/Qwen/Qwen3-30B-A3B/raw/main/config.json ;
https://huggingface.co/Qwen/Qwen3-30B-A3B/raw/main/model.safetensors.index.json ;
https://huggingface.co/docs/safetensors/index ;
https://docs.pytorch.org/docs/main/distributed/pipelining.html .
La v0.4 implémente son propre pipeline séquentiel sur TLS à base de torch/autograd :
elle n'utilise pas directement torch.distributed.pipelining ou NCCL.
