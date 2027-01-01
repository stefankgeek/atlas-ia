# Atelier PCB
ouvre: pcb-open
fenetre: pcb-dialog

## atelier-pcb | Créer une carte électronique
montre: #pcb-new
reglages: pcb-idea pcb-model
saisie: pcb-idea=Un détecteur qui allume une LED quand il fait nuit, alimenté en 5 V.
questions: créer un pcb ; faire une carte électronique ; dessiner un circuit imprimé ; faire un schéma électronique ; atelier pcb
mots: pcb carte électronique circuit imprimé schéma électronique composants atelier kicad
voir: pcb-discussion installer-kicad pcb-image pcb-corriger pcb-simulation pcb-gerber
L'Atelier PCB va de l'idée au fichier pour le fabricant : ton IA locale décrit le circuit, puis KiCad dessine le schéma, trace les pistes et contrôle la carte.
Pourquoi: Une IA qui discute sait seulement parler d'un circuit. Ici, chaque dessin sort d'un vrai logiciel d'électronique, qui refuse les erreurs qu'il connaît.
Comment: Ouvre « Assistant », puis « Atelier PCB ». | Décris ton circuit et appuie sur « Préparer le circuit », ou choisis un circuit modèle et appuie sur « Ouvrir ce modèle ». | Relis les composants et les fils. | Appuie sur « Simuler », puis sur « Fabriquer la carte ».
Exemple: Tu peux aussi tout faire sans ouvrir l'atelier : écris « crée-moi un PCB qui fait clignoter une LED » dans la discussion.
Conseil: Reste simple. Une petite IA réussit mieux dix composants que cinquante. Les circuits modèles sont essayés avec KiCad avant chaque version d'Atlas : ce sont les plus sûrs.

## pcb-discussion | Créer un PCB dans la discussion
ouvre: -
montre: .pcb-steps
questions: créer un pcb dans le chat ; faire un circuit dans la discussion ; modifier mon circuit en discutant ; annuler un changement de circuit ; atlas répond avec un circuit alors que je veux du texte
mots: discussion chat pcb circuit créer modifier annuler continuer étapes réponse
voir: atelier-pcb pcb-simulation pcb-programme pcb-corriger
Demande ton circuit comme à une personne. Atlas le décrit, le simule et fait la carte dans sa réponse, étape par étape.
Pourquoi: Tu restes dans la conversation. Tu vois le circuit marcher, tu demandes un changement, et tout est refait.
Comment: Écris ce que le circuit doit faire et comment il est alimenté. Tu peux joindre l'image d'un schéma. | Regarde les trois étapes avancer : circuit, simulation, carte. | Pour changer quelque chose, écris-le : « ajoute un interrupteur », « passe en 12 V ». | Télécharge les fichiers sous la carte.
Exemple: « Crée un PCB avec un ESP32 qui commande un relais », puis « ajoute un capteur DHT11 ».
Conseil: « Annuler ce changement » rend la version d'avant. « Répondre seulement avec des mots » pose la question à ton IA, sans circuit. Le circuit est aussi rangé dans l'Atelier PCB. Une conversation éphémère ne garde rien : elle propose seulement le bouton de l'atelier.

## installer-kicad | Installer KiCad
montre: #pcb-kicad
questions: installer kicad ; kicad est absent ; pourquoi il faut kicad ; le bouton fabriquer la carte est grisé ; désinstaller kicad ; kicad ne se télécharge pas
mots: kicad freerouting installer logiciel électronique traceur pistes
voir: atelier-pcb telechargement-bloque desinstaller
KiCad est un logiciel libre et gratuit pour dessiner des cartes. Atlas s'en sert pour le schéma, la carte, les contrôles et la simulation.
Pourquoi: Sans KiCad, tu peux préparer et corriger un circuit, mais ni le simuler ni le fabriquer.
Comment: L'installeur d'Atlas l'ajoute si sa case « KiCad » reste cochée. | Sinon, appuie sur « Installer KiCad » ici, ou passe par « Tout installer ». | Attends la fin du téléchargement, 1 Go. | Réponds « Oui » quand Windows demande l'autorisation. | Atlas télécharge ensuite le traceur de pistes, Freerouting, 123 Mo.
Exemple: Si tu as déjà KiCad 9 ou une version plus récente, Atlas la trouve tout seul.
Conseil: Garde 11 Go libres sur le disque de Windows. Si le téléchargement échoue, Atlas écrit la raison : appuie de nouveau sur « Installer KiCad ». Pour retirer KiCad, passe par la désinstallation d'Atlas ou par les Paramètres de Windows.

## pcb-image | Partir d'une photo ou d'un dessin de schéma
montre: #pcb-photo
reglages: pcb-photo-file pcb-checked
questions: transformer une image en pcb ; créer un pcb depuis une photo ; reproduire un schéma en photo ; scanner un schéma électronique
mots: photo image schéma dessin recopier convertir brouillon comparer pcb
voir: atelier-pcb pcb-corriger images-vision
Une IA qui voit regarde ton image et en recopie les composants et les fils. Le résultat est un brouillon, jamais une copie sûre.
Pourquoi: C'est plus rapide que tout écrire, à condition de vérifier.
Comment: Appuie sur « Partir d'une image » et choisis le fichier. | Appuie sur « Préparer le circuit ». | Compare chaque composant et chaque fil avec ton image, affichée à côté. | Corrige, puis coche « J'ai comparé chaque composant et chaque fil avec mon image ».
Exemple: Un schéma simple, dessiné droit et bien éclairé, avec des repères lisibles : R1, C1, U1.
Conseil: Tant que la case n'est pas cochée, Atlas ne fabrique pas la carte. La photo d'une carte déjà faite ne suffit pas : on n'y voit pas les pistes cachées.

## pcb-corriger | Corriger un circuit
ouvre: -
montre: #pcb-edit
reglages: pcb-name pcb-change
questions: modifier un circuit ; ajouter un composant à mon circuit ; que veut dire R1.2 ; relier deux broches ; le circuit est à corriger
mots: composant fil broche repère liaison valeur corriger modifier circuit masse gnd
voir: pcb-bibliotheque atelier-pcb pcb-simulation
Un circuit est une liste de composants et une liste de fils. Chaque fil relie des broches écrites « repère.broche » : R1.2 est la broche 2 de R1.
Pourquoi: C'est ici que tu vérifies le travail de l'IA, avant tout dessin.
Comment: Ouvre un circuit dans « Mes circuits ». | Déplie « Composants » ou « Fils » et change une ligne. | Appuie sur « Enregistrer » : Atlas refait ses vérifications. | Tu peux aussi écrire un changement, puis appuyer sur « Demander ».
Exemple: « Ajoute un interrupteur sur l'alimentation ». Si l'IA n'y arrive pas, ton circuit reste tel quel.
Conseil: Écris le courant d'un fil s'il dépasse 0,5 A : Atlas élargit alors la piste. GND est le nom de la masse. « Fiches utiles pour ce circuit » donne les règles de conception, avec leurs sources : ton IA les reçoit aussi.

## pcb-bibliotheque | Trouver un composant parmi les 20 000 de KiCad
ouvre: -
montre: #pcb-parts-box
reglages: pcb-find-text
questions: ajouter un composant qui manque ; chercher un composant ; atlas ne connaît pas mon composant ; utiliser un bme280 dans mon pcb ; bibliothèque de composants kicad ; choisir une empreinte ; quel boîtier choisir
mots: composant bibliothèque kicad référence empreinte boîtier chercher bme280 drv8833 stm32 notice datasheet symbole
voir: pcb-corriger atelier-pcb pcb-danger
Atlas connaît bien une soixantaine de composants. Les bibliothèques de KiCad en ajoutent plus de 20 000 : puces, capteurs, connecteurs, modules.
Pourquoi: Ton projet a souvent besoin d'une pièce précise. Atlas la prend dans KiCad, avec son symbole et son empreinte, au lieu de l'inventer.
Comment: Ouvre un circuit et déplie « Composants ». | Écris une référence ou un usage, puis appuie sur « Chercher ». | Appuie sur « Ajouter ». S'il y a plusieurs boîtiers, choisis celui que tu achètes, puis « Poser ». | Relie ses broches dans « Fils », puis appuie sur « Enregistrer ».
Exemple: Tu peux aussi écrire la référence dans ta demande : « un PCB avec un ESP32 et un BME280 ». Atlas la cherche dans KiCad et donne ses vraies broches à ton IA.
Conseil: Ouvre toujours la notice. Pour ces composants, Atlas vérifie que chaque broche a sa pastille, et refuse une tension plus haute que celles citées par KiCad. Il ne les simule pas et ne connaît pas leurs autres limites. Les composants faits pour le secteur ne sont pas proposés.

## pcb-catalogue | Télécharger le catalogue du commerce
ouvre: pcb-open
montre: #pcb-shop
reglages: pcb-shop-find
questions: où acheter un composant ; prix d'un composant ; composant en stock ; catalogue jlcpcb ; catalogue de composants ; chercher une référence ; code lcsc ; télécharger le catalogue de composants
mots: catalogue composant acheter prix stock jlcpcb lcsc référence commerce boutique dollars notice
voir: pcb-acheter pcb-bibliotheque
Ce catalogue facultatif donne plus de 600 000 composants que le fabricant JLCPCB a vraiment en stock, avec leur prix et leur notice.
Pourquoi: Tu vérifies qu'une pièce se trouve encore, ce qu'elle coûte, et tu ouvres sa notice en un clic.
Comment: Appuie sur « Télécharger le catalogue » : 520 Mo, une seule fois. | Écris une référence, un code comme C92489, ou un usage comme « capteur de pression ». | Appuie sur « Chercher », puis ouvre la notice ou la page de la pièce.
Exemple: « résistance 10k 0603 » donne d'abord les modèles les plus disponibles.
Conseil: Les prix sont en dollars et le stock change chaque jour : appuie sur « Mettre à jour » avant d'acheter. La recherche se fait sur ton PC, rien ne part sur Internet. Une référence du catalogue sert à acheter ; pour la poser sur une carte, cherche-la aussi dans les bibliothèques de KiCad.

## pcb-acheter | Trouver les pièces de ta carte et leur prix
ouvre: -
montre: #pcb-buy
reglages: pcb-choose-text
questions: liste des composants à acheter ; combien coûte ma carte ; prix des composants ; références pour jlcpcb ; faire monter ma carte ; nomenclature ; bom
mots: acheter prix total référence nomenclature bom liste composants jlcpcb montage boîtier stock
voir: pcb-catalogue pcb-gerber
« Composants à acheter » donne la liste des pièces du circuit. Avec le catalogue du commerce, chaque ligne reçoit une référence en stock et un prix.
Pourquoi: Une carte ne sert à rien si une pièce est introuvable ou a le mauvais boîtier.
Comment: Ouvre un circuit et descends à « Composants à acheter ». | Appuie sur « Proposer les références ». | Vérifie chaque ligne, puis « Changer » pour en choisir une autre. | Fabrique la carte : la liste Excel contient tes choix.
Exemple: Le modèle « ESP32 et DHT11 » coûtait environ 6 dollars de composants le 26 décembre 2026.
Conseil: Atlas compare le boîtier quand il le peut, et te demande de comparer les dimensions sinon. Vérifie aussi la tension : un condensateur doit supporter au moins une fois et demie celle du circuit. Il ne lit pas la notice à ta place et ne commande rien. Le fichier « Références pour le montage » se donne à JLCPCB si tu veux qu'il soude les pièces : vérifie le sens de chaque puce sur leur aperçu.

## pcb-simulation | Simuler un circuit
ouvre: -
montre: #pcb-sim
questions: simuler un arduino ; simuler un esp32 ; appuyer sur un bouton dans la simulation ; tester un circuit avant de le fabriquer ; simuler mon circuit ; voir la tension d'un fil ; ma led va-t-elle griller
mots: simulation simuler arduino esp32 raspberry pico bouton lumière réglage essai tension courant volt ampère oscilloscope courbe ngspice tester circuit
voir: pcb-realiste pcb-programme pcb-corriger pcb-gerber
La simulation montre le circuit en marche : la LED s'allume, le relais colle, le moteur tourne. Atlas dit aussi ce qui se passe avec des mots.
Pourquoi: Une LED sans bonne résistance ou une résistance trop chaude se voit avant d'acheter quoi que ce soit.
Comment: Appuie sur « Simuler » (« Simuler sans programme » s'il y a un Arduino). Atlas choisit un essai utile : un bouton est appuyé un moment, la nuit tombe, une sortie clignote. | Change un réglage : le calcul est refait. | Fais glisser le curseur pour choisir un moment. | Déplie « Courbes » ou « Tensions et courants » pour les valeurs.
Exemple: Sans programme, tu décides si une sortie de la carte est à 1, à 0 ou clignote. Atlas te dit ce que la carte lit sur ses entrées, et si un courant est trop fort pour une broche.
Conseil: Atlas sait exécuter le programme d'un Arduino Uno, d'un Nano, d'un ATmega328P, d'un Raspberry Pi Pico ou d'un ESP32 : ouvre « Programme de la carte ». Pas encore celui d'un ESP32-S3, d'un ESP32-C3, d'un ESP8266 ou d'un grand Raspberry Pi. Les capteurs qui envoient des messages, comme le DHT11, ne répondent pas. Il écrit ce qu'il a laissé de côté. Pour un moteur, indique son courant en mA. Un bon résultat encourage, mais ne remplace pas un essai réel.

## pcb-realiste | Une simulation avec des pièces comme en vrai
ouvre: -
montre: #pcb-sim
questions: simulation plus réaliste ; ma pile est-elle assez forte ; circuit sur pile 9 volts ; pourquoi mon transistor grille ; à quoi sert la diode de roue libre ; courant de démarrage d'un moteur ; tolérance des composants ; mon circuit marche en simulation mais pas en vrai
mots: réaliste pile batterie usée usb tolérance moteur démarrage bobine diode roue libre surtension température essais simulation
voir: pcb-simulation pcb-programme pcb-gerber
Après « Simuler », Atlas refait l'essai jusqu'à 6 fois avec des pièces un peu différentes. Il dit si le circuit marche toujours, et ce qui change sinon.
Pourquoi: Une résistance marquée 10k ne fait jamais exactement 10k, et un condensateur chimique peut s'écarter de 20 %. Un circuit réglé trop juste marche une fois sur deux.
Comment: Appuie sur « Simuler » et lis « Avec des pièces comme en vrai ». | Choisis ce qui alimente la carte : bloc stable, port USB, pile neuve ou presque vide, batterie. | Lis les alertes : une pile qui s'écroule, un transistor qui prend un coup de tension.
Exemple: Enlève la diode en parallèle d'un relais. Atlas écrit que le transistor reçoit plus de 50 V à la coupure, alors qu'il en supporte 45.
Conseil: Un moteur demande environ 5 fois son courant au démarrage, et Atlas en tient compte. Ces essais couvrent les tolérances habituelles, une alimentation à 5 % près et de 5 à 45 °C. Ils ne remplacent pas un essai réel : les parasites, les fils et les soudures ne sont pas simulés. Avec un vrai programme de carte, l'essai se fait une seule fois, avec les valeurs écrites.

## pcb-programme | Essayer un vrai programme Arduino, Pico ou ESP32
ouvre: -
montre: #pcb-programme
questions: écrire un programme arduino ; tester un programme arduino ; essayer mon code arduino sans carte ; simuler un programme ; mon programme arduino a une erreur ; ouvrir un fichier ino ; voir la console série ; l'ia écrit le code de mon circuit ; programmer un raspberry pi pico ; programmer un esp32 ; tester un programme esp32 sans carte
mots: programme code arduino pico esp32 espressif wroom rp2040 uno nano atmega328p sketch croquis ino console série serial compiler compilateur avr analogwrite digitalread
voir: pcb-simulation pcb-discussion pcb-corriger
Atlas exécute le vrai programme de ton Arduino Uno, de ton Nano, de ton ATmega328P, de ton Raspberry Pi Pico ou de ton ESP32, relié au circuit simulé. Le programme lit les boutons et les capteurs, et ses sorties commandent les LED, les relais et les moteurs.
Pourquoi: Tu vois si le programme et le circuit vont ensemble avant d'acheter ou de souder quoi que ce soit.
Comment: Ouvre un circuit qui contient une de ces cartes et déplie « Programme de la carte ». | La première fois, appuie sur « Installer les outils d'Arduino » (60 Mo à télécharger, 250 Mo sur le disque) ou « Installer les outils du Pico » (140 Mo, puis 600 Mo) ou « Installer les outils de l'ESP32 » (514 Mo, puis 1,7 Go). | Écris ton programme, garde celui de départ, ou dis à ton IA ce qu'il doit faire et appuie sur « Demander à l'IA ». | Appuie sur « Essayer le programme » : l'animation, les phrases et la console série montrent le résultat.
Exemple: « La LED s'allume quand il fait sombre ». Après l'essai, Atlas écrit ce qu'il a constaté : « D1 s'allume quand il fait sombre ou quand SW1 est appuyé ».
Conseil: S'il y a une erreur, Atlas donne la ligne et la cause en français. S'il manque un fichier dans les outils, Atlas dit que ton programme n'est pas en cause et le bouton « Installer » revient. « Enregistrer en .ino » donne le fichier à ouvrir dans le logiciel Arduino pour l'envoyer à ta vraie carte. L'essai montre quelques secondes de la vie du circuit ; le calcul prend jusqu'à une minute pour un Pico, et jusqu'à deux pour un ESP32 dont le programme tourne sans « delay ». Le Pico et l'ESP32 se programment ici en langage Arduino, pas en MicroPython, sans Wi-Fi ni Bluetooth. Sur un ESP32, analogRead va de 0 à 4095, et millis() retarde d'environ 2 %. Les capteurs et les écrans qui parlent en I2C, SPI ou 1-Wire ne répondent pas, et seules les bibliothèques livrées avec Arduino sont acceptées : EEPROM, HID, SPI, SoftwareSerial et Wire (SPI et Wire pour le Pico ; EEPROM, SPI et Wire pour l'ESP32). Dans la discussion, « change le programme pour que… » marche aussi.

## pcb-gerber | Obtenir les fichiers Gerber
ouvre: -
montre: #pcb-make
reglages: pcb-holes
questions: créer des fichiers gerber ; commander une carte pcb ; envoyer mon pcb au fabricant ; où sont mes fichiers gerber ; pourquoi il n'y a pas de fichier gerber
mots: gerber fabricant commander perçage pistes carte zip fichier drc erc trous fixation kicad
voir: pcb-danger pcb-simulation installer-kicad
« Fabriquer la carte » place les composants, trace les pistes, contrôle tout, puis prépare le ZIP Gerber que demande un fabricant.
Pourquoi: Les fichiers Gerber sont le langage commun des fabricants de cartes : une couche par fichier, et les trous à part.
Comment: Appuie sur « Fabriquer la carte » et attends, de quelques secondes à quelques minutes. | Regarde le schéma, les pistes et la carte en 3D. | Appuie sur « Télécharger » à côté de « Gerber pour le fabricant ». | « Tout enregistrer dans Documents » garde aussi le projet KiCad.
Exemple: Sur le site du fabricant, envoie le ZIP, garde 2 couches et 1,6 mm d'épaisseur, puis compare son aperçu avec celui d'Atlas.
Conseil: S'il reste une erreur, Atlas l'affiche et ne donne pas de Gerber. Commande d'abord la plus petite quantité, et essaie une carte avant de compter dessus. Atlas ne commande rien et n'envoie rien.

## pcb-danger | Circuits en 230 V ou avec une batterie au lithium
montre: -
questions: faire un circuit en 230 volts ; carte électronique sur le secteur ; circuit avec batterie lithium ; pourquoi atlas affiche un avertissement électrique ; atlas refuse mon circuit en 220 volts ; le composant serait détruit
mots: danger 230 volts secteur électrocution incendie lithium batterie avertissement isolement
voir: pcb-gerber atelier-pcb
Atlas refuse une carte alimentée par la prise de courant ou au-dessus de 60 V : pas de carte, pas de fichier Gerber. Si ton circuit parle seulement du secteur ou d'une batterie au lithium, il affiche un avertissement et attend ton accord.
Pourquoi: Le 230 V peut tuer et une batterie au lithium peut prendre feu. KiCad et Atlas ne vérifient ni les distances d'isolement ni les normes.
Comment: Lis le message rouge ou l'avertissement en haut du circuit. | Remplace le secteur par un bloc d'alimentation du commerce, en basse tension. | Pour le lithium, prends une batterie protégée et un module de charge du commerce.
Exemple: Si une puce reçoit trop de volts, si un régulateur doit fournir trop de courant ou si un composant n'est relié que d'un côté, Atlas bloque aussi la carte et dit pourquoi. Pour une lampe pilotée, garde la carte en 5 V et commande un module relais du commerce, déjà isolé.
Conseil: Appuyer sur « J'ai lu et compris le risque » débloque les fichiers, mais ne rend pas la carte sûre. Fais-la vérifier par une personne du métier. Une carte faite avec une version d'Atlas plus ancienne que la 0.47.2 est contrôlée de nouveau à l'ouverture : si elle passe en « À corriger », ne la commande pas.
