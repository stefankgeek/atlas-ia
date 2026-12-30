# Plusieurs machines
ouvre: cluster-open
fenetre: cluster-dialog

## reseau-calcul | Activer ou désactiver un PC relié
montre: #cluster-linked
questions: mes pc se reconnectent tout seuls ; désactiver un pc sans le supprimer ; mettre un pc en pause ; mon pc relié est éteint ; réseau de calcul ; retirer un pc relié
mots: réseau calcul activer désactiver pause interrupteur reconnexion automatique relié liste
voir: parc-autres-pc savoir-partage inscrire-machine
Un PC accepté une fois se reconnecte tout seul dès qu'Atlas y est ouvert, et reste dans la liste même éteint.
Pourquoi: Tu relies tes PC une fois, puis tu choisis d'un clic qui travaille.
Comment: « Inviter un PC » en ajoute un. | L'interrupteur « Activé » le met en pause : il ne travaille plus et n'échange plus rien, mais il garde sa place. | Remets-le quand tu veux : il repart aussitôt. | « Retirer » coupe la liaison pour de bon.
Exemple: Tu joues sur le PC du salon : désactive-le ici, puis réactive-le après.
Conseil: Un prêt pour quelques heures ne se reconnecte pas après sa fin. C'est la même liste que « Mes autres PC » : rien à relier deux fois. Avec « Experts réseau », chaque PC activé donne aussi un avis avec sa propre IA.

## inscrire-machine | Inscrire une machine à la main
reglages: node-name node-url node-id node-secret node-fingerprint
saisie: node-name=PC atelier ; node-url=https://192.168.1.50:9443 ; node-id=identifiant-affiche ; node-fingerprint=empreinte-affichee-sur-l-autre-pc
valeur: ip
questions: ajouter un pc ; relier deux ordinateurs ; où mettre l'adresse de l'autre pc ; empreinte sha-256 ; secret d'accès ; noeud atlas
mots: nœud machine réseau https secret empreinte certificat identifiant ip
voir: reseau-calcul adresse-ip experts-reseau ports-reseau noeud-refuse
Un PC sans fenêtre, comme un serveur, peut répondre avec son propre modèle. Pour un PC où Atlas s'ouvre normalement, invite-le plutôt d'un clic.
Pourquoi: Deux PC donnent deux avis ou se partagent le travail. Leur mémoire n'est pas réunie.
Comment: Sur l'autre PC, installe Atlas et un modèle, puis ferme Atlas. | Lance NOEUD_ATLAS.bat et écris l'adresse IP de cet autre PC. | Il affiche un identifiant, un secret et une empreinte : laisse sa fenêtre ouverte. | Sur ton PC, ouvre « Réseau de calcul », puis « Inscrire une machine à la main », et recopie ces informations. | Appuie sur « Vérifier et inscrire ».
Exemple: Adresse https://192.168.1.50:9443, où 192.168.1.50 est l'adresse de l'autre PC.
Conseil: « Tester les connexions » montre la mémoire, la carte et la vitesse de chaque PC, et s'il est prêt. Une demande ne part qu'aux PC prêts ; le plus rapide relit. « Retirer » coupe son accès. Vérifie l'empreinte sur l'écran de l'autre PC, pas par message. L'adresse affichée ci-dessus est celle de CE PC.

## ports-reseau | Les ports utilisés par Atlas
ouvre: cluster-open
montre: #node-url
questions: quel port ouvrir ; pare-feu ; port 9443 ; ouvrir un port sur la box
mots: port pare-feu firewall 9443 9553 9600 11435 box
voir: inscrire-machine port-occupe adresse-interface
Atlas n'ouvre aucun port sur Internet. Seuls les PC que tu relies ont besoin d'un port sur ton réseau.
Comment: 11435 : le moteur Ollama d'Atlas, réservé à ce PC. | 9443 : un PC relié avec NOEUD_ATLAS.bat. | 9553 : un PC relié avec NOEUD_MODELE.bat. | 9600 et suivants : un rig. | 47814 : le mini-datacenter, sur ce PC, quand il est démarré. | 47815 : les invitations entre tes PC, par Tailscale, ou sur le réseau de la maison si tu l'as coché. | Si le pare-feu bloque, autorise seulement le port utile, sur le réseau privé.
Exemple: Règle d'entrée TCP 9443 sur l'autre PC, limitée à l'adresse de ton PC principal.
Conseil: Ne redirige jamais ces ports depuis ta box. Pour l'extérieur, utilise un VPN.

## cluster-ressources | Limiter les ressources de ce PC
ouvre: managed-open
fenetre: managed-dialog
reglages: limit-device limit-role limit-cpu limit-ram limit-vram limit-disk limit-offload limit-root limit-cpu-slider limit-ram-slider limit-vram-slider limit-disk-slider
questions: limiter la ram utilisée ; budget vram ; combien de threads ; couches ou experts ; dossier neuronal
mots: budget ram vram threads disque couches limite cluster
voir: cluster-entrainement rig-memoire limites-guardian
Ces budgets disent quelle part de ce PC peut servir au modèle réparti entre plusieurs machines.
Comment: « Calcul » : automatique ou processeur. | « Rôle » : garde « Couches neuronales », l'autre choix est expérimental. | « Threads », « RAM » et « VRAM » : ajuste le curseur ou sa valeur numérique ; 0 veut dire automatique. Sur un PC sans GPU dédié, la VRAM n'est pas nécessaire. | « Budget poids sur disque » et « Charger les couches depuis le disque » vont ensemble, pour un PC qui manque de mémoire. | « Dossier neuronal » : où sont les gros fichiers du modèle. | Appuie sur « Enregistrer les ressources », puis redémarre NOEUD_MODELE.bat.
Exemple: PC de 32 Go que tu utilises aussi pour travailler : budget RAM à 16.
Conseil: Ces budgets guident la répartition. Windows ne les impose pas. Avec un profil de « Configuration », le processeur et les mémoires sont réglés là-bas, ou ici. Avec un seul PC, tu peux ignorer cet écran.

## moteur-externe | Brancher un autre moteur local
ouvre: managed-open
reglages: backend-port backend-profile backend-ctx backend-predict backend-effort backend-vision strata-folder
saisie: backend-port=8080
questions: utiliser llama.cpp ; utiliser vllm ; utiliser lm studio ; port http local ; utiliser Strata
mots: llama.cpp vllm sglang port moteur api openai strata moe
voir: moteur-ollama
Si tu fais déjà tourner un autre serveur d'IA sur ce PC, Atlas peut l'utiliser.
Comment: Démarre ton serveur sur 127.0.0.1. | Ouvre « Cluster intelligent », partie « Autre moteur local ». | Écris son port, puis « Enregistrer le moteur local ». | 0 désactive cette liaison.
Exemple: 8080 pour un serveur llama.cpp lancé avec ses réglages habituels.
Conseil: Il doit proposer les adresses /v1/models et /v1/chat/completions. Pour Strata, installe d'abord le moteur depuis son dépôt officiel et démarre-le sur cette machine. Choisis le profil Strata, le port (8080 par défaut), les limites de contexte et de réponse compatibles avec ton installation, puis l'effort de réflexion. Enregistre et teste la liaison avant de sélectionner le modèle atlas-ext dans le chat. Si Strata exige une clé, définis ATLAS_STRATA_API_KEY dans l'environnement du processus Atlas avant de le lancer. Atlas ne télécharge ni ne modifie les poids Strata. L'apprentissage Atlas reste distinct. Strata requiert normalement un GPU NVIDIA/AMD compatible (12 Go VRAM), 32 Go RAM et environ 80 Go de stockage selon les poids ; CPU seul : garde les moteurs habituels. La réponse s'affiche au fur et à mesure et « Arrêter » la coupe. Les images passent si le moteur annonce que son IA les voit ; sinon, règle « Images » sur « Oui, cette IA voit ». Les outils des connecteurs passent aussi ; si le moteur les refuse, Atlas répond sans eux et le dit. Port 8080 déjà pris par un autre logiciel ? Démarre ton moteur sur un autre port, par exemple 8090, et écris le même ici. Une seule grande IA à la fois : quand ce moteur répond, Atlas décharge les siennes. L'inverse n'est pas possible : arrête ton moteur (« strata launch --stop » pour Strata) avant de revenir à une IA d'Ollama, sinon la mémoire du PC peut se remplir. Si Strata vient de son application ou de son Terminal, mets-le à jour avec « strata update ». Pour une copie de son code, arrête Strata, indique son dossier de confiance et confirme « Mettre à jour Strata ». Atlas lance le script local UPDATE.bat ou update.sh, suit son code de retour et n'élève pas les droits. Sous Windows, réponds aux demandes dans la console ; sous Linux, consulte le journal (si une interaction est nécessaire, lance le script manuellement). Une installation Git dont l'origine est reconnue peut récupérer le nouveau code ; une copie ZIP nécessite de télécharger séparément une nouvelle version du projet. Les mises à jour ne sont pas automatiques.

## cluster-entrainement | Entraîner sur plusieurs PC
ouvre: managed-open
reglages: managed-train managed-activate managed-idle managed-hours managed-new managed-steps
questions: entraîner sur plusieurs pc ; apprentissage en arrière-plan ; inactivité minimale
mots: cluster entraînement distribué inactif arrière-plan corrections
voir: entrainer-memoire cluster-ressources
Tes PC inscrits peuvent entraîner ensemble le modèle réparti, quand tu ne t'en sers pas.
Comment: Coche « Autoriser LoRA sur mes corrections validées ». | « Inactivité minimale » : 15 minutes au départ. | « Intervalle entre cycles » : 24 heures. | « Nouvelles corrections minimum » : 5. | « Étapes LoRA » : 20. | Appuie sur « Enregistrer la planification ».
Exemple: 60 minutes d'inactivité pour ne pas être dérangé.
Conseil: Le chat partagé s'arrête pendant l'entraînement. Il faut au moins 20 corrections et 5 de validation.

## modele-reparti | Répartir un seul modèle sur plusieurs PC
ouvre: managed-open
montre: #managed-message
questions: réunir la mémoire de plusieurs pc ; un seul cerveau sur plusieurs machines ; modèle partagé ; atlas-shared
mots: réparti distribué cerveau partagé couches coordinateur
voir: cluster-ressources rig-reseau inscrire-machine parc-ia
Chaque PC garde quelques couches du même modèle. Ensemble, ils font tourner un modèle trop gros pour un seul.
Comment: Lance INSTALLER_DISTRIBUE.bat sur chaque PC. | Prépare le même modèle partout, en commençant par « mini ». | Lance NOEUD_MODELE.bat sur les PC de calcul. | Sur le PC principal, lance ATLAS_DISTRIBUE.bat et inscris les PC. | Choisis « atlas-shared » dans le menu « Modèle » du chat.
Exemple: Les étapes complètes sont dans GUIDE_DISTRIBUE.md, dans le dossier d'Atlas.
Conseil: C'est expérimental, et souvent plus lent qu'une seule bonne carte : le réseau freine. « Mini-datacenter » fait la même chose avec n'importe quelle IA GGUF, sans rien préparer sur les autres appareils.

## rig-reseau | Configurer un rig : nom, adresse et cartes
ouvre: rig-open
fenetre: rig-dialog
reglages: rig-name rig-gpus rig-cpu rig-port rig-base rig-root rig-role
saisie: rig-name=Rig du garage ; rig-bind=192.168.1.20 ; rig-gpus=0,1 
questions: configurer un rig ; plusieurs cartes graphiques ; choisir les gpu du rig ; port de départ ; checkpoint du rig
mots: rig gpu cartes nom port checkpoint rôle
voir: adresse-ip rig-memoire modele-reparti
Un rig est un PC avec plusieurs cartes graphiques. Atlas lance un programme par carte.
Comment: « Nom du rig » : ce que tu veux. | « IPv4 privée / VPN » : l'adresse IP du rig, ou 127.0.0.1 s'il travaille seul. | « Checkpoint » : le modèle à répartir. | « GPU » : auto pour toutes les cartes, ou leurs numéros. | « Ajouter un nœud CPU » : utilise aussi le processeur. | « Port de départ » : 9600 convient. | « Rôle » : garde « Couches ». | Appuie sur « Enregistrer », puis lance ATLAS_RIG.bat, option 4.
Exemple: GPU « 0,1 » utilise seulement les deux premières cartes.
Conseil: Pour l'instant, les cartes du rig doivent être détectées par CUDA (NVIDIA).

## rig-memoire | Budgets de mémoire du rig
ouvre: rig-open
reglages: rig-ram rig-vram rig-threads
questions: budget mémoire du rig ; vram par gpu ; threads du rig
mots: ram vram threads budget rig
voir: rig-reseau cluster-ressources
Ces trois nombres limitent ce que le rig réserve.
Comment: « Budget RAM » : mémoire du PC, 0 pour automatique. | « Budget VRAM par GPU » : mémoire de chaque carte, 0 pour automatique. | « Threads CPU » : 0 pour automatique. | Appuie sur « Enregistrer ».
Exemple: 10 Gio par carte de 12 Go laissent de la place à l'affichage.

## android | Atlas sur un téléphone Android
ouvre: -
montre: -
questions: installer atlas sur mon téléphone ; android ; termux ; apk ; tablette ; iphone
mots: téléphone mobile android termux apk ios
voir: adresse-interface modele-reparti parc-telephone
Un téléphone Android peut faire tourner un petit modèle avec l'application Termux. C'est un prototype.
Comment: Installe Termux depuis sa source officielle. | Copie le dossier d'Atlas dans Termux. | Copie un petit modèle au format GGUF. | Lance : bash ATLAS_ANDROID.sh
Exemple: Un modèle de 0,6 milliard de paramètres tient dans environ 0,5 Go.
Conseil: Pour prêter la puissance du téléphone à ton PC, passe plutôt par « Mini-datacenter ». Il n'y a pas encore d'application .apk, ni de version iPhone. Tout est expliqué dans GUIDE_ANDROID.md.

## telephone-atlas | Utiliser Atlas depuis ton téléphone
ouvre: phone-open
fenetre: phone-dialog
montre: #phone-code
questions: page noire ou vide sur mon téléphone ; ce site est inaccessible sur mon téléphone ; pourquoi un code qr ; à quoi sert le numéro du téléphone ; le code qr ouvre une recherche google ; utiliser atlas depuis mon téléphone ; relier un téléphone ; parler à atlas hors de chez moi ; tailscale ; code qr du téléphone
mots: téléphone mobile distance dehors tailscale qr relier iphone android
voir: telephone-securite suivre-travail android
Ton téléphone, Android ou iPhone, devient une télécommande : c'est ton PC qui te répond, avec ton IA. Page ouverte, le téléphone l'aide aussi pour les tâches de fond. Le logo animé d'Atlas tourne à l'ouverture de la page et pendant qu'Atlas prépare sa réponse.
Pourquoi: Tu peux discuter, répondre à une demande d'accord ou suivre un travail sans être devant le PC. Tailscale est le chemin privé entre tes appareils ; le code est la clé d'Atlas, demandée une seule fois.
Comment: Sur le PC, Tailscale est installé avec Atlas. S'il manque, « Tout installer » l'ajoute. | Installe-le aussi sur le téléphone et connecte-toi. C'est gratuit pour un usage personnel. | Ouvre « Appareils connectés », puis « Mon téléphone », et appuie sur « Connecter mon téléphone ». Atlas règle ce PC tout seul. | La première fois, Tailscale peut demander ton accord : Atlas ouvre la page, tu acceptes, et il reprend tout seul. | Photographie le dessin : la page d'Atlas s'ouvre. Sans appareil photo, écris l'adresse affichée, puis les chiffres. | Dans le navigateur du téléphone, ajoute la page à l'écran d'accueil.
Exemple: En courses, tu demandes « Que reste-t-il sur ma liste ? ».
Conseil: Page vide, ou « Connexion à ton PC… » qui dure : touche « Réessayer », puis éteins et rallume Tailscale sur le téléphone. « Ce site est inaccessible » : allume l'interrupteur de l'application Tailscale du téléphone, même sur le même Wi-Fi, et coupe tout autre VPN. Le PC doit être allumé et Atlas ouvert. Cet accord se donne une seule fois : sans lui, le téléphone ne peut pas entrer. Tailscale inscrit alors le nom de ton PC dans un registre public ; ce registre ne donne accès à rien.

## telephone-securite | Ce que ton téléphone a le droit de faire
ouvre: phone-open
fenetre: phone-dialog
montre: #phone-devices
questions: j'ai perdu mon téléphone ; retirer un téléphone ; est-ce que l'accès du téléphone est sûr ; qui peut se connecter à atlas
mots: téléphone perdu volé retirer sécurité accès code
voir: telephone-atlas noyau acces-atlas
Un téléphone relié peut discuter, répondre à une demande, lancer une tâche déjà prête, prêter sa puissance et tout arrêter. Rien d'autre.
Pourquoi: Il ne peut ni changer un réglage, ni ouvrir un accès, ni donner un accord permanent.
Comment: Sous chaque nom, lis s'il est connecté, et s'il calcule ou sert seulement de télécommande. | « Retirer » coupe un téléphone tout de suite. | « Couper l'accès » ferme la porte pour tous.
Exemple: Téléphone perdu : retire-le ici, et aussi dans ton compte Tailscale.
Conseil: Ton PC n'est jamais visible sur Internet : seuls les appareils de ton compte Tailscale voient l'adresse. Le code ne sert qu'une fois, pendant 5 minutes, et un téléphone doit être relié de nouveau après 90 jours.
