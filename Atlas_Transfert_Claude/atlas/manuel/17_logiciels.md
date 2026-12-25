# Logiciels installés avec Atlas
ouvre: diag-open
fenetre: install-dialog

## logiciels-atlas | La liste des logiciels installés avec Atlas
ouvre: diag-open
montre: -
questions: quels logiciels s'installent avec Atlas ; qu'est-ce qu'Atlas installe sur mon PC ; liste des logiciels d'Atlas ; que télécharge Atlas
mots: logiciels liste programmes installés téléchargements dépendances
voir: tout-installer installer-kicad logiciel-python logiciel-ollama logiciel-modele logiciel-vision logiciel-pytorch wsl docker-desktop docker-images logiciel-whisper logiciel-ocr desinstaller-logiciels
Atlas s'appuie sur des logiciels gratuits reconnus. « Tout installer » les télécharge tous à la suite, après ton accord, et chacun a sa fiche dans ce chapitre.
Pourquoi: Tu sais exactement ce qui arrive sur ton PC, combien de place cela prend et ce qui manque si tu refuses un logiciel.
Comment: Obligatoires pour que l'IA réponde : Python et ses modules (installés avec Atlas), Ollama (environ 1 Go) et ton IA locale (de 1 à 20 Go selon le PC). | Conseillé pour les images : une IA de vision (de 1,9 à 6,2 Go selon le PC). | Conseillé pour qu'Atlas apprenne : PyTorch (200 Mo à 3 Go selon la carte graphique). | Pour exécuter et tester du code : WSL 2 (environ 500 Mo), Docker Desktop (environ 600 Mo, plus 2 à 4 Go une fois lancé) et deux images Docker (environ 300 Mo). | Facultatifs : la dictée Whisper (environ 570 Mo) et LibreOffice, à installer toi-même si tu as d'anciens fichiers .doc ou .ppt. | Seulement si tu t'en sers : KiCad (1 Go à télécharger, 10 Go sur le disque), depuis l'« Atelier PCB ».
Exemple: Sur un PC neuf avec 32 Go de mémoire, comptez environ 16 Go pour tout : 1 Go pour Ollama, 9,3 Go pour l'IA, 3,3 Go pour l'IA de vision, 200 Mo pour PyTorch, puis Docker et ses images.
Conseil: Tous ces logiciels sont gratuits. Aucun ne demande de compte ni de carte bancaire. Docker demande seulement d'accepter son contrat, qui est gratuit pour un usage personnel.

## logiciel-python | Python et ses modules
ouvre: -
montre: -
questions: à quoi sert python dans Atlas ; python est-il obligatoire ; quels modules python ; installer python sans winget
mots: python pip modules venv bibliothèques requirements
voir: logiciels-atlas verifier-reparer
Python est le langage dans lequel Atlas est écrit. Les modules sont des briques déjà écrites : lire ou créer un PDF, un fichier Word, Excel ou PowerPoint, chercher sur le web, dessiner une image.
Pourquoi: Sans Python, Atlas ne démarre pas. Sans les modules, Atlas démarre mais ne lit et ne crée plus certains fichiers.
Comment: L'installeur d'Atlas installe Python 3.12 si ton PC n'en a pas : avec winget, ou en téléchargeant l'installateur officiel de python.org. | Les modules (environ 30 Mo) vont dans le dossier d'Atlas, dans « .venv » : ils ne touchent pas aux autres programmes. | Un module manquant se réinstalle avec « Vérifier & réparer ».
Exemple: « Modules Python : manquants : docx » veut dire qu'Atlas ne lit plus les fichiers Word. « Réparer » le remet en quelques secondes.
Conseil: Python est installé pour ton compte seulement, sans droits administrateur.

## logiciel-ollama | Ollama, le moteur des IA locales
ouvre: -
montre: -
questions: à quoi sert ollama ; ollama est-il obligatoire ; qu'est-ce que ollama ; installer ollama sans winget
mots: ollama moteur serveur port 11435 llama
voir: logiciels-atlas logiciel-modele aucun-modele port-occupe
Ollama est le programme qui fait tourner ton IA locale sur ton PC, avec ta carte graphique si elle le permet. Atlas lui envoie tes questions et lit ses réponses, sans Internet.
Pourquoi: C'est obligatoire pour avoir une IA sur ton PC. Sans Ollama, seules les IA en ligne répondent.
Comment: « Tout installer » l'installe avec winget. Si winget manque, Atlas télécharge l'installateur officiel sur ollama.com, vérifie sa signature et l'installe sans fenêtre. | Il s'installe pour ton compte (environ 1 Go), sans droits administrateur. | Atlas lance son propre moteur Ollama sur le port 11435 et l'arrête quand tu fermes Atlas.
Exemple: Si un autre programme utilise déjà Ollama sur le port 11434, les deux ne se gênent pas.
Conseil: Les IA téléchargées sont rangées dans ton dossier personnel, dans « .ollama\models ».

## logiciel-modele | Ton IA locale (le modèle)
ouvre: catalogue-open
montre: -
questions: quelle IA atlas installe ; pourquoi ce modèle ; taille du modèle téléchargé ; qu'est-ce que qwen
mots: modèle qwen llama gemma poids gigaoctets
voir: catalogue logiciel-ollama premiers-pas
Le modèle est le « cerveau » que fait tourner Ollama : un gros fichier de connaissances, de 1 à 20 Go. « Tout installer » prend le même que le guide « Premiers pas » : le plus fort qui tient dans la mémoire et la place libre de ton PC.
Pourquoi: Un modèle trop gros pour ton PC serait très lent ou ne démarrerait pas. Atlas compte la mémoire vive et celle de la carte graphique, NVIDIA, AMD ou Intel.
Comment: Regarde son nom et sa taille dans la liste de « Tout installer ». | Atlas attend la fin du téléchargement avant de passer à l'étape suivante. | Pour en choisir un autre, ouvre « Catalogue IA ».
Exemple: Avec 32 Go de mémoire et une carte de 16 Go, Atlas conseille qwen3:14b (environ 9,3 Go).
Conseil: Un téléchargement coupé reprend là où il s'était arrêté.

## logiciel-vision | L'IA de vision, pour regarder les images
ouvre: catalogue-open
montre: -
questions: à quoi sert l'ia de vision ; est-ce que la vision s'installe automatiquement ; taille du modèle de vision ; qu'est-ce que qwen3-vl
mots: vision image photo qwen3-vl modèle gigaoctets
voir: images-vision logiciels-atlas logiciel-ocr
C'est une deuxième IA, plus petite, qui sait regarder une photo ou une capture d'écran. Atlas la prend tout seul quand tu joins une image, puis revient à ton IA habituelle.
Pourquoi: Une IA de texte ne voit rien. Sans IA de vision, Atlas ne connaît d'une image que sa taille et le texte lu par Windows ou RapidOCR.
Comment: Sur un nouveau PC, elle se télécharge au premier démarrage, avec l'accord donné dans l'installeur. | « Tout installer » l'ajoute aussi, avec sa taille affichée : 1,9 Go, 3,3 Go ou 6,2 Go selon ta carte graphique et ta mémoire. | Si la place ou la mémoire manque, Atlas l'ignore et dit pourquoi. | Sur un Atlas déjà installé, joins une image : il te propose de l'installer en un clic.
Exemple: Avec une carte AMD de 16 Go, Atlas prend qwen3-vl:4b-instruct (3,3 Go).
Conseil: Tu peux la supprimer dans « Mes IA installées ». Atlas ne la retélécharge pas sans ton accord. La fenêtre de désinstallation la propose aussi.

## logiciel-pytorch | PyTorch, le moteur d'entraînement
ouvre: -
montre: -
questions: à quoi sert pytorch ; pytorch est-il obligatoire ; pytorch cuda ou cpu ; pourquoi pytorch est si gros
mots: pytorch torch cuda rocm entraînement neuronal lora
voir: logiciels-atlas dnge-anre carte-graphique
PyTorch est la boîte à outils qui permet à Atlas d'apprendre : entraîner ton IA avec ta mémoire et faire grandir ses petits réseaux de neurones (DNGE et ANRE).
Pourquoi: Le chat marche sans PyTorch. Sans lui, Atlas ne peut pas s'entraîner ni évoluer.
Comment: Atlas choisit la version adaptée à ta carte graphique : CUDA pour NVIDIA (environ 2,5 Go), ROCm pour AMD (environ 3 Go), ou la version processeur (environ 200 Mo). | Il va dans un dossier à part, « .venv_neural », pour ne rien casser d'autre. | Un échec ne bloque pas les autres étapes.
Exemple: Avec une carte AMD sous Windows, la version ROCm demande Python 3.12. Sinon, Atlas prend la version processeur et te le dit.
Conseil: « Vérifier & réparer » propose de passer à la version GPU si ta carte le permet.

## wsl | WSL 2, le Linux intégré à Windows
ouvre: diag-open
montre: -
questions: à quoi sert wsl ; qu'est-ce que wsl 2 ; wsl est-il obligatoire ; installer wsl
mots: wsl wsl2 linux sous-système windows subsystem
voir: docker-desktop virtualisation redemarrage-installation
WSL 2 est un petit Linux fourni par Microsoft, rangé à l'intérieur de Windows. Docker Desktop s'en sert pour faire tourner ses boîtes isolées.
Pourquoi: Sans WSL 2, Docker Desktop ne démarre pas sous Windows. Le reste d'Atlas n'en a pas besoin.
Comment: « Tout installer » l'active avec la commande officielle de Microsoft (« wsl --install --no-distribution »). | Windows affiche sa fenêtre d'autorisation : réponds Oui. | Windows doit ensuite redémarrer : Atlas se rouvre tout seul après et continue.
Exemple: Environ 500 Mo. Aucune distribution Linux complète n'est ajoutée : Docker apporte la sienne.
Conseil: WSL 2 a besoin de la virtualisation du processeur. Si elle est coupée, la fiche « Activer la virtualisation » explique quoi faire.

## docker-desktop | Docker Desktop : l'installation pas à pas
ouvre: diag-open
montre: -
questions: comment s'installe docker ; que fait atlas pour installer docker ; docker desktop étape par étape ; installer docker sans winget ; pourquoi docker demande une autorisation
mots: docker desktop installation autorisation administrateur uac redémarrage
voir: docker docker-contrat docker-images docker-pannes wsl virtualisation redemarrage-installation
Docker Desktop crée des boîtes fermées, appelées conteneurs, où Atlas exécute le code qu'il écrit : sans Internet, sans accès à tes fichiers, avec une mémoire limitée.
Pourquoi: Un programme mal écrit, ou piégé, ne peut ainsi rien abîmer sur ton PC. Sans Docker, le chat marche, mais « Exécuter », le Studio et les exercices de code sont bloqués.
Comment: Atlas vérifie la virtualisation du processeur, puis active WSL 2 s'il manque. | Il installe Docker Desktop avec winget, ou télécharge l'installateur officiel sur docker.com et vérifie sa signature (éditeur Docker Inc). | Windows te demande l'autorisation, car Docker s'installe pour tout le PC : réponds Oui. C'est l'une des seules fenêtres à accepter. | Si Windows doit redémarrer, appuie sur « Redémarrer maintenant » : Atlas se rouvre tout seul après. | Atlas lance Docker Desktop. À son premier lancement, Docker affiche son contrat : lis-le et accepte-le. | Atlas attend que Docker réponde, puis télécharge les images Python et JavaScript.
Exemple: Compte environ 600 Mo pour l'installation, puis 2 à 4 Go quand Docker tourne. Le premier démarrage peut prendre quelques minutes.
Conseil: Docker Desktop peut se lancer avec Windows. Si tu ne l'utilises pas souvent, coupe ce réglage dans Docker (Settings, General) : Atlas le démarre quand il en a besoin.

## docker-contrat | Le contrat et la licence de Docker
ouvre: -
montre: -
questions: docker est-il gratuit ; licence de docker ; contrat docker desktop ; faut-il un compte docker
mots: licence contrat gratuit abonnement compte docker hub
voir: docker-desktop
Docker Desktop est gratuit pour un usage personnel, pour l'éducation, les projets libres et les petites entreprises (moins de 250 employés et moins de 10 millions de dollars de chiffre d'affaires par an). Au-delà, l'entreprise doit payer un abonnement.
Pourquoi: Atlas ne peut pas accepter ce contrat à ta place : c'est toi qui t'engages. Docker l'affiche à son premier lancement.
Comment: Lis le contrat dans la fenêtre de Docker Desktop. | Appuie sur « Accept » pour continuer. | Si Docker propose de se connecter ou de créer un compte, appuie sur « Skip » ou « Continuer sans compte » : Atlas n'en a pas besoin.
Exemple: Pour utiliser Atlas chez toi, sur ton PC, Docker est entièrement gratuit.
Conseil: Les images d'Atlas (Python et JavaScript) sont des images officielles publiques : aucun compte n'est demandé pour les télécharger.

## docker-images | Les images Docker d'Atlas
ouvre: studio-open
montre: -
questions: à quoi servent les images docker ; image python docker ; image javascript docker ; pourquoi télécharger des images
mots: image conteneur python javascript node pull
voir: docker-desktop docker
Une image est le contenu d'une boîte Docker : un petit système avec Python, ou avec Node.js pour le JavaScript, et rien d'autre.
Pourquoi: Sans images, Docker est installé mais ne sait encore rien exécuter. Atlas télécharge les deux plus utiles d'avance pour que « Exécuter » réponde tout de suite.
Comment: « Tout installer » les télécharge dès que Docker répond, au besoin après le redémarrage de Windows. | Les autres langages du Studio téléchargent leur image la première fois que tu t'en sers.
Exemple: Environ 300 Mo pour les deux images.
Conseil: Les boîtes sont détruites après chaque exécution : rien ne s'accumule, à part les images elles-mêmes.

## docker-pannes | Docker ne démarre pas : les pannes courantes
ouvre: diag-open
montre: -
questions: docker ne démarre pas ; docker engine stopped ; docker reste bloqué au démarrage ; erreur wsl docker ; docker ne répond pas
mots: panne erreur bloqué stopped starting wsl hyper-v
voir: docker-desktop wsl virtualisation docker-contrat
La plupart des pannes de Docker viennent de trois choses : le contrat pas encore accepté, WSL 2 absent ou la virtualisation coupée.
Pourquoi: Atlas ne peut pas tester de code tant que Docker ne répond pas.
Comment: « Docker Desktop is starting » pendant plus de 5 minutes : ferme Docker Desktop (icône près de l'horloge, Quit), puis relance-le. | Fenêtre du contrat restée ouverte derrière une autre : cherche l'icône Docker dans la barre des tâches et accepte. | « WSL 2 is not installed » ou « WSL update failed » : dans « Vérifier & réparer », appuie sur « Réparer » à la ligne WSL 2, puis redémarre. | « Virtualization support not detected » : suis la fiche « Activer la virtualisation dans le BIOS ». | « Linux containers » demandé : clic droit sur l'icône Docker, puis « Switch to Linux containers ». | Après chaque correction, appuie sur « Revérifier ».
Exemple: Docker Desktop installé mais « Engine stopped » juste après l'installation : le plus souvent, il manque simplement un redémarrage de Windows.
Conseil: Le journal de « Tout installer » écrit chaque étape. Copie-le si tu demandes de l'aide.

## virtualisation | Activer la virtualisation dans le BIOS
ouvre: diag-open
montre: -
questions: activer la virtualisation ; virtualisation désactivée ; comment activer vt-x ; comment activer amd svm ; entrer dans le bios
mots: bios uefi vt-x svm virtualisation intel amd
voir: wsl docker-pannes docker-desktop
La virtualisation est un réglage du processeur qui permet à WSL 2 et à Docker de fonctionner. Elle se règle dans le BIOS (ou UEFI), le petit programme qui démarre le PC avant Windows.
Pourquoi: Aucun logiciel ne peut l'activer depuis Windows. Si elle est coupée, Atlas le détecte et ne lance pas WSL ni Docker pour rien.
Comment: Enregistre ton travail, puis redémarre le PC. | Dès l'écran du fabricant, appuie plusieurs fois sur la touche du BIOS : souvent Suppr ou F2, parfois F10, F12 ou Échap. | Cherche « Virtualization Technology », « Intel VT-x » ou « SVM Mode » (AMD), souvent dans « Advanced » ou « CPU Configuration ». | Mets-le sur « Enabled ». | Enregistre et quitte (souvent F10), puis laisse Windows démarrer. | Rouvre Atlas et relance « Tout installer ».
Exemple: Sur une carte mère ASUS ou MSI avec un processeur AMD Ryzen, le réglage s'appelle « SVM Mode », dans « Advanced », « CPU Configuration ».
Conseil: Pour vérifier depuis Windows : Gestionnaire des tâches, onglet « Performance », « Processeur », ligne « Virtualisation : Activé ».

## redemarrage-installation | Redémarrer pendant l'installation
ouvre: diag-open
montre: -
questions: pourquoi redémarrer pendant l'installation ; atlas reprend après le redémarrage ; installation interrompue par le redémarrage ; redémarrer maintenant
mots: redémarrage reprise reboot redémarrer reprendre
voir: wsl docker-desktop tout-installer
WSL 2 et Docker Desktop ont besoin d'un redémarrage de Windows pour finir de s'installer. Atlas note ce qui reste à faire et le termine tout seul après.
Pourquoi: Tu n'as rien à relancer : l'installation continue d'elle-même.
Comment: Quand « Tout installer » affiche « Redémarrer maintenant », enregistre ton travail ouvert. | Appuie sur le bouton : Windows redémarre dans une minute, ou redémarre toi-même plus tard. | Après le redémarrage, Atlas se rouvre seul, démarre Docker et télécharge ce qui manquait. | Suis l'avancement dans « Tout installer » ou « Vérifier & réparer ».
Exemple: Après le redémarrage, le journal affiche « Reprise après redémarrage : docker, images ».
Conseil: Tu as changé d'avis ? « Annuler le redémarrage » l'arrête tant que la minute n'est pas écoulée. Atlas abandonne la reprise après trois redémarrages sans succès et te dit ce qui bloque.

## logiciel-whisper | Whisper, la dictée vocale
ouvre: -
montre: -
questions: à quoi sert whisper ; dictée vocale facultative ; installer la dictée ; faster-whisper
mots: whisper dictée micro voix transcription faster-whisper
voir: dicter logiciels-atlas
Whisper transforme ta voix en texte, sur ton PC, sans rien envoyer sur Internet. Atlas utilise sa version rapide, faster-whisper.
Pourquoi: Facultatif. Sans lui, le bouton micro reste grisé et tout le reste marche.
Comment: Coche « Dictée vocale » dans « Tout installer », ou appuie sur « Réparer » à sa ligne dans « Vérifier & réparer ». | Le module fait environ 100 Mo. Le modèle de reconnaissance (environ 470 Mo) se télécharge à la première dictée.
Exemple: Après l'installation, appuie sur le micro sous la zone de message et parle.
Conseil: Windows demande l'accès au micro la première fois : accepte-le.

## logiciel-ocr | La lecture du texte des images et des scans
ouvre: -
montre: -
questions: à quoi sert l'ocr ; lire le texte d'une image ; rapidocr facultatif ; installer l'ocr ; lire un document scanné
mots: ocr rapidocr windows texte image capture scan
voir: logiciels-atlas joindre-fichier
L'OCR lit le texte écrit dans une image : une capture d'écran, une photo de document, un PDF scanné. Windows 10 et 11 savent le faire : rien à installer.
Pourquoi: Un modèle de vision lit aussi les images. L'OCR est plus rapide pour le texte seul, et il lit les scans de plusieurs pages.
Comment: Joins l'image ou le PDF scanné : Atlas en lit le texte sur ton PC, 30 pages au plus par document. | Hors de Windows, « Réparer » propose RapidOCR (environ 150 Mo) si ta version de Python le permet (3.12 ou plus ancienne).
Exemple: Joins la photo d'une facture : Atlas en lit le texte et peut en parler.
Conseil: Si Windows ne lit rien, ajoute le français dans Paramètres, « Heure et langue », « Langue et région ». Pour les écritures manuscrites, un modèle de vision donne souvent un meilleur résultat.

## desinstaller-logiciels | Retirer un logiciel installé par Atlas
ouvre: -
montre: -
questions: désinstaller docker ; désinstaller ollama ; supprimer un logiciel installé par atlas ; libérer de la place après atlas
mots: désinstaller retirer supprimer place disque
voir: desinstaller logiciels-atlas
Chaque logiciel se retire séparément, comme n'importe quel programme Windows. Atlas continue sans lui, avec moins de fonctions.
Pourquoi: Tu restes maître de ton PC et de sa place libre. Pour tout retirer d'un coup, désinstalle Atlas : sa fenêtre propose aussi ces logiciels.
Comment: Ollama, Docker Desktop, KiCad et Python : Paramètres de Windows, « Applications », « Applications installées », puis « Désinstaller ». | Une IA locale seule : « Catalogue IA », ou la commande « ollama rm » suivie de son nom. | WSL 2 : Paramètres, « Applications », « Fonctionnalités facultatives », « Plus de fonctionnalités Windows », puis décoche « Sous-système Windows pour Linux ». | PyTorch, Whisper et RapidOCR sont dans le dossier d'Atlas : ils partent avec lui.
Exemple: Retirer Docker libère 2 à 4 Go. Atlas affiche alors « Docker absent » dans « Vérifier & réparer » : ce n'est pas une panne.
Conseil: Après une désinstallation, « Tout installer » te propose de le remettre. Décoche-le si tu n'en veux plus.
