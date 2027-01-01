# Manuel d'Atlas

<!-- Écrit par outils/aide_github.py : modifie les fiches dans Atlas_Transfert_Claude/atlas/manuel. -->

Les 345 fiches du menu « Manuel » d'Atlas, avec leurs captures, et un lexique de 144 mots.
Retour au [README](../README.md).

Dans Atlas, ce manuel a en plus une recherche, le bouton « Ouvrir ce réglage » et les valeurs de ton PC (adresse IP, version, dossier).
Quand une fiche parle d'une valeur « affichée ci-dessus », elle n'apparaît donc que dans Atlas. Les captures montrent un PC fictif.

## Sommaire

- **[Bien démarrer](#theme-01_demarrer)** : [Par où commencer ?](#premiers-pas), [Où se trouve chaque outil ?](#menu), [Choisir les couleurs d'Atlas](#apparence), [Choisir le dossier des téléchargements](#telechargements-reglages), [Le Mode expert](#mode-expert), [Configuration : la puissance d'Atlas](#configuration), [Choisir la taille des fichiers acceptés](#taille-fichiers), [Choisir quand Atlas apprend](#configuration-apprentissage), [Extrême : apprendre sans pause](#extreme), [Changer de puissance à certaines heures](#configuration-horaire), [Protéger mon PC de la chaleur et du manque de mémoire](#protection-pc), [Garder Windows fluide](#windows-fluide), [Tout arrêter d'un coup](#tout-arreter), [Tout installer en une fois](#tout-installer), [Vérifier et réparer Atlas](#verifier-reparer), [L'adresse IP de ce PC](#adresse-ip), [Une seule fenêtre d'Atlas à la fois](#une-seule-fenetre), [L'adresse et le port de l'interface d'Atlas](#adresse-interface), [Où sont mes données ?](#dossier-donnees), [Sauvegarder mes données](#sauvegarder), [Mettre Atlas à jour](#mises-a-jour), [Le fichier .env](#jeton-github), [Les jauges CPU, GPU, RAM et VRAM](#charge-pc), [Le noyau : tes appareils et ce qu'ils font](#noyau), [Atlas Neural Live : voir Atlas travailler en 3D](#neural-live), [Neural Live : lire les couleurs et le chemin d'une réponse](#neural-live-couleurs), [Neural Live : voir tes autres PC en 3D](#neural-live-pc), [Voir ce que fait Atlas en direct](#activite), [Journaux : relire ce qu'Atlas a fait](#journaux), [Le journal des erreurs et des bugs](#journaux-erreurs), [Choisir combien de temps garder les journaux](#journaux-duree), [La fenêtre noire qui s'ouvre avec Atlas](#fenetre-noire), [Désinstaller Atlas](#desinstaller), [Reprendre mes données après une réinstallation](#reprendre-donnees)
- **[Le chat](#theme-02_chat)** : [Poser une question](#poser-question), [Garder le fil d'une discussion](#coherence-discussion), [D'où viennent M1, M2 et S1](#documents-cites), [Demander une vraie photo ou un brochage](#photo-originale), [Faire un calcul sans IA](#calcul-direct), [Un calcul demandé avec tes mots](#calcul-reconnu), [Ouvrir et cacher les options du message](#options-message), [Choisir l'IA qui répond](#modele-chat), [Mode Généraliste ou Développeur](#mode-chat), [Style de réponse](#style-reponse), [Agents et skills dans le chat](#agent-chat), [Recherche Internet dans le chat](#internet-chat), [Le mode Réflexion](#reflexion), [La réflexion automatique](#reflexion-automatique), [Quand Atlas répond à côté](#comprendre-demande), [« Cette fois c'est bon, retiens-le »](#retiens-le), [La case Mémoire](#memoire-chat), [Le niveau : Normal, Non censuré ou Extrême](#non-censure), [La case Plugins](#connecteurs-chat), [La case Experts réseau](#experts-reseau), [Le travail à plusieurs](#travail-a-plusieurs), [Joindre un fichier ou une image](#joindre-fichier), [Faire lire un long fichier en entier](#lire-en-entier), [Joindre un dossier entier](#joindre-dossier), [Reprendre un dossier complet en .zip](#dossier-complet), [Quels fichiers Atlas sait lire et créer](#formats-fichiers), [Créer un PDF, un Word ou une archive](#creer-document), [Télécharger un fichier, compressé ou non](#telecharger), [Ouvrir un fichier protégé par un mot de passe](#fichier-protege), [Faire lire une image à Atlas](#images-vision), [Retenir ce que montre une image](#retenir-image), [Dicter et écouter les réponses](#dicter), [Installer une belle voix](#belles-voix), [Changer ou désinstaller la voix](#changer-voix), [Faire lire Atlas avec ma voix](#ma-voix), [Mes fichiers](#mes-fichiers), [Retrouver une conversation](#retrouver-conversation), [Exporter ou supprimer une conversation](#exporter-conversation), [Ouvrir le code à droite](#code-a-droite), [Le panneau d'aperçu](#apercu-artefact), [Une conversation éphémère](#conversation-ephemere), [Partager une conversation](#partager-conversation)
- **[Pages web et sites](#theme-02b_pages)** : [Créer une belle page web](#page-web), [Changer le style et les couleurs d'une page](#page-style), [S'inspirer d'un site que tu aimes](#page-ambiance), [Modifier une page à la souris](#page-retoucher), [Vérifier qu'une page est lisible](#page-controle), [Faire un site de plusieurs pages](#page-site)
- **[Modèles et moteur local](#theme-03_modeles)** : [Choisir et installer une IA locale](#catalogue), [Choisir la meilleure IA pour mon PC](#meilleure-ia), [Se servir d'une toute petite IA](#petite-ia), [Chercher une autre IA](#chercher-ia), [Les bits : la précision de ton IA](#bits-ia), [Ajouter une source d'IA](#sources-ia), [Le second moteur : Qwen4 et les IA en plusieurs fichiers](#second-moteur), [Utiliser une IA déjà sur un disque](#ajouter-gguf), [Mettre à jour mes IA](#maj-ia), [Garder les fichiers d'origine des IA](#fichiers-origine), [Mes IA installées](#mes-ia), [Retrouver mes IA sur un nouveau PC](#ia-nouveau-pc), [Copier une IA depuis un autre PC](#ia-autres-pc), [Choisir l'IA par défaut](#ia-par-defaut), [Qui fait quoi : l'IA choisie selon ta demande](#qui-fait-quoi), [Donner une IA à un sujet](#ia-par-sujet), [Comparer deux IA](#comparer-ia), [Supprimer une IA du PC](#supprimer-ia), [Le moteur Ollama](#moteur-ollama), [Le matériel détecté](#materiel-detecte), [Choisir la carte graphique](#carte-graphique), [Vulkan ou ROCm pour les cartes AMD](#moteur-amd), [Économiser la mémoire de la carte](#economie-vram), [Mesurer la vitesse de l'IA](#mesurer-vitesse), [Installer un modèle précis](#installer-par-nom), [Contexte maximal](#contexte), [Réponse maximale](#reponse-maximale)
- **[IA en ligne](#theme-04_en_ligne)** : [Autoriser ou couper les IA en ligne](#enligne-activer), [Ajouter la clé d'un hébergeur gratuit](#cle-hebergeur), [Le Routeur Atlas](#routeur), [Les limites gratuites](#quotas), [Les leçons apprises en ligne](#lecons)
- **[Direction d'Atlas](#theme-05_direction)** : [Appliquer ma direction](#direction-activer), [La mission](#mission), [Les objectifs](#objectifs), [Les règles « Toujours » et « Jamais »](#regles), [Ton, longueur et franchise](#caractere), [L'autonomie d'Atlas](#autonomie-skills), [Envoyer ma direction aux IA en ligne](#direction-en-ligne), [Essayer et revenir en arrière](#direction-essayer)
- **[Mémoire](#theme-06_memoire)** : [Comment Atlas apprend vraiment](#facons-apprendre), [Ajouter une connaissance](#ajouter-note), [Écrire mes fiches de savoir-faire](#mes-fiches), [Faire écrire une fiche par une IA, ou en importer](#fiches-ia), [Importer des documents](#importer-documents), [Retrouver, modifier ou supprimer une note](#filtrer-notes), [Trouver les fiches par leur contenu](#index-memoire), [Tout reprendre en entier, en un clic](#tout-reprendre), [Faire relire les fiches de savoir et les documents](#relire-memoire), [La mémoire personnelle](#souvenirs), [Ajouter un souvenir](#ajouter-souvenir), [Écrire mon propre style](#style-personnalise)
- **[Skills et agents](#theme-07_skills)** : [Trouver et activer un skill ou un agent](#skills-activer), [Faire relire les fiches en masse par ton IA](#relire-fiches), [Créer un skill ou un agent dans la discussion](#creer-discussion), [Écrire soi-même un skill ou un agent](#skill-creer), [Les skills, l'IA et les droits d'un agent](#creer-agent), [Choisir l'agent qui fait un travail](#agent-travail), [Essayer une fiche avant de l'ajouter](#essayer-fiche), [Ajouter un skill ou un agent depuis un fichier](#fiche-fichier), [Laisser Atlas créer ses skills tout seul](#evolution-skills), [Les variantes d'un skill](#variantes-skill), [Demander un skill ou un agent à Atlas](#demander-skill), [Skills conseillés pour un projet](#proposer-skills-projet), [Le choix automatique des skills](#choix-automatique), [Indexer les skills et agents](#index-skills), [Importer des skills depuis GitHub](#skills-github)
- **[Studio et projets](#theme-08_studio)** : [Créer un programme avec le Studio](#studio-projet), [Corriger un code existant](#studio-corriger), [Demander l'avis d'autres PC](#studio-options), [Autoriser des bibliothèques externes](#studio-bibliotheques), [Retrouver un projet du Studio](#studio-resultats), [Docker, le bac à sable](#docker), [Créer et régler un projet](#projet-reglages), [Ajouter des fichiers à un projet](#projet-fichiers), [La mémoire d'un projet](#projet-memoire), [Exporter, importer ou archiver un projet](#projet-exporter)
- **[Atelier PCB](#theme-08b_pcb)** : [Créer une carte électronique](#atelier-pcb), [Créer un PCB dans la discussion](#pcb-discussion), [Installer KiCad](#installer-kicad), [Partir d'une photo ou d'un dessin de schéma](#pcb-image), [Corriger un circuit](#pcb-corriger), [Trouver un composant parmi les 20 000 de KiCad](#pcb-bibliotheque), [Télécharger le catalogue du commerce](#pcb-catalogue), [Trouver les pièces de ta carte et leur prix](#pcb-acheter), [Simuler un circuit](#pcb-simulation), [Une simulation avec des pièces comme en vrai](#pcb-realiste), [Essayer un vrai programme Arduino, Pico ou ESP32](#pcb-programme), [Obtenir les fichiers Gerber](#pcb-gerber), [Circuits en 230 V ou avec une batterie au lithium](#pcb-danger)
- **[Savoir en électronique](#theme-08c_savoir)** : [Trouver une panne avec le Savoir technique](#savoir-technique), [Dépanner une console pas à pas](#diagnostic-console), [Télécharger une bibliothèque de réparation](#savoir-bibliotheques), [Des sites d'électronique à faire apprendre](#savoir-sites)
- **[Explorateur et apprentissage web](#theme-09_web)** : [Apprendre un site entier](#apprendre-site), [Suivre la lecture d'un site](#apprendre-site-suivi), [Régler la lecture des sites](#apprendre-site-reglages), [Lancer une exploration](#explorateur-lancer), [Apprendre sur Internet : fiches et méthodes avec leurs sources](#explorateur-fiches), [Explorer régulièrement](#explorateur-horaires), [Les sites permis et interdits](#explorateur-sites), [Limiter le nombre de pages](#explorateur-pages), [La veille automatique (Apprentissage web)](#veille), [La lecture approfondie de tes thèmes](#veille-profonde), [Suivre ce qu'Atlas étudie](#veille-suivi), [Le rythme de la veille](#veille-rythme)
- **[Professeur et examen](#theme-10_professeur)** : [Lancer une séance du Professeur](#professeur-seance), [Choisir la bonne réponse](#professeur-trancher), [Régler les séances](#professeur-regler), [Passer un examen](#examen-passer), [Régler l'examen](#examen-regler), [Ajouter mes propres questions](#ajouter-question-examen), [Comparer Atlas aux autres IA](#tableau-notes), [Lancer le tableau de notes](#tableau-passer), [Ajouter ChatGPT au tableau de notes](#tableau-coller)
- **[Atlas apprend de ses erreurs](#theme-10b_erreurs)** : [Corriger Atlas dans la discussion](#corriger-atlas), [Refaire les exercices tirés de tes corrections](#reviser-erreurs), [« C'est vérifié »](#correction-verifiee)
- **[Modèle Atlas et entraînement](#theme-11_entrainement)** : [Installer le modèle Atlas](#modele-atlas), [Enseigner une correction](#enseigner-correction), [Entraîner avec ma mémoire](#entrainer-memoire), [Entraîner une grande IA sans grosse carte](#entrainer-morceaux), [Préparer les poids et les modules](#poids-prepares), [L'entraînement automatique](#evolution-auto), [Étapes, exemples et progrès minimal](#entrainement-limites), [Les versions du modèle](#versions-modele)
- **[Intelligence évolutive](#theme-12_evolutive)** : [Comment ton IA se développe, et comment t'en rendre compte](#ia-se-developpe), [Elle s'invente des exercices et se règle seule](#exercices-inventes), [Les modes de l'intelligence évolutive](#evolutive-mode), [Pause et arrêt d'urgence](#evolutive-urgence), [ACEE : raisonner sans modèle de langage](#acee), [DNGE et ANRE : créer des réseaux](#dnge-anre), [Les familles d'architectures et les croisements](#familles-reseaux), [Guardian : protéger le PC](#limites-guardian), [Le rapport du jour](#rapport-jour), [Comment Atlas compose plusieurs compétences sans LLM](#cooperation-native), [Comment employer le routeur appris et les savoir-faire natifs](#intelligence-native)
- **[Labo sécurité](#theme-13_labo)** : [Contrôler un appareil ou un site](#labo-appareils), [Chercher des failles dans mon code](#labo-code), [Comprendre un fichier inconnu](#labo-fichier), [Lire un rapport](#labo-rapports), [Les défis](#labo-defis)
- **[Laboratoire neuronal](#theme-13b_labo_neuronal)** : [Fabriquer une variante d'une IA](#labo-neuronal), [Alléger une IA](#alleger-ia), [Mélanger deux IA](#melanger-ia), [Essayer une nouvelle architecture](#retirer-couches), [Savoir si une IA est meilleure](#noter-ia), [Utiliser une variante, ou revenir en arrière](#adopter-variante), [Les outils étudiés pour le labo](#outils-labo)
- **[Plusieurs machines](#theme-14_reseau)** : [Activer ou désactiver un PC relié](#reseau-calcul), [Inscrire une machine à la main](#inscrire-machine), [Les ports utilisés par Atlas](#ports-reseau), [Limiter les ressources de ce PC](#cluster-ressources), [Brancher un autre moteur local](#moteur-externe), [Entraîner sur plusieurs PC](#cluster-entrainement), [Répartir un seul modèle sur plusieurs PC](#modele-reparti), [Configurer un rig : nom, adresse et cartes](#rig-reseau), [Budgets de mémoire du rig](#rig-memoire), [Atlas sur un téléphone Android](#android), [Utiliser Atlas depuis ton téléphone](#telephone-atlas), [Ce que ton téléphone a le droit de faire](#telephone-securite)
- **[Mini-datacenter](#theme-14b_parc)** : [Réunir la puissance de tes appareils](#mini-datacenter), [Faire travailler tes appareils à fond](#parc-intensif), [Inviter un autre PC d'un clic](#parc-autres-pc), [Confier un travail à ton autre PC](#travail-distance), [Partager l'apprentissage entre tes PC](#savoir-partage), [Choisir ce que ce PC donne et reçoit](#partage-choix), [Reprendre une version remplacée par un autre PC](#versions-remplacees), [Choisir la puissance prêtée, en %](#parc-puissance), [Quand une machine s'éteint](#parc-releve), [Ajouter un appareil au mini-datacenter](#parc-ajouter), [Faire tourner une IA sur plusieurs appareils](#parc-ia), [Choisir ce qu'un appareil prête](#parc-limites), [Entraîner de petits réseaux à plusieurs](#parc-reseaux), [Répartir les notes et les fiches entre tes machines](#parc-petites), [Prêter ce PC à un autre Atlas](#parc-rejoindre), [Faire calculer un iPhone ou un Android sans rien installer](#parc-telephone), [Sécurité et arrêt d'urgence du mini-datacenter](#parc-securite)
- **[Connecteurs, disques et NAS](#theme-15_outils)** : [Ajouter un connecteur](#connecteurs-ajouter), [Autoriser ou bloquer un outil](#connecteurs-regles), [Ajouter un connecteur en ligne](#connecteur-en-ligne), [Installer ou créer un pack](#packs), [Où Atlas range ses fichiers](#ou-sont-mes-fichiers), [Déplacer les IA sur un autre disque](#deplacer-ia), [Garder une copie rapide d'une IA du NAS](#copie-rapide), [Utiliser un disque externe ou un NAS](#bibliotheque-externe), [Taille et rythme de l'archive](#bibliotheque-limites)
- **[Dépannage](#theme-16_depannage)** : [« Aucun modèle » ou Atlas ne répond pas](#aucun-modele), [Contrôler et réparer le moteur des IA](#diagnostic-moteur), [Atlas est lent](#atlas-lent), [Mémoire insuffisante](#memoire-insuffisante), [« Port 11435 occupé »](#port-occupe), [Un téléchargement échoue](#telechargement-bloque), [Une mise à jour a été annulée](#maj-annulee), [Le micro ne marche pas](#micro-refuse), [Un autre PC refuse la connexion](#noeud-refuse), [Lire le journal de réparation](#journal)
- **[Logiciels installés avec Atlas](#theme-17_logiciels)** : [La liste des logiciels installés avec Atlas](#logiciels-atlas), [Python et ses modules](#logiciel-python), [Ollama, le moteur des IA locales](#logiciel-ollama), [Ton IA locale (le modèle)](#logiciel-modele), [L'IA de vision, pour regarder les images](#logiciel-vision), [PyTorch, le moteur d'entraînement](#logiciel-pytorch), [WSL 2, le Linux intégré à Windows](#wsl), [Docker Desktop : l'installation pas à pas](#docker-desktop), [Le contrat et la licence de Docker](#docker-contrat), [Les images Docker d'Atlas](#docker-images), [Docker ne démarre pas : les pannes courantes](#docker-pannes), [Activer la virtualisation dans le BIOS](#virtualisation), [Redémarrer pendant l'installation](#redemarrage-installation), [Whisper, la dictée vocale](#logiciel-whisper), [Le navigateur d'Atlas et le contrôle du PC](#logiciel-acces), [7-Zip, pour les archives RAR et 7z](#logiciel-7zip), [Tailscale, pour ton téléphone](#logiciel-tailscale), [La lecture du texte des images et des scans](#logiciel-ocr), [Retirer un logiciel installé par Atlas](#desinstaller-logiciels)
- **[Confier un travail à Atlas](#theme-18_agent)** : [Confier un travail à Atlas](#confier-travail), [Ce qu'Atlas a le droit de faire](#droits-travail), [Coder avec Atlas dans un dossier](#coder-dossier), [Continuer la conversation sur un travail](#continuer-travail), [Voir l'avant et l'après d'un fichier](#avant-apres), [Demander une nouvelle fonction à Atlas](#ajouter-fonction), [Ouvrir, changer ou enlever un ajout](#gerer-ajouts), [Une IA dit « je ne peux pas » alors qu'Atlas sait le faire](#capacites-atlas), [Faire travailler Atlas sur son propre programme](#programme-atlas), [Faire corriger une panne par Atlas](#corriger-panne), [Installer ta version d'Atlas, ou revenir en arrière](#programme-installer), [Essayer un travail à blanc](#travail-a-blanc), [Voir le plan avant de commencer](#plan-travail), [Suivre un travail, l'arrêter ou l'annuler](#suivre-travail), [Ton avis lui apprend à mieux travailler](#avis-travail), [Régler l'agent](#reglages-agent), [Programmer une tâche](#taches-programmees), [Choisir quand la tâche part](#tache-quand), [Un simple rappel](#tache-rappel), [Ses résultats et tes remarques](#suivre-tache), [Les notifications d'Atlas](#notifications)
- **[Accès d'Atlas : tout le PC, Google, navigateur, logiciels](#theme-19_acces)** : [Ce qu'Atlas peut utiliser en dehors de lui](#acces-atlas), [Donner à Atlas l'accès total au PC](#acces-total), [Les protections, et comment les couper](#protections-pc), [Laisser Atlas apprendre tes disques](#apprendre-pc), [Ranger un dossier](#ranger-dossier), [Journal des actions](#journal-actions), [Relier Gmail, Agenda et Drive](#relier-google), [Laisser Atlas écrire un mail ou un rendez-vous](#ecrire-google), [Le navigateur d'Atlas](#navigateur-atlas), [Laisser Atlas utiliser tes logiciels](#logiciels-pc), [Laisser Atlas voir l'écran](#voir-ecran), [Laisser Atlas jouer à un jeu vidéo](#jeux-video)
- **[Les réflexes : des réseaux créés par Atlas](#theme-20_reflexes)** : [Les réflexes d'Atlas](#reflexes), [Demander à Atlas ce qu'il fait](#conscience), [Atlas te prévient tout seul](#conscience-prevenir), [Atlas se répare tout seul](#conscience-reparer), [Les routes : Atlas se crée des chemins plus rapides](#routes), [Garder une réponse pour la revoir tout de suite](#garder-reponse), [Mettre un réflexe en service](#reflexe-service), [Corriger le sujet d'une réponse](#corriger-sujet)
- **[Créations d'Atlas : voir, éteindre, supprimer](#theme-20b_creations)** : [Voir et éteindre ce qu'Atlas a créé](#creations), [Supprimer une création, ou la reprendre](#creations-corbeille)
- **[Plugins](#theme-22_plugins)** : [Les plugins d'Atlas](#plugins), [Trouver et installer un plugin](#plugins-decouvrir), [Ajouter un plugin à moi](#plugins-ajouter), [Les plugins dans une discussion](#plugins-chat)
- **[Lexique](#lexique)**

<a name="theme-01_demarrer"></a>
## Bien démarrer

<a name="premiers-pas"></a>
### Par où commencer ?

Le guide « Premiers pas » t'emmène en six étapes : installer une IA, choisir sa liberté de parole, essayer une IA gratuite en ligne, écrire ton objectif, passer un premier examen et lancer une première leçon.

**Pourquoi ?** C'est le chemin le plus court pour avoir un Atlas qui répond. Rien ne démarre sans que tu appuies.

**Comment faire**

- Ouvre « Paramètres », puis « Premiers pas ».
- Suis l'étape affichée, ou appuie sur « Passer cette étape ».
- Reviens quand tu veux : Atlas retient ce qui est déjà fait.
- La dernière page range la suite en quatre thèmes : remplir sa mémoire, le laisser agir sur ton PC, créer avec lui, voir et régler ce qu'il fait. Appuie sur un titre pour l'ouvrir.

**Exemple** : Sur un PC neuf, commence par l'étape 1. Les étapes 5 et 6 ont besoin d'une IA installée.

**Conseil** : L'IA a des connaissances générales, mais la mémoire d'Atlas est vide au départ : il ne connaît ni toi, ni tes sujets. Donne-lui des documents, des sites, des fiches et des corrections. Si l'autonomie locale est active dans « Mode Professeur », l'étape 6 marche sans objectif et sans IA en ligne.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/premiers-pas.webp" alt="Capture : Par où commencer ?" width="264">

Voir aussi : [Tout installer en une fois](#tout-installer) · [Choisir et installer une IA locale](#catalogue) · [Comment Atlas apprend vraiment](#facons-apprendre) · [Écrire mes fiches de savoir-faire](#mes-fiches) · [Importer des documents](#importer-documents) · [Donner à Atlas l'accès total au PC](#acces-total) · [Les plugins d'Atlas](#plugins)

<a name="menu"></a>
### Où se trouve chaque outil ?

Le menu de gauche a huit entrées : Assistant, Mes IA, Catalogue IA, Créations d'Atlas, Apprentissage, Appareils connectés, Laboratoire IA et Paramètres. Appuie sur l'une d'elles pour voir ses outils.

**Pourquoi ?** Tout est toujours là, rangé selon ce que tu veux faire.

**Comment faire**

- « Assistant » : discuter, confier un travail, tâches programmées, Studio, Atelier PCB, Savoir technique, Explorateur, Skills, Plugins, Connecteurs, Accès d'Atlas, Belles voix et Direction.
- « Mes IA » : tes IA installées, « Qui fait quoi » et les IA en ligne. « Catalogue IA » : en installer une autre.
- « Créations d'Atlas » : voir, éteindre ou supprimer ce qu'il a créé.
- « Apprentissage » : mémoires, « Mes fiches », veille web, « Apprendre un site », Professeur, Examen, Tableau de notes, Réflexes et Atlas-MoE.
- « Appareils connectés » : Mini-datacenter, le noyau, ton téléphone, disques, NAS, autres PC et Rig GPU.
- « Laboratoire IA » : Labo sécurité, Laboratoire neuronal, intelligence évolutive et « Ses progrès ».
- « Paramètres » : Premiers pas, Manuel, protection du PC, apparence, réparation, journaux, activité, Atlas Neural Live et réglages du moteur.

**Exemple** : Tu cherches le Rig GPU ? « Appareils connectés », puis « Plus d'outils ». Tu veux revenir à ta conversation ? « Assistant », puis « Discuter » : le menu se replie et la zone de texte s'encadre un instant.

**Conseil** : Un point jaune à côté d'une entrée fermée signale que quelque chose t'attend à l'intérieur.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/menu.webp" alt="Capture : Où se trouve chaque outil ?" width="264">

Voir aussi : [Le Mode expert](#mode-expert) · [Par où commencer ?](#premiers-pas) · [Choisir les couleurs d'Atlas](#apparence)

<a name="apparence"></a>
### Choisir les couleurs d'Atlas

Atlas propose cinq thèmes clairs (Classique, Sable, Ciel, Lavande, Menthe) et six thèmes sombres (Classique, Nuit bleue, Braise, Carbone, Néon, Océan).

**Pourquoi ?** Un fond sombre fatigue moins les yeux le soir.

**Comment faire**

- Ouvre « Paramètres », puis « Apparence & mode ».
- Appuie sur la carte qui te plaît : elle montre les vraies couleurs du thème. Le changement est immédiat et Atlas s'en souvient.

**Exemple** : « Sable » est crème et terre cuite, « Ciel » bleu, « Lavande » violet, « Menthe » vert frais. « Nuit bleue » est bleu foncé, « Braise » brun et orange, « Carbone » noir pur et vert, « Néon » violet foncé, rose et cyan, « Océan » bleu pétrole et turquoise.

**Conseil** : Avec « Comme Windows », Atlas prend les couleurs classiques et passe en sombre dès que ton PC y passe. Atlas Neural Live suit ton choix, même si sa fenêtre séparée est déjà ouverte. La fenêtre de démarrage prend tes couleurs au prochain lancement, et la page du téléphone quand tu la recharges. Avec « Comme Windows », cette page suit le réglage du téléphone.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/apparence.webp" alt="Capture : Choisir les couleurs d'Atlas" width="620">

Voir aussi : [Le Mode expert](#mode-expert) · [Où se trouve chaque outil ?](#menu)

<a name="telechargements-reglages"></a>
### Choisir le dossier des téléchargements

Ces réglages fixent le format et le dossier de départ de tous tes téléchargements.

**Pourquoi ?** Tu ne refais pas les mêmes choix à chaque fichier.

**Comment faire**

- Ouvre « Paramètres », puis « Téléchargements ».
- Choisis « Normal » ou « Compressé ».
- Appuie sur « Choisir… » pour prendre un autre dossier.
- Appuie sur « Enregistrer ».

**Exemple** : Décoche « Me demander le format et le dossier à chaque fois » : un clic sur « Télécharger » enregistre tout de suite.

**Conseil** : Si le dossier choisi est introuvable, par exemple sur une clé USB débranchée, Atlas te redemande où enregistrer. Les IA ne vont pas dans ce dossier : leur place se règle dans « Disques & NAS ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/telechargements-reglages.webp" alt="Capture : Choisir le dossier des téléchargements" width="620">

Voir aussi : [Télécharger un fichier, compressé ou non](#telecharger) · [Mes fichiers](#mes-fichiers)

<a name="mode-expert"></a>
### Le Mode expert

Le Mode expert montre tout le temps les outils et les réglages avancés.

**Pourquoi ?** Sans lui, l'écran reste simple. Aucune fonction n'est retirée : elles restent à un clic.

**Comment faire**

- Ouvre « Paramètres », puis « Apparence & mode ».
- Coche « Toujours montrer les outils et réglages avancés ».

**Exemple** : Sans le Mode expert, « Activité en direct » est derrière « Plus d'outils », dans « Paramètres ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/mode-expert.webp" alt="Capture : Le Mode expert" width="620">

Voir aussi : [Où se trouve chaque outil ?](#menu) · [Choisir les couleurs d'Atlas](#apparence)

<a name="configuration"></a>
### Configuration : la puissance d'Atlas

Un seul écran règle ce qu'Atlas peut prendre sur ce PC : processeur, carte graphique et mémoire vive.

**Pourquoi ?** Ces limites étaient dispersées. Ici, tu changes une valeur une fois : l'intelligence évolutive, le Mini-datacenter et « Cluster intelligent » suivent. Un changement fait là-bas se voit ici aussi.

**Comment faire**

- Ouvre « Paramètres », puis « Configuration ».
- Choisis un profil : Automatique, Silencieux, Équilibré ou Puissant.
- Ou bouge un curseur : il s'applique dès que tu le lâches.
- « Automatique » retire les limites et remet dans les autres écrans tes valeurs d'avant.

**Exemple** : Tu travailles sur un gros document. « Silencieux » laisse à Atlas un quart du processeur et 40 % de la carte graphique.

**Conseil** : Une carte graphique ne se bride pas. Atlas se repose entre deux calculs de fond, pour respecter la part choisie en moyenne : sa charge monte et descend. Le chat ne fait pas ces pauses. Un entraînement garde les limites qu'il avait à son départ. La mémoire réglée ici ne change pas la taille de l'IA du chat. Si ce PC prête sa puissance à un autre, le curseur du prêt s'affiche aussi.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/configuration.webp" alt="Capture : Configuration : la puissance d'Atlas" width="620">

Voir aussi : [Choisir quand Atlas apprend](#configuration-apprentissage) · [Changer de puissance à certaines heures](#configuration-horaire) · [Extrême : apprendre sans pause](#extreme) · [Tout arrêter d'un coup](#tout-arreter)

<a name="taille-fichiers"></a>
### Choisir la taille des fichiers acceptés

Tu choisis jusqu'où Atlas accepte un fichier, un dossier ou un import dans la mémoire.

**Comment faire**

- Ouvre « Paramètres », puis « Configuration », partie « Taille des fichiers ».
- Écris un nombre : il est enregistré aussitôt.
- « Sans limite » retire la limite.
- « Valeurs de départ » remet 200 Mo par fichier, 1 000 Mo et 10 000 fichiers par dossier, 100 Mo pour la mémoire.

**Exemple** : Ton manuel scanné pèse 350 Mo : écris 400 dans « Fichier joint (Mo) ».

**Conseil** : Même sans limite, Atlas refuse un fichier plus gros que la mémoire ou le disque libres de ce PC, et donne la raison. 1 000 Mo font environ 1 Go. Plus un fichier est gros, plus sa lecture est longue. Le « Labo sécurité » et les fiches importées dans « Mes fiches » gardent leurs propres limites.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/taille-fichiers.webp" alt="Capture : Choisir la taille des fichiers acceptés" width="620">

Voir aussi : [Joindre un fichier ou une image](#joindre-fichier) · [Joindre un dossier entier](#joindre-dossier) · [Importer des documents](#importer-documents) · [Faire lire un long fichier en entier](#lire-en-entier)

<a name="configuration-apprentissage"></a>
### Choisir quand Atlas apprend

« Apprentissage web » et « Apprendre un site » ont chacun leur interrupteur et leur curseur d'intensité.

**Pourquoi ?** Tu peux vouloir lire un site vite, pendant que la veille reste discrète.

**Comment faire**

- Ouvre « Configuration », partie « Apprentissages ».
- Coche « Seulement quand je n'utilise pas le PC » pour qu'il attende ton absence.
- Règle « Intensité » : à 50 %, il se repose aussi longtemps qu'il travaille.

**Exemple** : Intensité à 50 % : après une page lue en 10 secondes, Atlas attend 10 secondes. Une carte graphique limitée allonge encore ce repos.

**Conseil** : Les mêmes réglages sont dans « Apprentissage web » et « Apprendre un site ». Atlas reprend après 2 minutes sans souris ni clavier. Il ne sait mesurer ton activité que sous Windows. « Garder Windows fluide », dans « Protection du PC », change les deux interrupteurs d'un coup.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/configuration-apprentissage.webp" alt="Capture : Choisir quand Atlas apprend" width="620">

Voir aussi : [Configuration : la puissance d'Atlas](#configuration) · [Extrême : apprendre sans pause](#extreme) · [Garder Windows fluide](#windows-fluide) · [La veille automatique (Apprentissage web)](#veille) · [Apprendre un site entier](#apprendre-site)

<a name="extreme"></a>
### Extrême : apprendre sans pause

« Extrême » fait travailler l'apprentissage web et « Apprendre un site » en permanence, même quand tu te sers du PC.

**Pourquoi ?** Tu veux qu'Atlas apprenne le plus possible, et tu acceptes que ton PC soit moins fluide.

**Comment faire**

- Ouvre « Configuration ».
- Appuie sur « Extrême », puis confirme.
- Pour l'éteindre, appuie sur « Couper Extrême » ou sur « Tout arrêter ».

**Exemple** : Tu as 20 thèmes et 40 sites dans ta liste. Les recherches s'enchaînent au lieu de partir une fois par heure.

**Conseil** : Windows peut ramer et le PC consomme davantage. Tes questions passent toujours en premier. La limite du processeur, la protection contre la chaleur et les règles des sites restent actives. Extrême ignore l'intensité, les heures choisies et la limite de la carte graphique. Il reste allumé après un redémarrage. Quand il ne trouve plus rien de nouveau, il espace ses recherches, jusqu'à une par heure.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/extreme.webp" alt="Capture : Extrême : apprendre sans pause" width="620">

Voir aussi : [Choisir quand Atlas apprend](#configuration-apprentissage) · [Tout arrêter d'un coup](#tout-arreter) · [Protéger mon PC de la chaleur et du manque de mémoire](#protection-pc) · [La veille automatique (Apprentissage web)](#veille)

<a name="configuration-horaire"></a>
### Changer de puissance à certaines heures

Entre deux heures, Atlas prend un autre profil, puis revient tout seul à tes réglages.

**Pourquoi ?** La nuit, ton PC est libre. Le jour, tu veux le garder pour toi.

**Comment faire**

- Ouvre « Configuration », partie « Horaire ».
- Coche « Changer de profil à certaines heures ».
- Choisis le profil, l'heure de début et l'heure de fin.

**Exemple** : « Puissant » de 22 h à 7 h, et « Silencieux » le reste du temps.

**Conseil** : Atlas doit être ouvert et le PC allumé. Pendant l'horaire, une limite changée dans un autre écran est refusée, avec un message : elle serait effacée aussitôt. Même heure aux deux endroits : le profil vaut toute la journée.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/configuration-horaire.webp" alt="Capture : Changer de puissance à certaines heures" width="620">

Voir aussi : [Configuration : la puissance d'Atlas](#configuration) · [Extrême : apprendre sans pause](#extreme) · [Régler la lecture des sites](#apprendre-site-reglages)

<a name="protection-pc"></a>
### Protéger mon PC de la chaleur et du manque de mémoire

Pendant qu'il travaille, Atlas surveille la chaleur et la mémoire vive. Si la mémoire manque, il met d'abord son travail de fond en attente. S'il chauffe trop, il arrête tout et te dit pourquoi.

**Pourquoi ?** Une IA fait travailler la carte graphique à fond pendant longtemps, et un PC sans mémoire libre se fige.

**Comment faire**

- Ouvre « Paramètres », puis « Protection du PC ».
- Regarde les valeurs du moment.
- Change une limite, puis « Enregistrer ».

**Exemple** : La mémoire se remplit pendant une relecture : Atlas retire l'IA de la mémoire, attend, puis reprend tout seul là où il en était. Avec 90 °C pour la carte graphique, Atlas s'arrête si trois mesures de suite atteignent 90 °C, soit environ 15 secondes.

**Conseil** : Atlas arrête tout si la pause ne suffit pas, ou s'il en faut plus de trois en une heure. Appuie alors sur « Reprendre ». Avant une relecture ou un index, il regarde aussi la mémoire et le disque : il te prévient, et le travail démarre quand même. « Non lisible » veut dire que ton PC ne donne pas cette température aux programmes. C'est toujours le cas du processeur sous Windows. Ta carte et ton processeur ont aussi leur propre protection.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/protection-pc.webp" alt="Capture : Protéger mon PC de la chaleur et du manque de mémoire" width="620">

Voir aussi : [Garder Windows fluide](#windows-fluide) · [Tout arrêter d'un coup](#tout-arreter) · [Les jauges CPU, GPU, RAM et VRAM](#charge-pc) · [Guardian : protéger le PC](#limites-guardian)

<a name="windows-fluide"></a>
### Garder Windows fluide

Quand tu te sers du PC, les tâches de fond d'Atlas attendent. Elles reprennent après 2 minutes sans souris ni clavier.

**Pourquoi ?** La carte graphique qui fait tourner ton IA affiche aussi ton écran. Occupée pendant des heures, elle laisse la barre des tâches et le menu Démarrer attendre leur tour.

**Comment faire**

- Ouvre « Paramètres », puis « Protection du PC ».
- Dans « Garder Windows fluide », choisis « Attendre » ou « Continuer à pleine vitesse ».
- La ligne du dessous dit si Atlas te voit utiliser le PC.

**Exemple** : Tu lances la lecture d'un site de 2000 pages. Atlas lit pendant que tu es absent, et s'arrête dès que tu bouges la souris.

**Conseil** : « Apprendre un site », la veille web et les séances automatiques attendent. Le chat, l'agent et une séance que tu viens de lancer toi-même n'attendent pas : Windows peut encore ralentir pendant une réponse. Un jeu ou un film en plein écran compte comme une utilisation. Ce choix règle aussi les deux apprentissages de « Configuration ». Fonctionne sous Windows seulement.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/windows-fluide.webp" alt="Capture : Garder Windows fluide" width="620">

Voir aussi : [Tout arrêter d'un coup](#tout-arreter) · [Choisir quand Atlas apprend](#configuration-apprentissage) · [Les jauges CPU, GPU, RAM et VRAM](#charge-pc) · [Apprendre un site entier](#apprendre-site) · [Atlas est lent](#atlas-lent)

<a name="tout-arreter"></a>
### Tout arrêter d'un coup

« Tout arrêter », en bas du menu, coupe tout ce que fait Atlas et retire l'IA de la mémoire. Rien ne repart tout seul avant « Reprendre ».

**Pourquoi ?** Ton PC retrouve toute sa puissance, par exemple avant un jeu.

**Comment faire**

- Appuie sur « Tout arrêter ».
- Lis la ligne en haut du chat : elle dit ce qui a été arrêté.
- Le bouton devient « Reprendre ». Appuie dessus pour relancer ce qui était coupé, avec tes réglages de base.
- Le chat répond toujours : ta prochaine question recharge l'IA.

**Exemple** : Réponse, téléchargement, Studio, Explorateur, Professeur, Examen, Tableau de notes, veille web, entraînement, Extrême, intelligence évolutive et prêt de ce PC s'arrêtent ensemble.

**Conseil** : Rien n'est effacé et le téléchargement reprendra où il en était. Même après une fermeture d'Atlas, les apprentissages et les travaux programmés attendent « Reprendre ». Un simple rappel sonne quand même. « Reprendre » laisse Extrême éteint et ne relance pas une séance que tu avais lancée à la main. La protection contre la chaleur arrête tout de la même façon. Une relecture ou un index arrêté ainsi l'affiche, avec un bouton « Reprendre ». L'installation d'un logiciel, comme Docker, va jusqu'au bout pour ne pas l'abîmer.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/tout-arreter.webp" alt="Capture : Tout arrêter d'un coup" width="264">

Voir aussi : [Configuration : la puissance d'Atlas](#configuration) · [Extrême : apprendre sans pause](#extreme) · [Les jauges CPU, GPU, RAM et VRAM](#charge-pc) · [Voir ce que fait Atlas en direct](#activite) · [Atlas est lent](#atlas-lent)

<a name="tout-installer"></a>
### Tout installer en une fois

Un seul bouton prépare ton PC : moteur Ollama, IA conseillée, IA de vision, moteur d'entraînement, veille web, dictée, navigateur d'Atlas, 7-Zip, KiCad, Tailscale, WSL 2, Docker et ses images. Tout se télécharge et s'installe à la suite, sans autre clic.

**Pourquoi ?** Tu évites d'installer chaque outil à la main. L'installeur a déjà tout mis si tu as gardé ses cases ; ce bouton ajoute ce qui manque. Atlas affiche la taille de chaque téléchargement avant de commencer, et un « i » à chaque ligne explique le logiciel.

**Comment faire**

- Ouvre « Vérifier & réparer ».
- Appuie sur « Tout installer ».
- Décoche ce que tu ne veux pas. Appuie sur un « i » pour savoir à quoi sert un logiciel.
- Appuie une fois sur « Tout installer » et laisse Atlas ouvert.
- Réponds Oui aux fenêtres d'autorisation de Windows (KiCad, Tailscale, WSL 2 et Docker).
- Si Atlas affiche « Redémarrer maintenant », redémarre : Atlas se rouvre seul et termine.

**Exemple** : Tu ne veux pas tester de code ? Décoche WSL 2, Docker et ses images, tu gagnes plusieurs Go. Pas de carte électronique ? Décoche KiCad, tu en gagnes 10.

**Conseil** : Sans winget, Atlas télécharge les installateurs officiels (ollama.com, docker.com, kicad.org, tailscale.com) et vérifie leur signature avant de les lancer. Au premier lancement de Docker, accepte son contrat.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/tout-installer.webp" alt="Capture : Tout installer en une fois" width="620">

Voir aussi : [La liste des logiciels installés avec Atlas](#logiciels-atlas) · [Vérifier et réparer Atlas](#verifier-reparer) · [Docker Desktop : l'installation pas à pas](#docker-desktop) · [Redémarrer pendant l'installation](#redemarrage-installation)

<a name="verifier-reparer"></a>
### Vérifier et réparer Atlas

Atlas contrôle ses composants à chaque démarrage et te dit lesquels manquent.

**Pourquoi ?** C'est le premier endroit à regarder quand quelque chose ne marche pas.

**Comment faire**

- Ouvre « Vérifier & réparer ».
- Lis les lignes en rouge ou en orange.
- Appuie sur « Réparer » à côté de la ligne, ou sur « Tout réparer ».
- Appuie sur « Revérifier » à la fin.

**Exemple** : « Moteur Ollama : installé, mais pas démarré » se règle avec « Réparer ».

**Conseil** : Une ligne « Info » n'est pas une panne : c'est une fonction en plus, comme la dictée, KiCad ou Tailscale. « Tout réparer » n'y touche pas ; « Tout installer » les ajoute.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/verifier-reparer.webp" alt="Capture : Vérifier et réparer Atlas" width="620">

Voir aussi : [Tout installer en une fois](#tout-installer) · [Contrôler et réparer le moteur des IA](#diagnostic-moteur) · [« Aucun modèle » ou Atlas ne répond pas](#aucun-modele)

<a name="adresse-ip"></a>
### L'adresse IP de ce PC

L'adresse IP est le numéro de ton PC sur le réseau de la maison. Les autres machines s'en servent pour le trouver.

**Pourquoi ?** Tu en as besoin seulement pour relier plusieurs PC entre eux. Pour utiliser Atlas sur un seul PC, il n'y a rien à régler.

**Comment faire**

- Regarde l'adresse affichée ci-dessus : Atlas vient de la lire sur ton PC.
- Pour un rig, écris-la dans « Configurer mon rig », champ « IPv4 privée / VPN ».
- Pour une autre machine, écris l'adresse de cette machine dans « Réseau de calcul ».
- Appuie sur « Enregistrer ».

**Exemple** : 192.168.1.20 est une adresse de maison classique. 127.0.0.1 veut dire « ce PC lui-même » : aucune autre machine ne peut l'utiliser.

**Conseil** : La box peut changer cette adresse. Pour la garder, réserve-la dans les réglages de ta box (souvent « bail DHCP statique »). N'utilise pas ton adresse Internet publique.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/adresse-ip.webp" alt="Capture : L'adresse IP de ce PC" width="620">

Voir aussi : [Inscrire une machine à la main](#inscrire-machine) · [Configurer un rig : nom, adresse et cartes](#rig-reseau) · [L'adresse et le port de l'interface d'Atlas](#adresse-interface) · [Contrôler un appareil ou un site](#labo-appareils)

<a name="une-seule-fenetre"></a>
### Une seule fenêtre d'Atlas à la fois

Atlas ne s'ouvre qu'une fois sur ton PC. Si tu le relances, la fenêtre déjà ouverte revient devant.

**Pourquoi ?** Deux Atlas ouverts ensemble se gênent : ils utilisent les mêmes données et peuvent bloquer une mise à jour.

**Comment faire**

- Il n'y a rien à régler.
- Si Atlas est resté bloqué sans fenêtre, il te propose de fermer l'ancien : réponds « Oui ».
- S'il tourne en mode console, la fenêtre te propose aussi de le fermer.

**Exemple** : Tu cliques deux fois sur l'icône d'Atlas : une seule fenêtre s'ouvre.

**Conseil** : Réponds « Non » si Atlas travaille encore, par exemple pendant un entraînement : le fermer arrête ce travail.

Voir aussi : [Une mise à jour a été annulée](#maj-annulee) · [« Port 11435 occupé »](#port-occupe) · [Mettre Atlas à jour](#mises-a-jour)

<a name="adresse-interface"></a>
### L'adresse et le port de l'interface d'Atlas

Atlas s'affiche à une adresse réservée à ton PC, qui commence par 127.0.0.1. Le nombre après les deux-points est le port.

**Pourquoi ?** Personne d'autre sur le réseau ne peut ouvrir ton Atlas. C'est voulu, pour protéger tes conversations.

**Comment faire**

- Il n'y a rien à régler : Atlas choisit un port libre à chaque démarrage.
- Pour garder toujours le même port, lance Atlas en mode console avec « --port », par exemple : python lancer.py --port 8765.

**Exemple** : http://127.0.0.1:8765/ ouvre Atlas sur ce PC seulement.

Voir aussi : [L'adresse IP de ce PC](#adresse-ip) · [Atlas sur un téléphone Android](#android) · [Les ports utilisés par Atlas](#ports-reseau)

<a name="dossier-donnees"></a>
### Où sont mes données ?

Conversations, souvenirs, notes et réglages sont dans un dossier de ton PC. Rien n'est stocké sur Internet.

**Pourquoi ?** Connaître ce dossier sert à faire une copie de sécurité ou à changer de PC.

**Comment faire**

- Ouvre « Diagnostics & modèles ».
- Descends jusqu'à « Stockage » : le chemin complet est affiché.

**Exemple** : Sous Windows, c'est %LOCALAPPDATA%\\Atlas IA Local. Colle ce texte dans la barre de l'Explorateur pour l'ouvrir.

**Conseil** : Ferme Atlas avant de copier ce dossier, et ne modifie pas les fichiers à la main.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/dossier-donnees.webp" alt="Capture : Où sont mes données ?" width="620">

Voir aussi : [Sauvegarder mes données](#sauvegarder) · [Mes fichiers](#mes-fichiers) · [Utiliser un disque externe ou un NAS](#bibliotheque-externe)

<a name="sauvegarder"></a>
### Sauvegarder mes données

Atlas peut copier sa base complète, conversations comprises, sur plusieurs disques ou NAS. La sauvegarde portable (opt-in) conserve aussi l'index de la mémoire, le lexique, les données d'apprentissage et les réseaux entraînés.

**Pourquoi ?** Si ton disque tombe en panne, tu ne perds pas tes conversations.

**Comment faire**

- Branche ton disque ou monte le partage de ton NAS.
- Ouvre « Disques & NAS » et écris le dossier.
- Coche « Activer l'archivage automatique » et « Sauvegarder aussi la base complète ».
- Pour les acquis neuronaux et les autres données personnelles, coche aussi « Sauvegarde portable ».
- Appuie sur « Enregistrer », puis « Synchroniser maintenant ».

**Exemple** : Dossier D:\\SauvegardeAtlas, synchronisation toutes les 30 minutes.

**Conseil** : L'index sauvegardé retient ce qui est déjà lu : après une reprise, Atlas ne recalcule que ce qui manque. Cette copie contient tes conversations privées. Choisis un dossier que toi seul peux lire.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/sauvegarder.webp" alt="Capture : Sauvegarder mes données" width="620">

Voir aussi : [Où sont mes données ?](#dossier-donnees) · [Utiliser un disque externe ou un NAS](#bibliotheque-externe) · [Exporter, importer ou archiver un projet](#projet-exporter)

<a name="mises-a-jour"></a>
### Mettre Atlas à jour

Au démarrage, Atlas regarde si une nouvelle version existe et te demande ton accord avant de l'installer.

**Pourquoi ?** Les nouvelles versions apportent des fonctions et des corrections. Tes données ne sont pas touchées.

**Comment faire**

- Ferme Atlas, puis rouvre-le.
- Réponds « Oui » quand il propose la mise à jour.
- S'il te demande de fermer un autre Atlas, ferme-le, puis appuie sur « Réessayer ».
- Laisse sa fenêtre ouverte : le logo d'Atlas tourne et une barre montre chaque étape (téléchargement, sauvegarde, remplacement, vérification), puis Atlas s'ouvre. Compte une à deux minutes, plus si des modules sont à télécharger.

**Exemple** : « Mise à jour vers la version 0.63.0, Téléchargement : 6 Mo sur 9 Mo ». Tu peux aussi lancer METTRE\_A\_JOUR.bat dans le dossier d'Atlas, Atlas fermé.

**Conseil** : Pour ne plus vérifier au démarrage, mets ATLAS\_UPDATE\_AUTO=0 dans le fichier .env.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/mises-a-jour.webp" alt="Capture : Mettre Atlas à jour" width="264">

Voir aussi : [Une mise à jour a été annulée](#maj-annulee) · [Une seule fenêtre d'Atlas à la fois](#une-seule-fenetre) · [Sauvegarder mes données](#sauvegarder) · [Le fichier .env](#jeton-github)

<a name="jeton-github"></a>
### Le fichier .env

Le fichier .env, dans le dossier d'Atlas, garde tes clés et quelques réglages. Il n'est jamais envoyé sur GitHub.

**Pourquoi ?** Tu peux y changer un réglage sans toucher au programme. Les mises à jour marchent sans jeton GitHub, car le dépôt d'Atlas est public.

**Comment faire**

- Copie .env.example et nomme la copie .env.
- Écris la valeur après le signe =, puis enregistre.
- Redémarre Atlas.
- Si une ancienne ligne ATLAS\_GITHUB\_TOKEN= est remplie, tu peux la vider : elle ne sert plus.

**Exemple** : ATLAS\_UPDATE\_CANAL=stable ne propose que les versions finales ; auto suit le type de ta version actuelle.

**Conseil** : Ne montre ce fichier à personne. Les clés des IA en ligne s'y rangent toutes seules depuis l'écran « IA en ligne ».

Voir aussi : [Mettre Atlas à jour](#mises-a-jour) · [Ajouter la clé d'un hébergeur gratuit](#cle-hebergeur)

<a name="charge-pc"></a>
### Les jauges CPU, GPU, RAM et VRAM

En bas du menu, quatre jauges montrent en direct le travail de ton PC : processeur, carte graphique, mémoire vive et mémoire de la carte.

**Pourquoi ?** Elles disent ce qui ralentit Atlas. Une jauge devient orange à partir de 90 %.

**Comment faire**

- Regarde-les pendant une réponse.
- Passe la souris dessus pour voir le nom et le détail de chaque carte.

**Exemple** : VRAM à 98 % : le modèle remplit ta carte. Prends un modèle plus petit ou réduis le contexte.

**Conseil** : « — » veut dire que la valeur n'est pas mesurable sur ce PC. Ce n'est pas une panne.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/charge-pc.webp" alt="Capture : Les jauges CPU, GPU, RAM et VRAM" width="264">

Voir aussi : [Atlas Neural Live : voir Atlas travailler en 3D](#neural-live) · [Le noyau : tes appareils et ce qu'ils font](#noyau) · [Voir ce que fait Atlas en direct](#activite) · [Choisir la carte graphique](#carte-graphique) · [Atlas est lent](#atlas-lent) · [Guardian : protéger le PC](#limites-guardian)

<a name="noyau"></a>
### Le noyau : tes appareils et ce qu'ils font

Le noyau montre ton PC et tes appareils un par un, avec leur charge, l'agent et le skill qui travaillent.

**Pourquoi ?** Tu vois d'un coup d'œil si un appareil est connecté, s'il sert de télécommande ou s'il calcule vraiment.

**Comment faire**

- Ouvre « Appareils connectés », puis « Le noyau ». Tu peux aussi cliquer sur le dessin au-dessus des jauges, puis sur « Appareils ».
- Lis l'étiquette de chaque appareil : « Calcule », « Prêt à calculer », télécommande ou pas connecté.
- Une étiquette en pointillés : pas connecté, ou visible dans Tailscale mais pas encore relié à Atlas.
- Les barres montrent la charge mesurée.
- « Voir en grand » ouvre Atlas Neural Live.

**Exemple** : « 2 connectés · 1 calcule » et « Agent Rédacteur · Skill Écrire clairement ».

**Conseil** : Une télécommande ne calcule pas : appuie sur « Utiliser sa puissance », puis accepte sur le téléphone. Quand il calcule, tu lis sa batterie, sa vitesse et la part de processeur utilisée par Atlas ; sa charge totale et sa mémoire libre restent inconnues d'une page web. Il passe en « Pas connecté » quand sa page est fermée ou son écran éteint.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/noyau.webp" alt="Capture : Le noyau : tes appareils et ce qu'ils font" width="620">

Voir aussi : [Atlas Neural Live : voir Atlas travailler en 3D](#neural-live) · [Les jauges CPU, GPU, RAM et VRAM](#charge-pc) · [Utiliser Atlas depuis ton téléphone](#telephone-atlas) · [Ajouter un appareil au mini-datacenter](#parc-ajouter) · [Faire calculer un iPhone ou un Android sans rien installer](#parc-telephone)

<a name="neural-live"></a>
### Atlas Neural Live : voir Atlas travailler en 3D

Une vue en 3D de tout ce qui existe et travaille dans Atlas. Chaque point est un élément réel, chaque trait une vraie relation, chaque impulsion un échange qui vient d'avoir lieu.

**Pourquoi ?** Tu vois d'un coup d'œil ce qui travaille : le processeur, la carte graphique, le disque, l'IA chargée, la mémoire, un agent ou un autre PC.

**Comment faire**

- Clique sur le dessin au-dessus des jauges.
- « Fenêtre séparée » l'ouvre à côté d'Atlas.
- Fais tourner avec la souris, zoome avec la molette, déplace avec le clic droit.
- Clique un point pour lire ses mesures. Double-clique pour entrer dedans, puis Échap pour remonter.
- Plus un point est grand et vif, plus il travaille.
- Autour du processeur, de la carte graphique et du disque, des boules circulent. Plus le travail mesuré est fort, plus elles sont nombreuses et rapides. Au repos, il n'y en a pas.
- Clique un de ces éléments : « Transferts en cours » donne la mesure de chaque liaison.
- Au centre, en doré : le cœur d'Atlas, avec son IA et ses propres neurones.
- Un neurone qui clignote est né depuis moins de 24 heures. Le cadre en haut à gauche les compte et t'y emmène. Le bouton « Neurones » le montre ou le cache.
- Une branche qui grossit pousse doucement ses voisines. Quand elle rétrécit, tout revient à sa place.
- Chaque plugin installé a son point, relié à ses connecteurs. Il ne s'anime que s'il travaille. Éteint, c'est un anneau vide.
- Pour voir le vrai nombre de neurones, choisis « Maximale » dans « Qualité » : un point pour un neurone. La mémoire aussi : un point pour chaque fiche, note, document, souvenir, message et mot du lexique. Les totaux sont écrits sous le dessin.
- En vert, « Apprentissage » : les essais non retenus et les anciens réseaux, avec leurs neurones. « Maximale » les montre tous. Les autres qualités montrent les 24 derniers.
- Les skills sont rangés par thème, avec leur nombre. Double-clique un thème pour en voir plus, choisis une « Qualité » plus haute, ou tape un nom dans « Trouver un élément ».
- En bas, chaque ligne est un échange réel. Clique dessus pour voir d'où il vient.

**Exemple** : Tu lances l'index de la mémoire : des boules partent vers le disque, et les fiches s'allument une à une.

**Conseil** : Windows ne compte pas ces transferts un par un. Les boules suivent l'occupation ou le débit mesuré : une boule n'est pas un paquet précis, et leur sens n'est pas mesuré. Pour le disque, Windows donne le débit de chaque programme, sans dire quel disque : Atlas le relie à celui où sont ses fichiers. Entre le processeur et la carte graphique, les boules suivent le moteur « Copy » de la carte ; si Windows ne le donne pas, le trait reste sans boule. Un réseau « en veille » entre deux tâches, c'est normal. Clique une couche pour lire son dernier relevé : une sortie non nulle ne prouve pas qu'elle est utile. Double-clique la table des notes ou des messages, ou « Mémoire cognitive ACEE », pour voir les éléments récents, sans leur texte. « Maximale » compte les réseaux créés par Atlas, et ceux des PC qui les partagent. Une grande IA comme Qwen a trop de neurones pour ça : ses points sont ses couches et ses experts. Au-delà de 300 000 neurones des réseaux en service, 300 000 neurones d'essais ou 300 000 éléments de mémoire, ou sans carte graphique, un point en représente plusieurs, et c'est écrit sous le dessin. Les neurones verts ne servent plus à répondre : ils sont gardés en souvenir, et comptés à part. « Qualité » change seulement le dessin : tout reste allumé et utilisable. Une qualité haute ralentit un petit PC. Ton choix est gardé au prochain démarrage. Si la carte graphique peine, Atlas allège le dessin tout seul : image moins fine, puis moins de points. « Dessin allégé » s'écrit alors sous le dessin. Choisis une qualité pour repartir de zéro. Si les réseaux d'Atlas ne peuvent pas être lus, le cadre des neurones écrit pourquoi, et les derniers connus restent dessinés. Le thème d'un skill vient des mots de son nom, il peut se tromper. Ollama et llama.cpp ne disent pas quels experts ils choisissent : Atlas les montre en anneaux vides. Tes textes, tes mots de passe et tes codes sont masqués par « ·· ». La vue ne mesure rien quand elle est fermée ou cachée.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/neural-live.webp" alt="Capture : Atlas Neural Live : voir Atlas travailler en 3D" width="620">

Voir aussi : [Neural Live : lire les couleurs et le chemin d'une réponse](#neural-live-couleurs) · [Neural Live : voir tes autres PC en 3D](#neural-live-pc) · [Le noyau : tes appareils et ce qu'ils font](#noyau) · [Les jauges CPU, GPU, RAM et VRAM](#charge-pc) · [Voir ce que fait Atlas en direct](#activite) · [Installer le modèle Atlas](#modele-atlas) · [Comment ton IA se développe, et comment t'en rendre compte](#ia-se-developpe)

<a name="neural-live-couleurs"></a>
### Neural Live : lire les couleurs et le chemin d'une réponse

Chaque couleur est une famille : elles sont écrites sous le dessin. Clique un nom pour cacher ou montrer sa branche.

**Pourquoi ?** Tu sais ce qui a vraiment servi à ta réponse, et pourquoi un travail attend.

**Comment faire**

- Pose une question. Les skills et les fiches donnés à l'IA s'allument l'un après l'autre, jusqu'à elle.
- À droite, « Chemin de la réponse » donne la liste. Clique une étape pour y aller.
- « Voir le titre » affiche le nom d'une fiche. Il n'est lu que si tu le demandes.
- Doré : le cœur d'Atlas. Orange : les autres IA, comme Qwen.
- Violet : la mémoire. Une fiche brillante est dans l'index, une fiche pâle n'y est pas encore.
- Fuchsia : le lexique. Chaque point est un mot, relié aux mots du même sujet. Les traits s'allument quand Atlas s'en sert pour chercher.
- Jaune citron, en trait animé : les routes qu'Atlas s'est créées. Vert citron : les skills et agents. Vert : l'apprentissage, avec les essais non retenus, les anciens réseaux, les familles d'architectures et les variantes des skills.
- Un trait entre deux familles : un croisement a eu lieu. Une famille grisée ne progresse plus.
- Près de « Agents », chaque correction qu'Atlas prépare a son point. Testée, elle porte un anneau orange : elle attend ta décision.
- Anneau épais orange : ça attend. Anneau épais rouge : c'est bloqué. Clique l'élément, la raison est écrite dans sa fiche.
- Fin anneau vide : l'élément existe, mais son activité n'est pas mesurable.

**Exemple** : L'index porte un anneau orange, et sa fiche dit : « Le chat répond : l'index attend. »

**Conseil** : Le chemin montre ce qui a été donné à l'IA. Personne ne peut mesurer ce qu'elle en a retenu. Il s'efface vingt secondes après la réponse, et n'existe pas pour une IA en ligne. Les mots du lexique viennent de tes fiches : cache la branche « Lexique » avant de partager une image de ton écran. L'index éteint, aucune fiche n'est pâle.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/neural-live-couleurs.webp" alt="Capture : Neural Live : lire les couleurs et le chemin d'une réponse" width="620">

Voir aussi : [Atlas Neural Live : voir Atlas travailler en 3D](#neural-live) · [Trouver les fiches par leur contenu](#index-memoire) · [Trouver une panne avec le Savoir technique](#savoir-technique) · [Voir ce que fait Atlas en direct](#activite) · [Les routes : Atlas se crée des chemins plus rapides](#routes)

<a name="neural-live-pc"></a>
### Neural Live : voir tes autres PC en 3D

Chaque PC relié apparaît à côté du tien, avec sa propre petite 3D : processeur, carte graphique, neurones, mémoire, skills et lexique.

**Pourquoi ?** Tu vois lequel travaille, et les boules quand ils partagent.

**Comment faire**

- Relie tes PC dans « Mes appareils », puis choisis ce qu'ils partagent.
- Le cadre « Ressources » s'ouvre tout seul la première fois.
- Un bloc par PC : « En ligne », « Au travail » ou « Éteint ». Clique un bloc pour aller à sa 3D.
- Double-clique ce PC pour voir ses cœurs, ses thèmes de skills et ses types de fiches.
- Un PC éteint devient gris et garde sa dernière 3D connue.
- « 3D vide » dans son bloc : la phrase dit quoi faire. Le plus souvent, il faut répondre à la question du partage sur les deux PC.

**Exemple** : « PC-salon · Au travail », avec une carte graphique à 71 %.

**Conseil** : Un PC n'envoie que des nombres et des noms de thèmes. Jamais une discussion, un titre, un mot du lexique ou le contenu d'une fiche. Un type que tu ne partages pas n'est pas envoyé, même en nombre ; si tu ne partages rien, rien ne part. Il faut Atlas 0.78 ou plus sur chaque PC. Chaque PC voit ceux auxquels il est relié directement. La 3D de l'autre est mise à jour toutes les cinq secondes quand quelqu'un la regarde, sinon toutes les minutes.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/neural-live-pc.webp" alt="Capture : Neural Live : voir tes autres PC en 3D" width="620">

Voir aussi : [Atlas Neural Live : voir Atlas travailler en 3D](#neural-live) · [Choisir ce que ce PC donne et reçoit](#partage-choix) · [Partager l'apprentissage entre tes PC](#savoir-partage) · [Le noyau : tes appareils et ce qu'ils font](#noyau)

<a name="activite"></a>
### Voir ce que fait Atlas en direct

Chaque action d'Atlas s'affiche sur une ligne, avec l'heure : modèle chargé ou retiré de la mémoire, question traitée, souvenir enregistré, apprentissage, avancement de la relecture et de l'index, téléchargement, erreur.

**Pourquoi ?** Tu sais si Atlas travaille, ce qui occupe la mémoire de ton PC, et pourquoi il est lent.

**Comment faire**

- Ouvre « Paramètres », « Plus d'outils », puis « Activité en direct ».
- Laisse les lignes défiler.
- Remonte dans la liste pour lire tranquillement : le défilement s'arrête. Redescends en bas pour le reprendre.

**Exemple** : En haut, le bloc « Ce qu'Atlas sait de son travail » résume ses travaux. Plus bas, « qwen3:8b chargé en mémoire : 5,2 Go sur la carte graphique, 0,0 Go en mémoire vive » : tout tient sur ta carte, c'est le plus rapide.

**Conseil** : Le texte de tes conversations et de tes souvenirs n'y est jamais écrit, et les clés sont masquées. Les lignes sont aussi dans activite.log, dans ton dossier de données.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/activite.webp" alt="Capture : Voir ce que fait Atlas en direct" width="620">

Voir aussi : [Journaux : relire ce qu'Atlas a fait](#journaux) · [Demander à Atlas ce qu'il fait](#conscience) · [Atlas Neural Live : voir Atlas travailler en 3D](#neural-live) · [La fenêtre noire qui s'ouvre avec Atlas](#fenetre-noire) · [Les jauges CPU, GPU, RAM et VRAM](#charge-pc) · [Atlas est lent](#atlas-lent) · [Lire le journal de réparation](#journal)

<a name="journaux"></a>
### Journaux : relire ce qu'Atlas a fait

Une seule page réunit quatre journaux : « Erreurs et bugs », « Évolution », « Activité » et « Discussions ». En haut, un résumé de la journée.

**Pourquoi ?** Tu sais ce qu'Atlas a fait pendant ton absence, ce qu'il a appris et ce qui demande ton attention.

**Comment faire**

- Ouvre « Paramètres », puis « Journaux ».
- Lis le résumé, puis choisis un journal.
- Écris un mot dans « Chercher », ou change la période.
- « Enregistrer » en fait un fichier texte.

**Exemple** : Dans « Discussions », une ligne dit : « IA : qwen3:8b, 2 souvenirs relus, recherche sur Internet ». « Sites consultés » donne les adresses, et « Ouvrir la discussion » t'y ramène.

**Conseil** : Le texte de tes discussions n'y est pas recopié, seulement leur titre et les mots cherchés sur Internet. Une conversation éphémère n'y entre pas. Une réponse d'avant la version 0.86 porte la date de sa discussion, avec « Vers ». Tout reste sur ce PC.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/journaux.webp" alt="Capture : Journaux : relire ce qu'Atlas a fait" width="620">

Voir aussi : [Le journal des erreurs et des bugs](#journaux-erreurs) · [Choisir combien de temps garder les journaux](#journaux-duree) · [Voir ce que fait Atlas en direct](#activite) · [Demander à Atlas ce qu'il fait](#conscience) · [Journal des actions](#journal-actions)

<a name="journaux-erreurs"></a>
### Le journal des erreurs et des bugs

Chaque problème a une ligne : ce qui a raté, la raison si elle est connue, et le nombre de fois.

**Pourquoi ?** Une vieille erreur ne se fait plus passer pour une nouvelle.

**Comment faire**

- « Nouvelle » : vue pour la première fois depuis moins de 24 heures. « Revenue » : elle était déjà connue. « Ancienne » : pas revue depuis 24 heures.
- « Marquer réglée » la sort du résumé. Si elle revient, elle se rouvre.
- « Copier le rapport » prépare un texte à coller où tu demandes de l'aide.
- « Préparer une correction » confie un bug à Atlas, sur une copie de son programme.

**Exemple** : « La fenêtre d'Atlas ne répond plus depuis 15 secondes » dit si la 3D était ouverte, et avec quelle qualité.

**Conseil** : Les clés, les mots de passe reconnus et le nom de ton compte Windows sont masqués. Relis quand même un rapport avant de l'envoyer. « Demande refusée » n'est pas une panne : Atlas t'a expliqué pourquoi il ne pouvait pas. Un arrêt brutal de Windows ou d'Atlas peut ne laisser aucune ligne.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/journaux-erreurs.webp" alt="Capture : Le journal des erreurs et des bugs" width="620">

Voir aussi : [Journaux : relire ce qu'Atlas a fait](#journaux) · [Faire corriger une panne par Atlas](#corriger-panne) · [Vérifier et réparer Atlas](#verifier-reparer) · [Atlas se répare tout seul](#conscience-reparer) · [Lire le journal de réparation](#journal)

<a name="journaux-duree"></a>
### Choisir combien de temps garder les journaux

Atlas enlève chaque jour les lignes trop anciennes : après 90 jours, sauf si tu choisis 30 jours ou un an.

**Comment faire**

- En bas de « Journaux », change « Garder les journaux ».
- Pour tout enlever d'un journal, ouvre-le et appuie sur « Vider ce journal ».

**Exemple** : Avec « 30 jours », une erreur pas revue depuis un mois disparaît toute seule.

**Conseil** : Ce nettoyage vaut aussi pour le journal des travaux et le journal des actions. Il n'efface ni discussion, ni fiche, ni réseau.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/journaux-duree.webp" alt="Capture : Choisir combien de temps garder les journaux" width="620">

Voir aussi : [Journaux : relire ce qu'Atlas a fait](#journaux) · [Voir et éteindre ce qu'Atlas a créé](#creations) · [Où sont mes données ?](#dossier-donnees)

<a name="fenetre-noire"></a>
### La fenêtre noire qui s'ouvre avec Atlas

Sous Windows, une fenêtre noire s'ouvre avec Atlas et fait défiler son activité en direct.

**Pourquoi ?** Tu peux la garder à côté d'Atlas pour voir ce qu'il fait, même quand tu es sur un autre écran.

**Comment faire**

- Pour la fermer, clique sur sa croix : Atlas continue de marcher.
- Pour la rouvrir : « Activité en direct », puis « Ouvrir la fenêtre noire ».
- Pour ne plus la voir au démarrage, décoche « L'ouvrir à chaque démarrage ».

**Exemple** : Pendant une réponse, tu y vois le modèle se charger, puis sa vitesse d'écriture. Pendant une relecture ou un index, une ligne par minute donne l'avancement.

**Conseil** : Cliquer dans la fenêtre noire peut figer son affichage. Appuie sur Échap pour le reprendre. Atlas, lui, n'est pas ralenti.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/fenetre-noire.webp" alt="Capture : La fenêtre noire qui s'ouvre avec Atlas" width="620">

Voir aussi : [Voir ce que fait Atlas en direct](#activite) · [Une seule fenêtre d'Atlas à la fois](#une-seule-fenetre)

<a name="desinstaller"></a>
### Désinstaller Atlas

Une fenêtre te demande quoi faire de tes données et des logiciels, avant de supprimer quoi que ce soit.

**Pourquoi ?** Tout peut partir, et rien de personnel ne disparaît sans ton accord. Au départ, toutes tes données sont sur « Garder ».

**Comment faire**

- Ouvre les Paramètres de Windows, puis « Applications », cherche « Atlas IA » et choisis « Désinstaller ».
- Pour chaque type de données (discussions, souvenirs, projets, apprentissage, skills, réglages, sauvegardes), choisis « Garder », « Exporter puis retirer » ou « Supprimer ».
- Coche les modèles et logiciels à retirer. Ceux qu'Atlas a installés sont déjà cochés, sauf si autre chose s'en sert. Les copies rangées dans « IA d'Atlas » sont montrées, jamais cochées d'avance.
- L'accès de ton téléphone est refermé dans tous les cas.
- Relis le résumé, puis confirme.
- Si tu avais décompressé Atlas à la main, lance plutôt DESINSTALLER.bat dans son dossier.

**Exemple** : Tu changes de PC ? Appuie sur « Tout exporter », choisis une clé USB, puis reprends ce dossier dans Atlas sur le nouveau PC.

**Conseil** : « Origine inconnue » veut dire qu'Atlas ne sait pas qui a installé le logiciel : il reste, sauf si tu le coches. L'export est relu avant toute suppression ; s'il échoue, rien n'est effacé.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/desinstaller.webp" alt="Capture : Désinstaller Atlas" width="538">

Voir aussi : [Reprendre mes données après une réinstallation](#reprendre-donnees) · [Retirer un logiciel installé par Atlas](#desinstaller-logiciels) · [Où sont mes données ?](#dossier-donnees)

<a name="reprendre-donnees"></a>
### Reprendre mes données après une réinstallation

Atlas remet les données que tu avais exportées en le désinstallant, sur ce PC ou sur un autre.

**Pourquoi ?** Tu retrouves tes discussions, souvenirs, projets et l'apprentissage de ton IA. Si tu les avais seulement gardées, tu n'as rien à faire : elles reviennent toutes seules.

**Comment faire**

- Ouvre « Vérifier & réparer », partie « Reprendre mes données ».
- Appuie sur « Choisir » à côté de l'export trouvé, ou écris son dossier.
- Appuie sur « Reprendre ce dossier ».
- Ferme Atlas, puis rouvre-le.

**Exemple** : Un export sur une clé USB s'écrit E:\\Atlas-export-2027-01-15-14h30.

**Conseil** : Les données s'ajoutent à celles d'ici. Un export ne peut être repris qu'une fois, pour éviter les doublons. Les modèles d'IA ne sont pas dans l'export : retélécharge-les.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/reprendre-donnees.webp" alt="Capture : Reprendre mes données après une réinstallation" width="620">

Voir aussi : [Désinstaller Atlas](#desinstaller) · [Sauvegarder mes données](#sauvegarder) · [Où sont mes données ?](#dossier-donnees)

<a name="theme-02_chat"></a>
## Le chat

<a name="poser-question"></a>
### Poser une question

La zone du bas est l'endroit où tu parles à Atlas. Il répond avec l'IA choisie dans le menu « Modèle ».

**Comment faire**

- Écris ta demande.
- Appuie sur Entrée pour l'envoyer.
- Appuie sur Maj+Entrée pour aller à la ligne.
- Appuie sur Échap ou « Arrêter » pour stopper une réponse.

**Exemple** : « Écris un mail poli pour demander un report de rendez-vous à jeudi. »

**Conseil** : Passe la souris sur ta question pour la modifier, ou régénère la dernière réponse si elle ne te convient pas.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/poser-question.webp" alt="Capture : Poser une question" width="620">

Voir aussi : [Ouvrir et cacher les options du message](#options-message) · [Choisir l'IA qui répond](#modele-chat) · [Joindre un fichier ou une image](#joindre-fichier) · [Dicter et écouter les réponses](#dicter) · [Faire un calcul sans IA](#calcul-direct)

<a name="coherence-discussion"></a>
### Garder le fil d'une discussion

Si tu écris « cherche la photo » ou « pourquoi ? », Atlas garde la référence dont vous parliez. Si la discussion porte sur un dossier importé dans ta mémoire, « corrige le code » cherche encore dans ce dossier. Il garde les échanges récents, puis priorise des extraits de tes anciennes demandes, contraintes et corrections. Il ne considère pas ses anciennes réponses comme des faits vérifiés.

**Pourquoi ?** Les longues discussions perdent moins facilement leurs décisions et leurs exigences.

**Comment faire**

- Dans « Options », laisse les skills automatiques et la mémoire activés si tu le souhaites.
- Pour une autre discussion, demande explicitement « Retrouve notre ancienne discussion sur… » avec un sujet précis.
- En mode Performance, une demande de suite peut déclencher une relecture locale supplémentaire si le contexte est suffisant.

**Exemple** : « Continue le projet Atlas 0.65.2, garde exactement le visuel ». Les contraintes sont rappelées si elles sont encore pertinentes.

**Conseil** : Les discussions exclues et éphémères ne servent pas à récupérer d'autres discussions. Le mode en ligne ne reçoit pas ce rappel local. La relecture signale des contradictions possibles, elle ne garantit pas la vérité et ne modifie pas silencieusement le premier résultat. En mode Économique, aucune génération supplémentaire. L'examen quotidien mesure le rappel déterministe, pas l'intelligence générale du modèle.

Voir aussi : [Poser une question](#poser-question) · [Agents et skills dans le chat](#agent-chat)

<a name="documents-cites"></a>
### D'où viennent M1, M2 et S1

\[M1\] est un document retrouvé dans ta mémoire locale, \[S1\] une page lue sur Internet. Un fichier joint porte son nom.

**Pourquoi ?** Tu sais si une information vient de tes documents, du web ou de l'IA elle-même.

**Comment faire**

- Regarde sous la réponse : la ligne « Mémoire utilisée » donne le titre de chaque \[M1\], \[M2\].
- Demande « d'où viennent ces documents ? » : Atlas relit l'origine réelle dans ses réponses précédentes.
- Pour lui donner un document, ouvre « Mémoire locale », ou joins-le avec le trombone pour un seul message.

**Exemple** : « Quels sont les documents M1 et M2 ? » : Atlas donne leur titre et dit s'ils viennent de la mémoire ou du trombone.

**Conseil** : Atlas ne montre à l'IA que quelques passages, jamais toute la mémoire. Si elle dit qu'un document n'existe pas, donne son nom exact. Les numéros recommencent à chaque réponse. Si l'IA cite un numéro qui n'existe pas, Atlas te prévient dans « Remarques ».

Voir aussi : [Importer des documents](#importer-documents) · [Joindre un fichier ou une image](#joindre-fichier) · [La case Mémoire](#memoire-chat) · [Recherche Internet dans le chat](#internet-chat)

<a name="photo-originale"></a>
### Demander une vraie photo ou un brochage

Atlas cherche l'image d'origine et l'affiche sous la réponse avec le lien de la page. S'il ne trouve rien de sûr, il le dit.

**Pourquoi ?** Un dessin inventé par une IA peut te faire brancher un fil au mauvais endroit.

**Comment faire**

- Dans « Options », laisse « Internet » sur « Automatique ».
- Demande la photo avec la référence exacte.
- Ouvre le lien sous l'image pour vérifier la page d'origine.

**Exemple** : « Donne-moi la photo du pinout ESP32-WROOM-32 », puis « cherche-la sur Internet » : Atlas garde la référence en tête.

**Conseil** : Pour les modules ESP32-WROOM-32 et 32E, Atlas compare les numéros de broche à un tableau vérifié et écrit une correction visible si l'IA se trompe. Une carte de développement a une autre numérotation. Pour les autres composants, vérifie sur la notice du fabricant avant de brancher.

Voir aussi : [Recherche Internet dans le chat](#internet-chat) · [Créer un PCB dans la discussion](#pcb-discussion) · [Faire lire une image à Atlas](#images-vision) · [D'où viennent M1, M2 et S1](#documents-cites)

<a name="calcul-direct"></a>
### Faire un calcul sans IA

Commence ton message par le signe = et Atlas calcule lui-même, sans utiliser de modèle.

**Pourquoi ?** Le résultat est exact et immédiat. Une IA peut se tromper dans un calcul.

**Comment faire**

- Écris = suivi de ton calcul.
- Appuie sur Entrée.

**Exemple** : = 1250\*1.2 affiche 1500.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/calcul-direct.webp" alt="Capture : Faire un calcul sans IA" width="620">

Voir aussi : [Poser une question](#poser-question) · [Un calcul demandé avec tes mots](#calcul-reconnu)

<a name="calcul-reconnu"></a>
### Un calcul demandé avec tes mots

Tu écris comme tu parles, même avec des fautes. Un petit réseau né sur ton PC reconnaît le calcul demandé, puis une formule exacte donne le résultat.

**Pourquoi ?** Le réseau comprend la demande, la formule ne se trompe pas. Aucune IA ne devine un chiffre, et la réponse arrive tout de suite.

**Comment faire**

- Active l'intelligence évolutive en « Recherche » ou « Évolution permanente » : Atlas crée ce réseau tout seul.
- Écris ta demande dans le chat, sans rien de spécial.
- Il reconnaît les anneaux d'une résistance, la tension, le courant, la résistance, la puissance, la résistance d'une LED, l'hexadécimal, le binaire, un pourcentage et une opération simple.
- Sous la réponse, « Reconnu par un réseau d'Atlas » te dit qu'il a servi.
- Dans Neural Live, le réseau s'allume à ce moment-là.

**Exemple** : « kel resistence pour rouge rouge marron » répond 220 Ω.

**Conseil** : S'il n'est pas sûr, il se tait et l'IA répond comme avant. C'est voulu : mieux vaut se taire que se tromper. Il répond de plus en plus souvent en grandissant. Pour l'éteindre, va dans « Créations d'Atlas ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/calcul-reconnu.webp" alt="Capture : Un calcul demandé avec tes mots" width="620">

Voir aussi : [Faire un calcul sans IA](#calcul-direct) · [Comment ton IA se développe, et comment t'en rendre compte](#ia-se-developpe) · [Voir et éteindre ce qu'Atlas a créé](#creations) · [Atlas Neural Live : voir Atlas travailler en 3D](#neural-live)

<a name="options-message"></a>
### Ouvrir et cacher les options du message

Le bouton « Options », sous la zone de texte, montre ou cache les réglages du message : modèle, Internet, réflexion, mémoire, niveau, mode, style, agent et le reste.

**Pourquoi ?** La zone de texte prend moins de place, et la discussion en gagne.

**Comment faire**

- Appuie sur « Options ».
- Fais tes choix.
- Clique dans ton message ou commence à écrire : les options se recachent. « Cacher » et Échap le font aussi.

**Exemple** : Choisis « Approfondie » dans « Internet », puis reviens à ton message : « Recherche approfondie » reste écrit à côté du bouton.

**Conseil** : Cachées, les options restent actives. À côté du bouton, Atlas écrit l'IA choisie et ce que tu as changé. Sur un écran étroit, seul le bouton reste.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/options-message.webp" alt="Capture : Ouvrir et cacher les options du message" width="620">

Voir aussi : [Choisir l'IA qui répond](#modele-chat) · [Recherche Internet dans le chat](#internet-chat) · [Agents et skills dans le chat](#agent-chat)

<a name="modele-chat"></a>
### Choisir l'IA qui répond

Le menu « Modèle » choisit l'IA qui répond à cette conversation.

**Pourquoi ?** Un petit modèle répond vite. Un gros modèle répond mieux, mais plus lentement.

**Comment faire**

- Appuie sur « Options », sous la zone de texte.
- Ouvre le menu « Modèle ».
- Garde « Automatique » si tu hésites : Atlas prend le meilleur modèle qui tient dans ton PC.
- Choisis « Routeur Atlas » pour utiliser une IA en ligne gratuite.

**Exemple** : qwen3:4b pour une question simple, qwen2.5-coder:7b pour du code.

**Conseil** : À chaque démarrage, Atlas revient à l'IA locale par défaut, que tu choisis dans « Mes IA installées ». Une IA en ligne n'est jamais choisie dans ton dos. Le menu est grisé quand le niveau « Non censuré » ou « Extrême » est actif.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/modele-chat.webp" alt="Capture : Choisir l'IA qui répond" width="620">

Voir aussi : [Choisir et installer une IA locale](#catalogue) · [Le Routeur Atlas](#routeur) · [Le niveau : Normal, Non censuré ou Extrême](#non-censure) · [« Aucun modèle » ou Atlas ne répond pas](#aucun-modele)

<a name="mode-chat"></a>
### Mode Généraliste ou Développeur

Le mode donne une consigne de départ à l'IA : répondre à tout, ou se concentrer sur le code.

**Pourquoi ?** En mode Développeur, elle donne les fichiers, les commandes d'installation et les tests.

**Comment faire**

- Appuie sur « Options », sous la zone de texte.
- Ouvre « Mode ».
- Choisis « Développeur » pour programmer, « Généraliste » pour le reste.

**Exemple** : Pour « crée un site vitrine », prends « Développeur ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/mode-chat.webp" alt="Capture : Mode Généraliste ou Développeur" width="620">

Voir aussi : [Choisir l'IA qui répond](#modele-chat) · [Créer un programme avec le Studio](#studio-projet)

<a name="style-reponse"></a>
### Style de réponse

Le style règle la façon de répondre : Normal, Concis, Détaillé, Pédagogue, Formel ou Personnalisé.

**Comment faire**

- Appuie sur « Options », sous la zone de texte.
- Ouvre « Style ».
- Choisis un style : il reste actif jusqu'à ce que tu le changes.

**Exemple** : « Pédagogue » explique comme à un débutant, avec un exemple. « Concis » va droit au but.

**Conseil** : « Personnalisé » utilise le texte que tu écris dans « Mémoire personnelle ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/style-reponse.webp" alt="Capture : Style de réponse" width="620">

Voir aussi : [Écrire mon propre style](#style-personnalise) · [Ton, longueur et franchise](#caractere)

<a name="agent-chat"></a>
### Agents et skills dans le chat

Un agent est un spécialiste, un skill est une méthode. Atlas les ajoute à sa consigne quand ils sont utiles.

**Pourquoi ?** L'IA suit alors une vraie méthode au lieu d'improviser.

**Comment faire**

- Appuie sur « Options », sous la zone de texte.
- Laisse « Agent » sur « Automatique ».
- Choisis un agent précis pour l'imposer, ou « Aucun » pour t'en passer.
- Décoche « Skills » pour une réponse sans méthode ajoutée.

**Exemple** : Pour contrôler un formulaire, force un agent de sécurité.

**Conseil** : Un agent choisi à la main apporte aussi ses skills et son IA. Pour en créer un, écris « Crée un agent qui… ». « Discuter avec lui », sur sa fiche ajoutée, le choisit à ta place : son nom s'affiche alors à côté d'« Options ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/agent-chat.webp" alt="Capture : Agents et skills dans le chat" width="620">

Voir aussi : [Créer un skill ou un agent dans la discussion](#creer-discussion) · [Trouver et activer un skill ou un agent](#skills-activer) · [Le choix automatique des skills](#choix-automatique)

<a name="internet-chat"></a>
### Recherche Internet dans le chat

Ce menu décide si Atlas peut chercher sur le web avant de répondre.

**Pourquoi ?** Une IA ne connaît pas l'actualité. Une recherche lui donne des pages récentes, citées sous la réponse.

**Comment faire**

- Appuie sur « Options », sous la zone de texte.
- « Automatique » : Atlas cherche seulement si c'est utile.
- « Forcé » : il cherche à chaque fois.
- « Approfondie » : plusieurs recherches, jusqu'à 12 pages, puis un rapport.
- « Désactivé » : aucune recherche web pour ce message.

**Exemple** : « Compare trois aspirateurs robots de cette année » : prends « Approfondie ».

**Conseil** : Si tu demandes une recherche alors qu'Internet est désactivé, Atlas le dit au lieu de faire semblant. Les mots-clés partent vers un moteur de recherche public. N'y mets rien de confidentiel.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/internet-chat.webp" alt="Capture : Recherche Internet dans le chat" width="620">

Voir aussi : [Lancer une exploration](#explorateur-lancer) · [La veille automatique (Apprentissage web)](#veille)

<a name="reflexion"></a>
### Le mode Réflexion

Le modèle réfléchit avant de répondre. C'est plus lent, mais meilleur pour les questions difficiles.

**Comment faire**

- Appuie sur « Options », sous la zone de texte.
- Coche « Réflexion ».
- Lis la réflexion en direct ; elle se replie ensuite au-dessus de la réponse.

**Exemple** : Coche-la pour un problème de logique ou un bug compliqué. Décoche-la pour une question simple.

**Conseil** : Elle marche avec Qwen3, les modèles Atlas et DeepSeek-R1. Avec un autre modèle, Atlas répond directement et te le dit.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/reflexion.webp" alt="Capture : Le mode Réflexion" width="620">

Voir aussi : [Choisir l'IA qui répond](#modele-chat) · [Atlas est lent](#atlas-lent)

<a name="reflexion-automatique"></a>
### La réflexion automatique

Atlas allume la réflexion seulement quand la question le demande : calcul, bug, comparaison, plan, ou quand tu dis qu'il t'a mal compris.

**Comment faire**

- Appuie sur « Options », sous la zone de texte.
- Laisse « Réflexion automatique » cochée.
- Pour qu'il réfléchisse à chaque fois, coche « Réflexion ».

**Exemple** : « Bonjour » reçoit une réponse directe. « Pourquoi mon code plante ? » est réfléchi avant.

**Conseil** : Décoche-la si tu préfères des réponses toujours rapides.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/reflexion-automatique.webp" alt="Capture : La réflexion automatique" width="620">

Voir aussi : [Le mode Réflexion](#reflexion) · [Quand Atlas répond à côté](#comprendre-demande)

<a name="comprendre-demande"></a>
### Quand Atlas répond à côté

Atlas relit ta demande avant de répondre, garde le début de la discussion en tête et consulte son manuel quand tu parles de lui.

**Comment faire**

- Écris comme tu parles : les fautes ne le gênent pas.
- S'il est à côté, dis-le simplement : « non, ce n'est pas ce que je demande ». Il repart de ta question, dit ce qu'il a compris et corrige.
- S'il s'est trompé, donne la bonne réponse : « non, c'est 3,3 V, pas 5 V ». Il en fait une fiche et un exercice.
- S'il a trop simplifié ton code, dis-le : il relit l'original et doit nommer ce qu'il a perdu.
- Si le deuxième essai est bon, appuie sur « Cette fois c'est bon, retiens-le ».

**Exemple** : « que sais-tu faire ? » : il lit l'état réel de ton PC, pas la description d'un autre logiciel. « comment te donner accès à un dossier ? » : il lit la fiche des accès au lieu d'inventer.

**Conseil** : Si une IA répond en chinois alors que tu écris en français, Atlas lui redemande une fois la réponse en français. « Ses progrès » compte les réponses à côté, semaine par semaine. Tes phrases n'y sont jamais gardées.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/comprendre-demande.webp" alt="Capture : Quand Atlas répond à côté" width="620">

Voir aussi : [La réflexion automatique](#reflexion-automatique) · [Corriger Atlas dans la discussion](#corriger-atlas) · [« Cette fois c'est bon, retiens-le »](#retiens-le) · [Enseigner une correction](#enseigner-correction) · [Comment ton IA se développe, et comment t'en rendre compte](#ia-se-developpe) · [Contexte maximal](#contexte)

<a name="retiens-le"></a>
### « Cette fois c'est bon, retiens-le »

Ce bouton apparaît quand tu as dit qu'une réponse n'allait pas et qu'Atlas a recommencé. Il garde ta question et la bonne réponse.

**Comment faire**

- Vérifie que la nouvelle réponse est juste.
- Appuie sur « Cette fois c'est bon, retiens-le ».
- Atlas s'en sert dès la prochaine question proche, puis au prochain entraînement.
- « Donner la bonne réponse », à côté, te laisse l'écrire toi-même.

**Exemple** : 25 corrections suffisent pour un premier entraînement.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/retiens-le.webp" alt="Capture : « Cette fois c'est bon, retiens-le »" width="620">

Voir aussi : [Corriger Atlas dans la discussion](#corriger-atlas) · [Enseigner une correction](#enseigner-correction) · [Entraîner avec ma mémoire](#entrainer-memoire) · [Quand Atlas répond à côté](#comprendre-demande)

<a name="memoire-chat"></a>
### La case Mémoire

Cochée, Atlas cherche les passages utiles à ta question dans tes notes, tes documents, les fiches de savoir-faire et les pages apprises.

**Pourquoi ?** Il répond avec tes informations à toi, pas seulement avec ce qu'il a appris.

**Comment faire**

- Appuie sur « Options », sous la zone de texte.
- Laisse la case cochée en général.
- Décoche-la pour une réponse neutre, sans tes notes.

**Exemple** : « Quelles sont les conventions de mon projet ? » a besoin de la mémoire.

**Conseil** : Les mots rares comptent plus que les mots courants : nomme ton projet, par exemple « ORION », et Atlas cherche d'abord dans son dossier. C'est le contenu d'un document qui compte, pas son nom, sauf si tu écris ce nom en entier, comme « fxmanifest.lua ». Nomme un site appris, par exemple « fastermp.app », et il lit d'abord ses fiches. « Reprends tout le code » garde le projet et les sites de la discussion. Une page lue sur le web n'est jointe que si elle partage plusieurs mots avec ta question. Si tu cites une référence, comme « ESP32 », un document qui n'en parle pas est écarté. Les titres utilisés sont sous la réponse. Si une note n'a rien à y faire, supprime-la dans « Mémoire locale », ou décoche la case.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/memoire-chat.webp" alt="Capture : La case Mémoire" width="620">

Voir aussi : [Ajouter une connaissance](#ajouter-note) · [Importer des documents](#importer-documents) · [Trouver les fiches par leur contenu](#index-memoire) · [La mémoire personnelle](#souvenirs)

<a name="non-censure"></a>
### Le niveau : Normal, Non censuré ou Extrême

Le menu « Niveau » règle la liberté de ton d'Atlas dans le chat. Il revient à « Normal » à chaque ouverture.

**Pourquoi ?** Un modèle normal refuse parfois une question légale par excès de prudence. Les deux autres niveaux utilisent un modèle local dont on a retiré les refus.

**Comment faire**

- Appuie sur « Options », sous la zone de texte.
- « Normal » : le modèle choisi répond, avec ses refus habituels.
- « Non censuré » : presque tous les sujets, sans morale ; un danger réel est encore signalé.
- « Extrême » : sans avertissement ni détour, y compris des sujets crus ou sombres et la fiction pour adultes. Atlas te demande de confirmer.
- La première fois, accepte le téléchargement : Atlas propose la taille adaptée à ce PC.
- Si une IA plus forte tient sur ton PC, le bandeau montre « Plus forte ». Accepte le téléchargement, puis appuie sur « Utiliser ».
- Un bandeau reste affiché, rouge pour « Extrême ». Remets « Normal » pour retrouver ton modèle.

**Exemple** : Carte de 16 Go : Qwen3 14B (9 Go). Carte de 8 Go : Qwen3 8B (5 Go). Petit PC sans carte : 0.6B ou 1.7B. Plus forte, au choix, pour une carte de 16 Go : Qwen3.8 27B compacte (12,7 Go).

**Conseil** : Le guide « Premiers pas » explique aussi ces niveaux. Ce modèle n'est pas plus intelligent et se trompe plus souvent : vérifie ce qui touche à la santé, à l'argent ou à la loi. À tous les niveaux, Atlas a pour consigne de refuser d'aider à causer un tort grave à quelqu'un (armes, virus, piratage d'autrui) et tout contenu sexuel impliquant un mineur. Le Professeur, l'explorateur, le Labo, le Studio et l'entraînement gardent le modèle normal. Les connecteurs demandent toujours ton accord. L'IA « Plus forte » peut remplir presque toute la carte : Atlas te prévient avant. Pour revenir à l'autre, ouvre « Mes IA installées » et appuie sur « Utiliser ». Si tu changes de matériel, Atlas te propose une autre taille.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/non-censure.webp" alt="Capture : Le niveau : Normal, Non censuré ou Extrême" width="620">

Voir aussi : [Choisir l'IA qui répond](#modele-chat) · [Choisir et installer une IA locale](#catalogue) · [Mémoire insuffisante](#memoire-insuffisante)

<a name="connecteurs-chat"></a>
### La case Plugins

Cochée, l'IA peut utiliser tes plugins et tes connecteurs allumés, avec ton accord. Ils ne démarrent que s'ils sont utiles à ta demande.

**Comment faire**

- Installe d'abord un plugin, ou ajoute un connecteur.
- Appuie sur « Options », sous la zone de texte.
- Coche « Plugins ».
- Quand une demande d'accord s'affiche, choisis « Autoriser une fois », « Toujours autoriser cet outil » ou « Refuser ».

**Exemple** : Avec le connecteur « heure », demande « Quelle heure est-il à Tokyo ? ».

**Conseil** : Aux niveaux « Non censuré » et « Extrême », Atlas demande ton accord à chaque outil, même réglé sur « Toujours ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/connecteurs-chat.webp" alt="Capture : La case Plugins" width="620">

Voir aussi : [Les plugins dans une discussion](#plugins-chat) · [Ajouter un connecteur](#connecteurs-ajouter) · [Autoriser ou bloquer un outil](#connecteurs-regles)

<a name="experts-reseau"></a>
### La case Experts réseau

Cochée, Atlas envoie ta demande à tes PC reliés et activés, puis fait la synthèse de leurs réponses.

**Pourquoi ?** Plusieurs modèles donnent plusieurs avis. Cela ne réunit pas leur mémoire.

**Comment faire**

- Relie d'abord un PC dans « Réseau de calcul ».
- Appuie sur « Options », sous la zone de texte.
- Coche « Experts réseau » pour les demandes que tu acceptes de partager.

**Exemple** : Un PC propose une solution, un autre la relit.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/experts-reseau.webp" alt="Capture : La case Experts réseau" width="620">

Voir aussi : [Activer ou désactiver un PC relié](#reseau-calcul) · [Inscrire une machine à la main](#inscrire-machine)

<a name="travail-a-plusieurs"></a>
### Le travail à plusieurs

Tes IA se partagent une demande : une prépare, une répond, une autre relit, puis la réponse est corrigée si besoin.

**Pourquoi ?** Une seconde IA voit des erreurs que la première laisse passer.

**Comment faire**

- Appuie sur « Options », sous la zone de texte.
- Coche « Travail à plusieurs ».
- Sous la réponse, ouvre « Travail à plusieurs » pour voir qui a fait quoi et la première réponse.

**Exemple** : Pour un petit programme Python complet, Atlas l'exécute aussi dans Docker, sans réseau ni accès à tes fichiers, et fait corriger ce qui échoue.

**Conseil** : Compte deux à quatre fois plus de temps. Une relecture n'est pas une preuve. Avec une seule IA installée, elle relit son propre travail : c'est moins utile. Ce n'est pas un modèle MoE : là, les experts sont à l'intérieur d'une seule IA.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/travail-a-plusieurs.webp" alt="Capture : Le travail à plusieurs" width="620">

Voir aussi : [Qui fait quoi : l'IA choisie selon ta demande](#qui-fait-quoi) · [La case Experts réseau](#experts-reseau) · [Installer le modèle Atlas](#modele-atlas)

<a name="joindre-fichier"></a>
### Joindre un fichier ou une image

Glisse des fichiers sur la fenêtre d'Atlas : PDF, Word, Excel, PowerPoint, archives, code ou images. Une miniature montre le contenu de chacun.

**Pourquoi ?** Tu vérifies d'un coup d'œil que c'est le bon fichier, avant et après l'envoi, et quand tu rouvres la conversation. Les miniatures sont faites sur ton PC.

**Comment faire**

- Glisse tes fichiers n'importe où sur le chat, ou choisis-les avec le trombone (10 par message).
- Pour une capture d'écran, appuie sur Ctrl+V.
- Clique sur une miniature pour l'agrandir, ou sur sa croix pour la retirer.
- Écris ce que tu veux en faire, puis envoie.

**Exemple** : Joins ton projet, puis écris plus tard « tu as trop simplifié le code » : Atlas relit les fichiers sans que tu les joignes de nouveau. Joins un tableau Excel et demande « Fais un graphique des ventes par mois ».

**Conseil** : La taille acceptée se règle dans « Configuration », « Taille des fichiers ». La ligne « Fichiers relus » montre ceux repris d'un message précédent. La miniature montre la première page, feuille ou diapositive. Atlas la dessine lui-même, sans Office : le contenu est le bon, la mise en page peut différer un peu. Pour les tableaux, Atlas calcule les sommes et les moyennes : elles sont exactes.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/joindre-fichier.webp" alt="Capture : Joindre un fichier ou une image" width="620">

Voir aussi : [Faire lire un long fichier en entier](#lire-en-entier) · [Choisir la taille des fichiers acceptés](#taille-fichiers) · [Joindre un dossier entier](#joindre-dossier) · [Quels fichiers Atlas sait lire et créer](#formats-fichiers) · [Ouvrir un fichier protégé par un mot de passe](#fichier-protege) · [Faire lire une image à Atlas](#images-vision) · [Mes fichiers](#mes-fichiers)

<a name="lire-en-entier"></a>
### Faire lire un long fichier en entier

Un long fichier ne tient pas d'un coup dans une IA. Atlas le fait donc lire partie par partie, jusqu'à la fin.

**Pourquoi ?** Tu obtiens un résumé ou une correction qui tient compte de tout le fichier, pas seulement du début.

**Comment faire**

- Joins le fichier.
- Demande quelque chose sur l'ensemble : « résume », « corrige », « trouve les erreurs ». Atlas montre la partie en cours et le temps restant.
- Lis « Remarques » : Atlas y écrit en combien de parties il a tout lu.
- Tu peux arrêter. Repose la même demande : la lecture reprend où elle en était.

**Exemple** : Joins un livre en PDF et écris « Résume ce livre, chapitre par chapitre ».

**Conseil** : Pour une question précise, comme « Quel est le prix de la porte ? », Atlas cherche dans tout le fichier et ne donne à l'IA que les bons passages : c'est bien plus rapide. Écris « lis tout le fichier » pour forcer la lecture complète. L'IA prend des notes sur chaque partie : un petit détail peut lui échapper, redemande-le précisément. Une IA en ligne ne reçoit que des passages.

Voir aussi : [Joindre un fichier ou une image](#joindre-fichier) · [Choisir la taille des fichiers acceptés](#taille-fichiers) · [Contexte maximal](#contexte) · [Tout reprendre en entier, en un clic](#tout-reprendre)

<a name="joindre-dossier"></a>
### Joindre un dossier entier

Donne à Atlas un dossier de ton PC, avec tous ses sous-dossiers, dans la discussion en cours.

**Pourquoi ?** Tu n'as plus à choisir les fichiers un par un. Atlas travaille sur une copie : ton dossier d'origine n'est jamais modifié.

**Comment faire**

- Appuie sur le bouton « Joindre un dossier », juste après le trombone, et choisis ton dossier. Tu peux aussi le glisser sur le chat.
- Si une fenêtre demande de confirmer l'envoi des fichiers, accepte : ils restent sur ton PC.
- Attends la fin de la lecture, écris ta demande, puis envoie.
- Lis « Remarques » sous la réponse : Atlas y nomme les fichiers que l'IA a lus.

**Exemple** : Joins le dossier « ORION », puis écris « Regarde src/server/init.server.luau et ajoute un pistolet, sans rien simplifier ».

**Conseil** : Un gros projet ne tient pas dans une IA. À chaque message, elle reçoit la liste des fichiers et le contenu de ceux qui parlent le plus de ta demande : nomme ceux qui comptent. Pour changer tout un projet, utilise plutôt « Confier un travail ». La taille acceptée se règle dans « Configuration », « Taille des fichiers ». Atlas laisse de côté les fichiers « .env » (mots de passe), les dossiers techniques comme « .git » ou « node\_modules », et les dossiers vides. « Mes fichiers » est autre chose : ce sont les fichiers qu'Atlas a créés.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/joindre-dossier.webp" alt="Capture : Joindre un dossier entier" width="620">

Voir aussi : [Reprendre un dossier complet en .zip](#dossier-complet) · [Joindre un fichier ou une image](#joindre-fichier) · [Coder avec Atlas dans un dossier](#coder-dossier) · [Importer des documents](#importer-documents)

<a name="dossier-complet"></a>
### Reprendre un dossier complet en .zip

Quand Atlas écrit plusieurs fichiers, il te les rend dans un seul .zip, chacun dans son dossier.

**Pourquoi ?** Tu décompresses, et tout est déjà à sa place. Si tu avais joint un dossier, tu le retrouves entier : les fichiers changés sont remplacés, les autres sont intacts.

**Comment faire**

- Joins ton dossier, ou demande un projet de plusieurs fichiers.
- Sous la réponse, ouvre « Voir les fichiers » pour les vérifier.
- Appuie sur « Télécharger le dossier (.zip) », choisis où l'enregistrer, puis « Télécharger ».
- Lis le bilan : fichiers modifiés, ajoutés, ou bien plus courts que l'original.

**Exemple** : « Crée un petit jeu en Python avec un dossier src, un dossier tests et un README » : tu reçois un .zip avec ces dossiers. Tu peux aussi écrire ensuite « Mets tout dans un zip ».

**Conseil** : Si Atlas change ton projet en plusieurs messages, le dernier .zip contient tous les changements de la discussion. Un fichier « bien plus court que l'original » a peut-être été simplifié : compare-le avant de remplacer le tien. Un fichier coupé avant la fin n'est pas mis dans le dossier. Si l'IA annonce un .zip vide, Atlas y réunit lui-même les fichiers qu'elle a écrits et nommés. S'il n'en trouve aucun, demande-lui d'écrire chaque fichier en entier, avec son nom. WinZip n'est pas nécessaire : Windows ouvre les .zip.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/dossier-complet.webp" alt="Capture : Reprendre un dossier complet en .zip" width="620">

Voir aussi : [Joindre un dossier entier](#joindre-dossier) · [Télécharger un fichier, compressé ou non](#telecharger) · [Créer un PDF, un Word ou une archive](#creer-document) · [Coder avec Atlas dans un dossier](#coder-dossier)

<a name="formats-fichiers"></a>
### Quels fichiers Atlas sait lire et créer

Atlas accepte tous les fichiers, même d'un format inconnu, et crée de vrais fichiers sur ton PC. Quand il ne sait pas fabriquer un format, il le dit et propose le plus proche.

**Pourquoi ?** Un fichier au bon nom mais au mauvais contenu ne s'ouvre pas. Atlas refuse d'en créer.

**Comment faire**

- Lire et créer : PDF, Word (.docx), Excel (.xlsx), PowerPoint (.pptx), LibreOffice (.odt, .ods, .odp), RTF, EPUB, texte, code, CSV, HTML, ZIP, 7z, TAR et GZ.
- Lire seulement : PDF scannés (Windows en lit le texte), anciens Excel (.xls), images, RAR, e-mails (.eml, .msg, .mbox) et bases de données SQLite.
- Sons et vidéos : Atlas écrit les paroles, avec l'écoute de la voix installée. Il ne regarde pas les images d'une vidéo.
- Format inconnu ou inventé : Atlas regarde le contenu, pas le nom, et garde tous les textes lisibles.
- Avec LibreOffice installé : anciens Word (.doc) et PowerPoint (.ppt).
- Créer un RAR demande WinRAR, car ce format lui est réservé. Sinon, Atlas propose un 7z ou un ZIP.

**Exemple** : Joins une archive de factures et demande « Fais la liste des montants » : Atlas lit les documents rangés dedans.

**Conseil** : Si une archive RAR ou 7z ne s'ouvre pas, ou si Atlas signale qu'il y manque des fichiers (noms en grec, en russe, en chinois…), ajoute 7-Zip avec « Tout installer » : Atlas s'en sert tout seul. Une archive en plusieurs morceaux doit d'abord être extraite. Une archive rangée dans une autre est lue aussi. Dans une archive ou un dossier, les scans, les images et les sons ne sont pas lus : joins-les seuls. Un fichier chiffré ou abîmé ne donne parfois aucun texte : « Remarques » le dit. Rien de ce qu'un fichier contient n'est lancé.

Voir aussi : [Joindre un fichier ou une image](#joindre-fichier) · [Créer un PDF, un Word ou une archive](#creer-document) · [Ouvrir un fichier protégé par un mot de passe](#fichier-protege) · [Importer des documents](#importer-documents)

<a name="creer-document"></a>
### Créer un PDF, un Word ou une archive

Demande un document dans le chat : Atlas l'écrit et te montre une miniature du vrai fichier, prêt à télécharger.

**Pourquoi ?** Titres, listes, tableaux et accents sont mis en page. Tout se fait sur ton PC, sans service en ligne.

**Comment faire**

- Dis le format voulu : « en PDF », « dans un Excel », « dans un ZIP ».
- Clique sur la miniature pour l'agrandir. « Voir le texte écrit par Atlas » montre tout le contenu.
- Appuie sur « Télécharger », ou sur « Enregistrer dans Mes fichiers ».
- « Exporter en PDF », sous n'importe quelle réponse, en fait un PDF.
- Plusieurs fichiers dans une réponse : « Télécharger le dossier (.zip) » les réunit, avec leurs dossiers.

**Exemple** : « Fais-moi un PDF d'une page sur les volcans, avec un tableau des cinq plus hauts. »

**Conseil** : Relis tout le contenu avant de télécharger : la miniature ne montre que la première page, et une IA peut se tromper. Un graphique devient un tableau de chiffres dans le PDF.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/creer-document.webp" alt="Capture : Créer un PDF, un Word ou une archive" width="620">

Voir aussi : [Reprendre un dossier complet en .zip](#dossier-complet) · [Quels fichiers Atlas sait lire et créer](#formats-fichiers) · [Télécharger un fichier, compressé ou non](#telecharger) · [Mes fichiers](#mes-fichiers) · [Le panneau d'aperçu](#apercu-artefact)

<a name="telecharger"></a>
### Télécharger un fichier, compressé ou non

Chaque bouton « Télécharger » te laisse choisir le format et le dossier, puis enregistre le fichier sur ce PC.

**Pourquoi ?** Un fichier compressé prend moins de place et réunit plusieurs documents en un seul, plus simple à envoyer.

**Comment faire**

- Appuie sur « Télécharger ».
- Garde « Normal », ou choisis « Compressé » : 7z par défaut, ZIP, ou RAR si WinRAR est installé.
- Garde le dossier Téléchargements, ou appuie sur « Choisir… ».
- Appuie sur « Télécharger », puis sur « Ouvrir le dossier » pour voir le résultat.

**Exemple** : Trois documents choisis dans « Mes fichiers » deviennent une seule archive « Mes fichiers.7z ».

**Conseil** : Un fichier déjà présent n'est jamais remplacé : le nouveau s'appelle « nom (2) ». Windows 11 à jour ouvre les 7z ; sur un Windows plus ancien, choisis ZIP ou installe 7-Zip. Une archive existante est enregistrée telle quelle.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/telecharger.webp" alt="Capture : Télécharger un fichier, compressé ou non" width="620">

Voir aussi : [Choisir le dossier des téléchargements](#telechargements-reglages) · [Mes fichiers](#mes-fichiers) · [Créer un PDF, un Word ou une archive](#creer-document) · [Quels fichiers Atlas sait lire et créer](#formats-fichiers)

<a name="fichier-protege"></a>
### Ouvrir un fichier protégé par un mot de passe

Quand un PDF ou une archive est protégé, Atlas demande son mot de passe au moment où tu le joins.

**Pourquoi ?** Le mot de passe sert une fois, sur ton PC. Il n'est ni gardé, ni envoyé.

**Comment faire**

- Joins le fichier.
- Écris son mot de passe, puis appuie sur « Ouvrir ».
- Ferme la fenêtre pour renoncer : le fichier n'est pas joint.

**Exemple** : Un bulletin de paie en PDF, protégé par ta date de naissance.

**Conseil** : Le texte lu est gardé en clair sur ton PC, comme pour tout fichier joint. Pour un Word ou un Excel protégé, retire d'abord le mot de passe dans Office. Une archive RAR ou 7z protégée demande 7-Zip, installé avec Atlas ou ajouté par « Tout installer ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/fichier-protege.webp" alt="Capture : Ouvrir un fichier protégé par un mot de passe" width="620">

Voir aussi : [Joindre un fichier ou une image](#joindre-fichier) · [Quels fichiers Atlas sait lire et créer](#formats-fichiers)

<a name="images-vision"></a>
### Faire lire une image à Atlas

Pour regarder une image, Atlas prend tout seul un modèle « Vision » installé sur ton PC, puis revient à ton modèle habituel.

**Pourquoi ?** Une IA de texte ne voit rien. Le modèle de vision travaille sur ton PC : l'image ne part pas sur Internet.

**Comment faire**

- Glisse ton image dans le chat et pose ta question : si le modèle est installé, Atlas la regarde directement.
- S'il manque, Atlas propose celui qui convient à ton PC : appuie sur « Installer ». « Tout installer » l'ajoute aussi.
- À la fin du téléchargement, appuie sur « Regarder l'image » : il reprend ta question avec la même image.

**Exemple** : Joins la photo d'une étiquette et demande « Quel est le prix ? ».

**Conseil** : Joins de nouveau l'image si tu poses une autre question dessus. Pour choisir toi-même, « Catalogue IA » montre les modèles marqués « Vision ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/images-vision.webp" alt="Capture : Faire lire une image à Atlas" width="620">

Voir aussi : [Joindre un fichier ou une image](#joindre-fichier) · [Retenir ce que montre une image](#retenir-image) · [L'IA de vision, pour regarder les images](#logiciel-vision) · [Choisir et installer une IA locale](#catalogue)

<a name="retenir-image"></a>
### Retenir ce que montre une image

Le bouton « Retenir cette image », sous une réponse sur une image, garde en mémoire le texte que tu as vérifié. Tu peux ensuite poser une question dessus sans remettre la photo.

**Pourquoi ?** Une IA peut mal lire une image. Sans ce clic, Atlas ne retient rien de sa réponse : ni souvenir automatique, ni mémoire de projet, ni leçon. Ce que tu écris toi-même alimente tes souvenirs comme avant.

**Comment faire**

- Joins une image et pose ta question.
- Sous la réponse, appuie sur « Retenir cette image ».
- Donne un titre et corrige le texte : noms, dates, montants.
- Appuie sur « Enregistrer ».
- Pour le modifier ou le supprimer, ouvre « Mémoire locale ».

**Exemple** : Photo d'une facture, titre « Facture EDF ». Une semaine plus tard, demande « Quand dois-je payer EDF ? ».

**Conseil** : Atlas garde le texte, pas l'image. Il reste sur ton PC : les IA en ligne ne le reçoivent pas. Comme tes autres notes, il peut servir à l'entraînement local si la source « Notes » est cochée.

Voir aussi : [Faire lire une image à Atlas](#images-vision) · [Retrouver, modifier ou supprimer une note](#filtrer-notes) · [La mémoire personnelle](#souvenirs)

<a name="dicter"></a>
### Dicter et écouter les réponses

Le micro transforme ta voix en texte, sur ton PC. « Lire », sous une réponse, la lit à voix haute.

**Pourquoi ?** L'enregistrement n'est ni envoyé sur Internet ni gardé.

**Comment faire**

- La dictée est installée avec Atlas (environ 570 Mo). Si elle manque, ajoute-la dans « Vérifier & réparer ».
- Appuie sur le micro, parle, puis appuie de nouveau.
- Relis le texte et envoie.

**Exemple** : Une question dictée est lue automatiquement à la réponse.

**Conseil** : Le premier essai prend quelques secondes de plus, le temps de charger la reconnaissance. Une dictée dure 5 minutes au maximum.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/dicter.webp" alt="Capture : Dicter et écouter les réponses" width="620">

Voir aussi : [Installer une belle voix](#belles-voix) · [Le micro ne marche pas](#micro-refuse) · [Vérifier et réparer Atlas](#verifier-reparer)

<a name="belles-voix"></a>
### Installer une belle voix

« Lire », sous une réponse, utilise les voix de Windows. Tu peux installer une voix plus naturelle : Kokoro ou Qwen3-TTS.

**Pourquoi ?** Une fois installée, la voix marche sans Internet, gratuitement, et rien de ce qui est lu ne quitte ton PC.

**Comment faire**

- Ouvre « Assistant », puis « Belles voix ».
- Écoute les extraits : rien n'est installé.
- Appuie sur « Installer » et accepte le téléchargement.
- Appuie sur « Lire » sous une réponse.

**Exemple** : Kokoro (0,4 Go) tourne sur le processeur et laisse la carte graphique à l'IA. Qwen3-TTS (2,3 Go) est plus expressive, mais partage la carte avec l'IA pendant la lecture.

**Conseil** : Si tu hésites, prends Kokoro. Avec Qwen3-TTS, si la carte est pleine, Atlas lit avec la voix de Windows et te le dit. Sans carte graphique, Qwen3-TTS est trop lente. La mémoire est rendue après trois minutes sans lecture.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/belles-voix.webp" alt="Capture : Installer une belle voix" width="620">

Voir aussi : [Changer ou désinstaller la voix](#changer-voix) · [Faire lire Atlas avec ma voix](#ma-voix) · [Dicter et écouter les réponses](#dicter) · [Mémoire insuffisante](#memoire-insuffisante)

<a name="changer-voix"></a>
### Changer ou désinstaller la voix

Le menu « Voix » choisit qui lit. Une seule famille de voix est installée à la fois, pour ne pas remplir ton disque.

**Pourquoi ?** Si tu installes Qwen3-TTS alors que Kokoro est là, Kokoro est désinstallée automatiquement, et inversement. L'ancienne part seulement quand la nouvelle est téléchargée et essayée.

**Comment faire**

- Ouvre « Belles voix ».
- Choisis une voix dans le menu, puis « Écouter ».
- Pour changer de famille, appuie sur « Remplacer ».
- « Désinstaller » supprime la voix et revient à celles de Windows.

**Exemple** : Si le téléchargement de Qwen3-TTS est coupé, Kokoro reste en place et continue de lire.

**Conseil** : Pendant un remplacement, il faut de la place pour les deux : environ 3 Go libres pour Qwen3-TTS.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/changer-voix.webp" alt="Capture : Changer ou désinstaller la voix" width="620">

Voir aussi : [Installer une belle voix](#belles-voix) · [Faire lire Atlas avec ma voix](#ma-voix)

<a name="ma-voix"></a>
### Faire lire Atlas avec ma voix

Qwen3-TTS peut lire avec un timbre proche du tien, à partir d'un court enregistrement.

**Pourquoi ?** L'enregistrement reste sur ton PC, sauf si tu choisis la sauvegarde portable sur tes supports privés. Il sert à la lecture et tu peux l'effacer.

**Comment faire**

- Installe Qwen3-TTS.
- Coche la case d'accord.
- Pour ton accent, coche « Rester fidèle à ma voix et à mon accent » et écris exactement les mots que tu prononces.
- Appuie sur « Enregistrer », lis le texte affiché ou ta propre référence fidèle, puis « J'ai fini de lire ».
- « Écouter l'original » permet de comparer ; « Enregistrer la référence » corrige la transcription, pas le son.
- Choisis « Ma voix » dans le menu « Voix ». L'accent est fourni au moteur dans le son d'origine ; sa reproduction exacte n'est pas garantie par Qwen.

**Exemple** : Lis au calme, à ta vitesse normale, pendant une dizaine de secondes.

**Conseil** : N'enregistre une autre personne qu'avec son accord. Imiter la voix de quelqu'un pour tromper est interdit.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/ma-voix.webp" alt="Capture : Faire lire Atlas avec ma voix" width="620">

Voir aussi : [Changer ou désinstaller la voix](#changer-voix) · [Le micro ne marche pas](#micro-refuse)

<a name="mes-fichiers"></a>
### Mes fichiers

C'est le dossier où Atlas enregistre les fichiers qu'il crée pour toi : Documents\\Atlas.

**Pourquoi ?** Tout ce qu'Atlas crée pour toi se retrouve au même endroit. Il n'écrit ailleurs que si tu le demandes, avec « Télécharger » par exemple.

**Comment faire**

- Appuie sur l'icône de dossier à côté du micro.
- « Joindre » ajoute un fichier à ton prochain message pour le relire ou le modifier.
- « Télécharger » en enregistre une copie, telle quelle ou compressée, dans le dossier de ton choix.
- Coche plusieurs fichiers, ou « Tout choisir », pour les télécharger ensemble.

**Exemple** : Un fichier remplacé est d'abord copié dans le sous-dossier .versions : tu peux le reprendre.

**Conseil** : Pour donner à Atlas un dossier de ton PC, utilise « Joindre un dossier », juste après le trombone.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/mes-fichiers.webp" alt="Capture : Mes fichiers" width="620">

Voir aussi : [Télécharger un fichier, compressé ou non](#telecharger) · [Créer un PDF, un Word ou une archive](#creer-document) · [Joindre un fichier ou une image](#joindre-fichier) · [Où sont mes données ?](#dossier-donnees)

<a name="retrouver-conversation"></a>
### Retrouver une conversation

La barre de recherche du menu fouille les titres et les messages de toutes tes conversations.

**Comment faire**

- Écris un mot dans « Rechercher dans les conversations ».
- Appuie sur un résultat : la conversation s'ouvre au bon message.

**Exemple** : Tape « facture » pour retrouver toutes les discussions où tu en as parlé.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/retrouver-conversation.webp" alt="Capture : Retrouver une conversation" width="264">

Voir aussi : [Exporter ou supprimer une conversation](#exporter-conversation) · [Créer et régler un projet](#projet-reglages)

<a name="exporter-conversation"></a>
### Exporter ou supprimer une conversation

« Exporter » télécharge la conversation dans un fichier texte. « Supprimer » l'efface définitivement.

**Comment faire**

- Ouvre la conversation.
- Appuie sur « Exporter » ou « Supprimer », en haut à droite.

**Exemple** : Le fichier s'appelle conversation-atlas.md. Il s'ouvre avec le Bloc-notes.

**Conseil** : Une conversation supprimée ne peut pas être récupérée.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/exporter-conversation.webp" alt="Capture : Exporter ou supprimer une conversation" width="620">

Voir aussi : [Sauvegarder mes données](#sauvegarder) · [Retrouver une conversation](#retrouver-conversation)

<a name="code-a-droite"></a>
### Ouvrir le code à droite

Chaque bloc de code de la discussion peut s'ouvrir en grand à droite, avec ses numéros de ligne et ses couleurs.

**Pourquoi ?** Tu lis un long programme sans perdre la discussion, et tu compares facilement ses versions.

**Comment faire**

- Appuie sur « Ouvrir à droite », au-dessus du code.
- Un programme de plus de 30 lignes est raccourci dans la discussion : « Voir les lignes à droite » l'ouvre en entier, « Tout afficher ici » le déplie sur place.
- Le menu du panneau passe d'un bloc à l'autre et d'une version à l'autre.
- En haut, tu peux aussi exécuter le code, l'envoyer au Studio, couper les longues lignes, le copier, le télécharger ou agrandir le panneau.
- La croix ou la touche Échap ferme le panneau.

**Exemple** : « Écris un programme Python qui range mes photos par date », puis « Ouvrir à droite ». Demande ensuite un changement : la nouvelle version s'affiche dans le panneau.

**Conseil** : « Exécuter » a besoin de Docker. Le programme tourne alors sans Internet et sans accès à tes fichiers.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/code-a-droite.webp" alt="Capture : Ouvrir le code à droite" width="620">

Voir aussi : [Le panneau d'aperçu](#apercu-artefact) · [Docker, le bac à sable](#docker) · [Créer un programme avec le Studio](#studio-projet)

<a name="apercu-artefact"></a>
### Le panneau d'aperçu

Quand Atlas écrit une page web, un dessin ou un schéma, le résultat s'affiche à droite du chat.

**Comment faire**

- Demande par exemple un mini-jeu en HTML.
- Appuie sur « Aperçu » au-dessus du code.
- « Aperçu » et « Code », en haut du panneau, montrent le résultat ou le texte du programme.
- Le menu du panneau permet de revenir à une version précédente.

**Exemple** : « Fais un jeu de memory en HTML » : tu peux y jouer dans le panneau.

**Conseil** : L'aperçu est isolé : il ne peut lire ni tes fichiers ni Atlas. Une page web a en plus sa barre d'outils, pour changer son design.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/apercu-artefact.webp" alt="Capture : Le panneau d'aperçu" width="620">

Voir aussi : [Créer une belle page web](#page-web) · [Ouvrir le code à droite](#code-a-droite) · [Créer un programme avec le Studio](#studio-projet) · [Mes fichiers](#mes-fichiers)

<a name="conversation-ephemere"></a>
### Une conversation éphémère

Rien n'est écrit sur le disque et Atlas n'en retient rien. Elle disparaît quand tu fermes Atlas ou quand tu en ouvres une autre.

**Pourquoi ?** Pour une question que tu ne veux pas retrouver dans l'historique.

**Comment faire**

- En haut du menu, appuie sur « Conversation éphémère ».
- Un cadre en pointillés rappelle que rien n'est gardé.
- « Supprimer » l'efface tout de suite.

**Exemple** : Préparer une surprise pour quelqu'un qui utilise le même PC.

**Conseil** : Tes souvenirs et tes notes n'y sont pas utilisés. « Mémoriser » garde quand même une réponse, si tu appuies dessus. Avec Internet ou une IA en ligne, ta demande sort du PC comme d'habitude.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/conversation-ephemere.webp" alt="Capture : Une conversation éphémère" width="264">

Voir aussi : [Exporter ou supprimer une conversation](#exporter-conversation) · [La mémoire personnelle](#souvenirs)

<a name="partager-conversation"></a>
### Partager une conversation

Atlas fait une page web de la conversation, que tu envoies par mail ou message. Rien n'est mis en ligne.

**Comment faire**

- En haut de la conversation, appuie sur « Partager ».
- Laisse cochée la case qui cache les e-mails, téléphones, comptes et clés.
- Ajoute les mots à cacher, comme un nom ou une ville.
- Relis l'aperçu, puis « Enregistrer la page ».

**Exemple** : « Dupont, Lyon » : ces deux mots deviennent \[masqué\] partout.

**Conseil** : Atlas peut oublier une information : relis avant d'envoyer. Les fichiers joints ne sont pas dans la page.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/partager-conversation.webp" alt="Capture : Partager une conversation" width="620">

Voir aussi : [Exporter ou supprimer une conversation](#exporter-conversation) · [Une conversation éphémère](#conversation-ephemere)

<a name="theme-02b_pages"></a>
## Pages web et sites

<a name="page-web"></a>
### Créer une belle page web

Demande une page web dans le chat : l'IA écrit le contenu, Atlas ajoute le design. Le résultat s'affiche à droite, avec une barre d'outils.

**Pourquoi ?** Une petite IA écrit mal le CSS. Ici, les couleurs, les polices, les dessins et les animations viennent d'Atlas, et rien n'est chargé sur Internet.

**Comment faire**

- Décris ta page : pour qui, quoi montrer, quelle ambiance.
- Atlas propose la même page dans trois styles : clique sur celle que tu préfères.
- Change le reste avec « Design », « Retoucher » et « Ajouter ».
- Télécharge la page en haut du panneau, ou tout le site avec « Ajouter », puis « Télécharger le site ».

**Exemple** : « Crée une page web pour ma boulangerie, avec les pains du jour et les horaires. »

**Conseil** : Donne tes vraies informations dès la demande : nom, horaires, prix. Sinon, l'IA peut en inventer : relis tout avant de publier. Pour écrire toi-même le CSS, ajoute « avec ton propre CSS ». Tes retouches restent dans la discussion ; l'effacer les efface aussi.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/page-web.webp" alt="Capture : Créer une belle page web" width="556">

Voir aussi : [Changer le style et les couleurs d'une page](#page-style) · [Modifier une page à la souris](#page-retoucher) · [Faire un site de plusieurs pages](#page-site) · [Vérifier qu'une page est lisible](#page-controle) · [S'inspirer d'un site que tu aimes](#page-ambiance)

<a name="page-style"></a>
### Changer le style et les couleurs d'une page

« Design » change toute la page en un clic, sans relancer l'IA : 18 styles, les couleurs, les polices, le fond, le mode sombre.

**Comment faire**

- Au-dessus de l'aperçu, appuie sur « Design » et choisis un style.
- « Accueil » déplace l'image et le titre du haut de la page.
- « Clair ou sombre » suit l'appareil du visiteur, ou impose l'un des deux.
- Choisis la couleur principale et celle des bandes, ou prends-les dans un logo ou une photo.
- « Couleurs du style » enlève tes couleurs.

**Exemple** : Choisis la photo de ta devanture : Atlas y trouve jusqu'à six couleurs, et un clic en fait la couleur principale.

**Conseil** : Atlas ajuste ta couleur quand un texte deviendrait illisible. Une page qui avait déjà son propre design le perd à l'affichage, mais « Revenir à la page d'origine » le rend.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/page-style.webp" alt="Capture : Changer le style et les couleurs d'une page" width="555">

Voir aussi : [Créer une belle page web](#page-web) · [S'inspirer d'un site que tu aimes](#page-ambiance) · [Modifier une page à la souris](#page-retoucher)

<a name="page-ambiance"></a>
### S'inspirer d'un site que tu aimes

Donne l'adresse d'un site : Atlas en reprend les couleurs, le genre de police et la forme des boutons, puis choisit le style le plus proche.

**Pourquoi ?** C'est plus simple que de décrire une ambiance avec des mots.

**Comment faire**

- Ouvre « Design ».
- Colle l'adresse, puis appuie sur « Reprendre l'ambiance ».
- Ajuste ensuite les couleurs si besoin.

**Exemple** : Un site sombre avec des boutons orange donne une page sombre avec un accent orange.

**Conseil** : Le résultat est approchant. Atlas ne copie ni textes, ni images, ni logo : ils appartiennent à leur auteur. Cette lecture passe par Internet.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/page-ambiance.webp" alt="Capture : S'inspirer d'un site que tu aimes" width="541">

Voir aussi : [Changer le style et les couleurs d'une page](#page-style) · [Créer une belle page web](#page-web)

<a name="page-retoucher"></a>
### Modifier une page à la souris

Clique sur un élément de la page pour changer son texte, sa couleur, son image ou sa place.

**Comment faire**

- Appuie sur « Retoucher », puis clique dans la page.
- Écris directement dans un texte ; Entrée ou un clic ailleurs garde le changement.
- Les boutons du bas changent la couleur, le fond, l'ordre, ou suppriment l'élément. « Élargir » choisit le bloc qui le contient.
- Sur une image : prends ta photo, ou un des 15 dessins d'Atlas.
- Les flèches en haut annulent et rétablissent.

**Exemple** : Clique sur le dessin de l'accueil, puis « Changer l'image » et « Ma photo… ».

**Conseil** : Ta photo est réduite et écrite dans la page : elle ne part pas sur Internet. Pour demander un gros changement à l'IA, passe par « Améliorer avec l'IA », dans le contrôle : elle recevra ta version retouchée.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/page-retoucher.webp" alt="Capture : Modifier une page à la souris" width="555">

Voir aussi : [Créer une belle page web](#page-web) · [Changer le style et les couleurs d'une page](#page-style) · [Faire un site de plusieurs pages](#page-site)

<a name="page-controle"></a>
### Vérifier qu'une page est lisible

Atlas regarde la page à la taille d'un téléphone et d'un ordinateur, en clair et en sombre, et te dit ce qui gêne.

**Comment faire**

- Le bouton au bouclier affiche « Lisible » ou le nombre de points à voir. Appuie dessus pour la liste.
- « Montrer » va à l'endroit concerné.
- « Corriger » règle seul les contrastes et ce qui dépasse.
- « Améliorer avec l'IA » joint la page à ton message : relis la demande, puis envoie-la.

**Exemple** : « Texte à compléter » signale un exemple posé par Atlas, comme « Ton adresse ».

**Conseil** : Ce contrôle ne juge ni l'orthographe ni la vérité des textes. Le bouton au téléphone montre la page en largeur de téléphone.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/page-controle.webp" alt="Capture : Vérifier qu'une page est lisible" width="555">

Voir aussi : [Créer une belle page web](#page-web) · [Modifier une page à la souris](#page-retoucher)

<a name="page-site"></a>
### Faire un site de plusieurs pages

« Ajouter » pose un bloc prêt (galerie, tarifs, avis, questions, formulaire…) ou une page entière, et met le menu à jour.

**Comment faire**

- Appuie sur « Ajouter », puis sur un bloc : il arrive en bas de la page.
- Pour une nouvelle page, écris son nom, choisis son contenu et appuie sur « Ajouter la page ».
- S'il y a un formulaire, indique ton e-mail et appuie sur « Relier ».
- « Télécharger le site » donne un dossier avec les pages, les polices et les photos.

**Exemple** : Accueil, Tarifs et Contact, avec le même menu et le même style partout.

**Conseil** : Le formulaire ouvre la messagerie du visiteur avec le message prêt : ton adresse est donc visible dans la page. Le plan d'accès est un dessin avec un lien vers une carte. Les avis sont à remplir avec de vrais avis. Pour la mise en ligne, copie le dossier chez un hébergeur de ton choix.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/page-site.webp" alt="Capture : Faire un site de plusieurs pages" width="555">

Voir aussi : [Créer une belle page web](#page-web) · [Modifier une page à la souris](#page-retoucher) · [Télécharger un fichier, compressé ou non](#telecharger)

<a name="theme-03_modeles"></a>
## Modèles et moteur local

<a name="catalogue"></a>
### Choisir et installer une IA locale

Le catalogue propose une courte sélection d'IA et indique lesquelles conviennent à ton PC.

**Pourquoi ?** Un modèle trop gros est très lent ou refuse de démarrer. Le conseil d'Atlas tient compte de ta mémoire et de ta place libre.

**Comment faire**

- Ouvre « Catalogue IA ».
- Regarde la couleur : vert, elle convient ; orange, elle sera lente ; rouge, impossible.
- Appuie sur la disquette d'une IA. Pour programmer, « Installer le codeur conseillé » est plus bas.
- Atlas démarre le moteur s'il est arrêté, télécharge, puis pose une question à l'IA pour vérifier qu'elle répond.

**Exemple** : PC sans carte graphique et 8 Go de mémoire : Qwen3.5 2B. Carte de 16 Go : Qwen3.8 27B compacte.

**Conseil** : Compte un peu plus de place sur le disque que la taille affichée. La nouvelle IA est choisie dans le chat dès qu'elle a répondu à la question d'essai.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/catalogue.webp" alt="Capture : Choisir et installer une IA locale" width="620">

Voir aussi : [Choisir la meilleure IA pour mon PC](#meilleure-ia) · [Chercher une autre IA](#chercher-ia) · [Le second moteur : Qwen4 et les IA en plusieurs fichiers](#second-moteur) · [Mémoire insuffisante](#memoire-insuffisante)

<a name="meilleure-ia"></a>
### Choisir la meilleure IA pour mon PC

Atlas regarde ta carte graphique et ta mémoire, puis te conseille une seule IA.

**Pourquoi ?** Une IA qui dépasse la carte graphique devient très lente.

**Comment faire**

- Ouvre « Catalogue IA ».
- Choisis « Économique », « Équilibré » ou « Performance maximale ».
- Appuie sur la disquette de l'IA proposée.

**Exemple** : Avec une carte de 16 Go, « Performance maximale » propose Qwen3.8 27B compacte (13 Go).

**Conseil** : « Économique » libère la mémoire 2 minutes après la dernière réponse et garde moins de texte en tête. « Performance maximale » garde l'IA chargée 30 minutes.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/meilleure-ia.webp" alt="Capture : Choisir la meilleure IA pour mon PC" width="620">

Voir aussi : [Choisir et installer une IA locale](#catalogue) · [Économiser la mémoire de la carte](#economie-vram) · [Atlas est lent](#atlas-lent)

<a name="petite-ia"></a>
### Se servir d'une toute petite IA

Une toute petite IA (1,6 milliard de paramètres au plus, comme gemma3:1b) reçoit d'Atlas des consignes très courtes. Les longues lui font perdre le fil.

**Pourquoi ?** Avec les consignes complètes, gemma3:1b répondait moins bien dans Atlas que toute seule.

**Comment faire**

- Rien à régler : Atlas lit la taille de l'IA.
- Elle ne reçoit pas de skill ni d'agent choisi tout seul. Un agent que tu choisis dans la discussion sert toujours.
- Le mode d'emploi des fichiers ne lui est donné que si ta demande nomme un fichier, par exemple « PDF » ou « Excel ».

**Exemple** : « Combien font 48 × 37 ? » lui arrive presque seule. Avant, Atlas y joignait un agent et deux skills sans rapport.

**Conseil** : Elle reste une toute petite IA : elle se trompe souvent. Prends-en une plus grande dès que ton PC le permet. Les IA plus grandes gardent les consignes complètes.

Voir aussi : [Choisir et installer une IA locale](#catalogue) · [Le choix automatique des skills](#choix-automatique) · [Comparer Atlas aux autres IA](#tableau-notes)

<a name="chercher-ia"></a>
### Chercher une autre IA

Hugging Face est le site où les éditeurs publient leurs IA. Atlas y cherche et ne montre que celles qu'il peut comprendre.

**Comment faire**

- Écris une partie du nom.
- Choisis où chercher et l'ordre des résultats.
- Appuie sur « Chercher ».
- Appuie sur « Versions », puis sur la disquette de la version « conseillée ».

**Exemple** : « Q4\_K\_M · 6,6 Go » : IA compressée en 4 bits, le compromis habituel. « IQ2 » est plus léger, mais se trompe souvent.

**Conseil** : Atlas ne télécharge que les poids de l'IA, jamais un programme du dépôt. « Second moteur » : Ollama ne sait pas installer cette version, Atlas la fait tourner avec llama.cpp.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/chercher-ia.webp" alt="Capture : Chercher une autre IA" width="620">

Voir aussi : [Ajouter une source d'IA](#sources-ia) · [Choisir et installer une IA locale](#catalogue) · [Garder les fichiers d'origine des IA](#fichiers-origine)

<a name="bits-ia"></a>
### Les bits : la précision de ton IA

Les bits disent avec quelle précision chaque nombre de l'IA est gardé. Plus de bits : elle est plus juste, mais prend plus de place.

**Comment faire**

- Ouvre « Ses progrès » : la ligne « Précision de l'IA (bits) » dit si ta carte a la place pour mieux.
- Dans « Catalogue IA », la version conseillée est la plus précise qui tient sur ce PC.
- Un modèle MoE garde au moins 4 bits en débordant sur la mémoire vive : il n'ouvre que quelques experts à chaque mot.

**Exemple** : Une IA de 9 Go en 4 bits pèse environ 11 Go en 5 bits, 12,5 Go en 6 bits et 16 Go en 8 bits.

**Conseil** : Au-delà de 6 bits, le gain est faible. Atlas ne propose pas plus de bits si la discussion relue devait raccourcir.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/bits-ia.webp" alt="Capture : Les bits : la précision de ton IA" width="620">

Voir aussi : [Alléger une IA](#alleger-ia) · [Économiser la mémoire de la carte](#economie-vram) · [Entraîner une grande IA sans grosse carte](#entrainer-morceaux) · [Comment ton IA se développe, et comment t'en rendre compte](#ia-se-developpe)

<a name="sources-ia"></a>
### Ajouter une source d'IA

Une source est un éditeur, un dépôt Hugging Face ou une IA d'Ollama où Atlas peut chercher.

**Comment faire**

- Ouvre « Mes sources », sous la recherche.
- Colle le lien.
- Coche « Ses IA sont sans refus » si c'est le cas.
- Appuie sur « Ajouter » : Atlas vérifie que la source existe.

**Exemple** : https://ollama.com/library/qwen3:8b ajoute une seule IA ; « bartowski » ajoute un éditeur entier.

**Conseil** : Une IA marquée « sans refus » n'est jamais choisie d'office : elle ne sert qu'aux niveaux « Non censuré » et « Extrême ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/sources-ia.webp" alt="Capture : Ajouter une source d'IA" width="620">

Voir aussi : [Chercher une autre IA](#chercher-ia) · [Le niveau : Normal, Non censuré ou Extrême](#non-censure)

<a name="second-moteur"></a>
### Le second moteur : Qwen4 et les IA en plusieurs fichiers

Atlas a deux moteurs : Ollama pour la plupart des IA, et llama.cpp pour celles qu'Ollama ne sait pas installer, comme Qwen4.

**Pourquoi ?** Certaines IA sont publiées en plusieurs fichiers. Tu n'as rien à régler : Atlas choisit le bon moteur et l'installe tout seul (30 Mo).

**Comment faire**

- Ouvre « Catalogue IA ».
- Les IA de ce moteur portent « Second moteur ».
- Installe-les et utilise-les comme les autres.

**Exemple** : Qwen4 35B prend 32,9 Go sur le disque, mais 21,4 Go en mémoire : une table de 11,5 Go est lue directement sur le disque. Un SSD est conseillé.

**Conseil** : Une seule IA à la fois. Quand tu passes d'un moteur à l'autre, le premier rend sa mémoire et la nouvelle IA met un moment à se charger.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/second-moteur.webp" alt="Capture : Le second moteur : Qwen4 et les IA en plusieurs fichiers" width="620">

Voir aussi : [Utiliser une IA déjà sur un disque](#ajouter-gguf) · [Chercher une autre IA](#chercher-ia) · [Le moteur Ollama](#moteur-ollama)

<a name="ajouter-gguf"></a>
### Utiliser une IA déjà sur un disque

Atlas peut utiliser un fichier .gguf que tu as déjà, là où il est. Rien n'est copié ni déplacé.

**Comment faire**

- Ouvre « Mes IA installées ».
- Colle le chemin complet du fichier.
- Appuie sur « Ajouter » : Atlas lit le fichier, puis pose une question à l'IA.

**Exemple** : D:\\IA\\Mistral-Small-Q4\_K\_M.gguf. Si l'IA est en plusieurs morceaux, colle le chemin du premier, qui finit par 00001-of-00002.gguf.

**Conseil** : Si le disque est débranché, l'IA attend dans la liste et revient avec lui. Supprimer cette IA dans Atlas n'efface pas ton fichier. Un disque lent ou un NAS rallonge le chargement.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/ajouter-gguf.webp" alt="Capture : Utiliser une IA déjà sur un disque" width="620">

Voir aussi : [Garder les fichiers d'origine des IA](#fichiers-origine) · [Le second moteur : Qwen4 et les IA en plusieurs fichiers](#second-moteur) · [Mes IA installées](#mes-ia)

<a name="maj-ia"></a>
### Mettre à jour mes IA

Quand une IA évolue, Atlas te le propose. C'est toujours toi qui décides.

**Comment faire**

- Ouvre « Mes IA installées ».
- Appuie sur « Chercher maintenant », ou coche « Chercher chaque jour ».
- « Mettre à jour » télécharge la nouvelle version. « Ignorer » cache la proposition.

**Exemple** : Tu as qwen3:14b : Atlas propose Qwen3.8 27B compacte, plus récente, si ta carte peut la porter.

**Conseil** : Pendant une mise à jour, l'ancienne version est gardée. Si la nouvelle ne répond pas, Atlas remet l'ancienne.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/maj-ia.webp" alt="Capture : Mettre à jour mes IA" width="620">

Voir aussi : [Mes IA installées](#mes-ia) · [Choisir et installer une IA locale](#catalogue) · [Mettre Atlas à jour](#mises-a-jour)

<a name="fichiers-origine"></a>
### Garder les fichiers d'origine des IA

Atlas peut ranger chaque IA telle que son éditeur l'a publiée, sous son vrai nom, dans le dossier de ton choix.

**Pourquoi ?** Ollama garde les IA sous des noms illisibles. Un fichier GGUF bien nommé s'ouvre aussi avec LM Studio ou llama.cpp.

**Comment faire**

- Choisis le dossier, puis « Enregistrer ».
- Appuie sur « Garder l'original » à côté d'une IA.
- Coche « Ranger chaque nouvelle IA » pour le faire à chaque installation.

**Exemple** : D:\\IA\\unsloth\\Qwen3.5-9B-GGUF\\Qwen3.5-9B-Q4\_K\_M.gguf

**Conseil** : Sur le même disque qu'Ollama, c'est le même fichier avec un second nom : aucune place en plus. Sur un autre disque ou un NAS, c'est une copie vérifiée. Ne modifie pas ces fichiers. Les IA du second moteur sont toujours rangées ici, sous leur vrai nom.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/fichiers-origine.webp" alt="Capture : Garder les fichiers d'origine des IA" width="620">

Voir aussi : [Mes IA installées](#mes-ia) · [Utiliser une IA déjà sur un disque](#ajouter-gguf) · [Utiliser un disque externe ou un NAS](#bibliotheque-externe)

<a name="mes-ia"></a>
### Mes IA installées

Cette page montre les IA présentes sur ton PC, la place que prend chacune, celle qui est en mémoire et la possibilité de modifier réellement ses poids par la méthode d'apprentissage morceau par morceau.

**Pourquoi ?** Tu peux garder plusieurs IA, par exemple une pour discuter et une pour le code. Elles prennent de la place sur le disque, mais une IA qui ne sert pas ne ralentit pas ton PC.

**Comment faire**

- Ouvre « Mes IA installées ».
- « Utiliser » choisit cette IA pour le chat.
- La disquette verte installe une autre IA, l'essaie, puis la choisit dans le chat.
- « Tester » pose une question à une IA et mesure sa vitesse.
- « Démarrer » la charge en mémoire, « Décharger » l'en retire.
- La poubelle rouge supprime une IA, après une question.

**Exemple** : « Essai réussi · 38 tokens/s » : cette IA a vraiment répondu, à cette vitesse. « En mémoire · 100 % GPU » : elle est chargée dans la carte graphique et répond vite.

**Conseil** : Les étiquettes d'apprentissage ne remplacent pas « Sans refus », « Voit les images » ou « Installée ». Compatible signifie que le fichier et les contraintes ont été vérifiés ; sous conditions indique les ressources manquantes ; mémoire uniquement indique un format non pris en charge par la méthode actuelle ; à vérifier signifie que le fichier n'a pas encore été confirmé. Les exemples validés et l'examen restent indispensables avant d'activer une nouvelle version. Les anciens noms Atlas sont facultatifs. Si la mémoire manque quand tu changes d'IA, le moteur décharge l'ancienne tout seul : la première réponse est plus lente. Au redémarrage, Atlas revient à ton IA par défaut, ou à son choix automatique.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/mes-ia.webp" alt="Capture : Mes IA installées" width="620">

Voir aussi : [Retrouver mes IA sur un nouveau PC](#ia-nouveau-pc) · [Copier une IA depuis un autre PC](#ia-autres-pc) · [Choisir l'IA par défaut](#ia-par-defaut) · [Comparer deux IA](#comparer-ia) · [Mettre à jour mes IA](#maj-ia) · [Supprimer une IA du PC](#supprimer-ia)

<a name="ia-nouveau-pc"></a>
### Retrouver mes IA sur un nouveau PC

Chaque PC garde ses propres IA. Sur un nouveau PC, copie-les depuis l'ancien ou installe-les de nouveau : ce n'est pas une panne.

**Pourquoi ?** Une IA pèse plusieurs gigaoctets. Atlas choisit donc sur chaque PC celles qui vont avec sa mémoire et sa carte.

**Comment faire**

- L'ancien PC marche encore ? Relie les deux PC, puis « Récupérer » dans « IA de mes autres PC ».
- L'IA « Atlas » : ouvre « Atlas-MoE & évolution » et appuie sur « Installer le modèle Atlas ».
- L'IA sans refus « Huihui » : elle n'apparaît pas dans le menu Modèle. Choisis « Non censuré » dans « Niveau », sous ton message : Atlas propose de l'installer.
- Une autre IA : ouvre le « Catalogue IA ».
- Tes discussions et tes souvenirs : « Tout exporter » sur l'ancien PC, puis reprends ce dossier sur le nouveau.

**Exemple** : Sur le nouveau PC, « Mes IA installées » montre seulement Qwen3. Tu peux déjà discuter avec Qwen3, ou installer la variante Atlas si tu préfères son identité personnalisée. Les variantes Atlas ne sont pas obligatoires.

**Conseil** : Si le nouveau PC a moins de mémoire, Atlas propose une version plus petite de la même IA. C'est normal.

Voir aussi : [Copier une IA depuis un autre PC](#ia-autres-pc) · [Choisir et installer une IA locale](#catalogue) · [Installer le modèle Atlas](#modele-atlas) · [Le niveau : Normal, Non censuré ou Extrême](#non-censure) · [Reprendre mes données après une réinstallation](#reprendre-donnees) · [Où sont mes données ?](#dossier-donnees)

<a name="ia-autres-pc"></a>
### Copier une IA depuis un autre PC

Une IA installée sur un PC relié se copie ici par ta liaison chiffrée, sans la télécharger de nouveau d'Internet.

**Pourquoi ?** Une IA pèse plusieurs gigaoctets. Entre deux PC de la maison, la copie est souvent plus rapide que ta connexion Internet.

**Comment faire**

- Relie d'abord les deux PC dans « Mes autres PC ».
- Sur le PC qui a les IA, ouvre « Mes IA installées » et active « Laisser copier les IA de ce PC ».
- Sur l'autre, appuie sur « Récupérer » à côté d'une IA, ou sur « Tout récupérer ».
- « Annuler » efface ce qui est déjà copié.

**Exemple** : Le PC du salon a « qwen3:8b ». Tu actives la copie là-bas, tu appuies sur « Récupérer » ici : elle apparaît dans le menu « Modèle » à la fin.

**Conseil** : La copie est coupée au départ. Elle marche dans les deux sens, reprend après une coupure, et laisse passer le chat. Chaque fichier est vérifié. Une IA déjà installée ici n'est jamais remplacée. Une version apprise avec tes données ne se copie jamais. Un prêt de quelques heures ne permet pas la copie. Les deux PC doivent avoir une version d'Atlas qui connaît cette fonction.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/ia-autres-pc.webp" alt="Capture : Copier une IA depuis un autre PC" width="620">

Voir aussi : [Retrouver mes IA sur un nouveau PC](#ia-nouveau-pc) · [Inviter un autre PC d'un clic](#parc-autres-pc) · [Partager l'apprentissage entre tes PC](#savoir-partage) · [Mes IA installées](#mes-ia)

<a name="ia-par-defaut"></a>
### Choisir l'IA par défaut

L'IA par défaut répond à chaque ouverture d'Atlas, tant que tu n'en choisis pas une autre dans le chat.

**Pourquoi ?** Sans choix de ta part, Atlas prend l'IA la plus adaptée à la mémoire de ton PC.

**Comment faire**

- Ouvre « Mes IA installées ».
- Appuie sur « Par défaut » à côté d'une IA.
- « Ne plus choisir par défaut » rend le choix à Atlas.

**Exemple** : Le menu « Modèle » du chat affiche alors « Par défaut (qwen3:8b) ».

**Conseil** : Une IA sans refus ne peut pas être choisie par défaut : elle sert aux niveaux « Non censuré » et « Extrême ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/ia-par-defaut.webp" alt="Capture : Choisir l'IA par défaut" width="620">

Voir aussi : [Mes IA installées](#mes-ia) · [Choisir l'IA qui répond](#modele-chat) · [Choisir la meilleure IA pour mon PC](#meilleure-ia)

<a name="qui-fait-quoi"></a>
### Qui fait quoi : l'IA choisie selon ta demande

Quand le menu « Modèle » est sur « Automatique », Atlas reconnaît le sujet de ta demande et prend l'IA installée la mieux placée.

**Pourquoi ?** Une IA de code écrit mieux un programme, une grande IA générale explique mieux.

**Comment faire**

- Ouvre « Mes IA », puis « Qui fait quoi ».
- Écris une demande d'essai et appuie sur « Voir qui répondrait » : aucune IA ne tourne.
- Décoche la case pour garder toujours la même IA.

**Exemple** : « Écris une fonction Python » : l'IA de code répond. « Et en plus rapide ? » : la même IA continue.

**Conseil** : Sous la réponse, Atlas écrit le sujet reconnu et l'IA choisie. Il se fie à des mots-clés et peut se tromper : choisis alors l'IA toi-même dans le chat.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/qui-fait-quoi.webp" alt="Capture : Qui fait quoi : l'IA choisie selon ta demande" width="620">

Voir aussi : [Donner une IA à un sujet](#ia-par-sujet) · [Le travail à plusieurs](#travail-a-plusieurs) · [Choisir l'IA qui répond](#modele-chat) · [Choisir l'IA par défaut](#ia-par-defaut)

<a name="ia-par-sujet"></a>
### Donner une IA à un sujet

Chaque sujet peut avoir son IA : programmation, Arduino, électronique, traduction, maths, images et d'autres.

**Pourquoi ?** L'estimation d'Atlas vient de la taille et de la spécialité de l'IA. Toi, tu as vu ses réponses.

**Comment faire**

- Ouvre « Qui fait quoi ».
- Choisis une IA à côté d'un sujet.
- « Atlas choisit » lui rend la main.

**Exemple** : Tu trouves Gemma meilleure en anglais : donne-lui « Traduction ».

**Conseil** : Ton choix passe avant ton IA par défaut, qui passe avant l'estimation d'Atlas.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/ia-par-sujet.webp" alt="Capture : Donner une IA à un sujet" width="620">

Voir aussi : [Qui fait quoi : l'IA choisie selon ta demande](#qui-fait-quoi) · [Comparer deux IA](#comparer-ia) · [Faire lire une image à Atlas](#images-vision)

<a name="comparer-ia"></a>
### Comparer deux IA

Atlas pose la même question à deux IA installées et affiche les deux réponses avec leur vitesse.

**Pourquoi ?** C'est le moyen le plus simple de savoir laquelle te convient, sur ton PC et avec tes questions.

**Comment faire**

- Ouvre « Mes IA installées ».
- Choisis deux IA et écris une question.
- Appuie sur « Comparer ». Elles répondent l'une après l'autre.

**Exemple** : Demande un calcul dont tu connais le résultat, ou un texte dans ton style.

**Conseil** : Une seule question ne suffit pas pour juger : essaie-en trois ou quatre. Rien n'est ajouté à tes conversations.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/comparer-ia.webp" alt="Capture : Comparer deux IA" width="620">

Voir aussi : [Mes IA installées](#mes-ia) · [Mesurer la vitesse de l'IA](#mesurer-vitesse) · [Choisir l'IA par défaut](#ia-par-defaut)

<a name="supprimer-ia"></a>
### Supprimer une IA du PC

La poubelle rouge efface une IA du disque. Atlas te demande toujours de confirmer.

**Pourquoi ?** Une IA prend souvent entre 1 et 20 Go. Supprime celles dont tu ne te sers plus.

**Comment faire**

- Ouvre « Mes IA installées ».
- Appuie sur la poubelle rouge de l'IA.
- Lis la question : elle indique la place libérée.
- Appuie sur « Supprimer », ou sur « Annuler » pour la garder.

**Exemple** : atlas-dense:8b et qwen3:8b utilisent le même fichier de 5,2 Go. La case « Supprimer aussi » enlève les deux ; sans elle, aucune place n'est libérée.

**Conseil** : Tes conversations, tes souvenirs et tes réglages restent. Si un autre Ollama est installé sur ce PC, il utilise en général le même dossier : l'IA disparaît aussi de sa liste.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/supprimer-ia.webp" alt="Capture : Supprimer une IA du PC" width="620">

Voir aussi : [Mes IA installées](#mes-ia) · [Choisir et installer une IA locale](#catalogue) · [Un téléchargement échoue](#telechargement-bloque)

<a name="moteur-ollama"></a>
### Le moteur Ollama

Ollama est le programme qui fait tourner les IA sur ton PC. Atlas lance le sien et le ferme avec lui.

**Comment faire**

- Ouvre « Diagnostics & modèles ».
- Si l'état n'est pas « Connecté », appuie sur « Démarrer le moteur ».
- S'il n'est pas installé, utilise « Tout installer ».

**Exemple** : Le moteur d'Atlas utilise le port 11435, séparé d'un Ollama que tu aurais déjà (port 11434).

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/moteur-ollama.webp" alt="Capture : Le moteur Ollama" width="620">

Voir aussi : [Contrôler et réparer le moteur des IA](#diagnostic-moteur) · [« Aucun modèle » ou Atlas ne répond pas](#aucun-modele) · [« Port 11435 occupé »](#port-occupe)

<a name="materiel-detecte"></a>
### Le matériel détecté

Atlas lit la mémoire, le processeur et la carte graphique de ton PC pour choisir des réglages adaptés.

**Comment faire**

- Ouvre « Diagnostics & modèles ».
- Appuie sur « Actualiser le matériel » après un changement ou si une carte manque.

**Exemple** : Ferme un jeu, puis actualise : la mémoire libre augmente et un plus gros modèle peut être conseillé.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/materiel-detecte.webp" alt="Capture : Le matériel détecté" width="620">

Voir aussi : [Choisir et installer une IA locale](#catalogue) · [Choisir la carte graphique](#carte-graphique) · [Les jauges CPU, GPU, RAM et VRAM](#charge-pc)

<a name="carte-graphique"></a>
### Choisir la carte graphique

Ce réglage dit au moteur quelle carte utiliser pour répondre.

**Pourquoi ?** Une carte graphique répond souvent bien plus vite que le processeur.

**Comment faire**

- Ouvre « Diagnostics & modèles », partie « Carte graphique ».
- Laisse « Automatique », sauf si tu as plusieurs cartes.
- Appuie sur « Appliquer et redémarrer le moteur ».

**Exemple** : Choisis « Processeur seul » pour garder ta carte libre pendant un jeu.

**Conseil** : Sous les réglages, Atlas affiche la répartition réelle, par exemple « 100 % GPU ». Une part sur le processeur veut dire que le modèle est trop gros pour la carte.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/carte-graphique.webp" alt="Capture : Choisir la carte graphique" width="620">

Voir aussi : [Vulkan ou ROCm pour les cartes AMD](#moteur-amd) · [Économiser la mémoire de la carte](#economie-vram) · [Les jauges CPU, GPU, RAM et VRAM](#charge-pc)

<a name="moteur-amd"></a>
### Vulkan ou ROCm pour les cartes AMD

Vulkan et ROCm sont deux façons de faire calculer une carte AMD.

**Pourquoi ?** Toutes les cartes ne sont pas compatibles avec ROCm. Vulkan marche avec toutes les Radeon récentes.

**Comment faire**

- Laisse « Automatique » pour commencer.
- Si la carte n'est pas utilisée, choisis « Vulkan ».
- Appuie sur « Appliquer et redémarrer le moteur ».

**Exemple** : RX 6800 XT sous Windows : Vulkan. RX 7900 XTX sous Windows : ROCm.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/moteur-amd.webp" alt="Capture : Vulkan ou ROCm pour les cartes AMD" width="620">

Voir aussi : [Choisir la carte graphique](#carte-graphique) · [Économiser la mémoire de la carte](#economie-vram)

<a name="economie-vram"></a>
### Économiser la mémoire de la carte

Cochée, cette option range la conversation de façon plus compacte dans la carte.

**Pourquoi ?** Un modèle plus gros ou une conversation plus longue tient alors dans la carte.

**Comment faire**

- Coche « Économiser la mémoire de la carte ».
- Appuie sur « Appliquer et redémarrer le moteur ».

**Exemple** : Une carte de 8 Go pleine avec qwen3:8b peut retrouver un peu d'air.

**Conseil** : La perte de précision est en général très faible. Décoche si les réponses te semblent moins bonnes.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/economie-vram.webp" alt="Capture : Économiser la mémoire de la carte" width="620">

Voir aussi : [Choisir la carte graphique](#carte-graphique) · [Contexte maximal](#contexte) · [Mémoire insuffisante](#memoire-insuffisante)

<a name="mesurer-vitesse"></a>
### Mesurer la vitesse de l'IA

Atlas fait écrire un court texte au modèle et mesure sa vitesse en tokens par seconde.

**Comment faire**

- Choisis le modèle dans le chat.
- Ouvre « Diagnostics & modèles ».
- Appuie sur « Mesurer le modèle sélectionné ».

**Exemple** : 5 tokens par seconde suivent à peu près une lecture tranquille. Au-delà de 20, la réponse paraît rapide.

**Conseil** : Mesure deux fois : la première inclut le chargement du modèle.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/mesurer-vitesse.webp" alt="Capture : Mesurer la vitesse de l'IA" width="620">

Voir aussi : [Atlas est lent](#atlas-lent) · [Choisir la carte graphique](#carte-graphique)

<a name="installer-par-nom"></a>
### Installer un modèle précis

Cette liste sert à télécharger directement un modèle que tu connais.

**Comment faire**

- Ouvre « Diagnostics & modèles », partie « Installer un modèle local ».
- Choisis le modèle dans la liste.
- Appuie sur « Télécharger le modèle ».

**Exemple** : qwen2.5-coder:7b (4,7 Go) pour programmer.

**Conseil** : Le « Catalogue IA » est plus simple : il dit aussi ce qui tient dans ton PC.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/installer-par-nom.webp" alt="Capture : Installer un modèle précis" width="620">

Voir aussi : [Choisir et installer une IA locale](#catalogue)

<a name="contexte"></a>
### Contexte maximal

Le contexte est la quantité de texte que le modèle garde sous les yeux : la conversation, tes fichiers et sa réponse.

**Pourquoi ?** Trop petit, il oublie le début d'une longue discussion. Trop grand, il remplit la mémoire et ralentit.

**Comment faire**

- Ouvre « Diagnostics & modèles », partie « Capacité de génération ».
- Garde « Automatique », ou choisis une valeur. Une IA qui tient sur ta carte graphique a au moins 8 192 tokens.
- Reviens à « Automatique » si Atlas devient lent.

**Exemple** : 4 096 tokens font environ 2 900 mots. 16 384 conviennent à un gros fichier joint.

**Conseil** : Si la mémoire est pleine, Atlas réduit le contexte de lui-même pendant 30 minutes. Ce réglage revient à « Automatique » quand tu redémarres Atlas.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/contexte.webp" alt="Capture : Contexte maximal" width="620">

Voir aussi : [Réponse maximale](#reponse-maximale) · [Économiser la mémoire de la carte](#economie-vram)

<a name="reponse-maximale"></a>
### Réponse maximale

C'est la longueur d'un morceau de réponse. L'IA reprend ensuite son texte là où il s'est coupé, jusqu'à la fin.

**Pourquoi ?** Une réponse peut ainsi dépasser le contexte et faire des milliers de lignes. Quand le contexte est plein, l'IA relit ta demande, le plan de ce qu'elle a écrit et la fin de son texte : une courte pause est normale, et la ligne sous la réponse le dit.

**Comment faire**

- Ouvre « Diagnostics & modèles », partie « Capacité de génération ».
- Augmente la valeur pour des morceaux plus longs.
- Pour arrêter une réponse trop longue, appuie sur le bouton d'arrêt du chat : ce qui est écrit est gardé.

**Exemple** : 4 096 tokens pour un long programme, « Automatique » pour le reste.

**Conseil** : Atlas relance l'IA si elle s'arrête au milieu d'un code, et coupe la répétition si elle tourne en rond : une remarque le dit alors à la fin. Pour des réponses plus courtes, change plutôt le « Style ». Ce réglage revient à « Automatique » au redémarrage.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/reponse-maximale.webp" alt="Capture : Réponse maximale" width="620">

Voir aussi : [Contexte maximal](#contexte) · [Style de réponse](#style-reponse)

<a name="theme-04_en_ligne"></a>
## IA en ligne

<a name="enligne-activer"></a>
### Autoriser ou couper les IA en ligne

C'est l'interrupteur général. Coupé, aucune demande ne part vers une IA en ligne.

**Pourquoi ?** Ces IA gratuites sont plus puissantes que celle de ton PC, mais ta demande passe par l'ordinateur d'un hébergeur.

**Comment faire**

- Ouvre « IA en ligne ».
- Coche « Autoriser les IA en ligne ».
- Dans le chat, choisis « Routeur Atlas » dans le menu « Modèle ».

**Exemple** : Décoche la case pour tout couper, même une réponse en cours.

**Conseil** : Tes souvenirs, notes et conversations locales ne partent pas. Évite quand même d'écrire des données privées dans une demande en ligne.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/enligne-activer.webp" alt="Capture : Autoriser ou couper les IA en ligne" width="620">

Voir aussi : [Le Routeur Atlas](#routeur) · [Ajouter la clé d'un hébergeur gratuit](#cle-hebergeur) · [Recherche Internet dans le chat](#internet-chat)

<a name="cle-hebergeur"></a>
### Ajouter la clé d'un hébergeur gratuit

Une clé est un code qui dit à l'hébergeur que la demande vient de ton compte gratuit.

**Comment faire**

- Ouvre « IA en ligne », puis déplie « Avec une clé gratuite ».
- Appuie sur « Créer une clé » et inscris-toi sur le site de l'hébergeur.
- Copie la clé, colle-la dans Atlas, puis appuie sur « Vérifier et enregistrer ».

**Exemple** : OVHcloud marche sans clé : c'est le plus simple pour essayer.

**Conseil** : N'enregistre jamais de carte bancaire chez eux. La clé reste sur ton PC, dans le fichier .env.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/cle-hebergeur.webp" alt="Capture : Ajouter la clé d'un hébergeur gratuit" width="620">

Voir aussi : [Autoriser ou couper les IA en ligne](#enligne-activer) · [Les limites gratuites](#quotas) · [Le fichier .env](#jeton-github)

<a name="routeur"></a>
### Le Routeur Atlas

Le routeur choisit à ta place une IA en ligne adaptée à ta demande, et change si elle est en panne ou épuisée.

**Pourquoi ?** Tu n'as pas à surveiller les limites de chaque hébergeur. Si aucune ne répond, ton IA locale prend le relais.

**Comment faire**

- Dans le chat, choisis « Routeur Atlas » dans « Modèle ».
- Dans « IA en ligne », décoche les IA qu'il ne doit jamais utiliser.

**Exemple** : Une question de code part vers une IA forte en code.

**Conseil** : Si tu choisis une IA précise au lieu du routeur, Atlas ne bascule pas vers une autre.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/routeur.webp" alt="Capture : Le Routeur Atlas" width="620">

Voir aussi : [Autoriser ou couper les IA en ligne](#enligne-activer) · [Choisir l'IA qui répond](#modele-chat) · [Les limites gratuites](#quotas)

<a name="quotas"></a>
### Les limites gratuites

Chaque hébergeur donne une quantité gratuite par minute, par jour ou par mois. Atlas les compte pour toi.

**Comment faire**

- Ouvre « IA en ligne » pour voir la limite de chaque hébergeur.
- Si une limite est atteinte, attends, ou active un autre hébergeur.

**Exemple** : Avec 100 demandes par jour chez un hébergeur, le routeur passe au suivant à la 101e.

**Conseil** : Ces offres changent souvent. « Tester la connexion » dit si l'hébergeur répond encore.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/quotas.webp" alt="Capture : Les limites gratuites" width="620">

Voir aussi : [Le Routeur Atlas](#routeur) · [Ajouter la clé d'un hébergeur gratuit](#cle-hebergeur)

<a name="lecons"></a>
### Les leçons apprises en ligne

Cochée, cette option garde les réponses des IA en ligne sur ton PC pour les relire plus tard, même sans Internet.

**Pourquoi ?** Ton IA locale profite de ce que les plus grandes ont déjà répondu.

**Comment faire**

- Ouvre « IA en ligne », partie « Leçons apprises ».
- Coche ou décoche la case.
- Lis ou supprime chaque leçon dans la liste.

**Exemple** : Une mauvaise réponse a été gardée ? Appuie sur « Supprimer » à côté d'elle.

**Conseil** : Effacer une leçon ne la retire pas d'un modèle déjà entraîné avec elle.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/lecons.webp" alt="Capture : Les leçons apprises en ligne" width="620">

Voir aussi : [Entraîner avec ma mémoire](#entrainer-memoire) · [Lancer une séance du Professeur](#professeur-seance)

<a name="theme-05_direction"></a>
## Direction d'Atlas

<a name="direction-activer"></a>
### Appliquer ma direction

La direction est le texte qu'Atlas relit avant chaque réponse de l'IA locale : ce qu'elle doit devenir et comment se comporter.

**Comment faire**

- Ouvre « Direction d'Atlas ».
- Coche « Appliquer ma direction dans Atlas ».
- Remplis ce que tu veux, puis appuie sur « Enregistrer ».

**Exemple** : Si Atlas ignore tes règles, vérifie d'abord que cette case est cochée.

**Conseil** : Un petit modèle peut oublier une règle. Garde un texte court.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/direction-activer.webp" alt="Capture : Appliquer ma direction" width="620">

Voir aussi : [La mission](#mission) · [Les objectifs](#objectifs) · [Les règles « Toujours » et « Jamais »](#regles)

<a name="mission"></a>
### La mission

La mission dit en une ou deux phrases ce que ton IA doit devenir.

**Comment faire**

- Écris le domaine, puis ce que tu attends d'elle.
- Appuie sur « Enregistrer ».

**Exemple** : « Devenir experte en jeux Unity et m'apprendre à programmer pas à pas. »

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/mission.webp" alt="Capture : La mission" width="620">

Voir aussi : [Les objectifs](#objectifs) · [Les règles « Toujours » et « Jamais »](#regles)

<a name="objectifs"></a>
### Les objectifs

Un objectif est une chose que ton IA doit savoir faire. Le premier de la liste est le plus important.

**Pourquoi ?** Le mode Professeur et l'Explorateur web choisissent leurs sujets dans cette liste.

**Comment faire**

- Appuie sur « Ajouter un objectif » et écris-le en une phrase.
- Utilise la flèche pour le faire monter.
- Passe-le à « Atteint » quand tu es satisfait.
- Appuie sur « Enregistrer ».

**Exemple** : « Savoir expliquer les boucles en Python à un débutant. »

**Conseil** : Deux ou trois objectifs précis valent mieux que dix objectifs vagues.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/objectifs.webp" alt="Capture : Les objectifs" width="620">

Voir aussi : [Lancer une séance du Professeur](#professeur-seance) · [Lancer une exploration](#explorateur-lancer) · [Ajouter mes propres questions](#ajouter-question-examen)

<a name="regles"></a>
### Les règles « Toujours » et « Jamais »

Une règle dit ce qu'Atlas doit toujours ou jamais faire.

**Comment faire**

- Appuie sur « Ajouter une règle ».
- Choisis « Toujours » ou « Jamais », puis écris une phrase courte.
- Décoche une règle pour la suspendre sans la perdre.
- Appuie sur « Enregistrer ».

**Exemple** : « Toujours commenter le code en français. » « Jamais utiliser de bibliothèque payante. »

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/regles.webp" alt="Capture : Les règles « Toujours » et « Jamais »" width="620">

Voir aussi : [Ton, longueur et franchise](#caractere) · [Essayer et revenir en arrière](#direction-essayer)

<a name="caractere"></a>
### Ton, longueur et franchise

Ces trois menus règlent la façon de parler de ton IA locale.

**Comment faire**

- « Ton » : chaleureux, neutre, direct ou avec humour.
- « Longueur » : courte, moyenne ou détaillée.
- « Franchise » : avec tact, franche ou très critique.
- Appuie sur « Enregistrer ».

**Exemple** : Pour faire relire un texte sans complaisance : ton direct, franchise « Très critique ».

**Conseil** : Un style choisi dans le chat passe avant ces réglages.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/caractere.webp" alt="Capture : Ton, longueur et franchise" width="620">

Voir aussi : [Style de réponse](#style-reponse) · [Écrire mon propre style](#style-personnalise)

<a name="autonomie-skills"></a>
### L'autonomie d'Atlas

Ce menu dit si Atlas peut activer sans toi les compétences (skills) qu'il écrit de sa propre initiative. Celles que tu lui demandes s'ajoutent d'un clic.

**Comment faire**

- « Il propose, je valide » : rien ne change sans toi.
- « Il l'active si ses tests passent, puis me la montre » : bon équilibre.
- « Il l'active et l'améliore seul » : le plus libre.

**Exemple** : Pour débuter, prends « Il propose, je valide ».

**Conseil** : C'est le même réglage que « Niveau d'autonomie » dans « Skills & agents ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/autonomie-skills.webp" alt="Capture : L'autonomie d'Atlas" width="620">

Voir aussi : [Laisser Atlas créer ses skills tout seul](#evolution-skills) · [Les règles « Toujours » et « Jamais »](#regles)

<a name="direction-en-ligne"></a>
### Envoyer ma direction aux IA en ligne

Décochée, ta direction reste sur ton PC. Cochée, son texte part aussi vers l'IA en ligne que tu utilises.

**Pourquoi ?** Les IA en ligne suivent alors les mêmes règles que ton IA locale.

**Comment faire**

- Relis ta direction et retire tout ce qui est personnel.
- Coche la case.
- Appuie sur « Enregistrer ».

**Exemple** : « Répondre en français avec des exemples » peut partir sans risque. Ton nom ou ton adresse, non.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/direction-en-ligne.webp" alt="Capture : Envoyer ma direction aux IA en ligne" width="620">

Voir aussi : [Autoriser ou couper les IA en ligne](#enligne-activer) · [Appliquer ma direction](#direction-activer)

<a name="direction-essayer"></a>
### Essayer et revenir en arrière

« Comparer » pose la même question sans, puis avec ta direction. L'historique garde tes 100 dernières versions.

**Comment faire**

- Écris une question et appuie sur « Comparer ».
- Lis les deux réponses.
- Dans « Historique », appuie sur « Revenir » pour reprendre une ancienne version.

**Exemple** : « Explique-moi une boucle en Python » montre bien l'effet du ton choisi.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/direction-essayer.webp" alt="Capture : Essayer et revenir en arrière" width="620">

Voir aussi : [Appliquer ma direction](#direction-activer)

<a name="theme-06_memoire"></a>
## Mémoire

<a name="facons-apprendre"></a>
### Comment Atlas apprend vraiment

Atlas progresse de quatre façons différentes. Seules les deux dernières changent des neurones.

**Pourquoi ?** Se souvenir d'une information n'est pas la même chose que devenir plus intelligent. Une étiquette dans le menu dit de quoi il s'agit.

**Comment faire**

- « Souvenirs » : Atlas relit tes notes, les pages lues et les leçons au moment de répondre. L'IA elle-même ne change pas.
- « Skills et agents » : des méthodes écrites, ajoutées à la consigne. L'IA ne change pas non plus.
- « Neurones » : un entraînement modifie vraiment les paramètres d'une petite IA et crée une variante.
- « Nouvelle IA » : installer un modèle plus récent est souvent le progrès le plus net.

**Exemple** : Tu donnes ta date d'anniversaire : c'est un souvenir. Tu entraînes un modèle sur 200 exercices corrigés : ce sont ses neurones.

**Conseil** : Les réseaux qui grandissent (DNGE, ANRE) sont expérimentaux et ne remplacent pas l'IA du chat. L'entraînement demande une carte compatible. Le Laboratoire neuronal modifie aussi des neurones, sans entraînement, et mesure si la variante est meilleure.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/facons-apprendre.webp" alt="Capture : Comment Atlas apprend vraiment" width="264">

Voir aussi : [La mémoire personnelle](#souvenirs) · [Trouver les fiches par leur contenu](#index-memoire) · [Agents et skills dans le chat](#agent-chat) · [Entraîner avec ma mémoire](#entrainer-memoire) · [Fabriquer une variante d'une IA](#labo-neuronal)

<a name="ajouter-note"></a>
### Ajouter une connaissance

La mémoire locale contient tes notes et tes documents. Atlas y cherche les passages utiles à ta question.

**Pourquoi ?** Tu n'as plus à répéter les mêmes informations dans chaque conversation.

**Comment faire**

- Ouvre « Mémoire locale ».
- Donne un titre clair et écris le contenu.
- Appuie sur « Mémoriser ».

**Exemple** : Titre « Conventions de mes projets Python », contenu « Noms de variables en français, tests avec unittest ».

**Conseil** : Mets dans le titre les mots que tu utiliseras dans tes questions. N'y écris pas de mot de passe.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/ajouter-note.webp" alt="Capture : Ajouter une connaissance" width="620">

Voir aussi : [Importer des documents](#importer-documents) · [La mémoire personnelle](#souvenirs) · [La case Mémoire](#memoire-chat)

<a name="mes-fiches"></a>
### Écrire mes fiches de savoir-faire

Une fiche explique comment faire une chose, étape par étape. Atlas la donne à ton IA quand ta question en parle, et la cite sous sa réponse.

**Pourquoi ?** L'IA a des connaissances générales, mais elle ne connaît pas ta façon de faire. Tes fiches comblent ce manque.

**Comment faire**

- Ouvre « Apprentissage », puis « Mes fiches ».
- Donne le sujet, dis quand s'en servir et écris une étape par ligne. « À éviter » et « Comment vérifier » sont facultatifs.
- Appuie sur « Enregistrer la fiche » : Atlas s'en sert dès ta prochaine question.
- Plus bas, chaque fiche a ses boutons « Modifier », « Éteindre » et « Supprimer ».

**Exemple** : Après cette fiche, demande « ma buse est bouchée, que faire ? » avec la case « Mémoire » cochée.

**Conseil** : Mets dans le sujet les mots de tes futures questions. Une fiche par sujet marche mieux qu'une très longue. Si une fiche semblable existe, Atlas te prévient avant d'enregistrer. « Supprimer » efface pour de bon ; « Éteindre » garde la fiche sans s'en servir. Une fiche reste sur ce PC : le partage entre tes PC ne l'envoie pas. N'y écris pas de mot de passe.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/mes-fiches.webp" alt="Capture : Écrire mes fiches de savoir-faire" width="620">

Voir aussi : [Faire écrire une fiche par une IA, ou en importer](#fiches-ia) · [Ajouter une connaissance](#ajouter-note) · [La case Mémoire](#memoire-chat) · [Créer un skill ou un agent dans la discussion](#creer-discussion)

<a name="fiches-ia"></a>
### Faire écrire une fiche par une IA, ou en importer

Tu n'as pas à remplir les cases toi-même : ton IA peut le faire, ou une autre IA avec le prompt prêt à copier.

**Comment faire**

- « Écrire avec mon IA » : explique avec tes mots, appuie sur « Préparer la fiche », relis, puis enregistre.
- « Autre IA ou fichiers » : écris ton sujet, appuie sur « Copier le prompt » et donne-le à l'autre IA. Colle sa réponse, puis « Ranger dans les cases ».
- « Importer des fichiers » : texte, Markdown, Word, PDF ou JSON. Un fichier peut contenir plusieurs fiches, chacune avec sa ligne « Sujet : » et ses « Étapes : ».
- Relis chaque fiche reçue, puis appuie sur « C'est vérifié ».

**Exemple** : Écris « quand la buse est bouchée, je la chauffe, je retire le fil et je passe l'aiguille » : ton IA en fait trois étapes.

**Conseil** : Une IA peut se tromper ou inventer. Une fiche venue d'ailleurs reste « à vérifier » : Atlas s'en sert, mais le signale à ton IA et ne s'entraîne pas dessus. Une fiche semblable à une autre n'est pas ajoutée : « Comparer et choisir » te laisse décider. N'écris rien de privé dans une IA en ligne.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/fiches-ia.webp" alt="Capture : Faire écrire une fiche par une IA, ou en importer" width="620">

Voir aussi : [Écrire mes fiches de savoir-faire](#mes-fiches) · [Importer des documents](#importer-documents) · [Apprendre un site entier](#apprendre-site)

<a name="importer-documents"></a>
### Importer des documents

Atlas découpe tes documents et les garde en mémoire pour toutes tes conversations.

**Comment faire**

- Ouvre « Mémoire locale ».
- « Choisir des fichiers » : PDF, Word, Excel, PowerPoint, LibreOffice, EPUB, e-mail, texte, code, archive ou tout autre format.
- « Choisir un dossier » : Atlas lit tous ses fichiers, sous-dossiers compris. Si une fenêtre demande de confirmer l'envoi des fichiers, accepte : ils restent sur ton PC.
- Garde Atlas ouvert jusqu'à la fin. « Arrêter » garde ce qui est déjà ajouté.
- Ouvre « Voir les fichiers non lus » pour savoir ce qui manque, et pourquoi.

**Exemple** : Choisis le dossier « Notices » de ta maison, puis demande « Comment réinitialiser la chaudière ? ».

**Conseil** : Écris le nom du dossier dans ta question : Atlas y cherche en premier et s'en souvient dans la suite de la discussion. Il faut au moins cinq fichiers dans ce dossier. Tu peux choisir de nouveau le même dossier plus tard : Atlas ajoute seulement les fichiers nouveaux ou modifiés. L'ancienne version d'un fichier modifié reste, à toi de la supprimer. Le texte est gardé en entier. La taille acceptée se règle dans « Configuration », « Taille des fichiers ». Dans un dossier, les vidéos, la musique et les programmes sont laissés de côté. Windows lit le texte d'un PDF scanné ou d'une photo, avec parfois des erreurs. Pour une seule discussion, utilise plutôt le trombone ou « Joindre un dossier ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/importer-documents.webp" alt="Capture : Importer des documents" width="620">

Voir aussi : [Ajouter une connaissance](#ajouter-note) · [Faire relire les fiches de savoir et les documents](#relire-memoire) · [Joindre un dossier entier](#joindre-dossier) · [Joindre un fichier ou une image](#joindre-fichier) · [Quels fichiers Atlas sait lire et créer](#formats-fichiers) · [Choisir la taille des fichiers acceptés](#taille-fichiers) · [Tout reprendre en entier, en un clic](#tout-reprendre) · [Ajouter des fichiers à un projet](#projet-fichiers)

<a name="filtrer-notes"></a>
### Retrouver, modifier ou supprimer une note

La liste « Connaissances enregistrées » montre tout ce que contient la mémoire locale.

**Comment faire**

- Écris un mot dans « Filtrer les titres ».
- Utilise les boutons de la note pour la modifier ou la supprimer.

**Exemple** : Filtre « web » pour revoir les pages collectées.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/filtrer-notes.webp" alt="Capture : Retrouver, modifier ou supprimer une note" width="620">

Voir aussi : [Ajouter une connaissance](#ajouter-note) · [Faire relire les fiches de savoir et les documents](#relire-memoire) · [La mémoire personnelle](#souvenirs)

<a name="index-memoire"></a>
### Trouver les fiches par leur contenu

Atlas lit le contenu de chaque texte et le retrouve par les mots et par le sens. Le nom d'un fichier importé ne compte pas.

**Pourquoi ?** Avec les mots seuls, une question en français trouve mal du code ou une page en anglais.

**Comment faire**

- Ouvre « Mémoire locale », partie « Index du contenu ».
- Appuie une seule fois sur « Créer l'index » : tu n'as aucune recherche à faire. Atlas demande ton accord avant de télécharger le petit modèle (622 Mo). Si tu refuses, il peut faire l'index avec les mots seulement.
- « Pause » et « Reprendre » quand tu veux. La barre avance ici, en haut du chat et dans la fenêtre noire.
- Ensuite, une fiche créée ou modifiée est indexée toute seule en quelques secondes.
- « Vérifier avec une recherche » est facultatif : il montre les passages qu'Atlas donnerait à l'IA, sans lui poser la question.
- Dans « Lexique », écris un mot : appuie sur un mot lié pour le séparer, ou relie-en un autre.

**Exemple** : Essaie « comment faire payer le joueur » : Atlas peut trouver un code qui contient « removeMoney ».

**Conseil** : Les fiches d'Atlas et les pages apprises passent d'abord, tes documents en dernier. Des dizaines de milliers de documents demandent plusieurs nuits, et tu peux déjà t'en servir avant la fin. Pendant un gros index, la relecture, l'apprentissage web et l'intelligence évolutive attendent leur tour, le chat non ; « Pause » les laisse repartir. Une fiche créée pendant la pause ou « Tout arrêter » est indexée à la reprise. Chaque texte est indexé du début à la fin. Un index fait avant la version 0.88 se complète avec « Seulement ce qui était coupé ». Un texte trop éloigné de la question n'est plus joint. Deux textes identiques ne sont calculés qu'une fois. L'index et le lexique vont dans la sauvegarde portable. « Effacer l'index » ne supprime aucun texte. En « Indépendance stricte », seuls les mots servent.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/index-memoire.webp" alt="Capture : Trouver les fiches par leur contenu" width="620">

Voir aussi : [Tout reprendre en entier, en un clic](#tout-reprendre) · [La case Mémoire](#memoire-chat) · [Faire relire les fiches de savoir et les documents](#relire-memoire) · [Importer des documents](#importer-documents) · [Comment Atlas apprend vraiment](#facons-apprendre)

<a name="tout-reprendre"></a>
### Tout reprendre en entier, en un clic

Un seul bouton refait ce qu'Atlas a appris : documents, fiches, sites, apprentissage web et index. Il trie ensuite les doublons.

**Pourquoi ?** Avant la version 0.88, Atlas coupait les longs textes et les longues pages web.

**Comment faire**

- Ouvre « Mémoire locale », partie « Index du contenu ».
- Appuie sur « Tout reprendre en entier », ou sur « Seulement ce qui était coupé », bien plus rapide.
- Atlas montre combien il y a à refaire et le temps estimé. Décoche ce que tu ne veux pas.
- « Démarrer » lance les étapes dans l'ordre. Chaque texte relu et chaque nouvelle fiche partent à l'index aussitôt.
- « Pause » et « Reprendre » quand tu veux. « Arrêter » garde l'ancienne version de ce qui reste.
- À la fin, « Ce qui n'a pas pu être relu » donne la liste, avec la raison. « Annuler le tri » remet les doublons en service.

**Exemple** : Commence par « Seulement ce qui était coupé », avec la seule case « Sites appris ». Si les fiches te vont, lance tout.

**Conseil** : Tout reprendre peut durer des jours : le chat passe avant, et Atlas continue après une fermeture. Retire d'abord les sites qui ne te servent plus. Rien n'est vidé : chaque texte sert jusqu'à son remplacement, et ce que tu as corrigé reste. Les sites sont relus aux heures choisies dans « Apprendre un site ». Un site muet est réessayé trois fois. Une page disparue d'Internet garde son ancien texte. Pour les doublons, le texte le plus complet reste, l'autre est mis de côté sans être supprimé ; tes notes ne sont jamais triées. Un document importé à la main, et coupé à l'époque, est à importer de nouveau.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/tout-reprendre.webp" alt="Capture : Tout reprendre en entier, en un clic" width="620">

Voir aussi : [Trouver les fiches par leur contenu](#index-memoire) · [Laisser Atlas apprendre tes disques](#apprendre-pc) · [Suivre la lecture d'un site](#apprendre-site-suivi) · [Suivre ce qu'Atlas étudie](#veille-suivi) · [Choisir la taille des fichiers acceptés](#taille-fichiers) · [Faire lire un long fichier en entier](#lire-en-entier) · [Faire relire les fiches de savoir et les documents](#relire-memoire)

<a name="relire-memoire"></a>
### Faire relire les fiches de savoir et les documents

Ton IA locale lit les textes de la mémoire et donne un avis : bon, douteux ou hors sujet. Atlas trouve lui-même les textes en double.

**Pourquoi ?** Une grande mémoire contient des menus de site, des copies et des textes confus. Ils prennent la place des bons passages dans les réponses.

**Comment faire**

- Ouvre « Mémoire locale », partie « Trier et faire relire ».
- « Quoi » choisit les fiches écrites par Atlas, les pages lues, tes documents ou tes notes. « Rechercher » garde un seul site ou un seul dossier.
- Appuie sur « Faire relire ». Si « Tout arrêter » est actif, Atlas te propose de reprendre.
- Suis l'état et la barre, ici, en haut du chat ou dans la fenêtre noire. « × » masque le suivi du chat, le travail continue. L'avis s'écrit sous chaque texte.
- « Pause » et « Reprendre » quand tu veux. « Arrêter » vide la file et garde les avis.
- Avec « Avis de la relecture », affiche un seul avis. « Lire » ouvre le texte.
- « Éteindre » agit sur toute la liste, pages suivantes comprises. « Rallumer » la remet, et « Annuler » défait ton dernier geste groupé.

**Exemple** : Choisis « Pages lues sur Internet » et l'avis « Hors sujet », vérifie quelques lignes, puis « Éteindre ».

**Conseil** : Commence par « Fiches écrites par Atlas » dans « Quoi ». Le premier avis est le plus long, car l'IA se charge. La relecture et l'index ne tournent jamais ensemble : la relecture attend, et l'écran le dit. « Lire » marche toujours. Si la mémoire ou le disque est presque plein, un avertissement s'affiche, sans rien bloquer. Des dizaines de milliers de documents demandent plusieurs jours : le chat passe avant, et la relecture reprend quand tu relances Atlas. En « Indépendance stricte », elle attend que tu changes de mode. L'IA ne connaît pas la vérité : « Bon » veut dire clair et cohérent, pas vérifié. Au-delà de 6 000 caractères, elle lit le début et la fin, et Atlas l'écrit. Éteindre ne supprime rien : le texte ne sert plus aux réponses. Une copie ne s'éteint en groupe que si son original est allumé. Un texte modifié est à relire de nouveau. Skills, agents et mémoire partagent la même file.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/relire-memoire.webp" alt="Capture : Faire relire les fiches de savoir et les documents" width="620">

Voir aussi : [Retrouver, modifier ou supprimer une note](#filtrer-notes) · [Faire relire les fiches en masse par ton IA](#relire-fiches) · [Voir et éteindre ce qu'Atlas a créé](#creations) · [Importer des documents](#importer-documents)

<a name="souvenirs"></a>
### La mémoire personnelle

Atlas retient de courtes phrases sur toi, d'une conversation à l'autre. Elles restent sur ton PC.

**Comment faire**

- « Utiliser ma mémoire personnelle » : Atlas s'en sert pour répondre.
- « Apprendre automatiquement » : il en ajoute seul de temps en temps, juste après une réponse, quand le moteur est libre. L'activité affiche alors « Souvenir retenu ». Ses réponses sur une image sont laissées de côté.
- « Tout effacer » supprime tous les souvenirs.

**Exemple** : Décoche « Apprendre automatiquement » si tu veux ajouter les souvenirs toi-même.

**Conseil** : Après « Tout arrêter », Atlas n'apprend plus rien seul : appuie sur « Reprendre ». Les conversations exclues ne servent pas aux souvenirs. Atlas refuse de garder un mot de passe, une clé, un numéro de carte ou un IBAN.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/souvenirs.webp" alt="Capture : La mémoire personnelle" width="620">

Voir aussi : [Ajouter un souvenir](#ajouter-souvenir) · [Retenir ce que montre une image](#retenir-image) · [Ajouter une connaissance](#ajouter-note) · [Écrire mon propre style](#style-personnalise)

<a name="ajouter-souvenir"></a>
### Ajouter un souvenir

Un souvenir est une phrase courte qu'Atlas utilisera dans toutes tes conversations.

**Comment faire**

- Ouvre « Mémoire personnelle », écris la phrase et appuie sur « Ajouter ».
- Ou écris dans le chat une phrase qui commence par « Retiens que ».

**Exemple** : « Retiens que je travaille sous Windows et que je débute en Python. »

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/ajouter-souvenir.webp" alt="Capture : Ajouter un souvenir" width="620">

Voir aussi : [La mémoire personnelle](#souvenirs)

<a name="style-personnalise"></a>
### Écrire mon propre style

Ce texte est utilisé quand le style « Personnalisé » est choisi dans le chat.

**Comment faire**

- Ouvre « Mémoire personnelle », partie « Style personnalisé ».
- Écris comment Atlas doit te répondre.
- Appuie sur « Enregistrer le style ».
- Dans le chat, choisis « Personnalisé » dans « Style ».

**Exemple** : « Tutoie-moi, sois direct, termine par les étapes concrètes à faire. »

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/style-personnalise.webp" alt="Capture : Écrire mon propre style" width="620">

Voir aussi : [Style de réponse](#style-reponse) · [Ton, longueur et franchise](#caractere)

<a name="theme-07_skills"></a>
## Skills et agents

<a name="skills-activer"></a>
### Trouver et activer un skill ou un agent

Un skill est une fiche de méthode, un agent est un spécialiste. Atlas n'utilise que ceux qui sont activés.

**Pourquoi ?** Ils donnent à l'IA une façon de travailler éprouvée, par exemple pour la sécurité ou les tests.

**Comment faire**

- Ouvre « Skills & agents » et choisis l'onglet « Skills » ou « Agents ».
- Cherche un mot, ou filtre la liste.
- Active ceux dont tu as besoin, ou appuie sur « Tout sélectionner ». Le bouton agit sur toute la liste filtrée, pages suivantes comprises, et son nombre est écrit dessus.
- « Annuler » remet chaque fiche comme avant.

**Exemple** : Cherche « godot » pour un projet de jeu, « seo » pour un site.

**Conseil** : Tu peux tout activer : Atlas ne prend que quelques fiches par message et n'utilise pas deux copies de la même. Une fiche importée que personne n'a relue peut quand même mal conseiller ton IA : Atlas demande donc ton accord avant d'en allumer beaucoup, et « Faire relire » te donne un premier avis. Le pack de cohérence comprend douze méthodes et quatre spécialistes sans droits d'action ; Atlas en sélectionne quelques-uns par demande et respecte leur désactivation. L'agent explicitement choisi reste prioritaire.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/skills-activer.webp" alt="Capture : Trouver et activer un skill ou un agent" width="620">

Voir aussi : [Faire relire les fiches en masse par ton IA](#relire-fiches) · [Le choix automatique des skills](#choix-automatique) · [Indexer les skills et agents](#index-skills) · [Créer un skill ou un agent dans la discussion](#creer-discussion)

<a name="relire-fiches"></a>
### Faire relire les fiches en masse par ton IA

Ton IA locale lit toutes les fiches de la liste et donne un avis sur chacune : conseillée, à vérifier ou déconseillée.

**Pourquoi ?** Une bibliothèque importée contient des milliers de fiches, souvent en anglais. Ce premier tri évite de tout lire toi-même.

**Comment faire**

- Ouvre « Skills & agents » et l'onglet « Skills » ou « Agents ».
- Cherche ou filtre si tu veux, puis appuie sur « Faire relire ». Son nombre est écrit dessus, et les fiches allumées passent en premier.
- Suis l'état et la barre, ici, en haut du chat ou dans la fenêtre noire. Si « Tout arrêter » est actif, Atlas te propose de reprendre.
- « Pause » et « Reprendre » quand tu veux. « Arrêter » vide la file et garde les avis.
- Avec « Avis de la relecture », affiche un seul avis. « Voir » donne la raison.
- « Allumer les conseillées » et « Éteindre les déconseillées » agissent d'un coup, et « Annuler » revient en arrière.

**Exemple** : Filtre « Activés », puis « Faire relire » : Atlas commence par les fiches qui te servent déjà.

**Conseil** : Des milliers de fiches demandent des heures. Le chat passe avant, et Atlas attend aussi quand tu te sers du PC si « Garder Windows fluide » le demande. Si tu fermes Atlas, la relecture reprend au démarrage suivant. En « Indépendance stricte », elle attend que tu changes de mode. Une IA peut se tromper : lis toi-même une fiche importante. Atlas repère aussi des consignes suspectes, comme cacher une action, ou un fichier cité mais absent, et ne conseille jamais ces fiches. Une fiche modifiée est à relire de nouveau. Aucun texte n'est modifié ni envoyé sur Internet.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/relire-fiches.webp" alt="Capture : Faire relire les fiches en masse par ton IA" width="620">

Voir aussi : [Trouver et activer un skill ou un agent](#skills-activer) · [Faire relire les fiches de savoir et les documents](#relire-memoire) · [Indexer les skills et agents](#index-skills) · [Importer des skills depuis GitHub](#skills-github) · [Protéger mon PC de la chaleur et du manque de mémoire](#protection-pc)

<a name="creer-discussion"></a>
### Créer un skill ou un agent dans la discussion

Écris ta demande comme à une personne. Atlas rédige la fiche, et un clic l'ajoute.

**Pourquoi ?** Tu n'as ni fichier ni formulaire à remplir.

**Comment faire**

- Écris « Crée un agent qui… » ou « Crée un skill pour… ». Tu peux demander les deux dans la même phrase.
- Déplie « Lire la fiche » pour la relire.
- Appuie sur « Ajouter à Atlas » : elle est rangée et active tout de suite.
- « Lui confier un travail », « Modifier » et « Retirer » apparaissent ensuite.
- Sous une réponse qui t'a plu, « En faire un skill » garde sa méthode en un clic.

**Exemple** : « Crée un agent qui relit mes devis et refait les calculs ».

**Conseil** : C'est ton IA locale qui écrit, même si une IA en ligne est choisie. Une petite IA écrit des fiches simples : relis-les. Si Atlas a mal compris, « Répondre avec des mots » pose la même question sans créer de fiche.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/creer-discussion.webp" alt="Capture : Créer un skill ou un agent dans la discussion" width="620">

Voir aussi : [Demander un skill ou un agent à Atlas](#demander-skill) · [Les skills, l'IA et les droits d'un agent](#creer-agent) · [Écrire soi-même un skill ou un agent](#skill-creer) · [Choisir l'agent qui fait un travail](#agent-travail)

<a name="skill-creer"></a>
### Écrire soi-même un skill ou un agent

Un formulaire pour écrire ta propre fiche, en texte simple.

**Comment faire**

- Choisis « Type » : skill pour une méthode, agent pour un spécialiste.
- « Partir d'un modèle » remplit un exemple à adapter.
- Donne un nom normal, comme « Relecture de devis » : Atlas l'écrit sans accents ni espaces.
- Dans « Ce qu'il fait, et quand l'utiliser », reprends les mots que tu emploies.
- Écris les étapes, puis appuie sur « Ajouter à Atlas ».

**Exemple** : Le modèle « Relecteur de documents » contrôle l'orthographe, les dates et les calculs.

**Conseil** : Les tests sont facultatifs : une question par ligne, puis =\> et les mots attendus. Ils servent au bouton « Améliorer » d'un skill. Écris-en au moins quatre : un sur quatre est alors mis de côté pour l'examen.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/skill-creer.webp" alt="Capture : Écrire soi-même un skill ou un agent" width="620">

Voir aussi : [Créer un skill ou un agent dans la discussion](#creer-discussion) · [Essayer une fiche avant de l'ajouter](#essayer-fiche) · [Les skills, l'IA et les droits d'un agent](#creer-agent) · [Laisser Atlas créer ses skills tout seul](#evolution-skills)

<a name="creer-agent"></a>
### Les skills, l'IA et les droits d'un agent

Un agent a en plus ses propres skills, son IA préférée et ses droits maximum.

**Pourquoi ?** Un agent qui ne fait que relire n'a pas besoin de pouvoir modifier tes fichiers.

**Comment faire**

- Ouvre la fiche avec « Modifier », ou choisis le type « Agent ».
- Coche ce qu'il a le droit de faire, au maximum.
- « Son IA » : laisse « Automatique », ou prends une IA installée. Elle sert quand tu choisis cet agent toi-même.
- « Ses skills » : jusqu'à 6, utilisés avant les autres. Un travail en suit 3 au plus.

**Exemple** : Un organisateur de photos : « Lire le dossier » et « Modifier le dossier », rien d'autre.

**Conseil** : Un agent écrit par Atlas démarre avec trois droits : lire le dossier, chercher sur Internet et lire ta mémoire locale. Les agents fournis avec Atlas n'ont pas de limite propre : ce sont les cases du travail qui comptent.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/creer-agent.webp" alt="Capture : Les skills, l'IA et les droits d'un agent" width="620">

Voir aussi : [Choisir l'agent qui fait un travail](#agent-travail) · [Ce qu'Atlas a le droit de faire](#droits-travail) · [Écrire soi-même un skill ou un agent](#skill-creer)

<a name="agent-travail"></a>
### Choisir l'agent qui fait un travail

« Qui fait le travail » choisit l'agent, dans « Confier un travail » et dans « Tâches programmées ».

**Pourquoi ?** L'agent travaille alors avec sa méthode, ses skills et son IA, au lieu d'improviser.

**Comment faire**

- Choisis ton agent dans la liste.
- Les droits qu'il n'a pas deviennent gris.
- Coche ce que tu permets cette fois, puis lance.
- Sans agent, Atlas suit tes propres skills quand ils conviennent au but.

**Exemple** : Chaque vendredi à 17 h, ton agent « organisateur » range le dossier « Téléchargements ».

**Conseil** : Un agent éteint ou supprimé ne peut plus travailler : une tâche qui l'utilise te prévient au lieu de partir.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/agent-travail.webp" alt="Capture : Choisir l'agent qui fait un travail" width="620">

Voir aussi : [Confier un travail à Atlas](#confier-travail) · [Les skills, l'IA et les droits d'un agent](#creer-agent) · [Programmer une tâche](#taches-programmees)

<a name="essayer-fiche"></a>
### Essayer une fiche avant de l'ajouter

Ton IA répond à une vraie demande avec ta fiche, sans rien enregistrer.

**Comment faire**

- Écris une demande comme tu la ferais dans la discussion.
- Appuie sur « Essayer ».
- Lis la réponse, et la phrase qui dit si Atlas choisirait cette fiche tout seul.
- Corrige, puis essaie encore.

**Exemple** : « Contrôle ce devis : 3 portes à 120 €, total 380 € » doit signaler que le total fait 360 €.

**Conseil** : Si Atlas ne choisirait pas la fiche, mets les mots de ta demande dans « Ce qu'il fait, et quand l'utiliser ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/essayer-fiche.webp" alt="Capture : Essayer une fiche avant de l'ajouter" width="620">

Voir aussi : [Écrire soi-même un skill ou un agent](#skill-creer) · [Le choix automatique des skills](#choix-automatique)

<a name="fiche-fichier"></a>
### Ajouter un skill ou un agent depuis un fichier

Choisis une fiche .md ou une archive .zip, ou glisse-la dans la fenêtre « Skills & agents ».

**Comment faire**

- Glisse le fichier n'importe où dans la fenêtre.
- Appuie sur « Voir » et lis la fiche.
- Coche-la dans la liste pour l'activer.

**Exemple** : Un fichier SKILL.md téléchargé sur GitHub.

**Conseil** : Tout arrive éteint, et les programmes d'une archive ne sont jamais copiés. Un agent venu d'un fichier ne peut ni modifier tes fichiers ni agir sur ton PC tant que tu ne l'as pas permis dans sa fiche. Un agent d'une archive n'a pas de limite propre : seules comptent les cases du travail.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/fiche-fichier.webp" alt="Capture : Ajouter un skill ou un agent depuis un fichier" width="620">

Voir aussi : [Trouver et activer un skill ou un agent](#skills-activer) · [Installer ou créer un pack](#packs) · [Importer des skills depuis GitHub](#skills-github)

<a name="evolution-skills"></a>
### Laisser Atlas créer ses skills tout seul

Atlas peut proposer de lui-même de nouveaux skills et améliorer les tiens d'après leurs tests. Chaque version est gardée.

**Comment faire**

- « Proposer » : tu valides chaque brouillon.
- « Semi-auto » : activé seulement si les tests passent.
- « Auto » : tout est activé et amélioré à l'intervalle choisi.
- La case « Studio » propose un skill après chaque projet réussi.
- L'Explorateur web en tire aussi de ses lectures, avec leurs sources.
- Appuie sur « Enregistrer ».

**Exemple** : « Semi-auto » avec une amélioration toutes les 24 heures est un bon départ.

**Conseil** : Ce réglage ne concerne pas ce que tu demandes toi-même : cela s'ajoute d'un clic. Le délai en heures ne sert qu'en mode « Auto ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/evolution-skills.webp" alt="Capture : Laisser Atlas créer ses skills tout seul" width="620">

Voir aussi : [Les variantes d'un skill](#variantes-skill) · [L'autonomie d'Atlas](#autonomie-skills) · [Demander un skill ou un agent à Atlas](#demander-skill) · [Écrire soi-même un skill ou un agent](#skill-creer) · [Apprendre sur Internet : fiches et méthodes avec leurs sources](#explorateur-fiches)

<a name="variantes-skill"></a>
### Les variantes d'un skill

Quand Atlas améliore un skill, il garde chaque essai et peut repartir de n'importe lequel.

**Pourquoi ?** Repartir toujours de la dernière version mène vite à une impasse. Un essai moyen peut ouvrir une meilleure voie.

**Comment faire**

- Donne au moins quatre tests à ton skill.
- Appuie sur « Améliorer ».
- « Variantes » montre les essais, avec leurs notes.
- « Utiliser » met une variante en service : l'ancienne fiche reste dans « Versions ».

**Exemple** : 90 % aux tests mais 20 % aux questions mises de côté : la fiche a appris ses tests par cœur. Atlas ne la met pas en service.

**Conseil** : Douze variantes au plus par skill. Si tu changes les tests ou l'IA, les anciennes notes ne se comparent plus : c'est écrit sur la variante. Avec moins de quatre tests, rien n'est mis de côté.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/variantes-skill.webp" alt="Capture : Les variantes d'un skill" width="620">

Voir aussi : [Laisser Atlas créer ses skills tout seul](#evolution-skills) · [Écrire soi-même un skill ou un agent](#skill-creer)

<a name="demander-skill"></a>
### Demander un skill ou un agent à Atlas

Décris ce qu'il doit savoir faire, et ton IA locale écrit la fiche.

**Comment faire**

- Choisis « Un agent » ou « Un skill ».
- Écris ce qu'il doit savoir faire, en une ou deux phrases.
- Appuie sur « Créer avec Atlas », puis lis la fiche.
- « Ajouter à Atlas » la range et l'active, « Modifier avant » l'ouvre dans le formulaire.

**Exemple** : « Relire mes devis, refaire les calculs et signaler les erreurs ».

**Conseil** : Rien n'est ajouté avant ton clic, et rien n'est envoyé sur Internet.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/demander-skill.webp" alt="Capture : Demander un skill ou un agent à Atlas" width="620">

Voir aussi : [Créer un skill ou un agent dans la discussion](#creer-discussion) · [Écrire soi-même un skill ou un agent](#skill-creer) · [Laisser Atlas créer ses skills tout seul](#evolution-skills)

<a name="proposer-skills-projet"></a>
### Skills conseillés pour un projet

Atlas regarde les fichiers d'un dossier et propose les skills et agents adaptés.

**Comment faire**

- Écris le chemin du dossier.
- Appuie sur « Analyser ».
- Coche ce qui t'intéresse, puis « Activer la sélection ».

**Exemple** : Un fichier project.godot fait proposer les skills de jeu Godot.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/proposer-skills-projet.webp" alt="Capture : Skills conseillés pour un projet" width="620">

Voir aussi : [Trouver et activer un skill ou un agent](#skills-activer)

<a name="choix-automatique"></a>
### Le choix automatique des skills

À chaque message, Atlas choisit seul l'agent et les skills activés les plus utiles, ou aucun.

**Comment faire**

- « Skills par message » : de 0 à 6, 3 au départ.
- « Essayer une demande » montre ce qu'Atlas choisirait, pourquoi, et les fiches proches qu'il n'a pas prises.
- Appuie sur « Bon choix » ou « Mauvais choix ». Sous une réponse, déplie « Skills et agent utilisés » pour faire pareil.
- Un second appui retire ton avis.

**Exemple** : Avec un petit modèle, mets 1 ou 2 : il a moins de texte à lire. Une toute petite IA n'en reçoit aucun choisi tout seul. Les profils spécialisés (architecture neuronale, évaluation indépendante, gestion mémoire, recherche, professeur, optimisation, diagnostic, bibliothèque, calcul distribué, énergie) sont sélectionnés sur les demandes explicites, sans droit d’action supplémentaire ni processus autonome lancé.

**Conseil** : Ton avis compte aussitôt, mais seulement pour les demandes proches. « Choisie 12 fois » ne veut pas dire « utile 12 fois » : seul ton avis compte comme une preuve. Une fiche éteinte n'est jamais rallumée.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/choix-automatique.webp" alt="Capture : Le choix automatique des skills" width="620">

Voir aussi : [Indexer les skills et agents](#index-skills) · [Trouver et activer un skill ou un agent](#skills-activer) · [Agents et skills dans le chat](#agent-chat) · [Se servir d'une toute petite IA](#petite-ia)

<a name="index-skills"></a>
### Indexer les skills et agents

Une petite IA locale lit chaque fiche pour comparer son sens à celui de ta demande.

**Pourquoi ?** Beaucoup de fiches sont en anglais. Atlas les trouve alors pour une demande en français, même sans mot commun.

**Comment faire**

- Appuie sur « Indexer les skills et agents ». La première fois, Atlas propose de télécharger « paraphrase-multilingual » (563 Mo).
- Tu peux continuer à discuter : le chat passe avant. « Pause » et « Arrêter » gardent ce qui est fait.
- Ensuite, l'index suit seul les fiches ajoutées ou modifiées.
- « Tout reconstruire » repart de zéro.

**Exemple** : « Traduis ce texte » trouve un skill dont la fiche dit seulement « translation ».

**Conseil** : Sans index, Atlas choisit par mots-clés, et cela marche déjà. Avec assez d'avis, 24 au moins, un petit réseau de neurones apprend à garder ou écarter une fiche. Il ne sert que s'il fait mieux que le choix d'origine sur des avis gardés à part. « Oublier mes avis » efface tout cela. Un index décrit les fiches : il ne rend pas ton IA plus savante.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/index-skills.webp" alt="Capture : Indexer les skills et agents" width="620">

Voir aussi : [Le choix automatique des skills](#choix-automatique) · [Trouver et activer un skill ou un agent](#skills-activer)

<a name="skills-github"></a>
### Importer des skills depuis GitHub

Atlas copie des skills publics sous licence libre. Il ne prend que les textes, jamais les programmes. « Importer depuis un dossier » accepte aussi un dossier local contenant des skills (SKILL.md) et agents (fichiers Markdown avec nom et description).

**Comment faire**

- Écris un dépôt sous la forme propriétaire/nom.
- Appuie sur « Importer / mettre à jour ».
- Coche « Mettre à jour automatiquement » et choisis le nombre de jours, si tu le veux.
- Active ensuite les skills qui t'intéressent.
- Pour un dossier local, choisis le type et le chemin, puis « Importer le dossier ». Les nouvelles fiches arrivent désactivées ; les fichiers annexes, scripts et liens sont exclus, et aucune fiche existante n'est écrasée.

**Exemple** : anthropics/skills

**Conseil** : Lis un skill avant de l'activer, ou commence par « Faire relire » : ses instructions guident ton IA.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/skills-github.webp" alt="Capture : Importer des skills depuis GitHub" width="620">

Voir aussi : [Trouver et activer un skill ou un agent](#skills-activer)

<a name="theme-08_studio"></a>
## Studio et projets

<a name="studio-projet"></a>
### Créer un programme avec le Studio

Le Studio écrit un programme, le teste, puis corrige ses erreurs tout seul.

**Pourquoi ?** Tu reçois un code qui a vraiment été lancé et testé, pas seulement écrit.

**Comment faire**

- Décris le programme dans « Cahier des charges ».
- Choisis le langage.
- « Essais » : combien de fois Atlas peut corriger, 3 au départ.
- Appuie sur « Créer, tester, corriger ».

**Exemple** : « Une bibliothèque Python qui calcule des résistances en série et en parallèle, et refuse les valeurs négatives. »

**Conseil** : Donne des exemples de résultats attendus. Docker doit être installé et ouvert.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/studio-projet.webp" alt="Capture : Créer un programme avec le Studio" width="620">

Voir aussi : [Docker, le bac à sable](#docker) · [Demander l'avis d'autres PC](#studio-options) · [Autoriser des bibliothèques externes](#studio-bibliotheques)

<a name="studio-corriger"></a>
### Corriger un code existant

Le Studio peut partir de ton code au lieu d'en créer un nouveau.

**Comment faire**

- Déplie « Corriger un code existant ou imposer mes propres tests ».
- Colle ton fichier principal.
- Colle tes tests si tu en as ; sinon, Atlas les écrit avant de corriger.
- Décris le problème dans « Cahier des charges ».

**Exemple** : « La fonction total() oublie la dernière ligne du panier. »

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/studio-corriger.webp" alt="Capture : Corriger un code existant" width="620">

Voir aussi : [Créer un programme avec le Studio](#studio-projet) · [Chercher des failles dans mon code](#labo-code)

<a name="studio-options"></a>
### Demander l'avis d'autres PC

Le Studio peut consulter les PC que tu as inscrits.

**Comment faire**

- « Consulter les PC de confiance » leur envoie le cahier des charges.
- « Autoriser aussi la revue distante » leur envoie aussi le code et les journaux de tests.

**Exemple** : Laisse les deux cases décochées si tu n'as qu'un PC.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/studio-options.webp" alt="Capture : Demander l'avis d'autres PC" width="620">

Voir aussi : [Inscrire une machine à la main](#inscrire-machine) · [La case Experts réseau](#experts-reseau)

<a name="studio-bibliotheques"></a>
### Autoriser des bibliothèques externes

Cochée, cette option laisse le programme utiliser des bibliothèques de PyPI ou npm.

**Pourquoi ?** Elles sont installées dans un espace isolé, sans toucher à ton PC.

**Comment faire**

- Coche « Autoriser les bibliothèques externes ».
- Pour une bibliothèque peu connue, écris son nom dans la liste approuvée, une par ligne.
- Appuie sur « Enregistrer les approbations ».

**Exemple** : numpy, pandas, requests, lodash et express sont déjà permis.

**Conseil** : Vérifie l'orthographe exacte : un nom presque identique peut être un paquet piégé.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/studio-bibliotheques.webp" alt="Capture : Autoriser des bibliothèques externes" width="620">

Voir aussi : [Créer un programme avec le Studio](#studio-projet) · [Docker, le bac à sable](#docker)

<a name="studio-resultats"></a>
### Retrouver un projet du Studio

Tes projets et leurs résultats de tests restent dans « Projets réalisés ».

**Comment faire**

- Choisis un projet dans la liste.
- Choisis un fichier pour le lire.
- Appuie sur « Télécharger le projet » pour tout récupérer, dans un dossier ou une seule archive.

**Exemple** : « Arrêter le projet » stoppe un travail en cours. Si les tests ont déjà été figés, « Reprendre dans une copie » relance le dernier code et les mêmes tests dans un nouveau projet ; l'original est intact et aucun avis distant n'est réautorisé. Sélectionne une IA locale. Le Studio sert à créer et éprouver un programme isolé ; « Confier un travail » agit sur un dossier réel avec les droits autorisés, et conserve sa propre reprise et son journal.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/studio-resultats.webp" alt="Capture : Retrouver un projet du Studio" width="620">

Voir aussi : [Créer un programme avec le Studio](#studio-projet) · [Télécharger un fichier, compressé ou non](#telecharger)

<a name="docker"></a>
### Docker, le bac à sable

Docker lance le code dans une boîte isolée, sans Internet ni accès à tes fichiers.

**Pourquoi ?** Un programme mal écrit ne peut pas abîmer ton PC.

**Comment faire**

- Installe-le avec « Tout installer » ou « Vérifier & réparer » : Atlas active WSL 2, installe Docker Desktop et le démarre.
- Redémarre Windows si on te le demande : Atlas termine seul ensuite.
- Accepte le contrat de Docker à son premier lancement.
- Dans le Studio, appuie sur « Vérifier Docker & image ».

**Exemple** : Sans Docker, le chat marche normalement. Seuls le Studio, « Exécuter » et les exercices de code sont bloqués.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/docker.webp" alt="Capture : Docker, le bac à sable" width="620">

Voir aussi : [Docker Desktop : l'installation pas à pas](#docker-desktop) · [Docker ne démarre pas : les pannes courantes](#docker-pannes) · [Tout installer en une fois](#tout-installer) · [Créer un programme avec le Studio](#studio-projet)

<a name="projet-reglages"></a>
### Créer et régler un projet

Un projet regroupe des conversations qui partagent les mêmes consignes et les mêmes fichiers.

**Comment faire**

- Appuie sur le dossier « + » à côté de « Projets ».
- Donne un nom et une description.
- Écris les « Instructions » : elles s'ajoutent à chaque conversation du projet.
- Choisis un modèle, un mode, Internet ou un agent, ou laisse « Comme d'habitude ».
- Appuie sur « Enregistrer ».

**Exemple** : Projet « Mon jeu vidéo », instructions « Réponds en C# pour Unity, avec du code complet ».

**Conseil** : Le menu « Projet », en haut du chat, déplace une conversation dans un projet.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/projet-reglages.webp" alt="Capture : Créer et régler un projet" width="620">

Voir aussi : [Ajouter des fichiers à un projet](#projet-fichiers) · [La mémoire d'un projet](#projet-memoire) · [Exporter, importer ou archiver un projet](#projet-exporter)

<a name="projet-fichiers"></a>
### Ajouter des fichiers à un projet

Atlas lit les fichiers du projet et donne au modèle les passages utiles à chaque question.

**Comment faire**

- Ouvre le projet.
- Dans « Connaissances du projet », appuie sur « Ajouter des fichiers ».
- La barre de recherche fouille les conversations du projet.

**Exemple** : Ajoute le règlement d'un concours, puis demande « Quelle est la date limite ? ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/projet-fichiers.webp" alt="Capture : Ajouter des fichiers à un projet" width="620">

Voir aussi : [Créer et régler un projet](#projet-reglages) · [Importer des documents](#importer-documents)

<a name="projet-memoire"></a>
### La mémoire d'un projet

Atlas tient à jour un résumé des décisions prises dans le projet.

**Comment faire**

- Lis le résumé dans « Mémoire du projet ».
- Corrige-le si besoin, puis appuie sur « Enregistrer ».
- « Mettre à jour avec Atlas » le réécrit tout de suite.

**Exemple** : « Moteur choisi : Unity. Style : pixel art. »

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/projet-memoire.webp" alt="Capture : La mémoire d'un projet" width="620">

Voir aussi : [Créer et régler un projet](#projet-reglages)

<a name="projet-exporter"></a>
### Exporter, importer ou archiver un projet

Un projet entier tient dans un fichier .zip, que tu peux garder ou ouvrir sur un autre PC.

**Comment faire**

- Ouvre le projet et appuie sur « Exporter (.zip) ».
- Sur l'autre PC, appuie sur « Importer un projet » à côté de « Projets ».
- « Archiver » range le projet sans le supprimer.

**Exemple** : Exporte ton projet avant de le supprimer.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/projet-exporter.webp" alt="Capture : Exporter, importer ou archiver un projet" width="264">

Voir aussi : [Sauvegarder mes données](#sauvegarder) · [Créer et régler un projet](#projet-reglages)

<a name="theme-08b_pcb"></a>
## Atelier PCB

<a name="atelier-pcb"></a>
### Créer une carte électronique

L'Atelier PCB va de l'idée au fichier pour le fabricant : ton IA locale décrit le circuit, puis KiCad dessine le schéma, trace les pistes et contrôle la carte.

**Pourquoi ?** Une IA qui discute sait seulement parler d'un circuit. Ici, chaque dessin sort d'un vrai logiciel d'électronique, qui refuse les erreurs qu'il connaît.

**Comment faire**

- Ouvre « Assistant », puis « Atelier PCB ».
- Décris ton circuit et appuie sur « Préparer le circuit », ou choisis un circuit modèle et appuie sur « Ouvrir ce modèle ».
- Relis les composants et les fils.
- Appuie sur « Simuler », puis sur « Fabriquer la carte ».

**Exemple** : Tu peux aussi tout faire sans ouvrir l'atelier : écris « crée-moi un PCB qui fait clignoter une LED » dans la discussion.

**Conseil** : Reste simple. Une petite IA réussit mieux dix composants que cinquante. Les circuits modèles sont essayés avec KiCad avant chaque version d'Atlas : ce sont les plus sûrs.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/atelier-pcb.webp" alt="Capture : Créer une carte électronique" width="620">

Voir aussi : [Créer un PCB dans la discussion](#pcb-discussion) · [Installer KiCad](#installer-kicad) · [Partir d'une photo ou d'un dessin de schéma](#pcb-image) · [Corriger un circuit](#pcb-corriger) · [Simuler un circuit](#pcb-simulation) · [Obtenir les fichiers Gerber](#pcb-gerber)

<a name="pcb-discussion"></a>
### Créer un PCB dans la discussion

Demande ton circuit comme à une personne. Atlas le décrit, le simule et fait la carte dans sa réponse, étape par étape.

**Pourquoi ?** Tu restes dans la conversation. Tu vois le circuit marcher, tu demandes un changement, et tout est refait.

**Comment faire**

- Écris ce que le circuit doit faire et comment il est alimenté. Tu peux joindre l'image d'un schéma.
- Regarde les trois étapes avancer : circuit, simulation, carte.
- Pour changer quelque chose, écris-le : « ajoute un interrupteur », « passe en 12 V ».
- Télécharge les fichiers sous la carte.

**Exemple** : « Crée un PCB avec un ESP32 qui commande un relais », puis « ajoute un capteur DHT11 ».

**Conseil** : « Annuler ce changement » rend la version d'avant. « Répondre seulement avec des mots » pose la question à ton IA, sans circuit. Le circuit est aussi rangé dans l'Atelier PCB. Une conversation éphémère ne garde rien : elle propose seulement le bouton de l'atelier.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/pcb-discussion.webp" alt="Capture : Créer un PCB dans la discussion" width="620">

Voir aussi : [Créer une carte électronique](#atelier-pcb) · [Simuler un circuit](#pcb-simulation) · [Essayer un vrai programme Arduino, Pico ou ESP32](#pcb-programme) · [Corriger un circuit](#pcb-corriger)

<a name="installer-kicad"></a>
### Installer KiCad

KiCad est un logiciel libre et gratuit pour dessiner des cartes. Atlas s'en sert pour le schéma, la carte, les contrôles et la simulation.

**Pourquoi ?** Sans KiCad, tu peux préparer et corriger un circuit, mais ni le simuler ni le fabriquer.

**Comment faire**

- L'installeur d'Atlas l'ajoute si sa case « KiCad » reste cochée.
- Sinon, appuie sur « Installer KiCad » ici, ou passe par « Tout installer ».
- Attends la fin du téléchargement, 1 Go.
- Réponds « Oui » quand Windows demande l'autorisation.
- Atlas télécharge ensuite le traceur de pistes, Freerouting, 123 Mo.

**Exemple** : Si tu as déjà KiCad 9 ou une version plus récente, Atlas la trouve tout seul.

**Conseil** : Garde 11 Go libres sur le disque de Windows. Si le téléchargement échoue, Atlas écrit la raison : appuie de nouveau sur « Installer KiCad ». Pour retirer KiCad, passe par la désinstallation d'Atlas ou par les Paramètres de Windows.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/installer-kicad.webp" alt="Capture : Installer KiCad" width="620">

Voir aussi : [Créer une carte électronique](#atelier-pcb) · [Un téléchargement échoue](#telechargement-bloque) · [Désinstaller Atlas](#desinstaller)

<a name="pcb-image"></a>
### Partir d'une photo ou d'un dessin de schéma

Une IA qui voit regarde ton image et en recopie les composants et les fils. Le résultat est un brouillon, jamais une copie sûre.

**Pourquoi ?** C'est plus rapide que tout écrire, à condition de vérifier.

**Comment faire**

- Appuie sur « Partir d'une image » et choisis le fichier.
- Appuie sur « Préparer le circuit ».
- Compare chaque composant et chaque fil avec ton image, affichée à côté.
- Corrige, puis coche « J'ai comparé chaque composant et chaque fil avec mon image ».

**Exemple** : Un schéma simple, dessiné droit et bien éclairé, avec des repères lisibles : R1, C1, U1.

**Conseil** : Tant que la case n'est pas cochée, Atlas ne fabrique pas la carte. La photo d'une carte déjà faite ne suffit pas : on n'y voit pas les pistes cachées.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/pcb-image.webp" alt="Capture : Partir d'une photo ou d'un dessin de schéma" width="620">

Voir aussi : [Créer une carte électronique](#atelier-pcb) · [Corriger un circuit](#pcb-corriger) · [Faire lire une image à Atlas](#images-vision)

<a name="pcb-corriger"></a>
### Corriger un circuit

Un circuit est une liste de composants et une liste de fils. Chaque fil relie des broches écrites « repère.broche » : R1.2 est la broche 2 de R1.

**Pourquoi ?** C'est ici que tu vérifies le travail de l'IA, avant tout dessin.

**Comment faire**

- Ouvre un circuit dans « Mes circuits ».
- Déplie « Composants » ou « Fils » et change une ligne.
- Appuie sur « Enregistrer » : Atlas refait ses vérifications.
- Tu peux aussi écrire un changement, puis appuyer sur « Demander ».

**Exemple** : « Ajoute un interrupteur sur l'alimentation ». Si l'IA n'y arrive pas, ton circuit reste tel quel.

**Conseil** : Écris le courant d'un fil s'il dépasse 0,5 A : Atlas élargit alors la piste. GND est le nom de la masse. « Fiches utiles pour ce circuit » donne les règles de conception, avec leurs sources : ton IA les reçoit aussi.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/pcb-corriger.webp" alt="Capture : Corriger un circuit" width="620">

Voir aussi : [Trouver un composant parmi les 20 000 de KiCad](#pcb-bibliotheque) · [Créer une carte électronique](#atelier-pcb) · [Simuler un circuit](#pcb-simulation)

<a name="pcb-bibliotheque"></a>
### Trouver un composant parmi les 20 000 de KiCad

Atlas connaît bien une soixantaine de composants. Les bibliothèques de KiCad en ajoutent plus de 20 000 : puces, capteurs, connecteurs, modules.

**Pourquoi ?** Ton projet a souvent besoin d'une pièce précise. Atlas la prend dans KiCad, avec son symbole et son empreinte, au lieu de l'inventer.

**Comment faire**

- Ouvre un circuit et déplie « Composants ».
- Écris une référence ou un usage, puis appuie sur « Chercher ».
- Appuie sur « Ajouter ». S'il y a plusieurs boîtiers, choisis celui que tu achètes, puis « Poser ».
- Relie ses broches dans « Fils », puis appuie sur « Enregistrer ».

**Exemple** : Tu peux aussi écrire la référence dans ta demande : « un PCB avec un ESP32 et un BME280 ». Atlas la cherche dans KiCad et donne ses vraies broches à ton IA.

**Conseil** : Ouvre toujours la notice. Pour ces composants, Atlas vérifie que chaque broche a sa pastille, et refuse une tension plus haute que celles citées par KiCad. Il ne les simule pas et ne connaît pas leurs autres limites. Les composants faits pour le secteur ne sont pas proposés.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/pcb-bibliotheque.webp" alt="Capture : Trouver un composant parmi les 20 000 de KiCad" width="620">

Voir aussi : [Corriger un circuit](#pcb-corriger) · [Créer une carte électronique](#atelier-pcb) · [Circuits en 230 V ou avec une batterie au lithium](#pcb-danger)

<a name="pcb-catalogue"></a>
### Télécharger le catalogue du commerce

Ce catalogue facultatif donne plus de 600 000 composants que le fabricant JLCPCB a vraiment en stock, avec leur prix et leur notice.

**Pourquoi ?** Tu vérifies qu'une pièce se trouve encore, ce qu'elle coûte, et tu ouvres sa notice en un clic.

**Comment faire**

- Appuie sur « Télécharger le catalogue » : 520 Mo, une seule fois.
- Écris une référence, un code comme C92489, ou un usage comme « capteur de pression ».
- Appuie sur « Chercher », puis ouvre la notice ou la page de la pièce.

**Exemple** : « résistance 10k 0603 » donne d'abord les modèles les plus disponibles.

**Conseil** : Les prix sont en dollars et le stock change chaque jour : appuie sur « Mettre à jour » avant d'acheter. La recherche se fait sur ton PC, rien ne part sur Internet. Une référence du catalogue sert à acheter ; pour la poser sur une carte, cherche-la aussi dans les bibliothèques de KiCad.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/pcb-catalogue.webp" alt="Capture : Télécharger le catalogue du commerce" width="620">

Voir aussi : [Trouver les pièces de ta carte et leur prix](#pcb-acheter) · [Trouver un composant parmi les 20 000 de KiCad](#pcb-bibliotheque)

<a name="pcb-acheter"></a>
### Trouver les pièces de ta carte et leur prix

« Composants à acheter » donne la liste des pièces du circuit. Avec le catalogue du commerce, chaque ligne reçoit une référence en stock et un prix.

**Pourquoi ?** Une carte ne sert à rien si une pièce est introuvable ou a le mauvais boîtier.

**Comment faire**

- Ouvre un circuit et descends à « Composants à acheter ».
- Appuie sur « Proposer les références ».
- Vérifie chaque ligne, puis « Changer » pour en choisir une autre.
- Fabrique la carte : la liste Excel contient tes choix.

**Exemple** : Le modèle « ESP32 et DHT11 » coûtait environ 6 dollars de composants le 26 décembre 2026.

**Conseil** : Atlas compare le boîtier quand il le peut, et te demande de comparer les dimensions sinon. Vérifie aussi la tension : un condensateur doit supporter au moins une fois et demie celle du circuit. Il ne lit pas la notice à ta place et ne commande rien. Le fichier « Références pour le montage » se donne à JLCPCB si tu veux qu'il soude les pièces : vérifie le sens de chaque puce sur leur aperçu.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/pcb-acheter.webp" alt="Capture : Trouver les pièces de ta carte et leur prix" width="620">

Voir aussi : [Télécharger le catalogue du commerce](#pcb-catalogue) · [Obtenir les fichiers Gerber](#pcb-gerber)

<a name="pcb-simulation"></a>
### Simuler un circuit

La simulation montre le circuit en marche : la LED s'allume, le relais colle, le moteur tourne. Atlas dit aussi ce qui se passe avec des mots.

**Pourquoi ?** Une LED sans bonne résistance ou une résistance trop chaude se voit avant d'acheter quoi que ce soit.

**Comment faire**

- Appuie sur « Simuler » (« Simuler sans programme » s'il y a un Arduino). Atlas choisit un essai utile : un bouton est appuyé un moment, la nuit tombe, une sortie clignote.
- Change un réglage : le calcul est refait.
- Fais glisser le curseur pour choisir un moment.
- Déplie « Courbes » ou « Tensions et courants » pour les valeurs.

**Exemple** : Sans programme, tu décides si une sortie de la carte est à 1, à 0 ou clignote. Atlas te dit ce que la carte lit sur ses entrées, et si un courant est trop fort pour une broche.

**Conseil** : Atlas sait exécuter le programme d'un Arduino Uno, d'un Nano, d'un ATmega328P, d'un Raspberry Pi Pico ou d'un ESP32 : ouvre « Programme de la carte ». Pas encore celui d'un ESP32-S3, d'un ESP32-C3, d'un ESP8266 ou d'un grand Raspberry Pi. Les capteurs qui envoient des messages, comme le DHT11, ne répondent pas. Il écrit ce qu'il a laissé de côté. Pour un moteur, indique son courant en mA. Un bon résultat encourage, mais ne remplace pas un essai réel.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/pcb-simulation.webp" alt="Capture : Simuler un circuit" width="620">

Voir aussi : [Une simulation avec des pièces comme en vrai](#pcb-realiste) · [Essayer un vrai programme Arduino, Pico ou ESP32](#pcb-programme) · [Corriger un circuit](#pcb-corriger) · [Obtenir les fichiers Gerber](#pcb-gerber)

<a name="pcb-realiste"></a>
### Une simulation avec des pièces comme en vrai

Après « Simuler », Atlas refait l'essai jusqu'à 6 fois avec des pièces un peu différentes. Il dit si le circuit marche toujours, et ce qui change sinon.

**Pourquoi ?** Une résistance marquée 10k ne fait jamais exactement 10k, et un condensateur chimique peut s'écarter de 20 %. Un circuit réglé trop juste marche une fois sur deux.

**Comment faire**

- Appuie sur « Simuler » et lis « Avec des pièces comme en vrai ».
- Choisis ce qui alimente la carte : bloc stable, port USB, pile neuve ou presque vide, batterie.
- Lis les alertes : une pile qui s'écroule, un transistor qui prend un coup de tension.

**Exemple** : Enlève la diode en parallèle d'un relais. Atlas écrit que le transistor reçoit plus de 50 V à la coupure, alors qu'il en supporte 45.

**Conseil** : Un moteur demande environ 5 fois son courant au démarrage, et Atlas en tient compte. Ces essais couvrent les tolérances habituelles, une alimentation à 5 % près et de 5 à 45 °C. Ils ne remplacent pas un essai réel : les parasites, les fils et les soudures ne sont pas simulés. Avec un vrai programme de carte, l'essai se fait une seule fois, avec les valeurs écrites.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/pcb-realiste.webp" alt="Capture : Une simulation avec des pièces comme en vrai" width="620">

Voir aussi : [Simuler un circuit](#pcb-simulation) · [Essayer un vrai programme Arduino, Pico ou ESP32](#pcb-programme) · [Obtenir les fichiers Gerber](#pcb-gerber)

<a name="pcb-programme"></a>
### Essayer un vrai programme Arduino, Pico ou ESP32

Atlas exécute le vrai programme de ton Arduino Uno, de ton Nano, de ton ATmega328P, de ton Raspberry Pi Pico ou de ton ESP32, relié au circuit simulé. Le programme lit les boutons et les capteurs, et ses sorties commandent les LED, les relais et les moteurs.

**Pourquoi ?** Tu vois si le programme et le circuit vont ensemble avant d'acheter ou de souder quoi que ce soit.

**Comment faire**

- Ouvre un circuit qui contient une de ces cartes et déplie « Programme de la carte ».
- La première fois, appuie sur « Installer les outils d'Arduino » (60 Mo à télécharger, 250 Mo sur le disque) ou « Installer les outils du Pico » (140 Mo, puis 600 Mo) ou « Installer les outils de l'ESP32 » (514 Mo, puis 1,7 Go).
- Écris ton programme, garde celui de départ, ou dis à ton IA ce qu'il doit faire et appuie sur « Demander à l'IA ».
- Appuie sur « Essayer le programme » : l'animation, les phrases et la console série montrent le résultat.

**Exemple** : « La LED s'allume quand il fait sombre ». Après l'essai, Atlas écrit ce qu'il a constaté : « D1 s'allume quand il fait sombre ou quand SW1 est appuyé ».

**Conseil** : S'il y a une erreur, Atlas donne la ligne et la cause en français. S'il manque un fichier dans les outils, Atlas dit que ton programme n'est pas en cause et le bouton « Installer » revient. « Enregistrer en .ino » donne le fichier à ouvrir dans le logiciel Arduino pour l'envoyer à ta vraie carte. L'essai montre quelques secondes de la vie du circuit ; le calcul prend jusqu'à une minute pour un Pico, et jusqu'à deux pour un ESP32 dont le programme tourne sans « delay ». Le Pico et l'ESP32 se programment ici en langage Arduino, pas en MicroPython, sans Wi-Fi ni Bluetooth. Sur un ESP32, analogRead va de 0 à 4095, et millis() retarde d'environ 2 %. Les capteurs et les écrans qui parlent en I2C, SPI ou 1-Wire ne répondent pas, et seules les bibliothèques livrées avec Arduino sont acceptées : EEPROM, HID, SPI, SoftwareSerial et Wire (SPI et Wire pour le Pico ; EEPROM, SPI et Wire pour l'ESP32). Dans la discussion, « change le programme pour que… » marche aussi.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/pcb-programme.webp" alt="Capture : Essayer un vrai programme Arduino, Pico ou ESP32" width="620">

Voir aussi : [Simuler un circuit](#pcb-simulation) · [Créer un PCB dans la discussion](#pcb-discussion) · [Corriger un circuit](#pcb-corriger)

<a name="pcb-gerber"></a>
### Obtenir les fichiers Gerber

« Fabriquer la carte » place les composants, trace les pistes, contrôle tout, puis prépare le ZIP Gerber que demande un fabricant.

**Pourquoi ?** Les fichiers Gerber sont le langage commun des fabricants de cartes : une couche par fichier, et les trous à part.

**Comment faire**

- Appuie sur « Fabriquer la carte » et attends, de quelques secondes à quelques minutes.
- Regarde le schéma, les pistes et la carte en 3D.
- Appuie sur « Télécharger » à côté de « Gerber pour le fabricant ».
- « Tout enregistrer dans Documents » garde aussi le projet KiCad.

**Exemple** : Sur le site du fabricant, envoie le ZIP, garde 2 couches et 1,6 mm d'épaisseur, puis compare son aperçu avec celui d'Atlas.

**Conseil** : S'il reste une erreur, Atlas l'affiche et ne donne pas de Gerber. Commande d'abord la plus petite quantité, et essaie une carte avant de compter dessus. Atlas ne commande rien et n'envoie rien.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/pcb-gerber.webp" alt="Capture : Obtenir les fichiers Gerber" width="620">

Voir aussi : [Circuits en 230 V ou avec une batterie au lithium](#pcb-danger) · [Simuler un circuit](#pcb-simulation) · [Installer KiCad](#installer-kicad)

<a name="pcb-danger"></a>
### Circuits en 230 V ou avec une batterie au lithium

Atlas refuse une carte alimentée par la prise de courant ou au-dessus de 60 V : pas de carte, pas de fichier Gerber. Si ton circuit parle seulement du secteur ou d'une batterie au lithium, il affiche un avertissement et attend ton accord.

**Pourquoi ?** Le 230 V peut tuer et une batterie au lithium peut prendre feu. KiCad et Atlas ne vérifient ni les distances d'isolement ni les normes.

**Comment faire**

- Lis le message rouge ou l'avertissement en haut du circuit.
- Remplace le secteur par un bloc d'alimentation du commerce, en basse tension.
- Pour le lithium, prends une batterie protégée et un module de charge du commerce.

**Exemple** : Si une puce reçoit trop de volts, si un régulateur doit fournir trop de courant ou si un composant n'est relié que d'un côté, Atlas bloque aussi la carte et dit pourquoi. Pour une lampe pilotée, garde la carte en 5 V et commande un module relais du commerce, déjà isolé.

**Conseil** : Appuyer sur « J'ai lu et compris le risque » débloque les fichiers, mais ne rend pas la carte sûre. Fais-la vérifier par une personne du métier. Une carte faite avec une version d'Atlas plus ancienne que la 0.47.2 est contrôlée de nouveau à l'ouverture : si elle passe en « À corriger », ne la commande pas.

Voir aussi : [Obtenir les fichiers Gerber](#pcb-gerber) · [Créer une carte électronique](#atelier-pcb)

<a name="theme-08c_savoir"></a>
## Savoir en électronique

<a name="savoir-technique"></a>
### Trouver une panne avec le Savoir technique

« Savoir technique » contient des fiches de panne, de mesure, de remplacement et de conception de circuits, avec leurs sources. Atlas les consulte aussi dans le chat, seulement quand ta question parle d'une panne ou d'électronique.

**Pourquoi ?** Une petite IA se trompe vite sur une valeur. Avec la bonne fiche sous les yeux, elle suit la bonne méthode et te donne les liens pour vérifier.

**Comment faire**

- Pose ta question dans le chat, avec l'appareil et la panne.
- Nomme l'appareil : « mon iPhone ne charge plus » trouve la bonne fiche.
- Lis d'abord l'encadré rouge « Danger », s'il y en a un.
- Sous la réponse, regarde « Savoir technique consulté » : les fiches et leurs liens.
- Pour chercher toi-même, ouvre « Assistant », puis « Savoir technique », et écris l'appareil et la panne.
- « En parler à Atlas » prépare une question sur la fiche.

**Exemple** : « Quelle résistance pour une LED bleue en 5 V ? » donne la formule et les valeurs. « Ma PS4 clignote en bleu puis s'éteint » ouvre la fiche de la lumière bleue, avec les causes à vérifier dans l'ordre.

**Conseil** : Lis toujours l'encadré rouge avant d'ouvrir un appareil. Le 220 V et un condensateur chargé peuvent tuer, même prise débranchée. Dans le doute, confie l'appareil à un professionnel. Décoche « Consulter ce savoir dans les discussions » si tu préfères une réponse sans fiches.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/savoir-technique.webp" alt="Capture : Trouver une panne avec le Savoir technique" width="620">

Voir aussi : [Dépanner une console pas à pas](#diagnostic-console) · [Télécharger une bibliothèque de réparation](#savoir-bibliotheques) · [Des sites d'électronique à faire apprendre](#savoir-sites) · [Créer une carte électronique](#atelier-pcb)

<a name="diagnostic-console"></a>
### Dépanner une console pas à pas

Atlas pose une question à la fois et s'arrête sur la pièce à contrôler. Il connaît les PlayStation 2 à 5, les Xbox 360, One et Series, la Switch, la 3DS, la Steam Deck, les manettes et les consoles à cartouches ou à disques.

**Pourquoi ?** On commence par ce qui ne coûte rien, comme le câble ou la prise, avant de démonter ou d'acheter une pièce.

**Comment faire**

- Ouvre « Savoir technique » et descends à « Diagnostic pas à pas ».
- Choisis ton appareil.
- Réponds, ou écris ta mesure et appuie sur « Valider » : Atlas choisit la suite.
- « Revenir » change ta dernière réponse.
- « En parler à Atlas » prépare un message avec tout ce que tu as vérifié.

**Exemple** : Switch qui ne charge pas : tu écris 5 V au testeur USB-C, et Atlas désigne le port ou la puce M92T36.

**Conseil** : Aucune IA ne sert ici : tout vient des fiches, avec leurs sources. C'est une piste sérieuse, pas une certitude. Tes réponses restent sur ce PC : tu peux reprendre le lendemain. Un trait orange veut dire « soudure fine, atelier conseillé ». Un trait rouge veut dire « arrête-toi là ». Dans le chat, le bouton « Diagnostic pas à pas » apparaît sous la réponse quand la panne a son diagnostic.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/diagnostic-console.webp" alt="Capture : Dépanner une console pas à pas" width="620">

Voir aussi : [Trouver une panne avec le Savoir technique](#savoir-technique) · [Télécharger une bibliothèque de réparation](#savoir-bibliotheques)

<a name="savoir-bibliotheques"></a>
### Télécharger une bibliothèque de réparation

Une bibliothèque est la copie complète d'un grand site de réparation ou d'électronique. Atlas la lit ensuite sans Internet.

**Pourquoi ?** Les fiches couvrent les pannes fréquentes. Les bibliothèques ajoutent des centaines de milliers de pages : démontages pas à pas et réponses d'ingénieurs.

**Comment faire**

- Ouvre « Savoir technique », partie « Bibliothèques à télécharger ».
- Appuie sur « Télécharger ». iFixit en français est un bon début.
- Laisse Atlas ouvert. « Mettre en pause » garde ce qui est déjà là, « Reprendre » continue.
- Quand elle est « Prête », pose ta question dans le chat : les pages utilisées sont en bas de la réponse.

**Exemple** : Avec « Electronics Stack Exchange », en anglais, demande « pourquoi mon régulateur chauffe ». Ton IA traduit les mots cherchés et te répond en français.

**Conseil** : Compte de 20 Mo à 4,3 Go par bibliothèque, plus 1 Go libre. Les pages sont écrites par des internautes : recoupe avant une réparation chère ou risquée. « Supprimer » rend la place tout de suite.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/savoir-bibliotheques.webp" alt="Capture : Télécharger une bibliothèque de réparation" width="620">

Voir aussi : [Trouver une panne avec le Savoir technique](#savoir-technique) · [Des sites d'électronique à faire apprendre](#savoir-sites) · [Un téléchargement échoue](#telechargement-bloque)

<a name="savoir-sites"></a>
### Des sites d'électronique à faire apprendre

Une liste de sites et de forums utiles, dans plusieurs langues, avec un bouton pour les faire apprendre à Atlas.

**Pourquoi ?** Les meilleurs dépannages sont souvent dans une autre langue. Atlas lit la page et écrit ses fiches en français.

**Comment faire**

- Ouvre « Savoir technique » et descends à « Sites à connaître ».
- Clique sur un nom pour ouvrir le site.
- « Apprendre » ouvre « Apprendre un site » avec l'adresse déjà remplie.
- Écris ce que tu veux retenir, puis démarre.

**Exemple** : Pour une console rétro, choisis « ConsoleMods » et écris « pannes de la Mega Drive ».

**Conseil** : Un forum entier est très long à lire. Donne un thème précis, ou l'adresse d'une rubrique. Certains sites refusent d'être lus par un programme : Atlas te le dit et s'arrête.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/savoir-sites.webp" alt="Capture : Des sites d'électronique à faire apprendre" width="620">

Voir aussi : [Trouver une panne avec le Savoir technique](#savoir-technique) · [Télécharger une bibliothèque de réparation](#savoir-bibliotheques) · [Apprendre un site entier](#apprendre-site)

<a name="theme-09_web"></a>
## Explorateur et apprentissage web

<a name="apprendre-site"></a>
### Apprendre un site entier

Tu colles un lien, et Atlas lit tout ce site : rubriques, discussions, tutoriels, cours, PDF, schémas et photos. Il n'ouvre jamais un autre site.

**Pourquoi ?** Il en tire des fiches de savoir-faire (pannes, causes, mesures, solutions, méthodes) dès les premières pages. La première fiche est disponible pendant la lecture ; les suivantes par lots de cinq pages ou après environ une minute d'attente, lors de la prochaine étape. Le chat peut déjà les utiliser. Les fiches intermédiaires sont remplacées seulement quand la consolidation finale a réussi.

**Comment faire**

- Ouvre « Apprendre un site », dans « Apprentissage ».
- Colle l'adresse du site.
- Écris ce que tu veux savoir faire, si tu as un but précis : ces pages passent en premier.
- « Seulement cette partie du site » limite la lecture à la rubrique de ton lien.
- Appuie sur « Apprendre ce site ».

**Exemple** : Un forum d'électronique, avec « Dépanner des alimentations ».

**Conseil** : Sur un site immense, colle le lien d'une rubrique et choisis « Seulement cette partie du site ». La lecture attend quand tu te sers du PC : voir « Choisir quand Atlas apprend ». Une fiche peut contenir une erreur : les sources sont en bas, vérifie avant de toucher au 230 V.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/apprendre-site.webp" alt="Capture : Apprendre un site entier" width="620">

Voir aussi : [Suivre la lecture d'un site](#apprendre-site-suivi) · [Régler la lecture des sites](#apprendre-site-reglages) · [Garder Windows fluide](#windows-fluide) · [Lancer une exploration](#explorateur-lancer) · [La veille automatique (Apprentissage web)](#veille)

<a name="apprendre-site-suivi"></a>
### Suivre la lecture d'un site

« Mes sites » montre les pages apprises, le temps restant et les fiches disponibles au fur et à mesure, marquées « en cours de lecture », puis la conclusion.

**Pourquoi ?** Une page prend souvent 30 à 60 secondes : un gros forum demande plusieurs heures. Le chat passe toujours avant.

**Comment faire**

- « Mettre en pause » garde tout ; « Reprendre » continue à la page suivante.
- « Faire les fiches maintenant » conclut avec ce qui est déjà lu.
- « Continuer » lit la suite quand la limite de pages est atteinte.
- « Chercher les nouveautés » repasse dans les rubriques d'un site terminé.
- « Oublier ce site » efface ses notes et ses fiches.

**Exemple** : Tu fermes Atlas le soir : le lendemain, la lecture repart toute seule où elle s'était arrêtée.

**Conseil** : Les thèmes des fiches, y compris celles reçues des PC autorisés, orientent automatiquement ACEE, DNGE et ANRE si l'intelligence évolutive et son programme web sont actifs. Seules les matières ayant des exercices vérifiables sont entraînées par cette voie ; le texte d'une fiche n'est pas une réponse d'examen. « Dernières pages ouvertes » dit pourquoi une page n'a pas été gardée : réservée aux membres, refusée aux robots, déjà vue ou sans information.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/apprendre-site-suivi.webp" alt="Capture : Suivre la lecture d'un site" width="620">

Voir aussi : [Apprendre un site entier](#apprendre-site) · [Régler la lecture des sites](#apprendre-site-reglages) · [Retrouver, modifier ou supprimer une note](#filtrer-notes)

<a name="apprendre-site-reglages"></a>
### Régler la lecture des sites

Ces réglages fixent la quantité de pages, les images et les heures de travail.

**Comment faire**

- « Pages à apprendre par site » : 1 000 au départ, 50 000 au maximum. Chaque page est lue et gardée en entier.
- « Regarder aussi les schémas et les photos » demande une IA locale qui voit.
- Choisis les heures de travail.
- Appuie sur « Enregistrer les réglages ».

**Exemple** : De 23 h à 7 h, pour qu'il lise pendant la nuit.

**Conseil** : Les horaires valent aussi pour un site en cours. Sans IA qui voit, les images attendent : installe-la, puis appuie sur « Reprendre » ou « Chercher les nouveautés ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/apprendre-site-reglages.webp" alt="Capture : Régler la lecture des sites" width="620">

Voir aussi : [Apprendre un site entier](#apprendre-site) · [Suivre la lecture d'un site](#apprendre-site-suivi) · [Joindre un fichier ou une image](#joindre-fichier)

<a name="explorateur-lancer"></a>
### Lancer une exploration

Ton IA locale cherche sur le web, lit des pages, note l'adresse de chaque source, puis écrit une fiche.

**Comment faire**

- Ouvre « Explorateur web ».
- Écris un sujet, ou laisse vide pour suivre tes objectifs.
- Appuie sur « Partir ».
- « Stop » arrête tout.

**Exemple** : « Les bases de données pour débutants. »

**Conseil** : Il cherche sur tout le web. Pour lire un site précis sans en sortir, utilise « Apprendre un site ». Il ne fait que lire : ni compte, ni achat, ni publication. Une page peut se tromper, vérifie ce qui est important.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/explorateur-lancer.webp" alt="Capture : Lancer une exploration" width="620">

Voir aussi : [Apprendre sur Internet : fiches et méthodes avec leurs sources](#explorateur-fiches) · [Explorer régulièrement](#explorateur-horaires) · [Les sites permis et interdits](#explorateur-sites) · [Apprendre un site entier](#apprendre-site) · [La veille automatique (Apprentissage web)](#veille)

<a name="explorateur-fiches"></a>
### Apprendre sur Internet : fiches et méthodes avec leurs sources

Après une exploration, Atlas écrit une fiche où chaque point cite sa page. S'il trouve une vraie méthode, il en fait aussi un skill.

**Pourquoi ?** Une IA peut inventer. Ici, un point sans page qui le dit, ou avec un nombre absent de cette page, est retiré.

**Comment faire**

- Écris dans le chat « Apprends sur Internet comment… », ou lance une exploration.
- Lis le résultat dans « Explorateur web », partie « Journal ».
- « Après une exploration » choisit ce qu'Atlas écrit : fiche et skill, fiche seule, ou notes seules.
- Pour qu'il parte seul, coche « Explorer régulièrement ».

**Exemple** : « Apprends sur Internet comment régler la carburation d'une tondeuse. » La fiche indique « confirmé par 2 sites » ou « un seul site » après chaque point.

**Conseil** : Un skill demande au moins trois étapes et deux sites différents. Le niveau choisi dans « Skills et agents » décide s'il s'active seul ; s'il contient une commande à lancer, il attend toujours ton accord. Une fiche que tu as corrigée n'est jamais remplacée. Une fiche ou un skill supprimé ne revient pas tout seul. « Confirmé par 2 sites » n'est pas une garantie : deux sites peuvent se tromper ensemble.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/explorateur-fiches.webp" alt="Capture : Apprendre sur Internet : fiches et méthodes avec leurs sources" width="620">

Voir aussi : [Lancer une exploration](#explorateur-lancer) · [Explorer régulièrement](#explorateur-horaires) · [Laisser Atlas créer ses skills tout seul](#evolution-skills) · [Voir et éteindre ce qu'Atlas a créé](#creations)

<a name="explorateur-horaires"></a>
### Explorer régulièrement

Ces réglages laissent Atlas explorer seul, aux heures que tu choisis.

**Comment faire**

- Coche « Explorer régulièrement quand Atlas est ouvert ».
- « Avant chaque départ » : il demande ton accord ou part seul.
- Choisis la fréquence en heures, 6 au départ.
- Choisis l'heure de début et de fin.
- Appuie sur « Enregistrer les réglages ».

**Exemple** : De 1 h à 6 h, toutes les 3 heures, pour qu'il travaille la nuit.

**Conseil** : Mets la même heure aux deux endroits pour toute la journée. Atlas doit rester ouvert.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/explorateur-horaires.webp" alt="Capture : Explorer régulièrement" width="620">

Voir aussi : [Lancer une exploration](#explorateur-lancer) · [Limiter le nombre de pages](#explorateur-pages)

<a name="explorateur-sites"></a>
### Les sites permis et interdits

Tu décides où l'explorateur peut aller.

**Comment faire**

- « Zone » : tout le web public, ou seulement ta liste.
- « Sites permis » et « Sites interdits » : un par ligne.
- « Sujets en plus » : des thèmes qui ne sont pas dans tes objectifs.
- Appuie sur « Enregistrer les réglages ».

**Exemple** : Zone « Seulement les sites de ma liste » avec docs.python.org.

**Conseil** : Un site interdit n'est jamais ouvert, même si une autre page y renvoie.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/explorateur-sites.webp" alt="Capture : Les sites permis et interdits" width="620">

Voir aussi : [Lancer une exploration](#explorateur-lancer)

<a name="explorateur-pages"></a>
### Limiter le nombre de pages

Ces deux nombres limitent le travail de l'explorateur.

**Pourquoi ?** Plus de pages donnent des notes plus complètes, mais occupent ton PC plus longtemps.

**Comment faire**

- « Pages par exploration » : 6 au départ, 30 au maximum.
- « Pages par jour » : 30 au départ, 300 au maximum.
- Appuie sur « Enregistrer les réglages ».

**Exemple** : 3 pages par exploration sur un petit PC.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/explorateur-pages.webp" alt="Capture : Limiter le nombre de pages" width="620">

Voir aussi : [Explorer régulièrement](#explorateur-horaires)

<a name="veille"></a>
### La veille automatique (Apprentissage web)

La veille étudie tes thèmes dans les sites de ta liste, l'un après l'autre, et garde le résultat dans la mémoire locale.

**Pourquoi ?** Tu peux ensuite poser tes questions hors ligne. L'explorateur, lui, choisit ses recherches sur tout le web. « Apprendre un site » lit un seul site en entier.

**Comment faire**

- Ouvre « Apprentissage web ».
- Écris un thème par ligne et un site de confiance par ligne.
- Ou déplie « Pack documentation officielle des langages » et coche tes langages.
- Ou déplie « Pack intelligence artificielle et réseaux neuronaux » et ajoute les thèmes et domaines pédagogiques à ta liste existante.
- Coche « Activer la collecte périodique » si tu veux la veille en arrière-plan, puis appuie sur « Enregistrer ».

**Exemple** : Thème « Programmation Python », site docs.python.org.

**Conseil** : Jusqu'à 100 thèmes et 500 sites. Retire de la liste un site qui ne t'intéresse pas, comme Wikipédia : Atlas n'ouvre que les sites écrits ici. La veille ne modifie pas le modèle. En mode Indépendance stricte, elle collecte le texte brut sans LLM ; les thèmes vérifiables orientent ACEE, DNGE et ANRE si leur programme web est activé. Les réponses aux exercices viennent de calculs indépendants, non des pages.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/veille.webp" alt="Capture : La veille automatique (Apprentissage web)" width="620">

Voir aussi : [La lecture approfondie de tes thèmes](#veille-profonde) · [Suivre ce qu'Atlas étudie](#veille-suivi) · [Le rythme de la veille](#veille-rythme) · [Lancer une exploration](#explorateur-lancer) · [Apprendre un site entier](#apprendre-site)

<a name="veille-profonde"></a>
### La lecture approfondie de tes thèmes

Atlas lit les pages entières, suit les liens qui parlent de ton thème, regarde les schémas et les photos, puis écrit des fiches de savoir-faire.

**Pourquoi ?** Le chat consulte ces fiches en premier. Sans la lecture approfondie, Atlas garde seulement le début du texte des pages.

**Comment faire**

- Coche « Lecture approfondie ».
- « Regarder aussi les schémas et les photos » demande une IA locale qui voit.
- « Pages par site à chaque visite » : 10 au départ. La visite suivante continue plus loin.
- Appuie sur « Enregistrer ».

**Exemple** : Thème « Dépanner une alimentation » : Atlas suit les discussions sur ce sujet et laisse les autres.

**Conseil** : Compte 30 à 60 secondes par page, plus les images. Sur un petit PC, décoche la case ou baisse le nombre de pages.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/veille-profonde.webp" alt="Capture : La lecture approfondie de tes thèmes" width="620">

Voir aussi : [La veille automatique (Apprentissage web)](#veille) · [Suivre ce qu'Atlas étudie](#veille-suivi) · [Apprendre un site entier](#apprendre-site)

<a name="veille-suivi"></a>
### Suivre ce qu'Atlas étudie

« Ce qu'Atlas étudie » montre chaque visite : le thème, le site, les pages apprises, les images et les fiches.

**Comment faire**

- Déplie « fiches de savoir-faire » pour les lire.
- « Dernières pages ouvertes » dit pourquoi une page a été écartée.
- « Arrêter la lecture » coupe tout, même une visite qui attend son tour ; un prochain cycle continuera. Tant que « Arrêt en cours… » s'affiche, Atlas finit de couper : c'est parfois long si une page ou l'IA est en train de se charger.
- « Oublier cette visite » efface ses notes et ses fiches.
- « Lire un de ces sites en entier », sous ta liste, l'envoie dans « Apprendre un site ».

**Exemple** : « hors de ton thème » : la page parlait d'autre chose, Atlas ne l'a pas gardée.

**Conseil** : Un site choisi dans « Apprendre un site » passe avant la veille. Une fiche peut contenir une erreur : vérifie avec les sources.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/veille-suivi.webp" alt="Capture : Suivre ce qu'Atlas étudie" width="620">

Voir aussi : [La lecture approfondie de tes thèmes](#veille-profonde) · [Apprendre un site entier](#apprendre-site) · [Retrouver, modifier ou supprimer une note](#filtrer-notes)

<a name="veille-rythme"></a>
### Le rythme de la veille

Ces réglages fixent la fréquence et la quantité de pages lues.

**Comment faire**

- Coche « Activer la collecte périodique ».
- « Intervalle » : 60 minutes au départ, 15 au minimum.
- « Pages par cycle » : 20 au départ, 100 au maximum.
- Appuie sur « Enregistrer », ou sur « Apprendre maintenant » pour un cycle immédiat.

**Exemple** : Toutes les 1440 minutes, soit une fois par jour, avec 20 pages.

**Conseil** : Un cycle attend que le précédent soit lu. « Tester la recherche » vérifie que ta connexion fonctionne.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/veille-rythme.webp" alt="Capture : Le rythme de la veille" width="620">

Voir aussi : [La veille automatique (Apprentissage web)](#veille) · [La lecture approfondie de tes thèmes](#veille-profonde)

<a name="theme-10_professeur"></a>
## Professeur et examen

<a name="professeur-seance"></a>
### Lancer une séance du Professeur

Ton IA locale fait des exercices. Le mode historique consulte deux IA en ligne gratuites. Le mode local indépendant calcule lui-même les bonnes réponses.

**Pourquoi ?** Elle retient les corrections confirmées, et les relit avant de répondre à une question proche.

**Comment faire**

- Ouvre « Mode Professeur ».
- Autorise les IA en ligne pour le mode historique, ou clique « Activer autonomie locale » pour des exercices vérifiables sans réseau.
- Écris un sujet, ou laisse vide pour suivre tes objectifs.
- Appuie sur « Commencer ».

**Exemple** : « Les boucles en Python. »

**Conseil** : Le mode local propose calcul, suites, comparaison, pourcentages, équations, comptage et loi d'Ohm théorique. Il n'apprend pas une matière arbitraire sans correcteur indépendant. Seules les questions et les réponses de code du mode historique partent en ligne.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/professeur-seance.webp" alt="Capture : Lancer une séance du Professeur" width="620">

Voir aussi : [Régler les séances](#professeur-regler) · [Choisir la bonne réponse](#professeur-trancher) · [Passer un examen](#examen-passer) · [Autoriser ou couper les IA en ligne](#enligne-activer)

<a name="professeur-trancher"></a>
### Choisir la bonne réponse

Quand les deux IA ne sont pas d'accord, rien n'est appris avant ton choix.

**Comment faire**

- Ouvre « Mode Professeur », partie « À toi de trancher » (elle apparaît quand il y a une question).
- Garde une des réponses, écris la tienne ou écarte la question.

**Exemple** : Tu ne sais pas qui a raison ? Écarte la question : c'est mieux que d'apprendre une erreur.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/professeur-trancher.webp" alt="Capture : Choisir la bonne réponse" width="620">

Voir aussi : [Lancer une séance du Professeur](#professeur-seance) · [Les leçons apprises en ligne](#lecons)

<a name="professeur-regler"></a>
### Régler les séances

Ces réglages laissent le Professeur travailler seul, dans tes limites.

**Comment faire**

- Coche « Faire des séances régulièrement quand Atlas est ouvert ».
- Le bouton « Activer autonomie locale » programme les séances vérifiables sans IA en ligne, et « Suspendre autonomie locale » arrête les départs automatiques. Tu peux aussi choisir le correcteur dans les réglages.
- Fréquence : 6 heures au départ.
- Exercices par séance : 3 au départ, 10 au maximum.
- Exercices par jour : 10 au départ, 100 au maximum.
- Choisis les heures et les sujets en plus.
- Appuie sur « Enregistrer les réglages ».

**Exemple** : 5 exercices par séance, de 20 h à 23 h.

**Conseil** : Le mode en ligne utilise deux ou trois demandes gratuites par exercice ; le mode local ne consomme aucun quota en ligne mais nécessite le modèle local.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/professeur-regler.webp" alt="Capture : Régler les séances" width="620">

Voir aussi : [Lancer une séance du Professeur](#professeur-seance) · [Les limites gratuites](#quotas)

<a name="examen-passer"></a>
### Passer un examen

L'examen pose à ton IA des questions qu'elle n'a jamais apprises, pour mesurer un vrai progrès.

**Comment faire**

- Passe un examen avant un entraînement.
- Entraîne ton IA.
- Repasse un examen et regarde « Avant et après ».

**Exemple** : 12 bonnes réponses sur 30 au départ, 16 après un entraînement.

**Conseil** : Avec peu de questions, un écart peut venir du hasard. Atlas te le signale.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/examen-passer.webp" alt="Capture : Passer un examen" width="620">

Voir aussi : [Régler l'examen](#examen-regler) · [Ajouter mes propres questions](#ajouter-question-examen) · [Entraîner avec ma mémoire](#entrainer-memoire) · [Comparer Atlas aux autres IA](#tableau-notes)

<a name="examen-regler"></a>
### Régler l'examen

Atlas peut passer l'examen tout seul à chaque nouvelle version de ton modèle.

**Comment faire**

- Coche la case pour l'examen automatique.
- « Questions par examen » : 30 au départ, de 5 à 200.
- Choisis les heures permises ; la même heure deux fois veut dire toute la journée.
- Appuie sur « Enregistrer les réglages ».

**Exemple** : 60 questions entre 1 h et 6 h pour une mesure plus fiable, la nuit.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/examen-regler.webp" alt="Capture : Régler l'examen" width="620">

Voir aussi : [Passer un examen](#examen-passer)

<a name="ajouter-question-examen"></a>
### Ajouter mes propres questions

Tes questions rendent l'examen utile pour tes propres sujets.

**Comment faire**

- Écris une question dont tu connais la réponse.
- Écris la bonne réponse.
- Choisis un sujet ; prends le texte d'un objectif pour mesurer cet objectif.
- Appuie sur « Ajouter la question ».

**Exemple** : « Combien de cordes a une guitare classique ? » Réponse : 6.

**Conseil** : Si la réponse est un nombre, écris seulement le nombre. Ces questions ne sont jamais apprises.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/ajouter-question-examen.webp" alt="Capture : Ajouter mes propres questions" width="620">

Voir aussi : [Passer un examen](#examen-passer) · [Les objectifs](#objectifs)

<a name="tableau-notes"></a>
### Comparer Atlas aux autres IA

Le « Tableau de notes » pose les mêmes 40 questions à Atlas et à d'autres IA. Tu vois qui répond le mieux, et si chaque version d'Atlas fait mieux que la précédente.

**Pourquoi ?** Une impression ne suffit pas. Des questions qui ne changent jamais montrent un vrai progrès, ou un recul.

**Comment faire**

- Ouvre « Tableau de notes », dans « Apprentissage ».
- « Note » : les bonnes réponses sur 40.
- « Écart avec Atlas » : ce que l'IA fait de plus ou de moins. « Peut-être le hasard » veut dire qu'il ne prouve rien.
- « Erreurs » : les réponses fausses données avec assurance. Dire « je ne sais pas » n'en est pas une.
- « Détail » montre chaque question, la réponse et la bonne.
- « Atlas, version par version » garde la note de chaque version.

**Exemple** : Atlas 31 sur 40, la même IA sans Atlas 28 sur 40 : trois points de plus, peut-être par hasard.

**Conseil** : Huit sujets : calcul, logique, français, connaissances, programmation, électronique, lecture et pièges. Le tableau ne juge ni le style, ni les longues discussions, ni les images, ni un vrai programme. Les questions sont publiques sur GitHub : une IA pourrait les avoir déjà lues.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/tableau-notes.webp" alt="Capture : Comparer Atlas aux autres IA" width="620">

Voir aussi : [Lancer le tableau de notes](#tableau-passer) · [Ajouter ChatGPT au tableau de notes](#tableau-coller) · [Passer un examen](#examen-passer) · [Comparer deux IA](#comparer-ia)

<a name="tableau-passer"></a>
### Lancer le tableau de notes

Tu choisis qui répond : Atlas, tes IA installées seules, ou tes IA en ligne déjà autorisées.

**Pourquoi ?** Comparer Atlas à la même IA seule montre ce qu'Atlas apporte vraiment.

**Comment faire**

- Coche Atlas et une ou deux IA.
- Appuie sur « Commencer ». Tu peux continuer à écrire dans le chat : tu passes avant.
- « Arrêter » garde les réponses déjà données : « Commencer » reprend la suite pendant 7 jours.
- « Noter Atlas tout seul à chaque nouvelle version » le fait une fois par version, dans les heures choisies. La même heure deux fois veut dire toute la journée.

**Exemple** : Coche « Noter Atlas tout seul à chaque nouvelle version », de 1 h à 6 h.

**Conseil** : Atlas répond comme dans la discussion, mais sans ta mémoire, sans Internet et sans connecteur, pour que deux versions restent comparables. En « Indépendance stricte », seul Atlas peut répondre. Une IA en ligne utilise ton quota gratuit : 40 demandes par passage.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/tableau-passer.webp" alt="Capture : Lancer le tableau de notes" width="620">

Voir aussi : [Comparer Atlas aux autres IA](#tableau-notes) · [Ajouter ChatGPT au tableau de notes](#tableau-coller) · [Autoriser ou couper les IA en ligne](#enligne-activer)

<a name="tableau-coller"></a>
### Ajouter ChatGPT au tableau de notes

Une IA qu'Atlas ne peut pas interroger gratuitement entre quand même au tableau : tu fais le messager.

**Comment faire**

- « Copier les 40 questions ».
- Colle-les dans l'autre IA, sans sa recherche sur Internet.
- Écris son nom dans Atlas et colle toute sa réponse.
- Appuie sur « Noter ses réponses ».

**Exemple** : Une ligne de sa réponse : « Q1 = 1776 ».

**Conseil** : Cette IA reçoit les 40 questions d'un coup, Atlas une par une. Garde cette différence en tête : le tableau l'indique par « réponses collées ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/tableau-coller.webp" alt="Capture : Ajouter ChatGPT au tableau de notes" width="620">

Voir aussi : [Comparer Atlas aux autres IA](#tableau-notes) · [Lancer le tableau de notes](#tableau-passer)

<a name="theme-10b_erreurs"></a>
## Atlas apprend de ses erreurs

<a name="corriger-atlas"></a>
### Corriger Atlas dans la discussion

Quand tu dis à Atlas qu'il s'est trompé et que tu donnes la bonne réponse, il en tire une fiche et un exercice.

**Pourquoi ?** Il relit la fiche quand la même question revient. S'il redit quand même l'erreur, Atlas l'écrit sous la réponse.

**Comment faire**

- Écris ta correction comme tu parles : « non, c'est 3,3 V, pas 5 V » ou « c'est faux, la capitale est Canberra ».
- Une carte montre ce qu'Atlas a retenu. « Modifier » et « Oublier » restent disponibles.
- S'il hésite, il demande d'abord : appuie sur « Retenir ».
- Si tu as seulement écrit « c'est faux », appuie sur « Donner la bonne réponse ».

**Exemple** : « Quelle est la tension d'un ESP32 ? », il répond 5 V, tu écris « non, c'est 3,3 V, pas 5 V ». La prochaine fois, il a ta correction sous les yeux.

**Conseil** : Atlas garde tes mots, sans vérifier s'ils sont vrais. Une conversation éphémère, exclue, avec un fichier joint, sans la case « Mémoire » ou avec un modèle sans refus n'apprend rien. Les fiches ne partent jamais vers une IA en ligne. Décoche la case pour ne plus rien retenir.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/corriger-atlas.webp" alt="Capture : Corriger Atlas dans la discussion" width="620">

Voir aussi : [Refaire les exercices tirés de tes corrections](#reviser-erreurs) · [« C'est vérifié »](#correction-verifiee) · [« Cette fois c'est bon, retiens-le »](#retiens-le) · [Quand Atlas répond à côté](#comprendre-demande)

<a name="reviser-erreurs"></a>
### Refaire les exercices tirés de tes corrections

Atlas repose à ton IA les questions sur lesquelles tu l'as corrigée, pour voir si elle répond juste.

**Comment faire**

- Ouvre « Erreurs corrigées ».
- « Réviser maintenant » lance les exercices en attente. « Essayer » n'en lance qu'un.
- « Su sans la fiche » : ton IA répond juste toute seule. « Juste avec la fiche » : elle a besoin de ta correction. « Encore faux » : réécris la bonne réponse plus clairement.

**Exemple** : Un exercice réussi revient après 1, 3, 7, 21, 60 puis 120 jours. Un exercice raté revient le lendemain.

**Conseil** : Atlas compare lui-même les nombres et les mots précis. Pour une phrase, ton IA compare les deux réponses : c'est une estimation. Au plus 5 exercices partent tout seuls par heure, et le chat passe toujours avant.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/reviser-erreurs.webp" alt="Capture : Refaire les exercices tirés de tes corrections" width="620">

Voir aussi : [Corriger Atlas dans la discussion](#corriger-atlas) · [« C'est vérifié »](#correction-verifiee) · [Passer un examen](#examen-passer)

<a name="correction-verifiee"></a>
### « C'est vérifié »

La fiche aide Atlas tout de suite, sans changer ton IA. « C'est vérifié » ajoute la correction aux exemples du prochain entraînement.

**Comment faire**

- Relis la bonne réponse. Écris-la comme Atlas devrait la dire.
- Appuie sur « C'est vérifié », sous la réponse ou dans « Erreurs corrigées ».

**Exemple** : « c'est 3,3 V, pas 5 V » devient « Un ESP32 s'alimente en 3,3 V », puis « C'est vérifié ».

**Conseil** : Ne valide que ce dont tu es sûr. « Oublier » retire aussi l'exemple, mais un entraînement déjà fait ne se désapprend pas.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/correction-verifiee.webp" alt="Capture : « C'est vérifié »" width="620">

Voir aussi : [Corriger Atlas dans la discussion](#corriger-atlas) · [Entraîner avec ma mémoire](#entrainer-memoire) · [Enseigner une correction](#enseigner-correction) · [Partager l'apprentissage entre tes PC](#savoir-partage)

<a name="theme-11_entrainement"></a>
## Modèle Atlas et entraînement

<a name="modele-atlas"></a>
### Installer le modèle Atlas

C'est un modèle Qwen3 avec l'identité d'Atlas. C'est lui que tu peux entraîner.

**Comment faire**

- Ouvre « Atlas-MoE & évolution ».
- Laisse « Automatique selon le matériel ».
- Appuie sur « Installer le modèle Atlas ».

**Exemple** : « mini » (1,4 Go) marche presque partout ; « medium » (5,2 Go) demande une bonne carte ou beaucoup de mémoire.

**Conseil** : « Forcer » installe un modèle trop gros pour ta mémoire libre. Il marchera peut-être, mais lentement.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/modele-atlas.webp" alt="Capture : Installer le modèle Atlas" width="620">

Voir aussi : [Choisir et installer une IA locale](#catalogue) · [Entraîner avec ma mémoire](#entrainer-memoire)

<a name="enseigner-correction"></a>
### Enseigner une correction

Tu donnes une question et la bonne réponse. Atlas s'en sert tout de suite, puis à l'entraînement.

**Comment faire**

- Écris la question.
- Écris la réponse que tu as vérifiée.
- Appuie sur « Enseigner cette correction ».

**Exemple** : « Quelle est la capitale de l'Australie ? » Réponse : Canberra.

**Conseil** : Il faut au moins 20 exemples d'entraînement et 5 de validation pour entraîner le modèle. Chaque correction devient aussi un exercice dans « Erreurs corrigées ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/enseigner-correction.webp" alt="Capture : Enseigner une correction" width="620">

Voir aussi : [Corriger Atlas dans la discussion](#corriger-atlas) · [Entraîner avec ma mémoire](#entrainer-memoire) · [Ajouter une connaissance](#ajouter-note)

<a name="entrainer-memoire"></a>
### Entraîner avec ma mémoire

L'entraînement modifie vraiment le modèle avec tes souvenirs, tes notes et tes corrections.

**Pourquoi ?** La mémoire est relue à chaque question ; l'entraînement, lui, change ce que le modèle sait.

**Comment faire**

- Ouvre « Atlas-MoE & évolution ».
- Décoche les sources que tu ne veux pas lui apprendre.
- Laisse « Où entraîner » sur « Automatique ».
- Appuie sur « Entraîner avec ma mémoire ».

**Exemple** : « Automatique » prend d'abord une carte compatible, puis une machine reliée, puis ce PC, morceau par morceau.

**Conseil** : Branche le PC sur le secteur. Sans grosse carte, c'est possible aussi, plus lentement : voir « Entraîner une grande IA sans grosse carte ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/entrainer-memoire.webp" alt="Capture : Entraîner avec ma mémoire" width="620">

Voir aussi : [Entraîner une grande IA sans grosse carte](#entrainer-morceaux) · [Étapes, exemples et progrès minimal](#entrainement-limites) · [Les versions du modèle](#versions-modele) · [Passer un examen](#examen-passer) · [Préparer les poids et les modules](#poids-prepares)

<a name="entrainer-morceaux"></a>
### Entraîner une grande IA sans grosse carte

Atlas lit le fichier de ton IA couche par couche depuis le disque. Elle n'a jamais besoin de tenir en entier en mémoire.

**Pourquoi ?** L'IA que tu utilises peut apprendre, même si elle est plus grande que ta carte graphique. Rien de plus n'est téléchargé.

**Comment faire**

- Installe les modules d'entraînement une fois.
- Dans « Où entraîner », laisse « Automatique » ou choisis « Ce PC, morceau par morceau ».
- Appuie sur « Entraîner avec ma mémoire ». Le journal annonce la durée la plus longue possible après les deux premières couches.
- Continue à te servir d'Atlas : l'entraînement laisse la place aux autres programmes.
- À la fin, l'ancienne et la nouvelle version passent le même examen sur ce PC. La nouvelle n'est gardée que si elle fait mieux et n'a rien oublié.

**Exemple** : Une machine reliée a une carte NVIDIA et la même IA installée : inscris-la dans « Réseau de calcul » en autorisant l'entraînement. Elle calcule, ton PC fait passer l'examen.

**Conseil** : Pendant qu'elle apprend, l'IA revoit aussi des questions générales, pour ne pas oublier ce qu'elle savait. L'examen en pose d'autres : une seule réponse perdue, et la version est refusée. Garde libre sur le disque deux fois la taille de l'IA. Pour l'instant, seules les IA de la famille Qwen, dont celles d'Atlas, peuvent apprendre ainsi. Ce sont les dernières couches qui apprennent, autant que ta mémoire le permet.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/entrainer-morceaux.webp" alt="Capture : Entraîner une grande IA sans grosse carte" width="620">

Voir aussi : [Entraîner avec ma mémoire](#entrainer-memoire) · [Les versions du modèle](#versions-modele) · [Inscrire une machine à la main](#inscrire-machine) · [Les bits : la précision de ton IA](#bits-ia) · [Comment ton IA se développe, et comment t'en rendre compte](#ia-se-developpe)

<a name="poids-prepares"></a>
### Préparer les poids et les modules

Pour entraîner, il faut des modules de calcul. Les poids complets, eux, ne servent qu'à l'entraînement sur une carte graphique compatible.

**Comment faire**

- Appuie sur « Installer les modules d'entraînement ». Cela suffit pour l'entraînement morceau par morceau.
- Avec une carte compatible, appuie sur « Préparer les poids « mini » » (environ 4 Go).
- Laisse « Base neuronale » sur « Automatique ».

**Exemple** : Pour une autre taille, lance PREPARER\_NEURONAL.bat dans le dossier d'Atlas.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/poids-prepares.webp" alt="Capture : Préparer les poids et les modules" width="620">

Voir aussi : [Entraîner avec ma mémoire](#entrainer-memoire) · [Vérifier et réparer Atlas](#verifier-reparer)

<a name="evolution-auto"></a>
### L'entraînement automatique

Atlas peut se réentraîner seul quand il est inactif et que tu as ajouté assez d'exemples.

**Comment faire**

- Coche « Réentraîner automatiquement ».
- « Nouveaux exemples avant un cycle » : 10 au départ.
- « Intervalle minimal » : 24 heures au départ.
- « Activer automatiquement les candidats » met en service une version qui a réussi ses tests.
- « Retenir les projets » garde les projets réussis du Studio en mémoire.
- Appuie sur « Enregistrer le programme ».

**Exemple** : 20 nouveaux exemples et 72 heures pour un entraînement de temps en temps.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/evolution-auto.webp" alt="Capture : L'entraînement automatique" width="620">

Voir aussi : [Étapes, exemples et progrès minimal](#entrainement-limites) · [Les versions du modèle](#versions-modele)

<a name="entrainement-limites"></a>
### Étapes, exemples et progrès minimal

Ces trois nombres fixent la durée et l'exigence de l'entraînement.

**Comment faire**

- « Étapes » : 40 au départ, de 10 à 1 000. Plus il y en a, plus c'est long. Morceau par morceau, c'est un minimum : Atlas continue tant que l'IA progresse, jusqu'à dix fois plus, puis garde sa meilleure version.
- « Exemples » : 256 au départ, de 32 à 2 000.
- « Progrès minimal » : 2 % au départ. En dessous, la nouvelle version est refusée.
- Appuie sur « Enregistrer le programme ».

**Exemple** : 100 étapes et 512 exemples si tu as beaucoup de notes et une bonne carte.

**Conseil** : Trop d'étapes font apprendre par cœur. Augmente peu à peu et compare avec un examen.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/entrainement-limites.webp" alt="Capture : Étapes, exemples et progrès minimal" width="620">

Voir aussi : [L'entraînement automatique](#evolution-auto) · [Les versions du modèle](#versions-modele)

<a name="versions-modele"></a>
### Les versions du modèle

Chaque entraînement crée une version. Tu peux en changer ou revenir au modèle d'origine.

**Comment faire**

- Ouvre « Atlas-MoE & évolution », partie « Versions du modèle Atlas ».
- Active une version de la liste.
- « Revenir au modèle de base » annule tous les entraînements actifs.

**Exemple** : « Essayer quand même » met une version refusée en service jusqu'à la fermeture d'Atlas.

**Conseil** : Une version apprise pèse autant que l'IA. Atlas garde les deux dernières prêtes et refait les autres à la demande, en quelques minutes. L'IA d'origine n'est jamais modifiée.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/versions-modele.webp" alt="Capture : Les versions du modèle" width="620">

Voir aussi : [Étapes, exemples et progrès minimal](#entrainement-limites) · [Passer un examen](#examen-passer)

<a name="theme-12_evolutive"></a>
## Intelligence évolutive

<a name="ia-se-developpe"></a>
### Comment ton IA se développe, et comment t'en rendre compte

Ton IA avance de trois façons, et « Ses progrès » montre ce qui a vraiment été mesuré.

**Pourquoi ?** Une IA ne grandit pas parce qu'on lui parle. Elle grandit quand quelque chose de nouveau est créé, passe un examen et est gardé.

**Comment faire**

- Ses petits réseaux : ils naissent, gagnent des neurones et passent un examen. Un changement n'est gardé que si la note ne baisse pas.
- Ses liaisons : un réseau peut s'appuyer sur ce qu'un autre a appris. Il en reçoit une copie, qu'il adapte ; l'autre ne change pas.
- L'IA qui te parle : elle apprend tes corrections et tes notes pendant un entraînement. Elle ne change pas entre deux entraînements.
- Sa façon de t'écouter : elle relit plus de la discussion, consulte le manuel et réfléchit seule quand la question est difficile.
- Pour le voir : ouvre « Laboratoire IA », puis « Ses progrès ». Compare « Score au départ » et « Score aujourd'hui ». Le bilan ACEE compare seulement des examens complets, du même domaine, niveau et empreinte, sans professeur. Les domaines sans mesure restent vides.
- Dans Atlas Neural Live, le cadre en haut à gauche compte les nouveaux neurones. Ils clignotent pendant 24 heures, dans le cœur doré d'Atlas. Un trait entre deux réseaux est une liaison. Clique sur un réseau de la liste pour lire sa note et la machine qui l'a entraîné.

**Exemple** : « Nombres hexadécimaux : 8 % au départ, 95 % aujourd'hui, 96 neurones puis 160 » veut dire que ce réseau a grandi et réussit mieux.

**Conseil** : Les petits réseaux ne changent pas les poids de l'IA du chat. Un réseau est en service dès qu'il a réussi son examen, mais la plupart servent à progresser sur des exercices. Ceux qui te servent directement : celui qui reconnaît tes calculs dans le chat, les Réflexes, et celui qui choisit la machine. Dans « Ses progrès », tu peux autoriser les résultats neuronaux vérifiés dans la discussion (mode automatique) : pour certains calculs précis, Guardian les prépare en arrière-plan, après un examen à 90 % minimum et une vérification de chaque sortie. Si le résultat manque, Atlas garde sa voie habituelle. Les compteurs indiquent les consultations réelles, pas des neurones supposés actifs. Pour l'IA du chat elle-même, regarde « Versions de l'IA du chat entraînées » et « À côté, selon toi ». Dans « Mémoire cognitive et conservation des acquis », les liens entre matières, sources et petits réseaux indiquent les compétences mesurées. Les anciens niveaux sont réexaminés sans entraîner sur les réponses de l'examen ; une régression suspend la préférence native. Avec le modèle automatique et les experts activés en Évolution permanente, ACEE peut répondre sans LLM sur un domaine validé : par exemple « Stockage de 120 fichiers de 5 Mo » ou « Tension de 220 ohms avec 20 mA ». Le comptage des voies de réponse n'est pas une mesure de justesse ; une fiche web n'est pas une preuve. La 0.66 compose aussi des opérations vérifiables : « PROC mixstockagextransfert : 24,5,10 » calcule la durée en millisecondes pour 24 fichiers de 5 Mo à 10 Mo/s. Les identifiants des notes actives et les contrôles du nouveau domaine apparaissent dans le bilan. L'examen natif mesure seulement ces procédures, pas l'intelligence générale.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/ia-se-developpe.webp" alt="Capture : Comment ton IA se développe, et comment t'en rendre compte" width="620">

Voir aussi : [Un calcul demandé avec tes mots](#calcul-reconnu) · [Elle s'invente des exercices et se règle seule](#exercices-inventes) · [Entraîner une grande IA sans grosse carte](#entrainer-morceaux) · [Atlas Neural Live : voir Atlas travailler en 3D](#neural-live) · [DNGE et ANRE : créer des réseaux](#dnge-anre) · [« Cette fois c'est bon, retiens-le »](#retiens-le) · [Voir et éteindre ce qu'Atlas a créé](#creations)

<a name="exercices-inventes"></a>
### Elle s'invente des exercices et se règle seule

Quand elle réussit ses exercices, elle en crée de plus difficiles, dans quinze familles : calcul, code, électronique, texte, bases de numération, résistances de LED, puissance, régulateurs linéaires, diviseurs de tension, conversions d'unités, logique numérique, proportionnalité, décalages binaires, énergie électrique et résistances en série.

**Comment faire**

- Active l'intelligence évolutive en mode « Évolution permanente ».
- Atlas essaie plusieurs réglages de calcul sur ce PC et garde le plus rapide. Il recommence si le matériel change.
- Il crée un réseau, l'agrandit et le relie aux autres en priorité, puis s'invente un exercice du niveau suivant.
- Dans « Programme d'apprentissage autonome », les discussions dont l'observation est autorisée et, si tu coches l'option, les thèmes des corrections approuvées orientent les choix. Les pages collectées sans LLM et les fiches de savoir-faire orientent, par défaut, le choix des matières d’ACEE, DNGE et ANRE, y compris les fiches reçues d’un autre PC autorisé. En mode « Indépendance stricte », la veille autorisée continue en texte brut sans moteur de langage ; le processus neuronal reste sans réseau. Les nouveaux exercices de mathématiques IA portent sur les produits scalaires, ReLU, la somme des erreurs quadratiques et les classifications correctes. Dans le chat strict, « Sources web sur produit scalaire » retrouve des extraits enregistrés et non vérifiés, sans faire de synthèse par LLM. Tu peux couper ce lien dans le même panneau. Les réponses d'exercices sont calculées indépendamment et les examens restent séparés ; une fiche n'est pas un poids neuronal. Atlas révise aussi les compétences ACEE validées depuis plus de sept jours, puis réévalue toute régression.
- Avec au moins deux appareils reliés et 150 mesures, un réseau apprend quelle machine confier à quelle tâche.

**Exemple** : Un PC portable lent sur les gros calculs en reçoit moins, sans réglage de ta part.

**Conseil** : Le réseau des machines n'est utilisé que s'il fait mieux que la règle simple. Sinon, Atlas garde la règle simple.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/exercices-inventes.webp" alt="Capture : Elle s'invente des exercices et se règle seule" width="620">

Voir aussi : [Comment ton IA se développe, et comment t'en rendre compte](#ia-se-developpe) · [Entraîner de petits réseaux à plusieurs](#parc-reseaux) · [Guardian : protéger le PC](#limites-guardian)

<a name="evolutive-mode"></a>
### Les modes de l'intelligence évolutive

Un second système, à côté du modèle de langage, apprend et cherche tout seul. Il est expérimental.

**Comment faire**

- Ouvre « Laboratoire IA », puis « Intelligence cognitive — ACEE », pour choisir le mode avant d'activer.
- « Observation » : il regarde sans intervenir.
- « Élève » : il étudie avec tes modèles locaux.
- « Hybride » : il vérifie les réponses du chat.
- « Autonomie partielle » : il répond seul dans ce qu'il maîtrise.
- « Recherche » et « Évolution permanente » : il crée de petits réseaux.
- Appuie sur « Activer ».

**Exemple** : Pour essayer sans rien changer au chat, prends « Observation ».

**Conseil** : « Indépendance stricte » coupe tous les modèles de langage, le chat aussi. « Revenir au mode classique » arrête tout. Le grand bouton « Activer l'intelligence évolutive ATLAS » du « Laboratoire IA », lui, démarre tout de suite.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/evolutive-mode.webp" alt="Capture : Les modes de l'intelligence évolutive" width="620">

Voir aussi : [ACEE : raisonner sans modèle de langage](#acee) · [DNGE et ANRE : créer des réseaux](#dnge-anre) · [Guardian : protéger le PC](#limites-guardian)

<a name="evolutive-urgence"></a>
### Pause et arrêt d'urgence

Ces boutons arrêtent les moteurs qui travaillent en arrière-plan.

**Comment faire**

- « Pause » suspend, « Reprendre » relance.
- « Revenir au mode classique » arrête proprement.
- « ARRÊT D'URGENCE » coupe tout de suite.
- Après une urgence, appuie sur « Réarmer Guardian » avant de réactiver.

**Exemple** : Ton PC souffle fort pendant que tu travailles : appuie sur « Pause ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/evolutive-urgence.webp" alt="Capture : Pause et arrêt d'urgence" width="620">

Voir aussi : [Guardian : protéger le PC](#limites-guardian) · [Les modes de l'intelligence évolutive](#evolutive-mode)

<a name="acee"></a>
### ACEE : raisonner sans modèle de langage

ACEE apprend des faits et des règles, puis raisonne sans modèle de langage : calcul, suites, logique, comparaison.

**Comment faire**

- Ouvre « Intelligence cognitive — ACEE ».
- Dans « Parler à ACEE », écris une phrase simple.
- « Demander » pose la question, « Enseigner » ajoute le fait.

**Exemple** : Enseigne « les chats sont des mammifères », puis demande « est-ce que le chat est un mammifère ? ».

**Conseil** : Il n'observe tes conversations que si tu coches la case prévue, et masque les données sensibles.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/acee.webp" alt="Capture : ACEE : raisonner sans modèle de langage" width="620">

Voir aussi : [Les modes de l'intelligence évolutive](#evolutive-mode) · [DNGE et ANRE : créer des réseaux](#dnge-anre)

<a name="dnge-anre"></a>
### DNGE et ANRE : créer des réseaux

DNGE fait grandir de petits réseaux neuronaux et les relie entre eux. ANRE invente et compare de nouvelles architectures.

**Comment faire**

- Ouvre « Croissance neuronale — DNGE » ou « Recherche neuronale — ANRE ».
- Accepte ou refuse les expériences proposées.
- Coche « Préautoriser les expériences courtes » pour qu'elles démarrent seules.
- DNGE a trois façons d'agrandir : « élargir » ajoute des neurones à une couche, « approfondir » ajoute une couche, « relier » ajoute ce qu'un autre réseau a appris.
- Un agrandissement qui aide est refait deux fois autrement : il est gardé si au moins deux entraînements sur trois tiennent. Un coup de chance ne suffit pas.
- Un essai qui n'aide pas est rejeté. Après quatre essais sans progrès, ce réseau se repose et laisse la place aux autres.
- Dans DNGE, « Restaurer » remet un ancien réseau.

**Exemple** : La case « PyTorch » montre la version installée, comme « 2.16.0+cpu ». « +cpu » veut dire version processeur : elle suffit pour ces petits réseaux.

**Conseil** : Si « PyTorch absent » s'affiche, appuie sur « Vérifier & réparer ». « PyTorch ne démarre pas » veut dire qu'il est installé mais que Windows refuse un de ses fichiers : la raison est écrite dessous. Atlas agrandit tant que la mémoire libre le permet : plus ton PC en a, plus ses réseaux peuvent grandir. Ces réseaux sont petits et spécialisés. Ils ne remplacent pas l'IA du chat.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/dnge-anre.webp" alt="Capture : DNGE et ANRE : créer des réseaux" width="620">

Voir aussi : [Les familles d'architectures et les croisements](#familles-reseaux) · [Les modes de l'intelligence évolutive](#evolutive-mode) · [Guardian : protéger le PC](#limites-guardian) · [Préparer les poids et les modules](#poids-prepares)

<a name="familles-reseaux"></a>
### Les familles d'architectures et les croisements

ANRE range les architectures qui se ressemblent en familles. En option, chaque famille a le temps de faire ses preuves, et deux familles peuvent se croiser.

**Pourquoi ?** Sans familles, seules les quatre meilleures architectures ont des descendants. Une idée différente, encore faible, disparaît tout de suite.

**Comment faire**

- Ouvre « Recherche neuronale — ANRE », partie « Familles d'architectures ».
- Coche « Chercher par familles, avec croisements » pour essayer. Décoche-la pour revenir à la recherche habituelle.
- « Nouvelle, protégée » : elle garde ses chances pendant deux générations.
- « Ne progresse plus » : quatre générations sans progrès, elle laisse sa place. La famille de la meilleure architecture continue toujours.
- Un enfant sur quatre environ a deux parents : il lit le texte comme l'un et raisonne comme l'autre.
- Une bonne architecture qui a peu d'enfants passe avant une autre déjà très essayée.

**Exemple** : « périodique » est faible au début sur beaucoup d'exercices, mais c'est elle qui sait reconnaître pair et impair.

**Conseil** : Cette recherche est à l'essai, coupée au départ. Sur 60 comparaisons à budget égal, elle fait 52,2 % de bonnes réponses contre 50,8 % : l'écart est trop petit pour être sûr. Ces petits réseaux ne changent pas les réponses de la discussion.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/familles-reseaux.webp" alt="Capture : Les familles d'architectures et les croisements" width="620">

Voir aussi : [DNGE et ANRE : créer des réseaux](#dnge-anre) · [Comment ton IA se développe, et comment t'en rendre compte](#ia-se-developpe) · [Atlas Neural Live : voir Atlas travailler en 3D](#neural-live)

<a name="limites-guardian"></a>
### Guardian : protéger le PC

Guardian surveille ton PC et ralentit, suspend ou arrête les moteurs évolutifs qui dépassent tes limites.

**Comment faire**

- Ouvre « Protection — Guardian ».
- « Budget CPU » : 40 % au départ.
- « Threads » : 0 veut dire la moitié des cœurs. « RAM maximum » : 0 veut dire 25 %.
- Réserves : 2 Gio de mémoire pour Windows et 10 Gio de disque.
- Températures : pause à 85 °C et arrêt à 95 °C pour le processeur, 80 et 90 °C pour la carte.
- « Autoriser le GPU » est décoché au départ.
- Pauses : sur batterie, sous 40 % de batterie, ou pendant que tu utilises Atlas.
- Appuie sur « Appliquer les limites ».

**Exemple** : PC portable qui chauffe : budget CPU à 20 %, pause à 75 °C.

**Conseil** : Windows ne donne pas toujours la température du processeur : « non mesurable » s'affiche alors. Si tu as choisi un profil dans « Configuration », le budget du processeur et la mémoire sont les mêmes des deux côtés : change-les où tu veux.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/limites-guardian.webp" alt="Capture : Guardian : protéger le PC" width="620">

Voir aussi : [Pause et arrêt d'urgence](#evolutive-urgence) · [Les jauges CPU, GPU, RAM et VRAM](#charge-pc)

<a name="rapport-jour"></a>
### Le rapport du jour

Le rapport résume ce que les moteurs ont appris, créé et rejeté dans la journée. En indépendance stricte, le moteur peut également retrouver des extraits de la mémoire locale avec certaines questions comme « Qu'est-ce qu'un produit scalaire ? » ou « Explique le stockage ». Les extraits sont cités, non vérifiés, et ne sont pas une synthèse. Une question factuelle inconnue n'implique pas que sa réponse soit non. Les discussions éphémères ou exclues et la mémoire désactivée n'accèdent pas aux fiches ni aux faits appris. Les calculs techniques et composés acceptent des formulations précises en français, avec unités ; leur contrôle natif (72 calculs et 8 demandes hors domaine) apparaît dans « Ses progrès ». Il ne mesure pas la maîtrise générale du langage. L'interprète appris complète la grammaire du mode strict après son entraînement automatique. Il peut reconnaître certaines demandes de définition, d'explication ou de fonction, puis retrouver un extrait de source réellement disponible. « Ses progrès » montre les résultats du dernier candidat et les abstentions. Il ne constitue pas un moteur de compréhension générale ; un modèle non validé n'est pas utilisé. Après une réponse documentaire en mode strict, « Et son rôle ? », « Un exemple ? » ou « Et les sources ? » peuvent reprendre le sujet précédent si la mémoire est autorisée. Atlas relit les sources actives, sans inventer d'extrait. Le calcul d'un pont diviseur ou de résistances en parallèle utilise un banc CC idéal, non une carte physique. Les résultats du contrôle sont visibles dans « Ses progrès ». En indépendance stricte, certaines questions fermées (« Est-ce que le zaro est un mammifère ? ») peuvent retrouver des affirmations simples ou leurs négations dans les dernières fiches web actives. Atlas montre les extraits et signale les oppositions lexicales, sans les valider ni les ajouter à ses faits. Les résultats du dernier contrôle apparaissent dans « Ses progrès » si le programme web est autorisé. Ce contrôle est borné à 60 fiches et 1 500 phrases ; aucune conclusion n'est tirée de l'absence d'une affirmation, et plusieurs sites peuvent copier la même information. En mode strict, « Écris une fonction Python pour calculer le PGCD », « Écris une fonction Python pour calculer la factorielle », « Écris une fonction Python pour trier une liste d'entiers » et « Écris une fonction Python pour tester la primalité » proposent des exemples du petit registre local. Atlas teste chaque fonction sur 40 cas avant de la montrer. Aucun code libre fourni par la discussion n'est exécuté. Le bilan de ces contrôles est dans « Ses progrès ». Le Studio habituel reste disponible ; ce registre ne génère pas des projets arbitraires. Atlas peut aussi relier certaines déclarations web avec des règles universelles explicites (« Tout X est un Y », « Chaque X a un Y ») en mode strict. La réponse montre la chaîne des sources et une conclusion conditionnelle. Une prémisse contredite bloque la chaîne ; une négation de la conclusion est affichée. Atlas ne tire pas de règle générale d'un seul exemple et ne valide pas les déclarations. La recherche est limitée à trois règles successives et aux dernières fiches actives. Pour lire un fichier sans LLM, joins-le à la discussion en mode strict et écris « Résume ce document », « Compte les mots du document » ou « Recherche dans le document : tension ». Atlas analyse le texte extrait par ses lecteurs habituels, affiche les passages réels et leur position, et indique si la lecture est partielle (40 000 caractères par fichier). Le résumé est un aperçu extractif, pas une interprétation générale. Les images restent hors du périmètre de cette lecture. Les documents joints à une discussion éphémère sont supprimés à sa fermeture. Tu peux composer des opérations de programmation en mode strict : « Écris une fonction Python pour supprimer les doublons puis trier la liste puis calculer la somme ». Atlas construit le programme à partir de deux à quatre étapes connues (nombres premiers, positifs, doublons, tri, inversion, somme ou comptage). La somme et le comptage doivent terminer la chaîne. Le programme est vérifié sur 40 cas avant affichage. Cela ne remplace pas le Studio de programmation général. Une fiche web peut déclarer explicitement le sens d'un sigle, par exemple « RAM signifie mémoire vive ». Si tu demandes « Que signifie RAM ? » en mode strict, Atlas peut retrouver cette déclaration et des extraits sur son développement. Si plusieurs développements coexistent, il les indique sans supposer qu'ils ont le même sens. Cette association reste non vérifiée, et seules les fiches actives sont consultées. Tu peux formuler le même programme autrement : « Je voudrais une fonction Python qui garde les nombres positifs, enlève les répétitions puis range les valeurs dans l'ordre croissant ». En mode strict, un interprète appris identifie les étapes connues et s'abstient si le sens est incertain. Avec la mémoire autorisée, demande ensuite « Teste ce programme sur \[5,2,-1,5,3\] » ou « Ajoute ensuite calculer la somme ». Atlas reprend le plan du dernier échange de cette discussion et contrôle le résultat. Il ne lance pas de code libre, de commande système ou de projet. Le contrôle de compréhension est visible dans « Ses progrès » ; il ne mesure que le domaine du registre. En mode strict, écris « Réponds aux questions suivantes : », puis deux à cinq demandes indépendantes, une par ligne ou séparées par un point-virgule. Atlas peut traiter un calcul, une recherche documentaire et une demande Python dans la même réponse, chacun avec son propre moteur. Il signale les demandes qu'il ne comprend pas. Les réponses ne deviennent pas des instructions pour les demandes suivantes ; ce mode ne lance pas des tâches système ou des projets autonomes. Si une composition Python native échoue au contrôle, Atlas peut essayer une autre implémentation connue du tri, de la déduplication ou de la primalité. Il la propose seulement si deux séries de contrôles sont réussies. Sinon il s'abstient. Le rapport mentionne les variantes de repli testées ; cela ne signifie pas qu'Atlas peut réparer n'importe quel logiciel. En indépendance stricte, la synthèse par exemples permet aussi de faire découvrir une fonction à Atlas sans connaître son nom. Dans le chat, écris par exemple : Apprends une fonction : -4 -\> 17 -1 -\> 2 2 -\> 5 5 -\> 26 Vérifie : -7 -\> 50 8 -\> 65 Saisis les exemples sous forme de lignes, sans puces. Pour deux entrées, utilise par exemple \[2,3\] -\> 5 ; pour du texte, utilise des guillemets doubles et pour un résultat booléen true ou false. Il faut 4 à 16 exemples d'entraînement et 2 à 16 exemples de validation, avec toutes les entrées distinctes. Atlas cherche une expression parmi des opérations arithmétiques, comparaisons et transformations de texte ; il ne consulte pas le contrôle réservé avant le choix de l'expression. Une réussite ne prouve pas une correction générale ; un échec entraîne une abstention, pas une modification d'Atlas. Aucun fichier n'est exécuté ou modifié. Le rapport « Ses progrès » présente le banc synthétique (3/4 au premier contrôle, dont une abstention justifiée). Le mode Ollama reste disponible. En mode strict, après une réponse native, « Qu'as-tu compris de ma demande ? » indique la voie utilisée, le sujet documentaire s'il a été identifié et si le moteur a dû s'abstenir. Après une réponse documentaire, « Même question sur : processeur » recherche de nouveaux extraits actifs sur ce sujet. Aucun accès aux autres discussions. Après une synthèse par exemples, « Corrige la fonction : » permet d'ajouter une à huit lignes entrée -\> résultat, suivies du bloc « Vérifie : » avec de nouveaux exemples indépendants. Les anciens contrôles restent obligatoires sauf si l'entrée devient explicitement un exemple corrigé. « Vérifie la fonction : » suivi directement du bloc « Vérifie : » ajoute uniquement des contrôles. Cela ne fonctionne que dans la discussion courante avec mémoire autorisée : pas de copie des exemples dans la base évolutive ou de modification d'Atlas. Pour les traitements de listes de données, « Programme natif : » suivi d'un objet JSON contenant etapes et validation produit une fonction Python. Exemple : Programme natif : {"etapes":\[{"map":"x\*2"},{"filter":"x\>3"}\],"validation":\[\[\[1,2\],\[4\]\],\[\[3\],\[6\]\],\[\[\],\[\]\]\]} Les étapes autorisées sont map (transformer), filter (condition), reduce (sum, min, max ou count, en dernier). Les expressions peuvent employer x, des constantes, des calculs et comparaisons, des conditions Python, abs, len et des champs d'enregistrement comme x\["prix"\]. Trois à seize cas distincts, jusqu'à 64 éléments par liste et huit étapes. Atlas interprète puis contrôle le code compilé avant de le remettre. Les entrées invalides ou les résultats divergent : abstention. Pas d'import, d'accès fichiers/réseau ni de code arbitraire. Le code remis n'est pas appliqué au projet et sa validité hors tests reste à vérifier. Le rapport « Ses progrès » montre quatre cas d'usage synthétiques, pas un score de maîtrise de tous les domaines.

**Comment faire**

- Ouvre l'intelligence évolutive.
- Appuie sur « Rapport du jour ».
- Change la date pour voir un autre jour.

**Exemple** : « 0 réseau créé » est normal si le mode ne lance pas DNGE.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/rapport-jour.webp" alt="Capture : Le rapport du jour" width="620">

Voir aussi : [ACEE : raisonner sans modèle de langage](#acee) · [DNGE et ANRE : créer des réseaux](#dnge-anre)

<a name="cooperation-native"></a>
### Comment Atlas compose plusieurs compétences sans LLM

En mode Indépendance stricte, Atlas compose des calculs bornés. Les compétences peuvent transmettre leurs résultats à une autre étape, avec une vérification exacte : ce ne sont pas des synapses nouvellement entraînées.

**Comment faire**

- Dans le chat, écris « Convertis 0x2A en décimal puis ajoute 5 ».
- Pour une chaîne explicite, écris « Chaîne native : » suivi d'une liste JSON d'étapes operation et arguments, par exemple \[{"operation":"hex","arguments":\["0x2A"\]},{"operation":"addition","arguments":\["\$1",5\]}\]. Les références \$1 à \$8 désignent les résultats antérieurs. Opérations : hex, addition, ohm, parite, inversion.
- « Projet natif : » accepte le même objet etapes et validation que Programme natif, ou entrainement et validation de la synthèse par exemples, puis propose traitement.py, main.py et test\_traitement.py après validation. Aucun fichier du PC n'est modifié.
- Dans « Ses progrès », le contrôle quotidien de chaînes affiche les bonnes réponses et les refus attendus. « Examen externe natif : » accepte 3 à 32 contrôles sous forme de liste JSON {etapes, attendu}, sans entraîner ni modifier la mémoire évolutive.
- « Bilan autonomie native » affiche ce dernier contrôle si la mémoire est autorisée.

**Exemple** : Convertis 0x2A en décimal puis ajoute 5 : 47.

**Conseil** : La voie neuronale n'est annoncée que si l'expert actif a effectivement publié le résultat vérifié. Sinon Atlas effectue un calcul exact. Le nouveau réseau de parité d'une somme hexadécimale est une tâche d'entraînement séparée ; les examens des chaînes ne sont pas un score d'intelligence générale.

Voir aussi : [Comment ton IA se développe, et comment t'en rendre compte](#ia-se-developpe) · [Elle s'invente des exercices et se règle seule](#exercices-inventes)

<a name="intelligence-native"></a>
### Comment employer le routeur appris et les savoir-faire natifs

Dans le mode Indépendance stricte, le routeur apprend à classer cinq opérations à partir de formulations françaises et anglaises. Il s'entraîne dans Guardian sur CPU, sans LLM, puis n'est activé que si les contrôles réservés réussissent. La fusion automatique de deux réseaux de même architecture et même matière est essayée au plus une fois par semaine et gardée seulement si la validation progresse sans régression scellée. « Synthèse native : batterie lithium ; sécurité ; capacité » recherche séparément chaque aspect dans les notes actives. Les extraits sont cités, et les aspects absents signalés ; sans mémoire autorisée la recherche est bloquée. « Graphe de programme natif : » accepte en JSON noeuds (nom, source, etapes), sortie (liste des noms), validation (au moins trois couples entrée/résultats). Les nœuds référencent uniquement une source antérieure ou entree, et emploient les opérations du programme natif. Aucun fichier écrit. « Examen d’autonomie natif : » accepte quatre à 32 objets moteur, entree, attendu (moteurs chaîne, langage, causal et programme, null pour un rejet attendu). Les résultats par moteur distinguent les abstentions des moteurs indisponibles ; le jeu externe n'est pas réutilisé pour apprendre. Le contrôle quotidien est distinct, synthétique. DNGE expérimente aussi la division d'une couche dense en deux groupes entraînés séparément, puis recomposés : même architecture et aucun neurone neuf. Le réseau parent reste conservé. Dans l'entraînement en commun, une médiane validée localement peut éviter une dégradation de la moyenne des contributions. DNGE expérimente aussi un transfert entre architectures différentes sur une même matière : un réseau archivé guide un candidat par distillation. Le carnet compare le réseau actif, un témoin entraîné sans imitation et le candidat. Seul un gain validé sans régression scellée autorise l'activation. CPU uniquement pour cette expérience, sans Ollama. Comparaison native : « Compare disque SSD et disque HDD sur vitesse » ou « Compare disk SSD with disk HDD regarding speed ». Atlas relit les extraits des deux sujets, identifie les données manquantes et cite les preuves locales ; il ne déclare pas de gagnant. « Et sur capacité ? » reprend les deux sujets dans la même discussion autorisée. La synthèse de fonctions sur exemples cherche aussi, en cas d'échec de sa grammaire initiale, une condition numérique et deux branches. L'examen externe accepte désormais le moteur fonction, dont entree contient exemples (entrainement, validation) et entree (nouvelle liste d'arguments distincte des exemples), et attendu reste le résultat externe. Dans l'entraînement en commun de plusieurs appareils, si la moyenne, la médiane et les contributions individuelles ne progressent pas, Atlas peut essayer une fraction de la mise à jour commune. Le carnet indique le pas fédéré retenu ; aucune baisse du score de validation n'est acceptée. Pour une matière dont le réseau est presque parfaitement maîtrisé, Atlas teste aussi une architecture plus petite, avec et sans distillation du parent. Cette expérience exige une réduction réelle des paramètres et aucun recul sur la validation et le meilleur test scellé. Le parent reste disponible. La RAM estimée n'est pas une mesure de consommation réelle. « Question documentée : capacitor electrical energy » ou « What is a capacitor? », « ¿Qué es un condensador? », « Was ist ein Kondensator? » recherche des passages locaux contenant tous les termes du sujet, sans traduction ni invention. Les hôtes distincts ne garantissent pas des sources indépendantes. Le curriculum ignore les pages dont le corps ne correspond plus à l'empreinte collectée. Dans les programmes natifs, sort accepte asc ou desc (entiers), take un nombre de 0 à 64 et group-count un champ texte (sortie liste de clé et nombre). Le concours distribué peut archiver une architecture alternative validée au lieu de la perdre ; elle reste inactive pour servir de donneur. Dans l'examen externe, le moteur document accepte entree avec question et extraits (liste de phrases) : attendu contient langue, sujet, extraits, ou null. Le bilan distingue couverture, réponses justes, refus attendus et stabilité du modèle ; il ne constitue pas un score d'intelligence générale.

**Comment faire**

- Active l'intelligence évolutive et attends le contrôle quotidien visible dans « Ses progrès ».
- Dans le chat strict, écris « Plan appris : convertis 0x2a en décimal puis ajoute 5 au résultat puis parité du résultat ». Une clause non reconnue arrête le plan entier.
- « Modèle causal natif : » accepte un objet JSON avec variables (nom, parents, p), requete, observation et intervention. Le calcul exact distingue une observation d'une intervention. Les relations sont des hypothèses fournies, pas des faits découverts.
- « Mémorise un savoir-faire natif : » accepte un objet JSON nom, entrainement, validation, avec quatre à seize exemples d'entraînement et deux à seize réservés. Entrées entières, sorties entières ou booléennes. Le skill est créé dans ta bibliothèque habituelle, sans écraser un autre.
- « Utilise un savoir-faire natif : » accepte nom et entrees. Les contrôles sont revérifiés avant chaque calcul. Sans mémoire autorisée aucun skill n'est enregistré ou lu. Éteins ou supprime le skill dans la bibliothèque pour empêcher sa réutilisation.

**Exemple** : Mémorise un savoir-faire natif : {"nom":"increment","entrainement":\[\[\[1\],2\],\[\[2\],3\],\[\[3\],4\],\[\[4\],5\]\],"validation":\[\[\[5\],6\],\[\[6\],7\]\]} ; puis Utilise un savoir-faire natif : {"nom":"increment","entrees":\[10\]} donne 11.

**Conseil** : Le contrôle du routeur mesure des plans typés et des refus attendus sur un petit corpus réservé, pas la compréhension universelle. La fusion de poids reste limitée aux architectures identiques ; la distillation peut transférer des sorties entre architectures différentes de même matière. Les savoir-faire validés sur quelques exemples ne sont pas prouvés pour tous les cas.

Voir aussi : [Comment Atlas compose plusieurs compétences sans LLM](#cooperation-native) · [Comment ton IA se développe, et comment t'en rendre compte](#ia-se-developpe)

<a name="theme-13_labo"></a>
## Labo sécurité

<a name="labo-appareils"></a>
### Contrôler un appareil ou un site

Le Labo vérifie quelles portes (ports) sont ouvertes sur tes appareils, et si ton site est bien réglé.

**Pourquoi ?** Un service oublié et visible sur le réseau est une entrée possible pour un pirate.

**Comment faire**

- Ouvre « Labo sécurité ».
- Choisis « Un appareil de mon réseau » ou « Mon site Internet ».
- Écris l'adresse et un nom.
- Coche « C'est à moi », puis « Ajouter ».
- Lance le contrôle.

**Exemple** : 192.168.1.20 pour un NAS, monsite.fr pour un site.

**Conseil** : Pour un site, Atlas demande d'y déposer un petit fichier : c'est la preuve qu'il est à toi. Contrôler le système d'un autre sans accord est interdit.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/labo-appareils.webp" alt="Capture : Contrôler un appareil ou un site" width="620">

Voir aussi : [L'adresse IP de ce PC](#adresse-ip) · [Lire un rapport](#labo-rapports) · [Les ports utilisés par Atlas](#ports-reseau)

<a name="labo-code"></a>
### Chercher des failles dans mon code

Atlas lit les fichiers d'un dossier et cherche des erreurs de sécurité connues. Il ne modifie rien.

**Comment faire**

- Écris le chemin du dossier.
- Appuie sur « Analyser ».
- Lis le rapport.

**Exemple** : C:\\Projets\\MonJeu

**Conseil** : Une alerte peut être fausse, et une faille peut échapper à Atlas.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/labo-code.webp" alt="Capture : Chercher des failles dans mon code" width="620">

Voir aussi : [Lire un rapport](#labo-rapports) · [Corriger un code existant](#studio-corriger)

<a name="labo-fichier"></a>
### Comprendre un fichier inconnu

Atlas décrit un programme sans jamais le lancer : type, bibliothèques, autorisations et textes.

**Comment faire**

- Choisis le fichier.
- Appuie sur « Analyser ».
- Lis le rapport.

**Exemple** : Un .apk qui demande l'accès aux SMS mérite ta méfiance.

**Conseil** : Ce n'est pas un antivirus. Aucune alerte ne prouve pas que le fichier est sain.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/labo-fichier.webp" alt="Capture : Comprendre un fichier inconnu" width="620">

Voir aussi : [Lire un rapport](#labo-rapports) · [Docker, le bac à sable](#docker)

<a name="labo-rapports"></a>
### Lire un rapport

Chaque contrôle donne un rapport gardé sur ton PC.

**Comment faire**

- Rouge : à corriger vite.
- Orange : à améliorer.
- Vert : pour information.
- « Expliquer » demande le détail à ton IA locale.

**Exemple** : « Telnet ouvert » en rouge : désactive-le dans les réglages de l'appareil.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/labo-rapports.webp" alt="Capture : Lire un rapport" width="620">

Voir aussi : [Contrôler un appareil ou un site](#labo-appareils) · [Chercher des failles dans mon code](#labo-code)

<a name="labo-defis"></a>
### Les défis

Dix défis simulés pour apprendre les failles et surtout comment s'en protéger.

**Comment faire**

- Choisis un défi et réponds.
- Lis l'explication et la protection.
- « Faire passer les défis à mon IA » transforme ses erreurs en leçons.

**Exemple** : Tout est simulé dans Atlas : tu ne risques rien.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/labo-defis.webp" alt="Capture : Les défis" width="620">

Voir aussi : [Contrôler un appareil ou un site](#labo-appareils) · [Les leçons apprises en ligne](#lecons)

<a name="theme-13b_labo_neuronal"></a>
## Laboratoire neuronal

<a name="labo-neuronal"></a>
### Fabriquer une variante d'une IA

Le Laboratoire neuronal modifie l'intérieur d'une IA, écrit le résultat dans un nouveau fichier, puis le compare à l'originale.

**Pourquoi ?** Tu cherches une IA plus légère ou meilleure pour ton usage, avec des mesures et pas seulement une impression.

**Comment faire**

- Ouvre « Laboratoire IA », puis « Laboratoire neuronal ».
- Choisis ce que tu veux faire et l'IA de départ.
- Appuie sur « Lancer l'essai ». Tu peux discuter pendant ce temps : tes messages passent avant.

**Exemple** : Coche « Essayer trois réglages » : Atlas fait trois variantes, les note et désigne la meilleure.

**Conseil** : C'est expérimental. L'IA de départ n'est jamais modifiée. Commence par une petite IA : un essai dure quelques minutes, contre une heure ou plus pour une grande.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/labo-neuronal.webp" alt="Capture : Fabriquer une variante d'une IA" width="620">

Voir aussi : [Savoir si une IA est meilleure](#noter-ia) · [Comment Atlas apprend vraiment](#facons-apprendre) · [Les outils étudiés pour le labo](#outils-labo)

<a name="alleger-ia"></a>
### Alléger une IA

Alléger garde la même IA dans un fichier plus petit, avec des nombres moins précis. On dit aussi quantifier.

**Pourquoi ?** Une IA plus petite tient mieux dans la carte graphique et répond souvent plus vite.

**Comment faire**

- Choisis « Alléger une IA ».
- Choisis un format : Q8 est presque sans perte, Q4 est le plus courant, Q3 perd davantage.
- Lance l'essai et regarde la note.

**Exemple** : Une IA de 8,5 Go en Q8 devient un fichier d'environ 5 Go en Q4.

**Conseil** : Pars du fichier le plus précis que tu as. Alléger une IA déjà en Q4 l'abîme plus que télécharger la bonne version dans « Catalogue IA ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/alleger-ia.webp" alt="Capture : Alléger une IA" width="620">

Voir aussi : [Fabriquer une variante d'une IA](#labo-neuronal) · [Savoir si une IA est meilleure](#noter-ia) · [Économiser la mémoire de la carte](#economie-vram)

<a name="melanger-ia"></a>
### Mélanger deux IA

Mélanger calcule la moyenne des neurones de deux IA de la même famille et de la même taille.

**Pourquoi ?** Le mélange garde parfois les qualités des deux, sans aucun entraînement ni carte graphique.

**Comment faire**

- Choisis « Mélanger deux IA de la même famille ».
- La liste « Seconde IA » ne montre que les IA compatibles.
- Règle la part de la seconde, puis lance l'essai.

**Exemple** : Deux variantes de Qwen3 8B, l'une douée en code, l'autre en français, à 50 %.

**Conseil** : Un mélange peut aussi être moins bon que les deux. Le premier essai télécharge 60 Mo d'outils, et il faut de la place : environ 16 Go pendant le travail pour une IA de 8 milliards de paramètres.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/melanger-ia.webp" alt="Capture : Mélanger deux IA" width="620">

Voir aussi : [Fabriquer une variante d'une IA](#labo-neuronal) · [Savoir si une IA est meilleure](#noter-ia)

<a name="retirer-couches"></a>
### Essayer une nouvelle architecture

Une IA est un empilement de couches. Atlas peut en retirer quelques-unes, là où elles se ressemblent le plus en général.

**Pourquoi ?** Une IA plus courte calcule moins à chaque mot. C'est aussi une façon simple de voir à quoi servent ses couches.

**Comment faire**

- Choisis « Retirer des couches ».
- Commence par 1 ou 2.
- Lance l'essai.

**Exemple** : Une IA de 28 couches passe à 26.

**Conseil** : Le résultat est souvent moins bon, surtout avec une petite IA. Atlas le mesure et refuse alors de la mettre par défaut.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/retirer-couches.webp" alt="Capture : Essayer une nouvelle architecture" width="620">

Voir aussi : [Fabriquer une variante d'une IA](#labo-neuronal) · [Savoir si une IA est meilleure](#noter-ia)

<a name="noter-ia"></a>
### Savoir si une IA est meilleure

Les deux IA répondent aux mêmes 48 questions : calcul, logique, connaissances, français, code et respect des consignes. Atlas corrige lui-même.

**Pourquoi ?** Sans les mêmes questions et les mêmes réglages, une comparaison ne prouve rien.

**Comment faire**

- Pour deux IA déjà installées, choisis « Comparer deux IA déjà installées ».
- Lis le résultat dans « Mes essais ».
- « Voir le détail » montre la note de chaque capacité, la vitesse et la taille.

**Exemple** : 34 bonnes réponses contre 33 : « À peu près pareil », car un si petit écart peut venir du hasard.

**Conseil** : Les refus inutiles sont comptés à part et ne changent jamais la note : une IA qui refuse moins n'est pas plus intelligente. 48 questions donnent une idée, pas une vérité sur tous les sujets.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/noter-ia.webp" alt="Capture : Savoir si une IA est meilleure" width="620">

Voir aussi : [Comparer deux IA](#comparer-ia) · [Utiliser une variante, ou revenir en arrière](#adopter-variante) · [Le niveau : Normal, Non censuré ou Extrême](#non-censure)

<a name="adopter-variante"></a>
### Utiliser une variante, ou revenir en arrière

« Adopter » fait d'une variante ton IA par défaut. Atlas la vérifie aussitôt en service.

**Pourquoi ?** Une variante peut être bonne à l'essai et décevante ensuite. Si elle régresse, Atlas remet l'IA précédente tout seul.

**Comment faire**

- Dans « Mes essais », appuie sur « Adopter ».
- Attends la fin de la vérification.
- « Revenir à l'IA précédente » annule quand tu veux.
- « Ne garder que les meilleures » efface les autres fichiers.

**Exemple** : Après une mise à jour du moteur, « Refaire les épreuves » vérifie que ta variante tient toujours ses résultats.

**Conseil** : Une variante moins bonne que l'originale, ou issue d'une IA sans refus, ne peut pas être mise par défaut. Elle reste utilisable dans la liste du chat.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/adopter-variante.webp" alt="Capture : Utiliser une variante, ou revenir en arrière" width="620">

Voir aussi : [Choisir l'IA par défaut](#ia-par-defaut) · [Savoir si une IA est meilleure](#noter-ia) · [Supprimer une IA du PC](#supprimer-ia)

<a name="outils-labo"></a>
### Les outils étudiés pour le labo

Cette liste dit quels outils connus Atlas utilise, lesquels sont ailleurs, et lesquels il a seulement étudiés.

**Pourquoi ?** Plusieurs demandent PyTorch et une carte bien prise en charge. Atlas préfère le dire plutôt que montrer un bouton qui échoue.

**Comment faire**

- « Intégré » : il sert dans cet écran.
- « Ailleurs dans Atlas » : ouvre l'écran indiqué.
- « Étudié, pas installé » : lis pourquoi.

**Exemple** : Heretic retire les refus d'une IA en modifiant ses neurones. Atlas ne le lance pas, mais il peut noter une IA déjà modifiée ainsi et la comparer à l'originale.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/outils-labo.webp" alt="Capture : Les outils étudiés pour le labo" width="620">

Voir aussi : [Mélanger deux IA](#melanger-ia) · [Entraîner avec ma mémoire](#entrainer-memoire) · [Le niveau : Normal, Non censuré ou Extrême](#non-censure)

<a name="theme-14_reseau"></a>
## Plusieurs machines

<a name="reseau-calcul"></a>
### Activer ou désactiver un PC relié

Un PC accepté une fois se reconnecte tout seul dès qu'Atlas y est ouvert, et reste dans la liste même éteint.

**Pourquoi ?** Tu relies tes PC une fois, puis tu choisis d'un clic qui travaille.

**Comment faire**

- « Inviter un PC » en ajoute un.
- L'interrupteur « Activé » le met en pause : il ne travaille plus et n'échange plus rien, mais il garde sa place.
- Remets-le quand tu veux : il repart aussitôt.
- « Retirer » coupe la liaison pour de bon.

**Exemple** : Tu joues sur le PC du salon : désactive-le ici, puis réactive-le après.

**Conseil** : Un prêt pour quelques heures ne se reconnecte pas après sa fin. C'est la même liste que « Mes autres PC » : rien à relier deux fois. Avec « Experts réseau », chaque PC activé donne aussi un avis avec sa propre IA.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/reseau-calcul.webp" alt="Capture : Activer ou désactiver un PC relié" width="620">

Voir aussi : [Inviter un autre PC d'un clic](#parc-autres-pc) · [Partager l'apprentissage entre tes PC](#savoir-partage) · [Inscrire une machine à la main](#inscrire-machine)

<a name="inscrire-machine"></a>
### Inscrire une machine à la main

Un PC sans fenêtre, comme un serveur, peut répondre avec son propre modèle. Pour un PC où Atlas s'ouvre normalement, invite-le plutôt d'un clic.

**Pourquoi ?** Deux PC donnent deux avis ou se partagent le travail. Leur mémoire n'est pas réunie.

**Comment faire**

- Sur l'autre PC, installe Atlas et un modèle, puis ferme Atlas.
- Lance NOEUD\_ATLAS.bat et écris l'adresse IP de cet autre PC.
- Il affiche un identifiant, un secret et une empreinte : laisse sa fenêtre ouverte.
- Sur ton PC, ouvre « Réseau de calcul », puis « Inscrire une machine à la main », et recopie ces informations.
- Appuie sur « Vérifier et inscrire ».

**Exemple** : Adresse https://192.168.1.50:9443, où 192.168.1.50 est l'adresse de l'autre PC.

**Conseil** : « Tester les connexions » montre la mémoire, la carte et la vitesse de chaque PC, et s'il est prêt. Une demande ne part qu'aux PC prêts ; le plus rapide relit. « Retirer » coupe son accès. Vérifie l'empreinte sur l'écran de l'autre PC, pas par message. L'adresse affichée ci-dessus est celle de CE PC.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/inscrire-machine.webp" alt="Capture : Inscrire une machine à la main" width="620">

Voir aussi : [Activer ou désactiver un PC relié](#reseau-calcul) · [L'adresse IP de ce PC](#adresse-ip) · [La case Experts réseau](#experts-reseau) · [Les ports utilisés par Atlas](#ports-reseau) · [Un autre PC refuse la connexion](#noeud-refuse)

<a name="ports-reseau"></a>
### Les ports utilisés par Atlas

Atlas n'ouvre aucun port sur Internet. Seuls les PC que tu relies ont besoin d'un port sur ton réseau.

**Comment faire**

- 11435 : le moteur Ollama d'Atlas, réservé à ce PC.
- 9443 : un PC relié avec NOEUD\_ATLAS.bat.
- 9553 : un PC relié avec NOEUD\_MODELE.bat.
- 9600 et suivants : un rig.
- 47814 : le mini-datacenter, sur ce PC, quand il est démarré.
- 47815 : les invitations entre tes PC, par Tailscale, ou sur le réseau de la maison si tu l'as coché.
- Si le pare-feu bloque, autorise seulement le port utile, sur le réseau privé.

**Exemple** : Règle d'entrée TCP 9443 sur l'autre PC, limitée à l'adresse de ton PC principal.

**Conseil** : Ne redirige jamais ces ports depuis ta box. Pour l'extérieur, utilise un VPN.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/ports-reseau.webp" alt="Capture : Les ports utilisés par Atlas" width="620">

Voir aussi : [Inscrire une machine à la main](#inscrire-machine) · [« Port 11435 occupé »](#port-occupe) · [L'adresse et le port de l'interface d'Atlas](#adresse-interface)

<a name="cluster-ressources"></a>
### Limiter les ressources de ce PC

Ces budgets disent quelle part de ce PC peut servir au modèle réparti entre plusieurs machines.

**Comment faire**

- « Calcul » : automatique ou processeur.
- « Rôle » : garde « Couches neuronales », l'autre choix est expérimental.
- « Threads », « RAM » et « VRAM » : ajuste le curseur ou sa valeur numérique ; 0 veut dire automatique. Sur un PC sans GPU dédié, la VRAM n'est pas nécessaire.
- « Budget poids sur disque » et « Charger les couches depuis le disque » vont ensemble, pour un PC qui manque de mémoire.
- « Dossier neuronal » : où sont les gros fichiers du modèle.
- Appuie sur « Enregistrer les ressources », puis redémarre NOEUD\_MODELE.bat.

**Exemple** : PC de 32 Go que tu utilises aussi pour travailler : budget RAM à 16.

**Conseil** : Ces budgets guident la répartition. Windows ne les impose pas. Avec un profil de « Configuration », le processeur et les mémoires sont réglés là-bas, ou ici. Avec un seul PC, tu peux ignorer cet écran.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/cluster-ressources.webp" alt="Capture : Limiter les ressources de ce PC" width="620">

Voir aussi : [Entraîner sur plusieurs PC](#cluster-entrainement) · [Budgets de mémoire du rig](#rig-memoire) · [Guardian : protéger le PC](#limites-guardian)

<a name="moteur-externe"></a>
### Brancher un autre moteur local

Si tu fais déjà tourner un autre serveur d'IA sur ce PC, Atlas peut l'utiliser.

**Comment faire**

- Démarre ton serveur sur 127.0.0.1.
- Ouvre « Cluster intelligent », partie « Autre moteur local ».
- Écris son port, puis « Enregistrer le moteur local ».
- 0 désactive cette liaison.

**Exemple** : 8080 pour un serveur llama.cpp lancé avec ses réglages habituels.

**Conseil** : Il doit proposer les adresses /v1/models et /v1/chat/completions. Pour Strata, installe d'abord le moteur depuis son dépôt officiel et démarre-le sur cette machine. Choisis le profil Strata, le port (8080 par défaut), les limites de contexte et de réponse compatibles avec ton installation, puis l'effort de réflexion. Enregistre et teste la liaison avant de sélectionner le modèle atlas-ext dans le chat. Si Strata exige une clé, définis ATLAS\_STRATA\_API\_KEY dans l'environnement du processus Atlas avant de le lancer. Atlas ne télécharge ni ne modifie les poids Strata. L'apprentissage Atlas reste distinct. Strata requiert normalement un GPU NVIDIA/AMD compatible (12 Go VRAM), 32 Go RAM et environ 80 Go de stockage selon les poids ; CPU seul : garde les moteurs habituels. La réponse s'affiche au fur et à mesure et « Arrêter » la coupe. Les images passent si le moteur annonce que son IA les voit ; sinon, règle « Images » sur « Oui, cette IA voit ». Les outils des connecteurs passent aussi ; si le moteur les refuse, Atlas répond sans eux et le dit. Port 8080 déjà pris par un autre logiciel ? Démarre ton moteur sur un autre port, par exemple 8090, et écris le même ici. Une seule grande IA à la fois : quand ce moteur répond, Atlas décharge les siennes. L'inverse n'est pas possible : arrête ton moteur (« strata launch --stop » pour Strata) avant de revenir à une IA d'Ollama, sinon la mémoire du PC peut se remplir. Si Strata vient de son application ou de son Terminal, mets-le à jour avec « strata update ». Pour une copie de son code, arrête Strata, indique son dossier de confiance et confirme « Mettre à jour Strata ». Atlas lance le script local UPDATE.bat ou update.sh, suit son code de retour et n'élève pas les droits. Sous Windows, réponds aux demandes dans la console ; sous Linux, consulte le journal (si une interaction est nécessaire, lance le script manuellement). Une installation Git dont l'origine est reconnue peut récupérer le nouveau code ; une copie ZIP nécessite de télécharger séparément une nouvelle version du projet. Les mises à jour ne sont pas automatiques.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/moteur-externe.webp" alt="Capture : Brancher un autre moteur local" width="620">

Voir aussi : [Le moteur Ollama](#moteur-ollama)

<a name="cluster-entrainement"></a>
### Entraîner sur plusieurs PC

Tes PC inscrits peuvent entraîner ensemble le modèle réparti, quand tu ne t'en sers pas.

**Comment faire**

- Coche « Autoriser LoRA sur mes corrections validées ».
- « Inactivité minimale » : 15 minutes au départ.
- « Intervalle entre cycles » : 24 heures.
- « Nouvelles corrections minimum » : 5.
- « Étapes LoRA » : 20.
- Appuie sur « Enregistrer la planification ».

**Exemple** : 60 minutes d'inactivité pour ne pas être dérangé.

**Conseil** : Le chat partagé s'arrête pendant l'entraînement. Il faut au moins 20 corrections et 5 de validation.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/cluster-entrainement.webp" alt="Capture : Entraîner sur plusieurs PC" width="620">

Voir aussi : [Entraîner avec ma mémoire](#entrainer-memoire) · [Limiter les ressources de ce PC](#cluster-ressources)

<a name="modele-reparti"></a>
### Répartir un seul modèle sur plusieurs PC

Chaque PC garde quelques couches du même modèle. Ensemble, ils font tourner un modèle trop gros pour un seul.

**Comment faire**

- Lance INSTALLER\_DISTRIBUE.bat sur chaque PC.
- Prépare le même modèle partout, en commençant par « mini ».
- Lance NOEUD\_MODELE.bat sur les PC de calcul.
- Sur le PC principal, lance ATLAS\_DISTRIBUE.bat et inscris les PC.
- Choisis « atlas-shared » dans le menu « Modèle » du chat.

**Exemple** : Les étapes complètes sont dans GUIDE\_DISTRIBUE.md, dans le dossier d'Atlas.

**Conseil** : C'est expérimental, et souvent plus lent qu'une seule bonne carte : le réseau freine. « Mini-datacenter » fait la même chose avec n'importe quelle IA GGUF, sans rien préparer sur les autres appareils.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/modele-reparti.webp" alt="Capture : Répartir un seul modèle sur plusieurs PC" width="620">

Voir aussi : [Limiter les ressources de ce PC](#cluster-ressources) · [Configurer un rig : nom, adresse et cartes](#rig-reseau) · [Inscrire une machine à la main](#inscrire-machine) · [Faire tourner une IA sur plusieurs appareils](#parc-ia)

<a name="rig-reseau"></a>
### Configurer un rig : nom, adresse et cartes

Un rig est un PC avec plusieurs cartes graphiques. Atlas lance un programme par carte.

**Comment faire**

- « Nom du rig » : ce que tu veux.
- « IPv4 privée / VPN » : l'adresse IP du rig, ou 127.0.0.1 s'il travaille seul.
- « Checkpoint » : le modèle à répartir.
- « GPU » : auto pour toutes les cartes, ou leurs numéros.
- « Ajouter un nœud CPU » : utilise aussi le processeur.
- « Port de départ » : 9600 convient.
- « Rôle » : garde « Couches ».
- Appuie sur « Enregistrer », puis lance ATLAS\_RIG.bat, option 4.

**Exemple** : GPU « 0,1 » utilise seulement les deux premières cartes.

**Conseil** : Pour l'instant, les cartes du rig doivent être détectées par CUDA (NVIDIA).

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/rig-reseau.webp" alt="Capture : Configurer un rig : nom, adresse et cartes" width="620">

Voir aussi : [L'adresse IP de ce PC](#adresse-ip) · [Budgets de mémoire du rig](#rig-memoire) · [Répartir un seul modèle sur plusieurs PC](#modele-reparti)

<a name="rig-memoire"></a>
### Budgets de mémoire du rig

Ces trois nombres limitent ce que le rig réserve.

**Comment faire**

- « Budget RAM » : mémoire du PC, 0 pour automatique.
- « Budget VRAM par GPU » : mémoire de chaque carte, 0 pour automatique.
- « Threads CPU » : 0 pour automatique.
- Appuie sur « Enregistrer ».

**Exemple** : 10 Gio par carte de 12 Go laissent de la place à l'affichage.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/rig-memoire.webp" alt="Capture : Budgets de mémoire du rig" width="620">

Voir aussi : [Configurer un rig : nom, adresse et cartes](#rig-reseau) · [Limiter les ressources de ce PC](#cluster-ressources)

<a name="android"></a>
### Atlas sur un téléphone Android

Un téléphone Android peut faire tourner un petit modèle avec l'application Termux. C'est un prototype.

**Comment faire**

- Installe Termux depuis sa source officielle.
- Copie le dossier d'Atlas dans Termux.
- Copie un petit modèle au format GGUF.
- Lance : bash ATLAS\_ANDROID.sh

**Exemple** : Un modèle de 0,6 milliard de paramètres tient dans environ 0,5 Go.

**Conseil** : Pour prêter la puissance du téléphone à ton PC, passe plutôt par « Mini-datacenter ». Il n'y a pas encore d'application .apk, ni de version iPhone. Tout est expliqué dans GUIDE\_ANDROID.md.

Voir aussi : [L'adresse et le port de l'interface d'Atlas](#adresse-interface) · [Répartir un seul modèle sur plusieurs PC](#modele-reparti) · [Faire calculer un iPhone ou un Android sans rien installer](#parc-telephone)

<a name="telephone-atlas"></a>
### Utiliser Atlas depuis ton téléphone

Ton téléphone, Android ou iPhone, devient une télécommande : c'est ton PC qui te répond, avec ton IA. Page ouverte, le téléphone l'aide aussi pour les tâches de fond. Le logo animé d'Atlas tourne à l'ouverture de la page et pendant qu'Atlas prépare sa réponse.

**Pourquoi ?** Tu peux discuter, répondre à une demande d'accord ou suivre un travail sans être devant le PC. Tailscale est le chemin privé entre tes appareils ; le code est la clé d'Atlas, demandée une seule fois.

**Comment faire**

- Sur le PC, Tailscale est installé avec Atlas. S'il manque, « Tout installer » l'ajoute.
- Installe-le aussi sur le téléphone et connecte-toi. C'est gratuit pour un usage personnel.
- Ouvre « Appareils connectés », puis « Mon téléphone », et appuie sur « Connecter mon téléphone ». Atlas règle ce PC tout seul.
- La première fois, Tailscale peut demander ton accord : Atlas ouvre la page, tu acceptes, et il reprend tout seul.
- Photographie le dessin : la page d'Atlas s'ouvre. Sans appareil photo, écris l'adresse affichée, puis les chiffres.
- Dans le navigateur du téléphone, ajoute la page à l'écran d'accueil.

**Exemple** : En courses, tu demandes « Que reste-t-il sur ma liste ? ».

**Conseil** : Page vide, ou « Connexion à ton PC… » qui dure : touche « Réessayer », puis éteins et rallume Tailscale sur le téléphone. « Ce site est inaccessible » : allume l'interrupteur de l'application Tailscale du téléphone, même sur le même Wi-Fi, et coupe tout autre VPN. Le PC doit être allumé et Atlas ouvert. Cet accord se donne une seule fois : sans lui, le téléphone ne peut pas entrer. Tailscale inscrit alors le nom de ton PC dans un registre public ; ce registre ne donne accès à rien.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/telephone-atlas.webp" alt="Capture : Utiliser Atlas depuis ton téléphone" width="620">

Voir aussi : [Ce que ton téléphone a le droit de faire](#telephone-securite) · [Suivre un travail, l'arrêter ou l'annuler](#suivre-travail) · [Atlas sur un téléphone Android](#android)

<a name="telephone-securite"></a>
### Ce que ton téléphone a le droit de faire

Un téléphone relié peut discuter, répondre à une demande, lancer une tâche déjà prête, prêter sa puissance et tout arrêter. Rien d'autre.

**Pourquoi ?** Il ne peut ni changer un réglage, ni ouvrir un accès, ni donner un accord permanent.

**Comment faire**

- Sous chaque nom, lis s'il est connecté, et s'il calcule ou sert seulement de télécommande.
- « Retirer » coupe un téléphone tout de suite.
- « Couper l'accès » ferme la porte pour tous.

**Exemple** : Téléphone perdu : retire-le ici, et aussi dans ton compte Tailscale.

**Conseil** : Ton PC n'est jamais visible sur Internet : seuls les appareils de ton compte Tailscale voient l'adresse. Le code ne sert qu'une fois, pendant 5 minutes, et un téléphone doit être relié de nouveau après 90 jours.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/telephone-securite.webp" alt="Capture : Ce que ton téléphone a le droit de faire" width="620">

Voir aussi : [Utiliser Atlas depuis ton téléphone](#telephone-atlas) · [Le noyau : tes appareils et ce qu'ils font](#noyau) · [Ce qu'Atlas peut utiliser en dehors de lui](#acces-atlas)

<a name="theme-14b_parc"></a>
## Mini-datacenter

<a name="mini-datacenter"></a>
### Réunir la puissance de tes appareils

Tes PC, téléphones, tablettes, Raspberry Pi et NAS peuvent aider Atlas. Chacun reçoit seulement ce qu'il sait faire, et un appareil qui ralentit l'ensemble est laissé de côté.

**Pourquoi ?** Tu profites d'appareils que tu as déjà, sans abonnement et sans service sur Internet.

**Comment faire**

- Ouvre « Appareils connectés », puis « Mini-datacenter », et appuie sur « Démarrer ». Un téléphone relié le démarre tout seul.
- « Tout appareil relié prête sa puissance » est coché d'avance : chacun travaille dès sa connexion.
- « Automatique » convient à presque tout le monde.
- « Performance » garde tous les appareils prêts, et ce PC prend lui-même ses notes de fond tant qu'il est libre.
- « Intensif » fait travailler tes appareils sans temps mort.
- « Capacité maximale » utilise d'abord leur mémoire.
- « Économie d'énergie » choisit la réponse qui consomme le moins.
- « Apprentissage continu » lance une petite expérience par quart d'heure, même sans autre appareil.

**Exemple** : PC allumé, vieux portable branché, mode Automatique : le PC répond, le portable entraîne de petits réseaux.

**Conseil** : Demande dans le chat « Vois-tu les téléphones connectés ? » : Atlas répond avec leur état réel. Une IA en ligne ne le reçoit jamais. Ajoute, change ou retire une machine ou une carte quand tu veux : Atlas la mesure de nouveau et s'adapte. Les mémoires des appareils ne fusionnent pas : chacun garde sa part et le réseau les relie. Les watts marqués « estimés » sont des ordres de grandeur, le reste est mesuré.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/mini-datacenter.webp" alt="Capture : Réunir la puissance de tes appareils" width="620">

Voir aussi : [Faire travailler tes appareils à fond](#parc-intensif) · [Ajouter un appareil au mini-datacenter](#parc-ajouter) · [Faire tourner une IA sur plusieurs appareils](#parc-ia) · [Choisir ce qu'un appareil prête](#parc-limites) · [Sécurité et arrêt d'urgence du mini-datacenter](#parc-securite)

<a name="parc-intensif"></a>
### Faire travailler tes appareils à fond

Avec le mode « Intensif », chaque appareil relié reçoit un nouveau travail dès qu'il a fini le précédent. Coupé au départ.

**Pourquoi ?** Dans les autres modes, Atlas lance au plus une petite expérience par quart d'heure : tes appareils attendent presque tout le temps.

**Comment faire**

- « Appareils connectés », « Mini-datacenter », puis « Mode » : choisis « Intensif ».
- Monte le curseur de chaque appareil. Sur un autre PC, monte aussi celui de « Mes autres PC », « Ce que ce PC prête » : le plus bas des deux gagne.
- Chaque appareil entraîne des réseaux à sa taille, sur sa carte graphique si c'est possible.
- Tes autres PC relisent aussi tes fiches et préparent l'index, si tu leur donnes ce type de contenu dans « Ce que ce PC partage ».
- Pour revenir au calme, remets « Automatique ».

**Exemple** : Le PC du salon entraîne des réseaux sur sa carte graphique pendant que tu écris un courrier dessus ; tu lances un jeu, il baisse sa part, puis remonte à la fin.

**Conseil** : La carte graphique d'un autre PC sert s'il a Atlas, le moteur d'entraînement (PyTorch) et une carte compatible, avec 1,5 Go libre. Sinon son processeur travaille. Le petit modèle de l'index doit être le même sur les deux PC. Ce PC garde sa puissance pour te répondre. Un téléphone doit être branché, page ouverte ; il reste bien plus faible qu'un PC. Le navigateur cache sa température : Atlas utilise moins de cœurs quand sa vitesse chute. Tout cela consomme plus d'électricité, et n'accélère pas les réponses du chat.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/parc-intensif.webp" alt="Capture : Faire travailler tes appareils à fond" width="620">

Voir aussi : [Choisir la puissance prêtée, en %](#parc-puissance) · [Choisir ce qu'un appareil prête](#parc-limites) · [Entraîner de petits réseaux à plusieurs](#parc-reseaux) · [Partager l'apprentissage entre tes PC](#savoir-partage)

<a name="parc-autres-pc"></a>
### Inviter un autre PC d'un clic

Ton PC trouve tes autres PC où Atlas est ouvert. Tu cliques sur « Inviter », tu acceptes sur l'autre PC, et c'est relié : aucun lien à copier.

**Pourquoi ?** Le plus difficile était de transporter le lien. Ici il voyage tout seul, chiffré, entre tes deux PC.

**Comment faire**

- Ouvre Atlas et Tailscale sur les deux PC, avec le même compte.
- Sur le PC à aider : « Appareils connectés », « Mes autres PC », puis « Inviter ».
- Sur l'autre PC, une fenêtre s'ouvre : vérifie que le code est le même.
- Règle la puissance, choisis la durée, puis « Accepter ».
- Pour 1, 4, 12 ou 24 heures, le prêt s'arrête tout seul, ou dès que tu fermes Atlas. « Toujours » reprend à chaque ouverture.
- Atlas demande ensuite, sur chaque PC, ce que tu veux partager.

**Exemple** : Le soir, le PC fixe invite le PC du salon pour 4 heures à 80 %.

**Conseil** : Les deux Atlas doivent avoir la version 0.63.0 ou plus, et 0.75.0 pour choisir ce qui se partage. Sans Tailscale, coche « Aussi sur le réseau de la maison » sur les deux PC : rien ne sort alors de chez toi, mais Windows peut demander une autorisation, et son pare-feu bloque souvent un réseau classé « Public ». Tailscale connaît le nom et l'adresse de tes appareils, jamais ce qu'ils s'échangent.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/parc-autres-pc.webp" alt="Capture : Inviter un autre PC d'un clic" width="620">

Voir aussi : [Partager l'apprentissage entre tes PC](#savoir-partage) · [Activer ou désactiver un PC relié](#reseau-calcul) · [Choisir la puissance prêtée, en %](#parc-puissance) · [Sécurité et arrêt d'urgence du mini-datacenter](#parc-securite)

<a name="travail-distance"></a>
### Confier un travail à ton autre PC

Tu écris le but ici, et l'Atlas de l'autre PC fait le travail là-bas. Coupé au départ, sur chaque PC.

**Pourquoi ?** Pas besoin de changer de chaise ni d'un bureau à distance : l'autre PC se sert de ses propres logiciels et de ses propres fichiers.

**Comment faire**

- Relie les deux PC dans « Mes autres PC ».
- Sur le PC qui travaillera, active l'interrupteur de « Travail confié à ce PC ».
- Ouvre là-bas les lieux et les logiciels utiles, dans son « Accès d'Atlas ».
- Ici, dans « Confier un travail », choisis ce PC dans « Sur quel PC ».
- Suis les étapes et réponds à ses demandes d'accord sous « Travaux sur tes autres PC ».

**Exemple** : Depuis le fixe : « Range les téléchargements », sur le PC du salon, avec le dossier D:\\Téléchargements.

**Conseil** : Ne le permets qu'entre tes propres PC : celui qui confie le travail répond aussi aux demandes d'accord. Les commandes, Google et les connecteurs ne servent jamais à distance. Couper l'interrupteur, ou tenir Échap sur l'autre PC, arrête tout là-bas. Les deux Atlas doivent avoir la version 0.77.0 ou plus.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/travail-distance.webp" alt="Capture : Confier un travail à ton autre PC" width="620">

Voir aussi : [Inviter un autre PC d'un clic](#parc-autres-pc) · [Confier un travail à Atlas](#confier-travail) · [Laisser Atlas utiliser tes logiciels](#logiciels-pc) · [Donner à Atlas l'accès total au PC](#acces-total)

<a name="savoir-partage"></a>
### Partager l'apprentissage entre tes PC

Ce qu'un PC apprend sert aussi aux autres, dans les deux sens, avec deux PC ou plus. Toutes les minutes, ils comparent ce qu'ils savent et s'envoient seulement ce qui manque.

**Pourquoi ?** Un site lu ou un réseau entraîné sur un PC n'est plus à refaire sur l'autre.

**Comment faire**

- Ouvre « Mes autres PC », partie « Tes PC reliés ».
- Sous chaque PC, lis ce qu'il donne, ce qu'il reçoit et ce qui reste à copier.
- « Choisir ce qui est partagé » change tes réponses quand tu veux.
- « Retirer ce qui vient de ce PC » enlève d'ici ce qu'il a envoyé et arrête la réception. L'autre PC garde tout.

**Exemple** : Le portable lit un site le soir ; le lendemain, le PC fixe répond avec ses fiches.

**Conseil** : Tes discussions ne partent jamais, ni les leçons et corrections qui en viennent. Avec trois PC ou plus, le PC principal fait le relais : s'il est éteint, l'échange attend son retour. Un PC absent rattrape son retard en revenant. Un réseau reçu repasse l'examen ici, et il faut PyTorch. L'index voyage avec son texte, donc il n'est pas à refaire. Une leçon ou un souvenir supprimé l'est aussi sur les PC avec qui tu le partages. Un prêt de quelques heures ne partage que les réseaux et les exercices. Des dizaines de milliers de documents demandent plusieurs minutes la première fois.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/savoir-partage.webp" alt="Capture : Partager l'apprentissage entre tes PC" width="620">

Voir aussi : [Choisir ce que ce PC donne et reçoit](#partage-choix) · [Reprendre une version remplacée par un autre PC](#versions-remplacees) · [Inviter un autre PC d'un clic](#parc-autres-pc) · [Entraîner de petits réseaux à plusieurs](#parc-reseaux)

<a name="partage-choix"></a>
### Choisir ce que ce PC donne et reçoit

Quand deux PC sont reliés, Atlas pose les mêmes questions sur chacun : que veux-tu donner, et que veux-tu recevoir ? Rien ne part sans les deux accords.

**Pourquoi ?** Tu gardes la main sur chaque type de données, dans chaque sens.

**Comment faire**

- Coche « Donner » et « Recevoir » pour chaque type.
- Les réseaux, fiches, leçons, skills et mots du lexique sont cochés d'avance.
- Les souvenirs, notes et documents sont privés : à toi de les cocher.
- Pour un type privé, choisis « Seulement pour ce PC » ou « Pour tous mes PC reliés ».
- « Valider ce choix », puis réponds aussi sur l'autre PC.

**Exemple** : Tu coches « Donner » pour les fiches ici et « Recevoir » là-bas : les fiches d'ici arrivent sur l'autre PC.

**Conseil** : « Plus tard » ne partage rien de nouveau : la question revient à la prochaine ouverture. La question est aussi posée pour les PC déjà reliés. Décocher arrête les envois, mais ce qui est déjà copié reste sur l'autre PC : utilise là-bas « Retirer ce qui vient de ce PC ». Un skill reçu arrive éteint. Un texte qui contient un mot de passe ou une clé n'est pas envoyé quand Atlas le reconnaît ; il peut en manquer.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/partage-choix.webp" alt="Capture : Choisir ce que ce PC donne et reçoit" width="620">

Voir aussi : [Partager l'apprentissage entre tes PC](#savoir-partage) · [Reprendre une version remplacée par un autre PC](#versions-remplacees) · [Où sont mes données ?](#dossier-donnees)

<a name="versions-remplacees"></a>
### Reprendre une version remplacée par un autre PC

Si la même note change sur deux PC, la plus récente gagne. L'ancienne n'est pas perdue : elle reste ici 60 jours.

**Pourquoi ?** Une modification faite sur un autre PC ne doit pas effacer ton travail sans retour possible.

**Comment faire**

- Ouvre « Mes autres PC ».
- Appuie sur « Versions remplacées » : le bouton apparaît seulement s'il y en a.
- Appuie sur « Reprendre » à côté de la bonne version.

**Exemple** : Tu as corrigé une note ici, puis une autre fois sur le portable. Tu peux reprendre celle d'ici.

**Conseil** : La version reprise redevient la plus récente et part aussi vers les autres PC. Atlas garde les 500 dernières. Une page ou une fiche que tu as modifiée ici n'est jamais remplacée. L'heure des deux PC doit être juste, car c'est elle qui décide.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/versions-remplacees.webp" alt="Capture : Reprendre une version remplacée par un autre PC" width="620">

Voir aussi : [Partager l'apprentissage entre tes PC](#savoir-partage) · [Choisir ce que ce PC donne et reçoit](#partage-choix)

<a name="parc-puissance"></a>
### Choisir la puissance prêtée, en %

Un curseur de 10 à 100 % fixe la part de chaque appareil qu'Atlas peut utiliser au plus.

**Comment faire**

- Sur le PC qui prête : « Mes autres PC », « Ce que ce PC prête ».
- Sur le PC aidé : « Mini-datacenter », sous chaque appareil, y compris « Ce PC ».
- Si les deux réglages diffèrent, le plus bas gagne.
- « Quand tu te sers de cette machine » a trois choix. « Intelligent », choisi d'avance : la souris, le texte ou une vidéo n'arrêtent rien, et la part baisse petit à petit si un jeu ou un gros logiciel a besoin de puissance. « Toujours à fond » ne baisse pas. « Attendre que je parte » reprend après 2 minutes sans souris ni clavier.
- Le changement s'applique en quelques secondes, sans couper le prêt.

**Exemple** : À 50 %, un PC de 16 cœurs en prête 8, avec la moitié de sa mémoire libre.

**Conseil** : Une carte graphique ne se ralentit pas : à 50 %, elle écrit un texte à pleine vitesse, puis se repose aussi longtemps. Quand elle porte une partie de l'IA du chat, seule sa mémoire est limitée. Si l'Atlas du PC qui prête te répond, il arrête aussitôt son travail pour l'autre. « Intelligent » règle l'entraînement des petits réseaux ; un texte en cours va jusqu'au bout. « Attendre que je parte » marche sous Windows et macOS. Trop de chaleur, une batterie basse ou une mémoire presque pleine mettent toujours en pause.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/parc-puissance.webp" alt="Capture : Choisir la puissance prêtée, en %" width="620">

Voir aussi : [Quand une machine s'éteint](#parc-releve) · [Inviter un autre PC d'un clic](#parc-autres-pc) · [Choisir ce qu'un appareil prête](#parc-limites)

<a name="parc-releve"></a>
### Quand une machine s'éteint

Si une machine s'éteint, les autres continuent. Le travail repart du dernier point gardé, pas de zéro.

**Pourquoi ?** Une coupure, une batterie vide ou un PC qu'on ferme ne fait plus perdre un long entraînement.

**Comment faire**

- Rien à régler.
- Un appareil s'éteint : une autre machine reprend son entraînement.
- Ton PC principal s'éteint : sans nouvelles pendant une minute, chaque PC relié pour toujours continue l'expérience de son côté.
- Il revient : il récupère le travail fait sans lui, puis refait l'examen.
- Pour l'empêcher, sur le PC qui prête : « Mes autres PC », puis décoche « Continuer le travail si l'autre PC s'éteint ».

**Exemple** : Le PC fixe s'éteint à la manche 5 sur 15. Le portable avance jusqu'à la manche 11. Au retour, le PC fixe reprend à la 12.

**Conseil** : Au plus une dizaine de secondes de calcul se perd, ou une manche si c'est le PC principal qui tombe. Le PC qui continue ne dépasse pas la puissance que tu as choisie, et s'arrête si tu lui parles. « Tout arrêter », ou éteindre le mini-datacenter, n'est pas une panne : personne ne continue. Cela concerne les petits réseaux. Chaque PC répond dans son propre chat avec sa propre IA. Un téléphone ou un Raspberry Pi relié seulement au PC principal attend son retour. Il faut la version 0.71.0 sur les deux PC.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/parc-releve.webp" alt="Capture : Quand une machine s'éteint" width="620">

Voir aussi : [Entraîner de petits réseaux à plusieurs](#parc-reseaux) · [Inviter un autre PC d'un clic](#parc-autres-pc) · [Choisir la puissance prêtée, en %](#parc-puissance) · [Partager l'apprentissage entre tes PC](#savoir-partage)

<a name="parc-ajouter"></a>
### Ajouter un appareil au mini-datacenter

Un appareil se relie avec une invitation valable 10 minutes, une seule fois.

**Comment faire**

- Appuie sur « Ajouter un appareil ».
- Téléphone ou tablette : « Relier un téléphone », sans rien installer d'autre que Tailscale.
- Android écran éteint : ouvre « Android avec Termux », installe Termux depuis F-Droid et colle la ligne dedans.
- Raspberry Pi, NAS, Linux ou Mac : colle la même ligne dans un terminal. Il faut Python 3.7 ou plus récent.
- Autre PC : ouvre Atlas dessus, puis invite-le d'un clic dans « Mes autres PC ».

**Exemple** : Sur un Raspberry Pi, la ligne copiée installe le client, le relie et le lance à chaque démarrage.

**Conseil** : Hors de chez toi, installe Tailscale sur les deux appareils. « Détection automatique » montre les appareils que ton PC connaît déjà, sans rien leur envoyer. Pour arrêter le démarrage automatique sur l'appareil : python3 \~/.atlas-appareil/appareil.py demarrage non.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/parc-ajouter.webp" alt="Capture : Ajouter un appareil au mini-datacenter" width="620">

Voir aussi : [Inviter un autre PC d'un clic](#parc-autres-pc) · [Réunir la puissance de tes appareils](#mini-datacenter) · [Faire calculer un iPhone ou un Android sans rien installer](#parc-telephone) · [Sécurité et arrêt d'urgence du mini-datacenter](#parc-securite)

<a name="parc-ia"></a>
### Faire tourner une IA sur plusieurs appareils

Quand une IA ne tient pas sur ce PC, Atlas pose une partie de ses couches ou de ses experts sur d'autres appareils. Ce qui ne tient nulle part est relu sur le SSD.

**Pourquoi ?** Tu peux charger une IA plus grosse. En échange, le réseau ralentit chaque mot : si l'IA tient déjà sur ta carte graphique, ton PC seul est presque toujours plus rapide.

**Comment faire**

- Choisis une IA du chat : une IA qui sert à l'index de la mémoire n'écrit pas et ne se répartit pas.
- « Optimiser automatiquement » essaie pour de vrai le PC seul, les couches réparties, les experts à part et l'écriture anticipée, puis garde le meilleur. Compte quelques minutes.
- « Démarrer le calcul distribué » fait un seul essai, avec les appareils.
- « L'utiliser dans le chat » choisit cette répartition pour tes prochaines questions.

**Exemple** : Le tableau montre la vitesse réelle de chaque façon de faire, en tokens par seconde.

**Conseil** : Choisis une IA « MoE » pour dépasser ta mémoire : à chaque mot, seuls quelques experts servent, donc le SSD relit bien moins. Même ainsi, compte plusieurs secondes par mot si une grande part reste sur le disque. Des cartes AMD et NVIDIA peuvent travailler ensemble. Relie les appareils par câble si tu peux. Si l'un d'eux disparaît pendant une réponse, Atlas la reprend sans lui après quelques secondes, à condition que l'IA tienne encore. L'IA d'origine reste dans la liste, inchangée.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/parc-ia.webp" alt="Capture : Faire tourner une IA sur plusieurs appareils" width="620">

Voir aussi : [Réunir la puissance de tes appareils](#mini-datacenter) · [Répartir un seul modèle sur plusieurs PC](#modele-reparti) · [Le second moteur : Qwen4 et les IA en plusieurs fichiers](#second-moteur) · [Choisir ce qu'un appareil prête](#parc-limites)

<a name="parc-limites"></a>
### Choisir ce qu'un appareil prête

Chaque appareil a ses propres limites : cœurs, mémoire, température, batterie, et ce qu'il accepte de faire.

**Comment faire**

- Le curseur « Puissance prêtée au plus » suffit presque toujours.
- Pour aller plus loin, ouvre « Configurer les ressources autorisées » sous l'appareil.
- 0 veut dire automatique : la part choisie avec le curseur.
- « Seulement pendant la charge » protège la batterie d'un téléphone.
- Appuie sur « Enregistrer ».

**Exemple** : Téléphone : 4 cœurs, seulement pendant la charge, 40 °C de batterie au plus.

**Conseil** : Un appareil trop chaud ou à la batterie basse s'arrête tout seul. Tu peux aussi poser des limites sur l'appareil lui-même : les plus prudentes l'emportent toujours. « Non lisible » veut dire que le système cache sa température ; c'est le cas de Windows.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/parc-limites.webp" alt="Capture : Choisir ce qu'un appareil prête" width="620">

Voir aussi : [Choisir la puissance prêtée, en %](#parc-puissance) · [Réunir la puissance de tes appareils](#mini-datacenter) · [Sécurité et arrêt d'urgence du mini-datacenter](#parc-securite)

<a name="parc-reseaux"></a>
### Entraîner de petits réseaux à plusieurs

Tes appareils peuvent entraîner ensemble de tout petits réseaux de neurones, pour l'usine neuronale d'Atlas.

**Pourquoi ?** Même un vieux téléphone peut entraîner un petit réseau. C'est le travail qui se partage le mieux.

**Comment faire**

- Sans rien faire : quand un appareil relié est mesuré, disponible et autorisé à calculer, Atlas lance une expérience si la case de démarrage automatique et le mode du mini-datacenter l'autorisent. Les expériences périodiques continuent comme avant. Un appareil supplémentaire rejoint les tâches en cours, sans créer une seconde expérience. Ce PC se repose, et il la continue seul si l'appareil s'en va, là où il en était. Le mode économie ne lance pas ces expériences automatiquement.
- Pour en lancer une toi-même, choisis un exercice.
- « Concours d'architectures » : huit réseaux partent, les moins bons sont éliminés.
- « Entraînement en commun » : chaque appareil apprend sur sa part des exemples, puis Atlas fait la moyenne.
- « Agrandir le réseau en service » : tes machines lui ajoutent des neurones ou des couches, et le grand ne le remplace que s'il répond mieux.
- « Perfectionner un réseau existant » reprend les poids sauvegardés, ou ceux du réseau en service.
- « Entraînement intensif » : pendant 10 minutes par cycle, chaque appareil reçoit un nouveau réseau à sa taille dès qu'il a fini.
- Choisis 1 à 1 000 cycles et un multiplicateur de ×1 à ×10, aussi utilisés pour les prochaines expériences automatiques. 1 ×1 garde le budget d'origine. Le concours prolonge le réseau sélectionné, le commun répète les tours ; chaque tâche reste courte.
- Appuie sur « Lancer l'expérience ». La progression indique les étapes terminées, le temps écoulé et une estimation du temps restant. Le bouton d'arrêt conserve le dernier point de sauvegarde.

**Exemple** : « Inverser une suite de 5 chiffres », entraîné en commun par un PC et un téléphone.

**Conseil** : Ton IA principale n'est jamais modifiée par une autre machine. Ce PC refait chaque note et garde un test que personne n'a vu : un réseau moins bon que celui en service est refusé. Pour le mettre en service, ce PC a besoin de PyTorch ; sans lui, le réseau est gardé de côté. Les exercices sont modulaires : 7 exercices initiaux, 15 familles de problèmes générés (dont proportionnalité, décalages binaires, énergie électrique et résistances en série), avec d'autres niveaux ouverts progressivement. Les entraînements longs peuvent durer des heures ou des jours ; ce n'est pas une accélération ×10 du matériel ni une garantie de progrès. Ces petits réseaux ne réentraînent pas directement ton modèle de chat.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/parc-reseaux.webp" alt="Capture : Entraîner de petits réseaux à plusieurs" width="620">

Voir aussi : [Quand une machine s'éteint](#parc-releve) · [Réunir la puissance de tes appareils](#mini-datacenter) · [DNGE et ANRE : créer des réseaux](#dnge-anre) · [Les réflexes d'Atlas](#reflexes)

<a name="parc-petites"></a>
### Répartir les notes et les fiches entre tes machines

Quand Atlas lit un site, chaque machine libre prend une page ou une fiche pendant que ton PC fait la suivante. Un appareil sans Atlas reçoit une petite IA, une seule fois ; un PC qui a Atlas prête aussi la sienne, sans la modifier.

**Pourquoi ?** Les notes de l'Explorateur et d'« Apprendre un site » n'occupent plus ta carte graphique.

**Comment faire**

- Les petites IA prennent les notes. Une fiche demande une IA au moins à moitié aussi grosse que celle de ton PC.
- Rien à faire si « Tout appareil relié prête sa puissance » est coché : Atlas mesure l'appareil, puis lui installe une IA adaptée.
- Pour choisir une autre IA sur un PC, un Raspberry Pi ou Termux : sous l'appareil, ouvre « Configurer les ressources autorisées », puis « Installer cette IA ».
- Pour refuser : au même endroit, décoche « Faire tourner une petite IA ».
- La case ci-dessus lui confie aussi des travaux plus difficiles pendant que tu discutes.

**Exemple** : Un téléphone de 8 Go reçoit Qwen3 1.7B, 1,3 Go, en wifi.

**Conseil** : Ton PC contrôle chaque texte reçu : une information dont le nombre n'est pas dans la page lue est retirée, et si la moitié est douteuse il refait le travail. Un téléphone est bien plus lent qu'une carte graphique : une page à lire lui prend souvent quelques minutes. Ton PC reste libre, mais une longue lecture avance moins vite ; le mode « Performance » la rend au PC. Si l'appareil part, le PC reprend. Sans la case, Atlas n'utilise qu'une IA au moins à moitié aussi grosse que celle du PC : une petite IA se trompe plus souvent.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/parc-petites.webp" alt="Capture : Répartir les notes et les fiches entre tes machines" width="620">

Voir aussi : [Choisir ce qu'un appareil prête](#parc-limites) · [Réunir la puissance de tes appareils](#mini-datacenter) · [Le travail à plusieurs](#travail-a-plusieurs)

<a name="parc-rejoindre"></a>
### Prêter ce PC à un autre Atlas

Le plus simple est l'invitation d'un clic, dans « Mes autres PC ». Coller une invitation reste possible quand les deux PC ne se trouvent pas.

**Comment faire**

- Sur le PC qui sera aidé, « Ajouter un appareil », puis copie la ligne « atlas: » sous « Un autre PC ».
- Sur le PC qui aide, colle-la et appuie sur « Rejoindre ».
- « L'autre PC ne répond pas » : allume Tailscale sur les deux PC, et vérifie que le mini-datacenter de l'autre est démarré.
- « Ne plus prêter ce PC » coupe tout et efface le lien.

**Exemple** : Le PC fixe garde tes discussions, le portable lui prête sa mémoire.

**Conseil** : Quand Windows classe le réseau en « Public », son pare-feu bloque la liaison directe ; Tailscale l'évite. Rien n'est partagé tant que tu n'as pas répondu sur les deux PC. Atlas doit rester ouvert sur les deux PC, à la même version.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/parc-rejoindre.webp" alt="Capture : Prêter ce PC à un autre Atlas" width="620">

Voir aussi : [Inviter un autre PC d'un clic](#parc-autres-pc) · [Choisir la puissance prêtée, en %](#parc-puissance) · [Sécurité et arrêt d'urgence du mini-datacenter](#parc-securite)

<a name="parc-telephone"></a>
### Faire calculer un iPhone ou un Android sans rien installer

Un téléphone relié aide ton PC dès que sa page d'Atlas est ouverte : il entraîne de petits réseaux et, avec assez de mémoire, prend des notes. Aucune application à installer.

**Comment faire**

- Relie le téléphone dans « Mon téléphone », puis garde sa page ouverte : il commence tout seul.
- La première fois, un téléphone Android de 8 Go reçoit une petite IA de ton PC : 1,3 Go, seulement en wifi.
- En haut de la page, « Relié · prêt à calculer » confirme que ça marche. Dans l'onglet « Calcul », le logo tourne lentement quand il attend, vite quand il calcule, et se fige en pause. Si les animations sont coupées sur le téléphone, par exemple par l'économie de batterie, son anneau s'éclaire doucement au lieu de tourner.
- Pour arrêter : onglet « Calcul » du téléphone, « Arrêter ». Il ne reprend plus seul ; « Commencer », ou « Utiliser sa puissance » sur le PC, le relance.

**Exemple** : Pixel posé sur son chargeur, écran allumé : il lit les pages de l'Explorateur pendant que tu discutes sur le PC.

**Conseil** : Un iPhone entraîne seulement de petits réseaux. Il n'accélère pas les réponses du chat : une page ne peut pas prêter sa mémoire à une IA, ni travailler écran éteint : Apple et Google l'interdisent. Sur Android, Termux permet les deux. Sous 30 % de batterie, le téléphone se met en pause. En mode « Intensif », branché, il entraîne plusieurs réseaux à la fois, et en fait moins s'il chauffe.

Voir aussi : [Utiliser Atlas depuis ton téléphone](#telephone-atlas) · [Ajouter un appareil au mini-datacenter](#parc-ajouter) · [Choisir ce qu'un appareil prête](#parc-limites)

<a name="parc-securite"></a>
### Sécurité et arrêt d'urgence du mini-datacenter

Tout est chiffré, chaque appareil a son propre jeton, et rien n'est ouvert vers Internet.

**Pourquoi ?** Le programme de partage de mémoire de llama.cpp n'est pas sûr tout seul. Atlas ne l'expose jamais : il reste enfermé dans le lien chiffré de l'appareil.

**Comment faire**

- « Arrêt d'urgence » coupe chaque calcul en quelques secondes.
- « Tout éteindre » ferme en plus la porte.
- « Retirer l'appareil » lui enlève l'accès tout de suite.

**Exemple** : Au premier démarrage, Windows demande s'il faut autoriser Atlas sur le réseau : accepte pour les réseaux privés seulement.

**Conseil** : La porte utilise le port 47814, les invitations le port 47815, et chacun refuse toute adresse extérieure à ta maison ou à Tailscale. Ne l'ouvre jamais sur ta box. Un appareil qui porte des couches d'une IA voit passer des calculs tirés de tes questions : n'ajoute que des appareils à toi. Le partage entre PC n'envoie jamais tes discussions.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/parc-securite.webp" alt="Capture : Sécurité et arrêt d'urgence du mini-datacenter" width="620">

Voir aussi : [Les ports utilisés par Atlas](#ports-reseau) · [Choisir ce qu'un appareil prête](#parc-limites) · [Ajouter un appareil au mini-datacenter](#parc-ajouter)

<a name="theme-15_outils"></a>
## Connecteurs, disques et NAS

<a name="connecteurs-ajouter"></a>
### Ajouter un connecteur

Un connecteur donne un outil à ton IA : lire des fichiers, ouvrir une page web, utiliser Git.

**Comment faire**

- Le plus simple : un plugin tout prêt, dans « Plugins ». Ici, tu relies un outil à la main.
- « Ajouter en un clic » propose les connecteurs officiels.
- Sinon, écris un nom et la commande qui lance l'outil.
- « Arguments » : ce qui suit la commande.
- « Variables d'environnement » : une par ligne, NOM=valeur, pour une clé par exemple.
- Appuie sur « Ajouter », puis « Tester ».

**Exemple** : Commande npx, arguments -y @modelcontextprotocol/server-filesystem "C:\\Projets"

**Conseil** : Un connecteur tourne avec tes droits. N'ajoute que ceux en qui tu as confiance. Les connecteurs officiels demandent Node.js ou uv. Un connecteur ne démarre que s'il est utile, puis s'arrête après dix minutes sans travail. Les clés écrites ici vont dans le coffre de ce PC.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/connecteurs-ajouter.webp" alt="Capture : Ajouter un connecteur" width="620">

Voir aussi : [Les plugins d'Atlas](#plugins) · [Autoriser ou bloquer un outil](#connecteurs-regles) · [La case Plugins](#connecteurs-chat)

<a name="connecteurs-regles"></a>
### Autoriser ou bloquer un outil

Chaque outil d'un connecteur a sa propre règle.

**Comment faire**

- Appuie sur « Tester » pour voir la liste des outils.
- Choisis la règle : « Demander », « Toujours autoriser » ou « Désactivé ».
- Si un outil change après une mise à jour, « Toujours autoriser » redevient « Demander ».

**Exemple** : « Toujours autoriser » pour lire l'heure, « Demander » pour écrire un fichier.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/connecteurs-regles.webp" alt="Capture : Autoriser ou bloquer un outil" width="620">

Voir aussi : [Ajouter un connecteur](#connecteurs-ajouter) · [La case Plugins](#connecteurs-chat)

<a name="connecteur-en-ligne"></a>
### Ajouter un connecteur en ligne

Certains services donnent une simple adresse à la place d'un programme à installer.

**Comment faire**

- Écris un nom et colle l'adresse donnée par le service.
- Remplis « Clé » seulement s'il t'en a donné une.
- Appuie sur « Ajouter », puis sur « Se connecter » si le service demande un compte.
- « Tester » montre ses outils.

**Exemple** : Adresse https://mcp.notion.com/mcp, puis « Se connecter ».

**Conseil** : Ce qu'Atlas envoie à ces outils part chez l'éditeur du service. La clé est gardée chiffrée sur ce PC.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/connecteur-en-ligne.webp" alt="Capture : Ajouter un connecteur en ligne" width="620">

Voir aussi : [Ajouter un connecteur](#connecteurs-ajouter) · [Autoriser ou bloquer un outil](#connecteurs-regles)

<a name="packs"></a>
### Installer ou créer un pack

Un pack est un fichier .zip qui réunit des skills, des agents et des connecteurs. Les plugins de Claude Code ont la même forme.

**Comment faire**

- Choisis le fichier dans « Installer un pack ».
- Active ensuite ce que tu veux : tout arrive éteint.
- Pour en créer un, ouvre « Faire mon pack », donne un nom, coche, puis « Créer le fichier ».

**Exemple** : Un pack « Mes outils » avec trois skills à toi, à copier sur ton autre PC.

**Conseil** : Un pack installé se retrouve aussi dans « Plugins ». Les programmes contenus dans un pack ne sont jamais installés ici : pour cela, passe par « Plugins ». Ton pack ne contient pas tes clés.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/packs.webp" alt="Capture : Installer ou créer un pack" width="620">

Voir aussi : [Trouver et activer un skill ou un agent](#skills-activer) · [Ajouter un connecteur](#connecteurs-ajouter) · [Ajouter un connecteur en ligne](#connecteur-en-ligne)

<a name="ou-sont-mes-fichiers"></a>
### Où Atlas range ses fichiers

Cette liste montre chaque sorte de fichier, son dossier, sa taille et la place libre du disque.

**Pourquoi ?** Les IA pèsent des dizaines de gigaoctets. Tu vois tout de suite quel disque se remplit.

**Comment faire**

- Ouvre « Appareils connectés », puis « Disques & NAS ».

**Exemple** : « IA d'Ollama · 46 Go utilisés · 219 Go libres ».

**Conseil** : Les conversations et les souvenirs restent sur ce PC : une base ouverte sur un NAS s'abîme à la moindre coupure. L'archivage, plus bas, en garde une copie ailleurs.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/ou-sont-mes-fichiers.webp" alt="Capture : Où Atlas range ses fichiers" width="620">

Voir aussi : [Déplacer les IA sur un autre disque](#deplacer-ia) · [Utiliser un disque externe ou un NAS](#bibliotheque-externe) · [Où sont mes données ?](#dossier-donnees)

<a name="deplacer-ia"></a>
### Déplacer les IA sur un autre disque

Atlas peut mettre toutes les IA d'Ollama sur un autre disque, sans les retélécharger.

**Pourquoi ?** Le disque de Windows se remplit vite.

**Comment faire**

- Ouvre « Disques & NAS ».
- Écris le nouveau dossier, puis « Déplacer mes IA ». Tu peux continuer à discuter.
- Quand tout marche, appuie sur « Effacer l'ancienne copie » pour libérer la place.

**Exemple** : D:\\IA : tes IA iront dans D:\\IA\\modeles-ollama.

**Conseil** : Choisis un SSD local pour les IA actives et le NAS pour les sauvegardes. Déplacer les fichiers libère de l'espace sur C: ; cela n'ajoute ni RAM ni VRAM. Sur un disque dur ou un NAS, la vitesse de lecture et les coupures réseau peuvent ralentir surtout le chargement, et aussi le calcul si le moteur lit les poids depuis le disque en cours de réponse. Si le disque est débranché, Atlas te demande de le rebrancher et ne perd rien. L'application Ollama, si tu l'utilises à côté d'Atlas, cherche toujours dans l'ancien dossier.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/deplacer-ia.webp" alt="Capture : Déplacer les IA sur un autre disque" width="620">

Voir aussi : [Où Atlas range ses fichiers](#ou-sont-mes-fichiers) · [Garder une copie rapide d'une IA du NAS](#copie-rapide) · [Supprimer une IA du PC](#supprimer-ia)

<a name="copie-rapide"></a>
### Garder une copie rapide d'une IA du NAS

Une IA du second moteur rangée sur un NAS ou un disque externe peut avoir une copie sur ce PC.

**Pourquoi ?** Elle se charge plus vite, et elle marche même si le NAS est éteint.

**Comment faire**

- Ouvre « Disques & NAS ».
- Dans « Copie rapide », appuie sur « Copier sur ce PC ». Ce cadre n'apparaît que si une de tes IA est sur un disque réseau ou externe.
- « Retirer la copie » libère la place, sans toucher au fichier du NAS.

**Exemple** : Une IA de 20 Go sur un NAS à 100 Mo par seconde met plus de 3 minutes à se charger.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/copie-rapide.webp" alt="Capture : Garder une copie rapide d'une IA du NAS" width="620">

Voir aussi : [Utiliser une IA déjà sur un disque](#ajouter-gguf) · [Déplacer les IA sur un autre disque](#deplacer-ia)

<a name="bibliotheque-externe"></a>
### Utiliser un disque externe ou un NAS

Atlas peut archiver ses connaissances sur plusieurs disques ou NAS indépendants (jusqu'à huit destinations).

**Comment faire**

- Crée d'abord le dossier sur le disque ou le NAS.
- Ouvre « Disques & NAS » et, dans « Archives et sauvegardes », choisis le type de support.
- Écris le chemin complet du dossier ou utilise « Parcourir ».
- « Ajouter une destination » permet une seconde sauvegarde, avec son propre quota, sur un autre disque ou un NAS.
- Coche « Activer l'archivage automatique », puis « Enregistrer ».
- « Synchroniser maintenant » montre les octets copiés, le pourcentage, le débit et le temps restant estimé ; le suivi reste visible en haut du chat.

**Exemple** : Z:\\Atlas pour un partage relié à une lettre, \\\\NAS\\Atlas pour un partage réseau.

**Conseil** : Chaque destination conserve une archive indépendante. Les destinations se synchronisent en parallèle depuis la même copie SQLite. Si l'une est hors ligne, l'autre avance indépendamment ; la destination en échec est réessayée après environ une minute, puis de plus en plus rarement (30 minutes au plus) si l'erreur dure. Une opération réseau bloquée peut rester au délai d'attente du système. « Arrêter » préserve les fichiers déjà validés ; retire une destination sans effacer ses archives. La base active reste locale. La copie de la base complète inclut des conversations privées : n'utilise que des destinations de confiance. Si Atlas dit « Dossier inaccessible », ouvre le partage dans l'Explorateur Windows pour te connecter, puis réessaie.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/bibliotheque-externe.webp" alt="Capture : Utiliser un disque externe ou un NAS" width="620">

Voir aussi : [Taille et rythme de l'archive](#bibliotheque-limites) · [Sauvegarder mes données](#sauvegarder)

<a name="bibliotheque-limites"></a>
### Taille et rythme de l'archive

Ces réglages limitent la place prise par chaque archive et la fréquence commune des synchronisations.

**Comment faire**

- « Quota » : 100 Gio au départ.
- « Synchronisation » : 30 minutes au départ, 5 au minimum, comptées depuis la fin de la sauvegarde précédente.
- « Nombre maximum de sources Web » : 10 000 au départ.
- « Versions historiques à garder » : trois versions par défaut, 0 pour désactiver, 30 au maximum ; les objets valides identiques ne sont pas recopiés.
- « Synchroniser aussi après de nouveaux savoir-faire » : en dehors du chat, au plus une fois par minute pour les fiches seules, et toutes les 15 minutes si la base complète est sauvegardée.
- Coche « Sauvegarde portable » pour garder aussi l'index de la mémoire et le lexique, les acquis neuronaux, les poids, les projets, les skills, les agents, les pièces jointes et la voix personnelle. La base complète est alors requise.
- Appuie sur « Enregistrer ».

**Exemple** : Un NAS presque plein : quota à 20 Gio.

**Conseil** : La première sauvegarde portable peut durer longtemps, car des milliers de petits fichiers sont préparés sur ce PC puis envoyés un par un. Les suivantes ne reprennent que les fichiers nouveaux ou modifiés et la base ; toutes les une à deux semaines, Atlas relit aussi ce qui est déjà sauvegardé. Si une sauvegarde échoue, son erreur reste affichée sous la destination et dans « Activité en direct » ; Atlas réessaie de lui-même, de plus en plus rarement, en gardant le travail déjà fait. La copie portable exige de la place temporaire locale ; les bases SQLite sont cohérentes chacune à leur instant, pas toutes à un instant global. À chaque passage, Atlas retire les copies portables qu'aucune version conservée n'utilise et les copies interrompues, une heure au moins après leur écriture ; la place occupée et la place libérée s'affichent sous la destination. Compte environ deux fois la taille de ta base pour la dernière sauvegarde portable, et autant par version historique. Les fiches archivées, elles, sont toujours conservées. Sur un NAS, vide aussi la corbeille du partage : les fichiers remplacés ou retirés peuvent y rester. Dans les Propriétés de Windows, lis la ligne « Taille » : pour un partage réseau, « Taille sur le disque » peut afficher un chiffre bien plus grand que la réalité. La place vraiment utilisée se lit dans l'outil de stockage du NAS. Le débit est réduit pendant les réponses. Les modèles téléchargés, clés API, liaisons et caches ne sont pas archivés. Les archives sont en clair : choisis des supports privés. Pour récupérer, ouvre « Vérifier & réparer », puis « Reprendre mes données », et choisis le dossier AtlasVault ou une version de son sous-dossier history. La reprise vérifie les empreintes, s'effectue au redémarrage et n'est jamais lancée sans ton accord.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/bibliotheque-limites.webp" alt="Capture : Taille et rythme de l'archive" width="620">

Voir aussi : [Utiliser un disque externe ou un NAS](#bibliotheque-externe) · [La veille automatique (Apprentissage web)](#veille)

<a name="theme-16_depannage"></a>
## Dépannage

<a name="aucun-modele"></a>
### « Aucun modèle » ou Atlas ne répond pas

Atlas n'a pas d'IA installée, ou son moteur n'est pas démarré.

**Comment faire**

- Ouvre « Vérifier & réparer ».
- Dans « Moteur des IA », appuie sur « Réparer automatiquement ».
- Installe une IA si la ligne « IA locale » le demande.
- Attends la fin du téléchargement, puis réessaie.

**Exemple** : Juste après le démarrage, attends quelques secondes : le moteur se lance.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/aucun-modele.webp" alt="Capture : « Aucun modèle » ou Atlas ne répond pas" width="620">

Voir aussi : [Contrôler et réparer le moteur des IA](#diagnostic-moteur) · [Vérifier et réparer Atlas](#verifier-reparer) · [Choisir et installer une IA locale](#catalogue)

<a name="diagnostic-moteur"></a>
### Contrôler et réparer le moteur des IA

Atlas interroge vraiment le moteur, puis te dit ce qui marche et ce qui bloque.

**Pourquoi ?** Une IA peut être bien installée et rester muette parce que son moteur est arrêté ou figé.

**Comment faire**

- Ouvre « Vérifier & réparer ».
- Lis les lignes de « Moteur des IA ».
- Appuie sur « Réparer automatiquement ».
- Attends la fin : Atlas refait les contrôles tout seul.

**Exemple** : « Internet : le serveur des IA ne répond pas » : impossible de télécharger, mais les IA déjà installées marchent.

**Conseil** : La réparation installe Ollama s'il manque, relance un moteur figé et reprend un téléchargement interrompu. Tes IA et tes conversations ne sont pas touchées.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/diagnostic-moteur.webp" alt="Capture : Contrôler et réparer le moteur des IA" width="620">

Voir aussi : [Le moteur Ollama](#moteur-ollama) · [Un téléchargement échoue](#telechargement-bloque) · [Vérifier et réparer Atlas](#verifier-reparer)

<a name="atlas-lent"></a>
### Atlas est lent

La cause la plus fréquente est un modèle trop gros pour la carte graphique.

**Comment faire**

- Regarde la jauge VRAM, puis « Carte graphique » dans « Diagnostics & modèles ».
- Si une part tourne sur le processeur, installe un modèle plus petit.
- Remets « Contexte maximal » sur « Automatique ».
- Décoche « Réflexion » dans le chat.
- Ferme les jeux et les programmes lourds.

**Exemple** : Passer de qwen3:14b à qwen3:8b sur une carte de 8 Go change tout.

**Conseil** : Pour une question difficile, essaie une IA en ligne gratuite : ton PC ne travaille presque pas. Si c'est Windows qui rame, lis « Garder Windows fluide ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/atlas-lent.webp" alt="Capture : Atlas est lent" width="620">

Voir aussi : [Choisir la carte graphique](#carte-graphique) · [Mesurer la vitesse de l'IA](#mesurer-vitesse) · [Choisir et installer une IA locale](#catalogue) · [Contexte maximal](#contexte) · [Garder Windows fluide](#windows-fluide)

<a name="memoire-insuffisante"></a>
### Mémoire insuffisante

Le modèle demande plus de mémoire que ton PC n'en a de libre.

**Pourquoi ?** Un jeu, un autre moteur d'IA ou Docker (vmmem) occupe parfois la mémoire. Atlas mesure la place libre, réduit le contexte, puis partage l'IA avec le processeur. Une ligne sous la réponse le dit et nomme ces programmes.

**Comment faire**

- Ferme les programmes lourds.
- Installe un modèle plus petit depuis le « Catalogue IA ».
- Coche « Économiser la mémoire de la carte ».
- Réduis le contexte.

**Exemple** : Avec 8 Go de mémoire, reste sous 3 Go de modèle.

**Conseil** : Atlas garde les réglages réduits 30 minutes. Pour les oublier plus vite, ferme le programme gourmand et redémarre Atlas.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/memoire-insuffisante.webp" alt="Capture : Mémoire insuffisante" width="620">

Voir aussi : [Choisir et installer une IA locale](#catalogue) · [Économiser la mémoire de la carte](#economie-vram) · [Contexte maximal](#contexte)

<a name="port-occupe"></a>
### « Port 11435 occupé »

Un autre programme, souvent un ancien moteur d'Atlas, utilise déjà la place du moteur.

**Comment faire**

- Ferme toutes les fenêtres d'Atlas et de NOEUD\_ATLAS.bat.
- Rouvre Atlas : il arrête son ancien moteur tout seul.
- Si le message revient, redémarre le PC.

**Exemple** : Un même PC ne peut pas être à la fois ton Atlas principal et un nœud.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/port-occupe.webp" alt="Capture : « Port 11435 occupé »" width="620">

Voir aussi : [Le moteur Ollama](#moteur-ollama) · [Les ports utilisés par Atlas](#ports-reseau)

<a name="telechargement-bloque"></a>
### Un téléchargement échoue

La connexion a coupé, ou il manque de la place sur le disque. Atlas essaie de reprendre tout seul là où il en était, même si tu l'as fermé entre-temps.

**Comment faire**

- Vérifie la place libre : il faut un peu plus que la taille du modèle.
- Vérifie ta connexion.
- Appuie sur « Reprendre » : la partie déjà reçue est gardée.
- « Annuler » arrête le téléchargement et abandonne cette partie.
- « Windows ne reconnaît pas le certificat de sécurité du site » : règle la date et l'heure du PC, puis réessaie. Un antivirus ou le réseau d'une entreprise peut aussi en être la cause.

**Exemple** : « 1,2 sur 5,2 Go · 26 Mo/s · reste environ 3 min » : quantité reçue, vitesse et temps restant. Ce modèle demande environ 8 Go libres.

**Conseil** : « Échec : … téléchargée, mais elle ne répond pas » : le fichier est là, mais l'essai a échoué. Lis la raison, puis réessaie avec « Tester » dans « Mes IA installées ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/telechargement-bloque.webp" alt="Capture : Un téléchargement échoue" width="620">

Voir aussi : [Contrôler et réparer le moteur des IA](#diagnostic-moteur) · [Choisir et installer une IA locale](#catalogue) · [Supprimer une IA du PC](#supprimer-ia)

<a name="maj-annulee"></a>
### Une mise à jour a été annulée

Après une mise à jour, Atlas vérifie l'essentiel : il démarre, protège l'accès, garde tes conversations et saura se remettre à jour. S'il trouve un problème, il remet l'ancienne version, et tes données restent intactes.

**Comment faire**

- Lis la raison affichée en haut d'Atlas.
- Si un fichier est utilisé par un autre programme, redémarre le PC, ouvre Atlas, puis réponds « Oui ».
- Si l'erreur revient, garde ta version et attends la suivante.
- Si Atlas ne s'ouvre plus du tout, télécharge le dernier Atlas-IA-Setup sur GitHub et lance-le dans le même dossier : il remet le programme en place et garde tes données.
- Le détail est dans le fichier atlas-bureau.log, dans le dossier d'Atlas.

**Exemple** : Un antivirus qui bloque un fichier peut faire échouer une mise à jour.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/maj-annulee.webp" alt="Capture : Une mise à jour a été annulée" width="620">

Voir aussi : [Mettre Atlas à jour](#mises-a-jour) · [Une seule fenêtre d'Atlas à la fois](#une-seule-fenetre) · [Vérifier et réparer Atlas](#verifier-reparer)

<a name="micro-refuse"></a>
### Le micro ne marche pas

Windows bloque le micro, ou la dictée n'est pas installée.

**Comment faire**

- Dans Windows, ouvre Paramètres, « Confidentialité et sécurité », « Microphone ».
- Autorise les applications de bureau à l'utiliser.
- Dans Atlas, vérifie que « Dictée vocale locale » est installée.

**Exemple** : Si la dictée est en orange dans « Vérifier & réparer », appuie sur « Réparer ». « Aucune parole reconnue » : vérifie que le bon micro est choisi dans Windows.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/micro-refuse.webp" alt="Capture : Le micro ne marche pas" width="620">

Voir aussi : [Dicter et écouter les réponses](#dicter)

<a name="noeud-refuse"></a>
### Un autre PC refuse la connexion

L'adresse, le secret ou l'empreinte ne correspond pas, ou le pare-feu bloque.

**Comment faire**

- Vérifie que NOEUD\_ATLAS.bat est ouvert sur l'autre PC.
- Compare l'adresse IP : la box l'a peut-être changée.
- Recopie l'identifiant, le secret et l'empreinte.
- Autorise le port 9443 dans le pare-feu de l'autre PC.

**Exemple** : « Certificat différent » : l'identité a changé. Compare l'empreinte sur l'écran de l'autre PC avant de le réinscrire.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/noeud-refuse.webp" alt="Capture : Un autre PC refuse la connexion" width="620">

Voir aussi : [Inscrire une machine à la main](#inscrire-machine) · [Les ports utilisés par Atlas](#ports-reseau) · [L'adresse IP de ce PC](#adresse-ip)

<a name="journal"></a>
### Lire le journal de réparation

Le journal garde le détail des réparations. Il aide à comprendre une erreur.

**Comment faire**

- Ouvre « Vérifier & réparer », partie « Journal de réparation ».
- Si la fenêtre d'Atlas ne s'ouvre pas, lis atlas-bureau.log.
- Pour les autres erreurs, ouvre « Journaux ».
- Pour suivre Atlas en direct, ouvre « Activité en direct ».

**Exemple** : Avant de partager un journal, relis-le : il peut contenir le nom de ton compte Windows.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/journal.webp" alt="Capture : Lire le journal de réparation" width="620">

Voir aussi : [Le journal des erreurs et des bugs](#journaux-erreurs) · [Voir ce que fait Atlas en direct](#activite) · [Vérifier et réparer Atlas](#verifier-reparer) · [Où sont mes données ?](#dossier-donnees)

<a name="theme-17_logiciels"></a>
## Logiciels installés avec Atlas

<a name="logiciels-atlas"></a>
### La liste des logiciels installés avec Atlas

Atlas s'appuie sur des logiciels gratuits reconnus. L'installeur les met tous dès la première fois, sauf ceux que tu décoches. « Tout installer » ajoute ensuite ce qui manque, et chacun a sa fiche dans ce chapitre.

**Pourquoi ?** Tu sais exactement ce qui arrive sur ton PC, combien de place cela prend et ce qui manque si tu refuses un logiciel.

**Comment faire**

- Obligatoires pour que l'IA réponde : Python et ses modules (installés avec Atlas), Ollama (environ 1 Go) et ton IA locale (de 1 à 20 Go selon le PC).
- Conseillé pour les images : une IA de vision (de 1,9 à 6,2 Go selon le PC).
- Conseillé pour qu'Atlas apprenne : PyTorch (200 Mo à 3 Go selon la carte graphique).
- Pour exécuter et tester du code : WSL 2 (environ 500 Mo), Docker Desktop (environ 600 Mo, plus 2 à 4 Go une fois lancé) et deux images Docker (environ 300 Mo).
- Pour parler, agir et ouvrir plus de fichiers : la dictée Whisper (environ 570 Mo), le navigateur d'Atlas et le contrôle du PC (environ 50 Mo), 7-Zip (2 Mo).
- Pour les cartes électroniques : KiCad (1 Go à télécharger, 10 Go sur le disque).
- Pour ton téléphone : Tailscale (environ 165 Mo).
- Pour la fenêtre d'Atlas : WebView2, de Microsoft, déjà présent sur presque tous les PC. S'il manque, l'installeur l'ajoute.
- À installer toi-même, seulement si tu as d'anciens fichiers .doc ou .ppt : LibreOffice.

**Exemple** : Sur un PC neuf avec 32 Go de mémoire, compte environ 30 Go sur le disque pour tout : 1 Go pour Ollama, 9,3 Go pour l'IA, 3,3 Go pour l'IA de vision, 10 Go pour KiCad, puis PyTorch, Docker et le reste. L'installeur écrit sous les cases la place qu'il faut et la place libre, et te prévient s'il en manque.

**Conseil** : Tous ces logiciels sont gratuits. Aucun ne demande de carte bancaire. Seul Tailscale demande un compte, gratuit, et seulement pour utiliser ton téléphone. Docker demande seulement d'accepter son contrat, qui est gratuit pour un usage personnel.

Voir aussi : [Tout installer en une fois](#tout-installer) · [Installer KiCad](#installer-kicad) · [Python et ses modules](#logiciel-python) · [Ollama, le moteur des IA locales](#logiciel-ollama) · [Ton IA locale (le modèle)](#logiciel-modele) · [L'IA de vision, pour regarder les images](#logiciel-vision) · [PyTorch, le moteur d'entraînement](#logiciel-pytorch) · [WSL 2, le Linux intégré à Windows](#wsl) · [Docker Desktop : l'installation pas à pas](#docker-desktop) · [Les images Docker d'Atlas](#docker-images) · [Whisper, la dictée vocale](#logiciel-whisper) · [Le navigateur d'Atlas et le contrôle du PC](#logiciel-acces) · [7-Zip, pour les archives RAR et 7z](#logiciel-7zip) · [Tailscale, pour ton téléphone](#logiciel-tailscale) · [La lecture du texte des images et des scans](#logiciel-ocr) · [Retirer un logiciel installé par Atlas](#desinstaller-logiciels)

<a name="logiciel-python"></a>
### Python et ses modules

Python est le langage dans lequel Atlas est écrit. Les modules sont des briques déjà écrites : lire ou créer un PDF, un fichier Word, Excel ou PowerPoint, chercher sur le web, dessiner une image.

**Pourquoi ?** Sans Python, Atlas ne démarre pas. Sans les modules, Atlas démarre mais ne lit et ne crée plus certains fichiers.

**Comment faire**

- L'installeur d'Atlas installe Python 3.12 s'il manque, même si ton PC a déjà une version plus récente : avec winget, ou en téléchargeant l'installateur officiel de python.org.
- Un Atlas installé avec un autre Python passe à Python 3.12 quand tu relances Atlas-IA-Setup, Atlas fermé. Tes données ne bougent pas.
- Les modules (environ 30 Mo) vont dans le dossier d'Atlas, dans « .venv » : ils ne touchent pas aux autres programmes.
- Un module manquant se réinstalle avec « Vérifier & réparer ».

**Exemple** : « Modules Python : manquants : docx » veut dire qu'Atlas ne lit plus les fichiers Word. « Réparer » le remet en quelques secondes.

**Conseil** : Pourquoi 3.12 ? La dictée et PyTorch pour les cartes AMD n'existent pas encore pour les versions les plus récentes. Les deux Python cohabitent sans se gêner, et celui d'Atlas est installé pour ton compte, sans droits administrateur.

Voir aussi : [La liste des logiciels installés avec Atlas](#logiciels-atlas) · [Vérifier et réparer Atlas](#verifier-reparer)

<a name="logiciel-ollama"></a>
### Ollama, le moteur des IA locales

Ollama est le programme qui fait tourner ton IA locale sur ton PC, avec ta carte graphique si elle le permet. Atlas lui envoie tes questions et lit ses réponses, sans Internet.

**Pourquoi ?** C'est obligatoire pour avoir une IA sur ton PC. Sans Ollama, seules les IA en ligne répondent.

**Comment faire**

- « Tout installer » l'installe avec winget. Si winget manque, Atlas télécharge l'installateur officiel sur ollama.com, vérifie sa signature et l'installe sans fenêtre.
- Il s'installe pour ton compte (environ 1 Go), sans droits administrateur.
- Atlas lance son propre moteur Ollama sur le port 11435 et l'arrête quand tu fermes Atlas.

**Exemple** : Si un autre programme utilise déjà Ollama sur le port 11434, les deux ne se gênent pas.

**Conseil** : Les IA téléchargées sont rangées dans ton dossier personnel, dans « .ollama\\models ».

Voir aussi : [La liste des logiciels installés avec Atlas](#logiciels-atlas) · [Ton IA locale (le modèle)](#logiciel-modele) · [« Aucun modèle » ou Atlas ne répond pas](#aucun-modele) · [« Port 11435 occupé »](#port-occupe)

<a name="logiciel-modele"></a>
### Ton IA locale (le modèle)

Le modèle est le « cerveau » que fait tourner Ollama : un gros fichier de connaissances, de 1 à 20 Go. « Tout installer » prend le même que le guide « Premiers pas » : le plus fort qui tient dans la mémoire et la place libre de ton PC.

**Pourquoi ?** Un modèle trop gros pour ton PC serait très lent ou ne démarrerait pas. Atlas compte la mémoire vive et celle de la carte graphique, NVIDIA, AMD ou Intel.

**Comment faire**

- Regarde son nom et sa taille dans la liste de « Tout installer ».
- Atlas attend la fin du téléchargement avant de passer à l'étape suivante.
- Pour en choisir un autre, ouvre « Catalogue IA ».

**Exemple** : Avec 32 Go de mémoire et une carte de 16 Go, Atlas conseille qwen3:14b (environ 9,3 Go).

**Conseil** : Un téléchargement coupé reprend là où il s'était arrêté.

Voir aussi : [Choisir et installer une IA locale](#catalogue) · [Ollama, le moteur des IA locales](#logiciel-ollama) · [Par où commencer ?](#premiers-pas)

<a name="logiciel-vision"></a>
### L'IA de vision, pour regarder les images

C'est une deuxième IA, plus petite, qui sait regarder une photo ou une capture d'écran. Atlas la prend tout seul quand tu joins une image, puis revient à ton IA habituelle.

**Pourquoi ?** Une IA de texte ne voit rien. Sans IA de vision, Atlas ne connaît d'une image que sa taille et le texte lu par Windows ou RapidOCR.

**Comment faire**

- Sur un nouveau PC, elle se télécharge au premier démarrage, avec l'accord donné dans l'installeur.
- « Tout installer » l'ajoute aussi, avec sa taille affichée : 1,9 Go, 3,3 Go ou 6,2 Go selon ta carte graphique et ta mémoire.
- Si la place ou la mémoire manque, Atlas l'ignore et dit pourquoi.
- Sur un Atlas déjà installé, joins une image : il te propose de l'installer en un clic.

**Exemple** : Avec une carte AMD de 16 Go, Atlas prend qwen3-vl:4b-instruct (3,3 Go).

**Conseil** : Tu peux la supprimer dans « Mes IA installées ». Atlas ne la retélécharge pas sans ton accord. La fenêtre de désinstallation la propose aussi.

Voir aussi : [Faire lire une image à Atlas](#images-vision) · [La liste des logiciels installés avec Atlas](#logiciels-atlas) · [La lecture du texte des images et des scans](#logiciel-ocr)

<a name="logiciel-pytorch"></a>
### PyTorch, le moteur d'entraînement

PyTorch est la boîte à outils qui permet à Atlas d'apprendre : entraîner ton IA avec ta mémoire et faire grandir ses petits réseaux de neurones (DNGE et ANRE).

**Pourquoi ?** Le chat marche sans PyTorch. Sans lui, Atlas ne peut pas s'entraîner ni évoluer.

**Comment faire**

- Atlas choisit la version adaptée à ta carte graphique : CUDA pour NVIDIA (environ 2,5 Go), ROCm pour AMD (environ 3 Go), ou la version processeur (environ 200 Mo).
- Il va dans un dossier à part, « .venv\_neural », pour ne rien casser d'autre.
- Un échec ne bloque pas les autres étapes.

**Exemple** : Sous Windows, la version ROCm demande une carte AMD RX 7000 ou 9000 et Python 3.12. Avec une RX 6800 XT, Atlas prend la version processeur : c'est normal, le chat utilise quand même la carte.

**Conseil** : « Vérifier & réparer » propose de passer à la version GPU si ta carte le permet.

Voir aussi : [La liste des logiciels installés avec Atlas](#logiciels-atlas) · [DNGE et ANRE : créer des réseaux](#dnge-anre) · [Choisir la carte graphique](#carte-graphique)

<a name="wsl"></a>
### WSL 2, le Linux intégré à Windows

WSL 2 est un petit Linux fourni par Microsoft, rangé à l'intérieur de Windows. Docker Desktop s'en sert pour faire tourner ses boîtes isolées.

**Pourquoi ?** Sans WSL 2, Docker Desktop ne démarre pas sous Windows. Le reste d'Atlas n'en a pas besoin.

**Comment faire**

- « Tout installer » l'active avec la commande officielle de Microsoft (« wsl --install --no-distribution »).
- Windows affiche sa fenêtre d'autorisation : réponds Oui.
- Windows doit ensuite redémarrer : Atlas se rouvre tout seul après et continue.

**Exemple** : Environ 500 Mo. Aucune distribution Linux complète n'est ajoutée : Docker apporte la sienne.

**Conseil** : WSL 2 a besoin de la virtualisation du processeur. Si elle est coupée, la fiche « Activer la virtualisation » explique quoi faire.

Voir aussi : [Docker Desktop : l'installation pas à pas](#docker-desktop) · [Activer la virtualisation dans le BIOS](#virtualisation) · [Redémarrer pendant l'installation](#redemarrage-installation)

<a name="docker-desktop"></a>
### Docker Desktop : l'installation pas à pas

Docker Desktop crée des boîtes fermées, appelées conteneurs, où Atlas exécute le code qu'il écrit : sans Internet, sans accès à tes fichiers, avec une mémoire limitée.

**Pourquoi ?** Un programme mal écrit, ou piégé, ne peut ainsi rien abîmer sur ton PC. Sans Docker, le chat marche, mais « Exécuter », le Studio et les exercices de code sont bloqués.

**Comment faire**

- Atlas vérifie la virtualisation du processeur, puis active WSL 2 s'il manque.
- Il installe Docker Desktop avec winget, ou télécharge l'installateur officiel sur docker.com et vérifie sa signature (éditeur Docker Inc).
- Windows te demande l'autorisation, car Docker s'installe pour tout le PC : réponds Oui. C'est l'une des seules fenêtres à accepter.
- Si Windows doit redémarrer, appuie sur « Redémarrer maintenant » : Atlas se rouvre tout seul après.
- Atlas lance Docker Desktop. À son premier lancement, Docker affiche son contrat : lis-le et accepte-le.
- Atlas attend que Docker réponde, puis télécharge les images Python et JavaScript.

**Exemple** : Compte environ 600 Mo pour l'installation, puis 2 à 4 Go quand Docker tourne. Le premier démarrage peut prendre quelques minutes.

**Conseil** : Docker Desktop peut se lancer avec Windows. Si tu ne l'utilises pas souvent, coupe ce réglage dans Docker (Settings, General) : Atlas le démarre quand il en a besoin.

Voir aussi : [Docker, le bac à sable](#docker) · [Le contrat et la licence de Docker](#docker-contrat) · [Les images Docker d'Atlas](#docker-images) · [Docker ne démarre pas : les pannes courantes](#docker-pannes) · [WSL 2, le Linux intégré à Windows](#wsl) · [Activer la virtualisation dans le BIOS](#virtualisation) · [Redémarrer pendant l'installation](#redemarrage-installation)

<a name="docker-contrat"></a>
### Le contrat et la licence de Docker

Docker Desktop est gratuit pour un usage personnel, pour l'éducation, les projets libres et les petites entreprises (moins de 250 employés et moins de 10 millions de dollars de chiffre d'affaires par an). Au-delà, l'entreprise doit payer un abonnement.

**Pourquoi ?** Atlas ne peut pas accepter ce contrat à ta place : c'est toi qui t'engages. Docker l'affiche à son premier lancement.

**Comment faire**

- Lis le contrat dans la fenêtre de Docker Desktop.
- Appuie sur « Accept » pour continuer.
- Si Docker propose de se connecter ou de créer un compte, appuie sur « Skip » ou « Continuer sans compte » : Atlas n'en a pas besoin.

**Exemple** : Pour utiliser Atlas chez toi, sur ton PC, Docker est entièrement gratuit.

**Conseil** : Les images d'Atlas (Python et JavaScript) sont des images officielles publiques : aucun compte n'est demandé pour les télécharger.

Voir aussi : [Docker Desktop : l'installation pas à pas](#docker-desktop)

<a name="docker-images"></a>
### Les images Docker d'Atlas

Une image est le contenu d'une boîte Docker : un petit système avec Python, ou avec Node.js pour le JavaScript, et rien d'autre.

**Pourquoi ?** Sans images, Docker est installé mais ne sait encore rien exécuter. Atlas télécharge les deux plus utiles d'avance pour que « Exécuter » réponde tout de suite.

**Comment faire**

- « Tout installer » les télécharge dès que Docker répond, au besoin après le redémarrage de Windows.
- Les autres langages du Studio téléchargent leur image la première fois que tu t'en sers.

**Exemple** : Environ 300 Mo pour les deux images.

**Conseil** : Les boîtes sont détruites après chaque exécution : rien ne s'accumule, à part les images elles-mêmes.

Voir aussi : [Docker Desktop : l'installation pas à pas](#docker-desktop) · [Docker, le bac à sable](#docker)

<a name="docker-pannes"></a>
### Docker ne démarre pas : les pannes courantes

La plupart des pannes de Docker viennent de trois choses : le contrat pas encore accepté, WSL 2 absent ou la virtualisation coupée.

**Pourquoi ?** Atlas ne peut pas tester de code tant que Docker ne répond pas.

**Comment faire**

- « Docker Desktop is starting » pendant plus de 5 minutes : ferme Docker Desktop (icône près de l'horloge, Quit), puis relance-le.
- Fenêtre du contrat restée ouverte derrière une autre : cherche l'icône Docker dans la barre des tâches et accepte.
- « WSL 2 is not installed » ou « WSL update failed » : dans « Vérifier & réparer », appuie sur « Réparer » à la ligne WSL 2, puis redémarre.
- « Virtualization support not detected » : suis la fiche « Activer la virtualisation dans le BIOS ».
- « Linux containers » demandé : clic droit sur l'icône Docker, puis « Switch to Linux containers ».
- Après chaque correction, appuie sur « Revérifier ».

**Exemple** : Docker Desktop installé mais « Engine stopped » juste après l'installation : le plus souvent, il manque simplement un redémarrage de Windows.

**Conseil** : Le journal de « Tout installer » écrit chaque étape. Copie-le si tu demandes de l'aide.

Voir aussi : [Docker Desktop : l'installation pas à pas](#docker-desktop) · [WSL 2, le Linux intégré à Windows](#wsl) · [Activer la virtualisation dans le BIOS](#virtualisation) · [Le contrat et la licence de Docker](#docker-contrat)

<a name="virtualisation"></a>
### Activer la virtualisation dans le BIOS

La virtualisation est un réglage du processeur qui permet à WSL 2 et à Docker de fonctionner. Elle se règle dans le BIOS (ou UEFI), le petit programme qui démarre le PC avant Windows.

**Pourquoi ?** Aucun logiciel ne peut l'activer depuis Windows. Si elle est coupée, Atlas le détecte et ne lance pas WSL ni Docker pour rien.

**Comment faire**

- Enregistre ton travail, puis redémarre le PC.
- Dès l'écran du fabricant, appuie plusieurs fois sur la touche du BIOS : souvent Suppr ou F2, parfois F10, F12 ou Échap.
- Cherche « Virtualization Technology », « Intel VT-x » ou « SVM Mode » (AMD), souvent dans « Advanced » ou « CPU Configuration ».
- Mets-le sur « Enabled ».
- Enregistre et quitte (souvent F10), puis laisse Windows démarrer.
- Rouvre Atlas et relance « Tout installer ».

**Exemple** : Sur une carte mère ASUS ou MSI avec un processeur AMD Ryzen, le réglage s'appelle « SVM Mode », dans « Advanced », « CPU Configuration ».

**Conseil** : Pour vérifier depuis Windows : Gestionnaire des tâches, onglet « Performance », « Processeur », ligne « Virtualisation : Activé ».

Voir aussi : [WSL 2, le Linux intégré à Windows](#wsl) · [Docker ne démarre pas : les pannes courantes](#docker-pannes) · [Docker Desktop : l'installation pas à pas](#docker-desktop)

<a name="redemarrage-installation"></a>
### Redémarrer pendant l'installation

WSL 2 et Docker Desktop ont besoin d'un redémarrage de Windows pour finir de s'installer. Atlas note ce qui reste à faire et le termine tout seul après.

**Pourquoi ?** Tu n'as rien à relancer : l'installation continue d'elle-même.

**Comment faire**

- Quand « Tout installer » affiche « Redémarrer maintenant », enregistre ton travail ouvert.
- Appuie sur le bouton : Windows redémarre dans une minute, ou redémarre toi-même plus tard.
- Après le redémarrage, Atlas se rouvre seul, démarre Docker et télécharge ce qui manquait.
- Suis l'avancement dans « Tout installer » ou « Vérifier & réparer ».

**Exemple** : Après le redémarrage, le journal affiche « Reprise après redémarrage : docker, images ».

**Conseil** : Tu as changé d'avis ? « Annuler le redémarrage » l'arrête tant que la minute n'est pas écoulée. Atlas abandonne la reprise après trois redémarrages sans succès et te dit ce qui bloque.

Voir aussi : [WSL 2, le Linux intégré à Windows](#wsl) · [Docker Desktop : l'installation pas à pas](#docker-desktop) · [Tout installer en une fois](#tout-installer)

<a name="logiciel-whisper"></a>
### Whisper, la dictée vocale

Whisper transforme ta voix en texte, sur ton PC, sans rien envoyer sur Internet. Atlas utilise sa version rapide, faster-whisper.

**Pourquoi ?** Sans lui, le micro ne marche pas ; tout le reste marche.

**Comment faire**

- L'installeur s'en charge si la case « Dictée vocale » reste cochée.
- Sinon, passe par « Tout installer », ou « Installer » à sa ligne dans « Vérifier & réparer ».
- Le module fait environ 100 Mo et son modèle de reconnaissance environ 470 Mo : les deux arrivent en même temps.
- « Impossible avec Python 3.15 » ? Ferme Atlas et relance le dernier Atlas-IA-Setup : il lui donne Python 3.12.

**Exemple** : Après l'installation, appuie sur le micro sous la zone de message et parle.

**Conseil** : Windows demande l'accès au micro la première fois : accepte-le.

Voir aussi : [Dicter et écouter les réponses](#dicter) · [La liste des logiciels installés avec Atlas](#logiciels-atlas)

<a name="logiciel-acces"></a>
### Le navigateur d'Atlas et le contrôle du PC

Deux petits modules permettent à Atlas d'ouvrir un site ou de se servir d'un logiciel à ta demande : Playwright pour le navigateur, UIAutomation pour les programmes de Windows.

**Pourquoi ?** Sans eux, Atlas peut chercher sur le web, mais pas agir sur une page ni dans un logiciel.

**Comment faire**

- L'installeur les met avec la dictée et 7-Zip (environ 50 Mo).
- S'ils manquent, passe par « Tout installer » ou « Installer » à leur ligne dans « Vérifier & réparer ».
- Choisis ensuite toi-même les sites et les logiciels permis dans « Accès d'Atlas ».

**Exemple** : Le navigateur d'Atlas utilise Edge ou Chrome, déjà sur ton PC, dans une fenêtre à part.

**Conseil** : Installer ces modules n'ouvre aucun accès : tant que tu n'as rien permis, Atlas ne touche à rien.

Voir aussi : [La liste des logiciels installés avec Atlas](#logiciels-atlas) · [Vérifier et réparer Atlas](#verifier-reparer)

<a name="logiciel-7zip"></a>
### 7-Zip, pour les archives RAR et 7z

7-Zip est un logiciel libre qui ouvre presque toutes les archives. Atlas s'en sert pour les RAR et les 7z que Windows ne lit pas bien, ou qui ont un mot de passe.

**Pourquoi ?** Sans lui, certaines archives ne s'ouvrent pas, ou il y manque des fichiers.

**Comment faire**

- L'installeur l'ajoute (2 Mo) dans le dossier d'Atlas : rien n'est ajouté à Windows.
- Si 7-Zip est déjà sur ton PC, Atlas utilise le tien.
- S'il manque, passe par « Tout installer ».

**Exemple** : Joins une archive .rar avec des noms de fichiers en grec : ils sont lus correctement.

**Conseil** : Il part avec Atlas quand tu le désinstalles. Celui que tu avais installé toi-même reste.

Voir aussi : [La liste des logiciels installés avec Atlas](#logiciels-atlas) · [Joindre un fichier ou une image](#joindre-fichier)

<a name="logiciel-tailscale"></a>
### Tailscale, pour ton téléphone

Tailscale relie ton PC et ton téléphone par un lien chiffré, sans ouvrir ta box à Internet.

**Pourquoi ?** Sans lui, Atlas marche normalement sur le PC, mais pas depuis ton téléphone.

**Comment faire**

- L'installeur l'ajoute (environ 165 Mo). Réponds « Oui » quand Windows demande l'autorisation.
- Ouvre Tailscale près de l'horloge et connecte-toi : c'est la seule étape qu'Atlas ne peut pas faire à ta place.
- Installe Tailscale sur ton téléphone, avec le même compte.
- Suis ensuite « Mon téléphone ».

**Exemple** : Tu ne comptes pas utiliser Atlas depuis ton téléphone ? Décoche-le, rien d'autre n'en dépend.

**Conseil** : Gratuit pour un usage personnel. Quand tu désinstalles Atlas, l'accès du téléphone est refermé, et Tailscale est proposé au retrait seulement si Atlas l'a installé.

Voir aussi : [Utiliser Atlas depuis ton téléphone](#telephone-atlas) · [Ce que ton téléphone a le droit de faire](#telephone-securite) · [La liste des logiciels installés avec Atlas](#logiciels-atlas)

<a name="logiciel-ocr"></a>
### La lecture du texte des images et des scans

L'OCR lit le texte écrit dans une image : une capture d'écran, une photo de document, un PDF scanné. Windows 10 et 11 savent le faire : rien à installer.

**Pourquoi ?** Un modèle de vision lit aussi les images. L'OCR est plus rapide pour le texte seul, et il lit les scans de plusieurs pages.

**Comment faire**

- Joins l'image ou le PDF scanné : Atlas en lit toutes les pages sur ton PC.
- Hors de Windows, « Réparer » propose RapidOCR (environ 150 Mo) si ta version de Python le permet (3.12 ou plus ancienne).

**Exemple** : Joins la photo d'une facture : Atlas en lit le texte et peut en parler.

**Conseil** : Si Windows ne lit rien, ajoute le français dans Paramètres, « Heure et langue », « Langue et région ». Pour les écritures manuscrites, un modèle de vision donne souvent un meilleur résultat.

Voir aussi : [La liste des logiciels installés avec Atlas](#logiciels-atlas) · [Joindre un fichier ou une image](#joindre-fichier)

<a name="desinstaller-logiciels"></a>
### Retirer un logiciel installé par Atlas

Chaque logiciel se retire séparément, comme n'importe quel programme Windows. Atlas continue sans lui, avec moins de fonctions.

**Pourquoi ?** Tu restes maître de ton PC et de sa place libre. Pour tout retirer d'un coup, désinstalle Atlas : sa fenêtre propose aussi ces logiciels.

**Comment faire**

- Ollama, Docker Desktop, KiCad, Tailscale et Python : Paramètres de Windows, « Applications », « Applications installées », puis « Désinstaller ».
- Une IA locale seule : « Catalogue IA », ou la commande « ollama rm » suivie de son nom.
- WSL 2 : Paramètres, « Applications », « Fonctionnalités facultatives », « Plus de fonctionnalités Windows », puis décoche « Sous-système Windows pour Linux ».
- PyTorch, Whisper, 7-Zip, le navigateur d'Atlas et RapidOCR sont dans le dossier d'Atlas : ils partent avec lui.

**Exemple** : Retirer Docker libère 2 à 4 Go. Atlas affiche alors « Docker absent » dans « Vérifier & réparer » : ce n'est pas une panne.

**Conseil** : Après une désinstallation, « Tout installer » te propose de le remettre. Décoche-le si tu n'en veux plus.

Voir aussi : [Désinstaller Atlas](#desinstaller) · [La liste des logiciels installés avec Atlas](#logiciels-atlas)

<a name="theme-18_agent"></a>
## Confier un travail à Atlas

<a name="confier-travail"></a>
### Confier un travail à Atlas

Tu donnes un but et, si besoin, un dossier. Atlas prépare un plan, agit étape par étape, contrôle le résultat et te rend compte.

**Pourquoi ?** Dans le chat, Atlas te répond. Ici, il fait : il lit, trie, calcule, écrit des fichiers.

**Comment faire**

- Ouvre « Assistant », puis « Confier un travail ».
- Décris le résultat que tu veux, pas la méthode.
- Avec « Choisir… », donne un dossier, ou un disque ouvert dans « Accès d'Atlas », si le travail porte sur des fichiers. Atlas ne sort jamais de ce dossier, sauf par une commande que tu autorises.
- Coche ce qu'il a le droit de faire, puis « Confier ce travail ».

**Exemple** : « Range les factures de ce dossier par année, puis fais un tableau avec la date, le fournisseur et le montant ». Il peut aussi rendre un PDF, un Word ou une archive ZIP.

**Conseil** : Commence par un but court et un dossier de quelques fichiers. La réussite dépend de ton IA : une petite se perd vite. Vérifie toujours le résultat.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/confier-travail.webp" alt="Capture : Confier un travail à Atlas" width="620">

Voir aussi : [Ce qu'Atlas a le droit de faire](#droits-travail) · [Confier un travail à ton autre PC](#travail-distance) · [Coder avec Atlas dans un dossier](#coder-dossier) · [Continuer la conversation sur un travail](#continuer-travail) · [Suivre un travail, l'arrêter ou l'annuler](#suivre-travail) · [Choisir l'agent qui fait un travail](#agent-travail) · [Ton avis lui apprend à mieux travailler](#avis-travail)

<a name="droits-travail"></a>
### Ce qu'Atlas a le droit de faire

Chaque case ouvre une possibilité pour ce travail seulement. Ce qui n'est pas coché est bloqué par Atlas, pas par l'IA.

**Pourquoi ?** Une IA peut se tromper, ou lire un texte piégé dans une page ou un mail. Le blocage ne dépend donc pas d'elle.

**Comment faire**

- Coche seulement ce dont le travail a besoin.
- Une case grise n'est pas prête, ou n'est pas permise à l'agent choisi : la raison est écrite dessous.
- Quand Atlas veut envoyer, acheter ou publier, il s'arrête et te demande. Réponds « Autoriser cette fois » ou « Refuser ».

**Exemple** : Pour trier des photos, « Lire le dossier » et « Modifier le dossier » suffisent.

**Conseil** : Un fichier modifié ou supprimé est d'abord copié. « Annuler les changements » remet le dossier comme avant.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/droits-travail.webp" alt="Capture : Ce qu'Atlas a le droit de faire" width="620">

Voir aussi : [Confier un travail à Atlas](#confier-travail) · [Ce qu'Atlas peut utiliser en dehors de lui](#acces-atlas) · [Ton avis lui apprend à mieux travailler](#avis-travail)

<a name="coder-dossier"></a>
### Coder avec Atlas dans un dossier

Atlas lit ton projet, trouve les bonnes lignes, les modifie, lance les tests et corrige d'après leur résultat.

**Pourquoi ?** Un programme se vérifie en le lançant. Sans les tests, une IA croit souvent avoir réussi alors que non.

**Comment faire**

- Dans « Confier un travail », donne le dossier de ton projet.
- Coche « Lire le dossier », « Modifier le dossier » et « Lancer des commandes et des tests dans le dossier ».
- Quand Atlas veut lancer une commande, lis-la, puis choisis « Autoriser cette fois », « Autoriser pour tout ce travail » ou « Refuser ».

**Exemple** : « Corrige l'erreur quand le panier est vide, ajoute un test et lance tous les tests ».

**Conseil** : Une commande a les mêmes droits que toi sur ce PC, et Atlas ne peut pas la limiter au dossier : refuse celle que tu ne comprends pas. Écris les habitudes de ton projet dans un fichier ATLAS.md, AGENTS.md ou CLAUDE.md : il le lit à chaque fois.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/coder-dossier.webp" alt="Capture : Coder avec Atlas dans un dossier" width="620">

Voir aussi : [Continuer la conversation sur un travail](#continuer-travail) · [Voir l'avant et l'après d'un fichier](#avant-apres) · [Faire travailler Atlas sur son propre programme](#programme-atlas) · [Ce qu'Atlas a le droit de faire](#droits-travail)

<a name="continuer-travail"></a>
### Continuer la conversation sur un travail

Un travail est une conversation : Atlas garde le dossier, ses notes et ce qu'il a déjà fait.

**Comment faire**

- Ouvre le travail dans la liste.
- Pendant qu'il travaille, écris une précision puis « Ajouter » : il la lit avant sa prochaine action.
- Quand il a fini, écris la suite puis « Envoyer ».

**Exemple** : « Maintenant, fais la même chose pour la page des clients ».

**Conseil** : « Annuler les changements » défait tout le travail, suites comprises. Pour un but sans rapport, confie plutôt un nouveau travail.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/continuer-travail.webp" alt="Capture : Continuer la conversation sur un travail" width="620">

Voir aussi : [Suivre un travail, l'arrêter ou l'annuler](#suivre-travail) · [Voir l'avant et l'après d'un fichier](#avant-apres) · [Coder avec Atlas dans un dossier](#coder-dossier)

<a name="avant-apres"></a>
### Voir l'avant et l'après d'un fichier

Chaque fichier changé s'ouvre avec les lignes retirées en rouge et les lignes ajoutées en vert.

**Pourquoi ?** C'est la façon la plus sûre de vérifier : tu vois ce qui a changé, pas ce que l'IA raconte.

**Comment faire**

- Ouvre un travail, puis « Avant et après ».
- Clique sur un fichier pour montrer ou cacher ses lignes.

**Exemple** : « modifié · calcul.py +1 −1 » : une ligne remplacée par une autre.

**Conseil** : Les fichiers changés par une commande y sont aussi, et s'annulent comme les autres. Seuls les très gros dossiers, au-delà de 500 Mo, ne sont pas copiés en entier : Atlas le dit.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/avant-apres.webp" alt="Capture : Voir l'avant et l'après d'un fichier" width="620">

Voir aussi : [Suivre un travail, l'arrêter ou l'annuler](#suivre-travail) · [Coder avec Atlas dans un dossier](#coder-dossier) · [Continuer la conversation sur un travail](#continuer-travail)

<a name="ajouter-fonction"></a>
### Demander une nouvelle fonction à Atlas

Tu demandes une fonction dans la discussion. Atlas montre son plan, l'écrit avec l'IA de ton PC, l'essaie, puis te laisse l'installer.

**Pourquoi ?** La fonction est un petit module à part. S'il est raté, le reste d'Atlas marche toujours, et une mise à jour ne l'efface pas.

**Comment faire**

- Écris « ajoute un minuteur à Atlas », puis appuie sur « Commencer ». Ou ouvre « Mes ajouts » et décris la fonction.
- Atlas écrit la page, l'ouvre dans un cadre caché, remplit ses champs et appuie sur ses boutons. Si ça rate, il corrige : trois essais au plus. Garde la fenêtre d'Atlas ouverte.
- « Essayer », puis « Installer » si elle te va. Elle arrive dans le menu « Assistant ».
- Pour changer l'écran d'Atlas lui-même, prends « Modifier plutôt le programme » : il travaille alors sur une copie.

**Exemple** : « Ajoute à Atlas un calculateur de TVA : prix hors taxe, taux, et le total ».

**Conseil** : Demande une petite chose précise. Un module n'a ni Internet, ni accès à tes fichiers. L'essai automatique trouve les pannes, pas tous les mauvais calculs : vérifie avec un résultat que tu connais. Sur un PC sans carte graphique, l'écriture prend plusieurs minutes.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/ajouter-fonction.webp" alt="Capture : Demander une nouvelle fonction à Atlas" width="620">

Voir aussi : [Ouvrir, changer ou enlever un ajout](#gerer-ajouts) · [Faire travailler Atlas sur son propre programme](#programme-atlas) · [Une IA dit « je ne peux pas » alors qu'Atlas sait le faire](#capacites-atlas)

<a name="gerer-ajouts"></a>
### Ouvrir, changer ou enlever un ajout

« Mes ajouts » montre chaque fonction qu'Atlas s'est ajoutée, avec son état et ses boutons.

**Pourquoi ?** Tu gardes la main : rien n'entre en service sans ton clic, et tout s'enlève.

**Comment faire**

- « Ouvrir » la lance, ou clique sur son nom dans le menu « Assistant ». Dans la discussion, « ouvre » suivi de son nom marche aussi.
- « Changer… » demande une modification. La version en service reste jusqu'à ce que tu installes la nouvelle.
- « Version d'avant » échange avec la précédente.
- « Éteindre » l'enlève du menu sans rien effacer. « Supprimer » efface aussi ce qu'elle avait gardé.

**Exemple** : « Changer… », puis « ajoute un bouton pause ».

**Conseil** : Atlas se sert de tes ajouts installés comme exemples pour écrire les suivants.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/gerer-ajouts.webp" alt="Capture : Ouvrir, changer ou enlever un ajout" width="620">

Voir aussi : [Demander une nouvelle fonction à Atlas](#ajouter-fonction) · [Voir et éteindre ce qu'Atlas a créé](#creations) · [Faire travailler Atlas sur son propre programme](#programme-atlas)

<a name="capacites-atlas"></a>
### Une IA dit « je ne peux pas » alors qu'Atlas sait le faire

Atlas donne à toutes tes IA la même fiche de ce qu'il sait faire. Si l'une d'elles nie une de ces fonctions, il écrit « Correction d'Atlas » sous sa réponse.

**Pourquoi ?** Une IA ne connaît que ce qu'elle a lu pendant son entraînement. Elle ne sait pas qu'elle tourne dans Atlas.

**Comment faire**

- Tu n'as rien à régler : la fiche suit chaque question, même si tu changes d'IA.
- Suis l'indication écrite sous « Correction d'Atlas ».

**Exemple** : Tu demandes « peux-tu te coder ? ». L'IA répond non. Atlas ajoute : écris « ajoute un minuteur à Atlas ».

**Conseil** : Une petite IA peut encore se tromper. La fiche n'enlève pas les refus appris à l'entraînement : pour cela, change d'IA. Discuter ne change jamais ses poids.

Voir aussi : [Demander une nouvelle fonction à Atlas](#ajouter-fonction) · [Le niveau : Normal, Non censuré ou Extrême](#non-censure)

<a name="programme-atlas"></a>
### Faire travailler Atlas sur son propre programme

Atlas copie son programme dans tes Documents et travaille dans cette copie. L'Atlas que tu utilises ne bouge pas.

**Pourquoi ?** Un programme qui se modifie en marche peut se casser. La copie permet d'essayer sans risque pour ton Atlas.

**Comment faire**

- Dans la discussion, écris ce que tu veux changer, par exemple « ajoute-toi un bouton pour effacer ma question », puis « Commencer ». Si les tests échouent, Atlas corrige, deux fois au plus.
- Ou dans « Confier un travail », ouvre « Le programme d'Atlas », puis « Créer la copie de travail ».
- « Donner du travail à Atlas » prépare le formulaire : écris ce que tu veux changer.
- « Tester » démarre la copie et lance tous ses tests, plusieurs minutes.
- « Essayer » l'ouvre dans ton navigateur, avec des données vides.

**Exemple** : « Ajoute un bouton pour effacer le texte de ma question ».

**Conseil** : Demande une petite chose à la fois. Le programme d'Atlas est grand : une IA de moins de 14 milliards de paramètres s'y perd vite.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/programme-atlas.webp" alt="Capture : Faire travailler Atlas sur son propre programme" width="620">

Voir aussi : [Demander une nouvelle fonction à Atlas](#ajouter-fonction) · [Faire corriger une panne par Atlas](#corriger-panne) · [Installer ta version d'Atlas, ou revenir en arrière](#programme-installer) · [Coder avec Atlas dans un dossier](#coder-dossier) · [Voir l'avant et l'après d'un fichier](#avant-apres) · [Mettre Atlas à jour](#mises-a-jour)

<a name="corriger-panne"></a>
### Faire corriger une panne par Atlas

À partir d'une erreur de ses journaux, Atlas cherche la cause dans une copie de son programme, la corrige et la teste.

**Pourquoi ?** Tu n'as pas à recopier l'erreur, et ton Atlas ne bouge pas.

**Comment faire**

- Dans « Journaux », « Erreurs et bugs », appuie sur « Préparer une correction ».
- Atlas fait une copie neuve et y travaille. Il te demande ton accord avant de lancer des commandes.
- S'il a changé quelque chose, tous les tests partent seuls : plusieurs minutes.
- « À relire », dans « Le programme d'Atlas » : lis les lignes changées, puis « Installer… » si elles te vont.
- « Pas réussie » : tu peux recommencer. L'essai suivant sait ce qui a raté.

**Exemple** : « Page : KeyError », vue cinq fois. Atlas lit le fichier nommé, corrige la ligne et ajoute un test.

**Conseil** : Le bouton est là pour « Bug d'Atlas » et « Bug de l'écran » seulement. Une correction à la fois. Une IA locale échoue souvent à ce travail : prends-en une de plus de 14 milliards de paramètres. Des tests réussis ne prouvent pas que la panne est réglée.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/corriger-panne.webp" alt="Capture : Faire corriger une panne par Atlas" width="620">

Voir aussi : [Le journal des erreurs et des bugs](#journaux-erreurs) · [Faire travailler Atlas sur son propre programme](#programme-atlas) · [Installer ta version d'Atlas, ou revenir en arrière](#programme-installer)

<a name="programme-installer"></a>
### Installer ta version d'Atlas, ou revenir en arrière

Toi seul peux installer une copie : Atlas n'a aucun outil pour le faire.

**Comment faire**

- « Installer… » s'active quand la copie est testée, et essayée si l'écran change. Relis les lignes, puis confirme.
- Ferme Atlas et rouvre-le : il sauvegarde l'ancienne version, pose la nouvelle et la contrôle. Si elle ne démarre pas, il remet l'ancienne.
- « Changements installés » permet de retirer ou de remettre un changement.
- « Revenir à la version officielle » défait tout, au prochain démarrage.

**Exemple** : Une mise à jour officielle remplace ton programme modifié. Au démarrage suivant, Atlas reporte seul tes changements dans une copie neuve et la teste. Il te prévient si les mêmes lignes ont changé. Toi seul l'installes.

**Conseil** : Si l'écran ne marche plus, ferme Atlas et lance REVENIR\_VERSION\_OFFICIELLE.bat dans son dossier. Tes discussions et tes données ne changent jamais.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/programme-installer.webp" alt="Capture : Installer ta version d'Atlas, ou revenir en arrière" width="620">

Voir aussi : [Faire travailler Atlas sur son propre programme](#programme-atlas) · [Mettre Atlas à jour](#mises-a-jour) · [Sauvegarder mes données](#sauvegarder)

<a name="travail-a-blanc"></a>
### Essayer un travail à blanc

Coché, Atlas lit et réfléchit comme d'habitude, mais ne change aucun fichier. Il note ce qu'il aurait fait.

**Pourquoi ?** Tu vois ses choix avant de lui confier un disque.

**Comment faire**

- Coche « À blanc » avant de confier le travail.
- Ouvre ensuite son journal : chaque action prévue a un rond.
- Si cela te convient, confie le même travail sans la case.

**Exemple** : « Range mes téléchargements par année », d'abord à blanc.

**Conseil** : Les logiciels, le navigateur et les commandes sont coupés à blanc. Au vrai passage, l'IA peut choisir un peu autrement.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/travail-a-blanc.webp" alt="Capture : Essayer un travail à blanc" width="620">

Voir aussi : [Voir le plan avant de commencer](#plan-travail) · [Les protections, et comment les couper](#protections-pc) · [Confier un travail à Atlas](#confier-travail)

<a name="plan-travail"></a>
### Voir le plan avant de commencer

Coché, Atlas te montre ses étapes et attend ton accord avant d'agir.

**Comment faire**

- Garde « Me montrer le plan avant de commencer » coché.
- Quand le plan s'affiche, corrige-le si besoin, une étape par ligne.
- Appuie sur « Valider et commencer ».

**Exemple** : Ajoute une ligne « Ne touche pas au dossier 2024 ».

**Conseil** : Même décoché, Atlas te montre le plan quand un travail proche avait été « à revoir ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/plan-travail.webp" alt="Capture : Voir le plan avant de commencer" width="620">

Voir aussi : [Confier un travail à Atlas](#confier-travail) · [Suivre un travail, l'arrêter ou l'annuler](#suivre-travail)

<a name="suivre-travail"></a>
### Suivre un travail, l'arrêter ou l'annuler

La liste montre tes travaux. Ouvre-en un pour voir son compte rendu, son plan, chaque action, et l'avant et l'après de chaque fichier.

**Pourquoi ?** Le journal dit ce qui a vraiment été fait, pas ce que l'IA raconte.

**Comment faire**

- « T'attend » : Atlas a une question ou demande un accord, ouvre le travail pour répondre.
- « Arrêter » coupe tout de suite, « Reprendre » continue là où il en était.
- « Annuler les changements » remet les fichiers comme avant, sauf ceux que tu as modifiés depuis.

**Exemple** : Le PC redémarre au milieu d'un tri : Atlas reprend à l'action suivante.

**Conseil** : Discuter pendant ce temps est possible : le chat passe avant, et le travail attend son tour.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/suivre-travail.webp" alt="Capture : Suivre un travail, l'arrêter ou l'annuler" width="620">

Voir aussi : [Continuer la conversation sur un travail](#continuer-travail) · [Voir l'avant et l'après d'un fichier](#avant-apres) · [Ton avis lui apprend à mieux travailler](#avis-travail) · [Régler l'agent](#reglages-agent) · [Tout arrêter d'un coup](#tout-arreter)

<a name="avis-travail"></a>
### Ton avis lui apprend à mieux travailler

Quand tu dis « Bon résultat », Atlas garde la façon de faire et s'en inspire pour un travail proche. Avec « À revoir », il garde ta remarque.

**Pourquoi ?** Sans ton avis, il n'apprend rien : il ne peut pas savoir seul si c'est bien ce que tu voulais.

**Comment faire**

- À la fin d'un travail, écris une remarque si tu veux.
- Appuie sur « Bon résultat » ou « À revoir ».
- « Méthodes apprises » montre tout ce qu'il a retenu. « Oublier » efface une méthode.

**Exemple** : « À revoir : garde les noms d'origine ». La fois suivante, cette remarque est sous ses yeux.

**Conseil** : Après trois réussites du même genre, Atlas te propose d'en faire un skill, que tu valides.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/avis-travail.webp" alt="Capture : Ton avis lui apprend à mieux travailler" width="620">

Voir aussi : [Les réflexes d'Atlas](#reflexes) · [Suivre un travail, l'arrêter ou l'annuler](#suivre-travail) · [Écrire soi-même un skill ou un agent](#skill-creer)

<a name="reglages-agent"></a>
### Régler l'agent

Ces réglages valent pour tous les travaux.

**Comment faire**

- « Actions au maximum » et « Minutes au maximum » : au-delà, Atlas s'arrête et tu peux le faire reprendre.
- « Me demander avant chaque modification » : plus lent, mais tu vois tout.
- « Reprendre tout seul après une coupure » : deux fois au plus par travail.

**Exemple** : 40 actions et 60 minutes suffisent pour un dossier d'une vingtaine de fichiers. Pour coder, monte à 100 actions.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/reglages-agent.webp" alt="Capture : Régler l'agent" width="620">

Voir aussi : [Suivre un travail, l'arrêter ou l'annuler](#suivre-travail) · [Ce qu'Atlas a le droit de faire](#droits-travail)

<a name="taches-programmees"></a>
### Programmer une tâche

Atlas lance un travail à l'heure que tu choisis, puis te prévient.

**Comment faire**

- Ouvre « Assistant », puis « Tâches programmées ».
- Décris le travail et choisis quand.
- Coche seulement les droits utiles, puis « Programmer ».

**Exemple** : Dans le chat, écris « Chaque lundi à 9 h, résume les nouvelles de mon secteur » : Atlas prépare la tâche, tu confirmes avec « Programmer ».

**Conseil** : Atlas doit être ouvert et le PC allumé. Une action sensible attend ton accord, même la nuit.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/taches-programmees.webp" alt="Capture : Programmer une tâche" width="620">

Voir aussi : [Choisir quand la tâche part](#tache-quand) · [Choisir l'agent qui fait un travail](#agent-travail) · [Un simple rappel](#tache-rappel) · [Ses résultats et tes remarques](#suivre-tache) · [Confier un travail à Atlas](#confier-travail)

<a name="tache-quand"></a>
### Choisir quand la tâche part

Tous les jours, certains jours, toutes les x heures ou une seule fois.

**Comment faire**

- Choisis « Quand », puis l'heure, le nombre d'heures ou la date.
- Laisse cochée la case « Si le PC était éteint à cette heure, le faire au retour » pour un rattrapage unique.

**Exemple** : « Certains jours », lundi et jeudi, à 08:30.

**Conseil** : Si ton PC est presque toujours éteint à cette heure, Atlas te propose une heure qui marche mieux.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/tache-quand.webp" alt="Capture : Choisir quand la tâche part" width="620">

Voir aussi : [Programmer une tâche](#taches-programmees) · [Ses résultats et tes remarques](#suivre-tache)

<a name="tache-rappel"></a>
### Un simple rappel

Coché, Atlas ne travaille pas : il te rappelle seulement ta phrase, à l'heure dite.

**Comment faire**

- Écris le rappel, coche « Seulement me le rappeler, sans travailler », puis choisis quand.

**Exemple** : « Sortir les poubelles », le jeudi à 19:00. Tu peux aussi l'écrire dans le chat : « Rappelle-moi demain à 9 h d'appeler le garage ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/tache-rappel.webp" alt="Capture : Un simple rappel" width="620">

Voir aussi : [Programmer une tâche](#taches-programmees) · [Les notifications d'Atlas](#notifications)

<a name="suivre-tache"></a>
### Ses résultats et tes remarques

Chaque tâche garde ses dernières fois et les remarques que tu lui as faites.

**Pourquoi ?** Une remarque donnée sur un résultat est relue à chaque fois suivante : la tâche s'améliore avec toi.

**Comment faire**

- Ouvre « Les dernières fois », puis « Voir » pour lire un résultat et donner ton avis.
- « Active » met la tâche en pause sans l'effacer.
- « Modifier » change l'heure, les droits ou le dossier confié.

**Exemple** : Remarque « Cinq lignes au plus » : les résumés suivants sont courts.

**Conseil** : « Atlas te propose » apparaît quand tu confies le même travail au moins trois jours différents.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/suivre-tache.webp" alt="Capture : Ses résultats et tes remarques" width="620">

Voir aussi : [Programmer une tâche](#taches-programmees) · [Ton avis lui apprend à mieux travailler](#avis-travail) · [Choisir quand la tâche part](#tache-quand)

<a name="notifications"></a>
### Les notifications d'Atlas

Atlas te prévient quand un travail est fini, quand il attend ton accord et quand un rappel arrive.

**Comment faire**

- La notification s'affiche dans Windows et dans la fenêtre d'Atlas.
- « Voir » ouvre directement le travail.

**Exemple** : « Atlas t'attend : un plan est à valider ».

**Conseil** : Rien dans Windows ? Ouvre Paramètres de Windows, Système, Notifications, et coupe « Ne pas déranger ». Le message reste visible dans Atlas.

Voir aussi : [Un simple rappel](#tache-rappel) · [Suivre un travail, l'arrêter ou l'annuler](#suivre-travail)

<a name="theme-19_acces"></a>
## Accès d'Atlas : tout le PC, Google, navigateur, logiciels

<a name="acces-atlas"></a>
### Ce qu'Atlas peut utiliser en dehors de lui

« Accès d'Atlas » réunit tes disques, le réseau, Google, le navigateur et les logiciels de ton PC. Tout est fermé au départ.

**Pourquoi ?** Tu vois au même endroit ce qui est ouvert, et tu le fermes d'un clic. Atlas ne peut rien ouvrir lui-même.

**Comment faire**

- Ouvre « Assistant », puis « Accès d'Atlas ».
- Ouvre seulement ce qui te sert.
- Pour chaque travail, coche ensuite le droit correspondant.

**Exemple** : Un site autorisé ici ne sert que si « Utiliser le navigateur d'Atlas » est coché pour le travail.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/acces-atlas.webp" alt="Capture : Ce qu'Atlas peut utiliser en dehors de lui" width="264">

Voir aussi : [Donner à Atlas l'accès total au PC](#acces-total) · [Relier Gmail, Agenda et Drive](#relier-google) · [Le navigateur d'Atlas](#navigateur-atlas) · [Laisser Atlas utiliser tes logiciels](#logiciels-pc) · [Ce qu'Atlas a le droit de faire](#droits-travail)

<a name="acces-total"></a>
### Donner à Atlas l'accès total au PC

« Accès total » ouvre tous les disques de ton PC d'un coup. Tu peux aussi n'ouvrir qu'un disque, un dossier ou un partage du réseau.

**Pourquoi ?** Sans cela, Atlas ne travaille que dans un dossier précis et refuse un disque entier.

**Comment faire**

- Ouvre « Assistant », puis « Accès d'Atlas ».
- Coche « Accès total », ou écris un lieu puis « Ouvrir ce lieu ».
- Pour un NAS ou un autre PC, écris son partage, par exemple \\\\\\\\NAS\\\\Documents.
- « Tout fermer » coupe tout de suite, même pendant un travail.

**Exemple** : Ouvre D:, puis confie le travail « Mets toutes mes factures de 2024 dans un dossier Factures/2024 » avec le dossier D:\\.

**Conseil** : Ouvrir un lieu ne lance rien. Un travail porte sur un seul lieu à la fois. Pour un partage protégé, ouvre-le une première fois dans l'Explorateur de Windows : Atlas ne garde pas ce mot de passe.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/acces-total.webp" alt="Capture : Donner à Atlas l'accès total au PC" width="620">

Voir aussi : [Les protections, et comment les couper](#protections-pc) · [Laisser Atlas apprendre tes disques](#apprendre-pc) · [Ranger un dossier](#ranger-dossier) · [Confier un travail à Atlas](#confier-travail)

<a name="protections-pc"></a>
### Les protections, et comment les couper

Cinq protections restent actives quand Atlas travaille sur un disque ou un grand dossier. Chacune a son interrupteur.

**Pourquoi ?** Une IA peut se tromper ou lire un texte piégé. C'est Atlas qui bloque, pas l'IA.

**Comment faire**

- Pour un seul travail : dans « Confier un travail », ouvre « Protections coupées pour ce travail seulement ». Au travail suivant, elle est de nouveau active.
- Pour toujours : décoche-la dans « Accès d'Atlas ».
- Pour qu'un travail sur tout le PC aille sur Internet, coupe « Internet, Google et connecteurs ».

**Exemple** : « Remplis cette page web avec les chiffres de mes factures » : coupe Internet pour ce travail seulement.

**Conseil** : Ne coupe jamais les deux premières sans raison : une erreur dans Windows ou un mot de passe recopié se répare mal. Les fichiers d'Atlas lui-même restent toujours protégés. Atlas reconnaît les secrets au nom et à la forme : ce n'est pas infaillible.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/protections-pc.webp" alt="Capture : Les protections, et comment les couper" width="620">

Voir aussi : [Donner à Atlas l'accès total au PC](#acces-total) · [Confier un travail à Atlas](#confier-travail) · [Ce qu'Atlas a le droit de faire](#droits-travail)

<a name="apprendre-pc"></a>
### Laisser Atlas apprendre tes disques

Atlas lit tes documents en entier et en fond, les garde dans sa mémoire et écrit une fiche courte pour chacun.

**Pourquoi ?** Tu poses ensuite tes questions dans le chat, sans chercher le bon fichier.

**Comment faire**

- Ouvre un lieu et laisse « Apprendre » coché.
- Appuie sur « Commencer ». Tu peux mettre en pause, continuer à discuter ou fermer Atlas : il reprend au même endroit.
- « Fichiers laissés de côté » donne la raison pour chacun.
- « Oublier » retire de la mémoire ce qui vient d'un lieu.
- « Mes PC reliés aident » partage l'écriture des fiches avec tes PC du Mini-datacenter.

**Exemple** : « Quand se termine la garantie de ma chaudière ? », une fois tes documents appris.

**Conseil** : Un disque entier demande des heures, parfois des jours. Atlas s'arrête à 5 000 documents : tu peux changer ce nombre. « Mes PC reliés aident » est décoché au départ : tes documents passent alors par ces PC, par la liaison chiffrée, jamais par un téléphone ni un service en ligne. Une fiche est écrite par ton IA et peut contenir une erreur : le document fait foi. Avec « Créer l'index », ces textes se retrouvent aussi par leur sens.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/apprendre-pc.webp" alt="Capture : Laisser Atlas apprendre tes disques" width="620">

Voir aussi : [Tout reprendre en entier, en un clic](#tout-reprendre) · [Donner à Atlas l'accès total au PC](#acces-total) · [Ranger un dossier](#ranger-dossier) · [Les protections, et comment les couper](#protections-pc)

<a name="ranger-dossier"></a>
### Ranger un dossier

Atlas propose un sous-dossier pour chaque fichier en vrac. Rien ne bouge avant ton accord.

**Comment faire**

- Choisis un dossier, puis « Proposer un rangement ».
- Ouvre chaque groupe et décoche ce qui ne va pas.
- Appuie sur « Ranger ».
- « Annuler ce rangement » remet chaque fichier à sa place.

**Exemple** : Tes téléchargements deviennent « Factures/2024 », « Photos » et « Installateurs ».

**Conseil** : Les fichiers identiques vont dans « Doublons à vérifier » : à toi de les supprimer. Un dossier de projet ou de logiciel n'est jamais défait. Mille fichiers au plus à la fois.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/ranger-dossier.webp" alt="Capture : Ranger un dossier" width="620">

Voir aussi : [Donner à Atlas l'accès total au PC](#acces-total) · [Laisser Atlas apprendre tes disques](#apprendre-pc) · [Journal des actions](#journal-actions)

<a name="journal-actions"></a>
### Journal des actions

Une liste de ce qu'Atlas a lu, écrit, déplacé ou voulu faire, la plus récente en haut.

**Comment faire**

- Dans « Accès d'Atlas », ouvre « Journal des actions ».
- Écris un nom de fichier pour le retrouver.
- « Annuler » remet les fichiers de ce travail ou de ce rangement comme avant.

**Exemple** : Cherche « facture » pour voir où chaque facture est allée.

**Conseil** : Le journal garde les 5 000 dernières actions, pendant la durée choisie dans « Journaux », sans le contenu des fichiers. Un rond veut dire « à blanc » : rien n'a changé.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/journal-actions.webp" alt="Capture : Journal des actions" width="620">

Voir aussi : [Journaux : relire ce qu'Atlas a fait](#journaux) · [Ranger un dossier](#ranger-dossier) · [Suivre un travail, l'arrêter ou l'annuler](#suivre-travail) · [Les protections, et comment les couper](#protections-pc)

<a name="relier-google"></a>
### Relier Gmail, Agenda et Drive

Atlas peut lire tes mails, ton agenda et tes fichiers Drive quand tu le demandes.

**Pourquoi ?** Google demande une clé à toi pour cela. Elle est gratuite et se crée une seule fois, en dix minutes environ. Atlas la garde chiffrée sur ce PC, et ton mot de passe ne passe jamais par lui.

**Comment faire**

- Suis les étapes affichées : projet, services, mode « Personnel », client « Application de bureau ».
- Donne à Atlas le fichier JSON téléchargé.
- Choisis les services, puis « Se connecter à Google ».
- La page de Google s'ouvre : accepte. Google peut prévenir que l'application n'est pas vérifiée, car c'est la tienne.

**Exemple** : Dans le chat : « Quels mails non lus ai-je reçus aujourd'hui ? ».

**Conseil** : Atlas n'apprend rien de tes mails. « Se déconnecter » efface la clé et la fait annuler par Google.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/relier-google.webp" alt="Capture : Relier Gmail, Agenda et Drive" width="620">

Voir aussi : [Laisser Atlas écrire un mail ou un rendez-vous](#ecrire-google) · [Ce qu'Atlas peut utiliser en dehors de lui](#acces-atlas)

<a name="ecrire-google"></a>
### Laisser Atlas écrire un mail ou un rendez-vous

Coché, Atlas peut préparer un brouillon, envoyer un mail, ajouter un rendez-vous ou créer un fichier Drive.

**Comment faire**

- Coche la case, puis reconnecte-toi à Google.
- Avant chaque action, Atlas te montre le texte et le destinataire.
- Relis, puis autorise ou refuse.

**Exemple** : « Réponds à Paul que je viens samedi » : tu vois le message avant qu'il parte.

**Conseil** : Cet accord n'est jamais gardé : il est demandé à chaque fois.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/ecrire-google.webp" alt="Capture : Laisser Atlas écrire un mail ou un rendez-vous" width="620">

Voir aussi : [Relier Gmail, Agenda et Drive](#relier-google) · [Ce qu'Atlas a le droit de faire](#droits-travail)

<a name="navigateur-atlas"></a>
### Le navigateur d'Atlas

Atlas ouvre une page dans une fenêtre à part, la lit, remplit un champ ou clique, seulement sur les sites de ta liste.

**Pourquoi ?** Certaines informations ne se trouvent qu'en cliquant dans un site.

**Comment faire**

- Appuie sur « Installer » la première fois (environ 40 Mo ; il se sert d'Edge ou de Chrome, déjà présents).
- Écris un site, puis « Autoriser ce site ».
- Dans « Confier un travail », coche « Utiliser le navigateur d'Atlas ».

**Exemple** : « Trouve l'horaire du premier train de samedi pour Lyon », avec sncf-connect.com autorisé.

**Conseil** : Il ne connaît ni tes comptes ni tes mots de passe. S'il faut te connecter, il te laisse la main dans sa fenêtre. Il demande avant d'acheter, d'envoyer ou de publier.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/navigateur-atlas.webp" alt="Capture : Le navigateur d'Atlas" width="620">

Voir aussi : [Ce qu'Atlas peut utiliser en dehors de lui](#acces-atlas) · [Ce qu'Atlas a le droit de faire](#droits-travail) · [Les sites permis et interdits](#explorateur-sites)

<a name="logiciels-pc"></a>
### Laisser Atlas utiliser tes logiciels

Atlas lit le texte et les boutons d'une fenêtre, puis clique et écrit, seulement dans les logiciels que tu permets.

**Comment faire**

- Appuie sur « Installer » la première fois.
- Coche « Permettre à Atlas d'utiliser mes logiciels ».
- Choisis un logiciel, puis « Autoriser ce logiciel », ou coche « Tous mes logiciels d'un coup ».
- Dans « Confier un travail », coche « Utiliser mes logiciels ».

**Exemple** : « Écris la liste des courses dans le Bloc-notes ».

**Conseil** : Tiens la touche Échap une demi-seconde et tout s'arrête. Il demande avant de payer, d'envoyer, de publier ou de supprimer. Les réglages de Windows, les terminaux, les navigateurs et les coffres de mots de passe sont interdits d'office. L'Explorateur et les éditeurs de code s'ajoutent un par un. Windows seulement.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/logiciels-pc.webp" alt="Capture : Laisser Atlas utiliser tes logiciels" width="620">

Voir aussi : [Laisser Atlas voir l'écran](#voir-ecran) · [Laisser Atlas jouer à un jeu vidéo](#jeux-video) · [Confier un travail à ton autre PC](#travail-distance) · [Ce qu'Atlas a le droit de faire](#droits-travail) · [Tout arrêter d'un coup](#tout-arreter)

<a name="voir-ecran"></a>
### Laisser Atlas voir l'écran

Certains logiciels dessinent eux-mêmes leurs boutons. Atlas regarde alors l'image de la fenêtre et se sert de la souris.

**Comment faire**

- Installe une IA qui voit les images, dans le « Catalogue IA ».
- Dans « Accès d'Atlas », coche « Voir l'écran et se servir de la souris ». Le nom de l'IA qui regarde s'affiche dessous.
- Confie le travail comme d'habitude : Atlas ne regarde l'image que si la lecture directe ne suffit pas.

**Exemple** : « Dans mon logiciel de dessin, ouvre le menu Calques et crée un calque ».

**Conseil** : C'est plus lent et moins sûr que la lecture directe : une petite IA vise parfois mal. Atlas agrandit l'endroit et le contrôle avant chaque clic, et renonce s'il a un doute. Il ne voit que la fenêtre permise ; ce qui passe devant est noirci. L'image n'est pas gardée et ne quitte pas ce PC.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/voir-ecran.webp" alt="Capture : Laisser Atlas voir l'écran" width="620">

Voir aussi : [Laisser Atlas utiliser tes logiciels](#logiciels-pc) · [Laisser Atlas jouer à un jeu vidéo](#jeux-video) · [Choisir et installer une IA locale](#catalogue)

<a name="jeux-video"></a>
### Laisser Atlas jouer à un jeu vidéo

Dans un logiciel marqué « Jeu », Atlas tient des touches, tourne la vue et joue image par image.

**Comment faire**

- Autorise le jeu dans la liste, puis coche « Jeu » à côté de son nom.
- Coche aussi « Voir l'écran ».
- Confie un travail, par exemple « Dans ce jeu, avance jusqu'à la maison ».
- Mets le jeu en mode fenêtré si l'image est noire.

**Exemple** : « Joue cinq minutes et ramasse du bois ».

**Conseil** : Beaucoup de jeux en ligne interdisent les robots et peuvent bannir ton compte, même sans tricher : lis leurs règles avant. Atlas ne se cache pas et ne contourne aucune protection contre la triche. Il regarde une image toutes les quelques secondes : il convient aux jeux lents, pas aux jeux de réflexes. Il s'arrête devant un achat.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/jeux-video.webp" alt="Capture : Laisser Atlas jouer à un jeu vidéo" width="620">

Voir aussi : [Laisser Atlas voir l'écran](#voir-ecran) · [Laisser Atlas utiliser tes logiciels](#logiciels-pc) · [Tout arrêter d'un coup](#tout-arreter)

<a name="theme-20_reflexes"></a>
## Les réflexes : des réseaux créés par Atlas

<a name="reflexes"></a>
### Les réflexes d'Atlas

Un réflexe est un tout petit réseau de neurones qu'Atlas crée avec tes corrections, pour une question précise.

**Pourquoi ?** Ton IA est un gros modèle fabriqué ailleurs. Les réflexes sont ce qu'Atlas construit lui-même, à partir de ton environnement. Ils l'aident à choisir, sans remplacer ton IA.

**Comment faire**

- Continue à utiliser Atlas et corrige-le.
- Après environ 60 exemples, il entraîne un réseau quand le PC est libre, en quelques secondes sur le processeur.
- Il l'essaie en silence sur des cas nouveaux, à côté de sa méthode habituelle.
- S'il fait nettement mieux, il te le propose.

**Exemple** : Huit réflexes existent. Tes choix en nourrissent cinq : le sujet d'une demande, la prochaine action, un travail à surveiller, le plugin utile, Internet utile ou non. Trois viennent du travail d'Atlas : la durée d'un travail, s'il va avancer, et si tu parles de lui.

**Conseil** : Deux réflexes qui lisent le même genre d'entrée peuvent se relier : l'un écoute la réponse de l'autre, si l'examen montre que c'est mieux. Décoche la case et Atlas n'ajoute plus d'exemple. « Tout oublier » efface les exemples et les réseaux d'un réflexe. Pour l'arrêter sans rien perdre, éteins-le dans « Créations d'Atlas ». Tout reste sur ce PC.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/reflexes.webp" alt="Capture : Les réflexes d'Atlas" width="620">

Voir aussi : [Corriger le sujet d'une réponse](#corriger-sujet) · [Mettre un réflexe en service](#reflexe-service) · [Ton avis lui apprend à mieux travailler](#avis-travail) · [Comment Atlas apprend vraiment](#facons-apprendre)

<a name="conscience"></a>
### Demander à Atlas ce qu'il fait

Pose-lui la question dans le chat. Il lit son état réel et répond tout de suite, sans IA qui devine.

**Pourquoi ?** L'IA du chat ne voyait pas les travaux de fond. Elle pouvait se tromper en te répondant.

**Comment faire**

- « Que fais-tu en ce moment ? » donne ses travaux, leur avancement et les appareils connectés.
- « Qu'as-tu fait aujourd'hui ? » donne ce qui est fini, ce qui a raté et pourquoi. « Hier », « cette nuit » et « cette semaine » marchent aussi.
- « Pourquoi l'index n'avance pas ? » donne la raison, si elle est connue.
- Pour voir la même chose à l'écran, ouvre « Activité en direct ».

**Exemple** : « Index de la mémoire : en cours, 1240 sur 3100 textes (40 %), encore environ 25 minutes. »

**Conseil** : Si la réponse tombe à côté, appuie sur « Ce n'était pas ma question » : ton IA répond à la place, et Atlas retient. Trois de ses petits réseaux apprennent de ce journal : la durée d'un travail, s'il va avancer, et si une question parle de lui. Ils servent seulement s'ils font mieux que sa méthode simple, et leurs réponses sont toujours annoncées comme des estimations. Un réseau peut en écouter un autre : cette liaison est gardée seulement si elle réussit l'examen, et elle se voit dans Neural Live. Le journal garde des noms, des durées et des nombres, jamais tes textes, pendant la durée choisie dans « Journaux ».

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/conscience.webp" alt="Capture : Demander à Atlas ce qu'il fait" width="620">

Voir aussi : [Journaux : relire ce qu'Atlas a fait](#journaux) · [Atlas te prévient tout seul](#conscience-prevenir) · [Atlas se répare tout seul](#conscience-reparer) · [Voir ce que fait Atlas en direct](#activite) · [Les réflexes d'Atlas](#reflexes) · [Atlas Neural Live : voir Atlas travailler en 3D](#neural-live)

<a name="conscience-prevenir"></a>
### Atlas te prévient tout seul

Un avis s'affiche quand un appareil part en plein travail, quand un travail échoue ou ne bouge plus, et après une réparation.

**Comment faire**

- Ouvre « Activité en direct ».
- Décoche « Me prévenir quand quelque chose d'important se passe » pour couper ces avis.

**Exemple** : « Portable s'est déconnecté. Son travail est repris par ce PC. »

**Conseil** : Quatre avis par heure au plus, et jamais deux fois le même en 30 minutes. Un travail que tu arrêtes toi-même ne donne aucun avis.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/conscience-prevenir.webp" alt="Capture : Atlas te prévient tout seul" width="620">

Voir aussi : [Demander à Atlas ce qu'il fait](#conscience) · [Atlas se répare tout seul](#conscience-reparer) · [Quand une machine s'éteint](#parc-releve)

<a name="conscience-reparer"></a>
### Atlas se répare tout seul

Atlas reconnaît quatre pannes et essaie ce qui a déjà marché chez toi.

**Comment faire**

- Son moteur s'arrête : il le redémarre.
- Un travail ne bouge plus depuis 20 minutes : il refait l'étape, ou recharge l'IA.
- La relecture se met en pause sur une erreur : il la relance.
- Un téléchargement échoue : il le reprend où il en était.

**Exemple** : « Problème réparé. Le moteur local s'est arrêté. J'ai choisi de redémarrer le moteur, et ça marche. »

**Conseil** : Il vérifie le résultat, s'arrête après trois essais, puis attend six heures avant d'y revenir. Il ne change aucun réglage et n'efface rien. « Tout arrêter » bloque aussi les réparations.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/conscience-reparer.webp" alt="Capture : Atlas se répare tout seul" width="620">

Voir aussi : [Demander à Atlas ce qu'il fait](#conscience) · [Atlas te prévient tout seul](#conscience-prevenir) · [Contrôler et réparer le moteur des IA](#diagnostic-moteur) · [Tout arrêter d'un coup](#tout-arreter)

<a name="routes"></a>
### Les routes : Atlas se crée des chemins plus rapides

Atlas chronomètre chaque étape d'une réponse, puis essaie des chemins plus courts. Il garde seulement ceux qui font vraiment gagner du temps.

**Pourquoi ?** Une bonne partie de l'attente se passe avant le premier mot : charger l'IA, lire le contexte, chercher.

**Comment faire**

- Utilise Atlas normalement, il mesure d'abord.
- Il ouvre une route là où l'attente est la plus longue.
- Il compare avec et sans elle.
- Au moins 15 % plus rapide, sans réponse plus souvent à côté : il la garde. Sinon, il l'annule.
- Sous une réponse, ouvre « Avant d'écrire » pour lire le temps de chaque étape.
- Dans Neural Live, chaque route est un trait animé jaune citron.

**Exemple** : « Préparation à l'avance » charge l'IA dès que tu commences à écrire : elle est prête quand tu envoies.

**Conseil** : Une route peut être un raccourci, un groupe, un petit réseau ou une réponse gardée. Elle ne touche jamais aux protections ni aux IA en ligne, et « Tout arrêter » coupe tout. Atlas note des durées, pas tes textes. La vitesse d'écriture dépend surtout de ta carte graphique : une route ne la change pas.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/routes.webp" alt="Capture : Les routes : Atlas se crée des chemins plus rapides" width="620">

Voir aussi : [Garder une réponse pour la revoir tout de suite](#garder-reponse) · [Les réflexes d'Atlas](#reflexes) · [Neural Live : lire les couleurs et le chemin d'une réponse](#neural-live-couleurs) · [Tout arrêter d'un coup](#tout-arreter)

<a name="garder-reponse"></a>
### Garder une réponse pour la revoir tout de suite

« Garder cette réponse », sous la première réponse d'une discussion, la redonne tout de suite si tu reposes la même question.

**Comment faire**

- Clique « Garder cette réponse ».
- Plus tard, pose la même question dans une nouvelle discussion.
- « Régénérer » l'oublie et en demande une nouvelle.

**Exemple** : Ta recette de pâte à crêpes, demandée chaque mois.

**Conseil** : Elle sert un mois au plus. Atlas l'ignore si tu as changé d'IA, de souvenirs ou de direction. Il refuse de garder une réponse qui dépend d'une page web, d'un fichier ou de la date. Supprimer la discussion l'efface aussi.

Voir aussi : [Les routes : Atlas se crée des chemins plus rapides](#routes)

<a name="reflexe-service"></a>
### Mettre un réflexe en service

Un réseau n'est proposé que s'il bat la méthode habituelle d'au moins 5 points sur des cas jamais vus.

**Comment faire**

- Lis les deux scores, puis « Mettre en service » ou « Ne pas le garder ».
- « Revenir en arrière » reprend le réseau d'avant, ou la méthode habituelle.
- Coche « Mettre en service sans me demander » si tu préfères le laisser faire.

**Exemple** : « Sur 30 cas récents : le réseau a eu juste 27 fois, les mots-clés d'Atlas 22 fois ».

**Conseil** : Même en service, il reste noté. S'il fait moins bien que la méthode habituelle, Atlas le retire tout seul et te le dit.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/reflexe-service.webp" alt="Capture : Mettre un réflexe en service" width="620">

Voir aussi : [Les réflexes d'Atlas](#reflexes) · [Corriger le sujet d'une réponse](#corriger-sujet)

<a name="corriger-sujet"></a>
### Corriger le sujet d'une réponse

Sous une réponse, Atlas écrit le sujet qu'il a reconnu. C'est ce qui choisit l'IA. S'il s'est trompé, dis-le.

**Comment faire**

- Appuie sur « Corriger », à côté du sujet.
- Choisis le vrai sujet dans la liste.

**Exemple** : « Mon montage chauffe » a été pris pour de la cuisine : choisis « Électronique ».

**Conseil** : Chaque correction est une leçon pour le réflexe « Reconnaître le sujet d'une demande ».

Voir aussi : [Qui fait quoi : l'IA choisie selon ta demande](#qui-fait-quoi) · [Les réflexes d'Atlas](#reflexes) · [Donner une IA à un sujet](#ia-par-sujet)

<a name="theme-20b_creations"></a>
## Créations d'Atlas : voir, éteindre, supprimer

<a name="creations"></a>
### Voir et éteindre ce qu'Atlas a créé

Chaque chose qu'Atlas a fabriquée est une brique. Un interrupteur la met en service ou l'arrête.

**Pourquoi ?** Tu gardes la main sur ce qu'Atlas ajoute à son fonctionnement. Une brique éteinte ne sert plus du tout, et Atlas ne la refait pas dans ton dos.

**Comment faire**

- Ouvre « Créations d'Atlas » dans le menu de gauche.
- Lis la brique : son nom, ce qu'elle fait, d'où elle vient et sa date.
- Appuie sur l'interrupteur pour l'éteindre ou la rallumer.
- Pour les pages lues sur un site, « Voir les notes » permet d'en éteindre une seule.
- « Rechercher » et « Montrer » trient la liste.
- « Faire relire ses fiches » demande à ton IA un avis sur tout ce qu'Atlas a écrit.

**Exemple** : Atlas a appris un forum et ses réponses s'en ressentent ? Éteins la brique de ce forum : il répond sans elle. Les pages qu'il y lira ensuite arrivent éteintes.

**Conseil** : Tes documents, tes discussions, tes projets, tes propres notes et tes propres skills ne sont pas ici. Un changement du programme d'Atlas se gère dans « Le programme d'Atlas » : la brique t'y emmène.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/creations.webp" alt="Capture : Voir et éteindre ce qu'Atlas a créé" width="620">

Voir aussi : [Supprimer une création, ou la reprendre](#creations-corbeille) · [Faire relire les fiches de savoir et les documents](#relire-memoire) · [Comment ton IA se développe, et comment t'en rendre compte](#ia-se-developpe) · [Les réflexes d'Atlas](#reflexes) · [La mémoire personnelle](#souvenirs)

<a name="creations-corbeille"></a>
### Supprimer une création, ou la reprendre

Une brique supprimée va d'abord dans la corbeille. Rien n'est perdu tant que tu n'effaces pas.

**Pourquoi ?** Une création peut servir à une autre. Atlas te dit ce qui en dépend avant de la retirer.

**Comment faire**

- Appuie sur « Supprimer », lis ce qui en dépend, puis « Mettre dans la corbeille ».
- En bas de la page, « Reprendre » la remet comme elle était, allumée ou éteinte.
- « Effacer » ou « Vider la corbeille » la supprime pour de bon.

**Exemple** : Un agent utilise un skill que tu supprimes : Atlas le nomme avant de continuer.

**Conseil** : « Ce qu'Atlas ne refera pas » garde le nom des briques effacées. Appuie sur « Autoriser » si tu changes d'avis. Effacer une version entraînée retire aussi son IA du disque, jamais l'IA d'origine.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/creations-corbeille.webp" alt="Capture : Supprimer une création, ou la reprendre" width="620">

Voir aussi : [Voir et éteindre ce qu'Atlas a créé](#creations) · [Faire travailler Atlas sur son propre programme](#programme-atlas) · [Comment ton IA se développe, et comment t'en rendre compte](#ia-se-developpe)

<a name="theme-22_plugins"></a>
## Plugins

<a name="plugins"></a>
### Les plugins d'Atlas

Un plugin apprend à Atlas à travailler avec un logiciel ou un service : un tableur, un dessin en 3D, une maison connectée…

**Pourquoi ?** Tu demandes le résultat, et Atlas se sert du bon outil.

**Comment faire**

- Ouvre « Plugins ». Les plugins installés sont en haut, avec leur état réel. Tous les autres sont dessous, prêts à installer.
- Allume ou éteins un plugin avec sa case.
- « Droits, outils, activité » montre ce qu'il peut faire et la règle de chaque outil.
- « Chercher les mises à jour » compare avec les versions en ligne. Rien ne change sans ton clic.
- « Revenir à » reprend la version d'avant. « Retirer », dans « Droits, outils, activité », enlève le plugin, et garde tes fichiers et tes savoir-faire.

**Exemple** : Le plugin « Excel » est en veille. Tu demandes une formule dans ton classeur : il démarre, travaille, puis s'arrête.

**Conseil** : Un plugin tourne avec tes droits sur ce PC. N'installe que ceux en qui tu as confiance. Un plugin ne démarre que s'il est utile, et s'arrête après dix minutes sans travail. Tes clés sont chiffrées dans le coffre de ce PC. Si une nouvelle version demande plus de droits, l'ancienne reste en service jusqu'à ta réponse. Dans Neural Live, chaque plugin a son point, qui ne s'anime que s'il travaille vraiment.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/plugins.webp" alt="Capture : Les plugins d'Atlas" width="620">

Voir aussi : [Trouver et installer un plugin](#plugins-decouvrir) · [Ajouter un plugin à moi](#plugins-ajouter) · [Les plugins dans une discussion](#plugins-chat) · [Ajouter un connecteur](#connecteurs-ajouter)

<a name="plugins-decouvrir"></a>
### Trouver et installer un plugin

Le catalogue réunit plusieurs centaines de plugins, dans 25 domaines. Tu peux chercher en français, même si la fiche est en anglais.

**Comment faire**

- Ouvre « Plugins » : toute la liste est là, ceux qu'Atlas a essayés en premier.
- Écris ce que tu veux faire, ou choisis un domaine.
- Lis la fiche : éditeur, version, compte demandé, ce qu'il lance sur ton PC.
- « Traduire en français » utilise ton IA locale. « Voir l'original » revient au texte de départ.
- « Voir et installer », puis « Installer et allumer », le télécharge, vérifie son empreinte et l'essaie.
- « Mes domaines » fait passer devant ce qui t'intéresse.

**Exemple** : Tu écris « allume la lumière du salon » : Home Assistant arrive en premier.

**Conseil** : « Vérifié » veut dire qu'Atlas a vraiment installé ce plugin et s'en est servi pendant ses essais. « Non vérifié » veut dire que personne ne l'a essayé avec Atlas. « Inconnu » veut dire que l'éditeur ne donne pas l'information. Certains plugins ne peuvent pas être installés par Atlas : la raison est écrite. Une traduction automatique peut se tromper ; les commandes et les noms restent d'origine. Sans Internet, la liste livrée avec Atlas reste lisible.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/plugins-decouvrir.webp" alt="Capture : Trouver et installer un plugin" width="620">

Voir aussi : [Les plugins d'Atlas](#plugins) · [Ajouter un plugin à moi](#plugins-ajouter)

<a name="plugins-ajouter"></a>
### Ajouter un plugin à moi

Tu peux ajouter un plugin toi-même, au format Claude ou Codex. Atlas le trouve dès la question suivante.

**Comment faire**

- Ouvre « Plugins », puis « Ajouter un plugin à moi ».
- Choisis un fichier .zip, ou un dossier du PC ou du NAS, ou colle une adresse GitHub.
- Lis sa fiche, puis allume-le.

**Exemple** : Un dossier D:\\Plugins\\mon-plugin qui contient un skill « Mes devis ».

**Conseil** : Il arrive éteint et « non vérifié ». Un fichier piégé ou abîmé est refusé, et rien n'est gardé. Les actions automatiques d'un plugin (« hooks ») sont ignorées. L'adresse d'un catalogue GitHub ajoute toute sa liste à la fenêtre « Plugins », sans rien installer.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/plugins-ajouter.webp" alt="Capture : Ajouter un plugin à moi" width="620">

Voir aussi : [Les plugins d'Atlas](#plugins) · [Trouver et installer un plugin](#plugins-decouvrir) · [Installer ou créer un pack](#packs)

<a name="plugins-chat"></a>
### Les plugins dans une discussion

Atlas choisit lui-même le plugin utile à ta demande, et te montre lequel a servi.

**Pourquoi ?** Tu vois ce qui a vraiment été fait, et Atlas choisit mieux avec tes réponses.

**Comment faire**

- Coche « Plugins » dans « Options », sous la zone de texte.
- S'il manque un plugin, Atlas te le propose : « Voir et installer » ou « Continuer sans ». Un refus vaut pour toute la discussion.
- Sous la réponse, lis « Plugin utilisé » : son nom, sa version et ses actions réussies. Le détail de chaque action est dans la même réponse.
- « Bon choix » ou « Mauvais choix » : Atlas s'en souvient pour une demande proche.
- « Ça a marché » : Atlas garde la méthode dans une fiche de savoir-faire.

**Exemple** : « Plugin utilisé : Excel, version 2.6.6, 2 actions, 2 réussies ».

**Conseil** : Un savoir-faire n'est créé que si tu confirmes la réussite. Il ne contient ni tes clés ni le texte de ta demande. Après un changement de version, il est marqué « À revérifier ». La liste sous la réponse vient des vraies actions, pas de ce que l'IA raconte.

<img src="../Atlas_Transfert_Claude/atlas/static/manuel/plugins-chat.webp" alt="Capture : Les plugins dans une discussion" width="620">

Voir aussi : [Les plugins d'Atlas](#plugins) · [La case Plugins](#connecteurs-chat) · [Les réflexes d'Atlas](#reflexes)

<a name="lexique"></a>
## Lexique

| Mot | Ce que ça veut dire |
|---|---|
| [7z](#telecharger) | Format d'archive qui compresse plus que le ZIP. Windows 11 à jour et 7-Zip l'ouvrent. |
| [7-Zip](#logiciel-7zip) | Logiciel libre qui ouvre les archives RAR, 7z et bien d'autres. |
| [ACEE](#acee) | Partie d'Atlas qui raisonne avec des faits et des règles, sans modèle de langage. |
| [Adresse IP (IPv4)](#adresse-ip) | Numéro d'un appareil sur un réseau, par exemple 192.168.1.20. |
| [Agent](#creer-discussion) | Spécialiste décrit par un texte, avec ses skills, son IA et ses droits. Tu peux lui parler ou lui confier un travail. |
| [Ajout](#ajouter-fonction) | Fonction écrite par Atlas à ta demande, dans un petit module à part que tu installes, éteins ou supprimes. |
| [Anneau orange ou rouge](#neural-live-couleurs) | Dans Neural Live, un travail qui attend (orange) ou qui est bloqué (rouge). La raison est dans la fiche de l'élément. |
| [ANRE](#dnge-anre) | Partie d'Atlas qui invente et compare de petites architectures de réseaux. |
| [API](#cle-hebergeur) | Porte d'entrée qui permet à deux programmes de se parler. |
| [Apprentissage fédéré](#parc-reseaux) | Chaque appareil apprend sur sa part des exemples, puis on fait la moyenne des réseaux. |
| [Apprentissage partagé](#savoir-partage) | Ce que tes PC reliés s'envoient, avec ton accord sur chacun, pour savoir les mêmes choses. |
| [Archive](#formats-fichiers) | Fichier qui en contient plusieurs, souvent compressés : ZIP, RAR, 7z, TAR. |
| [Artefact](#apercu-artefact) | Page, dessin ou schéma créé par Atlas et affiché à côté du chat. |
| [Avant / après (diff)](#avant-apres) | Vue des lignes retirées, en rouge, et ajoutées, en vert, dans un fichier. |
| [Bac à sable](#docker) | Espace isolé où un programme peut tourner sans toucher au reste du PC. |
| [Benchmark](#mesurer-vitesse) | Mesure de vitesse faite dans des conditions identiques. |
| [Bits](#bits-ia) | Précision avec laquelle chaque nombre d'une IA est gardé. Plus il y en a, plus l'IA est juste et lourde. |
| [Boules de transfert](#neural-live) | Dans Neural Live, points qui circulent autour du processeur, de la carte graphique et du disque. Leur nombre et leur vitesse suivent le travail mesuré. |
| [Brique](#creations) | Une chose créée par Atlas, que tu peux éteindre, rallumer ou supprimer : un réseau, un skill, des notes. |
| [Broche](#pcb-corriger) | Point de connexion d'un composant. R1.2 est la broche 2 du composant R1. |
| [Cache KV](#parc-ia) | Mémoire de la conversation en cours. Une IA répartie en garde un morceau sur chaque appareil. |
| [Certificat](#inscrire-machine) | Carte d'identité numérique d'une machine ou d'un site. |
| [Checkpoint](#poids-prepares) | Fichiers complets d'un modèle, utilisés pour l'entraîner ou le répartir. |
| [Chemin de la réponse](#neural-live-couleurs) | Les skills et les fiches vraiment donnés à l'IA pour ta dernière question, dans l'ordre, montrés dans Neural Live. |
| [Clé API](#cle-hebergeur) | Code secret qui relie une demande à ton compte chez un hébergeur. |
| [Client JSON (Google)](#relier-google) | Petit fichier qui identifie ta propre application chez Google. |
| [Conscience d'Atlas](#conscience) | Ce qu'Atlas lit de son propre travail : ce qu'il fait, ce qu'il a fait, ce qui le bloque. C'est un relevé, pas une pensée. |
| [Croisement](#familles-reseaux) | Nouvelle architecture faite avec des morceaux de deux autres. |
| [Cœur d'Atlas](#neural-live) | Au centre de Neural Live, en doré : l'IA d'Atlas et les neurones qu'il a créés lui-même. |
| [Commande](#coder-dossier) | Ordre donné à un programme du PC, par exemple pour lancer des tests. Atlas te la montre avant. |
| [Compiler](#pcb-programme) | Traduire un programme en instructions que la puce comprend. Une faute arrête la traduction. |
| [Condensateur](#savoir-technique) | Composant qui stocke de l'électricité. Il peut rester chargé longtemps après avoir débranché l'appareil. |
| [Connecteur (MCP)](#connecteurs-ajouter) | Petit programme qui donne un outil à l'IA, comme lire un fichier. |
| [Console (fenêtre noire)](#fenetre-noire) | Fenêtre qui n'affiche que du texte. Celle d'Atlas montre son activité en direct. |
| [Console série](#pcb-programme) | Ce que la carte écrit avec Serial.print. On la lit sur l'ordinateur pour savoir ce que fait le programme. |
| [Contexte](#contexte) | Quantité de texte que le modèle garde sous les yeux pendant une réponse. Une réponse peut le dépasser : Atlas la fait écrire en plusieurs morceaux. |
| [Contraste](#page-controle) | Écart de clarté entre un texte et son fond. Trop faible, le texte se lit mal. |
| [Copie de travail](#programme-atlas) | Copie du programme d'Atlas dans tes Documents. Il s'y modifie sans toucher à l'Atlas que tu utilises. |
| [Couche](#modele-reparti) | Étage d'un modèle. Un gros modèle en a plusieurs dizaines, que l'on peut répartir entre des PC. |
| [Couche](#retirer-couches) | Étage de calcul d'un modèle. Le texte les traverse l'une après l'autre. |
| [Couche par couche](#entrainer-morceaux) | Façon d'entraîner une IA plus grande que la mémoire : Atlas la lit par morceaux depuis le disque. |
| [CPU (processeur)](#carte-graphique) | Le cerveau général du PC. Il peut faire tourner une IA, plus lentement qu'une carte graphique. |
| [CUDA](#carte-graphique) | Outil de NVIDIA pour faire calculer ses cartes graphiques. |
| [CSS](#page-web) | Langage qui décrit l'apparence d'une page web : couleurs, polices, disposition. Atlas l'ajoute pour toi. |
| [Décodage spéculatif](#parc-ia) | L'IA devine plusieurs mots d'avance, puis les vérifie d'un coup : le texte est le même, plus vite. |
| [Dense](#modele-atlas) | Modèle qui utilise tous ses paramètres à chaque mot. Le contraire de MoE. |
| [DNGE](#dnge-anre) | Partie d'Atlas qui fait grandir de petits réseaux neuronaux. |
| [Docker](#docker) | Programme qui crée des bacs à sable pour tester du code. |
| [Embeddings](#index-skills) | Façon de transformer un texte en nombres pour comparer les sens. |
| [Empreinte (carte électronique)](#pcb-bibliotheque) | Le dessin des pastilles de cuivre où l'on soude un composant. Elle dépend du boîtier : achète la même version que celle de la carte. |
| [Empreinte (SHA-256)](#inscrire-machine) | Longue suite de caractères qui identifie un fichier ou une machine. Si elle change, il faut vérifier pourquoi. |
| [Entraînement](#entrainer-memoire) | Modification du modèle à partir d'exemples, pour qu'il retienne quelque chose. |
| [EPUB](#formats-fichiers) | Format de livre numérique, lisible sur liseuse et téléphone. |
| [Examen scellé](#ia-se-developpe) | Questions jamais utilisées pour apprendre. Elles servent seulement à noter un réseau. |
| [Extrême](#extreme) | Bouton de « Configuration » : l'apprentissage web et la lecture des sites travaillent en permanence, même quand tu te sers du PC. |
| [Famille d'architectures](#familles-reseaux) | Groupe de petits réseaux construits presque pareil. |
| [Fiche d'erreur](#corriger-atlas) | Une question, ta correction et rien d'autre. Atlas la relit quand la même question revient. |
| [Fiche à vérifier](#fiches-ia) | Fiche venue d'une autre IA ou d'un fichier, que tu n'as pas encore validée. Atlas le signale à ton IA. |
| [Fiche de savoir-faire](#mes-fiches) | Explique comment faire une chose. Tu peux en écrire, et Atlas en tire des sites qu'il lit. |
| [Fiche technique (datasheet)](#savoir-technique) | Document du fabricant qui donne les valeurs et les limites d'un composant. |
| [Fichier .env](#jeton-github) | Fichier texte qui garde tes clés et des réglages, sur ton PC. |
| [Fusion (mélange de modèles)](#melanger-ia) | Calcul d'une IA à partir des neurones de deux IA de la même famille. |
| [Gerber](#pcb-gerber) | Fichiers que lit un fabricant pour produire un circuit imprimé : une couche par fichier. |
| [GGUF](#fichiers-origine) | Format de fichier compact pour les modèles qui tournent sur un PC ou un téléphone. |
| [Gio](#cluster-ressources) | Unité de mémoire proche du Go : 1 Gio vaut environ 1,07 Go. |
| [GPU (carte graphique)](#carte-graphique) | Puce spécialisée qui calcule très vite. Elle accélère beaucoup l'IA. |
| [Guardian](#limites-guardian) | Gardien d'Atlas : il limite la chaleur, la mémoire et le processeur des moteurs évolutifs. |
| [Hébergeur](#cle-hebergeur) | Organisation qui prête ses ordinateurs pour faire tourner une IA en ligne. |
| [Hugging Face](#chercher-ia) | Site où les éditeurs publient leurs IA. Atlas y cherche et y télécharge des modèles gratuits. |
| [Index de la mémoire](#index-memoire) | De quoi parle chaque texte de ta mémoire, noté une fois pour le retrouver par les mots et par le sens. Il va dans la sauvegarde portable. |
| [Index des skills](#index-skills) | Le sens de chaque fiche, calculé une fois pour choisir plus vite et mieux. |
| [Inférence](#mesurer-vitesse) | Le moment où un modèle calcule sa réponse. |
| [Journaux](#journaux) | Les notes qu'Atlas garde sur ses erreurs, ce qu'il apprend, ses travaux et ses réponses. |
| [Jeton GitHub](#jeton-github) | Code qui donne accès à un dépôt GitHub privé. Atlas n'en a plus besoin pour ses mises à jour. |
| [KiCad](#installer-kicad) | Logiciel libre et gratuit pour dessiner des schémas et des cartes électroniques. |
| [Kiwix](#savoir-bibliotheques) | Projet libre qui prépare des copies de grands sites, lisibles sans Internet. |
| [LCSC (code)](#pcb-catalogue) | Numéro d'une pièce chez le vendeur de composants de JLCPCB, écrit C suivi de chiffres. Il désigne une pièce exacte, avec son boîtier. |
| [Leçon](#lecons) | Question et réponse gardées pour aider ton IA plus tard. |
| [llama.cpp](#second-moteur) | Programme libre qui fait tourner une IA à partir d'un fichier GGUF. C'est le second moteur d'Atlas. |
| [LLM (modèle de langage)](#modele-chat) | Programme entraîné à écrire du texte. C'est ce qu'on appelle souvent « une IA ». |
| [Liaison (entre réseaux)](#ia-se-developpe) | Un petit réseau reçoit une copie de ce qu'un autre a appris, et l'adapte à son travail. Un trait entre les deux dans Neural Live. |
| [LoRA](#entrainer-memoire) | Méthode d'entraînement légère : on ajoute un petit complément au modèle au lieu de tout refaire. |
| [Mini-datacenter](#mini-datacenter) | Tes propres appareils réunis pour calculer ensemble. |
| [Miniature](#joindre-fichier) | Petite image qui montre le contenu d'un fichier sans l'ouvrir. |
| [Mode agent](#confier-travail) | Façon de travailler où Atlas agit seul, étape par étape, vers un but. |
| [Modèle](#catalogue) | Le fichier qui contient ce que l'IA a appris. |
| [MoE (mélange d'experts)](#modele-atlas) | Modèle divisé en experts, dont une partie seulement travaille à chaque mot. |
| [Mosfet](#savoir-technique) | Transistor qui commute de forts courants, très courant dans les alimentations et les cartes mères. |
| [Multimètre](#savoir-technique) | Appareil qui mesure les tensions, les courants et les résistances. |
| [NAS](#bibliotheque-externe) | Boîtier avec des disques, relié au réseau de la maison, pour ranger des fichiers. |
| [Neurone](#ia-se-developpe) | Petite unité de calcul d'un réseau. Un réseau qui en gagne peut apprendre des choses plus difficiles. |
| [Non censuré (abliterated)](#non-censure) | Se dit d'un modèle dont on a retiré les refus. Il répond à presque tout, sans être plus fiable. |
| [Neural Live](#neural-live) | Vue 3D d'Atlas où chaque point est un élément réel et mesuré. Les neurones nés depuis moins de 24 heures y clignotent. |
| [Noyau](#noyau) | Liste de ton PC et de ses appareils, avec leur charge et l'agent qui travaille. |
| [NPU](#mini-datacenter) | Puce spécialisée dans les réseaux de neurones, présente dans des téléphones et des PC récents. Atlas la signale sans l'utiliser encore. |
| [Nœud](#inscrire-machine) | Machine qui participe au travail d'un groupe. |
| [OAuth](#relier-google) | Connexion où tu acceptes sur la page du service, sans donner ton mot de passe à Atlas. |
| [OCR](#logiciel-ocr) | Lecture du texte écrit dans une image ou un document scanné. |
| [Ollama](#moteur-ollama) | Programme qui fait tourner les modèles sur ton PC. |
| [Plugin](#plugins) | Ajout qui apprend à Atlas à travailler avec un logiciel ou un service. |
| [Pack](#packs) | Fichier qui réunit des skills, des agents et des connecteurs. |
| [Paramètres](#catalogue) | Nombres réglés pendant l'entraînement d'un modèle. « 4B » veut dire 4 milliards. |
| [Pare-feu](#ports-reseau) | Protection qui bloque les connexions non prévues. |
| [PC désactivé](#reseau-calcul) | Un PC relié, mis en pause : il garde sa place dans la liste sans travailler. |
| [PCB (circuit imprimé)](#atelier-pcb) | Plaque qui porte les composants électroniques et les relie par des pistes de cuivre. |
| [Piste](#pcb-gerber) | Trait de cuivre qui remplace un fil sur une carte. Plus le courant est fort, plus elle doit être large. |
| [Poids](#poids-prepares) | Autre nom des paramètres d'un modèle. |
| [Port](#ports-reseau) | Numéro de porte d'un programme sur un PC. L'adresse IP est la rue, le port est la porte. |
| [Prêt éphémère](#parc-autres-pc) | Prêt de la puissance d'un PC qui s'arrête tout seul, après quelques heures ou à la fermeture d'Atlas. |
| [Profil de puissance](#configuration) | Réglage tout prêt du processeur, de la carte graphique et de la mémoire : Silencieux, Équilibré ou Puissant. |
| [Prompt](#poser-question) | Le texte de ta demande à l'IA. |
| [PyTorch](#poids-prepares) | Outil de calcul utilisé pour entraîner des modèles. |
| [Quantification](#alleger-ia) | Compression d'un modèle pour qu'il prenne moins de mémoire, avec une petite perte de précision. |
| [Quota](#quotas) | Quantité permise sur une période, par exemple 100 demandes par jour. |
| [RAM (mémoire vive)](#materiel-detecte) | Mémoire de travail du PC, vidée à l'arrêt. |
| [Réflexe](#reflexes) | Petit réseau de neurones créé par Atlas avec tes corrections. |
| [Régression](#adopter-variante) | Une nouvelle version moins bonne que l'ancienne. |
| [Relecture des fiches](#relire-memoire) | Ton IA locale lit les skills, les agents ou la mémoire et donne un avis sur chaque texte. Tu décides ensuite. |
| [Relève](#parc-releve) | Un PC relié continue le travail d'un PC qui s'est éteint, puis le lui rend. |
| [Rig](#rig-reseau) | PC équipé de plusieurs cartes graphiques. |
| [Robots.txt](#apprendre-site-suivi) | Fichier où un site dit quelles pages un programme a le droit de lire. Atlas le respecte. |
| [ROCm](#moteur-amd) | Outil d'AMD pour faire calculer certaines de ses cartes. |
| [Route d'Atlas](#routes) | Chemin plus court qu'Atlas s'est créé, gardé seulement s'il fait gagner du temps. |
| [Routeur Atlas](#routeur) | Choisit une IA en ligne à ta place et en change en cas de panne. À ne pas confondre avec ta box Internet. |
| [Schéma électronique](#atelier-pcb) | Dessin qui montre les composants et ce qui les relie, sans leur place réelle. |
| [Simulation](#pcb-simulation) | Calcul de ce que ferait un circuit, sans le fabriquer. |
| [Sortie à 1 ou à 0](#pcb-simulation) | Une broche de carte programmable à 1 donne sa tension, 5 V ou 3,3 V. À 0, elle donne 0 V. |
| [Skill (compétence)](#skills-activer) | Fiche de méthode que l'IA suit pour mieux réussir une tâche. |
| [Synthèse vocale (TTS)](#belles-voix) | Programme qui transforme un texte écrit en voix. Kokoro et Qwen3-TTS en sont deux. |
| [Tableau de notes](#tableau-notes) | Les mêmes 40 questions posées à Atlas et à d'autres IA, à chaque version, pour les comparer. |
| [Tâche programmée](#taches-programmees) | Travail ou rappel qui part tout seul à l'heure choisie. |
| [Tailscale](#logiciel-tailscale) | Application gratuite qui relie tes appareils par un lien chiffré, sans ouvrir ta box. |
| [Termux](#android) | Application Android qui permet de lancer des programmes comme Atlas. |
| [Termux](#parc-ajouter) | Application Android qui ouvre un terminal. Elle fait tourner le client du mini-datacenter. |
| [Tolérance](#pcb-realiste) | Écart permis entre la valeur écrite sur une pièce et sa vraie valeur : 5 % pour une résistance courante. |
| [Thème de skills](#neural-live) | Dans Neural Live, un point qui réunit les skills et agents d'un même sujet, avec leur nombre. |
| [Thread](#cluster-ressources) | File de travail du processeur. Plus il y en a, plus il fait de choses en même temps. |
| [Token](#contexte) | Petit morceau de texte. 1 000 tokens font environ 700 mots. |
| [Validation](#entrainement-limites) | Exemples mis de côté pour vérifier qu'un entraînement a vraiment servi. |
| [Variante d'un skill](#variantes-skill) | Un essai d'amélioration gardé, avec sa note. |
| [VPN](#ports-reseau) | Tunnel privé entre des machines éloignées. |
| [VRAM](#economie-vram) | Mémoire de la carte graphique. C'est elle qui limite souvent la taille du modèle. |
| [Vulkan](#moteur-amd) | Façon de faire calculer une carte graphique, compatible avec toutes les Radeon récentes. |
| [ZIM](#savoir-bibliotheques) | Format des bibliothèques de Kiwix : un site entier dans un seul fichier. |
