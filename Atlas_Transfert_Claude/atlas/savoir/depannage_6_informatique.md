# Ordinateurs, téléphones et écrans
domaine: depannage

## alim-pc | Tester une alimentation de PC (ATX)
mots: alimentation pc atx trombone tester tension 12v 5v 3.3v 24 broches fil vert ps_on bloc psu
danger: N'ouvre jamais le bloc : ses condensateurs restent chargés. Fais ce test bloc retiré du PC.
source: Exercice de test d'une alimentation | https://chnelson.quarto.pub/citc1321/modules/05_Electrical_Power/Exercise_5.2.html
Prépare : bloc débranché du mur et de tous les composants. Relie le fil vert (PS_ON) à un fil noir (masse) sur le connecteur 24 broches.
Branche et allume : le ventilateur doit tourner. Certains blocs l'arrêtent à faible charge, ce n'est pas une panne.
Mesure en volts continus, pointe noire sur un fil noir : jaune 12 V, rouge 5 V, orange 3,3 V.
Tolérance de 5 % : 11,4 à 12,6 V, 4,75 à 5,25 V, 3,14 à 3,47 V.
Limite : à vide, un bloc fatigué peut sembler bon. S'il s'écroule en jeu, essaie un autre bloc.
Solution de rechange : remplace le bloc, ne le répare pas si tu n'es pas formé.

## pc-pas-image | PC fixe qui s'allume sans image
mots: pc fixe ordinateur démarre pas image écran noir post bips mémoire ram carte mère pile cmos bios
danger: Débranche la prise et touche une masse métallique avant d'ouvrir.
source: Dell, PC qui ne démarre pas | https://www.dell.com/support/kbdoc/en-us/000130881
D'abord : écran et câble essayés ailleurs, câble branché sur la carte graphique et non sur la carte mère.
Écoute et regarde : bips et petites LED de la carte mère. Leur sens dépend du modèle, lis sa notice.
Mémoire : retire les barrettes, remets-en une seule, puis essaie chaque barrette et chaque emplacement. C'est la cause la plus simple à écarter.
Matériel ajouté récemment : retire-le.
Pile de la carte mère : remplace-la, puis efface les réglages du BIOS comme l'indique la notice.
Démarrage minimal : carte mère, processeur, une barrette, alimentation. Ajoute ensuite une pièce à la fois.
Toujours rien : essaie un autre bloc d'alimentation, puis la carte mère.

## portable-mort | Ordinateur portable qui ne s'allume pas
mots: portable ordinateur laptop ne s'allume pas mort chargeur batterie bouton écran noir macbook
source: iFixit, portable qui ne s'allume pas | https://www.ifixit.com/Wiki/Laptop_Will_Not_Turn_On
D'abord : autre chargeur de même tension, charge 15 minutes, appui de 10 secondes.
Vide l'électricité restante : retire chargeur, accessoires et batterie si elle s'enlève, puis tiens le bouton 60 secondes.
Signes de vie : ventilateur, clavier éclairé, bips. Il tourne sans image : essaie un écran externe, puis Windows + Ctrl + Maj + B.
Ouvre : remets les barrettes, débranche la batterie interne et essaie sur chargeur.
Essaie sans disque : un disque ou un SSD mort peut bloquer le démarrage.
Aucun signe avec un bon chargeur : étages d'alimentation de la carte mère, voir la fiche suivante.

## portable-rails | Carte mère de portable : suivre les tensions
mots: carte mère portable laptop 19v 3v 5v rail bobine mosfet pwm court-circuit alimentation étage réparer ec
danger: Batterie et pile retirées avant toute soudure.
source: PNW Computers, étages d'alimentation | https://pnw-computers.github.io/IT-Manual/diagnostics/power_stages_diag/
À froid, bobine vers masse : lignes 3,3 V et 5 V en kΩ, mémoire 100 à 500 Ω, processeur 1 à 20 Ω. Ce dernier cas est normal.
Du 19 V vers la bobine : ouvert ou plusieurs MΩ. Entre 0 et 10 Ω, le MOSFET du haut est en court-circuit : ne branche surtout pas le chargeur, le 19 V irait au processeur.
Sous tension, dans l'ordre : 19 V, puis 3,3 V et 5 V permanents, puis lignes après le bouton, puis processeur.
0 V sur la bobine avec EN à 3,3 V : contrôleur ou MOSFET. EN à 0 V : la panne est avant, souvent le contrôleur du clavier (EC).
La tension monte puis retombe : protection, la charge est en court-circuit.
Oscilloscope sur le nœud de commutation : un créneau propre, entre 300 kHz et 1 MHz.
Remplacement : référence exacte pour les contrôleurs, et contrôle des résistances de grille.

## carte-graphique | Carte graphique : artefacts, pas d'image, code 43
mots: carte graphique gpu artefacts lignes couleurs pas d'image code 43 vram mémoire nvidia amd geforce radeon plante
source: PNW Computers, cartes graphiques | https://pnw-computers.github.io/IT-Manual/diagnostics/gpu_card_diagnostics/
source: Repair Wiki, cartes Nvidia Pascal | https://repair.wiki/w/Nvidia_Pascal_GPU_Diagnosing_Guide
D'abord : autre PC, autre câble, connecteurs d'alimentation, pilote réinstallé, poussière et pâte thermique.
À froid, vers la masse : 12 V et 3,3 V en kΩ. Moins de 50 à 100 Ω, court-circuit d'entrée : le PC peut refuser de démarrer.
Valeurs normalement basses : cœur 0,2 à 3 Ω, mémoire 20 à 120 Ω, PEX 10 à 80 Ω. La ligne 1,8 V dépasse 500 Ω.
Les tensions démarrent en chaîne : 5 V, 1,8 V, cœur, puis mémoire et PEX. La première absente montre la panne.
Artefacts : le plus souvent la mémoire. Les outils MATS (Nvidia) ou T-Script (AMD) désignent la puce.
Toutes les tensions présentes sans image : BIOS de la carte, puis puce.
Chauffer la carte au four n'est pas une réparation.

## iphone-charge | Téléphone qui ne charge pas
mots: téléphone iphone android samsung ne charge pas port charge câble connecteur batterie smartphone peluche
danger: Batterie gonflée ou écran qui se soulève : ne charge plus.
source: iFixit, iPhone qui ne charge pas | https://www.ifixit.com/Wiki/iPhone_Not_Charging
D'abord : redémarrage forcé, autre câble, autre chargeur, autre prise.
Port : éclaire l'intérieur. La peluche tassée empêche le câble d'entrer à fond. Retire-la téléphone éteint, avec un cure-dent ou une brosse douce, jamais avec du métal.
Testeur USB : 0 A accuse port, nappe ou batterie. Un courant normal sans montée du pourcentage accuse la batterie.
Réparation : la carte du port ou sa nappe se remplace sur beaucoup de modèles.
Port neuf sans effet : puce de charge sur la carte mère, travail de microsoudure.
Sauvegarde les données dès que le téléphone s'allume.

## tele-noire | Téléviseur : du son mais pas d'image
mots: télé téléviseur tv son pas d'image écran noir rétroéclairage led barre lampe torche t-con moniteur
danger: La carte d'alimentation porte du 220 V, et les barres de LED une tension continue élevée. Débranche avant d'ouvrir.
source: iFixit, télé avec son sans image | https://www.ifixit.com/Wiki/TV_Has_Sound_But_No_Picture
source: iFixit, rétroéclairage | https://www.ifixit.com/Wiki/TV_Backlight_Issue
Débranche 60 secondes, tiens le bouton 30 secondes, rebranche. Essaie une autre source et un autre câble.
Test de la lampe : dans le noir, éclaire l'écran de près. Tu devines l'image : la dalle marche, le rétroéclairage est mort.
Rétroéclairage : une seule LED coupée éteint souvent toute la barre, car elles sont en série. Remplace toutes les barres ensemble, les autres suivent.
Pas d'image même à la lampe : nappes entre carte principale et T-Con, puis T-Con, puis carte principale.
Lignes fines ou tache : la dalle, rarement rentable.
Pour éviter que ça revienne : baisse la luminosité, la chaleur tue les LED.
Solution de rechange : une carte d'alimentation ou T-Con d'occasion, de référence identique.

## tele-morte | Téléviseur ou moniteur qui clique ou ne s'allume pas
mots: télé téléviseur moniteur ne s'allume pas clique clignote voyant rouge veille condensateur alimentation redémarre
danger: Carte d'alimentation reliée au 220 V : débranche et décharge avant toute mesure.
source: RepairFAQ, alimentations à découpage | https://repairfaq.org/sam/smpsfaq.htm
source: iFixit, rétroéclairage | https://www.ifixit.com/Wiki/TV_Backlight_Issue
Voyant qui clignote et démarrage très lent : condensateurs électrolytiques du secondaire, à remplacer en groupe.
Petits clics répétés : l'alimentation se protège. Cherche une diode du secondaire en court-circuit, un rétroéclairage en court-circuit, ou une surcharge.
Aucune lumière : fusible, puis transistor de découpage et pont.
Voyant fixe mais pas d'allumage : tension de veille à contrôler, puis ordre de marche de la carte principale.
Allumage d'une seconde puis arrêt : souvent la protection du rétroéclairage.
