# Savoir en électronique
ouvre: savoir-open
fenetre: savoir-dialog

## savoir-technique | Trouver une panne avec le Savoir technique
montre: #savoir-results
reglages: savoir-text savoir-chat
saisie: savoir-text=PS4 lumière bleue
questions: réparer une console ; trouver une panne électronique ; calculer une résistance ; quelle largeur de piste ; règles pour concevoir un circuit ; ma ps5 ne s'allume plus ; tester un composant au multimètre ; remplacer un composant par un équivalent ; fiches de dépannage ; diagnostiquer une carte électronique
mots: panne dépannage réparer réparation console ps4 ps5 xbox switch nes carte mère composant multimètre mesure équivalent condensateur mosfet fiche savoir technique électronique
voir: diagnostic-console savoir-bibliotheques savoir-sites atelier-pcb
« Savoir technique » contient des fiches de panne, de mesure, de remplacement et de conception de circuits, avec leurs sources. Atlas les consulte aussi dans le chat, seulement quand ta question parle d'une panne ou d'électronique.
Pourquoi: Une petite IA se trompe vite sur une valeur. Avec la bonne fiche sous les yeux, elle suit la bonne méthode et te donne les liens pour vérifier.
Comment: Pose ta question dans le chat, avec l'appareil et la panne. | Nomme l'appareil : « mon iPhone ne charge plus » trouve la bonne fiche. | Lis d'abord l'encadré rouge « Danger », s'il y en a un. | Sous la réponse, regarde « Savoir technique consulté » : les fiches et leurs liens. | Pour chercher toi-même, ouvre « Assistant », puis « Savoir technique », et écris l'appareil et la panne. | « En parler à Atlas » prépare une question sur la fiche.
Exemple: « Quelle résistance pour une LED bleue en 5 V ? » donne la formule et les valeurs. « Ma PS4 clignote en bleu puis s'éteint » ouvre la fiche de la lumière bleue, avec les causes à vérifier dans l'ordre.
Conseil: Lis toujours l'encadré rouge avant d'ouvrir un appareil. Le 220 V et un condensateur chargé peuvent tuer, même prise débranchée. Dans le doute, confie l'appareil à un professionnel. Décoche « Consulter ce savoir dans les discussions » si tu préfères une réponse sans fiches.

## diagnostic-console | Dépanner une console pas à pas
montre: #savoir-guided
reglages: savoir-device
questions: dépanner ma console ; diagnostic pas à pas ; ma ps5 ne démarre plus que faire ; ma switch ne charge pas ; mon stick dérive ; quelle pièce changer sur ma console ; interpréter une mesure au multimètre
mots: diagnostic console dépannage étape question mesure multimètre ps5 ps4 ps3 ps2 xbox switch 3ds manette stick steam deck gameboy nes panne pièce
voir: savoir-technique savoir-bibliotheques
Atlas pose une question à la fois et s'arrête sur la pièce à contrôler. Il connaît les PlayStation 2 à 5, les Xbox 360, One et Series, la Switch, la 3DS, la Steam Deck, les manettes et les consoles à cartouches ou à disques.
Pourquoi: On commence par ce qui ne coûte rien, comme le câble ou la prise, avant de démonter ou d'acheter une pièce.
Comment: Ouvre « Savoir technique » et descends à « Diagnostic pas à pas ». | Choisis ton appareil. | Réponds, ou écris ta mesure et appuie sur « Valider » : Atlas choisit la suite. | « Revenir » change ta dernière réponse. | « En parler à Atlas » prépare un message avec tout ce que tu as vérifié.
Exemple: Switch qui ne charge pas : tu écris 5 V au testeur USB-C, et Atlas désigne le port ou la puce M92T36.
Conseil: Aucune IA ne sert ici : tout vient des fiches, avec leurs sources. C'est une piste sérieuse, pas une certitude. Tes réponses restent sur ce PC : tu peux reprendre le lendemain. Un trait orange veut dire « soudure fine, atelier conseillé ». Un trait rouge veut dire « arrête-toi là ». Dans le chat, le bouton « Diagnostic pas à pas » apparaît sous la réponse quand la panne a son diagnostic.

## savoir-bibliotheques | Télécharger une bibliothèque de réparation
montre: #savoir-libraries
questions: télécharger ifixit ; bibliothèque hors ligne ; lire ifixit sans internet ; ajouter des connaissances en électronique ; electronics stack exchange dans atlas ; mettre une bibliothèque en pause ; supprimer une bibliothèque
mots: bibliothèque ifixit stack exchange kiwix zim télécharger hors ligne guide tutoriel arduino raspberry pause reprendre place disque
voir: savoir-technique savoir-sites telechargement-bloque
Une bibliothèque est la copie complète d'un grand site de réparation ou d'électronique. Atlas la lit ensuite sans Internet.
Pourquoi: Les fiches couvrent les pannes fréquentes. Les bibliothèques ajoutent des centaines de milliers de pages : démontages pas à pas et réponses d'ingénieurs.
Comment: Ouvre « Savoir technique », partie « Bibliothèques à télécharger ». | Appuie sur « Télécharger ». iFixit en français est un bon début. | Laisse Atlas ouvert. « Mettre en pause » garde ce qui est déjà là, « Reprendre » continue. | Quand elle est « Prête », pose ta question dans le chat : les pages utilisées sont en bas de la réponse.
Exemple: Avec « Electronics Stack Exchange », en anglais, demande « pourquoi mon régulateur chauffe ». Ton IA traduit les mots cherchés et te répond en français.
Conseil: Compte de 20 Mo à 4,3 Go par bibliothèque, plus 1 Go libre. Les pages sont écrites par des internautes : recoupe avant une réparation chère ou risquée. « Supprimer » rend la place tout de suite.

## savoir-sites | Des sites d'électronique à faire apprendre
montre: #savoir-sites
questions: sites de réparation électronique ; forum de dépannage ; liens pour réparer une console ; site de schémas et pannes ; apprendre un site d'électronique étranger
mots: sites forum liens adresses étranger anglais allemand espagnol réparation consolemods badcaps elektroda apprendre
voir: savoir-technique savoir-bibliotheques apprendre-site
Une liste de sites et de forums utiles, dans plusieurs langues, avec un bouton pour les faire apprendre à Atlas.
Pourquoi: Les meilleurs dépannages sont souvent dans une autre langue. Atlas lit la page et écrit ses fiches en français.
Comment: Ouvre « Savoir technique » et descends à « Sites à connaître ». | Clique sur un nom pour ouvrir le site. | « Apprendre » ouvre « Apprendre un site » avec l'adresse déjà remplie. | Écris ce que tu veux retenir, puis démarre.
Exemple: Pour une console rétro, choisis « ConsoleMods » et écris « pannes de la Mega Drive ».
Conseil: Un forum entier est très long à lire. Donne un thème précis, ou l'adresse d'une rubrique. Certains sites refusent d'être lus par un programme : Atlas te le dit et s'arrête.
