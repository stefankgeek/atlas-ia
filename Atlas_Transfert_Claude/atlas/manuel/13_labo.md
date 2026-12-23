# Labo sécurité
ouvre: lab-open
fenetre: lab-dialog

## labo-appareils | Contrôler un appareil ou un site
reglages: lab-kind lab-address lab-name lab-mine
saisie: lab-address=192.168.1.20 ; lab-name=Mon NAS
questions: contrôler mon réseau ; quels ports sont ouverts ; vérifier la sécurité de mon site ; ajouter un appareil au labo
mots: port sécurité nas box site certificat scan
voir: adresse-ip labo-rapports ports-reseau
Le Labo vérifie quelles portes (ports) sont ouvertes sur tes appareils, et si ton site est bien réglé.
Pourquoi: Un service oublié et visible sur le réseau est une entrée possible pour un pirate.
Comment: Ouvre « Labo sécurité ». | Choisis « Un appareil de mon réseau » ou « Mon site Internet ». | Écris l'adresse et un nom. | Coche « C'est à moi », puis « Ajouter ». | Lance le contrôle.
Exemple: 192.168.1.20 pour un NAS, monsite.fr pour un site.
Conseil: Pour un site, Atlas demande d'y déposer un petit fichier : c'est la preuve qu'il est à toi. Contrôler le système d'un autre sans accord est interdit.

## labo-code | Chercher des failles dans mon code
reglages: lab-folder
saisie: lab-folder=C:\Projets\MonJeu
questions: analyser mon code ; trouver des failles ; sécurité de mon projet
mots: faille code injection secret dossier analyser
voir: labo-rapports studio-corriger
Atlas lit les fichiers d'un dossier et cherche des erreurs de sécurité connues. Il ne modifie rien.
Comment: Écris le chemin du dossier. | Appuie sur « Analyser ». | Lis le rapport.
Exemple: C:\Projets\MonJeu
Conseil: Une alerte peut être fausse, et une faille peut échapper à Atlas.

## labo-fichier | Comprendre un fichier inconnu
reglages: lab-file
questions: ce fichier est-il dangereux ; analyser un exe ; analyser un apk ; rétro-ingénierie
mots: fichier exe apk virus analyser rétro-ingénierie
voir: labo-rapports docker
Atlas décrit un programme sans jamais le lancer : type, bibliothèques, autorisations et textes.
Comment: Choisis le fichier. | Appuie sur « Analyser ». | Lis le rapport.
Exemple: Un .apk qui demande l'accès aux SMS mérite ta méfiance.
Conseil: Ce n'est pas un antivirus. Aucune alerte ne prouve pas que le fichier est sain.

## labo-rapports | Lire un rapport
montre: #lab-reports
questions: que veut dire rouge orange vert ; expliquer un rapport
mots: rapport rouge orange vert risque expliquer
voir: labo-appareils labo-code
Chaque contrôle donne un rapport gardé sur ton PC.
Comment: Rouge : à corriger vite. | Orange : à améliorer. | Vert : pour information. | « Expliquer » demande le détail à ton IA locale.
Exemple: « Telnet ouvert » en rouge : désactive-le dans les réglages de l'appareil.

## labo-defis | Les défis
montre: #lab-challenges
questions: apprendre la sécurité ; s'entraîner au pentest ; faire un défi
mots: défi pentest entraînement jeu score
voir: labo-appareils lecons
Dix défis simulés pour apprendre les failles et surtout comment s'en protéger.
Comment: Choisis un défi et réponds. | Lis l'explication et la protection. | « Faire passer les défis à mon IA » transforme ses erreurs en leçons.
Exemple: Tout est simulé dans Atlas : tu ne risques rien.
