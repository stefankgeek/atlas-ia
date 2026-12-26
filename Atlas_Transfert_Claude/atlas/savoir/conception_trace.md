# Tracer, fabriquer et essayer une carte
domaine: conception

## conc-largeur-piste | Largeur des pistes selon le courant
mots: largeur, piste, courant, ampère, ipc-2221, cuivre, échauffement
source: NextPCB, calcul IPC-2221 | https://www.nextpcb.com/blog/pcb-trace-width-calculator-ipc-2221-guide
source: Altium, limites du calcul | https://resources.altium.com/p/ipc-2221-calculator-pcb-trace-current-and-heating
Avec du cuivre courant de 35 µm, sur une face extérieure et pour 10 °C d'échauffement, il faut 0,3 mm pour 1 A, 0,8 mm pour 2 A, 1,4 mm pour 3 A, 2,8 mm pour 5 A et 7,2 mm pour 10 A. Dans une couche intérieure, compte 2,6 fois plus large. La formule est I = 0,048 × ΔT^0,44 × A^0,725, avec A en millièmes de pouce carrés. Elle est prudente quand la carte a des plans de cuivre. Pour une alimentation, 1 mm ou plus est un bon réflexe dès que la place le permet. Au-delà de 5 A, utilise des plages de cuivre plutôt que des pistes.

## conc-chute-piste | Tension perdue dans une piste
mots: chute de tension, résistance piste, longue piste, cuivre
source: NextPCB, calcul IPC-2221 | https://www.nextpcb.com/blog/pcb-trace-width-calculator-ipc-2221-guide
Une piste de cuivre de 35 µm a une résistance d'environ 0,5 mΩ par carré. Compte les carrés : longueur ÷ largeur. Exemple : 100 mm de long et 1 mm de large font 100 carrés, donc 0,05 Ω ; sous 2 A, on perd 0,1 V à l'aller et autant au retour si la masse est aussi fine. Une piste de 0,25 mm sur la même longueur perd quatre fois plus. Mesure donc la tension au bout de la ligne, près de la charge. Pour un régulateur, prends la mesure de sortie à l'endroit qui compte.

## conc-masse | Plan de masse : la règle la plus utile
mots: masse, ground, plan de masse, gnd, retour, boucle
source: Analog Devices, cartes mixtes | https://www.analog.com/en/resources/analog-dialogue/articles/what-are-the-basic-guidelines-for-layout-design-of-mixed-signal-pcbs.html
source: TI, tracé des pilotes de moteur | https://ti.com/document-viewer/lit/html/SLVA959B/GUID-B85FA49F-3BCD-4023-A98F-89F0ED3EAD8F
Sur une carte à deux faces, remplis une face entière de masse et garde-la la moins coupée possible. Le courant revient toujours par la masse : une fente l'oblige à un détour, et ce détour devient une antenne. Ne fais donc pas passer une longue piste au milieu du plan. Pour un petit montage avec capteurs et logique, un seul plan commun vaut mieux que deux masses séparées. Range la carte par zones : puissance près de l'entrée, logique au milieu, mesures loin des moteurs. Relie chaque composant à la masse par une piste très courte et un trou.

## conc-emc | Réduire les parasites d'une carte à deux faces
mots: parasites, cem, emc, emi, rayonnement, blindage
source: TI SZZA009, moins de parasites | https://ti.com/lit/pdf/SZZA009
Fais passer l'alimentation et la masse l'une au-dessus de l'autre. Mets une résistance de 50 à 100 Ω en série près de la sortie pour les signaux rapides qui quittent la carte. Une perle de ferrite se met sur le +, jamais sur la masse. Garde les signaux bruyants loin du bord et des connecteurs. Dans un câble, prévois au moins une masse pour neuf signaux, et une pour quatre au-delà de 30 cm. Tiens les autres circuits à 2,5 cm du quartz. Donne un niveau fixe à chaque entrée inutilisée.

## conc-analogique | Protéger une mesure analogique
mots: analogique, bruit, mesure, capteur, avcc, filtre
pieces: ampli_op thermistance photoresistance
source: Analog Devices, cartes mixtes | https://www.analog.com/en/resources/analog-dialogue/articles/what-are-the-basic-guidelines-for-layout-design-of-mixed-signal-pcbs.html
Place le capteur et son amplificateur loin du convertisseur à découpage, des moteurs et de l'antenne. Garde les pistes de mesure courtes et au-dessus de la masse. Colle 10 à 100 nF à chaque puce et mets 10 à 100 µF à moins de 2,5 cm. Un filtre de 1 kΩ et 100 nF avant l'entrée coupe les parasites au-dessus de 1,6 kHz. Aucun courant fort ne doit passer par la masse du capteur : son retour va directement à l'entrée d'alimentation. Dans le programme, fais la moyenne de plusieurs lectures.

## conc-thermique | Évacuer la chaleur par le cuivre
mots: chaleur, thermique, radiateur, via thermique, plage, dissipation
pieces: regulateur_3v3 mosfet_n pont_h
source: TI SNVA419, chaleur et cuivre | https://ti.com/lit/snva419
source: TI SLYT724, trous thermiques | https://ti.com/lit/pdf/SLYT724
Température de la puce = température de l'air + puissance × résistance thermique. Sans radiateur, compte environ 15 cm² de carte cuivrée sur deux faces par watt pour 40 °C d'échauffement. Sous un boîtier à plage thermique, mets une grille de trous de 0,3 mm espacés de 1 à 1,2 mm, reliés au plan de masse. Les premiers trous comptent le plus : passer de zéro à trois aide bien plus que passer de trois à six. Relie les broches de puissance à de larges plages, pas à de fines pistes. Prévois 2 fois plus d'épaisseur de cuivre au-dessus de 3 W environ.

## conc-fabrication | Règles de fabrication courantes
mots: jlcpcb, fabrication, largeur minimum, perçage, via, isolement, règles
source: JLCPCB, capacités | https://jlcpcb.com/capabilities/Capabilities
JLCPCB annonce des pistes et des écarts de 0,10 mm au minimum, mais dessine en 0,2 mm ou plus quand tu peux : la carte est plus sûre et plus facile à souder. Prévois des trous traversants de 0,3 mm avec un anneau de cuivre large. Garde 0,2 mm entre le cuivre et le bord, et 0,4 mm si les cartes sont séparées par une rainure. Laisse au moins 0,45 mm entre deux trous. Le texte de la sérigraphie fait au moins 1 mm de haut avec des traits de 0,15 mm. Les limites changent selon l'usine : vérifie sa page avant de commander.

## conc-placement | Placer les composants dans le bon ordre
mots: placement, composants, connecteurs, trous de fixation, ordre
pieces: fixation
source: Liste de contrôle Embedded Systems Design | https://embedded-systems-design.github.io/pcb-design-checklist
Commence par ce que la boîte impose : trous de fixation, connecteurs, boutons, écran, antenne. Place ensuite l'alimentation près de son connecteur, puis la carte ou la puce principale, puis chaque condensateur collé à sa puce. Regroupe les composants d'une même fonction. Garde de la place autour des trous de fixation pour la tête de vis. Mets le connecteur de programmation près du microcontrôleur. Pour souder à la main, choisis des boîtiers 0805 ou plus grands. Un bon placement rend les pistes courtes, et il compte plus que le tracé lui-même.

## conc-points-de-test | Prévoir les essais dès le dessin
mots: point de test, test point, débogage, mesurer, sonde
pieces: connecteur_2 connecteur_4 led
source: JLCPCB, points de test | https://jlcpcb.com/blog/pcb-test-points-and-smart-dft
Ajoute une pastille de test ronde de 1 mm sur chaque alimentation, la masse et les signaux importants. Pour l'alimentation, 1,5 à 2 mm est plus pratique. Espace-les de 2,54 mm si possible et écris leur nom à côté. Mets une boucle ou une broche de masse pour accrocher la pince de l'oscilloscope. Une LED sur le 3,3 V et une LED commandée par le programme font gagner des heures. Une résistance de 0 Ω ou un cavalier en série avec une alimentation permet de couper une zone et d'en mesurer le courant.

## conc-verifier-avant-commande | Vérifier avant de commander la carte
mots: vérifier, commande, checklist, relecture, erreur, gerber
source: Liste de contrôle Embedded Systems Design | https://embedded-systems-design.github.io/pcb-design-checklist
Relis d'abord les contrôles du schéma et de la carte : aucune erreur ne doit rester. Compare le brochage de chaque transistor, régulateur et connecteur avec la notice de la pièce que tu achètes vraiment. Imprime la carte à l'échelle 1 sur papier et pose les composants dessus. Vérifie que chaque puce a son condensateur, chaque bobine sa diode et chaque entrée un niveau au repos. Vérifie le sens du bornier, de l'USB et des condensateurs polarisés. Regarde enfin les fichiers Gerber dans le visualiseur du fabricant : contour, perçages, textes à l'endroit.

## conc-premiere-mise-sous-tension | Première mise sous tension
mots: premier essai, mise sous tension, alimentation de laboratoire, court-circuit, limite de courant
source: Altium, allumer une carte neuve | https://resources.altium.com/p/expert-tips-safely-powering-your-new-pcb-first-time
danger: Fais cet essai avec une alimentation basse tension limitée en courant, jamais avec une batterie lithium ni avec le secteur.
Avant tout, mesure à l'ohmmètre entre chaque alimentation et la masse : une valeur proche de zéro signale un court-circuit. Règle ensuite l'alimentation à la bonne tension et limite le courant à 50 ou 100 mA, ou à 30 % de plus que ton estimation. Si la tension tombe vers zéro et que le courant bute, coupe tout de suite. Cherche alors la pièce qui chauffe. Si tout va bien, mesure chaque alimentation avant de poser les puces chères ou les modules. Essaie enfin une fonction à la fois, puis augmente la limite de courant.

## conc-methode | La méthode d'un ingénieur, étape par étape
mots: méthode, concevoir, étapes, projet, cahier des charges, commencer
source: Liste de contrôle Embedded Systems Design | https://embedded-systems-design.github.io/pcb-design-checklist
Écris ce que la carte doit faire, sa tension d'entrée et chaque charge avec son courant. Fais la somme des courants par tension, ajoute 30 à 50 % de marge, puis choisis l'alimentation et calcule sa chaleur. Choisis les pièces et lis leurs limites absolues, leur schéma conseillé et leur brochage. Essaie la partie incertaine sur une plaque d'essai ou en simulation. Dessine le schéma, contrôle-le, puis place et trace. Une simulation juste ne prouve pas que la vraie carte marchera : prévois des points de test et une deuxième version.

## conc-budget-courant | Faire le bilan des courants
mots: bilan, consommation, courant total, alimentation, dimensionner
source: Universal Solder, une carte qui redémarre | https://www.universal-solder.ca/troubleshooting-arduino-resets-randomly/
source: JLCPCB, consommation de l'ESP32 | https://jlcpcb.com/blog/esp32-power-consumption-explained
Additionne les courants de pointe, pas les moyennes. Repères : ESP32 en Wi-Fi 240 mA, LED ordinaire 5 à 20 mA, relais de 5 V environ 70 mA, LED adressable jusqu'à 60 mA, petit servomoteur plusieurs centaines de mA. Un moteur bloqué tire plusieurs fois son courant normal. Ajoute 30 à 50 % de marge. Un port USB ancien ne garantit que 500 mA. Sépare les charges fortes de l'électronique : même masse, mais une arrivée à elles. Une carte qui redémarre quand un moteur part a presque toujours une alimentation trop faible.
