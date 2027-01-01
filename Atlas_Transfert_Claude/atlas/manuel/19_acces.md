# Accès d'Atlas : tout le PC, Google, navigateur, logiciels
ouvre: access-open
fenetre: access-dialog

## acces-atlas | Ce qu'Atlas peut utiliser en dehors de lui
montre: [data-group=assistant]
questions: quels accès a atlas ; donner accès à mes comptes ; couper tous les accès ; atlas peut-il changer ses permissions
mots: accès permission compte ouvrir fermer sécurité
voir: acces-total relier-google navigateur-atlas logiciels-pc droits-travail
« Accès d'Atlas » réunit tes disques, le réseau, Google, le navigateur et les logiciels de ton PC. Tout est fermé au départ.
Pourquoi: Tu vois au même endroit ce qui est ouvert, et tu le fermes d'un clic. Atlas ne peut rien ouvrir lui-même.
Comment: Ouvre « Assistant », puis « Accès d'Atlas ». | Ouvre seulement ce qui te sert. | Pour chaque travail, coche ensuite le droit correspondant.
Exemple: Un site autorisé ici ne sert que si « Utiliser le navigateur d'Atlas » est coché pour le travail.

## acces-total | Donner à Atlas l'accès total au PC
reglages: acces-total acces-path
montre: #acces-panel
questions: accès total au pc ; donner un disque entier à atlas ; ouvrir tout le pc ; lui donner accès au nas ; dossier partagé du réseau ; ce dossier est trop large
mots: accès total disque complet pc répertoire réseau nas partage lieu ouvrir
voir: protections-pc apprendre-pc ranger-dossier confier-travail
« Accès total » ouvre tous les disques de ton PC d'un coup. Tu peux aussi n'ouvrir qu'un disque, un dossier ou un partage du réseau.
Pourquoi: Sans cela, Atlas ne travaille que dans un dossier précis et refuse un disque entier.
Comment: Ouvre « Assistant », puis « Accès d'Atlas ». | Coche « Accès total », ou écris un lieu puis « Ouvrir ce lieu ». | Pour un NAS ou un autre PC, écris son partage, par exemple \\\\NAS\\Documents. | « Tout fermer » coupe tout de suite, même pendant un travail.
Exemple: Ouvre D:, puis confie le travail « Mets toutes mes factures de 2024 dans un dossier Factures/2024 » avec le dossier D:\.
Conseil: Ouvrir un lieu ne lance rien. Un travail porte sur un seul lieu à la fois. Pour un partage protégé, ouvre-le une première fois dans l'Explorateur de Windows : Atlas ne garde pas ce mot de passe.

## protections-pc | Les protections, et comment les couper
montre: #acces-protections
questions: couper une protection ; désactiver les garde-fous ; atlas peut-il casser windows ; atlas lit-il mes mots de passe ; internet coupé pendant un travail
mots: protection garde-fou sécurité interrupteur couper désactiver mot de passe windows
voir: acces-total confier-travail droits-travail
Cinq protections restent actives quand Atlas travaille sur un disque ou un grand dossier. Chacune a son interrupteur.
Pourquoi: Une IA peut se tromper ou lire un texte piégé. C'est Atlas qui bloque, pas l'IA.
Comment: Pour un seul travail : dans « Confier un travail », ouvre « Protections coupées pour ce travail seulement ». Au travail suivant, elle est de nouveau active. | Pour toujours : décoche-la dans « Accès d'Atlas ». | Pour qu'un travail sur tout le PC aille sur Internet, coupe « Internet, Google et connecteurs ».
Exemple: « Remplis cette page web avec les chiffres de mes factures » : coupe Internet pour ce travail seulement.
Conseil: Ne coupe jamais les deux premières sans raison : une erreur dans Windows ou un mot de passe recopié se répare mal. Les fichiers d'Atlas lui-même restent toujours protégés. Atlas reconnaît les secrets au nom et à la forme : ce n'est pas infaillible.

## apprendre-pc | Laisser Atlas apprendre tes disques
reglages: apprendre-fiches apprendre-code apprendre-images apprendre-pcs apprendre-max
montre: #apprendre-panel
questions: apprendre tout mon disque ; créer des fiches tout seul ; atlas lit tous mes documents ; mettre mon pc dans la mémoire ; mes autres pc aident à écrire les fiches
mots: apprendre disque documents fiches mémoire index lire seul fond
voir: tout-reprendre acces-total ranger-dossier protections-pc
Atlas lit tes documents en entier et en fond, les garde dans sa mémoire et écrit une fiche courte pour chacun.
Pourquoi: Tu poses ensuite tes questions dans le chat, sans chercher le bon fichier.
Comment: Ouvre un lieu et laisse « Apprendre » coché. | Appuie sur « Commencer ». Tu peux mettre en pause, continuer à discuter ou fermer Atlas : il reprend au même endroit. | « Fichiers laissés de côté » donne la raison pour chacun. | « Oublier » retire de la mémoire ce qui vient d'un lieu. | « Mes PC reliés aident » partage l'écriture des fiches avec tes PC du Mini-datacenter.
Exemple: « Quand se termine la garantie de ma chaudière ? », une fois tes documents appris.
Conseil: Un disque entier demande des heures, parfois des jours. Atlas s'arrête à 5 000 documents : tu peux changer ce nombre. « Mes PC reliés aident » est décoché au départ : tes documents passent alors par ces PC, par la liaison chiffrée, jamais par un téléphone ni un service en ligne. Une fiche est écrite par ton IA et peut contenir une erreur : le document fait foi. Avec « Créer l'index », ces textes se retrouvent aussi par leur sens.

## ranger-dossier | Ranger un dossier
reglages: ranger-folder ranger-deep
saisie: ranger-folder=D:\Téléchargements
montre: #ranger-panel
questions: trier mes téléchargements ; ranger un dossier en vrac ; trouver les fichiers en double ; annuler un rangement
mots: ranger trier classer vrac téléchargements doublon dossier annuler
voir: acces-total apprendre-pc journal-actions
Atlas propose un sous-dossier pour chaque fichier en vrac. Rien ne bouge avant ton accord.
Comment: Choisis un dossier, puis « Proposer un rangement ». | Ouvre chaque groupe et décoche ce qui ne va pas. | Appuie sur « Ranger ». | « Annuler ce rangement » remet chaque fichier à sa place.
Exemple: Tes téléchargements deviennent « Factures/2024 », « Photos » et « Installateurs ».
Conseil: Les fichiers identiques vont dans « Doublons à vérifier » : à toi de les supprimer. Un dossier de projet ou de logiciel n'est jamais défait. Mille fichiers au plus à la fois.

## journal-actions | Journal des actions
reglages: journal-query
montre: #journal-panel
questions: voir tout ce qu'atlas a fait ; journal des actions ; quels fichiers atlas a déplacés ; annuler une action d'atlas
mots: journal historique actions fichiers déplacé annuler trace
voir: journaux ranger-dossier suivre-travail protections-pc
Une liste de ce qu'Atlas a lu, écrit, déplacé ou voulu faire, la plus récente en haut.
Comment: Dans « Accès d'Atlas », ouvre « Journal des actions ». | Écris un nom de fichier pour le retrouver. | « Annuler » remet les fichiers de ce travail ou de ce rangement comme avant.
Exemple: Cherche « facture » pour voir où chaque facture est allée.
Conseil: Le journal garde les 5 000 dernières actions, pendant la durée choisie dans « Journaux », sans le contenu des fichiers. Un rond veut dire « à blanc » : rien n'a changé.

## relier-google | Relier Gmail, Agenda et Drive
reglages: google-file
montre: #google-connect
questions: relier gmail ; connecter google agenda ; lire mes mails ; accéder à google drive ; fichier json de google ; créer une clé google
mots: google gmail mail agenda calendrier drive compte connexion json
voir: ecrire-google acces-atlas
Atlas peut lire tes mails, ton agenda et tes fichiers Drive quand tu le demandes.
Pourquoi: Google demande une clé à toi pour cela. Elle est gratuite et se crée une seule fois, en dix minutes environ. Atlas la garde chiffrée sur ce PC, et ton mot de passe ne passe jamais par lui.
Comment: Suis les étapes affichées : projet, services, mode « Personnel », client « Application de bureau ». | Donne à Atlas le fichier JSON téléchargé. | Choisis les services, puis « Se connecter à Google ». | La page de Google s'ouvre : accepte. Google peut prévenir que l'application n'est pas vérifiée, car c'est la tienne.
Exemple: Dans le chat : « Quels mails non lus ai-je reçus aujourd'hui ? ».
Conseil: Atlas n'apprend rien de tes mails. « Se déconnecter » efface la clé et la fait annuler par Google.

## ecrire-google | Laisser Atlas écrire un mail ou un rendez-vous
reglages: google-write
questions: atlas peut-il envoyer un mail ; ajouter un rendez-vous ; écrire un brouillon ; créer un fichier dans drive
mots: envoyer mail brouillon rendez-vous agenda écrire google
voir: relier-google droits-travail
Coché, Atlas peut préparer un brouillon, envoyer un mail, ajouter un rendez-vous ou créer un fichier Drive.
Comment: Coche la case, puis reconnecte-toi à Google. | Avant chaque action, Atlas te montre le texte et le destinataire. | Relis, puis autorise ou refuse.
Exemple: « Réponds à Paul que je viens samedi » : tu vois le message avant qu'il parte.
Conseil: Cet accord n'est jamais gardé : il est demandé à chaque fois.

## navigateur-atlas | Le navigateur d'Atlas
reglages: site-name
saisie: site-name=sncf-connect.com
montre: #site-form
questions: atlas peut-il aller sur un site ; autoriser un site ; remplir un formulaire ; le navigateur d'atlas
mots: navigateur site page cliquer formulaire edge chrome web autoriser
voir: acces-atlas droits-travail explorateur-sites
Atlas ouvre une page dans une fenêtre à part, la lit, remplit un champ ou clique, seulement sur les sites de ta liste.
Pourquoi: Certaines informations ne se trouvent qu'en cliquant dans un site.
Comment: Appuie sur « Installer » la première fois (environ 40 Mo ; il se sert d'Edge ou de Chrome, déjà présents). | Écris un site, puis « Autoriser ce site ». | Dans « Confier un travail », coche « Utiliser le navigateur d'Atlas ».
Exemple: « Trouve l'horaire du premier train de samedi pour Lyon », avec sncf-connect.com autorisé.
Conseil: Il ne connaît ni tes comptes ni tes mots de passe. S'il faut te connecter, il te laisse la main dans sa fenêtre. Il demande avant d'acheter, d'envoyer ou de publier.

## logiciels-pc | Laisser Atlas utiliser tes logiciels
reglages: pc-on pc-app pc-all
montre: #pc-form
questions: atlas peut-il utiliser mes logiciels ; contrôler mon pc ; cliquer à ma place ; autoriser un logiciel ; autoriser tous mes logiciels
mots: contrôle pc logiciel souris clavier cliquer fenêtre bloc-notes application tous
voir: voir-ecran jeux-video travail-distance droits-travail tout-arreter
Atlas lit le texte et les boutons d'une fenêtre, puis clique et écrit, seulement dans les logiciels que tu permets.
Comment: Appuie sur « Installer » la première fois. | Coche « Permettre à Atlas d'utiliser mes logiciels ». | Choisis un logiciel, puis « Autoriser ce logiciel », ou coche « Tous mes logiciels d'un coup ». | Dans « Confier un travail », coche « Utiliser mes logiciels ».
Exemple: « Écris la liste des courses dans le Bloc-notes ».
Conseil: Tiens la touche Échap une demi-seconde et tout s'arrête. Il demande avant de payer, d'envoyer, de publier ou de supprimer. Les réglages de Windows, les terminaux, les navigateurs et les coffres de mots de passe sont interdits d'office. L'Explorateur et les éditeurs de code s'ajoutent un par un. Windows seulement.

## voir-ecran | Laisser Atlas voir l'écran
reglages: pc-eyes
montre: #pc-control
questions: atlas peut-il voir mon écran ; ce logiciel ne peut pas être lu ; utiliser la souris ; atlas clique au mauvais endroit ; quelle ia regarde l'écran
mots: écran image capture voir souris glisser vision clic
voir: logiciels-pc jeux-video catalogue
Certains logiciels dessinent eux-mêmes leurs boutons. Atlas regarde alors l'image de la fenêtre et se sert de la souris.
Comment: Installe une IA qui voit les images, dans le « Catalogue IA ». | Dans « Accès d'Atlas », coche « Voir l'écran et se servir de la souris ». Le nom de l'IA qui regarde s'affiche dessous. | Confie le travail comme d'habitude : Atlas ne regarde l'image que si la lecture directe ne suffit pas.
Exemple: « Dans mon logiciel de dessin, ouvre le menu Calques et crée un calque ».
Conseil: C'est plus lent et moins sûr que la lecture directe : une petite IA vise parfois mal. Atlas agrandit l'endroit et le contrôle avant chaque clic, et renonce s'il a un doute. Il ne voit que la fenêtre permise ; ce qui passe devant est noirci. L'image n'est pas gardée et ne quitte pas ce PC.

## jeux-video | Laisser Atlas jouer à un jeu vidéo
montre: #pc-list
questions: atlas peut-il jouer à un jeu ; jouer à ma place ; jeu en ligne ; risque de bannissement ; tenir une touche
mots: jeu vidéo jouer manette touche en ligne triche bannir robot
voir: voir-ecran logiciels-pc tout-arreter
Dans un logiciel marqué « Jeu », Atlas tient des touches, tourne la vue et joue image par image.
Comment: Autorise le jeu dans la liste, puis coche « Jeu » à côté de son nom. | Coche aussi « Voir l'écran ». | Confie un travail, par exemple « Dans ce jeu, avance jusqu'à la maison ». | Mets le jeu en mode fenêtré si l'image est noire.
Exemple: « Joue cinq minutes et ramasse du bois ».
Conseil: Beaucoup de jeux en ligne interdisent les robots et peuvent bannir ton compte, même sans tricher : lis leurs règles avant. Atlas ne se cache pas et ne contourne aucune protection contre la triche. Il regarde une image toutes les quelques secondes : il convient aux jeux lents, pas aux jeux de réflexes. Il s'arrête devant un achat.
