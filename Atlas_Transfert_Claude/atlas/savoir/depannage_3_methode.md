# Méthode de diagnostic et de réparation
domaine: depannage

## methode-diagnostic | Chercher une panne dans le bon ordre
mots: méthode diagnostic panne dépannage chercher ordre étapes ingénieur technicien réparer carte électronique logique recherche
source: PNW Computers, étages d'alimentation | https://pnw-computers.github.io/IT-Manual/diagnostics/power_stages_diag/
source: iFixit, trouver le problème | https://www.ifixit.com/News/98564/microsoldering-school-day-two-to-fix-the-problem-you-first-have-to-find-the-problem
1. Fais décrire : que se passe-t-il, depuis quand, après quoi (chute, eau, orage, réparation) ?
2. Écarte le simple : prise, câble, chargeur, télécommande, réglage, autre écran.
3. Débranche et regarde : trace noire, condensateur bombé, soudure cassée, corrosion, connecteur mal mis.
4. À froid, mesure la résistance des lignes d'alimentation vers la masse. Un court-circuit se cherche avant toute remise sous tension.
5. Sous tension, suis l'énergie dans l'ordre : entrée, veille, tensions principales, puis ordre de marche, horloge, reset.
6. La panne est entre le dernier point bon et le premier point mauvais. Une mesure doit départager deux hypothèses.
7. Répare la cause, pas seulement la pièce grillée. Remets sous tension avec un courant limité, puis essaie longtemps.
Note chaque mesure et compare avec une carte identique qui marche, ou avec le schéma.

## methode-court-circuit | Trouver un court-circuit sur une carte
mots: court-circuit trouver carte injection tension caméra thermique alcool isopropylique chauffe rail 0 ohm condensateur céramique
danger: Batterie retirée avant toute mesure. Une injection trop forte détruit le processeur.
source: iFixit, trouver le problème | https://www.ifixit.com/News/98564/microsoldering-school-day-two-to-fix-the-problem-you-first-have-to-find-the-problem
source: PNW Computers, étages d'alimentation | https://pnw-computers.github.io/IT-Manual/diagnostics/power_stages_diag/
Confirme : mode diode, rouge sur la masse, noir sur le point. 0 V indique un court-circuit, OL une ligne coupée. Compare avec une carte saine.
Attention aux faux courts-circuits : un cœur de processeur ou de carte graphique lit normalement 1 à 20 Ω, parfois moins.
Localise : injecte une tension basse avec une alimentation à courant limité. Ne dépasse jamais la tension normale de la ligne, ni 1 V sur une ligne basse tension.
Observe : la pièce qui chauffe se voit à la caméra thermique, ou là où l'alcool isopropylique sèche en premier.
Retire la pièce suspecte et remesure. Si le court-circuit reste, il est ailleurs sur la même ligne.
Souvent en cause : condensateur céramique, MOSFET, puce d'alimentation.

## methode-rien | L'appareil est complètement mort
mots: mort rien ne s'allume aucun signe de vie pas d'alimentation éteint démarre pas fusible
danger: Côté 220 V, appareil débranché et condensateur déchargé avant toute mesure.
source: Giangrandi, dépannage d'alimentations | https://giangrandi.org/electronics/smpsfix/smpsfix.shtml
source: RepairFAQ, alimentations à découpage | https://repairfaq.org/sam/smpsfaq.htm
Essaie la prise, le cordon et le chargeur avec un autre appareil. Contrôle ensuite le fusible en continuité.
Fusible coupé : ne le remplace pas tout de suite. Cherche la pièce en court-circuit : transistor de découpage, pont de diodes, varistance.
Fusible bon mais aucune sortie : résistance de démarrage coupée (souvent de forte valeur, vers 100 kΩ), thermistance d'entrée, puce de commande.
Sortie bonne mais appareil mort : la panne est sur la carte principale, ou l'ordre de marche n'arrive pas.
Ne monte jamais un fusible plus fort « pour essayer ».

## methode-intermittent | Panne qui va et vient
mots: intermittent aléatoire parfois coupe chaud froid faux contact soudure sèche fissure vibration tape
source: Techspray, bombe de froid | https://techspray.com/using-freeze-spray-to-diagnose-faulty-electronics
source: RepairFAQ, alimentations à découpage | https://repairfaq.org/sam/smpsfaq.htm
Provoque la panne : chauffe doucement une zone, refroidis-en une autre avec une bombe de froid, appuie légèrement avec un outil isolant, bouge les câbles un par un.
Lecture : si l'appareil repart quand tu refroidis une pièce, elle ou sa soudure est suspecte. Sur une carte givrée, la zone qui dégèle en premier est celle qui chauffe.
Où chercher : soudures des connecteurs, transformateurs, gros composants et pièces chaudes. Un anneau autour d'une patte signale une soudure fissurée.
Réparation : retire l'ancienne soudure, mets du flux et de la soudure neuve. Remplace le connecteur s'il a du jeu.
Sous 220 V, n'appuie pas et ne vaporise pas : fais ces essais seulement sur les parties en basse tension.

## methode-liquide | Appareil tombé dans l'eau ou qui a reçu un liquide
mots: eau liquide oxydation mouillé tombé café corrosion nettoyer alcool isopropylique riz dégât
danger: Ne touche pas un appareil mouillé encore branché. Batterie chaude ou gonflée : ne la manipule pas.
source: iFixit, dégâts des eaux | https://www.ifixit.com/Wiki/Electronics_Water_Damage
Tout de suite : coupe le courant au disjoncteur, éteins, retire la batterie si c'est possible. Ne charge pas et n'essaie pas de rallumer.
Pas de riz : il n'enlève pas les sels et les saletés qui rongent la carte.
Nettoyage : démonte entièrement, plonge la carte dans de l'alcool isopropylique à 90 % au moins, frotte doucement avec une brosse souple, surtout les connecteurs. Ni acétone, ni cétone.
Séchage : air froid ou lampe douce. Regarde sous les blindages et autour des petites pièces.
Ensuite : essaie avec une batterie neuve. Remplace une pièce à la fois : batterie, puis écran, puis carte.
Une carte rongée peut lâcher plus tard : sauvegarde tes données dès qu'elle remarche.

## methode-ampoule | Remettre une alimentation réparée sous tension sans tout griller
mots: ampoule série limiteur courant premier démarrage après réparation alimentation variac essai lampe
danger: Montage relié au 220 V, réservé à une personne formée. Lunettes de protection.
source: Giangrandi, dépannage d'alimentations | https://giangrandi.org/electronics/smpsfix/smpsfix.shtml
Principe : une ampoule à filament en série avec l'alimentation limite le courant s'il reste un court-circuit. Une ampoule LED ne convient pas.
Puissance : proche de celle de l'alimentation, environ 100 W. Prends-en une plus petite, par exemple 15 W, pour un petit bloc.
Lecture : un éclair bref puis presque éteinte, c'est bon signe. Allumée fort et sans baisser : court-circuit. Débranche, décharge, cherche encore.
Solution de rechange : teste d'abord la partie secondaire avec une alimentation de laboratoire à courant limité.

## methode-soudure | Températures de soudage et de réparation
mots: souder dessouder fer température plomb sans plomb air chaud qfn bga cms flux station préchauffage étain
danger: Aère : les fumées de flux irritent. Retire la batterie avant de chauffer une carte.
source: LCSC, points de fusion | https://www.lcsc.com/blog/solder-melting-point-guide/
source: JLCPCB, réparation des CMS | https://www.jlcpcb.com/blog/smd-rework-guide
Fusion : étain-plomb 63/37 à 183 °C, sans plomb SAC305 de 217 à 220 °C, étain-bismuth dès 138 °C mais plus cassant.
Fer : 300 à 330 °C avec plomb, 340 à 370 °C sans plomb.
Air chaud : 280 à 360 °C avec plomb, 320 à 400 °C sans plomb. Débit à 40 ou 50 %, 30 % pour les pièces 0402.
Grosse carte ou QFN : préchauffe le dessous entre 80 et 150 °C. Au-delà de 400 °C, la carte s'abîme.
Geste : beaucoup de flux, petits cercles, et n'arrache jamais. Si la pièce ne bouge pas après 20 à 30 secondes, ajoute du flux ou de la chaleur.
Puce à remettre : nettoie les pastilles, aligne le point du boîtier avec le repère de la carte, puis cherche les ponts de soudure à la loupe.

## methode-schema | Réparer sans schéma
mots: schéma introuvable boardview référence composant marquage code smd identifier puce datasheet sans documentation
source: PNW Computers, étages d'alimentation | https://pnw-computers.github.io/IT-Manual/diagnostics/power_stages_diag/
source: iFixit, trouver le problème | https://www.ifixit.com/News/98564/microsoldering-school-day-two-to-fix-the-problem-you-first-have-to-find-the-problem
Note la référence de la carte (pas celle de l'appareil) et cherche-la avec « schematic » ou « boardview ». Badcaps est un bon point de départ.
Lis le marquage des puces et ouvre leur fiche technique : le montage type du fabricant ressemble souvent à celui de la carte.
Repère toi-même : masse, entrée, bobines (chaque bobine est la sortie d'une alimentation), broche d'activation (EN).
Compare en mode diode avec une carte identique saine, broche par broche.
Le composant est illisible ? Regarde s'il existe en double sur la carte, ou sur une photo nette de la même révision.
