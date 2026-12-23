# Atlas-MoE Ultimate v0.5 — cluster adaptatif, disques et NAS

**Prototype Windows x64, français.** La v0.5 préserve l'interface, le studio de code,
la veille Web, Ollama et les adaptations de la v0.4. Elle ne contient pas les
poids préentraînés. Décompresser dans un nouveau dossier et sauvegarder le dossier
%LOCALAPPDATA%\Atlas IA Local avant migration. Fermer l'ancienne version.

## Parcours rapide (commencer par mini)

1. Sur le PC principal : INSTALLER.bat, puis DEMARRER.bat.
2. Sur tous les PC participant au calcul, y compris le coordinateur :
   INSTALLER_DISTRIBUE.bat. Vérifier les tests neuronaux miniatures. En cas d'échec,
   arrêter et corriger ; le moteur Ollama est indépendant.
3. Dans « Cluster intelligent », régler les ressources de chaque PC. Sur un PC sans
   interface Atlas, créer le fichier privé resource_limits.json dans
   %LOCALAPPDATA%\Atlas IA Local avec les mêmes champs que ci-dessous.
4. Préparer les poids identiques avec ATLAS_DISTRIBUE.bat option 1, variante mini.
   Copier le dossier checkpoint sur chaque PC ou le placer sur un dossier NAS
   accessible en lecture à chacun. Ne pas modifier les poids pendant le calcul.
5. NOEUD_MODELE.bat sur chaque machine de calcul ; indiquer l'IPv4 privée/VPN et le
   périphérique auto (pour utiliser le réglage de l'interface). Inscrire chaque PC
   via ATLAS_DISTRIBUE.bat option 2 avec secret et empreinte TLS vérifiée.
6. Sur le coordinateur, lancer ATLAS_CLUSTER_AUTO.bat et choisir mini, BF16 ou FP32.
   Confirmer le cluster de confiance. L'écran « Cluster intelligent » montre le plan,
   les ressources libres, les nœuds disponibles et l'état d'apprentissage.
   Le modèle atlas-shared:mini apparaît dans le chat quand il est prêt.
7. Tester une courte question, sans Internet ni mémoire au début (contexte limité).
   Fermer ou ajouter un nœud déjà inscrit, puis attendre la redistribution. Si la
   mémoire restante ne suffit pas, Atlas attend d'autres nœuds ; il ne prétend pas
   avoir exécuté le modèle. Une seule session automatique par coordinateur.

## Sélection de ressources par machine

Le fichier local resource_limits.json est écrit par l'interface :

    {
      "device": "auto",
      "role": "layers",
      "ram_gib": 16,
      "vram_gib": 8,
      "cpu_threads": 6,
      "disk_gib": 80,
      "offload": false,
      "model_root": "D:\\AtlasNeural"
    }

- device : auto, cpu, cuda:0, cuda:1, etc. Auto privilégie le GPU CUDA libre ;
  forcer cpu permet d'utiliser la RAM. AMD/Intel via les moteurs externes compatibles
  ou Ollama, pas directement dans ce moteur neuronal CUDA.
- role : layers (couches complètes) ou experts (experts MoE dédiés).
- RAM, VRAM : plafonds utilisés par le planificateur ; 0 veut dire auto. Les quantités
  réelles libres sont également mesurées. Le GPU et sa RAM hôte ne forment pas
  un espace d'adressage unique. Une stage utilise un périphérique principal.
- CPU : nombre de threads intra-op PyTorch (0 = défaut). Ce n'est pas un quota système
  strict ni une affinité de cœurs. Les plafonds mémoire sont des estimations, pas des
  contraintes OS ; les pics d'allocations restent susceptibles de dépasser le plan.
- disk_gib : budget de poids assignés dans le mode disk, pas une partition créée.
- model_root : emplacement des checkpoints au format HF/Safetensors, avec le
  sous-dossier bases/mini, bases/moe ou bases/max ; vide = dossier neuronal habituel.
  Choisis D:\AtlasNeural, un SSD E:\AtlasNeural, ou Z:\AtlasNeural (NAS mappé).
  Le changement ne déplace ni ne supprime les fichiers. Recopier les bases existantes
  manuellement avant redémarrage. Cette option ne modifie pas les modèles Ollama.
- Redémarrer le nœud après modification. S'il est démarré avec une option --device
  explicite, celle-ci est prioritaire sur le fichier.
- Ne pas démarrer plusieurs processus sur le même GPU sans comptabiliser leur mémoire.

## Répartition adaptative et parallélisme

Le coordinateur interroge en parallèle les nœuds enregistrés, filtre les versions
incompatibles, tient compte des plafonds et de la mémoire, puis construit un plan.
Il privilégie les nœuds résidents, ajoute le disque si nécessaire ; recherche
des sous-ensembles et quelques ordres plausibles, pas un optimum mathématique global.
Le plan est reconstruit quand un PC inscrit devient joignable/indisponible ou change
de périphérique, aux frontières de génération. Vérification périodique toutes les
30 secondes et avant requête. En cas de panne, tentative de reconstruire puis
rejouer une requête complète une fois. Aucun résultat partiel n'est annoncé comme
réussi. Rechargement des poids nécessaire ; pas de migration à l'intérieur d'un token.

Réservation TLS par session et bail de 30 minutes renouvelé. Après perte du
coordinateur, la réservation expire à la prochaine requête reçue ; si nécessaire
redémarrer le nœud. Garder les ports privés et le pare-feu limité aux PC de confiance.
Le fichier d'identités et les secrets restent sur le coordinateur.

**Parallélisme de plusieurs séquences :** la commande batch envoie plusieurs
demandes à des étapes différentes simultanément (un serveur de stage sérialise ses
propres calculs, plusieurs stages peuvent travailler en même temps). Exemple JSON :

    [
      {"messages":[{"role":"user","content":"Explique une boucle."}],"predict":48},
      {"messages":[{"role":"user","content":"Donne un exemple de SQL."}],"predict":48}
    ]

Depuis cmd.exe, sans un autre coordinateur actif :

    .venv_pipeline\Scripts\python.exe -m atlas.pipeline batch --base mini --batch demandes.json

Le débit agrégé est mesuré pendant les demandes. Le chat graphique reste une
demande à la fois. Il ne s'agit pas encore de micro-batches d'entraînement
synchronisés, tensor parallel GPU/NCCL ou d'un cache KV distribué.

## INT4, disques et experts MoE

**INT4 (expérimental inférence)** : stocke les projections linéaires d'attention
et de MLP en deux poids 4 bits par octet avec échelles FP32 par groupe de 64.
Embedding, tête finale, normalisations et routeur restent FP32. Déquantifie des
blocs avant multiplication ; cela réduit les poids résidents, mais ne garantit
pas une accélération ni une qualité identique. Ce n'est pas GGUF ni un kernel
GPU INT4 optimisé. Les fichiers de checkpoint complets restent nécessaires.
Le plan calcule les octets de ces poids et réserves. Tester d'abord mini.
L'entraînement INT4 et les adaptateurs sur INT4 ne sont pas inclus.

**Mode disque** : cocher le chargement à la demande dans « Cluster intelligent »,
fixer un budget et sélectionner le volume checkpoint. Le moteur charge une couche
à la fois depuis le fichier Safetensors, l'exécute sur CPU/GPU puis libère ses
poids. La couche la plus volumineuse (y compris les extrémités du modèle) doit
encore tenir dans la mémoire de calcul et la RAM de chargement. Inférence seulement,
sans cache KV ; HDD et NAS peuvent être extrêmement lents. Le disque ne calcule
pas les neurones et ne remplace pas réellement la RAM/VRAM.

**Experts distants** : réserver des PC supplémentaires avec le rôle experts et le
même checkpoint Qwen3 MoE. Il faut au moins deux nœuds principaux layers et un ou
plusieurs experts. Le plan retire les poids des experts déportés des couches
principales et les stocke sur les PC spécialisés. Le routeur d'origine sélectionne
les experts ; le stage envoie les activations à l'expert concerné, reçoit son
résultat et réalise la combinaison originale. Le plan utilise la mémoire réelle
des PC dédiés. C'est un prototype RPC séquentiel par expert, pas l'all-to-all
optimisé de vLLM/SGLang. Les identifiants des nœuds experts sont transmis aux
stages de confiance uniquement lors de la réservation TLS ; les experts voient
les activations. Rester sur LAN/VPN privé. Si un expert disparaît, reconstruction
complète. BF16/FP32 inférence sans LoRA active ; pas de gradients à travers
les experts déportés. Pour l'apprentissage, tous les experts doivent tenir
dans les nœuds layers. Tests Qwen miniatures livrés, matériel réel non testé.

## Apprentissage autonome

- Veille Web : dans « Apprentissage web », définir explicitement des sujets publics
  et domaines autorisés, activer la collecte périodique. Les textes, avec leur
  provenance, enrichissent la mémoire documentaire immédiatement. Atlas ne lance
  pas les programmes trouvés sur Internet. La bibliothèque n'est pas un nouveau
  poids neuronal, mais les informations peuvent être retrouvées pour répondre.
- Enregistrer des corrections approuvées dans « Atlas-MoE & évolution ».
- Dans « Cluster intelligent », autoriser l'apprentissage neuronal en arrière-plan.
  Choisir inactivité, intervalle, nouveaux exemples et nombre d'étapes. Activer
  ou non les candidats validés. Le coordinateur doit rester ouvert ; le chat
  distribué est suspendu pendant le cycle, sans entraînement sur batterie.
  Minimum 20 exemples train et 5 de validation, distincts et dans le contexte.
  Atlas ne réentraîne pas le même jeu si déjà évalué. Il conserve son modèle
  précédent si la validation échoue, si une machine disparaît, ou si le cycle est
  annulé. Désactiver la case pour demander l'arrêt à la prochaine étape.
- Le modèle doit être BF16/FP32 résident, sans nœuds experts déportés lors du cycle.
  LoRA rang 8 sur q/v dans toutes les couches, rétropropagation entre machines.
  Seuil : amélioration de perte de validation d'au moins 2 % et absence de
  régression sur les 8 tests courts. Pas de garantie d'intelligence générale.
  Chaque version acceptée est enregistrée en Safetensors. Les clés d'adaptateur
  sont liées aux indices de couches globales, donc elles peuvent être redistribuées
  entre les nœuds résidents qui ont assez de mémoire après reconfiguration.
  Les versions manuellement validées sont consultables dans distributed_versions ;
  pour les charger explicitement, utiliser --adapter (même base/précision).
- La collecte et l'entraînement sont distincts : aucun texte Web non vérifié n'est
  converti automatiquement en vérité d'entraînement. Le programme v0.5 n'entraîne
  pas les centaines de milliards de poids de zéro.

## Bibliothèque sur HDD, SSD ou NAS Synology

1. Dans DSM, créer un dossier partagé dédié Atlas, un utilisateur limité à ce dossier,
   activer SMB et mettre à jour le NAS. Sur Windows, monter le partage en lecteur
   (par ex. Z:\Atlas). Utiliser un réseau de confiance, pas SMB exposé à Internet.
   Contrôle Panel > File Services > SMB : documentation Synology
   https://kb.synology.com/en-global/DSM/help/SMBService/smbservice_smb_settings?version=7 .
2. Dans Atlas « Disques & NAS », sélectionner le support local / NAS et saisir le chemin
   absolu accessible. Exemples D:\AtlasDonnees ou Z:\Atlas (UNC possible sous Windows).
   Indiquer quota en Gio, intervalle et plafond des sources. Enregistrer et
   synchroniser. La limite web passe de 250 à la valeur choisie, jusqu'à 1 million
   configurables ; ce plafond maximal n'est **pas** un benchmark à cette échelle.
3. Le dossier AtlasVault contient des objets JSON vérifiés par SHA-256, classés
   par empreinte, et catalog.json, l'index des objets actuels. Atlas archive les
   notes nouvelles et versions modifiées sans dupliquer les objets identiques.
   Les versions distribuées acceptées (adaptateurs) sont archivées sous adapters/.
   Une seule instance coordinateur doit écrire dans ce dossier. Le contenu est
   en clair sur le support ; utiliser les permissions et le chiffrement du NAS
   si nécessaire. Les anciennes versions restent même si une note est effacée
   localement : une suppression sur le NAS doit être gérée séparément.
4. Le moteur **garde la base de travail et l'index de recherche SQLite FTS5 locaux**
   pour éviter la corruption/concurrence du mode WAL sur SMB. La base locale contient
   encore une copie des documents, prévoir de l'espace. On peut sélectionner
   la sauvegarde optionnelle complète, qui inclut les conversations privées et
   les corrections ; Atlas produit un snapshot cohérent vérifié, puis le remplace
   atomiquement sur le NAS. Si le NAS est déconnecté, les documents locaux restent
   intacts et le prochain cycle réessaie. Le quota du coffre n'est pas un quota
   du système et ne supprime jamais les documents existants.
5. Les poids préentraînés peuvent être placés séparément sur le NAS :
   Z:\AtlasNeural\bases\moe, par exemple. Configurer le dossier neuronal
   Z:\AtlasNeural sur chaque PC. Mieux vaut un SSD/NVMe local pour les poids
   utilisés en boucle ; NAS/HDD très utiles comme réserve et sauvegarde.
   Le NAS n'est pas un GPU. Les éventuels services CPU/GPU d'un NAS nécessiteraient
   un nœud compatible distinct, à tester selon le modèle exact.
6. Restauration vers une **nouvelle** base documentaire, sans écrasement :

    .venv\Scripts\python.exe -m atlas.vault --source "Z:\Atlas\AtlasVault" --destination "D:\AtlasRestaure\atlas.sqlite3"

   Pour restaurer le snapshot complet latest.sqlite3, fermer Atlas, conserver
   une sauvegarde de la base actuelle, copier le snapshot sur un disque local et
   démarrer avec --data-dir le nouveau dossier ; ne jamais ouvrir SQLite en WAL
   directement sur le NAS. Le coffre d'objets restaure les notes, pas les conversations
   et corrections relationnelles ; le snapshot complet est nécessaire pour celles-ci.

## Modèles et autres moteurs

Le catalogue ajoute Qwen3-235B-A22B, variante max, 94 couches, 128 experts / 8 par
token, 235B paramètres totaux et environ 22B actifs. Le BF16 seul représente
environ 470 Go décimaux (438 Gio) de poids, avant réserve. INT4 théorique 117.5 Go
de base + échelles/poids non quantifiés + mémoire de calcul ; le ZIP ne contient
aucun poids. Préparation officielle requiert un gros volume (profil 650 Gio conseillé).
Le modèle 235B est ajouté comme option, **pas testé**. La taille n'est pas un score
d'intelligence et ce modèle peut être beaucoup trop lent pour des PC ordinaires.

« Autre moteur local » accepte un port sur 127.0.0.1 pour un serveur compatible
OpenAI de ton choix (llama.cpp server, vLLM, SGLang, etc.), exposant /v1/models et
/v1/chat/completions. Atlas en détecte les modèles textuels et les affiche comme
atlas-ext:... ; l'installation, la configuration, les poids et la licence de ce
moteur restent séparés. Pas d'API cloud configurée par Atlas. Vérifier que ton
serveur ne relaie pas les requêtes vers un service distant. Pas de démarrage/
téléchargement automatique de code GitHub. Voir TECHNOLOGIES.md.

Le moteur Atlas natif reste limité à Qwen3 dense/MoE compatibles Transformers
4.51.3, contexte 1024, une requête graphique, 128 tokens de réponse graphique,
sans cache KV. Pour les grandes tâches de code, autres modèles/contexts, utiliser
Ollama ou un moteur local externe adapté. Les poids, quantificateurs, adaptateurs
et licences ne sont pas interchangeables automatiquement d'une architecture à l'autre.
