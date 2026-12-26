# Concevoir une alimentation
domaine: conception

## conc-regulateur-lineaire | Choisir un régulateur linéaire et calculer sa chaleur
mots: régulateur, linéaire, 7805, ldo, chaleur, dissipation, chute, alimentation 5v
pieces: regulateur_5v regulateur_9v regulateur_12v regulateur_3v3 regulateur_reglable
source: ST, série L78M | https://intranet.ee.ucl.ac.uk/facilities/teaching-lab/l78m05_regulator.pdf
source: Datasheet AMS1117 | https://files.waveshare.com/upload/b/b8/AMS1117-datasheet.pdf
Un régulateur linéaire transforme en chaleur toute la tension en trop : puissance = (tension d'entrée − tension de sortie) × courant. Exemple : de 12 V à 5 V sous 0,5 A, il chauffe de 3,5 W, ce qui impose un radiateur ou un convertisseur à découpage. L'échauffement vaut puissance × résistance thermique : un AMS1117 en SOT-223 est donné à 90 °C/W, donc 5 V vers 3,3 V sous 0,5 A donne 0,85 W et environ 76 °C de plus que l'air. L'entrée doit dépasser la sortie d'environ 2 V pour un L78M05 et de 1,3 V pour un AMS1117. Au-delà de 1 W environ, passe à un convertisseur à découpage. Vérifie toujours le calcul avec la tension d'entrée la plus haute et le courant le plus fort.

## conc-ams1117 | AMS1117 : limites et condensateurs
mots: ams1117, 1117, 3.3v, 3v3, ldo, condensateur, tantale
pieces: regulateur_3v3
source: Datasheet AMS1117 | https://files.waveshare.com/upload/b/b8/AMS1117-datasheet.pdf
L'AMS1117 accepte 15 V au maximum en entrée et 800 mA en sortie, avec une chute de 1,3 V. Depuis 5 V il reste assez de marge pour 3,3 V. Depuis une pile lithium de 3,7 V, il ne convient pas : il lui faudrait au moins 4,6 V. La notice demande 22 µF au tantale en sortie pour rester stable. La version réglable suit Vsortie = 1,25 × (1 + R2/R1) et a besoin d'environ 10 mA de charge minimale. Son boîtier s'évacue par le cuivre de la languette : donne-lui une large plage.

## conc-7805 | 7805 et L78M05 : montage sûr
mots: 7805, 78m05, 7812, régulateur 5v, condensateur
pieces: regulateur_5v regulateur_9v regulateur_12v
source: ST, série L78M | https://intranet.ee.ucl.ac.uk/facilities/teaching-lab/l78m05_regulator.pdf
Un L78M05 accepte jusqu'à 35 V en entrée et fournit 0,5 A. Il lui faut 2 V de plus que sa sortie : au moins 7 V pour obtenir 5 V. Place 0,33 µF à l'entrée et 0,1 µF à la sortie, collés aux broches. La limite réelle est la chaleur, pas la tension : avec 24 V en entrée et 0,2 A, il dissipe déjà 3,8 W. Pour alimenter une carte de 5 V à partir de 5 V, n'utilise pas de 7805 : il manque la marge.

## conc-decoupage | Convertisseur à découpage : tracé de la boucle
mots: buck, découpage, step-down, convertisseur, inductance, dc-dc, boost
pieces: inductance diode_schottky
source: TI SNVA021, tracé des alimentations à découpage | https://edgeworker.ti.com/lit/pdf/snva021
Dans un convertisseur à découpage, la boucle où le courant est haché doit être la plus petite possible. Colle le condensateur d'entrée contre les broches VIN et masse de la puce. Compte environ 0,38 mm de piste par ampère au minimum (15 millièmes de pouce) et préfère des plages de cuivre. Prévois un trou traversant par tranche de 200 mA quand un fort courant change de face. La piste de mesure de la sortie passe loin de l'inductance et de sa diode. Pour un premier projet, un module tout fait évite les erreurs de tracé.

## conc-polarite | Protéger contre l'inversion de polarité
mots: inversion, polarité, protection, branchement à l'envers, diode série, mosfet p
pieces: diode_schottky mosfet_p bornier_2
source: TI SLVA139, protection contre l'inversion | https://ti.com/lit/pdf/SLVA139
Une diode en série avec le + suffit pour les petits courants, mais elle fait perdre environ 0,6 V, et moins avec une Schottky. Elle chauffe aussi : 0,6 V sous 1 A donne 0,6 W. Un MOSFET P sur le + perd beaucoup moins : sa perte vaut RDS(on) × courant. Il se monte avec sa diode interne dans le sens du courant : drain du côté de l'entrée, source du côté de la carte, grille à la masse par une résistance. Au-dessus de la tension de grille permise, ajoute une Zener entre source et grille. Marque toujours + et − sur la sérigraphie du bornier.

## conc-fusible | Choisir un fusible
mots: fusible, surintensité, court-circuit, protection, pptc, calibre
pieces: fusible
source: Littelfuse, guide de choix des fusibles | https://info.littelfuse.com/hubfs/Fuseology%20Design%20Guide.pdf
À 25 °C, ne fais pas passer en continu plus de 75 % du calibre : pour 0,75 A, prends 1 A. À chaud, il faut baisser encore : le guide donne environ 80 % pour un fusible temporisé à 75 °C. Sa tension doit être au moins celle du circuit et son pouvoir de coupure au moins le courant de court-circuit possible. Pour des pointes répétées, garde leur énergie I²t sous 20 % environ de celle qui fait fondre le fusible. Place-le juste après le connecteur d'entrée, avant tout le reste. Un fusible protège les fils contre le feu, il ne protège pas une puce contre une surtension.

## conc-surtension | Protéger une entrée avec une diode TVS
mots: tvs, surtension, esd, foudre, protection entrée, décharge électrostatique
pieces: diode_zener bornier_2 usb_c
source: ROHM, choix et usage des diodes TVS | https://fscdn.rohm.com/en/products/databook/applinote/discrete/diodes/selection_method_and_usage_of_tvs_diodes_an-e.pdf
Choisis une TVS dont la tension de travail (VRWM) dépasse la plus haute tension normale de la ligne. Vérifie ensuite que sa tension d'écrêtage reste sous la limite des puces à protéger. Sur une ligne de données, sa capacité compte : au plus 1,5 pF environ pour l'USB 2.0 et 8 pF pour l'I2C. Prends un modèle unidirectionnel pour une alimentation continue, bidirectionnel pour un signal qui passe sous zéro. Place-la collée au connecteur, avant le reste du circuit, avec un retour court à la masse. Une TVS absorbe une impulsion brève : une surtension permanente la détruit.

## conc-usb-c-5v | Prendre 5 V sur une prise USB-C
mots: usb-c, usb c, type-c, cc1, cc2, 5.1k, 5k1, charge
pieces: usb_c
source: PCBWay, pourquoi 5,1 kΩ en USB-C | https://www.pcbway.com/blog/PCB_Design_Layout/USB_Type_C_Pinout_Why_Are_5_1K_Pull_Down_Resistors_Needed_7037c2b7.html
Une carte qui se fait alimenter par USB-C a besoin de deux résistances de 5,1 kΩ : une entre CC1 et la masse, l'autre entre CC2 et la masse. Ne relie jamais CC1 et CC2 ensemble sur une seule résistance. Sans elles, un chargeur USB-C vers USB-C ne donne aucun courant, alors qu'un ancien câble USB-A semble marcher. Relie toutes les broches VBUS entre elles et toutes les broches de masse entre elles. Ajoute un fusible et une protection contre les décharges près de la prise. Pour plus que 5 V, il faut une puce qui négocie la puissance.

## conc-batterie-lithium | Charger une batterie lithium
mots: batterie, lithium, li-ion, lipo, 18650, tp4056, charge, accu
source: Battery University BU-409 | https://batteryuniversity.com/article/bu-409-charging-lithium-ion
source: Battery University BU-410, températures | https://batteryuniversity.com/article/bu-410-charging-at-high-and-low-temperatures
source: Datasheet TP4056 | https://www.mikrocontroller.net/attachment/273612/TP4056.pdf
danger: Une batterie lithium percée, surchargée ou en court-circuit peut prendre feu. Utilise une cellule avec protection, une puce de charge prévue pour elle, et ne la charge jamais sans surveillance au premier essai.
Une cellule lithium-ion classique se charge à 4,20 V, à 50 mV près. Une cellule LiFePO4 s'arrête à 3,65 V : ne mélange pas les chargeurs. Compte un courant de charge de 0,8 fois la capacité au plus : 1,6 A pour 2 000 mAh. La charge s'arrête quand le courant tombe à 3 à 5 % de la capacité, sans charge d'entretien. Ne charge pas une cellule sous 0 °C ni au-dessus de 45 °C. Un TP4056 fournit 1 A au maximum, réglé par une résistance, et ne supporte pas plus de 8 V à son entrée. Il ne remplace pas la protection contre la décharge profonde et le court-circuit.

## conc-autonomie | Calculer l'autonomie sur batterie
mots: autonomie, veille, deep sleep, consommation, batterie, mah, courant moyen
pieces: esp32 esp32c3 esp32s3
source: JLCPCB, consommation de l'ESP32 | https://jlcpcb.com/blog/esp32-power-consumption-explained
Autonomie en heures = capacité utile en mAh ÷ courant moyen en mA. Le courant moyen se calcule sur un cycle complet, réveil et veille. Exemple : réveil de 3 s à 120 mA toutes les 10 minutes et veille à 15 µA donnent 0,615 mA de moyenne, donc environ 108 jours sur 1 600 mAh. Un ESP32 monte à 240 mA en émission Wi-Fi et descend à 10 à 150 µA en veille profonde. Le régulateur peut tout gâcher : un AMS1117 consomme environ 5 mA à lui seul, un régulateur à faible courant de repos quelques µA. Une carte de développement garde souvent plusieurs mA en veille à cause de sa LED et de sa puce USB.

## conc-deux-sources | Deux alimentations sur la même carte
mots: double alimentation, usb et batterie, deux sources, vsys, oring, schottky
pieces: diode_schottky mosfet_p raspberry_pico raspberry_pico_w
source: Raspberry Pi, datasheet du Pico | https://pip-assets.raspberrypi.com/categories/610-raspberry-pi-pico/documents/RP-008307-DS-3-pico-datasheet.pdf
Ne relie jamais directement deux sources : la plus forte pousserait du courant dans l'autre. Mets une diode Schottky en série avec chaque source, la barre vers la carte. Sur un Pico, la seconde source arrive sur VSYS à travers une Schottky ou un MOSFET P, comme le montre sa notice. VSYS accepte de 1,8 à 5,5 V. Pour perdre moins de tension, le MOSFET P est préférable à la diode. Sur les autres cartes, vérifie si la broche 5 V est déjà reliée au port USB.

## conc-decouplage | Découplage : un condensateur par puce
mots: découplage, bypass, 100nf, condensateur, parasite, alimentation puce
pieces: condensateur condensateur_polarise
source: Analog Devices, masse et découplage | https://ez.analog.com/adiacademy/university-program/a/studentzone-articles/SA1022/grounding-and-decoupling-learn-basics-now-and-save-yourself-much-grief-later-part-2-decoupling
Chaque puce reçoit un condensateur céramique de 10 à 100 nF collé à ses broches d'alimentation. 100 nF par broche d'alimentation est la valeur la plus courante. Ajoute une réserve de 1 à 100 µF par zone de la carte. Le chemin doit être court des deux côtés : vers la broche et vers la masse, par un trou traversant tout proche du plan de masse. Un condensateur de 100 nF placé à 5 cm ne sert presque plus à rien. Suis d'abord les valeurs de la notice de la puce.

## conc-ceramique-tension | Un condensateur céramique perd sa valeur sous tension
mots: mlcc, céramique, x7r, x5r, c0g, y5v, perte de capacité, tension
pieces: condensateur
source: Würth ANP062, perte de capacité des MLCC | https://www.we-online.com/components/media/o156393v410%20ANP062a%20EN.pdf
Un condensateur céramique X7R ou X5R perd une grande part de sa valeur quand on lui applique une tension continue. Exemple mesuré : un 2,2 µF 25 V X7R en boîtier 0805 perd 69 % à sa tension maximale. Un 47 µF 6,3 V X5R peut en perdre 80 %. Choisis donc une tension au moins double de celle du circuit, ou un boîtier plus grand. Les modèles C0G gardent leur valeur : prends-les pour un filtre précis, une horloge ou un quartz. La lettre X7R ne garantit que ±15 % selon la température, pas selon la tension.

## conc-electrolytique | Condensateur électrolytique : durée de vie et sens
mots: électrolytique, chimique, durée de vie, polarité, réservoir, gonflé
pieces: condensateur_polarise
source: Nippon Chemi-Con, notice technique | https://www.chemi-con.co.jp/products/relatedfiles/capacitor/catalog/al-technote-e.pdf
La durée de vie d'un condensateur électrolytique est divisée par deux environ pour chaque tranche de 10 °C en plus. Éloigne-le donc du régulateur, du radiateur et des résistances de puissance. Le courant ondulé le chauffe aussi : prends un modèle dont le courant admis dépasse celui du circuit. À l'envers, 1 V suffit pour l'abîmer et 2 à 3 V réduisent sa durée de vie. Jamais de tension alternative dessus. Garde de la marge en tension : 16 V ou 25 V pour un circuit de 12 V, 10 V ou 16 V pour 5 V.

## conc-appel-courant | Appel de courant à l'allumage
mots: appel de courant, inrush, démarrage, gros condensateur, interrupteur, chute de tension
pieces: condensateur_polarise mosfet_p
source: TI SLVA716, interrupteur de charge | https://ti.com/lit/slva716
Un condensateur vide se comporte un instant comme un court-circuit. Son courant vaut capacité × vitesse de montée de la tension : I = C × dV/dt. TI a mesuré plus de 2 A avec seulement 4,7 µF branchés d'un coup. Avec 1 000 µF, une petite alimentation peut s'écrouler et la carte redémarrer. Un MOSFET P avec une résistance de grille d'environ 20 kΩ allume la charge en douceur. Une résistance de 10 kΩ entre grille et source le garde bien éteint au repos.
