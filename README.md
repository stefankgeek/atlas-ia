# Atlas IA

**Ton assistant IA personnel, qui tourne sur ton propre PC.** Atlas discute, programme, lit tes fichiers, cherche sur le web et
apprend de tes corrections. Le modèle local fonctionne sans abonnement et sans quota, avec une interface entièrement en français.

[![Version Atlas](https://github.com/stefankgeek/atlas-ia/actions/workflows/release.yml/badge.svg)](https://github.com/stefankgeek/atlas-ia/actions/workflows/release.yml)
· [Télécharger la dernière version](https://github.com/stefankgeek/atlas-ia/releases/latest)
· [Manuel complet](docs/MANUEL.md)
· [Guide d'installation](Atlas_Transfert_Claude/GUIDE_INSTALLATION.md)
· [Historique des versions](Atlas_Transfert_Claude/HISTORIQUE.md)

| Thème clair | Thème sombre |
|---|---|
| ![Écran d'accueil d'Atlas](docs/captures/accueil.webp) | ![Le même écran en sombre](docs/captures/accueil-sombre.webp) |

Neuf autres thèmes au choix : Sable, Ciel, Lavande et Menthe en clair ; Nuit bleue, Braise, Carbone, Néon et Océan en sombre.

![Les neuf thèmes de couleur d'Atlas](docs/captures/themes.webp)

La fenêtre de démarrage et la page du téléphone prennent aussi le thème choisi, avec le logo animé d'Atlas.

![La fenêtre de démarrage dans quatre thèmes](docs/captures/demarrage.webp)

> **Projet expérimental.** Les versions portent le suffixe `-exp`. Lis [Ce qui est vérifié](#ce-qui-est-vérifié-et-ce-qui-ne-lest-pas) avant de t'y fier.

## Nouveautés de la 0.80 (expérimentale)

- **[Mes fiches](docs/MANUEL.md#mes-fiches)** : écris tes propres savoir-faire, étape par étape. Atlas s'en sert dès ta question suivante.
- **[Une IA peut les écrire](docs/MANUEL.md#fiches-ia)** : la tienne, à partir de tes explications, ou une autre avec un prompt prêt à copier. Tu peux aussi en importer plusieurs d'un coup.
- **Tu gardes la main** : doublons signalés, fiches reçues « à vérifier », et trois boutons pour modifier, éteindre ou supprimer.

## Nouveautés de la 0.79 (expérimentale)

- **Des plugins dans tous les domaines** : [un catalogue](docs/MANUEL.md#plugins-decouvrir) de plus de 400 plugins de Claude, Cowork, OpenAI et d'une sélection d'Atlas. Tu cherches en français, et ton IA traduit la fiche si tu veux.
- **Atlas choisit le bon** : il se sert du [plugin utile à ta demande](docs/MANUEL.md#plugins-chat), ou te propose celui qui manque. Sous la réponse, tu vois lequel a servi et ce qu'il a fait.
- **Les tiens aussi** : [ajoute un plugin](docs/MANUEL.md#plugins-ajouter) depuis un `.zip`, un dossier ou GitHub. Il est trouvé dès la question suivante.
- **Rien sans ton clic** : version fixée, empreinte contrôlée, clés dans le coffre, retour en arrière. Un plugin démarre s'il est utile, puis s'arrête. Il a son point dans [Neural Live](docs/MANUEL.md#neural-live).

## Nouveautés de la 0.78 (expérimentale)

- **Une 3D qui vit** : dans [Neural Live](docs/MANUEL.md#neural-live), les branches se poussent quand l'une grossit, le disque a ses boules, et le cœur d'Atlas est doré, au centre.
- **Le chemin de ta réponse** : les skills et les fiches donnés à l'IA [s'allument l'un après l'autre](docs/MANUEL.md#neural-live-couleurs). Anneau orange : ça attend. Rouge : c'est bloqué.
- **Plus de skills, le lexique et l'index** : environ 600 skills dessinés, un réglage pour en voir plus ou moins, les mots liés en rose, les fiches pas encore indexées en pâle.
- **Tes autres PC** : [chacun a sa propre 3D](docs/MANUEL.md#neural-live-pc) à côté du tien. Il n'envoie que des nombres, pour ce que tu acceptes de partager.

## Nouveautés de la 0.77 (expérimentale)

- **Voir l'écran** : une IA de ton PC [regarde la fenêtre](docs/MANUEL.md#voir-ecran) et se sert de la souris, quand un logiciel ne se lit pas autrement.
- **Tous tes logiciels** : [un seul interrupteur](docs/MANUEL.md#logiciels-pc) au lieu d'une liste.
- **Jeux vidéo** : Atlas [joue image par image](docs/MANUEL.md#jeux-video) aux jeux lents. Un jeu en ligne peut bannir un compte pour cela : lis ses règles.
- **Sur tes autres PC** : [confie un travail](docs/MANUEL.md#travail-distance) à l'Atlas du salon depuis le bureau.

## Nouveautés de la 0.76 (expérimentale)

- **Accès total au PC** : [tous les disques d'un coup](docs/MANUEL.md#acces-total), ou un seul disque, dossier ou partage du réseau. Fermé au départ.
- **Protections** : [cinq interrupteurs](docs/MANUEL.md#protections-pc), à couper pour toujours ou pour un seul travail.
- **Apprendre un disque** : Atlas [lit tes documents en fond](docs/MANUEL.md#apprendre-pc) et écrit une fiche pour chacun.
- **Ranger un dossier** : il [propose, tu valides](docs/MANUEL.md#ranger-dossier), et tout s'annule.
- **Essai à blanc et journal** : [voir ce qu'il ferait](docs/MANUEL.md#travail-a-blanc), puis [tout ce qu'il a fait](docs/MANUEL.md#journal-actions).

## Nouveautés de la 0.75 (expérimentale)

- **Le processeur et la carte graphique en 3D** (0.75.2) : dans [Neural Live](docs/MANUEL.md#neural-live), le processeur est relié aux programmes, à la mémoire et à la carte. Des boules de transfert suivent le travail mesuré.
- **Relecture et index visibles** (0.75.1) : [état et barre](docs/MANUEL.md#relire-memoire) dans l'écran, le chat et la fenêtre noire. L'index se met à jour tout seul et va dans la sauvegarde portable.
- **Moins de mémoire vive** (0.75.1) : si elle manque, le [travail de fond attend](docs/MANUEL.md#protection-pc) puis reprend, au lieu de tout arrêter.
- **Partage entre tes PC** : chacun [choisit ce qu'il donne et ce qu'il reçoit](docs/MANUEL.md#partage-choix), avec deux PC ou plus. Fiches, index, lexique, neurones et skills ; souvenirs, notes et documents seulement si tu les coches. Tes discussions restent privées.

## Nouveautés de la 0.74 (expérimentale)

- **Le contenu, pas le nom** : un [index de ta mémoire](docs/MANUEL.md#index-memoire) retrouve les bons passages par les mots et par le sens, avec un lexique que tu corriges.
- **Neural Live lisible** : avec des milliers de skills allumés, un [point par thème](docs/MANUEL.md#neural-live) donne le total, et « Trouver un élément » les retrouve tous.

## Nouveautés de la 0.73 (expérimentale)

- **Skills et agents triés par ton IA** : elle [relit toute la liste](docs/MANUEL.md#relire-fiches) et dit lesquels sont conseillés, à vérifier ou déconseillés. Tu allumes ou éteins d'un clic.
- **Mémoire triée** : la [même relecture](docs/MANUEL.md#relire-memoire) pour les fiches d'Atlas, les pages lues et tes documents, avec les doubles trouvés sans IA. Rien n'est supprimé.
- **« Reprends tout le code »** garde le projet de la discussion et [suit les sites appris](docs/MANUEL.md#memoire-chat), au lieu de ramener un autre dossier.

## Nouveautés de la 0.72 (expérimentale)

- **Des réponses jusqu'au bout** : une [longue réponse](docs/MANUEL.md#reponse-maximale) reprend au caractère près, presque sans pause, et une fin en plein code est relancée.
- **Des dossiers complets** : [joins un dossier entier](docs/MANUEL.md#joindre-dossier), puis reprends-le [en .zip](docs/MANUEL.md#dossier-complet) avec les changements. Un fichier coupé n'y est jamais mis.
- **Atlas retrouve ce qu'il a appris** : il [cherche d'abord dans le bon dossier](docs/MANUEL.md#memoire-chat), garde le sujet dans la suite de la discussion, et ses [souvenirs](docs/MANUEL.md#souvenirs) automatiques fonctionnent enfin.

## Nouveautés de la 0.71 (expérimentale)

- **Ton projet reste lu** : les fichiers joints plus tôt sont [relus quand tu en reparles](docs/MANUEL.md#joindre-fichier). Une réponse partie en chinois est refaite en français.
- **Mémoire pleine** : Atlas mesure la place libre sur la carte, réduit ses réglages et nomme les programmes qui la prennent, au lieu d'afficher une erreur.
- **Un réseau de PC qui continue** : si une machine s'éteint en plein entraînement, [une autre reprend](docs/MANUEL.md#parc-releve) au dernier point gardé, même quand c'est ton PC principal.
- **Petites IA moins gênées** : Atlas ne joint plus de skill ni de fiche sans rapport avec ta question, et donne des [consignes courtes](docs/MANUEL.md#petite-ia) aux toutes petites IA.
- **Simulation électronique plus vraie** : [pièces dans leurs tolérances](docs/MANUEL.md#pcb-realiste), pile qui faiblit, moteur qui force au démarrage.
- **Consoles dépannées pas à pas** : [une question à la fois](docs/MANUEL.md#diagnostic-console), avec tes mesures.
- **Un autre moteur local** (Strata, llama.cpp, vLLM) affiche sa réponse au fur et à mesure et accepte images et outils.

## Nouveautés de la 0.70 (expérimentale)

- **Des réseaux qui se relient** : Atlas crée, agrandit et relie ses petits réseaux en priorité. Une liaison n'est gardée que si l'examen ne baisse pas, et elle se voit en doré dans Neural Live.
- **Des calculs reconnus dans le chat** : « c koi la rezistance rouge rouge marron » répond 220 Ω. Un réseau né sur ton PC comprend la demande, une formule exacte calcule. Au moindre doute, l'IA répond comme avant.
- **Atlas apprend de ses erreurs** : écris « non, c'est 3,3 V, pas 5 V » et il en tire une [fiche et un exercice](docs/MANUEL.md#corriger-atlas). Il relit la fiche quand la question revient, et te prévient s'il redit l'erreur.
- **Copier ses IA d'un PC à l'autre** : une IA d'un PC relié [arrive ici](docs/MANUEL.md#ia-autres-pc) par la liaison chiffrée, sans la télécharger de nouveau. Coupé au départ.
- **Apprendre sur Internet avec ses sources** : « Apprends sur Internet comment… » donne une [fiche](docs/MANUEL.md#explorateur-fiches) où chaque point cite sa page.
- **Skills et agents choisis tout seuls** : allume toute la bibliothèque, Atlas [choisit à chaque message](docs/MANUEL.md#choix-automatique), dit pourquoi et retient tes avis.
- **Tableau de notes** : Atlas et d'autres IA répondent aux mêmes 40 questions, à chaque version, pour voir s'il progresse vraiment.
- **Sauvegardes plus courtes** : après la première, elles ne reprennent que les fichiers nouveaux ou modifiés. La sauvegarde portable aboutit aussi avec les réseaux créés par Atlas.

## Nouveautés de la 0.69 (expérimentale)

- **Des réponses plus fidèles** : la discussion garde son sujet, les documents hors sujet sont écartés, et les sources citées sont vérifiables. Les brochages des modules ESP32-WROOM-32 et 32E sont contrôlés.
- **Compétences enchaînées** : en Indépendance stricte, Atlas compose jusqu'à huit étapes vérifiées, par exemple « Convertis 0x2A en décimal puis ajoute 5 », et un routeur appris reconnaît ces demandes en français et en anglais.
- **Réponses tirées de ses notes** : synthèse par aspects, comparaison de deux sujets et questions en quatre langues, toujours avec les extraits cités et ce qui manque.
- **Petits réseaux** : ils peuvent s'aider, fusionner, se réduire ou apprendre l'un de l'autre. Un changement n'est gardé que s'il réussit l'examen.
- **Programmes et savoir-faire** : graphes de programmes, projet de trois fichiers et savoir-faire appris par exemples, dans un domaine borné.

Le [menu « Configuration »](docs/MANUEL.md#configuration), arrivé avec la 0.68, règle la puissance d'Atlas et ses horaires.

Voir le [manuel](docs/MANUEL.md#cooperation-native), l'[historique](Atlas_Transfert_Claude/HISTORIQUE.md) et la [note de développement](Atlas_Transfert_Claude/docs_transfert/PLAN_067_AUTONOMIE.md). Les fonctions sans modèle de langage restent bornées et ne le remplacent pas.

## Nouveautés de la 0.66 (expérimentale)

La 0.66.0 réunit les travaux des versions 0.65, 0.65.1 et 0.65.2, qui n'ont pas été publiées à part.

- Réponses sans modèle de langage en Indépendance stricte : recherche sourcée dans les notes, calculs techniques, lecture des fichiers joints et petites fonctions Python vérifiées. Atlas s'abstient quand il ne sait pas.
- « Ses progrès » relie les sources autorisées, les compétences et les réseaux. Les anciennes réussites sont contrôlées à nouveau, et une régression est signalée.
- Cohérence des longues discussions, et moteur Strata facultatif.

- 0.66.1 : la sauvegarde portable retire les anciennes copies de la base devenues inutiles, au lieu de grossir jusqu'au quota.
- Sauvegardes parallèles sur plusieurs disques/NAS, reprise ciblée, historique vérifié, suivi par destination et dans le chat. Option de sauvegarde portable (base, réseaux entraînés, projets, skills, agents, voix) et reprise contrôlée sur un nouveau PC.
- Indication d'apprentissage neuronal fondée sur le fichier installé et les ressources, sans remplacer les badges du catalogue.
- Installation automatique d'une IA locale adaptée ; les anciens alias Atlas restent facultatifs.
- Curseurs de ressources en complément des champs numériques.
- Mini-datacenter : 15 familles d'exercices modulaires, choix de 1 à 1 000 cycles et ×1 à ×10, démarrage automatique à la disponibilité d'un appareil autorisé, progression et reprise d'un réseau.
- Apprentissage autonome : dix nouvelles familles d'exercices calculables par rapport à la 0.64, priorités issues des observations autorisées et corrections approuvées, sans apprendre des réponses non vérifiées.
- Fiches de savoir-faire disponibles pendant la lecture ; entraînement automatique des matières vérifiables prioritaires, y compris les fiches reçues. Bilan d'examens ACEE comparables et révision des compétences. Professeur local déterministe (opt-in).
- Imports locaux Markdown de skills et agents, fidélité de la référence vocale et écoute de l'original, reprise du Studio dans une copie avec tests figés.
- Neural Live : historique de notes, nombre de consultations/solutions neuronales réellement utilisées, mesures de sorties sur un lot, compétences ACEE, activité Guardian et affectations du cluster. Le rendu et les thèmes restent les mêmes. Les résultats neuronaux précalculés et vérifiés sont facultatifs dans le chat.

Les notes de développement [0.65](Atlas_Transfert_Claude/docs_transfert/PLAN_065.md) et [0.66](Atlas_Transfert_Claude/docs_transfert/PLAN_066_COGNITION.md) distinguent les changements réalisés des travaux restant à valider.

## Nouveautés de la 0.64 (expérimentale)

- **Apprendre ensemble** : les PC autorisés échangent réseaux neuronaux, exercices et connaissances, sans doublons. Depuis la 0.75, chaque PC choisit ce qu'il donne et reçoit, et les discussions ne partent plus.
- **Réseau de calcul** : reconnexion automatique, appareils désactivables sans les retirer, et avis des experts des PC reliés.
- **Croissance et Neural Live** : les machines disponibles priorisent les réseaux faibles ; les nouveaux neurones sont visibles. Un agrandissement est activé seulement si son examen local s'améliore.
- **Fiabilité** : les sauvegardes et activations neuronales sont protégées contre les écritures concurrentes ; les résultats invalides ou expirés sont écartés. Les corrections de la 0.63.2 sont conservées.

Le CPU reste utilisable sans carte graphique. NVIDIA peut accélérer PyTorch avec CUDA ; sur AMD sous Windows, le moteur neuronal utilise le CPU lorsque l'accélération n'est pas disponible. L'inférence locale et l'entraînement sont deux fonctions distinctes. Les gains sur des GPU physiques et un parc hétérogène ne sont pas garantis par les tests CPU. Ce réseau ne transforme pas les RAM/VRAM des appareils en mémoire unique et ne rend pas le modèle de chat autonome.

Voir le [manuel](docs/MANUEL.md#savoir-partage), l'[historique](Atlas_Transfert_Claude/HISTORIQUE.md) et les [corrections de fiabilité](Atlas_Transfert_Claude/docs_transfert/FIABILITE_NEURONALE.md).

## Sommaire

- [Installer Atlas](#installer-atlas)
- [Les logiciels installés avec Atlas](#les-logiciels-installés-avec-atlas)
- [Premiers pas](#premiers-pas)
- [Ce qu'Atlas sait faire](#ce-quatlas-sait-faire)
- [Comment Atlas progresse](#comment-atlas-progresse)
- [Tous les écrans et toutes les fonctions](#tous-les-écrans-et-toutes-les-fonctions)
- [Quelle IA pour ton PC ?](#quelle-ia-pour-ton-pc-)
- [Vie privée et sécurité](#vie-privée-et-sécurité)
- [Mettre à jour, sauvegarder, désinstaller](#mettre-à-jour-sauvegarder-désinstaller)
- [Ce qui est vérifié, et ce qui ne l'est pas](#ce-qui-est-vérifié-et-ce-qui-ne-lest-pas)
- [En cas de problème](#en-cas-de-problème)
- [Pour les développeurs](#pour-les-développeurs)
- [Tous les guides](#tous-les-guides)
- [Licences](#licences)

## Installer Atlas

**Il te faut** Windows 10 ou 11 en 64 bits, une connexion Internet pour l'installation, et de la place sur le disque :
de 1 à 20 Go pour la plupart des modèles. Une carte graphique accélère beaucoup les réponses, mais n'est pas obligatoire.

1. Télécharge `Atlas-IA-Setup-<version>.exe` depuis la [dernière version](https://github.com/stefankgeek/atlas-ia/releases/latest).
   Aucun compte GitHub n'est nécessaire.
2. Lance-le. Atlas lui-même ne demande aucun droit administrateur ; KiCad, Tailscale, WSL 2 et Docker, oui.
3. Garde les cases cochées pour tout avoir dès la première fois : Python 3.12, Ollama et une IA adaptée à ton PC, le moteur d'entraînement, la dictée, 7-Zip,
   KiCad, Tailscale, WSL 2 et Docker. Prévois plus de 15 Go à télécharger et environ 30 Go sur le disque. Décoche ce qui ne te sert pas.
   Réponds Oui aux fenêtres d'autorisation de Windows, et redémarre si l'installeur le propose : Atlas se rouvre et termine seul.
4. Ouvre **Atlas IA** depuis le Bureau ou le menu Démarrer.

L'installeur n'est pas signé, donc Windows peut afficher « Windows a protégé votre ordinateur ». Clique sur
« Informations complémentaires », puis « Exécuter quand même ».

**Sans installeur** : télécharge `atlas_v<version>.zip`, décompresse-le, lance `INSTALLER.bat`, puis `DEMARRER.bat`.

## Les logiciels installés avec Atlas

Atlas s'appuie sur des logiciels gratuits. L'installeur les met tous dès la première fois, sauf ceux que tu décoches. **Tout installer** (dans
« Vérifier & réparer » ou « Premiers pas ») ajoute ce qui manque, après un seul accord : winget s'il est présent, sinon l'installateur officiel, dont la signature est vérifiée avant le lancement.
Si Windows doit redémarrer, Atlas se rouvre tout seul ensuite et termine. Restent à toi : les fenêtres d'autorisation de Windows
pour KiCad, Tailscale, WSL 2 et Docker, le contrat de Docker à son premier lancement, la connexion à ton compte Tailscale, et la virtualisation du BIOS si elle est coupée.

| Logiciel | À quoi il sert | Taille | Sans lui |
|---|---|---|---|
| [Python et ses modules](docs/MANUEL.md#logiciel-python) | Fait tourner Atlas, lit et crée PDF, Word, Excel, PowerPoint | environ 30 Mo de modules | Atlas ne démarre pas |
| [Ollama](docs/MANUEL.md#logiciel-ollama) | Moteur qui fait tourner l'IA sur ton PC | environ 1 Go | Seules les IA en ligne répondent |
| [Ton IA locale](docs/MANUEL.md#logiciel-modele) | Le « cerveau », choisi pour la mémoire de ton PC | 1 à 20 Go | Pas d'IA sans Internet |
| [IA de vision](docs/MANUEL.md#logiciel-vision) | Regarde tes images sur ton PC, taille choisie selon le matériel | 1,9 à 6,2 Go | Atlas ne voit pas les images |
| [PyTorch](docs/MANUEL.md#logiciel-pytorch) | Entraînement et réseaux de neurones d'Atlas | 200 Mo à 3 Go | Atlas ne s'entraîne pas |
| [WSL 2](docs/MANUEL.md#wsl) | Petit Linux de Windows, utilisé par Docker | environ 500 Mo | Docker ne démarre pas |
| [Docker Desktop](docs/MANUEL.md#docker-desktop) | Boîtes isolées pour exécuter et tester le code | 600 Mo, puis 2 à 4 Go | Pas de « Exécuter » ni de Studio |
| [Images Docker](docs/MANUEL.md#docker-images) | Python et JavaScript prêts à l'emploi | environ 300 Mo | Premier essai de code plus lent |
| [Whisper](docs/MANUEL.md#logiciel-whisper) | Dictée vocale, sur ton PC | environ 570 Mo | Pas de micro |
| [Navigateur et contrôle du PC](docs/MANUEL.md#logiciel-acces) | Agir sur un site ou dans un logiciel, avec ta permission | environ 50 Mo | Atlas cherche sur le web mais n'agit pas |
| [7-Zip](docs/MANUEL.md#logiciel-7zip) | Archives RAR et 7z, mots de passe compris | 2 Mo | Certaines archives ne s'ouvrent pas |
| [KiCad](docs/MANUEL.md#installer-kicad) | Schémas et cartes de l'Atelier PCB | 1 Go, puis 10 Go sur le disque | Un circuit se prépare, mais ne se fabrique pas |
| [Tailscale](docs/MANUEL.md#logiciel-tailscale) | Atlas depuis ton téléphone | environ 165 Mo | Atlas reste sur le PC |
| [Lecture des scans](docs/MANUEL.md#logiciel-ocr) | Lit le texte des images et des PDF scannés | intégrée à Windows 10 et 11 | Un modèle de vision prend le relais pour les images |

Pour Docker : [le contrat et la licence](docs/MANUEL.md#docker-contrat), [les pannes courantes](docs/MANUEL.md#docker-pannes),
[activer la virtualisation](docs/MANUEL.md#virtualisation) et [le redémarrage pendant l'installation](docs/MANUEL.md#redemarrage-installation).
La [liste complète](docs/MANUEL.md#logiciels-atlas) dit tout ce qu'Atlas télécharge, et
[retirer un logiciel](docs/MANUEL.md#desinstaller-logiciels) explique comment en désinstaller un.

## Premiers pas

Dans **Paramètres**, « Premiers pas » te guide en six étapes : installer une IA, choisir sa liberté de parole, essayer une IA gratuite en ligne, écrire ton objectif, passer
un premier examen et lancer une première leçon. Rien ne démarre sans un clic, et chaque étape peut être passée.

**La mémoire d'Atlas est vide au départ.** L'IA a des connaissances générales, mais elle ne connaît ni toi, ni tes sujets. Donne-lui [tes propres fiches](docs/MANUEL.md#mes-fiches), [des documents](docs/MANUEL.md#importer-documents),
[des sites](docs/MANUEL.md#apprendre-site), [des thèmes à suivre](docs/MANUEL.md#veille) et [des corrections](docs/MANUEL.md#corriger-atlas) : la dernière page du guide y mène.

- **Il manque un composant ?** Ouvre « Vérifier & réparer », puis « Tout installer ». Tu coches ce que tu veux, tu valides une fois.
- **Une question sur un réglage ?** Ouvre « Manuel » et écris-la en français courant. La réponse est immédiate et n'utilise aucun modèle.

![Le manuel intégré](docs/captures/manuel.webp)

## Ce qu'Atlas sait faire

- **Discuter** avec une IA qui tourne sur ton PC, à l'écrit ou à la voix, et chercher sur le web avec ses sources.
- **Agir à ta place** : tu confies un but et un dossier, Atlas travaille étape par étape, puis te rend compte. Tout changement s'annule. Il peut aussi [travailler à heure fixe](docs/MANUEL.md#taches-programmees).
- **Choisir la bonne IA** : un catalogue ouvert sur Hugging Face et Ollama, trié selon ton PC, des IA gardées dans leur format d'origine, et une proposition
  de mise à jour quand elles évoluent.
- **Faire travailler plusieurs IA** : Atlas choisit laquelle répond selon ta demande. Une IA peut préparer, une autre répondre, une troisième relire.
- **Travailler sur tes fichiers** : lire PDF, Word, Excel, PowerPoint, LibreOffice, EPUB, archives, code et images, même scannés, et créer de vrais documents, PDF compris.
- **Créer des pages web soignées** : tu décris, l'IA écrit, Atlas fait le design. Tu retouches ensuite à la souris, et tu télécharges le site.
- **Programmer** : écrire, tester et corriger du code en 18 langages, dans un bac à sable.
- **Se souvenir** de tes préférences, de tes notes et de tes projets.
- **Te laisser la main** : [tout ce qu'Atlas a créé](docs/MANUEL.md#creations) est montré brique par brique. Tu éteins, tu rallumes, tu supprimes ou tu reprends.
- **Se relier à ton quotidien**, si tu l'ouvres : Gmail, Agenda et Drive, un navigateur à part, tes logiciels Windows et ton téléphone.
- **Appeler du renfort**, si tu le veux : IA en ligne gratuites, outils MCP ou autres PC.
- **Expérimenter** : fabriquer une variante d'une IA et la comparer à l'originale sur les mêmes questions.
- **Régler sa puissance** : « Configuration » dose le processeur, la carte graphique et la mémoire, et choisit quand Atlas apprend. « Tout arrêter » coupe tout jusqu'à « Reprendre ».
- **Protéger ton PC** : arrêt si la carte graphique chauffe trop, bouton « Tout arrêter », contrôle de tes appareils, de ton site et de ton code.

![Le catalogue des IA](docs/captures/catalogue.webp)

## Comment Atlas progresse

Sept choses différentes, qu'Atlas ne mélange pas :

| Façon de progresser | Ce qui change | L'IA elle-même change ? |
|---|---|---|
| **Souvenirs** | Tes notes, les pages lues et les leçons sont relues avant de répondre | Non |
| [**Erreurs corrigées**](docs/MANUEL.md#corriger-atlas) | Ta correction devient une fiche, relue quand la question revient, et un exercice refait de temps en temps | Non, sauf si tu choisis « C'est vérifié » puis un entraînement |
| **Skills et agents** | Des méthodes écrites sont ajoutées à la consigne | Non |
| [**Méthodes**](docs/MANUEL.md#avis-travail) | Quand tu dis « Bon résultat » ou « À revoir », Atlas garde la façon de faire ou ta remarque pour un travail proche | Non |
| [**Réflexes**](docs/MANUEL.md#reflexes) | Atlas crée de petits réseaux de neurones à partir de tes corrections et les utilise pour choisir : sujet, prochaine action, travail à surveiller. Un réseau ne sert que s'il bat la méthode habituelle | Non, ils travaillent à côté d'elle |
| [**Petits réseaux**](docs/MANUEL.md#ia-se-developpe) | Ils naissent, gagnent des neurones, se relient entre eux et s'inventent des exercices. Un changement n'est gardé que si l'examen ne baisse pas | Non. L'un d'eux reconnaît les calculs que tu demandes, et une formule répond |
| **Neurones de l'IA** | Un entraînement, un mélange ou un allégement crée une variante, notée avant d'être utilisée | Oui |
| **Nouvelle IA** | Tu installes un modèle plus récent, souvent le progrès le plus net | Remplacée |

## Tous les écrans et toutes les fonctions

Le menu a huit entrées, et cette page suit le même ordre. [Où se trouve chaque outil ?](docs/MANUEL.md#menu) dit quoi ouvrir. Les outils avancés sont rangés sous
« Plus d'outils » ; le Mode expert les montre tout le temps. Chaque lien mène à la fiche du [manuel complet](docs/MANUEL.md) : à quoi ça sert, comment régler, un exemple
et le plus souvent une capture. Les captures montrent des données d'exemple, pas de vrais résultats.

| Entrée du menu | Ce que tu y trouves |
|---|---|
| [**Assistant**](#assistant) | [Le chat](#le-chat) · [Confier un travail](#confier-un-travail) · [Tâches programmées](#tâches-programmées) · [Projets](#projets) · [Studio autonome](#studio-autonome) · [Atelier PCB](#atelier-pcb) · [Savoir technique](#savoir-technique) · [Explorateur web, apprentissage web et « Apprendre un site »](#explorateur-web-et-apprentissage-web) · [Skills et agents](#skills-et-agents) · [Plugins](#plugins) · [Connecteurs](#connecteurs) · [Accès d'Atlas](#accès-datlas) · [Direction d'Atlas](#direction-datlas) |
| [**Mes IA et Catalogue IA**](#mes-ia-et-catalogue-ia) | [Modèles et moteur local](#modèles-et-moteur-local) · [IA en ligne](#ia-en-ligne) |
| [**Créations d'Atlas**](#créations-datlas) | Voir, éteindre ou supprimer ce qu'Atlas a créé |
| [**Apprentissage**](#apprentissage) | [Mémoire personnelle et mémoire locale](#mémoire-personnelle-et-mémoire-locale) · [Mode Professeur et Examen](#mode-professeur-et-examen) · [Tableau de notes](#tableau-de-notes) · [Réflexes](#réflexes) · [Atlas-MoE & évolution : entraîner ton modèle](#atlas-moe--évolution--entraîner-ton-modèle) |
| [**Appareils connectés**](#appareils-connectés) | [Mini-datacenter](#mini-datacenter) · [Mon téléphone](#mon-téléphone) · [Disques & NAS](#disques--nas) · [Plusieurs machines](#plusieurs-machines) |
| [**Laboratoire IA**](#laboratoire-ia) | [Laboratoire neuronal](#laboratoire-neuronal) · [Labo sécurité](#labo-sécurité) · [Intelligence évolutive](#intelligence-évolutive) |
| [**Paramètres**](#paramètres) | [Entretien et aide](#entretien-et-aide) |

### Assistant

*Discuter, créer, chercher.*

#### Le chat

Tu écris en bas de l'écran. Entrée envoie, Maj+Entrée va à la ligne, Échap arrête la réponse.

| Fonction | Ce qu'elle fait |
|---|---|
| [Question](docs/MANUEL.md#poser-question) | La réponse s'écrit en direct, jusqu'au bout même sur plusieurs milliers de lignes. Tu peux modifier ta question ou régénérer la dernière réponse. |
| [Calcul direct](docs/MANUEL.md#calcul-direct) | `= 1250*1.2` donne le résultat exact, sans IA. |
| [Modèle](docs/MANUEL.md#modele-chat) | Choisit l'IA qui répond. « Automatique » prend le meilleur modèle installé qui tient dans ton PC. |
| [Options du message](docs/MANUEL.md#options-message) | Un bouton montre ou cache tous les réglages ci-dessous. Cachés, ils restent actifs, et ce que tu as changé est écrit à côté. |
| [Mode](docs/MANUEL.md#mode-chat) | « Généraliste » pour tout, « Développeur » pour le code. |
| [Style](docs/MANUEL.md#style-reponse) | Normal, Concis, Détaillé, Pédagogue, Formel ou Personnalisé. |
| [Cohérence des discussions](docs/MANUEL.md#coherence-discussion) | Contexte structuré, rappel et relecture locale facultative. |
| [Agent et Skills](docs/MANUEL.md#agent-chat) | Ajoute un spécialiste ou une méthode à la consigne, tout seul ou selon ton choix. |
| [Internet](docs/MANUEL.md#internet-chat) | Automatique, Forcé, Désactivé, ou Approfondie : jusqu'à 12 pages lues, puis un rapport avec ses sources. |
| [Vraies photos et brochages](docs/MANUEL.md#photo-originale) | Atlas affiche l'image d'origine avec son lien, ou dit qu'il n'a rien trouvé. Les broches des ESP32-WROOM-32 et 32E sont comparées à un tableau vérifié. |
| [Documents cités](docs/MANUEL.md#documents-cites) | [M1] vient de ta mémoire, [S1] du web : le titre est sous la réponse, et un numéro inventé est signalé. |
| [Réflexion](docs/MANUEL.md#reflexion) | Le modèle réfléchit avant de répondre : plus lent, meilleur sur les questions difficiles. |
| [Réflexion automatique](docs/MANUEL.md#reflexion-automatique) | Allumée seulement quand la question est difficile, ou quand tu dis qu'il a mal compris. |
| [Quand il répond à côté](docs/MANUEL.md#comprendre-demande) | Il garde ta demande et le début de la discussion en tête, consulte son manuel et repart de ta question si tu le corriges. Si tu trouves son code trop simplifié, il relit ton projet joint. Une réponse partie dans une autre langue est refaite en français. |
| [Corriger Atlas](docs/MANUEL.md#corriger-atlas) | Donne la bonne réponse dans la discussion : il en fait une fiche, relue la prochaine fois, et un exercice. |
| [Retiens-le](docs/MANUEL.md#retiens-le) | Garde la bonne réponse après une correction, pour les prochaines fois et pour l'entraînement. |
| [Mémoire](docs/MANUEL.md#memoire-chat) | Cherche dans tes notes et documents les passages utiles. |
| [Niveau](docs/MANUEL.md#non-censure) | Normal, Non censuré ou Extrême. Les deux derniers utilisent un modèle local sans refus, adapté à ton PC et téléchargé avec ton accord. Si une IA plus forte tient sur ton PC, le bandeau la propose sans l'imposer. Retour à Normal à chaque ouverture. |
| [Plugins](docs/MANUEL.md#connecteurs-chat) | Laisse l'IA utiliser tes plugins et tes connecteurs allumés, quand ils sont utiles. |
| [Experts réseau](docs/MANUEL.md#experts-reseau) | Demande l'avis des autres PC que tu as inscrits. |
| [Travail à plusieurs](docs/MANUEL.md#travail-a-plusieurs) | Une IA prépare, une autre répond, une troisième relit. Un petit programme est essayé dans Docker, puis corrigé. |
| [Joindre un fichier](docs/MANUEL.md#joindre-fichier) | Glisse un PDF, un Word, un Excel, un PowerPoint, une archive, du code ou une image sur le chat, ou colle une capture : une miniature montre le contenu de chacun, et reste dans la conversation. Atlas le relit quand tu en reparles plus loin. 25 Mo maximum chacun. Les totaux des tableaux sont calculés par Atlas. |
| [Joindre un dossier](docs/MANUEL.md#joindre-dossier) | Un dossier entier avec ses sous-dossiers, par son bouton ou glissé sur le chat. L'IA voit l'arborescence et lit les fichiers utiles à ta demande. Ton dossier d'origine n'est pas modifié. |
| [Dossier complet en .zip](docs/MANUEL.md#dossier-complet) | Atlas rend tout le projet avec son arborescence : fichiers changés à leur place, tous les autres intacts. |
| [Formats lus et créés](docs/MANUEL.md#formats-fichiers) | PDF, Office, LibreOffice, RTF, EPUB, ZIP, 7z, TAR. Les RAR sont lus ; en créer demande WinRAR. Les anciens `.doc` et `.ppt` demandent LibreOffice. |
| [Télécharger](docs/MANUEL.md#telecharger) | Chaque fichier s'enregistre tel quel ou compressé : 7z par défaut, ZIP, ou RAR si WinRAR est installé. Le dossier se choisit au moment du téléchargement. |
| [Dossier des téléchargements](docs/MANUEL.md#telechargements-reglages) | Paramètres, « Téléchargements » : format et dossier de départ, Téléchargements de Windows par défaut. |
| [Créer un document](docs/MANUEL.md#creer-document) | « Fais-moi un PDF… » : Atlas fabrique le vrai fichier et t'en montre une miniature. « Exporter en PDF » marche sous chaque réponse, « Télécharger le dossier » dès qu'il y a plusieurs fichiers. |
| [Fichier protégé](docs/MANUEL.md#fichier-protege) | Atlas demande le mot de passe d'un PDF ou d'une archive, s'en sert une fois et l'oublie. |
| [Images](docs/MANUEL.md#images-vision) | Un modèle « Vision » regarde photos et captures d'écran, sur ton PC. « Tout installer » l'ajoute ; s'il manque, Atlas le propose en un clic. |
| [Retenir une image](docs/MANUEL.md#retenir-image) | Garde le texte que tu as vérifié. Sans ce clic, Atlas ne retient rien de sa réponse sur l'image. |
| [Dictée](docs/MANUEL.md#dicter) | Ta parole transcrite sur ton PC. S'installe en option. |
| [Belles voix](docs/MANUEL.md#belles-voix) | « Lire » lit une réponse avec les voix de Windows, ou une voix plus naturelle à installer : Kokoro (0,4 Go, sur le processeur) ou Qwen3-TTS (2,3 Go, sur la carte graphique). |
| [Changer de voix](docs/MANUEL.md#changer-voix) | Une seule famille installée à la fois : la nouvelle remplace l'ancienne, supprimée seulement quand la nouvelle est essayée. |
| [Ma voix](docs/MANUEL.md#ma-voix) | Qwen3-TTS peut lire avec un timbre proche du tien. L'enregistrement reste sur ton PC et s'efface d'un bouton. |
| [Code à droite](docs/MANUEL.md#code-a-droite) | « Ouvrir à droite » affiche un bloc de code en grand à côté de la discussion : lignes numérotées, couleurs, versions, « Exécuter », copie et téléchargement. |
| [Aperçu](docs/MANUEL.md#apercu-artefact) | Affiche à droite une page web, un dessin SVG ou un schéma Mermaid, dans un cadre isolé. |
| [Belles pages web](docs/MANUEL.md#page-web) | « Crée une page web pour… » : l'IA écrit le contenu, Atlas ajoute le design et propose trois versions. Polices, icônes et dessins sont écrits dans la page : rien n'est chargé sur Internet. |
| [Style et couleurs](docs/MANUEL.md#page-style) | 18 styles, clair et sombre, polices, fond, animations, couleurs tirées d'un logo ou d'une photo, sans relancer l'IA. |
| [Ambiance d'un site](docs/MANUEL.md#page-ambiance) | Reprend les couleurs et les formes d'un site que tu aimes, sans copier ses textes ni ses images. |
| [Retoucher à la souris](docs/MANUEL.md#page-retoucher) | Clique dans la page pour changer un texte, une photo, une couleur ou l'ordre. Chaque geste s'annule. |
| [Contrôle de la page](docs/MANUEL.md#page-controle) | Contraste, débordements et textes à compléter, sur téléphone et sur ordinateur. « Corriger » règle l'essentiel sans IA. |
| [Site de plusieurs pages](docs/MANUEL.md#page-site) | 13 blocs prêts (galerie, tarifs, avis, questions, formulaire…), pages avec menu commun, et le site complet à télécharger. |
| [Mes fichiers](docs/MANUEL.md#mes-fichiers) | Les documents créés par Atlas (PDF, `.docx`, `.xlsx`, `.pptx`, archives, code) vont dans `Documents\Atlas`. L'ancienne version est gardée. Un ou plusieurs se téléchargent ensemble, compressés ou non. |
| [Recherche](docs/MANUEL.md#retrouver-conversation) | Fouille les titres et les messages de toutes les conversations. |
| [Exporter, supprimer](docs/MANUEL.md#exporter-conversation) | Enregistre une conversation en fichier texte, ou l'efface définitivement. |
| [Partager](docs/MANUEL.md#partager-conversation) | Fabrique une page web à envoyer toi-même. Atlas ne met rien en ligne. |
| [Conversation éphémère](docs/MANUEL.md#conversation-ephemere) | Rien n'est écrit sur le disque ni appris. Elle disparaît quand tu fermes Atlas. |
| [Corriger le sujet](docs/MANUEL.md#corriger-sujet) | Sous une réponse, dis à Atlas s'il a mal reconnu le sujet. Il apprend de cette correction. |

Atlas dessine aussi des graphiques en barres, en courbes ou en camembert, et affiche les formules mathématiques. « Exécuter », sur un bloc de code,
le lance dans Docker.

#### Confier un travail

Dans le chat, Atlas répond. Ici, il agit : il lit, trie, calcule, écrit des fichiers et contrôle son résultat. La réussite dépend de ton IA : une petite se perd vite.

| Fonction | Ce qu'elle fait |
|---|---|
| [Donner un but](docs/MANUEL.md#confier-travail) | Un résultat à atteindre et, si besoin, un dossier. Atlas n'en sort jamais, sauf par une commande que tu as autorisée. |
| [Coder dans un dossier](docs/MANUEL.md#coder-dossier) | Atlas cherche dans le code, le modifie, lance les tests et se corrige. Il montre chaque commande et attend ton accord. |
| [Continuer la conversation](docs/MANUEL.md#continuer-travail) | Une précision pendant le travail, ou une nouvelle demande quand il est fini, dans le même dossier. |
| [Avant et après](docs/MANUEL.md#avant-apres) | Les lignes retirées et ajoutées dans chaque fichier. |
| [Le programme d'Atlas](docs/MANUEL.md#programme-atlas) | Atlas modifie une copie de son propre programme, la teste et te laisse l'essayer. |
| [Installer ta version](docs/MANUEL.md#programme-installer) | Toi seul l'installes, au prochain démarrage, avec sauvegarde et retour à la version officielle. |
| [Droits](docs/MANUEL.md#droits-travail) | Une case par possibilité, pour ce travail seulement. Envoyer, acheter ou publier demande ton accord à chaque fois. |
| [Choisir l'agent](docs/MANUEL.md#agent-travail) | Un de tes agents fait le travail, avec sa méthode, son IA et ses droits maximum. Aussi dans les tâches programmées. |
| [Sur un autre PC](docs/MANUEL.md#travail-distance) | L'Atlas d'un PC relié fait le travail, avec ses propres accès. À permettre sur ce PC-là. |
| [Plan](docs/MANUEL.md#plan-travail) | Atlas montre ses étapes, que tu peux corriger avant le départ. |
| [À blanc](docs/MANUEL.md#travail-a-blanc) | Atlas montre ce qu'il ferait, sans changer un fichier. |
| [Suivre, arrêter, annuler](docs/MANUEL.md#suivre-travail) | Le journal de chaque action. « Annuler les changements » remet le dossier comme avant. |
| [Bon résultat, À revoir](docs/MANUEL.md#avis-travail) | Ton avis devient une méthode, relue pour un travail proche. |
| [Réglages](docs/MANUEL.md#reglages-agent) | Limites d'actions et de temps, accord avant chaque modification, reprise après une coupure. |

![Un travail confié à Atlas](docs/captures/agent.webp)

#### Tâches programmées

Atlas doit être ouvert à l'heure prévue. Dans le chat, « Chaque lundi à 9 h, résume… » prépare la tâche, et tu confirmes.

| Fonction | Ce qu'elle fait |
|---|---|
| [Programmer](docs/MANUEL.md#taches-programmees) | Un travail qui part tout seul, avec ses propres droits. |
| [Quand](docs/MANUEL.md#tache-quand) | Tous les jours, certains jours, toutes les x heures ou une fois. Rattrapage si le PC était éteint. |
| [Rappel](docs/MANUEL.md#tache-rappel) | Une phrase à te rappeler, sans travail. |
| [Résultats et remarques](docs/MANUEL.md#suivre-tache) | Ta remarque est relue la fois suivante. |
| [Notifications](docs/MANUEL.md#notifications) | Windows te prévient quand c'est fini ou quand Atlas t'attend. |

#### Projets

Un projet réunit des conversations qui partagent les mêmes consignes et les mêmes fichiers.

| Fonction | Ce qu'elle fait |
|---|---|
| [Réglages](docs/MANUEL.md#projet-reglages) | Nom, instructions ajoutées à chaque conversation, modèle, mode, Internet et agent par défaut. |
| [Connaissances](docs/MANUEL.md#projet-fichiers) | Des fichiers dont Atlas donne les passages utiles au modèle. |
| [Mémoire du projet](docs/MANUEL.md#projet-memoire) | Un résumé des décisions prises, que tu peux corriger. |
| [Exporter, importer, archiver](docs/MANUEL.md#projet-exporter) | Le projet entier dans un `.zip`, pour le garder ou l'ouvrir sur un autre PC. |

#### Studio autonome

Tu décris un programme. Atlas écrit les tests, puis le code, l'exécute et corrige ses erreurs. Des tests réussis ne prouvent pas que le programme est parfait.

| Fonction | Ce qu'elle fait |
|---|---|
| [Créer un programme](docs/MANUEL.md#studio-projet) | Cahier des charges, langage et nombre d'essais. |
| [Corriger un code](docs/MANUEL.md#studio-corriger) | Part de ton fichier et, si tu veux, de tes propres tests. |
| [Avis d'autres PC](docs/MANUEL.md#studio-options) | Envoie le cahier des charges, et le code si tu l'autorises, à tes PC inscrits. |
| [Bibliothèques externes](docs/MANUEL.md#studio-bibliotheques) | Permet des paquets Python et JavaScript approuvés. |
| [Projets réalisés](docs/MANUEL.md#studio-resultats) | Relis les fichiers et les tests, ou télécharge le projet, compressé ou non. |
| [Docker](docs/MANUEL.md#docker) | Le bac à sable sans Internet où tourne le code. Sans lui, le chat marche, pas le Studio. |

**18 langages exécutés** : Python, JavaScript, TypeScript, C, C++, Rust, Go, Java, Ruby, PHP, Haskell, Dart, Swift, Bash, Perl, Julia, Elixir et R.

![Le Studio autonome](docs/captures/studio.webp)

#### Atelier PCB

Tu décris un circuit. Ton IA locale choisit les composants et les relie, puis [KiCad](https://www.kicad.org) dessine le schéma, simule, trace les pistes et contrôle la carte.
Tout se passe sur ton PC. Atlas ne commande rien.

| Fonction | Ce qu'elle fait |
|---|---|
| [Dans la discussion](docs/MANUEL.md#pcb-discussion) | « Crée un PCB avec un ESP32 et un relais » : circuit, simulation, carte et fichiers arrivent dans la réponse. Un changement se demande de la même façon. |
| [Créer une carte](docs/MANUEL.md#atelier-pcb) | Depuis une phrase, ou l'un des 12 circuits modèles déjà vérifiés : Arduino Nano et Uno, ESP32, Raspberry Pi et Pico, relais, moteurs, alimentations. |
| [Installer KiCad](docs/MANUEL.md#installer-kicad) | En un clic : 1 Go à télécharger, 10 Go sur le disque. |
| [Partir d'une image](docs/MANUEL.md#pcb-image) | Une IA qui voit recopie un schéma. C'est un brouillon : tu dois le comparer avant de fabriquer. |
| [Corriger](docs/MANUEL.md#pcb-corriger) | Change un composant ou un fil toi-même, ou demande-le à l'IA. Atlas refait ses vérifications. |
| [Trouver un composant](docs/MANUEL.md#pcb-bibliotheque) | Plus de 20 000 composants des bibliothèques de KiCad, en plus de la soixantaine qu'Atlas connaît bien. Pour ceux-là, compare avec la notice : Atlas ne connaît pas leurs limites. |
| [Catalogue du commerce](docs/MANUEL.md#pcb-catalogue) | Facultatif, 520 Mo : plus de 600 000 composants en stock chez JLCPCB, avec prix et notices, cherchés sur ton PC. |
| [Pièces et prix](docs/MANUEL.md#pcb-acheter) | Une référence en stock pour chaque pièce de ta carte, le boîtier comparé, le prix estimé. Atlas ne commande rien. |
| [Simuler](docs/MANUEL.md#pcb-simulation) | Le circuit animé : LED, relais, moteurs, boutons, lumière. Tu règles l'essai et les sorties de la carte programmable. |
| [Des pièces comme en vrai](docs/MANUEL.md#pcb-realiste) | L'essai est refait avec des pièces dans leurs tolérances, une pile qui faiblit, un moteur qui force au démarrage et une bobine qui rend son énergie. |
| [Programme Arduino, Pico ou ESP32](docs/MANUEL.md#pcb-programme) | Uno, Nano, ATmega328P, Raspberry Pi Pico et ESP32 : ton vrai programme est exécuté avec le circuit, avec sa console série. Ton IA peut l'écrire, et les erreurs sont expliquées en français. Outils à télécharger : 60 Mo pour Arduino, 140 Mo pour le Pico, 514 Mo pour l'ESP32. Sans Wi-Fi ni Bluetooth. |
| [Fichiers Gerber](docs/MANUEL.md#pcb-gerber) | Le ZIP pour le fabricant, le schéma en PDF, la liste des composants et le projet KiCad. Aucun Gerber tant que KiCad trouve une erreur. |
| [230 V et lithium](docs/MANUEL.md#pcb-danger) | Atlas refuse une carte alimentée par la prise, une puce qui reçoit trop de volts ou un régulateur trop chargé. Pour le reste, un avertissement, puis ton accord. |

![Un circuit créé dans la discussion](docs/captures/pcb-discussion.webp)

![L'Atelier PCB](docs/captures/atelier-pcb.webp)

#### Savoir technique

Pannes, mesures, réparations et pièces de remplacement. Quand ta question parle d'une panne ou d'électronique, et seulement dans ce cas, Atlas donne à l'IA les fiches utiles, affiche les dangers avant la réponse et les liens dessous.

| Fonction | Ce qu'elle fait |
|---|---|
| [75 fiches de dépannage](docs/MANUEL.md#savoir-technique) | Déjà dans Atlas, avec leurs sources : sécurité, mesures, consoles, PC, téléphones, appareils de la maison, Arduino, ESP32, Raspberry Pi. |
| [Diagnostic pas à pas](docs/MANUEL.md#diagnostic-console) | Une question à la fois, tes mesures au multimètre comprises, jusqu'à la pièce à contrôler : PlayStation, Xbox, Switch, 3DS, Steam Deck, manettes, consoles rétro. |
| [18 bibliothèques à télécharger](docs/MANUEL.md#savoir-bibliotheques) | iFixit, Electronics Stack Exchange, cours LibreTexts… De 20 Mo à 4,3 Go chacune, lues ensuite sans Internet. |
| [20 sites à connaître](docs/MANUEL.md#savoir-sites) | En plusieurs langues, avec un bouton pour les faire apprendre à Atlas. |

Ces conseils ne remplacent ni la notice de l'appareil, ni un professionnel : le 220 V et un condensateur chargé peuvent tuer.

![Le Savoir technique](docs/captures/savoir-technique.webp)

#### Explorateur web et apprentissage web

L'**apprentissage web** (la veille) étudie tes thèmes dans une liste de sites : pages entières, liens utiles, schémas et photos, puis fiches de savoir-faire. L'**explorateur** choisit lui-même ses recherches et rédige des notes.
Ils ne font que lire, et seulement quand Atlas est ouvert.

**Apprendre un site** lit un seul site en entier et en tire des fiches de savoir-faire. Tu colles un lien, et Atlas n'en sort jamais.

| Fonction | Ce qu'elle fait |
|---|---|
| [Apprendre un site entier](docs/MANUEL.md#apprendre-site) | Rubriques, discussions, tutoriels, cours, PDF, schémas et photos d'un forum ou d'un cours en ligne. |
| [Suivre la lecture](docs/MANUEL.md#apprendre-site-suivi) | Pages apprises, temps restant, pause, reprise après un redémarrage, conclusion et fiches. |
| [Régler la lecture](docs/MANUEL.md#apprendre-site-reglages) | Nombre de pages, images, et heures de travail, par exemple la nuit. |
| [Lancer une exploration](docs/MANUEL.md#explorateur-lancer) | Un sujet, ou tes objectifs, puis une note par page utile et une synthèse. |
| [Fiches et skills avec leurs sources](docs/MANUEL.md#explorateur-fiches) | « Apprends sur Internet comment… » : une fiche où chaque point cite sa page, et un skill si deux sites décrivent une méthode. |
| [Explorer régulièrement](docs/MANUEL.md#explorateur-horaires) | Fréquence, heures permises et accord avant chaque départ. Coupé au départ. |
| [Sites permis et interdits](docs/MANUEL.md#explorateur-sites) | Tout le web public, ou seulement ta liste. |
| [Nombre de pages](docs/MANUEL.md#explorateur-pages) | Une limite par exploration et une par jour. |
| [Veille](docs/MANUEL.md#veille) | Tes thèmes et tes sites de confiance, avec des packs de documentation par langage. |
| [Lecture approfondie](docs/MANUEL.md#veille-profonde) | L'IA locale suit les liens qui parlent de ton thème, sans quitter le site, regarde les images et écrit des fiches. |
| [Suivre la veille](docs/MANUEL.md#veille-suivi) | Ce qu'Atlas étudie, ses fiches, un bouton pour tout arrêter et un autre pour lire un site de ta liste en entier. |
| [Rythme de la veille](docs/MANUEL.md#veille-rythme) | Intervalle et nombre de pages, ou un cycle immédiat. |

![Apprendre un site entier](docs/captures/apprendre-un-site.webp)

#### Skills et agents

Un **skill** est une méthode, un **agent** est un spécialiste. Atlas en fournit 6 et 12, et n'utilise que ceux qui sont activés.
Pour créer les tiens, écris « Crée un agent qui relit mes devis » dans la discussion : Atlas rédige la fiche et un clic l'ajoute.

| Fonction | Ce qu'elle fait |
|---|---|
| [Trouver et activer](docs/MANUEL.md#skills-activer) | Cherche dans la bibliothèque et active ce qui te sert, ou toute la liste d'un coup. |
| [Faire relire skills et agents](docs/MANUEL.md#relire-fiches) | Ton IA locale lit toutes les fiches de la liste et dit lesquelles sont conseillées, à vérifier ou déconseillées. Tu allumes ou éteins ensuite d'un clic. |
| [Créer dans la discussion](docs/MANUEL.md#creer-discussion) | Une phrase, puis « Ajouter à Atlas ». Une bonne réponse devient aussi un skill en un clic. |
| [Demander à Atlas](docs/MANUEL.md#demander-skill) | La même chose depuis la fenêtre « Skills & agents ». |
| [Écrire soi-même](docs/MANUEL.md#skill-creer) | Un formulaire guidé, avec des modèles prêts à remplir. |
| [Essayer](docs/MANUEL.md#essayer-fiche) | Ton IA répond avec la fiche, sans rien enregistrer. |
| [Depuis un fichier](docs/MANUEL.md#fiche-fichier) | Glisse un `.md` ou un `.zip`. Tout arrive éteint, sans programme. |
| [Skills, IA et droits d'un agent](docs/MANUEL.md#creer-agent) | Un plafond : un agent ne peut jamais s'ajouter un droit. |
| [Évolution autonome](docs/MANUEL.md#evolution-skills) | Ce qu'Atlas crée de lui-même : Proposer, Semi-auto ou Auto. Chaque version est gardée. |
| [Skills d'un projet](docs/MANUEL.md#proposer-skills-projet) | Regarde un dossier et propose ce qui lui convient. |
| [Choix automatique](docs/MANUEL.md#choix-automatique) | Atlas choisit seul à chaque message, dit pourquoi, et retient tes « Bon choix » et « Mauvais choix ». |
| [Indexer](docs/MANUEL.md#index-skills) | Une petite IA locale compare le sens des fiches : une fiche en anglais répond à une demande en français. |
| [Import GitHub](docs/MANUEL.md#skills-github) | Copie les textes de skills publics sous licence libre, jamais leurs programmes. |

#### Plugins

| Fonction | Ce qu'elle fait |
|---|---|
| [Mes plugins](docs/MANUEL.md#plugins) | Allumer, éteindre, mettre à jour, revenir en arrière ou retirer, avec l'état réel de chacun. |
| [Découvrir](docs/MANUEL.md#plugins-decouvrir) | Plus de 400 plugins dans 25 domaines, avec éditeur, version, compte demandé et ce qui est vérifié ou non. |
| [Ajouter](docs/MANUEL.md#plugins-ajouter) | Un plugin à toi, au format Claude ou Codex : `.zip`, dossier du PC ou du NAS, adresse GitHub. |
| [Dans la discussion](docs/MANUEL.md#plugins-chat) | Atlas propose le plugin utile, montre lequel a servi, et garde un savoir-faire si tu confirmes la réussite. |

#### Connecteurs

| Fonction | Ce qu'elle fait |
|---|---|
| [Ajouter](docs/MANUEL.md#connecteurs-ajouter) | Donne un outil MCP à ton IA : fichiers, page web, Git, heure… Node.js ou uv est nécessaire pour les connecteurs officiels. |
| [Règles](docs/MANUEL.md#connecteurs-regles) | Pour chaque outil : Demander, Toujours autoriser ou Désactivé. |
| [Connecteur en ligne](docs/MANUEL.md#connecteur-en-ligne) | Relie un service par son adresse `https`, avec une clé ou une connexion dans ton navigateur. |
| [Packs](docs/MANUEL.md#packs) | Un fichier `.zip` qui réunit skills, agents et connecteurs. Rien n'est activé sans toi. |

#### Accès d'Atlas

Tout est fermé au départ, et Atlas ne peut rien ouvrir lui-même. [Ce que cet écran réunit](docs/MANUEL.md#acces-atlas). « Accès total » ouvre [tous les disques du PC](docs/MANUEL.md#acces-total), avec [cinq protections](docs/MANUEL.md#protections-pc).

| Fonction | Ce qu'elle fait |
|---|---|
| [Relier Google](docs/MANUEL.md#relier-google) | Lire Gmail, Agenda et Drive, avec une clé gratuite créée par toi. Compte dix minutes la première fois. |
| [Écrire dans Google](docs/MANUEL.md#ecrire-google) | Brouillon, mail, rendez-vous ou fichier, montré avant chaque envoi. |
| [Navigateur d'Atlas](docs/MANUEL.md#navigateur-atlas) | Une fenêtre à part, seulement sur les sites de ta liste. |
| [Logiciels du PC](docs/MANUEL.md#logiciels-pc) | Lire une fenêtre, cliquer et écrire, dans les logiciels que tu permets, ou tous d'un coup. Échap, tenue une demi-seconde, l'arrête. Windows seulement. |
| [Voir l'écran](docs/MANUEL.md#voir-ecran) | Une IA locale regarde l'image de la fenêtre et vise avec la souris. Plus lent et moins sûr. |
| [Jeux vidéo](docs/MANUEL.md#jeux-video) | Touches tenues et partie suivie image par image, dans un logiciel marqué « Jeu ». |

#### Direction d'Atlas

Tu écris ici ce que ton IA locale doit devenir. Elle relit ce texte avant de répondre. Un petit modèle peut quand même oublier une règle.

| Fonction | Ce qu'elle fait |
|---|---|
| [Appliquer](docs/MANUEL.md#direction-activer) | Active ou suspend toute la direction. |
| [Mission](docs/MANUEL.md#mission) | Une ou deux phrases sur ce qu'elle doit devenir. |
| [Objectifs](docs/MANUEL.md#objectifs) | Ce qu'elle doit savoir faire. Le Professeur et l'Explorateur y prennent leurs sujets. |
| [Règles](docs/MANUEL.md#regles) | « Toujours » ou « Jamais », à suspendre d'un clic. |
| [Caractère](docs/MANUEL.md#caractere) | Ton, longueur et franchise. |
| [Autonomie](docs/MANUEL.md#autonomie-skills) | Dit si Atlas peut activer sans toi les skills qu'il écrit de lui-même. |
| [IA en ligne](docs/MANUEL.md#direction-en-ligne) | Envoie ou non ta direction aux IA en ligne. Décoché au départ. |
| [Essayer et historique](docs/MANUEL.md#direction-essayer) | Compare les réponses sans et avec ta direction, et reprend une des 100 dernières versions. |

### Mes IA et Catalogue IA

*Choisir, installer et comparer les IA.*

#### Modèles et moteur local

Menus « Mes IA installées », « Catalogue IA » et « Diagnostics & modèles ».

| Fonction | Ce qu'elle fait |
|---|---|
| [Mes IA installées](docs/MANUEL.md#mes-ia) | La taille de chaque IA et celle qui est en mémoire. La disquette en installe une autre, l'essaie, puis la choisit dans le chat. « Tester » vérifie qu'une IA répond et mesure sa vitesse. |
| [Retrouver mes IA sur un nouveau PC](docs/MANUEL.md#ia-nouveau-pc) | Chaque PC garde ses propres IA : comment remettre l'IA « Atlas », l'IA sans refus et tes discussions. |
| [Copier une IA depuis un autre PC](docs/MANUEL.md#ia-autres-pc) | Une IA d'un PC relié arrive ici par la liaison chiffrée, sans la télécharger de nouveau. Coupé au départ. |
| [IA par défaut](docs/MANUEL.md#ia-par-defaut) | L'IA qui répond à chaque ouverture d'Atlas. |
| [Qui fait quoi](docs/MANUEL.md#qui-fait-quoi) | Atlas reconnaît le sujet de ta demande et prend l'IA installée la mieux placée. |
| [Une IA par sujet](docs/MANUEL.md#ia-par-sujet) | Choisis toi-même l'IA du code, de l'électronique, des traductions ou des images. |
| [Comparer deux IA](docs/MANUEL.md#comparer-ia) | La même question posée à deux IA installées, avec leurs vitesses. |
| [Supprimer une IA](docs/MANUEL.md#supprimer-ia) | La poubelle rouge libère la place sur le disque, après une question. |
| [Catalogue](docs/MANUEL.md#catalogue) | Une sélection d'IA récentes, en vert, orange ou rouge selon ton PC. |
| [Toute petite IA](docs/MANUEL.md#petite-ia) | Atlas lui donne des consignes courtes : les longues lui font perdre le fil. |
| [La meilleure IA pour mon PC](docs/MANUEL.md#meilleure-ia) | Trois modes : Économique, Équilibré, Performance maximale. |
| [Chercher une autre IA](docs/MANUEL.md#chercher-ia) | Cherche sur Hugging Face, montre les tailles et la version conseillée. |
| [Ajouter une source](docs/MANUEL.md#sources-ia) | Un éditeur, un dépôt Hugging Face ou une IA d'Ollama. |
| [Second moteur](docs/MANUEL.md#second-moteur) | llama.cpp fait tourner les IA qu'Ollama ne sait pas installer, comme Qwen4. Atlas l'installe tout seul. |
| [Une IA déjà sur un disque](docs/MANUEL.md#ajouter-gguf) | Utilise un fichier GGUF là où il est : autre disque, NAS ou LM Studio. |
| [Mettre à jour mes IA](docs/MANUEL.md#maj-ia) | Atlas signale les nouvelles versions et les IA plus récentes. Tu décides, et l'ancienne revient si la nouvelle échoue. |
| [Fichiers d'origine](docs/MANUEL.md#fichiers-origine) | Range chaque IA sous son vrai nom, au format GGUF, dans ton dossier. |
| [Moteur Ollama](docs/MANUEL.md#moteur-ollama) | Le programme qui fait tourner les IA. Atlas lance le sien, sur le port 11435, et le ferme avec lui. |
| [Matériel détecté](docs/MANUEL.md#materiel-detecte) | Mémoire, processeur et carte graphique lus sur ton PC. |
| [Carte graphique](docs/MANUEL.md#carte-graphique) | Choisit la carte à utiliser, ou le processeur seul. |
| [Vulkan ou ROCm](docs/MANUEL.md#moteur-amd) | Deux façons de faire calculer une carte AMD. |
| [Économie de mémoire](docs/MANUEL.md#economie-vram) | Range la conversation de façon plus compacte dans la carte. |
| [Vitesse](docs/MANUEL.md#mesurer-vitesse) | Mesure le modèle choisi, en tokens par seconde. |
| [Modèle précis](docs/MANUEL.md#installer-par-nom) | Télécharge un modèle que tu connais déjà. |
| [Contexte maximal](docs/MANUEL.md#contexte) | La quantité de texte que le modèle garde sous les yeux. |
| [Bits](docs/MANUEL.md#bits-ia) | La précision de l'IA. Atlas dit si ta carte a la place pour mieux. |
| [Réponse maximale](docs/MANUEL.md#reponse-maximale) | La longueur d'un morceau de réponse. L'IA reprend ensuite son texte là où il s'est coupé, jusqu'à la fin. |

![Mes IA installées](docs/captures/mes-ia.webp)

![Le choix automatique de l'IA selon la demande](docs/captures/qui-fait-quoi.webp)

#### IA en ligne

Facultatives, gratuites et **coupées au départ**. Elles sont souvent plus puissantes que l'IA de ton PC, mais ta demande passe par un hébergeur.

| Fonction | Ce qu'elle fait |
|---|---|
| [Autoriser](docs/MANUEL.md#enligne-activer) | L'interrupteur général. Le décocher coupe tout, même une réponse en cours. |
| [Clé d'hébergeur](docs/MANUEL.md#cle-hebergeur) | Relie ton compte gratuit. La clé reste dans le fichier `.env` de ton PC. |
| [Routeur Atlas](docs/MANUEL.md#routeur) | Choisit une IA selon ta demande, change si elle est en panne ou épuisée, puis revient au modèle local. |
| [Quotas](docs/MANUEL.md#quotas) | Atlas compte les limites gratuites avant d'envoyer. |
| [Leçons](docs/MANUEL.md#lecons) | Garde les réponses utiles sur ton PC pour les relire plus tard. |

![L'écran IA en ligne](docs/captures/ia-en-ligne.webp)

<details>
<summary><b>Les hébergeurs préparés et leurs limites</b></summary>

« Non vérifié » veut dire que l'exploitant n'a pas pu être identifié : l'hébergeur reste coupé tant que tu ne l'actives pas, et il ne faut rien y envoyer de
confidentiel. Ces limites viennent de pages publiques et de relevés tiers. Elles peuvent changer ou disparaître.

<!-- hebergeurs : écrit par outils/aide_github.py -->
| Hébergeur | Pays | Clé | Limite gratuite annoncée | Vérifié |
|---|---|---|---|---|
| OVHcloud | France | aucune | 2 demandes par minute et par IA | oui |
| Groq | États-Unis | gratuite | 100 demandes par jour et par IA | oui |
| Cloudflare | États-Unis | gratuite | 10 000 neurones par jour, soit une centaine de réponses moyennes | oui |
| NVIDIA | États-Unis | gratuite | Environ 40 demandes par minute | oui |
| Z.ai | Chine | gratuite | Une demande à la fois | oui |
| Cohere | Canada | gratuite | 1 000 demandes par mois | oui |
| SambaNova | États-Unis | gratuite | 20 demandes par jour et par IA | oui |
| FreeInference (Harvard) | États-Unis | gratuite | Quota quotidien variable | oui |
| Munito AI | France | gratuite | Environ 2 millions de tokens par jour et par IA | oui |
| Kilo | États-Unis | aucune | 200 demandes par heure, toutes IA confondues | oui |
| AI Horde | Bénévoles du monde entier | aucune | File d'attente, réponses courtes | oui |
| GrexLabs | Inde | aucune | 100 demandes par jour | non |
| BlockRun | Inconnu | aucune | 100 demandes par heure | non |
| LLM7 | Royaume-Uni | aucune | Limites non publiées | non |
| Vaaya | Inde | gratuite | 200 000 tokens par jour | non |
| CLōD | Canada | gratuite | 50 demandes par jour | non |
| Runcrate | États-Unis | gratuite | Quota hebdomadaire non publié | non |
| Gonka Broker | États-Unis | gratuite | Environ 1 million de tokens par mois | non |
| Kitani | États-Unis | gratuite | 200 demandes par jour | non |
| OrcaRouter | Inconnu | gratuite | 50 demandes par jour | non |
| Merkium | Pays-Bas | gratuite | 30 demandes par minute | non |
| OpenTyphoon | Thaïlande | gratuite | 200 demandes par minute | non |
| Token Harbor | Inconnu | gratuite | Quota sur 7 jours, montant non publié | non |
| LLMTR | Turquie | gratuite | Quota quotidien non publié | non |
| BazaarLink | Taïwan | gratuite | Jusqu'à 60 demandes par jour | non |
| OriginCoder | Inconnu | gratuite | Limites non publiées | non |
| cheapllm.shop | France | gratuite | Sans limite horaire annoncée | non |
| Zro | Inconnu | gratuite | Quota quotidien non publié | non |
| Plugsky | Inconnu | gratuite | Une vingtaine de demandes toutes les 5 heures | non |
| UnoRouter | Allemagne | gratuite | Environ 1 demande par minute et par IA | non |
| Requesty | Royaume-Uni | gratuite | 200 demandes par jour | non |
<!-- /hebergeurs -->

</details>

### Créations d'Atlas

*Voir ce qu'Atlas a fabriqué, et décider ce qui sert.*

Réseaux, réflexes, exercices inventés, réglages trouvés, skills et agents, notes de lecture, souvenirs, versions entraînées et changements de son programme : une brique pour chacun.

| Fonction | Ce qu'elle fait |
|---|---|
| [Voir et éteindre](docs/MANUEL.md#creations) | Un interrupteur par brique. Éteinte, elle ne sert plus et Atlas ne la refait pas. |
| [Supprimer et reprendre](docs/MANUEL.md#creations-corbeille) | Dit d'abord ce qui dépend de la brique, puis la met dans une corbeille. Elle revient comme elle était, ou s'efface pour de bon. |

### Apprentissage

*Mémoire, exercices, entraînement.*

#### Mémoire personnelle et mémoire locale

La **mémoire personnelle** retient de courtes phrases sur toi. La **mémoire locale** contient tes notes et tes documents. Les deux sont relues pour répondre, et seules les notes proches de ta question sont jointes :
elles ne modifient pas le modèle.

| Fonction | Ce qu'elle fait |
|---|---|
| [Comment Atlas apprend](docs/MANUEL.md#facons-apprendre) | Souvenirs, compétences, neurones ou nouvelle IA : quatre choses différentes. |
| [Souvenirs](docs/MANUEL.md#souvenirs) | Utilise, apprend, modifie ou efface ce qu'Atlas sait de toi. |
| [Ajouter un souvenir](docs/MANUEL.md#ajouter-souvenir) | Écris-le ici, ou commence un message par « Retiens que ». |
| [Style personnalisé](docs/MANUEL.md#style-personnalise) | Ta propre consigne, utilisée par le style « Personnalisé ». |
| [Ajouter une connaissance](docs/MANUEL.md#ajouter-note) | Une note avec un titre, retrouvée quand elle est utile. |
| [Mes fiches](docs/MANUEL.md#mes-fiches) | Écris tes propres savoir-faire, étape par étape. Atlas les suit quand ta question en parle. Tu peux les modifier, les éteindre ou les supprimer. |
| [Fiches écrites par une IA](docs/MANUEL.md#fiches-ia) | Ton IA range tes explications, ou une autre IA répond à un prompt prêt à copier. Les fiches reçues restent « à vérifier » jusqu'à ta validation. |
| [Importer des documents](docs/MANUEL.md#importer-documents) | Garde tes documents, ou un dossier entier avec ses sous-dossiers, en mémoire pour toutes les conversations. |
| [Retrouver une note](docs/MANUEL.md#filtrer-notes) | Filtre, modifie ou supprime ce qui est enregistré. |
| [Index du contenu](docs/MANUEL.md#index-memoire) | Atlas retrouve tes textes par les mots et par le sens, d'après leur contenu et non leur nom. Un petit modèle local, téléchargé seulement avec ton accord, relie le français au code et à l'anglais. |
| [Faire relire la mémoire](docs/MANUEL.md#relire-memoire) | Ton IA locale trie les fiches d'Atlas, les pages lues et tes documents : bon, douteux, hors sujet ou en double. Tu éteins ensuite d'un clic, sans rien supprimer. |

#### Mode Professeur et Examen

Le **Professeur** donne des exercices à ton IA locale, corrigés par deux IA en ligne. L'**Examen** lui pose des questions jamais apprises, pour mesurer un vrai progrès.

| Fonction | Ce qu'elle fait |
|---|---|
| [Séance](docs/MANUEL.md#professeur-seance) | Lance des exercices sur un sujet. Il faut d'abord autoriser les IA en ligne. |
| [À toi de trancher](docs/MANUEL.md#professeur-trancher) | En cas de désaccord, rien n'est appris avant ton choix. |
| [Erreurs corrigées](docs/MANUEL.md#reviser-erreurs) | Les questions où tu as corrigé Atlas sont reposées à ton IA, de plus en plus tard tant qu'elle répond juste. |
| [C'est vérifié](docs/MANUEL.md#correction-verifiee) | Ajoute une correction dont tu es sûr aux exemples du prochain entraînement. |
| [Réglages du Professeur](docs/MANUEL.md#professeur-regler) | Séances régulières, horaires et nombre d'exercices. Coupé au départ. |
| [Passer un examen](docs/MANUEL.md#examen-passer) | Compare avant et après un entraînement, et signale si l'écart peut venir du hasard. |
| [Réglages de l'examen](docs/MANUEL.md#examen-regler) | Examen automatique à chaque version, nombre de questions et horaires. |
| [Tes questions](docs/MANUEL.md#ajouter-question-examen) | Ajoute les tiennes. Elles ne sont jamais apprises. |

#### Tableau de notes

Atlas et d'autres IA répondent aux **mêmes 40 questions**, à chaque version. Une règle corrige, jamais une IA.

| Fonction | Ce qu'elle fait |
|---|---|
| [Classement](docs/MANUEL.md#tableau-notes) | Note de chaque IA, par sujet, avec ses erreurs, son temps et l'écart avec Atlas. Il dit si cet écart peut venir du hasard. Une ligne par version d'Atlas. |
| [Passage](docs/MANUEL.md#tableau-passer) | Atlas comme dans la discussion, tes IA installées seules, tes IA en ligne gratuites. Automatique à chaque version si tu le demandes. |
| [ChatGPT et les autres](docs/MANUEL.md#tableau-coller) | Copie les questions, colle la réponse : Atlas la note. |

Limites : réponses courtes seulement. Le style, les longues discussions, les images et les vrais programmes ne sont pas notés, et les questions sont publiques.

#### Réflexes

De tout petits réseaux de neurones qu'Atlas crée lui-même à partir de ton usage. Ils l'aident à choisir, sans remplacer ton IA.

| Fonction | Ce qu'elle fait |
|---|---|
| [Les trois réflexes](docs/MANUEL.md#reflexes) | Reconnaître le sujet d'une demande, prévoir la prochaine action, repérer un travail à surveiller. |
| [Mise en service](docs/MANUEL.md#reflexe-service) | Un réseau est proposé s'il fait au moins 5 points de mieux sur des cas jamais vus. Il est retiré s'il baisse. |

#### Atlas-MoE & évolution : entraîner ton modèle

Le seul écran qui **modifie vraiment** le modèle, par une adaptation LoRA. Sans grosse carte, Atlas lit l'IA couche par couche depuis le disque : c'est plus lent, mais l'IA que tu utilises peut apprendre.

| Fonction | Ce qu'elle fait |
|---|---|
| [Modèle Atlas](docs/MANUEL.md#modele-atlas) | Installe un modèle Qwen3 avec l'identité d'Atlas. |
| [Corrections](docs/MANUEL.md#enseigner-correction) | Une question et sa bonne réponse, utilisées tout de suite puis à l'entraînement. |
| [Entraîner avec ma mémoire](docs/MANUEL.md#entrainer-memoire) | Transforme souvenirs, notes et corrections en exercices. Tu décoches ce que tu ne veux pas. |
| [Sans grosse carte](docs/MANUEL.md#entrainer-morceaux) | L'IA est lue morceau par morceau, ou entraînée par une machine NVIDIA reliée. Ton PC fait toujours passer l'examen final. |
| [Poids et modules](docs/MANUEL.md#poids-prepares) | Prépare ce qu'il faut pour entraîner, environ 4 Go pour « mini ». |
| [Entraînement automatique](docs/MANUEL.md#evolution-auto) | Se relance seul quand le PC est inactif et qu'il y a assez d'exemples. |
| [Étapes, exemples, progrès](docs/MANUEL.md#entrainement-limites) | Durée et exigence. Une version sous le progrès minimal est refusée. |
| [Versions](docs/MANUEL.md#versions-modele) | Change de version ou reviens au modèle d'origine. |

### Appareils connectés

*Téléphone, disques, NAS et autres PC.*

#### Mini-datacenter

Réunit la puissance de tes appareils : PC Windows, Linux et Mac, téléphones et tablettes, Raspberry Pi et NAS. Tout passe par une liaison chiffrée, chez toi ou par Tailscale.
Atlas essaie chaque répartition pour de vrai et garde la plus rapide : un appareil qui ralentit l'ensemble n'est pas utilisé.

| Fonction | Ce qu'elle fait |
|---|---|
| [Vue d'ensemble et modes](docs/MANUEL.md#mini-datacenter) | Puissance mesurée, mémoire, températures, électricité. Cinq modes : Automatique, Performance, Capacité maximale, Économie d'énergie, Apprentissage continu. |
| [Mes autres PC](docs/MANUEL.md#parc-autres-pc) | Atlas trouve tes autres PC et les invite d'un clic. Tu acceptes là-bas, pour quelques heures ou pour toujours, avec le même code sur les deux écrans. Par Tailscale, ou sur le réseau de la maison sans lui. |
| [Apprentissage partagé](docs/MANUEL.md#savoir-partage) | Tes PC reliés s'envoient, dans les deux sens, réseaux de neurones, fiches, index, leçons, skills et lexique, et si tu les coches tes souvenirs, notes et documents. Chaque PC donne son accord. Un réseau reçu repasse l'examen avant de servir. Tes discussions ne partent jamais. |
| [Versions remplacées](docs/MANUEL.md#versions-remplacees) | Si une note change sur deux PC, la plus récente gagne, et l'ancienne reste 60 jours pour la reprendre. |
| [Puissance prêtée](docs/MANUEL.md#parc-puissance) | Un curseur de 10 à 100 % par appareil, réglable des deux côtés : le plus bas gagne. Pause possible quand quelqu'un se sert du PC. |
| [Quand une machine s'éteint](docs/MANUEL.md#parc-releve) | Les autres continuent, au dernier point gardé. Si c'est ton PC principal, un PC relié poursuit l'expérience, puis lui rend le travail à son retour. |
| [Ajouter un appareil](docs/MANUEL.md#parc-ajouter) | Un code à photographier ou une ligne à coller, valable une fois. |
| [Une IA sur plusieurs appareils](docs/MANUEL.md#parc-ia) | Pose des couches, ou des experts d'un modèle MoE, sur d'autres appareils, avec des cartes AMD et NVIDIA mélangées. Ce qui ne tient dans aucune mémoire est relu sur le SSD, très lentement. Si un appareil disparaît, la réponse reprend sans lui. |
| [Ressources autorisées](docs/MANUEL.md#parc-limites) | Cœurs, mémoire, batterie, température, « seulement pendant la charge ». |
| [Petits réseaux à plusieurs](docs/MANUEL.md#parc-reseaux) | Concours, apprentissage fédéré, croissance et perfectionnement pour DNGE. Exercices modulaires, 1–1 000 cycles et ×1–×10 ; démarrage automatique dès qu'un appareil compatible est prêt (si autorisé), suivi et arrêt. Le PC continue si le dernier appareil s'en va. |
| [Notes et fiches réparties](docs/MANUEL.md#parc-petites) | Chaque machine libre prend une page ou une fiche, avec une petite IA installée une seule fois ou l'IA de son propre Atlas. Ton PC contrôle chaque texte avant de le garder. |
| [Coller une invitation](docs/MANUEL.md#parc-rejoindre) | Pour deux PC qui ne se trouvent pas tout seuls. |
| [iPhone et Android sans installation](docs/MANUEL.md#parc-telephone) | Il aide dès que sa page est ouverte : petits réseaux et, sur un Android de 8 Go, notes et titres grâce à une petite IA. Il n'accélère pas le chat. |
| [Sécurité et arrêt d'urgence](docs/MANUEL.md#parc-securite) | Ce qui est chiffré, ce qui passe sur les appareils, et comment tout couper. |

#### Mon téléphone

| Fonction | Ce qu'elle fait |
|---|---|
| [Relier ton téléphone](docs/MANUEL.md#telephone-atlas) | Discuter, suivre un travail et répondre à une demande d'accord, par le lien chiffré de Tailscale. Un code à photographier prouve une seule fois que ce téléphone est le tien. Ton PC reste allumé. |
| [Sécurité](docs/MANUEL.md#telephone-securite) | Ce que le téléphone peut faire, et comment le retirer. |

#### Disques & NAS

| Fonction | Ce qu'elle fait |
|---|---|
| [Où sont mes fichiers](docs/MANUEL.md#ou-sont-mes-fichiers) | Dossier, taille et place libre pour chaque sorte de fichier. |
| [Déplacer les IA](docs/MANUEL.md#deplacer-ia) | Met les IA d'Ollama sur un autre disque, vérifie chaque fichier, et garde l'ancienne copie jusqu'à ton accord. |
| [Copie rapide](docs/MANUEL.md#copie-rapide) | Garde sur ce PC une IA du NAS : elle se charge plus vite et marche NAS éteint. |
| [Bibliothèque externe](docs/MANUEL.md#bibliotheque-externe) | Archive les connaissances sur un autre disque ou un NAS. |
| [Taille et rythme](docs/MANUEL.md#bibliotheque-limites) | Quota, fréquence et nombre de sources. |
| [Sauvegarde complète](docs/MANUEL.md#sauvegarder) | Copie aussi la base avec tes conversations. |

#### Plusieurs machines

Menus « Réseau de calcul », « Cluster intelligent » et « Rig GPU ». Avec un seul PC, tu peux les ignorer. Ces fonctions sont expérimentales.

| Fonction | Ce qu'elle fait |
|---|---|
| [Activer ou désactiver un PC](docs/MANUEL.md#reseau-calcul) | Un PC accepté une fois se reconnecte tout seul et reste dans la liste, même éteint. Un interrupteur le met en pause. |
| [Inscrire une machine à la main](docs/MANUEL.md#inscrire-machine) | Un autre PC répond avec son propre modèle, par une liaison chiffrée. |
| [Ports](docs/MANUEL.md#ports-reseau) | Les ports à autoriser sur ton réseau privé. N'en ouvre jamais sur ta box. |
| [Ressources de ce PC](docs/MANUEL.md#cluster-ressources) | La part de mémoire et de processeur à prêter. |
| [Autre moteur local](docs/MANUEL.md#moteur-externe) | Branche un serveur d'IA déjà lancé sur ce PC, comme llama.cpp. |
| [Entraîner à plusieurs](docs/MANUEL.md#cluster-entrainement) | Tes PC entraînent ensemble le modèle réparti. |
| [Modèle réparti](docs/MANUEL.md#modele-reparti) | Chaque PC garde quelques couches d'un même modèle. Souvent plus lent qu'une bonne carte. |
| [Rig](docs/MANUEL.md#rig-reseau) | Un PC à plusieurs cartes graphiques NVIDIA. |
| [Mémoire du rig](docs/MANUEL.md#rig-memoire) | Limite ce que le rig réserve. |
| [Android](docs/MANUEL.md#android) | Un petit modèle dans Termux. Pas d'application `.apk`, ni de version iPhone. |

### Laboratoire IA

*Expériences, à part du reste.*

#### Laboratoire neuronal

**Expérimental.** Il fabrique une variante d'une IA dans un nouveau fichier, sans toucher à l'originale, puis pose les mêmes 48 questions aux deux.
Les refus sont comptés à part : une IA qui refuse moins n'est pas plus intelligente.

| Fonction | Ce qu'elle fait |
|---|---|
| [Fabriquer une variante](docs/MANUEL.md#labo-neuronal) | Un essai, ou trois à la suite pour trouver le meilleur réglage. Tes messages passent avant. |
| [Alléger](docs/MANUEL.md#alleger-ia) | La même IA dans un fichier plus petit (quantification). |
| [Mélanger](docs/MANUEL.md#melanger-ia) | La moyenne de deux IA de la même famille, sans carte graphique. |
| [Nouvelle architecture](docs/MANUEL.md#retirer-couches) | Retire quelques couches et mesure ce que l'IA y perd. |
| [Noter une IA](docs/MANUEL.md#noter-ia) | Calcul, logique, connaissances, français, code, consignes, vitesse et taille. |
| [Adopter ou revenir](docs/MANUEL.md#adopter-variante) | Met la variante par défaut, la vérifie en service, et remet l'ancienne si elle régresse. |
| [Outils étudiés](docs/MANUEL.md#outils-labo) | Heretic, LoRA, Unsloth, MergeKit : ce qui est intégré, et pourquoi le reste ne l'est pas. |

![Le Laboratoire neuronal](docs/captures/labo-neuronal.webp)

#### Labo sécurité

Il ne contrôle que ce qui est à toi : contrôler le système d'autrui sans accord est illégal. Il n'exploite aucune faille et n'essaie aucun mot de passe.
Une alerte peut être fausse, et l'absence d'alerte ne prouve rien.

| Fonction | Ce qu'elle fait |
|---|---|
| [Appareils et sites](docs/MANUEL.md#labo-appareils) | Ports ouverts sur ton réseau, réglages de ton site après une preuve de propriété. |
| [Mon code](docs/MANUEL.md#labo-code) | Cherche des erreurs de sécurité connues, sans rien modifier. |
| [Comprendre un fichier](docs/MANUEL.md#labo-fichier) | Décrit un programme sans le lancer. Ce n'est pas un antivirus. |
| [Rapports](docs/MANUEL.md#labo-rapports) | Classés par gravité, avec une explication de ton IA locale. |
| [Défis](docs/MANUEL.md#labo-defis) | Dix exercices simulés pour apprendre à se protéger. |

#### Intelligence évolutive

Un second système, **expérimental**, à côté du modèle de langage. Ses réseaux sont petits et spécialisés : ils ne remplacent pas l'IA du chat.

| Fonction | Ce qu'elle fait |
|---|---|
| [Ses progrès](docs/MANUEL.md#ia-se-developpe) | Scores avant et après, neurones gagnés, réponses à côté semaine par semaine, et ce que ton matériel permet. |
| [Calcul reconnu](docs/MANUEL.md#calcul-reconnu) | Dans le chat, un réseau comprend un calcul demandé avec tes mots, même mal écrits ; une formule exacte répond. Au moindre doute, l'IA répond comme avant. |
| [Exercices inventés](docs/MANUEL.md#exercices-inventes) | Atlas s'en crée de plus difficiles quand il réussit, règle sa vitesse et apprend quelle machine confier à quelle tâche. |
| [Modes](docs/MANUEL.md#evolutive-mode) | De « Observation », sans effet sur le chat, à « Indépendance stricte », sans aucun modèle de langage. |
| [Pause et urgence](docs/MANUEL.md#evolutive-urgence) | Suspend ou coupe les moteurs. |
| [ACEE](docs/MANUEL.md#acee) | Raisonne avec des faits et des règles : calcul, suites, logique, comparaison. |
| [DNGE et ANRE](docs/MANUEL.md#dnge-anre) | DNGE fait grandir de petits réseaux et les relie, ANRE invente et compare des architectures. La version de PyTorch utilisée est affichée. |
| [Guardian](docs/MANUEL.md#limites-guardian) | Limite processeur, mémoire et températures, et arrête ce qui dépasse. |
| [Rapport du jour](docs/MANUEL.md#rapport-jour) | Ce qui a été appris, créé et rejeté. |

### Paramètres

*Aide, réparation, apparence, protection.*

#### Entretien et aide

| Fonction | Ce qu'elle fait |
|---|---|
| [Premiers pas](docs/MANUEL.md#premiers-pas) | Le guide en six étapes. |
| [Tout installer](docs/MANUEL.md#tout-installer) | Ajoute en une fois ce qui manque, avec la taille de chaque téléchargement. |
| [Vérifier & réparer](docs/MANUEL.md#verifier-reparer) | Contrôle les composants à chaque démarrage. |
| [Moteur des IA](docs/MANUEL.md#diagnostic-moteur) | Interroge vraiment le moteur, explique ce qui bloque et le répare en un clic. |
| [Journal](docs/MANUEL.md#journal) | Le détail des réparations. |
| [Une seule fenêtre](docs/MANUEL.md#une-seule-fenetre) | Relancer Atlas ramène la fenêtre déjà ouverte. S'il est resté bloqué, il propose de le fermer. |
| [Apparence](docs/MANUEL.md#apparence) | Cinq thèmes clairs, six sombres, ou comme Windows, dès la fenêtre de démarrage. |
| [Mode expert](docs/MANUEL.md#mode-expert) | Montre tout le temps les outils et réglages avancés, sinon rangés à un clic. |
| [Windows fluide](docs/MANUEL.md#windows-fluide) | Les tâches de fond attendent quand tu te sers du PC et reprennent en ton absence. |
| [Configuration](docs/MANUEL.md#configuration) | Règle la puissance d'Atlas avec des curseurs, des profils et un horaire, et choisit quand il apprend. |
| [Choisir quand Atlas apprend](docs/MANUEL.md#configuration-apprentissage) | Apprentissage web et lecture d'un site : seulement quand tu n'utilises pas le PC, et à l'intensité que tu veux. |
| [Horaire de puissance](docs/MANUEL.md#configuration-horaire) | Un autre profil entre deux heures, par exemple « Puissant » la nuit. |
| [Extrême](docs/MANUEL.md#extreme) | Apprentissage web et lecture des sites en permanence, même quand tu te sers du PC. |
| [Protection du PC](docs/MANUEL.md#protection-pc) | Met le travail de fond en attente si la mémoire vive manque, et arrête Atlas si la carte graphique chauffe trop. |
| [Tout arrêter](docs/MANUEL.md#tout-arreter) | Coupe tout ce que fait Atlas et libère la mémoire, jusqu'à « Reprendre ». |
| [Atlas Neural Live](docs/MANUEL.md#neural-live) | Atlas en 3D et en direct : processus, cœurs, carte graphique, IA, experts, mémoire, appareils et paquets. Des boules de transfert montrent le travail du processeur, de la carte graphique et du disque. Le cœur d'Atlas est doré, et ses neurones clignotent pendant 24 heures après leur naissance. Les branches se poussent quand l'une grossit. Le chemin de la réponse, l'index, le lexique et les travaux bloqués se voient. Chaque PC relié a sa propre 3D. Les skills et agents nombreux sont réunis par thème. Uniquement du mesuré. Dans Atlas ou dans sa propre fenêtre, aux couleurs du thème choisi. |
| [Le noyau](docs/MANUEL.md#noyau) | Ton PC et tes appareils un par un : connecté ou non, télécommande ou calcul, charge, agent et skill en cours. |
| [Jauges](docs/MANUEL.md#charge-pc) | CPU, GPU, RAM et VRAM en direct, en bas du menu. |
| [Activité en direct](docs/MANUEL.md#activite) | Fait défiler ce qu'Atlas fait : modèles chargés en mémoire, questions, souvenirs, apprentissage, erreurs. |
| [Fenêtre noire](docs/MANUEL.md#fenetre-noire) | La même liste dans une fenêtre à part, ouverte avec Atlas. Un réglage la désactive. |
| [Dossier de données](docs/MANUEL.md#dossier-donnees) | Où sont tes conversations et tes réglages. |
| [Adresse IP](docs/MANUEL.md#adresse-ip) et [adresse d'Atlas](docs/MANUEL.md#adresse-interface) | Utiles pour relier des PC ou ouvrir Atlas dans un navigateur du même PC. |
| **Manuel** | Recherche en français courant, lexique et bouton « Ouvrir ce réglage ». |

## Quelle IA pour ton PC ?

Dans « Catalogue IA », « La meilleure IA pour mon PC » mesure ton matériel et choisit pour toi. Repères tirés de la sélection d'Atlas :

| IA | Téléchargement | Pour |
|---|---:|---|
| Qwen3.5 2B | 1,9 Go | Petit PC |
| Qwen3.5 4B | 3,4 Go | Usage léger |
| Gemma 4 E4B | 6,1 Go | Usage léger, faite par Google |
| Qwen3.5 9B | 6,6 Go | Usage polyvalent, carte de 8 à 12 Go |
| Gemma 4 12B | 7,2 Go | Usage polyvalent, faite par Google |
| Qwen3.8 27B compacte | 13 Go | Meilleures réponses, carte de 16 Go |
| Qwen3.8 27B | 17,5 Go | Meilleures réponses, carte de 24 Go |
| Qwen4 35B | 32,9 Go, dont 11,5 restent sur le disque | PC très bien équipé, avec le second moteur |

Toutes voient les images. La sélection propose aussi des versions sans refus, et la recherche donne accès aux autres IA publiées en GGUF.

Il faut plus de mémoire libre que la taille du téléchargement. La mémoire de la carte graphique compte plus que la RAM pour la vitesse.

**Cartes graphiques** : pour discuter, Ollama utilise les cartes NVIDIA et AMD prises en charge, et le second moteur (llama.cpp) passe par Vulkan ; le réglage est dans « Diagnostics & modèles ».
Pour entraîner, une carte compatible CUDA ou ROCm est plus rapide. Sans elle, Atlas lit l'IA couche par couche depuis le disque et calcule sur le processeur, plus lentement.

## Vie privée et sécurité

- **Local par défaut** : le moteur et l'interface n'écoutent que sur ton PC (`127.0.0.1`), et l'interface est protégée par un jeton de session.
- **Ce qui peut sortir** : une recherche web envoie ta requête à un moteur public. Dans le chat, « Internet » est sur « Automatique » au départ :
  le modèle peut donc lancer une recherche. Choisis « Désactivé » pour une demande privée.
- **Travaux confiés** : Atlas ne sort pas du dossier donné, garde une copie avant chaque changement et ne peut ni changer ses droits, ni sa liste de sites et de logiciels.
  Le texte d'une page, d'un mail ou d'un fichier n'est jamais un ordre pour lui. Un modèle peut quand même se laisser influencer : n'ouvre que les droits utiles.
- **Google, navigateur, logiciels, téléphone** : fermés au départ. Les clés sont chiffrées par Windows sur ce PC et jamais exportées. Atlas n'apprend rien de tes mails.
- **Mini-datacenter** : sa porte réseau est fermée au départ. Un téléphone relié passe par « Mon téléphone » et n'en ouvre pas d'autre. Il reçoit des passages de pages web ; il ne les garde pas. Liaisons chiffrées, un jeton par appareil, aucune adresse d'Internet acceptée. Tes PC peuvent s'envoyer une invitation par Tailscale, qui connaît leur nom et leur adresse mais pas ce qu'ils s'échangent ; rien n'est prêté sans un accord sur le PC invité, et ton IA principale n'est jamais modifiée par une autre machine. Le partage entre PC n'envoie jamais tes discussions ; tes souvenirs, notes et documents ne partent que si tu les coches, vers un PC relié pour toujours. Si tu décoches, plus rien ne part, mais ce qui est déjà copié là-bas y reste. Un appareil qui porte des couches d'une IA voit passer des calculs tirés de tes questions : n'ajoute que des appareils à toi.
- **IA en ligne** : si tu les actives, ta demande, les échanges en ligne de la conversation, les pages web trouvées et, avec ton accord, les fichiers
  joints sont envoyés. Tes souvenirs, tes notes et tes échanges avec le modèle local ne le sont pas. Ta « Direction » ne part que si tu l'autorises.
- **Secrets** : un filtre écarte ce qui ressemble à un mot de passe, une clé, une carte ou un IBAN. Il peut en laisser passer.
- **Code généré** : exécuté dans Docker, sans réseau. Cela réduit les risques sans les supprimer.
- **Clés** : elles restent dans le fichier `.env`, exclu de GitHub. Ne le partage jamais.
- **Réponses** : un modèle peut se tromper, inventer ou oublier une règle. Vérifie ce qui est important.
- **Niveaux « Non censuré » et « Extrême »** : le modèle sans refus se trompe plus souvent et ne prévient pas toujours d'un danger. Il a pour consigne de refuser
  d'aider à causer un tort grave à quelqu'un et tout contenu sexuel impliquant un mineur, mais il peut ne pas la suivre. Il ne sert que dans le chat.

## Mettre à jour, sauvegarder, désinstaller

- **[Mettre à jour](docs/MANUEL.md#mises-a-jour)** : Atlas vérifie GitHub à chaque démarrage et demande ton accord. Il contrôle le fichier reçu, sauvegarde l'ancienne version
  dans `_backups` et la remet en cas de problème. Une barre montre chaque étape : laisse la fenêtre ouverte, une à deux minutes en général. À la main : `METTRE_A_JOUR.bat`, Atlas fermé.
- **Sauvegarder** : tes conversations, souvenirs et réglages sont dans `%LOCALAPPDATA%\Atlas IA Local`. Ferme Atlas et copie ce dossier, ou règle
  une copie automatique dans « Disques & NAS ».
- **[Désinstaller](docs/MANUEL.md#desinstaller)** : Paramètres de Windows > Applications > Atlas IA. Une fenêtre te demande, type par type, s'il faut garder, exporter ou supprimer tes données, puis quels modèles et logiciels retirer. Par défaut, tes données sont gardées, et seul ce qu'Atlas a installé lui-même est coché. L'accès de ton téléphone est toujours refermé.
- **[Reprendre tes données](docs/MANUEL.md#reprendre-donnees)** : gardées, elles reviennent seules à la réinstallation ; exportées, elles se reprennent dans « Vérifier & réparer ».

Le [fichier `.env`](docs/MANUEL.md#jeton-github) garde tes clés et quelques réglages, tous expliqués dans [`.env.example`](Atlas_Transfert_Claude/.env.example).

## Ce qui est vérifié, et ce qui ne l'est pas

| | Fonctions |
|---|---|
| **Utilisables** | Chat, fichiers, projets, mémoire, catalogue et mises à jour des IA, second moteur, choix de l'IA selon la demande, travail à plusieurs, rangement des IA, protection du PC |
| **Expérimentales** | Travaux confiés, tâches programmées, Google, navigateur, logiciels du PC, téléphone, mini-datacenter, réflexes, Atelier PCB, Laboratoire neuronal, entraînement, intelligence évolutive (ACEE, DNGE, ANRE), modèle réparti, rig, Android |
| **Limites connues** | Pas d'entraînement rapide sur une carte AMD sous Windows, processeur sans température lisible sous Windows, une seule IA du second moteur à la fois, Heretic et Unsloth étudiés mais pas intégrés |

### Ce qui a été essayé pour de vrai

| Partie | État |
|---|---|
| Tests automatiques | Lancés sous Linux et Windows par GitHub à chaque modification |
| Interface | Vue dans Chromium, en taille PC et mobile |
| Bac à sable Docker | Essayé avec de vrais conteneurs sous Linux, pas avec Docker Desktop sous Windows |
| Jauges CPU, GPU, RAM et VRAM | Comparées aux compteurs de Windows sur un vrai PC avec une carte AMD |
| Labo sécurité | Testé sur des ports et des sites simulés ; aucun vrai réseau ni vrai site |
| Choix de l'IA et travail à plusieurs | Essayés avec deux vraies petites IA sous Linux ; le gain de qualité n'est pas mesuré |
| Rangement des IA | Déplacement de deux vraies IA vers un autre disque sous Linux ; pas sous Windows ni vers un vrai NAS |
| Windows fluide | Attente et reprise testées avec un moteur imité ; effet sur le menu Démarrer pendant une vraie lecture non mesuré |
| Protection du PC | Coupure testée avec des mesures simulées ; température d'une vraie carte AMD sous Windows non vérifiée |
| Laboratoire neuronal | Mélange, allégement et retrait de couches exécutés sur de vraies IA de 0,6 milliard de paramètres sous Linux, sur processeur ; pas sur une grande IA ni sous Windows |
| Atelier PCB | KiCad installé par Atlas sur un Windows neuf, puis 8 circuits modèles fabriqués et simulés sans erreur sous Windows, et 12 sous Linux ; aucune carte n'a été commandée ni montée |
| Savoir technique | Trois vraies bibliothèques (iFixit FR, Electronics Stack Exchange, LibreTexts) téléchargées, contrôlées et lues sous Linux ; une petite téléchargée, mise en pause, reprise, lue et supprimée sur un Windows de GitHub. Fiches écrites d'après des sources ouvertes une par une ; aucune panne réparée pour de vrai |
| Travaux confiés et tâches | Vrais fichiers, annulation et reprise après coupure, avec une IA simulée. Avec de vraies IA locales, un petit projet de 3 erreurs : 1 ou 2 corrigées, jamais les 3 |
| Le programme d'Atlas | Copie, tests, installation et retour en arrière essayés sous Linux avec une IA simulée ; pas sous Windows |
| Navigateur et logiciels du PC | Vrai Chromium sous Linux, vrais Edge et Bloc-notes sur un Windows de GitHub ; pas sur un PC personnel |
| Google | Service simulé ; aucun vrai compte |
| Téléphone | Page essayée avec un téléphone et un Tailscale simulés ; aucun vrai téléphone |
| Réflexes | Vrais petits réseaux entraînés sur des exemples fabriqués ; gain réel inconnu avant ton usage |
| Créations d'Atlas | Chaque genre de brique éteint, supprimé, repris et effacé par des tests automatiques sous Linux ; pas sur un PC personnel, ni avec une vraie version entraînée retirée d'Ollama |
| Second moteur (llama.cpp) | Qwen4 35B installée et essayée pour de vrai sous Linux, sur processeur ; pas sur un PC Windows avec carte AMD |
| Catalogue et mises à jour des IA | Essayés avec les vrais serveurs d'Ollama et de Hugging Face sous Linux ; pas sur un PC Windows avec carte AMD |
| Installation d'une IA | Coupure, reprise, annulation et essai exécutés avec un vrai moteur sous Linux ; pas sur un PC Windows avec carte AMD |
| Installation et désinstallation | Sur un vrai Windows neuf de GitHub : Python 3.12, Ollama, une IA qui répond, l'IA de vision, la dictée, 7-Zip, Tailscale et KiCad ; Python, Ollama et ses modèles, la dictée, 7-Zip et Tailscale y sont aussi retirés pour de vrai. Docker et WSL 2 seulement simulés, redémarrage compris |
| IA en ligne | Hébergeurs simulés ; aucune vraie réponse vérifiée |
| Niveaux « Non censuré » et « Extrême » | Testés avec un modèle simulé ; vrais modèles non essayés |
| Apprendre un site | Mini-forum d'électronique fabriqué, lu par de vraies petites IA sous Linux, schéma compris ; pas de grand forum lu en entier. Une petite IA fait des erreurs dans ses fiches |
| Apprentissage web approfondi | Même mini-forum, puis un cycle de deux pages sur un vrai site : liens du thème suivis, page hors sujet écartée, fiches écrites ; pas encore de longue veille |
| Tableau de notes | Essayé avec de vraies petites IA locales sous Linux ; pas encore sur le PC Windows, ni avec une vraie IA en ligne |
| Direction, Explorateur, Professeur, Examen | Testés avec des modèles simulés ; qualité réelle inconnue |
| Entraînement LoRA | Morceau par morceau : une vraie IA de 14 milliards de paramètres entraînée puis remise dans Ollama sous Linux, sur processeur, 12 questions d'examen réussies sur 12 sans perdre les 12 connaissances contrôlées. Sur un nom qu'elle ne connaît pas, elle peut encore répondre avec une de ses leçons. Pas encore sur une carte graphique, ni sur un PC Windows, ni avec une vraie machine NVIDIA reliée |
| Petite IA dans la page d'un téléphone | Vraie IA de 1,3 Go reçue, chargée et utilisée dans Chromium, sur un ordinateur. Pas encore mesurée sur un vrai téléphone |
| Mini-datacenter | IA réellement répartie, appareil coupé en pleine réponse et petits réseaux entraînés à deux sous Windows, macOS, Linux et Linux ARM, sur des machines de GitHub où le PC et l'appareil étaient le même ordinateur. Invitation d'un clic, entraînement et apprentissage partagés, pause et reconnexion essayés entre deux machines virtuelles séparées, sans Tailscale ; reprise après la coupure brutale d'un appareil, puis du PC principal, essayée entre trois ; le passage par Tailscale est essayé avec un faux Tailscale. Pas encore entre deux vrais PC, ni sur un vrai téléphone, un Raspberry Pi, un NAS ou une carte AMD |
| Modèle réparti, rig, NAS, Android | Prototypes, non validés sur de vraies machines |

Le détail, version par version, est dans [VALIDATION.txt](Atlas_Transfert_Claude/VALIDATION.txt).

## En cas de problème

| Symptôme | À essayer |
|---|---|
| [Aucun modèle, ou pas de réponse](docs/MANUEL.md#aucun-modele) | « Vérifier & réparer » > « Réparer automatiquement », puis installe un modèle depuis le catalogue |
| [Atlas est lent](docs/MANUEL.md#atlas-lent) | Prends un modèle plus petit, ou ferme les programmes qui occupent la carte graphique |
| [Mémoire insuffisante](docs/MANUEL.md#memoire-insuffisante) | Réduis le contexte dans « Diagnostics & modèles », ou change de modèle |
| [« Port 11435 occupé »](docs/MANUEL.md#port-occupe) | Ferme toutes les fenêtres d'Atlas, puis rouvre-le |
| [Un téléchargement échoue](docs/MANUEL.md#telechargement-bloque) | Vérifie la place libre, la connexion et la date du PC, puis appuie sur « Reprendre » : la partie reçue est gardée |
| [Une mise à jour a été annulée](docs/MANUEL.md#maj-annulee) | La raison s'affiche dans Atlas ; si un fichier est occupé, redémarre le PC puis réessaie. Si Atlas ne s'ouvre plus, relance le dernier Setup : tes données restent |
| [Le micro ne marche pas](docs/MANUEL.md#micro-refuse) | Autorise le micro dans Windows et installe la dictée |
| [Un autre PC refuse la connexion](docs/MANUEL.md#noeud-refuse) | Vérifie l'adresse, le secret, l'empreinte et le pare-feu |
| Le Studio ne lance pas les tests | Démarre Docker Desktop, puis clique sur « Vérifier Docker & image » |
| Atlas semble ne rien faire | Regarde [Activité en direct](docs/MANUEL.md#activite) |
| La fenêtre ne s'ouvre pas | Lance `DEMARRER.bat /console` et lis `atlas-bureau.log` dans le dossier d'Atlas |

## Pour les développeurs

L'application est en Python, avec une interface en HTML, CSS et JavaScript sans framework. La fenêtre Windows utilise Tauri (Rust) et WebView2.

```text
atlas-ia/
├── Atlas_Transfert_Claude/   l'application, livrée aux utilisateurs
│   ├── atlas/                code Python
│   │   ├── server.py         serveur local et API
│   │   ├── assistant.py      chat, recherche et mémoire
│   │   ├── agent.py          travaux confiés
│   │   ├── commandes.py      commandes et tests lancés dans un dossier, avec accord
│   │   ├── programme.py      copie de travail du programme d'Atlas
│   │   ├── createur.py       skills et agents créés à la demande
│   │   ├── skill_index.py    index par le sens et choix appris
│   │   ├── agent_outils.py   dossier confié et outils de l'agent
│   │   ├── taches.py         tâches programmées
│   │   ├── methodes.py       méthodes apprises de tes avis
│   │   ├── reflexes.py       petits réseaux créés par Atlas
│   │   ├── briques.py        créations d'Atlas : éteindre, supprimer, reprendre
│   │   ├── google.py         Gmail, Agenda et Drive
│   │   ├── navigateur.py     navigateur de l'agent
│   │   ├── pc.py             logiciels Windows autorisés
│   │   ├── telephone.py      accès depuis le téléphone
│   │   ├── parc/             mini-datacenter : porte, invitations, client, tâches, contrôle, IA répartie, petits réseaux
│   │   ├── ollama.py         moteur local
│   │   ├── llamacpp.py       second moteur
│   │   ├── hub.py            catalogue et mises à jour des IA
│   │   ├── routeur.py        choix de l'IA selon la demande
│   │   ├── stockage.py       rangement des IA
│   │   ├── protection.py     chaleur et mémoire
│   │   ├── online.py         routeur des IA en ligne
│   │   ├── uncensored.py     niveaux du chat
│   │   ├── connexions/       hébergeurs gratuits
│   │   ├── studio.py         écrire, tester, corriger
│   │   ├── sandbox.py        exécution dans Docker
│   │   ├── evolution.py      entraînement et versions du modèle
│   │   ├── evolutive/        ACEE, DNGE, ANRE et Guardian
│   │   ├── neurolab.py       Laboratoire neuronal
│   │   ├── pcb/              Atelier PCB
│   │   ├── savoir/           fiches de dépannage et bibliothèques
│   │   ├── labo/             Labo sécurité
│   │   ├── manuel/           fiches du manuel intégré
│   │   ├── updater.py        mises à jour
│   │   └── static/           interface
│   └── tests/                tests automatiques
├── bureau/                   fenêtre Windows (Tauri)
├── installeur/               installeur Windows (Inno Setup)
├── outils/                   fabrication des versions, captures et aide GitHub
├── docs/                     manuel complet et images de cette page
└── .github/workflows/        tests, fabrication et publication
```

**Lancer depuis les sources** (Python 3.10 ou plus récent, [Ollama](https://ollama.com/download) pour le modèle local) :

```bash
git clone https://github.com/stefankgeek/atlas-ia.git
cd atlas-ia/Atlas_Transfert_Claude
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
python -m pip install -r requirements.txt
python lancer.py --port 8765     # puis http://127.0.0.1:8765/
```

`--no-browser` n'ouvre pas le navigateur et `--data-dir <dossier>` utilise un autre dossier de données, pratique pour essayer sans toucher aux tiennes.

**Tester**, depuis `Atlas_Transfert_Claude` :

```bash
python -m unittest discover -s tests -v    # tous les tests
python -m atlas.verification               # contrôle de l'essentiel
python -m atlas.setup_auto diagnostic      # composants présents ou manquants
```

**Publier une version** : change le numéro dans `atlas/__init__.py`, `atlas/evolutive/__init__.py` et `bureau/src-tauri/`, ajoute une section en haut de
[HISTORIQUE.md](Atlas_Transfert_Claude/HISTORIQUE.md), fusionne sur `main`, puis lance le workflow « Version Atlas » avec « Publier ».

**Mettre l'aide à jour** avec chaque modification : fiches du manuel (`atlas/manuel/`), boutons « i », infobulles et ce README. Puis, à la racine :

```bash
python outils/aide_github.py    # réécrit docs/MANUEL.md et la liste des hébergeurs
```

Un test échoue si `docs/MANUEL.md` est en retard ou si une fiche du manuel n'est pas citée dans ce README.
[Détails de la publication](Atlas_Transfert_Claude/GUIDE_INSTALLATION.md#5-publier-une-nouvelle-version-développeur)

## Tous les guides

Certains guides portent le numéro de la version qui a introduit la fonction. En cas de différence, le manuel intégré à Atlas fait foi.

| Guide | Sujet |
|---|---|
| [Manuel complet](docs/MANUEL.md) | Toutes les fiches, les captures et le lexique |
| [Installation](Atlas_Transfert_Claude/GUIDE_INSTALLATION.md) | Installer, mettre à jour, désinstaller |
| [Skills et agents](Atlas_Transfert_Claude/GUIDE_SKILLS.md) | Créer, importer et faire évoluer des skills |
| [Langages](Atlas_Transfert_Claude/GUIDE_LANGAGES.md) | Langages du Studio et bibliothèques |
| [Modèle et entraînement](Atlas_Transfert_Claude/GUIDE_NEURONAL.md) | Modèle Atlas et adaptation LoRA |
| [Intelligence évolutive](Atlas_Transfert_Claude/GUIDE_V08.md) | ACEE, DNGE, ANRE, Guardian et leurs limites |
| [Réseau](Atlas_Transfert_Claude/GUIDE_RESEAU.md) | Relier d'autres PC de confiance |
| [Modèle réparti](Atlas_Transfert_Claude/GUIDE_DISTRIBUE.md) | Un seul modèle sur plusieurs PC |
| [Cluster, disques et NAS](Atlas_Transfert_Claude/GUIDE_V05.md) | Ressources, planification et archivage |
| [Catalogue et rig](Atlas_Transfert_Claude/GUIDE_V06.md) | Plusieurs cartes graphiques |
| [Cerveau partagé](Atlas_Transfert_Claude/GUIDE_CERVEAU_PARTAGE.md) | Partager un modèle GGUF avec d'autres appareils |
| [Android](Atlas_Transfert_Claude/GUIDE_ANDROID.md) | Prototype Termux |
| [Technologies](Atlas_Transfert_Claude/TECHNOLOGIES.md) | Projets open source étudiés |
| [Historique](Atlas_Transfert_Claude/HISTORIQUE.md) | Nouveautés de chaque version |

## Licences

Aucune licence n'est encore choisie pour le code d'Atlas : par défaut, tous les droits sont réservés.

Modules facultatifs, installés à ta demande : Playwright (Apache 2.0) pour le navigateur, uiautomation (Apache 2.0) pour les logiciels du PC.

Atlas embarque KaTeX (MIT), Mermaid (MIT), wllama et llama.cpp (MIT), avr8js, rp2040js et esp32-emu (MIT ; mémoire de démarrage de l'ESP32 : Espressif, Apache 2.0), des icônes Lucide (ISC), des polices libres pour les pages web (SIL Open Font License, liste dans `atlas/page/polices/LICENCES.txt`) et deux voix de référence de
[Kyutai](https://huggingface.co/kyutai/tts-voices) (CC0). Belles voix, téléchargées à ta demande : Kokoro-82M (Apache 2.0), dont la voix Siwis vient du corpus
SIWIS (CC BY 4.0), avec sherpa-onnx (Apache 2.0) et espeak-ng (GPL 3) ; Qwen3-TTS (Apache 2.0) avec llama.cpp (MIT). Les outils d'Arduino (compilateur GCC, GPL 3 ; socles, LGPL 2.1 et Apache 2.0), téléchargés à ta demande, viennent du site d'Arduino ; ceux de l'ESP32 (compilateur GCC, GPL 3 ; socle, LGPL 2.1 ; système ESP-IDF, Apache 2.0) viennent des dépôts d'Espressif ; la mémoire de démarrage du Pico (Raspberry Pi, en partie GPL 2) vient du dépôt de rp2040js. Les modèles, Ollama, Docker Desktop et les hébergeurs en ligne ont
leurs propres conditions : vérifie celles du modèle que tu installes.

### Strata (0.65.1, publié avec la 0.66)

[Strata](https://github.com/T-Crypt/strata), moteur MoE local facultatif, peut être relié à Atlas par son API compatible OpenAI. Avec lui comme avec llama.cpp ou vLLM, la réponse s'affiche au fur et à mesure ; les images et les outils passent si le moteur les accepte. [Détails et limites](Atlas_Transfert_Claude/docs_transfert/PLAN_0651_STRATA.md). 

### Cohérence conversationnelle (0.65.2, publiée avec la 0.66)

[Architecture, tests et limites](Atlas_Transfert_Claude/docs_transfert/PLAN_0652_COHERENCE.md).

### Version 0.66.0-exp : mémoire cognitive et conservation des acquis

La page **Ses progrès** relie les thèmes des sources et corrections autorisées aux compétences ACEE et réseaux DNGE actifs. Les révisions espacées des niveaux précédemment réussis utilisent les exercices d'entraînement séparés des examens ; une régression suspend la préférence native pour le domaine concerné. Nouvelles familles vérifiables : transfert, stockage et tension électrique. Les résultats natifs validés sont prioritaires en mode Évolution permanente si l'option des experts est activée et si la demande n'impose ni modèle, ni projet, ni outil. Le mini-datacenter dispose d'une comparaison des durées observées avant de disposer d'un réseau d'ordonnancement validé. La carte 3D relie les matières correspondantes sans inventer des synapses. Voir [note pour Claude](Atlas_Transfert_Claude/docs_transfert/PLAN_066_COGNITION.md). Indépendance générale, matières arbitraires et entraînement universel restent des objectifs.

**0.66 (lot 2)** : composition automatique de procédures de calcul vérifiables, examen natif distinct de l'entraînement, provenance des notes et projets autorisés, apprentissage des choix de mutation par matière, capteurs AMD Linux quand disponibles. Le moteur de langage général et l'agrégation énergétique universelle restent des objectifs de recherche.

**0.66** — Recherche locale documentée sans LLM sur des
questions usuelles, logique en monde ouvert pour les faits, calculs
techniques et composés en français, contrôle indépendant de la voie native.
Les moteurs LLM existants restent disponibles ; l'autonomie générale n'est
pas démontrée.

**0.66** — Prototype d'interprétation appris sans LLM, pour
trois intentions documentaires. Entraînement local et contrôle séparé.

**0.66** — Continuité documentaire dans une même discussion,
simulation CC idéale et apprentissage neuronal des résistances en parallèle.

**0.66 (lot 6)** — Connaissances web : repérage de déclarations
simples et oppositions lexicales, sans promotion automatique dans les
faits ACEE et sans faire passer les extraits pour des preuves.

**0.66 (lot 7)** — Exemples de programmation Python sans LLM
en mode strict : factorielle, PGCD, tri et primalité, contrôlés avant
restitution. Ce registre est fermé, non un générateur de code général.

**0.66 (lot 8)** — Raisonnement conditionnel à partir de
déclarations et règles universelles explicites dans les fiches web ;
sources par étape et prise en compte des négations. Sans LLM en mode strict.

**0.66 (lot 9)** — Analyse extractive locale des documents
joints (texte, recherche, comptage et limites visibles), avec conservation
des règles de confidentialité et sans appel au LLM.

**0.66 (lot 10)** — Composition typée de fonctions Python
sans LLM : assemblage de primitives, test des résultats et de la
non-modification des données avant remise du code.

**0.66 (lot 11)** — Apprentissage documentaire des sigles
déclarés dans les fiches publiques, recherche de leur développement
et gestion prudente des ambiguïtés sans LLM.

**0.66 (lot 12)** — Interprète local des reformulations de
programmation, plan typé, essai sur données explicites et révision
contrôlée dans la même discussion. Domaine fermé, non programmation
générale.

**0.66 (lot 13)** — Plan de plusieurs demandes indépendantes
en mode strict, orchestrant les compétences natives existantes et
signalant les abstentions, sans exécuter des tâches système.

**0.66 (lot 14)** — Essai autonome d'une autre implémentation
connue lorsque le programme natif échoue, double contrôle et abstention
si le repli échoue à son tour.

**0.66 (lot 15)** — Synthèse inductive à partir d'exemples :
Atlas compose une expression Python nouvelle dans une grammaire typée,
sans LLM ni exécution du texte utilisateur. En mode strict, demande
« Apprends une fonction : », puis quatre exemples minimum et un bloc
« Vérifie : » de deux entrées inédites minimum. Entiers, chaînes et
résultats booléens ; aucune garantie de généralisation hors exemples.
Le rapport « Ses progrès » indique les validations réussies.

**0.66 (lots 16–19)** — Reprises documentaires du dernier
échange, explication de la voie réellement comprise, correction de
fonctions par nouveaux exemples (contrôles historiques conservés,
sauf correction explicite) et composition de traitements de données
avec conditions, parcours et agrégations. Banc de quatre mini-applications
(stocks, capteurs, documents, scolarité), interprète et artefact Python
testés séparément ; aucune exécution de projet utilisateur. Fonctionne
localement sur CPU sans LLM en mode strict. La compréhension universelle,
la programmation libre et l'autonomie générale restent non démontrées.

### Version 0.69.0-exp : coopération des compétences et évolution vérifiable

Travail commencé sous le numéro 0.67. Le mode strict accepte une chaîne typée
de huit étapes au maximum, avec transfert de valeurs entre compétences,
par exemple « Convertis 0x2A en décimal puis ajoute 5 ». Il distingue la
consultation d'un résultat neuronal réellement publié et vérifié du calcul
exact de secours. ACEE étudie trois niveaux de composition, DNGE/ANRE disposent
d'un exercice composé à partitions séparées et DNGE compare une amorce d'encodeur
transférée à une initialisation fraîche, à budget égal. L'apprentissage fédéré
contrôle localement chaque moyenne et peut conserver les poids précédents.
« Projet natif : » propose trois fichiers Python issus de la grammaire validée
existante. « Ses progrès » indique les contrôles réservés et abstentions ;
aucune mesure d'intelligence générale n'est estimée. Aucune suppression de mode
ou changement de thème ; Ollama reste disponible. Voir la note
[Claude 0.67](Atlas_Transfert_Claude/docs_transfert/PLAN_067_AUTONOMIE.md).

[Manuel : collaboration neuronale, chaînes et projets natifs](docs/MANUEL.md#cooperation-native).

**0.69 — lot d'approfondissement** : routeur neuronal local entraîné par
classification douce sur des formulations FR/EN, extraction et contrôle
séparés des arguments ; fusion expérimentale de réseaux de même architecture
avec validation et test scellé ; inférence causale exacte sur modèles binaires
fournis ; savoir-faire numériques réutilisables dans la bibliothèque de skills
existante, avec création explicitement demandée et contrôles réservés.
[Manuel : routeur appris et savoir-faire natifs](docs/MANUEL.md#intelligence-native).

**0.69 — approfondissement multimoteur :** une synthèse documentaire par
aspects, un graphe de programmes natifs à branches et sorties multiples,
la division/recomposition contrôlée de groupes neuronaux, la médiane
fédérée si la moyenne régresse et un examen multimoteur sans apprentissage
du corpus d'examen. Les contrôles internes ne prouvent pas l'autonomie
universelle. Voir le [manuel](docs/MANUEL.md#intelligence-native).

**0.69 — distillation entre architectures :** DNGE compare sur CPU deux
entraînements identiques en budget, l'un imitant un donneur archivé de la
même tâche. Le transfert doit battre le témoin et le réseau actif sur
validation, puis ne pas régresser sur le test scellé. Aucun LLM requis ;
le transfert reste limité aux tâches compatibles.

**0.69 — contexte documentaire et induction conditionnelle :** comparaison
FR/EN de deux sujets sur un aspect à partir d'extraits actifs ; reprise d'un
autre aspect dans la même discussion. La synthèse inductive peut aussi
chercher une condition numérique et deux expressions à partir d'exemples.
L'examen externe contrôle une nouvelle entrée, distincte des exemples.
En secours, un pas fédéré réduit peut conserver les progrès utiles de
contributions distribuées hétérogènes, sans accepter de régression mesurée.

**0.69 — compression neuronale mesurée :** pour les matières presque
parfaitement maîtrisées, comparaison de deux entraînements d'un réseau
élagué (avec ou sans distillation). Activation uniquement à taille
réduite et sans régression de validation ni du meilleur test scellé.

**0.69 — lots 7 à 12, nouveaux moteurs natifs expérimentaux :** questions
documentées FR/EN/ES/DE, extraits locaux sourcés, vérification de l'intégrité
des pages collectées avant priorisation du curriculum, regroupement/tri/
limitation dans les programmes natifs, archivage d'un réseau distribué
alternatif vérifié pour la distillation, bilan d'examen par couverture,
réponses et rejets. Ce périmètre reste borné : ni génération libre ni
indépendance universelle des LLM démontrée.
