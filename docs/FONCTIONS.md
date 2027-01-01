# Toutes les fonctions d'Atlas

Chaque écran et chaque fonction, avec un lien vers sa fiche du [manuel](MANUEL.md).

Retour au [README](../README.md).

## En bref

- **Discuter** avec une IA qui tourne sur ton PC, à l'écrit ou à la voix, et chercher sur le web avec ses sources.
- **Agir à ta place** : tu confies un but et un dossier, Atlas travaille étape par étape, puis te rend compte. Tout changement s'annule. Il peut aussi [travailler à heure fixe](MANUEL.md#taches-programmees).
- **Choisir la bonne IA** : un catalogue ouvert sur Hugging Face et Ollama, trié selon ton PC, des IA gardées dans leur format d'origine, et une proposition
  de mise à jour quand elles évoluent.
- **Faire travailler plusieurs IA** : Atlas choisit laquelle répond selon ta demande. Une IA peut préparer, une autre répondre, une troisième relire.
- **Travailler sur tes fichiers** : lire PDF, Word, Excel, PowerPoint, LibreOffice, EPUB, archives, code et images, même scannés, et créer de vrais documents, PDF compris.
- **Créer des pages web soignées** : tu décris, l'IA écrit, Atlas fait le design. Tu retouches ensuite à la souris, et tu télécharges le site.
- **Programmer** : écrire, tester et corriger du code en 18 langages, dans un bac à sable.
- **Se souvenir** de tes préférences, de tes notes et de tes projets.
- **Te laisser la main** : [tout ce qu'Atlas a créé](MANUEL.md#creations) est montré brique par brique. Tu éteins, tu rallumes, tu supprimes ou tu reprends.
- **Se relier à ton quotidien**, si tu l'ouvres : Gmail, Agenda et Drive, un navigateur à part, tes logiciels Windows et ton téléphone.
- **Appeler du renfort**, si tu le veux : IA en ligne gratuites, outils MCP ou autres PC.
- **Expérimenter** : fabriquer une variante d'une IA et la comparer à l'originale sur les mêmes questions.
- **Régler sa puissance** : « Configuration » dose le processeur, la carte graphique et la mémoire, et choisit quand Atlas apprend. « Tout arrêter » coupe tout jusqu'à « Reprendre ».
- **Protéger ton PC** : arrêt si la carte graphique chauffe trop, bouton « Tout arrêter », contrôle de tes appareils, de ton site et de ton code.

## Tous les écrans et toutes les fonctions

Le menu a huit entrées, et cette page suit le même ordre. [Où se trouve chaque outil ?](MANUEL.md#menu) dit quoi ouvrir. Les outils avancés sont rangés sous
« Plus d'outils » ; le Mode expert les montre tout le temps. Chaque lien mène à la fiche du [manuel complet](MANUEL.md) : à quoi ça sert, comment régler, un exemple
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
| [Question](MANUEL.md#poser-question) | La réponse s'écrit en direct, jusqu'au bout même sur plusieurs milliers de lignes. Tu peux modifier ta question ou régénérer la dernière réponse. |
| [Calcul direct](MANUEL.md#calcul-direct) | `= 1250*1.2` donne le résultat exact, sans IA. |
| [Modèle](MANUEL.md#modele-chat) | Choisit l'IA qui répond. « Automatique » prend le meilleur modèle installé qui tient dans ton PC. |
| [Options du message](MANUEL.md#options-message) | Un bouton montre ou cache tous les réglages ci-dessous. Cachés, ils restent actifs, et ce que tu as changé est écrit à côté. |
| [Mode](MANUEL.md#mode-chat) | « Généraliste » pour tout, « Développeur » pour le code. |
| [Style](MANUEL.md#style-reponse) | Normal, Concis, Détaillé, Pédagogue, Formel ou Personnalisé. |
| [Cohérence des discussions](MANUEL.md#coherence-discussion) | Contexte structuré, rappel et relecture locale facultative. |
| [Agent et Skills](MANUEL.md#agent-chat) | Ajoute un spécialiste ou une méthode à la consigne, tout seul ou selon ton choix. |
| [Internet](MANUEL.md#internet-chat) | Automatique, Forcé, Désactivé, ou Approfondie : jusqu'à 12 pages lues, puis un rapport avec ses sources. |
| [Vraies photos et brochages](MANUEL.md#photo-originale) | Atlas affiche l'image d'origine avec son lien, ou dit qu'il n'a rien trouvé. Les broches des ESP32-WROOM-32 et 32E sont comparées à un tableau vérifié. |
| [Documents cités](MANUEL.md#documents-cites) | [M1] vient de ta mémoire, [S1] du web : le titre est sous la réponse, et un numéro inventé est signalé. |
| [Réflexion](MANUEL.md#reflexion) | Le modèle réfléchit avant de répondre : plus lent, meilleur sur les questions difficiles. |
| [Réflexion automatique](MANUEL.md#reflexion-automatique) | Allumée seulement quand la question est difficile, ou quand tu dis qu'il a mal compris. |
| [Quand il répond à côté](MANUEL.md#comprendre-demande) | Il garde ta demande et le début de la discussion en tête, consulte son manuel et repart de ta question si tu le corriges. Si tu trouves son code trop simplifié, il relit ton projet joint. Une réponse partie dans une autre langue est refaite en français. |
| [Corriger Atlas](MANUEL.md#corriger-atlas) | Donne la bonne réponse dans la discussion : il en fait une fiche, relue la prochaine fois, et un exercice. |
| [Retiens-le](MANUEL.md#retiens-le) | Garde la bonne réponse après une correction, pour les prochaines fois et pour l'entraînement. |
| [Mémoire](MANUEL.md#memoire-chat) | Cherche dans tes notes et documents les passages utiles. |
| [Niveau](MANUEL.md#non-censure) | Normal, Non censuré ou Extrême. Les deux derniers utilisent un modèle local sans refus, adapté à ton PC et téléchargé avec ton accord. Si une IA plus forte tient sur ton PC, le bandeau la propose sans l'imposer. Retour à Normal à chaque ouverture. |
| [Plugins](MANUEL.md#connecteurs-chat) | Laisse l'IA utiliser tes plugins et tes connecteurs allumés, quand ils sont utiles. |
| [Experts réseau](MANUEL.md#experts-reseau) | Demande l'avis des autres PC que tu as inscrits. |
| [Travail à plusieurs](MANUEL.md#travail-a-plusieurs) | Une IA prépare, une autre répond, une troisième relit. Un petit programme est essayé dans Docker, puis corrigé. |
| [Joindre un fichier](MANUEL.md#joindre-fichier) | Glisse un PDF, un Word, un Excel, un PowerPoint, une archive, du code ou une image sur le chat, ou colle une capture : une miniature montre le contenu de chacun, et reste dans la conversation. Atlas le relit quand tu en reparles plus loin. La taille se règle. Les totaux des tableaux sont calculés par Atlas. |
| [Lire un long fichier en entier](MANUEL.md#lire-en-entier) | L'IA lit le fichier partie par partie jusqu'à la fin, et reprend si tu l'arrêtes. |
| [Joindre un dossier](MANUEL.md#joindre-dossier) | Un dossier entier avec ses sous-dossiers, par son bouton ou glissé sur le chat. L'IA voit l'arborescence et lit les fichiers utiles à ta demande. Ton dossier d'origine n'est pas modifié. |
| [Dossier complet en .zip](MANUEL.md#dossier-complet) | Atlas rend tout le projet avec son arborescence : fichiers changés à leur place, tous les autres intacts. |
| [Formats lus et créés](MANUEL.md#formats-fichiers) | PDF, Office, LibreOffice, RTF, EPUB, ZIP, 7z, TAR. E-mails, bases SQLite, sons et formats inconnus sont lus aussi. Les RAR sont lus ; en créer demande WinRAR. Les anciens `.doc` et `.ppt` demandent LibreOffice. |
| [Télécharger](MANUEL.md#telecharger) | Chaque fichier s'enregistre tel quel ou compressé : 7z par défaut, ZIP, ou RAR si WinRAR est installé. Le dossier se choisit au moment du téléchargement. |
| [Dossier des téléchargements](MANUEL.md#telechargements-reglages) | Paramètres, « Téléchargements » : format et dossier de départ, Téléchargements de Windows par défaut. |
| [Créer un document](MANUEL.md#creer-document) | « Fais-moi un PDF… » : Atlas fabrique le vrai fichier et t'en montre une miniature. « Exporter en PDF » marche sous chaque réponse, « Télécharger le dossier » dès qu'il y a plusieurs fichiers. |
| [Fichier protégé](MANUEL.md#fichier-protege) | Atlas demande le mot de passe d'un PDF ou d'une archive, s'en sert une fois et l'oublie. |
| [Images](MANUEL.md#images-vision) | Un modèle « Vision » regarde photos et captures d'écran, sur ton PC. « Tout installer » l'ajoute ; s'il manque, Atlas le propose en un clic. |
| [Retenir une image](MANUEL.md#retenir-image) | Garde le texte que tu as vérifié. Sans ce clic, Atlas ne retient rien de sa réponse sur l'image. |
| [Dictée](MANUEL.md#dicter) | Ta parole transcrite sur ton PC. S'installe en option. |
| [Belles voix](MANUEL.md#belles-voix) | « Lire » lit une réponse avec les voix de Windows, ou une voix plus naturelle à installer : Kokoro (0,4 Go, sur le processeur) ou Qwen3-TTS (2,3 Go, sur la carte graphique). |
| [Changer de voix](MANUEL.md#changer-voix) | Une seule famille installée à la fois : la nouvelle remplace l'ancienne, supprimée seulement quand la nouvelle est essayée. |
| [Ma voix](MANUEL.md#ma-voix) | Qwen3-TTS peut lire avec un timbre proche du tien. L'enregistrement reste sur ton PC et s'efface d'un bouton. |
| [Code à droite](MANUEL.md#code-a-droite) | « Ouvrir à droite » affiche un bloc de code en grand à côté de la discussion : lignes numérotées, couleurs, versions, « Exécuter », copie et téléchargement. |
| [Aperçu](MANUEL.md#apercu-artefact) | Affiche à droite une page web, un dessin SVG ou un schéma Mermaid, dans un cadre isolé. |
| [Belles pages web](MANUEL.md#page-web) | « Crée une page web pour… » : l'IA écrit le contenu, Atlas ajoute le design et propose trois versions. Polices, icônes et dessins sont écrits dans la page : rien n'est chargé sur Internet. |
| [Style et couleurs](MANUEL.md#page-style) | 18 styles, clair et sombre, polices, fond, animations, couleurs tirées d'un logo ou d'une photo, sans relancer l'IA. |
| [Ambiance d'un site](MANUEL.md#page-ambiance) | Reprend les couleurs et les formes d'un site que tu aimes, sans copier ses textes ni ses images. |
| [Retoucher à la souris](MANUEL.md#page-retoucher) | Clique dans la page pour changer un texte, une photo, une couleur ou l'ordre. Chaque geste s'annule. |
| [Contrôle de la page](MANUEL.md#page-controle) | Contraste, débordements et textes à compléter, sur téléphone et sur ordinateur. « Corriger » règle l'essentiel sans IA. |
| [Site de plusieurs pages](MANUEL.md#page-site) | 13 blocs prêts (galerie, tarifs, avis, questions, formulaire…), pages avec menu commun, et le site complet à télécharger. |
| [Mes fichiers](MANUEL.md#mes-fichiers) | Les documents créés par Atlas (PDF, `.docx`, `.xlsx`, `.pptx`, archives, code) vont dans `Documents\Atlas`. L'ancienne version est gardée. Un ou plusieurs se téléchargent ensemble, compressés ou non. |
| [Recherche](MANUEL.md#retrouver-conversation) | Fouille les titres et les messages de toutes les conversations. |
| [Exporter, supprimer](MANUEL.md#exporter-conversation) | Enregistre une conversation en fichier texte, ou l'efface définitivement. |
| [Partager](MANUEL.md#partager-conversation) | Fabrique une page web à envoyer toi-même. Atlas ne met rien en ligne. |
| [Conversation éphémère](MANUEL.md#conversation-ephemere) | Rien n'est écrit sur le disque ni appris. Elle disparaît quand tu fermes Atlas. |
| [Corriger le sujet](MANUEL.md#corriger-sujet) | Sous une réponse, dis à Atlas s'il a mal reconnu le sujet. Il apprend de cette correction. |

Atlas dessine aussi des graphiques en barres, en courbes ou en camembert, et affiche les formules mathématiques. « Exécuter », sur un bloc de code,
le lance dans Docker.

#### Confier un travail

Dans le chat, Atlas répond. Ici, il agit : il lit, trie, calcule, écrit des fichiers et contrôle son résultat. La réussite dépend de ton IA : une petite se perd vite.

| Fonction | Ce qu'elle fait |
|---|---|
| [Donner un but](MANUEL.md#confier-travail) | Un résultat à atteindre et, si besoin, un dossier. Atlas n'en sort jamais, sauf par une commande que tu as autorisée. |
| [Coder dans un dossier](MANUEL.md#coder-dossier) | Atlas cherche dans le code, le modifie, lance les tests et se corrige. Il montre chaque commande et attend ton accord. |
| [Continuer la conversation](MANUEL.md#continuer-travail) | Une précision pendant le travail, ou une nouvelle demande quand il est fini, dans le même dossier. |
| [Avant et après](MANUEL.md#avant-apres) | Les lignes retirées et ajoutées dans chaque fichier. |
| [Demander une nouvelle fonction](MANUEL.md#ajouter-fonction) | « Ajoute un minuteur à Atlas » : il écrit un module à part, l'essaie, et toi seul l'installes. |
| [Mes ajouts](MANUEL.md#gerer-ajouts) | Ouvrir, changer, éteindre ou supprimer chaque fonction ajoutée. |
| [Une IA qui dit « je ne peux pas »](MANUEL.md#capacites-atlas) | Toutes les IA reçoivent la fiche de ce qu'Atlas sait faire. Il corrige sous la réponse si l'une la nie. |
| [Le programme d'Atlas](MANUEL.md#programme-atlas) | Atlas modifie une copie de son propre programme, la teste et te laisse l'essayer. |
| [Corriger une panne](MANUEL.md#corriger-panne) | À partir d'une erreur des journaux, Atlas prépare et teste une correction sur une copie. Toi seul l'installes. |
| [Installer ta version](MANUEL.md#programme-installer) | Toi seul l'installes, au prochain démarrage, avec sauvegarde et retour à la version officielle. |
| [Droits](MANUEL.md#droits-travail) | Une case par possibilité, pour ce travail seulement. Envoyer, acheter ou publier demande ton accord à chaque fois. |
| [Choisir l'agent](MANUEL.md#agent-travail) | Un de tes agents fait le travail, avec sa méthode, son IA et ses droits maximum. Aussi dans les tâches programmées. |
| [Sur un autre PC](MANUEL.md#travail-distance) | L'Atlas d'un PC relié fait le travail, avec ses propres accès. À permettre sur ce PC-là. |
| [Plan](MANUEL.md#plan-travail) | Atlas montre ses étapes, que tu peux corriger avant le départ. |
| [À blanc](MANUEL.md#travail-a-blanc) | Atlas montre ce qu'il ferait, sans changer un fichier. |
| [Apprendre un disque](MANUEL.md#apprendre-pc) | Lit tes documents en entier, en fond, et écrit une fiche pour chacun. Tes PC reliés peuvent aider. |
| [Ranger un dossier](MANUEL.md#ranger-dossier) | Atlas propose, tu valides, et tout s'annule. |
| [Journal des actions](MANUEL.md#journal-actions) | Tout ce qu'Atlas a lu, écrit et déplacé, avec « Annuler ». |
| [Suivre, arrêter, annuler](MANUEL.md#suivre-travail) | Le journal de chaque action. « Annuler les changements » remet le dossier comme avant. |
| [Bon résultat, À revoir](MANUEL.md#avis-travail) | Ton avis devient une méthode, relue pour un travail proche. |
| [Réglages](MANUEL.md#reglages-agent) | Limites d'actions et de temps, accord avant chaque modification, reprise après une coupure. |

![Un travail confié à Atlas](captures/agent.webp)

#### Tâches programmées

Atlas doit être ouvert à l'heure prévue. Dans le chat, « Chaque lundi à 9 h, résume… » prépare la tâche, et tu confirmes.

| Fonction | Ce qu'elle fait |
|---|---|
| [Programmer](MANUEL.md#taches-programmees) | Un travail qui part tout seul, avec ses propres droits. |
| [Quand](MANUEL.md#tache-quand) | Tous les jours, certains jours, toutes les x heures ou une fois. Rattrapage si le PC était éteint. |
| [Rappel](MANUEL.md#tache-rappel) | Une phrase à te rappeler, sans travail. |
| [Résultats et remarques](MANUEL.md#suivre-tache) | Ta remarque est relue la fois suivante. |
| [Notifications](MANUEL.md#notifications) | Windows te prévient quand c'est fini ou quand Atlas t'attend. |

#### Projets

Un projet réunit des conversations qui partagent les mêmes consignes et les mêmes fichiers.

| Fonction | Ce qu'elle fait |
|---|---|
| [Réglages](MANUEL.md#projet-reglages) | Nom, instructions ajoutées à chaque conversation, modèle, mode, Internet et agent par défaut. |
| [Connaissances](MANUEL.md#projet-fichiers) | Des fichiers dont Atlas donne les passages utiles au modèle. |
| [Mémoire du projet](MANUEL.md#projet-memoire) | Un résumé des décisions prises, que tu peux corriger. |
| [Exporter, importer, archiver](MANUEL.md#projet-exporter) | Le projet entier dans un `.zip`, pour le garder ou l'ouvrir sur un autre PC. |

#### Studio autonome

Tu décris un programme. Atlas écrit les tests, puis le code, l'exécute et corrige ses erreurs. Des tests réussis ne prouvent pas que le programme est parfait.

| Fonction | Ce qu'elle fait |
|---|---|
| [Créer un programme](MANUEL.md#studio-projet) | Cahier des charges, langage et nombre d'essais. |
| [Corriger un code](MANUEL.md#studio-corriger) | Part de ton fichier et, si tu veux, de tes propres tests. |
| [Avis d'autres PC](MANUEL.md#studio-options) | Envoie le cahier des charges, et le code si tu l'autorises, à tes PC inscrits. |
| [Bibliothèques externes](MANUEL.md#studio-bibliotheques) | Permet des paquets Python et JavaScript approuvés. |
| [Projets réalisés](MANUEL.md#studio-resultats) | Relis les fichiers et les tests, ou télécharge le projet, compressé ou non. |
| [Docker](MANUEL.md#docker) | Le bac à sable sans Internet où tourne le code. Sans lui, le chat marche, pas le Studio. |

**18 langages exécutés** : Python, JavaScript, TypeScript, C, C++, Rust, Go, Java, Ruby, PHP, Haskell, Dart, Swift, Bash, Perl, Julia, Elixir et R.

![Le Studio autonome](captures/studio.webp)

#### Atelier PCB

Tu décris un circuit. Ton IA locale choisit les composants et les relie, puis [KiCad](https://www.kicad.org) dessine le schéma, simule, trace les pistes et contrôle la carte.
Tout se passe sur ton PC. Atlas ne commande rien.

| Fonction | Ce qu'elle fait |
|---|---|
| [Dans la discussion](MANUEL.md#pcb-discussion) | « Crée un PCB avec un ESP32 et un relais » : circuit, simulation, carte et fichiers arrivent dans la réponse. Un changement se demande de la même façon. |
| [Créer une carte](MANUEL.md#atelier-pcb) | Depuis une phrase, ou l'un des 12 circuits modèles déjà vérifiés : Arduino Nano et Uno, ESP32, Raspberry Pi et Pico, relais, moteurs, alimentations. |
| [Installer KiCad](MANUEL.md#installer-kicad) | En un clic : 1 Go à télécharger, 10 Go sur le disque. |
| [Partir d'une image](MANUEL.md#pcb-image) | Une IA qui voit recopie un schéma. C'est un brouillon : tu dois le comparer avant de fabriquer. |
| [Corriger](MANUEL.md#pcb-corriger) | Change un composant ou un fil toi-même, ou demande-le à l'IA. Atlas refait ses vérifications. |
| [Trouver un composant](MANUEL.md#pcb-bibliotheque) | Plus de 20 000 composants des bibliothèques de KiCad, en plus de la soixantaine qu'Atlas connaît bien. Pour ceux-là, compare avec la notice : Atlas ne connaît pas leurs limites. |
| [Catalogue du commerce](MANUEL.md#pcb-catalogue) | Facultatif, 520 Mo : plus de 600 000 composants en stock chez JLCPCB, avec prix et notices, cherchés sur ton PC. |
| [Pièces et prix](MANUEL.md#pcb-acheter) | Une référence en stock pour chaque pièce de ta carte, le boîtier comparé, le prix estimé. Atlas ne commande rien. |
| [Simuler](MANUEL.md#pcb-simulation) | Le circuit animé : LED, relais, moteurs, boutons, lumière. Tu règles l'essai et les sorties de la carte programmable. |
| [Des pièces comme en vrai](MANUEL.md#pcb-realiste) | L'essai est refait avec des pièces dans leurs tolérances, une pile qui faiblit, un moteur qui force au démarrage et une bobine qui rend son énergie. |
| [Programme Arduino, Pico ou ESP32](MANUEL.md#pcb-programme) | Uno, Nano, ATmega328P, Raspberry Pi Pico et ESP32 : ton vrai programme est exécuté avec le circuit, avec sa console série. Ton IA peut l'écrire, et les erreurs sont expliquées en français. Outils à télécharger : 60 Mo pour Arduino, 140 Mo pour le Pico, 514 Mo pour l'ESP32. Sans Wi-Fi ni Bluetooth. |
| [Fichiers Gerber](MANUEL.md#pcb-gerber) | Le ZIP pour le fabricant, le schéma en PDF, la liste des composants et le projet KiCad. Aucun Gerber tant que KiCad trouve une erreur. |
| [230 V et lithium](MANUEL.md#pcb-danger) | Atlas refuse une carte alimentée par la prise, une puce qui reçoit trop de volts ou un régulateur trop chargé. Pour le reste, un avertissement, puis ton accord. |

![Un circuit créé dans la discussion](captures/pcb-discussion.webp)

![L'Atelier PCB](captures/atelier-pcb.webp)

#### Savoir technique

Pannes, mesures, réparations et pièces de remplacement. Quand ta question parle d'une panne ou d'électronique, et seulement dans ce cas, Atlas donne à l'IA les fiches utiles, affiche les dangers avant la réponse et les liens dessous.

| Fonction | Ce qu'elle fait |
|---|---|
| [75 fiches de dépannage](MANUEL.md#savoir-technique) | Déjà dans Atlas, avec leurs sources : sécurité, mesures, consoles, PC, téléphones, appareils de la maison, Arduino, ESP32, Raspberry Pi. |
| [Diagnostic pas à pas](MANUEL.md#diagnostic-console) | Une question à la fois, tes mesures au multimètre comprises, jusqu'à la pièce à contrôler : PlayStation, Xbox, Switch, 3DS, Steam Deck, manettes, consoles rétro. |
| [18 bibliothèques à télécharger](MANUEL.md#savoir-bibliotheques) | iFixit, Electronics Stack Exchange, cours LibreTexts… De 20 Mo à 4,3 Go chacune, lues ensuite sans Internet. |
| [20 sites à connaître](MANUEL.md#savoir-sites) | En plusieurs langues, avec un bouton pour les faire apprendre à Atlas. |

Ces conseils ne remplacent ni la notice de l'appareil, ni un professionnel : le 220 V et un condensateur chargé peuvent tuer.

![Le Savoir technique](captures/savoir-technique.webp)

#### Explorateur web et apprentissage web

L'**apprentissage web** (la veille) étudie tes thèmes dans une liste de sites : pages entières, liens utiles, schémas et photos, puis fiches de savoir-faire. L'**explorateur** choisit lui-même ses recherches et rédige des notes.
Ils ne font que lire, et seulement quand Atlas est ouvert.

**Apprendre un site** lit un seul site en entier et en tire des fiches de savoir-faire. Tu colles un lien, et Atlas n'en sort jamais.

| Fonction | Ce qu'elle fait |
|---|---|
| [Apprendre un site entier](MANUEL.md#apprendre-site) | Rubriques, discussions, tutoriels, cours, PDF, schémas et photos d'un forum ou d'un cours en ligne. |
| [Suivre la lecture](MANUEL.md#apprendre-site-suivi) | Pages apprises, temps restant, pause, reprise après un redémarrage, conclusion et fiches. |
| [Régler la lecture](MANUEL.md#apprendre-site-reglages) | Nombre de pages, images, et heures de travail, par exemple la nuit. |
| [Lancer une exploration](MANUEL.md#explorateur-lancer) | Un sujet, ou tes objectifs, puis une note par page utile et une synthèse. |
| [Fiches et skills avec leurs sources](MANUEL.md#explorateur-fiches) | « Apprends sur Internet comment… » : une fiche où chaque point cite sa page, et un skill si deux sites décrivent une méthode. |
| [Explorer régulièrement](MANUEL.md#explorateur-horaires) | Fréquence, heures permises et accord avant chaque départ. Coupé au départ. |
| [Sites permis et interdits](MANUEL.md#explorateur-sites) | Tout le web public, ou seulement ta liste. |
| [Nombre de pages](MANUEL.md#explorateur-pages) | Une limite par exploration et une par jour. |
| [Veille](MANUEL.md#veille) | Tes thèmes et tes sites de confiance, avec des packs de documentation par langage. |
| [Lecture approfondie](MANUEL.md#veille-profonde) | L'IA locale suit les liens qui parlent de ton thème, sans quitter le site, regarde les images et écrit des fiches. |
| [Suivre la veille](MANUEL.md#veille-suivi) | Ce qu'Atlas étudie, ses fiches, un bouton pour tout arrêter et un autre pour lire un site de ta liste en entier. |
| [Rythme de la veille](MANUEL.md#veille-rythme) | Intervalle et nombre de pages, ou un cycle immédiat. |

![Apprendre un site entier](captures/apprendre-un-site.webp)

#### Skills et agents

Un **skill** est une méthode, un **agent** est un spécialiste. Atlas en fournit 6 et 12, et n'utilise que ceux qui sont activés.
Pour créer les tiens, écris « Crée un agent qui relit mes devis » dans la discussion : Atlas rédige la fiche et un clic l'ajoute.

| Fonction | Ce qu'elle fait |
|---|---|
| [Trouver et activer](MANUEL.md#skills-activer) | Cherche dans la bibliothèque et active ce qui te sert, ou toute la liste d'un coup. |
| [Faire relire skills et agents](MANUEL.md#relire-fiches) | Ton IA locale lit toutes les fiches de la liste et dit lesquelles sont conseillées, à vérifier ou déconseillées. Tu allumes ou éteins ensuite d'un clic. |
| [Créer dans la discussion](MANUEL.md#creer-discussion) | Une phrase, puis « Ajouter à Atlas ». Une bonne réponse devient aussi un skill en un clic. |
| [Demander à Atlas](MANUEL.md#demander-skill) | La même chose depuis la fenêtre « Skills & agents ». |
| [Écrire soi-même](MANUEL.md#skill-creer) | Un formulaire guidé, avec des modèles prêts à remplir. |
| [Essayer](MANUEL.md#essayer-fiche) | Ton IA répond avec la fiche, sans rien enregistrer. |
| [Depuis un fichier](MANUEL.md#fiche-fichier) | Glisse un `.md` ou un `.zip`. Tout arrive éteint, sans programme. |
| [Skills, IA et droits d'un agent](MANUEL.md#creer-agent) | Un plafond : un agent ne peut jamais s'ajouter un droit. |
| [Évolution autonome](MANUEL.md#evolution-skills) | Ce qu'Atlas crée de lui-même : Proposer, Semi-auto ou Auto. Chaque version est gardée. |
| [Variantes d'un skill](MANUEL.md#variantes-skill) | Chaque essai d'amélioration est gardé avec sa note. Le suivant peut repartir de n'importe lequel. |
| [Skills d'un projet](MANUEL.md#proposer-skills-projet) | Regarde un dossier et propose ce qui lui convient. |
| [Choix automatique](MANUEL.md#choix-automatique) | Atlas choisit seul à chaque message, dit pourquoi, et retient tes « Bon choix » et « Mauvais choix ». |
| [Indexer](MANUEL.md#index-skills) | Une petite IA locale compare le sens des fiches : une fiche en anglais répond à une demande en français. |
| [Import GitHub](MANUEL.md#skills-github) | Copie les textes de skills publics sous licence libre, jamais leurs programmes. |

#### Plugins

| Fonction | Ce qu'elle fait |
|---|---|
| [Gérer](MANUEL.md#plugins) | Allumer, éteindre, mettre à jour, revenir en arrière ou retirer, avec l'état réel de chacun. |
| [Trouver](MANUEL.md#plugins-decouvrir) | Plus de 400 plugins dans 25 domaines, avec éditeur, version, compte demandé et ce qui est vérifié ou non. |
| [Ajouter](MANUEL.md#plugins-ajouter) | Un plugin à toi, au format Claude ou Codex : `.zip`, dossier du PC ou du NAS, adresse GitHub. |
| [Dans la discussion](MANUEL.md#plugins-chat) | Atlas propose le plugin utile, montre lequel a servi, et garde un savoir-faire si tu confirmes la réussite. |

#### Connecteurs

| Fonction | Ce qu'elle fait |
|---|---|
| [Ajouter](MANUEL.md#connecteurs-ajouter) | Donne un outil MCP à ton IA : fichiers, page web, Git, heure… Node.js ou uv est nécessaire pour les connecteurs officiels. |
| [Règles](MANUEL.md#connecteurs-regles) | Pour chaque outil : Demander, Toujours autoriser ou Désactivé. |
| [Connecteur en ligne](MANUEL.md#connecteur-en-ligne) | Relie un service par son adresse `https`, avec une clé ou une connexion dans ton navigateur. |
| [Packs](MANUEL.md#packs) | Un fichier `.zip` qui réunit skills, agents et connecteurs. Rien n'est activé sans toi. |

#### Accès d'Atlas

Tout est fermé au départ, et Atlas ne peut rien ouvrir lui-même. [Ce que cet écran réunit](MANUEL.md#acces-atlas). « Accès total » ouvre [tous les disques du PC](MANUEL.md#acces-total), avec [cinq protections](MANUEL.md#protections-pc).

| Fonction | Ce qu'elle fait |
|---|---|
| [Relier Google](MANUEL.md#relier-google) | Lire Gmail, Agenda et Drive, avec une clé gratuite créée par toi. Compte dix minutes la première fois. |
| [Écrire dans Google](MANUEL.md#ecrire-google) | Brouillon, mail, rendez-vous ou fichier, montré avant chaque envoi. |
| [Navigateur d'Atlas](MANUEL.md#navigateur-atlas) | Une fenêtre à part, seulement sur les sites de ta liste. |
| [Logiciels du PC](MANUEL.md#logiciels-pc) | Lire une fenêtre, cliquer et écrire, dans les logiciels que tu permets, ou tous d'un coup. Échap, tenue une demi-seconde, l'arrête. Windows seulement. |
| [Voir l'écran](MANUEL.md#voir-ecran) | Une IA locale regarde l'image de la fenêtre et vise avec la souris. Plus lent et moins sûr. |
| [Jeux vidéo](MANUEL.md#jeux-video) | Touches tenues et partie suivie image par image, dans un logiciel marqué « Jeu ». |

#### Direction d'Atlas

Tu écris ici ce que ton IA locale doit devenir. Elle relit ce texte avant de répondre. Un petit modèle peut quand même oublier une règle.

| Fonction | Ce qu'elle fait |
|---|---|
| [Appliquer](MANUEL.md#direction-activer) | Active ou suspend toute la direction. |
| [Mission](MANUEL.md#mission) | Une ou deux phrases sur ce qu'elle doit devenir. |
| [Objectifs](MANUEL.md#objectifs) | Ce qu'elle doit savoir faire. Le Professeur et l'Explorateur y prennent leurs sujets. |
| [Règles](MANUEL.md#regles) | « Toujours » ou « Jamais », à suspendre d'un clic. |
| [Caractère](MANUEL.md#caractere) | Ton, longueur et franchise. |
| [Autonomie](MANUEL.md#autonomie-skills) | Dit si Atlas peut activer sans toi les skills qu'il écrit de lui-même. |
| [IA en ligne](MANUEL.md#direction-en-ligne) | Envoie ou non ta direction aux IA en ligne. Décoché au départ. |
| [Essayer et historique](MANUEL.md#direction-essayer) | Compare les réponses sans et avec ta direction, et reprend une des 100 dernières versions. |

### Mes IA et Catalogue IA

*Choisir, installer et comparer les IA.*

#### Modèles et moteur local

Menus « Mes IA installées », « Catalogue IA » et « Diagnostics & modèles ».

| Fonction | Ce qu'elle fait |
|---|---|
| [Mes IA installées](MANUEL.md#mes-ia) | La taille de chaque IA et celle qui est en mémoire. La disquette en installe une autre, l'essaie, puis la choisit dans le chat. « Tester » vérifie qu'une IA répond et mesure sa vitesse. |
| [Retrouver mes IA sur un nouveau PC](MANUEL.md#ia-nouveau-pc) | Chaque PC garde ses propres IA : comment remettre l'IA « Atlas », l'IA sans refus et tes discussions. |
| [Copier une IA depuis un autre PC](MANUEL.md#ia-autres-pc) | Une IA d'un PC relié arrive ici par la liaison chiffrée, sans la télécharger de nouveau. Coupé au départ. |
| [IA par défaut](MANUEL.md#ia-par-defaut) | L'IA qui répond à chaque ouverture d'Atlas. |
| [Qui fait quoi](MANUEL.md#qui-fait-quoi) | Atlas reconnaît le sujet de ta demande et prend l'IA installée la mieux placée. |
| [Une IA par sujet](MANUEL.md#ia-par-sujet) | Choisis toi-même l'IA du code, de l'électronique, des traductions ou des images. |
| [Comparer deux IA](MANUEL.md#comparer-ia) | La même question posée à deux IA installées, avec leurs vitesses. |
| [Supprimer une IA](MANUEL.md#supprimer-ia) | La poubelle rouge libère la place sur le disque, après une question. |
| [Catalogue](MANUEL.md#catalogue) | Une sélection d'IA récentes, en vert, orange ou rouge selon ton PC. |
| [Toute petite IA](MANUEL.md#petite-ia) | Atlas lui donne des consignes courtes : les longues lui font perdre le fil. |
| [La meilleure IA pour mon PC](MANUEL.md#meilleure-ia) | Trois modes : Économique, Équilibré, Performance maximale. |
| [Chercher une autre IA](MANUEL.md#chercher-ia) | Cherche sur Hugging Face, montre les tailles et la version conseillée. |
| [Ajouter une source](MANUEL.md#sources-ia) | Un éditeur, un dépôt Hugging Face ou une IA d'Ollama. |
| [Second moteur](MANUEL.md#second-moteur) | llama.cpp fait tourner les IA qu'Ollama ne sait pas installer, comme Qwen4. Atlas l'installe tout seul. |
| [Une IA déjà sur un disque](MANUEL.md#ajouter-gguf) | Utilise un fichier GGUF là où il est : autre disque, NAS ou LM Studio. |
| [Mettre à jour mes IA](MANUEL.md#maj-ia) | Atlas signale les nouvelles versions et les IA plus récentes. Tu décides, et l'ancienne revient si la nouvelle échoue. |
| [Fichiers d'origine](MANUEL.md#fichiers-origine) | Range chaque IA sous son vrai nom, au format GGUF, dans ton dossier. |
| [Moteur Ollama](MANUEL.md#moteur-ollama) | Le programme qui fait tourner les IA. Atlas lance le sien, sur le port 11435, et le ferme avec lui. |
| [Matériel détecté](MANUEL.md#materiel-detecte) | Mémoire, processeur et carte graphique lus sur ton PC. |
| [Carte graphique](MANUEL.md#carte-graphique) | Choisit la carte à utiliser, ou le processeur seul. |
| [Vulkan ou ROCm](MANUEL.md#moteur-amd) | Deux façons de faire calculer une carte AMD. |
| [Économie de mémoire](MANUEL.md#economie-vram) | Range la conversation de façon plus compacte dans la carte. |
| [Vitesse](MANUEL.md#mesurer-vitesse) | Mesure le modèle choisi, en tokens par seconde. |
| [Modèle précis](MANUEL.md#installer-par-nom) | Télécharge un modèle que tu connais déjà. |
| [Contexte maximal](MANUEL.md#contexte) | La quantité de texte que le modèle garde sous les yeux. |
| [Bits](MANUEL.md#bits-ia) | La précision de l'IA. Atlas dit si ta carte a la place pour mieux. |
| [Réponse maximale](MANUEL.md#reponse-maximale) | La longueur d'un morceau de réponse. L'IA reprend ensuite son texte là où il s'est coupé, jusqu'à la fin. |

![Mes IA installées](captures/mes-ia.webp)

![Le choix automatique de l'IA selon la demande](captures/qui-fait-quoi.webp)

#### IA en ligne

Facultatives, gratuites et **coupées au départ**. Elles sont souvent plus puissantes que l'IA de ton PC, mais ta demande passe par un hébergeur.

| Fonction | Ce qu'elle fait |
|---|---|
| [Autoriser](MANUEL.md#enligne-activer) | L'interrupteur général. Le décocher coupe tout, même une réponse en cours. |
| [Clé d'hébergeur](MANUEL.md#cle-hebergeur) | Relie ton compte gratuit. La clé reste dans le fichier `.env` de ton PC. |
| [Routeur Atlas](MANUEL.md#routeur) | Choisit une IA selon ta demande, change si elle est en panne ou épuisée, puis revient au modèle local. |
| [Quotas](MANUEL.md#quotas) | Atlas compte les limites gratuites avant d'envoyer. |
| [Leçons](MANUEL.md#lecons) | Garde les réponses utiles sur ton PC pour les relire plus tard. |

![L'écran IA en ligne](captures/ia-en-ligne.webp)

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
| [Voir et éteindre](MANUEL.md#creations) | Un interrupteur par brique. Éteinte, elle ne sert plus et Atlas ne la refait pas. |
| [Supprimer et reprendre](MANUEL.md#creations-corbeille) | Dit d'abord ce qui dépend de la brique, puis la met dans une corbeille. Elle revient comme elle était, ou s'efface pour de bon. |

### Apprentissage

*Mémoire, exercices, entraînement.*

#### Mémoire personnelle et mémoire locale

La **mémoire personnelle** retient de courtes phrases sur toi. La **mémoire locale** contient tes notes et tes documents. Les deux sont relues pour répondre, et seules les notes proches de ta question sont jointes :
elles ne modifient pas le modèle.

| Fonction | Ce qu'elle fait |
|---|---|
| [Comment Atlas apprend](MANUEL.md#facons-apprendre) | Souvenirs, compétences, neurones ou nouvelle IA : quatre choses différentes. |
| [Souvenirs](MANUEL.md#souvenirs) | Utilise, apprend, modifie ou efface ce qu'Atlas sait de toi. |
| [Ajouter un souvenir](MANUEL.md#ajouter-souvenir) | Écris-le ici, ou commence un message par « Retiens que ». |
| [Style personnalisé](MANUEL.md#style-personnalise) | Ta propre consigne, utilisée par le style « Personnalisé ». |
| [Ajouter une connaissance](MANUEL.md#ajouter-note) | Une note avec un titre, retrouvée quand elle est utile. |
| [Mes fiches](MANUEL.md#mes-fiches) | Écris tes propres savoir-faire, étape par étape. Atlas les suit quand ta question en parle. Tu peux les modifier, les éteindre ou les supprimer. |
| [Fiches écrites par une IA](MANUEL.md#fiches-ia) | Ton IA range tes explications, ou une autre IA répond à un prompt prêt à copier. Les fiches reçues restent « à vérifier » jusqu'à ta validation. |
| [Importer des documents](MANUEL.md#importer-documents) | Garde tes documents, ou un dossier entier avec ses sous-dossiers, en mémoire pour toutes les conversations. |
| [Retrouver une note](MANUEL.md#filtrer-notes) | Filtre, modifie ou supprime ce qui est enregistré. |
| [Index du contenu](MANUEL.md#index-memoire) | Atlas retrouve tes textes par les mots et par le sens, d'après leur contenu et non leur nom. Un petit modèle local, téléchargé seulement avec ton accord, relie le français au code et à l'anglais. |
| [Tout reprendre en entier](MANUEL.md#tout-reprendre) | Un seul bouton relit les documents, les sites et les pages du web, réécrit les fiches, refait l'index et trie les doublons. |
| [Faire relire la mémoire](MANUEL.md#relire-memoire) | Ton IA locale trie les fiches d'Atlas, les pages lues et tes documents : bon, douteux, hors sujet ou en double. Tu éteins ensuite d'un clic, sans rien supprimer. |

#### Mode Professeur et Examen

Le **Professeur** donne des exercices à ton IA locale, corrigés par deux IA en ligne. L'**Examen** lui pose des questions jamais apprises, pour mesurer un vrai progrès.

| Fonction | Ce qu'elle fait |
|---|---|
| [Séance](MANUEL.md#professeur-seance) | Lance des exercices sur un sujet. Il faut d'abord autoriser les IA en ligne. |
| [À toi de trancher](MANUEL.md#professeur-trancher) | En cas de désaccord, rien n'est appris avant ton choix. |
| [Erreurs corrigées](MANUEL.md#reviser-erreurs) | Les questions où tu as corrigé Atlas sont reposées à ton IA, de plus en plus tard tant qu'elle répond juste. |
| [C'est vérifié](MANUEL.md#correction-verifiee) | Ajoute une correction dont tu es sûr aux exemples du prochain entraînement. |
| [Réglages du Professeur](MANUEL.md#professeur-regler) | Séances régulières, horaires et nombre d'exercices. Coupé au départ. |
| [Passer un examen](MANUEL.md#examen-passer) | Compare avant et après un entraînement, et signale si l'écart peut venir du hasard. |
| [Réglages de l'examen](MANUEL.md#examen-regler) | Examen automatique à chaque version, nombre de questions et horaires. |
| [Tes questions](MANUEL.md#ajouter-question-examen) | Ajoute les tiennes. Elles ne sont jamais apprises. |

#### Tableau de notes

Atlas et d'autres IA répondent aux **mêmes 40 questions**, à chaque version. Une règle corrige, jamais une IA.

| Fonction | Ce qu'elle fait |
|---|---|
| [Classement](MANUEL.md#tableau-notes) | Note de chaque IA, par sujet, avec ses erreurs, son temps et l'écart avec Atlas. Il dit si cet écart peut venir du hasard. Une ligne par version d'Atlas. |
| [Passage](MANUEL.md#tableau-passer) | Atlas comme dans la discussion, tes IA installées seules, tes IA en ligne gratuites. Automatique à chaque version si tu le demandes. |
| [ChatGPT et les autres](MANUEL.md#tableau-coller) | Copie les questions, colle la réponse : Atlas la note. |

Limites : réponses courtes seulement. Le style, les longues discussions, les images et les vrais programmes ne sont pas notés, et les questions sont publiques.

#### Réflexes

De tout petits réseaux de neurones qu'Atlas crée lui-même à partir de ton usage. Ils l'aident à choisir, sans remplacer ton IA.

| Fonction | Ce qu'elle fait |
|---|---|
| [Les réflexes](MANUEL.md#reflexes) | Reconnaître le sujet d'une demande, prévoir la prochaine action, repérer un travail à surveiller, choisir un plugin, savoir si Internet est utile. |
| [Demander à Atlas ce qu'il fait](MANUEL.md#conscience) | Travaux en cours, bilan de la journée et raisons d'un blocage, lus dans son état réel. |
| [Atlas te prévient](MANUEL.md#conscience-prevenir) | Un avis si un appareil part en plein travail, si un travail échoue ou ne bouge plus. |
| [Atlas se répare](MANUEL.md#conscience-reparer) | Relance son moteur, une étape figée, la relecture ou un téléchargement, puis vérifie. |
| [Routes d'Atlas](MANUEL.md#routes) | Atlas chronomètre ses étapes, essaie des chemins plus courts et garde ceux qui font gagner du temps. |
| [Garder une réponse](MANUEL.md#garder-reponse) | La même question redonne tout de suite la réponse que tu as gardée. |
| [Mise en service](MANUEL.md#reflexe-service) | Un réseau est proposé s'il fait au moins 5 points de mieux sur des cas jamais vus. Il est retiré s'il baisse. |

#### Atlas-MoE & évolution : entraîner ton modèle

Le seul écran qui **modifie vraiment** le modèle, par une adaptation LoRA. Sans grosse carte, Atlas lit l'IA couche par couche depuis le disque : c'est plus lent, mais l'IA que tu utilises peut apprendre.

| Fonction | Ce qu'elle fait |
|---|---|
| [Modèle Atlas](MANUEL.md#modele-atlas) | Installe un modèle Qwen3 avec l'identité d'Atlas. |
| [Corrections](MANUEL.md#enseigner-correction) | Une question et sa bonne réponse, utilisées tout de suite puis à l'entraînement. |
| [Entraîner avec ma mémoire](MANUEL.md#entrainer-memoire) | Transforme souvenirs, notes et corrections en exercices. Tu décoches ce que tu ne veux pas. |
| [Sans grosse carte](MANUEL.md#entrainer-morceaux) | L'IA est lue morceau par morceau, ou entraînée par une machine NVIDIA reliée. Ton PC fait toujours passer l'examen final. |
| [Poids et modules](MANUEL.md#poids-prepares) | Prépare ce qu'il faut pour entraîner, environ 4 Go pour « mini ». |
| [Entraînement automatique](MANUEL.md#evolution-auto) | Se relance seul quand le PC est inactif et qu'il y a assez d'exemples. |
| [Étapes, exemples, progrès](MANUEL.md#entrainement-limites) | Durée et exigence. Une version sous le progrès minimal est refusée. |
| [Versions](MANUEL.md#versions-modele) | Change de version ou reviens au modèle d'origine. |

### Appareils connectés

*Téléphone, disques, NAS et autres PC.*

#### Mini-datacenter

Réunit la puissance de tes appareils : PC Windows, Linux et Mac, téléphones et tablettes, Raspberry Pi et NAS. Tout passe par une liaison chiffrée, chez toi ou par Tailscale.
Atlas essaie chaque répartition pour de vrai et garde la plus rapide : un appareil qui ralentit l'ensemble n'est pas utilisé.

| Fonction | Ce qu'elle fait |
|---|---|
| [Vue d'ensemble et modes](MANUEL.md#mini-datacenter) | Puissance mesurée, mémoire, températures, électricité. Six modes : Automatique, Performance, Intensif, Capacité maximale, Économie d'énergie, Apprentissage continu. |
| [Mode Intensif](MANUEL.md#parc-intensif) | Tes appareils travaillent sans temps mort, chacun à sa taille, avec la carte graphique de tes autres PC. Bouger la souris n'arrête rien ; un jeu fait baisser la part. |
| [Mes autres PC](MANUEL.md#parc-autres-pc) | Atlas trouve tes autres PC et les invite d'un clic. Tu acceptes là-bas, pour quelques heures ou pour toujours, avec le même code sur les deux écrans. Par Tailscale, ou sur le réseau de la maison sans lui. |
| [Apprentissage partagé](MANUEL.md#savoir-partage) | Tes PC reliés s'envoient, dans les deux sens, réseaux de neurones, fiches, index, leçons, skills et lexique, et si tu les coches tes souvenirs, notes et documents. Chaque PC donne son accord. Un réseau reçu repasse l'examen avant de servir. Tes discussions ne partent jamais. |
| [Choisir ce que ce PC partage](MANUEL.md#partage-choix) | Chaque PC choisit, type par type, ce qu'il donne et ce qu'il reçoit. |
| [Versions remplacées](MANUEL.md#versions-remplacees) | Si une note change sur deux PC, la plus récente gagne, et l'ancienne reste 60 jours pour la reprendre. |
| [Puissance prêtée](MANUEL.md#parc-puissance) | Un curseur de 10 à 100 % par appareil, réglable des deux côtés : le plus bas gagne. Quand tu te sers du PC : s'adapter, rester à fond ou attendre. |
| [Quand une machine s'éteint](MANUEL.md#parc-releve) | Les autres continuent, au dernier point gardé. Si c'est ton PC principal, un PC relié poursuit l'expérience, puis lui rend le travail à son retour. |
| [Ajouter un appareil](MANUEL.md#parc-ajouter) | Un code à photographier ou une ligne à coller, valable une fois. |
| [Une IA sur plusieurs appareils](MANUEL.md#parc-ia) | Pose des couches, ou des experts d'un modèle MoE, sur d'autres appareils, avec des cartes AMD et NVIDIA mélangées. Ce qui ne tient dans aucune mémoire est relu sur le SSD, très lentement. Si un appareil disparaît, la réponse reprend sans lui. |
| [Ressources autorisées](MANUEL.md#parc-limites) | Cœurs, mémoire, batterie, température, « seulement pendant la charge ». |
| [Petits réseaux à plusieurs](MANUEL.md#parc-reseaux) | Concours, apprentissage fédéré, croissance et perfectionnement pour DNGE. Exercices modulaires, 1–1 000 cycles et ×1–×10 ; démarrage automatique dès qu'un appareil compatible est prêt (si autorisé), suivi et arrêt. Le PC continue si le dernier appareil s'en va. |
| [Notes et fiches réparties](MANUEL.md#parc-petites) | Chaque machine libre prend une page ou une fiche, avec une petite IA installée une seule fois ou l'IA de son propre Atlas. Ton PC contrôle chaque texte avant de le garder. |
| [Coller une invitation](MANUEL.md#parc-rejoindre) | Pour deux PC qui ne se trouvent pas tout seuls. |
| [iPhone et Android sans installation](MANUEL.md#parc-telephone) | Il aide dès que sa page est ouverte : petits réseaux et, sur un Android de 8 Go, notes et titres grâce à une petite IA. Il n'accélère pas le chat. |
| [Sécurité et arrêt d'urgence](MANUEL.md#parc-securite) | Ce qui est chiffré, ce qui passe sur les appareils, et comment tout couper. |

#### Mon téléphone

| Fonction | Ce qu'elle fait |
|---|---|
| [Relier ton téléphone](MANUEL.md#telephone-atlas) | Discuter, suivre un travail et répondre à une demande d'accord, par le lien chiffré de Tailscale. Un code à photographier prouve une seule fois que ce téléphone est le tien. Ton PC reste allumé. |
| [Sécurité](MANUEL.md#telephone-securite) | Ce que le téléphone peut faire, et comment le retirer. |

#### Disques & NAS

| Fonction | Ce qu'elle fait |
|---|---|
| [Où sont mes fichiers](MANUEL.md#ou-sont-mes-fichiers) | Dossier, taille et place libre pour chaque sorte de fichier. |
| [Déplacer les IA](MANUEL.md#deplacer-ia) | Met les IA d'Ollama sur un autre disque, vérifie chaque fichier, et garde l'ancienne copie jusqu'à ton accord. |
| [Copie rapide](MANUEL.md#copie-rapide) | Garde sur ce PC une IA du NAS : elle se charge plus vite et marche NAS éteint. |
| [Bibliothèque externe](MANUEL.md#bibliotheque-externe) | Archive les connaissances sur un autre disque ou un NAS. |
| [Taille et rythme](MANUEL.md#bibliotheque-limites) | Quota, fréquence et nombre de sources. |
| [Sauvegarde complète](MANUEL.md#sauvegarder) | Copie aussi la base avec tes conversations. |

#### Plusieurs machines

Menus « Réseau de calcul », « Cluster intelligent » et « Rig GPU ». Avec un seul PC, tu peux les ignorer. Ces fonctions sont expérimentales.

| Fonction | Ce qu'elle fait |
|---|---|
| [Activer ou désactiver un PC](MANUEL.md#reseau-calcul) | Un PC accepté une fois se reconnecte tout seul et reste dans la liste, même éteint. Un interrupteur le met en pause. |
| [Inscrire une machine à la main](MANUEL.md#inscrire-machine) | Un autre PC répond avec son propre modèle, par une liaison chiffrée. |
| [Ports](MANUEL.md#ports-reseau) | Les ports à autoriser sur ton réseau privé. N'en ouvre jamais sur ta box. |
| [Ressources de ce PC](MANUEL.md#cluster-ressources) | La part de mémoire et de processeur à prêter. |
| [Autre moteur local](MANUEL.md#moteur-externe) | Branche un serveur d'IA déjà lancé sur ce PC, comme llama.cpp. |
| [Entraîner à plusieurs](MANUEL.md#cluster-entrainement) | Tes PC entraînent ensemble le modèle réparti. |
| [Modèle réparti](MANUEL.md#modele-reparti) | Chaque PC garde quelques couches d'un même modèle. Souvent plus lent qu'une bonne carte. |
| [Rig](MANUEL.md#rig-reseau) | Un PC à plusieurs cartes graphiques NVIDIA. |
| [Mémoire du rig](MANUEL.md#rig-memoire) | Limite ce que le rig réserve. |
| [Android](MANUEL.md#android) | Un petit modèle dans Termux. Pas d'application `.apk`, ni de version iPhone. |

### Laboratoire IA

*Expériences, à part du reste.*

#### Laboratoire neuronal

**Expérimental.** Il fabrique une variante d'une IA dans un nouveau fichier, sans toucher à l'originale, puis pose les mêmes 48 questions aux deux.
Les refus sont comptés à part : une IA qui refuse moins n'est pas plus intelligente.

| Fonction | Ce qu'elle fait |
|---|---|
| [Fabriquer une variante](MANUEL.md#labo-neuronal) | Un essai, ou trois à la suite pour trouver le meilleur réglage. Tes messages passent avant. |
| [Alléger](MANUEL.md#alleger-ia) | La même IA dans un fichier plus petit (quantification). |
| [Mélanger](MANUEL.md#melanger-ia) | La moyenne de deux IA de la même famille, sans carte graphique. |
| [Nouvelle architecture](MANUEL.md#retirer-couches) | Retire quelques couches et mesure ce que l'IA y perd. |
| [Noter une IA](MANUEL.md#noter-ia) | Calcul, logique, connaissances, français, code, consignes, vitesse et taille. |
| [Adopter ou revenir](MANUEL.md#adopter-variante) | Met la variante par défaut, la vérifie en service, et remet l'ancienne si elle régresse. |
| [Outils étudiés](MANUEL.md#outils-labo) | Heretic, LoRA, Unsloth, MergeKit : ce qui est intégré, et pourquoi le reste ne l'est pas. |

![Le Laboratoire neuronal](captures/labo-neuronal.webp)

#### Labo sécurité

Il ne contrôle que ce qui est à toi : contrôler le système d'autrui sans accord est illégal. Il n'exploite aucune faille et n'essaie aucun mot de passe.
Une alerte peut être fausse, et l'absence d'alerte ne prouve rien.

| Fonction | Ce qu'elle fait |
|---|---|
| [Appareils et sites](MANUEL.md#labo-appareils) | Ports ouverts sur ton réseau, réglages de ton site après une preuve de propriété. |
| [Mon code](MANUEL.md#labo-code) | Cherche des erreurs de sécurité connues, sans rien modifier. |
| [Comprendre un fichier](MANUEL.md#labo-fichier) | Décrit un programme sans le lancer. Ce n'est pas un antivirus. |
| [Rapports](MANUEL.md#labo-rapports) | Classés par gravité, avec une explication de ton IA locale. |
| [Défis](MANUEL.md#labo-defis) | Dix exercices simulés pour apprendre à se protéger. |

#### Intelligence évolutive

Un second système, **expérimental**, à côté du modèle de langage. Ses réseaux sont petits et spécialisés : ils ne remplacent pas l'IA du chat.

| Fonction | Ce qu'elle fait |
|---|---|
| [Ses progrès](MANUEL.md#ia-se-developpe) | Scores avant et après, neurones gagnés, réponses à côté semaine par semaine, et ce que ton matériel permet. |
| [Calcul reconnu](MANUEL.md#calcul-reconnu) | Dans le chat, un réseau comprend un calcul demandé avec tes mots, même mal écrits ; une formule exacte répond. Au moindre doute, l'IA répond comme avant. |
| [Exercices inventés](MANUEL.md#exercices-inventes) | Atlas s'en crée de plus difficiles quand il réussit, règle sa vitesse et apprend quelle machine confier à quelle tâche. |
| [Modes](MANUEL.md#evolutive-mode) | De « Observation », sans effet sur le chat, à « Indépendance stricte », sans aucun modèle de langage. |
| [Pause et urgence](MANUEL.md#evolutive-urgence) | Suspend ou coupe les moteurs. |
| [ACEE](MANUEL.md#acee) | Raisonne avec des faits et des règles : calcul, suites, logique, comparaison. |
| [Compétences enchaînées](MANUEL.md#cooperation-native) | Compose plusieurs étapes vérifiées sans modèle de langage. |
| [Routeur appris et savoir-faire natifs](MANUEL.md#intelligence-native) | Reconnaît certaines demandes et réutilise des savoir-faire appris par exemples. |
| [DNGE et ANRE](MANUEL.md#dnge-anre) | DNGE fait grandir de petits réseaux et les relie, ANRE invente et compare des architectures. La version de PyTorch utilisée est affichée. |
| [Familles et croisements](MANUEL.md#familles-reseaux) | Les architectures proches forment une famille, et deux familles peuvent se croiser. Une idée neuve est protégée le temps de mûrir. À l'essai, coupé au départ. |
| [Guardian](MANUEL.md#limites-guardian) | Limite processeur, mémoire et températures, et arrête ce qui dépasse. |
| [Rapport du jour](MANUEL.md#rapport-jour) | Ce qui a été appris, créé et rejeté. |

### Paramètres

*Aide, réparation, apparence, protection.*

#### Entretien et aide

| Fonction | Ce qu'elle fait |
|---|---|
| [Premiers pas](MANUEL.md#premiers-pas) | Le guide en six étapes. |
| [Tout installer](MANUEL.md#tout-installer) | Ajoute en une fois ce qui manque, avec la taille de chaque téléchargement. |
| [Vérifier & réparer](MANUEL.md#verifier-reparer) | Contrôle les composants à chaque démarrage. |
| [Moteur des IA](MANUEL.md#diagnostic-moteur) | Interroge vraiment le moteur, explique ce qui bloque et le répare en un clic. |
| [Journal](MANUEL.md#journal) | Le détail des réparations. |
| [Une seule fenêtre](MANUEL.md#une-seule-fenetre) | Relancer Atlas ramène la fenêtre déjà ouverte. S'il est resté bloqué, il propose de le fermer. |
| [Apparence](MANUEL.md#apparence) | Cinq thèmes clairs, six sombres, ou comme Windows, dès la fenêtre de démarrage. |
| [Mode expert](MANUEL.md#mode-expert) | Montre tout le temps les outils et réglages avancés, sinon rangés à un clic. |
| [Windows fluide](MANUEL.md#windows-fluide) | Les tâches de fond attendent quand tu te sers du PC et reprennent en ton absence. |
| [Configuration](MANUEL.md#configuration) | Règle la puissance d'Atlas avec des curseurs, des profils et un horaire, et choisit quand il apprend. |
| [Taille des fichiers](MANUEL.md#taille-fichiers) | Choisit jusqu'où Atlas accepte un fichier, un dossier ou un import dans la mémoire, avec « Sans limite ». |
| [Choisir quand Atlas apprend](MANUEL.md#configuration-apprentissage) | Apprentissage web et lecture d'un site : seulement quand tu n'utilises pas le PC, et à l'intensité que tu veux. |
| [Horaire de puissance](MANUEL.md#configuration-horaire) | Un autre profil entre deux heures, par exemple « Puissant » la nuit. |
| [Extrême](MANUEL.md#extreme) | Apprentissage web et lecture des sites en permanence, même quand tu te sers du PC. |
| [Protection du PC](MANUEL.md#protection-pc) | Met le travail de fond en attente si la mémoire vive manque, et arrête Atlas si la carte graphique chauffe trop. |
| [Tout arrêter](MANUEL.md#tout-arreter) | Coupe tout ce que fait Atlas et libère la mémoire, jusqu'à « Reprendre ». |
| [Atlas Neural Live](MANUEL.md#neural-live) | Atlas en 3D et en direct : processus, cœurs, carte graphique, IA, experts, mémoire, appareils et paquets. Des boules de transfert montrent le travail du processeur, de la carte graphique et du disque. Le cœur d'Atlas est doré, et ses neurones clignotent pendant 24 heures après leur naissance. En qualité « Maximale », un point vaut un neurone ou un élément de la mémoire. Les branches se poussent quand l'une grossit. Le chemin de la réponse, l'index, le lexique et les travaux bloqués se voient. Chaque PC relié a sa propre 3D. Les skills et agents nombreux sont réunis par thème. Uniquement du mesuré. Dans Atlas ou dans sa propre fenêtre, aux couleurs du thème choisi. |
| [Couleurs et chemin de la réponse](MANUEL.md#neural-live-couleurs) | Lire les couleurs de la 3D et suivre ce que l'IA a reçu. |
| [Tes autres PC en 3D](MANUEL.md#neural-live-pc) | Chaque PC relié a sa propre 3D à côté de la tienne. |
| [Le noyau](MANUEL.md#noyau) | Ton PC et tes appareils un par un : connecté ou non, télécommande ou calcul, charge, agent et skill en cours. |
| [Jauges](MANUEL.md#charge-pc) | CPU, GPU, RAM et VRAM en direct, en bas du menu. |
| [Activité en direct](MANUEL.md#activite) | Fait défiler ce qu'Atlas fait : modèles chargés en mémoire, questions, souvenirs, apprentissage, erreurs. |
| [Journaux](MANUEL.md#journaux) | Erreurs, évolution, activité et discussions sur une page, avec le résumé du jour. |
| [Journal des erreurs](MANUEL.md#journaux-erreurs) | Ce qui a raté, combien de fois, nouveau ou ancien, avec un rapport à copier. |
| [Durée des journaux](MANUEL.md#journaux-duree) | Nettoyage automatique après 30 jours, 90 jours ou un an. |
| [Fenêtre noire](MANUEL.md#fenetre-noire) | La même liste dans une fenêtre à part, ouverte avec Atlas. Un réglage la désactive. |
| [Dossier de données](MANUEL.md#dossier-donnees) | Où sont tes conversations et tes réglages. |
| [Mettre à jour](MANUEL.md#mises-a-jour) | Contrôle le fichier reçu, garde l'ancienne version et la remet en cas de problème. |
| [Fichier `.env`](MANUEL.md#jeton-github) | Garde tes clés et quelques réglages. |
| [Désinstaller](MANUEL.md#desinstaller) | Te demande quoi garder, exporter ou supprimer. |
| [Reprendre tes données](MANUEL.md#reprendre-donnees) | Retrouve tout après une réinstallation. |
| [Adresse IP](MANUEL.md#adresse-ip) et [adresse d'Atlas](MANUEL.md#adresse-interface) | Utiles pour relier des PC ou ouvrir Atlas dans un navigateur du même PC. |
| **Manuel** | Recherche en français courant, lexique et bouton « Ouvrir ce réglage ». |

## Les logiciels installés avec Atlas

Atlas s'appuie sur des logiciels gratuits. L'installeur les met tous dès la première fois, sauf ceux que tu décoches. **Tout installer** (dans
« Vérifier & réparer » ou « Premiers pas ») ajoute ce qui manque, après un seul accord : winget s'il est présent, sinon l'installateur officiel, dont la signature est vérifiée avant le lancement.
Si Windows doit redémarrer, Atlas se rouvre tout seul ensuite et termine. Restent à toi : les fenêtres d'autorisation de Windows
pour KiCad, Tailscale, WSL 2 et Docker, le contrat de Docker à son premier lancement, la connexion à ton compte Tailscale, et la virtualisation du BIOS si elle est coupée.

| Logiciel | À quoi il sert | Taille | Sans lui |
|---|---|---|---|
| [Python et ses modules](MANUEL.md#logiciel-python) | Fait tourner Atlas, lit et crée PDF, Word, Excel, PowerPoint | environ 30 Mo de modules | Atlas ne démarre pas |
| [Ollama](MANUEL.md#logiciel-ollama) | Moteur qui fait tourner l'IA sur ton PC | environ 1 Go | Seules les IA en ligne répondent |
| [Ton IA locale](MANUEL.md#logiciel-modele) | Le « cerveau », choisi pour la mémoire de ton PC | 1 à 20 Go | Pas d'IA sans Internet |
| [IA de vision](MANUEL.md#logiciel-vision) | Regarde tes images sur ton PC, taille choisie selon le matériel | 1,9 à 6,2 Go | Atlas ne voit pas les images |
| [PyTorch](MANUEL.md#logiciel-pytorch) | Entraînement et réseaux de neurones d'Atlas | 200 Mo à 3 Go | Atlas ne s'entraîne pas |
| [WSL 2](MANUEL.md#wsl) | Petit Linux de Windows, utilisé par Docker | environ 500 Mo | Docker ne démarre pas |
| [Docker Desktop](MANUEL.md#docker-desktop) | Boîtes isolées pour exécuter et tester le code | 600 Mo, puis 2 à 4 Go | Pas de « Exécuter » ni de Studio |
| [Images Docker](MANUEL.md#docker-images) | Python et JavaScript prêts à l'emploi | environ 300 Mo | Premier essai de code plus lent |
| [Whisper](MANUEL.md#logiciel-whisper) | Dictée vocale, sur ton PC | environ 570 Mo | Pas de micro |
| [Navigateur et contrôle du PC](MANUEL.md#logiciel-acces) | Agir sur un site ou dans un logiciel, avec ta permission | environ 50 Mo | Atlas cherche sur le web mais n'agit pas |
| [7-Zip](MANUEL.md#logiciel-7zip) | Archives RAR et 7z, mots de passe compris | 2 Mo | Certaines archives ne s'ouvrent pas |
| [KiCad](MANUEL.md#installer-kicad) | Schémas et cartes de l'Atelier PCB | 1 Go, puis 10 Go sur le disque | Un circuit se prépare, mais ne se fabrique pas |
| [Tailscale](MANUEL.md#logiciel-tailscale) | Atlas depuis ton téléphone | environ 165 Mo | Atlas reste sur le PC |
| [Lecture des scans](MANUEL.md#logiciel-ocr) | Lit le texte des images et des PDF scannés | intégrée à Windows 10 et 11 | Un modèle de vision prend le relais pour les images |

Pour Docker : [le contrat et la licence](MANUEL.md#docker-contrat), [les pannes courantes](MANUEL.md#docker-pannes),
[activer la virtualisation](MANUEL.md#virtualisation) et [le redémarrage pendant l'installation](MANUEL.md#redemarrage-installation).
La [liste complète](MANUEL.md#logiciels-atlas) dit tout ce qu'Atlas télécharge, et
[retirer un logiciel](MANUEL.md#desinstaller-logiciels) explique comment en désinstaller un.

## Comment Atlas progresse

Sept choses différentes, qu'Atlas ne mélange pas :

| Façon de progresser | Ce qui change | L'IA elle-même change ? |
|---|---|---|
| **Souvenirs** | Tes notes, les pages lues et les leçons sont relues avant de répondre | Non |
| [**Erreurs corrigées**](MANUEL.md#corriger-atlas) | Ta correction devient une fiche, relue quand la question revient, et un exercice refait de temps en temps | Non, sauf si tu choisis « C'est vérifié » puis un entraînement |
| **Skills et agents** | Des méthodes écrites sont ajoutées à la consigne | Non |
| [**Méthodes**](MANUEL.md#avis-travail) | Quand tu dis « Bon résultat » ou « À revoir », Atlas garde la façon de faire ou ta remarque pour un travail proche | Non |
| [**Réflexes**](MANUEL.md#reflexes) | Atlas crée de petits réseaux de neurones à partir de tes corrections et les utilise pour choisir : sujet, prochaine action, travail à surveiller. Un réseau ne sert que s'il bat la méthode habituelle | Non, ils travaillent à côté d'elle |
| [**Petits réseaux**](MANUEL.md#ia-se-developpe) | Ils naissent, gagnent des neurones, se relient entre eux et s'inventent des exercices. Un changement n'est gardé que si l'examen ne baisse pas | Non. L'un d'eux reconnaît les calculs que tu demandes, et une formule répond |
| **Neurones de l'IA** | Un entraînement, un mélange ou un allégement crée une variante, notée avant d'être utilisée | Oui |
| **Nouvelle IA** | Tu installes un modèle plus récent, souvent le progrès le plus net | Remplacée |

## Les thèmes de couleur

Neuf autres thèmes au choix : Sable, Ciel, Lavande et Menthe en clair ; Nuit bleue, Braise, Carbone, Néon et Océan en sombre.

![Les neuf thèmes de couleur d'Atlas](captures/themes.webp)

La fenêtre de démarrage et la page du téléphone prennent aussi le thème choisi, avec le logo animé d'Atlas.

![La fenêtre de démarrage dans quatre thèmes](captures/demarrage.webp)

## En cas de problème

| Symptôme | À essayer |
|---|---|
| [Aucun modèle, ou pas de réponse](MANUEL.md#aucun-modele) | « Vérifier & réparer » > « Réparer automatiquement », puis installe un modèle depuis le catalogue |
| [Atlas est lent](MANUEL.md#atlas-lent) | Prends un modèle plus petit, ou ferme les programmes qui occupent la carte graphique |
| [Mémoire insuffisante](MANUEL.md#memoire-insuffisante) | Réduis le contexte dans « Diagnostics & modèles », ou change de modèle |
| [« Port 11435 occupé »](MANUEL.md#port-occupe) | Ferme toutes les fenêtres d'Atlas, puis rouvre-le |
| [Un téléchargement échoue](MANUEL.md#telechargement-bloque) | Vérifie la place libre, la connexion et la date du PC, puis appuie sur « Reprendre » : la partie reçue est gardée |
| [Une mise à jour a été annulée](MANUEL.md#maj-annulee) | La raison s'affiche dans Atlas ; si un fichier est occupé, redémarre le PC puis réessaie. Si Atlas ne s'ouvre plus, relance le dernier Setup : tes données restent |
| [Le micro ne marche pas](MANUEL.md#micro-refuse) | Autorise le micro dans Windows et installe la dictée |
| [Un autre PC refuse la connexion](MANUEL.md#noeud-refuse) | Vérifie l'adresse, le secret, l'empreinte et le pare-feu |
| Le Studio ne lance pas les tests | Démarre Docker Desktop, puis clique sur « Vérifier Docker & image » |
| Atlas semble ne rien faire | Regarde [Activité en direct](MANUEL.md#activite) |
| Quelque chose a raté | Ouvre [Journaux](MANUEL.md#journaux-erreurs), puis « Erreurs et bugs » |
| La fenêtre ne s'ouvre pas | Lance `DEMARRER.bat /console` et lis `atlas-bureau.log` dans le dossier d'Atlas |

## Tous les guides

Certains guides portent le numéro de la version qui a introduit la fonction. En cas de différence, le manuel intégré à Atlas fait foi.

| Guide | Sujet |
|---|---|
| [Manuel complet](MANUEL.md) | Toutes les fiches, les captures et le lexique |
| [Installation](../Atlas_Transfert_Claude/GUIDE_INSTALLATION.md) | Installer, mettre à jour, désinstaller |
| [Skills et agents](../Atlas_Transfert_Claude/GUIDE_SKILLS.md) | Créer, importer et faire évoluer des skills |
| [Langages](../Atlas_Transfert_Claude/GUIDE_LANGAGES.md) | Langages du Studio et bibliothèques |
| [Modèle et entraînement](../Atlas_Transfert_Claude/GUIDE_NEURONAL.md) | Modèle Atlas et adaptation LoRA |
| [Intelligence évolutive](../Atlas_Transfert_Claude/GUIDE_V08.md) | ACEE, DNGE, ANRE, Guardian et leurs limites |
| [Réseau](../Atlas_Transfert_Claude/GUIDE_RESEAU.md) | Relier d'autres PC de confiance |
| [Modèle réparti](../Atlas_Transfert_Claude/GUIDE_DISTRIBUE.md) | Un seul modèle sur plusieurs PC |
| [Cluster, disques et NAS](../Atlas_Transfert_Claude/GUIDE_V05.md) | Ressources, planification et archivage |
| [Catalogue et rig](../Atlas_Transfert_Claude/GUIDE_V06.md) | Plusieurs cartes graphiques |
| [Cerveau partagé](../Atlas_Transfert_Claude/GUIDE_CERVEAU_PARTAGE.md) | Partager un modèle GGUF avec d'autres appareils |
| [Android](../Atlas_Transfert_Claude/GUIDE_ANDROID.md) | Prototype Termux |
| [Technologies](../Atlas_Transfert_Claude/TECHNOLOGIES.md) | Projets open source étudiés |
| [Historique](../Atlas_Transfert_Claude/HISTORIQUE.md) | Nouveautés de chaque version |
