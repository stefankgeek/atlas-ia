# Consoles de jeux et manettes
domaine: depannage

## ps5-morte | PS5 qui ne s'allume pas
mots: ps5 playstation 5 ne s'allume pas morte aucun voyant démarre pas alimentation bios southbridge
danger: Le bloc d'alimentation interne est relié au 220 V : ne l'ouvre pas.
source: iFixit, PS5 qui ne s'allume pas | https://www.ifixit.com/Wiki/PlayStation_5_Won%27t_Turn_On
source: Repair Wiki, PS5 qui ne s'allume pas | https://repair.wiki/w/PlayStation_5_Not_turning_on_repair
D'abord : autre prise murale, autre cordon, débranchement d'une minute. Si le voyant clignotait, attends 20 minutes débranchée. Appui de 15 secondes si elle dort en mode repos.
Mesure : le bloc doit fournir 12 V à son connecteur sur la carte. Pas de 12 V, carte débranchée : remplace le bloc.
12 V présent : cherche un court-circuit autour du southbridge CXD90061GG.
Avec une alimentation de laboratoire en 12 V, une carte qui démarre tire environ 300 mA. Sinon, Repair Wiki conseille de dessouder la puce BIOS 10 à 20 minutes puis de la remettre.
Reprogrammer le BIOS est le dernier recours : sur un modèle à lecteur, un BIOS d'édition numérique fait perdre les disques.
Solution de rechange : bloc d'alimentation complet, ou atelier de microsoudure.

## ps5-image | PS5 : voyant blanc mais pas d'image
mots: ps5 playstation 5 pas d'image écran noir voyant blanc hdmi port encodeur signal aucun son
source: Repair Wiki, PS5 sans image | https://repair.wiki/w/PlayStation_5_No_Image/Sound
source: PlayStation, image et son | https://www.playstation.com/en-gb/support/hardware/ps5-hdmi-port-issue/
D'abord : autre câble HDMI, autre entrée, autre écran, puis mode sans échec pour baisser la résolution.
Regarde le port : broches tordues, saleté, soudures ou pastilles arrachées. C'est la panne la plus simple à voir.
Mesure : les 4 selfs L3001 à L3004, entre l'encodeur et le port, portent 8 lignes. Chaque ligne doit avoir la continuité.
L'encodeur MN864739 a besoin de 5 V, 3,3 V, 1,8 V et 0,9 V. Une tension manque : cherche un court-circuit à côté.
Réparation : port, puis selfs, puis encodeur, à l'air chaud avec préchauffage. Contrôle les ponts de soudure à la loupe.
Fin : essaie l'image, le son et la 4K.

## ps5-bip | PS5 : un bip toutes les 30 secondes
mots: ps5 playstation 5 bip beep 30 secondes bouton fusible f7002 f7502 métal liquide
source: Repair Wiki, PS5 à bip unique | https://repair.wiki/w/PlayStation_5_Single_beep_from_power_button_every_30_seconds_repair
Mesure en continuité, console débranchée : fusible F7002. Coupé, cherche un court-circuit près de lui, souvent le convertisseur 5 V vers 3,3 V TLV62090RGTR et son condensateur.
Contrôle ensuite F7502 et F7003, et les condensateurs autour.
Regarde autour du processeur et sous la mousse : du métal liquide qui a coulé fait un court-circuit.
Contrôle aussi les condensateurs derrière le module Wi-Fi et Bluetooth.
Ne remplace pas un fusible sans avoir trouvé le court-circuit : il grillera encore.

## ps5-chauffe | PS5 qui chauffe ou s'éteint en jeu
mots: ps5 playstation 5 surchauffe chauffe s'éteint seule ventilateur bruit poussière métal liquide pâte thermique
danger: Le métal liquide conduit le courant : une goutte sur la carte la détruit.
source: iFixit, surchauffe de la PS5 | https://www.ifixit.com/Wiki/PlayStation_5_Overheating
Simple : 10 à 15 cm libres autour des aérations, pas de meuble fermé ni de tapis, pièce entre 5 et 35 °C, mises à jour faites.
Retire les ventilateurs ajoutés : certains gênent l'air.
Nettoie : console débranchée, air comprimé ou brosse douce, en bloquant le ventilateur.
Encore chaude : ventilateur ou radiateur abîmé, puis métal liquide mal réparti sur le processeur. Il se remplace par un produit du même type, pas par n'importe quelle pâte.
Solution de rechange : fais faire le métal liquide par un atelier, c'est l'étape la plus risquée.

## ps4-lumiere-bleue | PS4 : lumière bleue qui clignote
mots: ps4 playstation 4 lumière bleue blod clignote s'éteint blue light of death ne démarre pas
danger: Bloc d'alimentation relié au 220 V : remplace-le, ne l'ouvre pas.
source: iFixit, pannes de la PS4 | https://www.ifixit.com/Wiki/PlayStation_4_Troubleshooting
source: iFixit, PS4 qui ne s'allume pas | https://www.ifixit.com/Wiki/PlayStation_4_Will_Not_Turn_On
D'abord : éteins par un appui de 7 secondes, débranche tout, attends, puis essaie une autre prise et un autre cordon.
Câble et prise HDMI : essaie un autre écran.
Disque dur : retire-le et essaie. Un disque mort bloque le démarrage.
Alimentation : c'est la pièce suivante à remplacer, environ 10 minutes sur une Slim, 30 à 60 sur une PS4 classique.
Si rien ne change : la carte principale est en cause. « Refaire les billes » du processeur au four ou au décapeur ne tient pas dans le temps.
Pense aussi à la poussière et aux insectes dans la console.

## ps4-image | PS4 allumée sans image
mots: ps4 playstation 4 pas d'image écran noir hdmi port encodeur mn864729 pro slim signal résolution hdcp
source: Repair Wiki, PS4 Pro sans image | https://repair.wiki/w/Playstation_4_Pro_No_Image_and_No_Sound
source: iFixit, écran noir de la PS4 | https://www.ifixit.com/Wiki/PlayStation_4_Black_Screen
D'abord : autre câble, autre écran, puis mode sans échec (appui long jusqu'au deuxième bip) et « Changer la sortie vidéo ».
PS4 Pro sur une télé 4K sans HDCP 2.2 : choisis « HDCP 1.4 seulement ».
Port : broches tordues ou soudures cassées. Remplace le port, puis contrôle chaque broche.
Mesure sur la Pro : 4 selfs entre l'encodeur MN864729 et le port, continuité sur chaque ligne, jamais entre deux lignes.
Port et selfs bons : contrôle les tensions de l'encodeur et les courts-circuits autour, puis remplace-le.

## ps4-blanche | PS4 : lumière blanche qui clignote ou arrêts
mots: ps4 playstation 4 lumière blanche clignote s'arrête surchauffe ventilateur mise à jour ps4update
source: iFixit, PS4 à lumière blanche | https://www.ifixit.com/Wiki/PS4_Blinking_White_Light
Blanc fixe : console allumée. Blanc qui clignote sans fin : erreur.
Débranche 60 secondes, essaie un autre cordon et un autre câble HDMI.
Logiciel : en mode sans échec, réinstalle avec une clé USB en FAT32 ou exFAT, fichier PS4UPDATE.PUP dans PS4/UPDATE.
Chaleur : nettoie, vérifie que le ventilateur tourne librement, refais la pâte thermique.
Ensuite : disque dur, puis alimentation, puis port HDMI ou carte.
« Initialiser la PS4 » efface tout : sauvegarde d'abord.

## ps3-jaune | PS3 : lumière jaune (YLOD)
mots: ps3 playstation 3 lumière jaune ylod yellow light rsx nec tokin condensateur syscon fat
source: Repair Wiki, PS3 | https://repair.wiki/w/Playstation_3
source: ConsoleMods, lecture du syscon | https://consolemods.org/wiki/PS3:Syscon_Diagnosis
Causes : condensateurs NEC/TOKIN usés, puce graphique RSX défaillante (surtout en 90 nm), soudures sous la puce.
Diagnostic sûr : lis les erreurs du syscon par une liaison série. 1001 : alimentation du processeur. 1002 : alimentation du RSX. 1200 : surchauffe du processeur. 14FF : arrêt général, souvent soudure ou puce.
Un code donne une direction, pas une preuve.
Condensateurs : remplace les quatre par des modèles de la valeur donnée pour ta carte (330 ou 470 µF selon la référence, d'après Repair Wiki).
RSX : chauffer la carte ne répare que quelques jours ou semaines. La réparation durable est une puce RSX 40 nm, travail de spécialiste.
Sauvegarde les données dès qu'elle redémarre.

## ps3-lente | PS3 qui gèle ou se met à jour en boucle
mots: ps3 playstation 3 gèle lente freeze mise à jour disque dur blu-ray bluetooth bruit ventilateur
source: Repair Wiki, PS3 | https://repair.wiki/w/Playstation_3
Gel au démarrage ou menu lent : disque dur. Branche-le en SATA à un PC et lis son état SMART. Beaucoup d'adaptateurs USB ne le montrent pas. Remplace-le s'il est mauvais.
Mise à jour impossible ou applications qui ne se lancent pas : lecteur Blu-ray ou module Bluetooth et Wi-Fi.
Ventilateur bruyant : poussière, puis pâte thermique sèche, y compris sous le capot métallique des puces. Retirer ce capot est délicat.

## xbox-one-morte | Xbox One qui ne s'allume pas
mots: xbox one s x ne s'allume pas morte alimentation 12v standby u54 retimer tdp158 bip
danger: Alimentation interne (One S et One X) reliée au 220 V : ne l'ouvre pas.
source: iFixit, Xbox One qui ne s'allume pas | https://www.ifixit.com/Wiki/Xbox_One_Won't_Turn_On
source: Repair Wiki, Xbox One X sans courant | https://repair.wiki/w/Xbox_One_X_No_Power
D'abord : prise murale sans parafoudre, débranche 10 secondes, rebranche, appuie sur le bouton. Bloc externe sans lumière : laisse-le refroidir 20 minutes, puis remplace-le.
One X, console débranchée, mode diode sur l'arrivée 12 V : 0,400 à 0,500 est normal, 0,000 est un court-circuit. Valeur normale mais pas de 12 V : remplace le bloc.
Suis les tensions de veille : 12 V, 5 V, 3,3 V, 1,8 V, 1,1 V.
3,3 V absent avec 1,8 V présent : U54 (TPS56C215). 2,4 V à la place de 3,3 V et 0,44 V à la place de 1,8 V : puce HDMI U29 (TDP158).
Toutes les tensions de veille présentes : le southbridge devient suspect.

## xbox-one-image | Xbox One S : écran noir ou format invalide
mots: xbox one s pas d'image écran noir format non valide hdmi retimer filtre emi signal
source: RetroSix, HDMI de la Xbox One S | https://www.retrosix.wiki/hdmi-issues-xbox-one-s
« Format non valide » : console éteinte, tiens « Éjecter » et « Marche » jusqu'au deuxième bip. L'image repasse en 640 x 480.
Écran noir : regarde le port, chaque broche soudée et aucun pont.
Filtres EMI, juste derrière le port : continuité à travers chacun, jamais avec le voisin.
Port et filtres bons : la puce HDMI (retimer) est la suspecte.
Solution de rechange : si tu hésites sur le port, remplace-le en premier, c'est la pièce la plus sollicitée.

## xbox-series | Xbox Series X ou S : pas de démarrage ou écran noir
mots: xbox series x s ne s'allume pas écran noir pas d'image 120 hz vrr alimentation
danger: Alimentation interne reliée au 220 V : remplace-la entière.
source: iFixit, Xbox Series X qui ne s'allume pas | https://www.ifixit.com/Wiki/Xbox_Series_X_Will_Not_Turn_On
source: iFixit, écran noir de la Xbox Series X | https://www.ifixit.com/Wiki/Xbox_Series_X_Black_Screen
Débranche les accessoires USB et le cordon, attends 10 secondes, rebranche. Essaie une prise murale directe.
Écran noir : autre câble et autre entrée, puis éjecte le disque et démarre en tenant « Marche » et « Éjecter » jusqu'au deuxième bip pour baisser la résolution. Évite 4K à 120 Hz avec VRR sur une télé qui le gère mal.
Arrêt complet : appui long, débranche 20 minutes.
Toujours rien : alimentation, puis carte principale. Compte 30 minutes à 1 heure pour l'une ou l'autre.

## xbox-360 | Xbox 360 : anneau rouge et codes d'erreur
mots: xbox 360 anneau rouge rrod red ring trois voyants e74 0102 0020 0022 code erreur secondaire
source: ConsoleMods, codes de la Xbox 360 | https://consolemods.org/wiki/Xbox_360:Error_Codes
source: iFixit, anneau rouge | https://www.ifixit.com/Wiki/Xbox_360_Red_Ring_of_Death
Lire : quatre voyants, câble vidéo. Deux voyants à gauche, surchauffe. Trois voyants, panne générale. Un seul voyant, matériel, avec un code à l'écran.
Code caché : tiens le bouton de synchronisation et appuie 4 fois sur « Éjecter ». Un chiffre à chaque appui : 1, 2 ou 3 voyants valent 1, 2 ou 3, et 4 voyants valent 0.
0020 : le processeur graphique ne répond pas au démarrage. 0022 : le processeur ne donne pas signe de vie. 0102 : échec du réglage de la mémoire. E74 : liaison vidéo interne.
D'abord : débranche 10 secondes, change le câble vidéo, nettoie, refais la pâte thermique.
Resserrer ou chauffer la carte donne souvent un résultat provisoire. Le remplacement de la puce est la vraie réparation.

## xbox-originale | Première Xbox : condensateur d'horloge qui coule
mots: xbox originale première 2001 condensateur horloge fuite corrosion rétro clock capacitor
source: Hackaday, condensateur de la Xbox | https://hackaday.com/2020/12/14/save-your-original-xbox-from-a-corrosive-death
Les versions avant la 1.6 ont un gros condensateur d'horloge qui fuit et ronge la carte, même console rangée.
Fais-le avant la panne : dessoude ce condensateur et nettoie les traces.
La console marche sans lui : l'heure se remet seulement à zéro quand elle est débranchée.
Déjà morte : nettoie, puis contrôle à la loupe et en continuité les pistes voisines. Regarde aussi les autres condensateurs.
La version 1.6 n'a pas ce défaut : n'y touche pas.

## switch-charge | Nintendo Switch qui ne charge pas
mots: switch nintendo ne charge pas batterie port usb-c m92t36 p13usb bq24193 chargeur 15v
danger: Débranche la batterie avant de toucher la carte. Batterie gonflée : arrête tout.
source: iFixit, Switch qui ne charge pas | https://www.ifixit.com/Wiki/Nintendo_Switch_Not_Charging
source: Repair Wiki, Switch qui ne charge pas | https://repair.wiki/w/Nintendo_Switch_Not_Charging
source: Repair Wiki, Switch Lite | https://repair.wiki/w/Nintendo_Switch_Lite_Not_Charging
D'abord : chargeur Nintendo d'origine, autre prise, appui de 12 secondes sur le bouton, port nettoyé avec un cure-dent (jamais de métal).
Testeur USB-C : environ 15 V et 1,2 A en charge normale. Une batterie vidée à fond peut tirer moins de 0,5 A : laisse charger ou essaie une autre batterie.
Bloquée à 5 V, ou charge dans un seul sens du câble : port abîmé ou puce M92T36.
Contrôle le fusible au-dessus du port, puis les condensateurs autour de M92T36 et de la puce vidéo P13USB. En court-circuit : retire la puce et remesure. Si le court-circuit reste, le processeur est peut-être touché.
15 V présents mais la batterie ne monte pas : puce de charge BQ24193.
Beaucoup de M92T36 vendues sont fausses ou défectueuses : choisis bien le vendeur.

## switch-morte | Nintendo Switch qui ne s'allume pas
mots: switch nintendo ne s'allume pas écran noir morte batterie bouton rcm mode
source: iFixit, Switch qui ne s'allume pas | https://www.ifixit.com/Wiki/Nintendo_Switch_Will_Not_Turn_On
source: Repair Wiki, Switch qui ne charge pas | https://repair.wiki/w/Nintendo_Switch_Not_Charging
Appuie 20 secondes sur le bouton de la console, puis une fois. N'utilise pas la manette pour allumer.
Pose-la dans la station : une image sur la télé accuse l'écran ou sa nappe.
Regarde : coque écartée ou écran décoloré (batterie gonflée), port brûlé, pastille d'humidité rouge près du port.
Testeur USB-C : tension ou courant faux, suis la fiche « ne charge pas ».
Elle charge mais l'écran reste noir : bouton et nappe, puis puce P13USB, puis console bloquée en mode RCM.
Dernier recours : carte principale.

## switch-ecran-bleu | Nintendo Switch : écran bleu ou orange
mots: switch nintendo écran bleu orange couleur unie plantage chute processeur ram emmc
source: iFixit, écran bleu de la Switch | https://www.ifixit.com/Wiki/Nintendo_Switch_Blue_Screen_of_Death
source: Nintendo, écran d'une seule couleur | https://en-americas-support.nintendo.com/app/answers/detail/a_id/22628/~/solid-color-on-screen
Appui de 30 secondes, puis rallume. Retire carte microSD, jeu et accessoires.
Mode maintenance : tiens volume plus et volume moins, puis appuie sur le bouton. Mets à jour, puis réinitialise en gardant les sauvegardes.
Image normale sur la télé : c'est l'écran.
Après une chute ou si la carte est pliée : soudures cassées sous le processeur, la mémoire ou le stockage. C'est de la microsoudure.
Si la panne change quand la console se plie, ne force pas : tu casses d'autres soudures.

## switch-tele | Nintendo Switch : rien sur la télé
mots: switch nintendo station dock télé pas d'image hdmi pi3usb30532 vert clignote
source: iFixit, Switch sans image télé | https://www.ifixit.com/Wiki/Nintendo_Switch_No_Video_Out
source: Repair Wiki, Switch sans sortie vidéo | https://repair.wiki/w/Nintendo_Switch_No_Video_Output
La Switch Lite n'a pas de sortie vidéo : ce n'est pas une panne.
Branche dans l'ordre : chargeur d'origine dans la station, HDMI, puis la console. Le voyant doit être vert fixe.
Résolution télé sur « Automatique », autre câble, autre station si possible.
Port USB-C : broches tordues ou manquantes. La console peut charger et ne plus sortir d'image.
Carte : petites selfs près de la puce PI3USB30532 (continuité à travers, jamais entre elles), puis cette puce, puis M92T36.

## joycon-derive | Joy-Con ou manette Switch : stick qui dérive
mots: joy-con joycon dérive drift stick manette switch pro bouge tout seul effet hall calibrer
danger: Retire ou débranche la petite batterie au lithium avant de travailler dans la manette.
source: iFixit, dérive des Joy-Con | https://www.ifixit.com/Wiki/Nintendo_Switch_Joy-Con_Drift
Rapide : mise à jour des manettes, puis « Paramètres », « Manettes et capteurs », « Calibrer les sticks ». Rarement suffisant.
Nettoyage : ouvre, puis nettoie les contacts du stick avec un nettoyant contact ou de l'alcool isopropylique. L'effet est souvent provisoire.
Réparation durable : remplace le stick. Un modèle à effet Hall ou TMR s'use beaucoup moins, car il n'a pas de piste qui frotte.
Si ça continue : connecteur ou nappe du stick, corrosion sur la carte.
Avant de payer : Nintendo répare parfois gratuitement, demande-lui.

## manette-ps | DualSense ou DualShock : stick qui dérive
mots: dualsense dualshock manette ps5 ps4 dérive drift stick potentiomètre effet hall zone morte
danger: Débranche la batterie avant de souder.
source: iFixit, dérive de la DualSense | https://www.ifixit.com/WIKI/DualSense_Controller_Stick_Drift
D'abord : bouton de réinitialisation au dos pendant 5 secondes, mise à jour, nettoyage autour du stick à l'alcool à 90 %.
Vérifie sur un PC avec un testeur de manette : la position au repos doit rester au centre.
Dépannage : augmente la zone morte dans le profil de la manette.
Nettoyant électronique sans résidu dans le mécanisme, puis fais tourner le stick : parfois utile quelques semaines.
Usure : la piste des potentiomètres est rongée. Il faut dessouder le module et en monter un neuf, de préférence à effet Hall, puis calibrer.

## steam-deck | Steam Deck qui ne s'allume ou ne charge pas
mots: steam deck valve ne s'allume pas ne charge pas batterie bios ssd voyant mode stockage
danger: Batterie gonflée ou bombée : ne charge plus, ne force pas la coque.
source: iFixit, Steam Deck qui ne s'allume pas | https://www.ifixit.com/Wiki/Steam_Deck_Will_Not_Turn_On
source: iFixit, Steam Deck qui ne charge pas | https://www.ifixit.com/Wiki/Steam_Deck_Not_Charging
Mode stockage : le bouton ne répond plus tant que le chargeur n'est pas branché.
Appui de 10 secondes, puis volume plus et marche pour ouvrir le BIOS. S'il s'ouvre, la carte vit : cherche côté système ou SSD.
Testeur USB-C : environ 15 V et 1,6 A au repos. Le chargeur d'origine fait 45 W.
Débranche puis rebranche la batterie. Elle marche seulement sans batterie : remplace la batterie.
Retire le SSD et essaie : si elle démarre, remets-le ou change-le.
Port USB-C : nettoie sans métal. Il est soudé, son remplacement demande de l'air chaud.

## nes-contacts | NES : lumière qui clignote, jeu qui ne part pas
mots: nes nintendo rétro cartouche clignote 72 broches connecteur nettoyer contacts souffler
source: ConsoleMods, connecteur de la NES | https://consolemods.org/wiki/NES:72_Pin_Connector_Refurbishment
La cause est presque toujours le connecteur à 72 broches, pas la console.
Nettoie les cartouches et le connecteur avec de l'alcool isopropylique à 91 % ou plus et un chiffon fin, puis laisse sécher.
Ressorts fatigués : démonte le connecteur, plonge-le 30 minutes dans l'eau bouillante, ou relève chaque broche très doucement avec une aiguille. Sèche ensuite 24 heures.
Ne souffle pas : l'humidité ronge. Ni papier de verre, ni produit à polir : ils enlèvent la dorure.
Solution de rechange : un connecteur neuf, à condition qu'il ne serre pas trop.
La même méthode de nettoyage vaut pour les autres consoles à cartouches.

## console-disque | Console qui ne lit plus les disques
mots: lecteur disque ne lit pas laser lentille ps1 ps2 gamecube wii dreamcast saturn erreur lecture cd dvd
danger: Ne regarde jamais dans un laser allumé, même s'il paraît éteint.
source: ConsoleMods, réparer un lecteur | https://consolemods.org/wiki/Disc_Drive_Repair
Ne tourne pas : interrupteur de couvercle ou moteur.
Tourne mais ne lit rien : nettoie la lentille avec un coton-tige et de l'alcool isopropylique.
Le laser n'avance pas : nettoie les rails, puis mets un peu de graisse silicone. Vérifie qu'il parcourt toute sa course.
Tiroir bloqué : pignons sales, courroie détendue.
Lit les originaux mais plus les copies : le laser faiblit. Le réglage du petit potentiomètre le relance un temps, mais l'use plus vite. Note sa position avant.
Condensateurs fatigués : sur les vieilles consoles, ils donnent les mêmes signes.
Solution de rechange : bloc laser neuf, ou lecteur remplacé par une carte SD (ODE) si la console l'accepte.

## gameboy | Game Boy qui ne s'allume pas ou à lignes sur l'écran
mots: gameboy game boy nintendo ne s'allume pas piles contacts lignes barres écran voyant cartouche son
source: iFixit, pannes de la Game Boy | https://www.ifixit.com/Wiki/Nintendo_Game_Boy_Troubleshooting
Ne s'allume pas : piles neuves dans le bon sens, puis gratte les contacts oxydés des piles.
Voyant éteint mais le jeu marche : seul le voyant est mort.
Le jeu ne démarre pas : enfonce bien la cartouche, nettoie-la, essaie une autre. Si une bonne cartouche ne part pas, les liaisons de la prise cartouche sont suspectes.
Lignes ou barres : liaisons de l'écran abîmées. Elles sont très fragiles ; si elles ne se réparent pas, change l'écran.
Pas de son : essaie le casque. Haut-parleur ou prise casque, avec leurs liaisons.
Console mouillée : ne l'allume pas, laisse sécher quelques jours, puis nettoie la carte.

## ps2-allumage | PS2 qui ne s'allume pas ou revient au voyant rouge
mots: ps2 playstation 2 ne s'allume pas voyant rouge interrupteur ventilateur horloge disc read error
danger: La carte d'alimentation d'une PS2 épaisse est reliée au 220 V : débranche la console et ne touche pas cette carte.
source: iFixit, pannes de la PS2 | https://www.ifixit.com/Wiki/PlayStation_2_Troubleshooting
D'abord : une prise murale qui marche, et le cordon bien enfoncé.
Rien ou retour au rouge : l'interrupteur, ou sa liaison avec la carte d'alimentation. Remplace-le ou refais ses soudures.
Surchauffe : regarde si le ventilateur tourne à l'arrière. Rebranche sa prise interne, puis remplace-le.
« Disc Read Error » : nettoie la lentille, puis contrôle la nappe et le bloc laser.
La date se perd à chaque arrêt : pile de l'horloge vide.

## 3ds | Nintendo 3DS : allumage, jeu non lu, écran tactile
mots: 3ds 2ds nintendo ne s'allume pas batterie jeu non lu cartouche tactile calibrer son
danger: Batterie gonflée : arrête tout, ne la charge plus.
source: iFixit, pannes de la New 3DS | https://www.ifixit.com/Wiki/Nintendo_3DS_2015_Troubleshooting
Ne s'allume pas : charge-la, puis essaie une autre batterie. Le bouton de marche est le suspect suivant.
Jeu non lu : vérifie que le jeu est de la même région que la console. Nettoie la cartouche et la fente, puis regarde si une broche est tordue ou manque.
Écran tactile : calibre-le dans les paramètres, retire le film de protection et la poussière des bords. Encore mort : remplace-le.
Pas de son : volume, casque débranché, trous des haut-parleurs bouchés.
