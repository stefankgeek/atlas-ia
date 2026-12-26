# Choisir et calculer les composants
domaine: conception

## conc-led-resistance | Calculer la résistance d'une LED
mots: led, résistance, série, calcul, 330, 220, luminosité, courant led
pieces: led resistance
source: Conrad, résistance série d'une LED | https://www.conrad.com/en/guides/craft/calculate-led-series-resistor.html
Résistance = (tension d'alimentation − tension de la LED) ÷ courant. Tensions courantes : rouge 1,8 V, jaune 2,0 V, verte 2,2 V, bleue ou blanche jusqu'à 3,6 V ; la notice de la LED fait foi. Exemple : rouge sur 5 V à 10 mA, (5 − 1,8) ÷ 0,01 = 320 Ω, donc 330 Ω. Sur 3,3 V, une bleue ou une blanche brille peu ou pas : alimente-la en 5 V par un transistor. Une LED moderne se voit très bien à 2 à 5 mA. Sur 12 V à 20 mA avec une LED de 2,2 V, la résistance fait 490 Ω et dissipe 0,2 W : prends un modèle de 0,25 W ou plus.

## conc-led-plusieurs | Plusieurs LED : série ou parallèle
mots: plusieurs led, série, parallèle, ruban, guirlande
pieces: led resistance
source: Conrad, résistance série d'une LED | https://www.conrad.com/en/guides/craft/calculate-led-series-resistor.html
En parallèle, donne une résistance à chaque LED. Avec une seule résistance commune, les LED se partagent mal le courant, et si l'une s'ouvre les autres reçoivent trop. En série, une seule résistance suffit : ses volts sont ce qui reste après avoir retiré la tension de toutes les LED. Exemple sur 12 V avec trois LED de 2,2 V à 20 mA : (12 − 6,6) ÷ 0,02 = 270 Ω. La série consomme moins, mais si une LED s'ouvre, toutes s'éteignent. Garde au moins 1 à 2 V sur la résistance pour un courant stable.

## conc-resistance-puissance | Puissance d'une résistance
mots: puissance résistance, watt, 0805, quart de watt, chauffe
pieces: resistance
source: Conrad, formules de puissance | https://www.conrad.com/en/guides/craft/calculate-led-series-resistor.html
La puissance se calcule de trois façons : P = U × I, P = I² × R ou P = U² ÷ R. Garde une marge de deux : pour 0,12 W calculés, prends 0,25 W. Exemple : 100 Ω sous 5 V dissipe 0,25 W, il faut donc au moins 0,5 W. Exemple : 10 kΩ sous 12 V dissipe 0,014 W, n'importe quel petit boîtier convient. La puissance d'un petit boîtier à souder à plat dépend de sa taille : lis la notice, et éloigne une résistance chaude des condensateurs chimiques et des capteurs.

## conc-transistor-saturation | Commander une charge avec un transistor NPN
mots: transistor, npn, base, saturation, bc547, 2n2222, résistance de base
pieces: transistor_npn darlington_npn
source: DigiKey, saturation d'un transistor | https://forum.digikey.com/t/digital-switching-transistor-saturation-and-forced-beta/37293
Pour qu'un transistor serve d'interrupteur, donne à sa base un dixième du courant de la charge, sans compter sur son gain. Résistance de base = (tension de la broche − 0,7 V) ÷ courant de base. Exemple en 3,3 V pour 50 mA : base 5 mA, (3,3 − 0,7) ÷ 0,005 = 520 Ω, donc 470 Ω. Pour 200 mA il faudrait 20 mA de base : c'est trop pour la plupart des broches, prends plutôt un MOSFET. La charge se place entre le + et le collecteur, l'émetteur à la masse. Ajoute 10 kΩ entre base et masse pour qu'il reste éteint au démarrage.

## conc-bc547-2n2222 | BC547 ou 2N2222 : limites et brochage
mots: bc547, 2n2222, p2n2222a, courant maximum, brochage, transistor
pieces: transistor_npn
source: onsemi, BC546 à BC548 | https://www.onsemi.com/pdf/datasheet/bc546-d.pdf
source: onsemi, P2N2222A | https://www.onsemi.com/pdf/datasheet/p2n2222a-d.pdf
Un BC547 supporte 45 V et 100 mA en continu : il convient à une LED, pas à un moteur. Un P2N2222A supporte 40 V et 600 mA, avec 0,3 V de perte au plus à 150 mA et jusqu'à 1 V à 500 mA. Tous deux chauffent de 200 °C par watt sans radiateur. Le brochage change selon le fabricant et la lettre du nom : le P2N2222A d'onsemi est collecteur, base, émetteur, vu face plate. Vérifie donc la notice exacte de ta pièce avant de fabriquer la carte. C'est une des erreurs les plus fréquentes sur un premier circuit.

## conc-mosfet-logique | Choisir un MOSFET commandé par une carte
mots: mosfet, logic level, irlz44n, irf520, grille, vgs, rds
pieces: mosfet_n mosfet_n_petit
source: Infineon, IRLZ44N | https://www.infineon.com/assets/row/public/documents/24/49/infineon-irlz44npbf-datasheet-en.pdf
La tension de seuil d'un MOSFET n'est pas la tension qui l'ouvre bien : c'est celle où il commence à peine à conduire. Lis la ligne RDS(on) et la tension de grille à laquelle elle est garantie. L'IRLZ44N est garanti à 0,025 Ω sous 5 V et à 0,035 Ω sous 4 V, mais rien n'est promis à 3,3 V. Pour un ESP32, un Pico ou un Raspberry Pi, choisis un modèle garanti à 2,5 V ou 3,3 V. Sa chaleur vaut RDS(on) × courant² : 0,025 Ω sous 3 A donne 0,23 W, soit environ 14 °C de plus à 62 °C/W. Un IRF520 ou un IRF540 demande 10 V sur la grille : évite-les avec une carte.

## conc-mosfet-montage | Montage sûr d'un MOSFET N
mots: mosfet, grille, résistance de grille, 100k, pull-down, charge
pieces: mosfet_n mosfet_n_petit
source: DigiKey, relais et MOSFET | https://forum.digikey.com/t/how-to-interface-a-microcontroller-with-a-relay-using-a-mosfet/41470
Source à la masse, drain vers le − de la charge, + de la charge à l'alimentation. Mets de 100 Ω à 1 kΩ entre la broche de la carte et la grille. Mets 100 kΩ entre la commande et la masse : sans elle, la grille flotte au démarrage et la charge peut s'allumer toute seule. Avec une bobine ou un moteur, ajoute une diode en parallèle, la barre vers le +. Les masses de la carte et de l'alimentation de la charge doivent être reliées. Pour un découpage rapide, baisse la résistance de grille, sinon le MOSFET chauffe.

## conc-interrupteur-plus | Couper le + d'une charge avec un MOSFET P
mots: high side, mosfet p, couper le plus, interrupteur côté haut, load switch
pieces: mosfet_p transistor_npn
source: TI SLVA716, interrupteur de charge | https://ti.com/lit/slva716
Un MOSFET P coupe le + : source vers l'alimentation, drain vers la charge. Une résistance de 10 kΩ entre grille et source le garde éteint. Un petit NPN ou MOSFET N tire la grille à la masse pour l'allumer. Ne relie jamais directement une broche de 3,3 V à la grille quand la charge est en 12 V : la grille resterait vers 12 V, la broche serait détruite et la charge ne s'éteindrait pas. Vérifie la tension grille-source permise : au-dessus, ajoute une Zener. Pour un simple moteur ou un ruban, couper la masse avec un MOSFET N est plus facile.

## conc-relais | Commander un relais
mots: relais, bobine, diode de roue libre, 1n4007, 1n4148
pieces: relais transistor_npn diode diode_signal uln2003
source: DigiKey, relais et MOSFET | https://forum.digikey.com/t/how-to-interface-a-microcontroller-with-a-relay-using-a-mosfet/41470
source: TE, protection de bobine et vie du relais | https://www.te.com/fr/products/relays-and-contactors/relays/intersection/coil-suppression-relay-life.html
Une broche ne peut pas alimenter la bobine d'un relais : passe par un transistor, un MOSFET ou un ULN2003. Courant de la bobine = tension ÷ résistance de la bobine : 5 V sur 70 Ω donne 71 mA. Une diode en parallèle, la barre vers le +, absorbe la pointe de tension à la coupure. Cette diode seule ralentit l'ouverture et use un peu les contacts : pour une charge difficile, TE conseille d'ajouter une Zener en série avec elle. Alimente les bobines avant le régulateur de la carte, pas depuis la broche 3,3 V. Atlas ne relie jamais les contacts d'un relais au secteur.

## conc-uln2003 | ULN2003 : sept sorties prêtes à l'emploi
mots: uln2003, darlington, moteur pas à pas, relais multiples
pieces: uln2003
source: onsemi, ULN2003A | https://www.onsemi.com/pdf/datasheet/uln2003a-d.pdf
Un ULN2003A contient sept transistors avec leurs résistances de base et leurs diodes. Chaque voie supporte 50 V et 500 mA, mais pas toutes ensemble à fond : la puce chauffe. Relie la broche COM au + des bobines pour que ses diodes servent. Il perd jusqu'à 1,1 V environ à 350 mA : un relais de 5 V ne reçoit donc que 4 V à ce courant. Une commande de 2,4 V suffit pour 200 mA, il marche donc avec les cartes en 3,3 V. Il coupe la masse, pas le + : les charges vont entre le + et ses sorties.

## conc-optocoupleur | Calculer un optocoupleur
mots: optocoupleur, pc817, ctr, isolation, entrée 12v, 24v
pieces: optocoupleur
source: Vishay, note 45 | https://www.vishay.com/docs/83706/applicationnote45.pdf
source: Würth ANO007 | https://www.we-online.com/components/media/o760909v410%20ANO007a_EN.pdf
Résistance de la LED = (tension d'entrée − 1,2 V) ÷ courant. Exemple : 12 V à 5 mA, (12 − 1,2) ÷ 0,005 = 2,2 kΩ. Le gain CTR dit combien de courant sort pour le courant qui entre ; un 817 sans lettre va de 50 à 600 %. Calcule avec le plus petit gain, puis retire environ 20 % pour le vieillissement et 25 % pour la dispersion. Une résistance de rappel de 10 kΩ en sortie marche presque toujours en 3,3 V ou 5 V. Plus elle est petite, plus il est rapide : avec 1 kΩ, compte environ 5 µs. L'isolation ne vaut que si les deux masses restent séparées sur la carte.

## conc-ne555-astable | NE555 en clignotant : formules
mots: ne555, 555, astable, clignotant, oscillateur, fréquence
pieces: ne555
source: TI, NE555 | https://cdn.hackaday.io/files/1846087898268672/NE555.pdf
Fréquence ≈ 1,44 ÷ ((RA + 2 × RB) × C). Temps haut = 0,693 × (RA + RB) × C et temps bas = 0,693 × RB × C. Exemple pour 1 clignotement par seconde : RA = 10 kΩ, RB = 68 kΩ, C = 10 µF donnent 0,99 Hz. Garde RA d'au moins 1 kΩ, car la broche DIS met RA entre le + et la masse. Le NE555 classique demande de 4,5 à 16 V : en 3,3 V, prends une version CMOS. Mets 10 nF sur CONT, relie RESET au + s'il ne sert pas, et 100 nF sur l'alimentation.

## conc-ne555-monostable | NE555 en minuterie : formule
mots: ne555, monostable, minuterie, temporisation, impulsion
pieces: ne555
source: TI, NE555 | https://cdn.hackaday.io/files/1846087898268672/NE555.pdf
Durée = 1,1 × RA × C. Exemple : 100 kΩ et 10 µF donnent 1,1 seconde ; 1 MΩ et 100 µF donnent environ 110 secondes. L'impulsion démarre quand TRIG descend sous un tiers de l'alimentation : garde TRIG au + par 10 kΩ et relie le bouton à la masse. Si le bouton reste appuyé plus longtemps que la durée, la sortie reste haute. Un condensateur chimique a une valeur peu précise : la durée réelle peut s'écarter de 20 % ou plus. La sortie fournit jusqu'à 200 mA, mais un moteur ou une bobine demande quand même un transistor et une diode.

## conc-lm358 | LM358 : ce que l'ampli peut vraiment faire
mots: lm358, ampli op, amplificateur, sortie, saturation, rail
pieces: ampli_op
source: TI SLOA277, bien utiliser le LM358 | https://ti.com/lit/pdf/sloa277
Un LM358 ne sort pas toute sa tension d'alimentation : sur 5 V, compte environ 3,5 V au plus. Ses entrées marchent de 0 V jusqu'à 2 V sous l'alimentation. Il descend près de 0 V si la charge va vers la masse, avec 10 kΩ au plus. Un petit défaut apparaît quand la sortie change de sens : une résistance de la sortie vers la masse le retire. Ne laisse jamais ses entrées passer sous −0,3 V. La moitié inutilisée se monte en suiveur avec son entrée tenue par une résistance vers une tension moyenne, pas directement à la masse.

## conc-ampli-gain | Amplifier un petit signal
mots: gain, amplificateur non inverseur, ampli op, capteur, millivolts
pieces: ampli_op resistance
source: TI SLOA277, bien utiliser le LM358 | https://ti.com/lit/pdf/sloa277
En montage non inverseur, le signal entre sur + et le gain vaut 1 + R2 ÷ R1. R2 va de la sortie à l'entrée −, R1 va de l'entrée − à la masse. Exemple : R1 = 1 kΩ et R2 = 10 kΩ donnent un gain de 11, donc 200 mV deviennent 2,2 V. Vérifie que la sortie demandée reste sous le maximum de l'ampli : environ 3,5 V pour un LM358 en 5 V. Prends des résistances de 1 à 100 kΩ. Pour lire la sortie avec une carte en 3,3 V, limite le gain pour ne jamais dépasser 3,3 V.

## conc-comparateur | LM393 : comparer deux tensions sans clignoter
mots: lm393, comparateur, seuil, hystérésis, collecteur ouvert
pieces: comparateur
source: TI SNOAA35, bien utiliser le LM393 | https://ti.com/lit/snoaa35
La sortie d'un LM393 ne fait que tirer vers la masse : il lui faut une résistance de rappel, 4,7 kΩ en 5 V. Elle peut aller vers 3,3 V pour une carte en 3,3 V, même si la puce est alimentée en 5 V. Reste sous 5 mA dans la sortie. Les deux entrées doivent rester entre 0 V et l'alimentation moins 2 V. Près du seuil, la sortie clignote : ajoute une grande résistance, par exemple 470 kΩ, entre la sortie et l'entrée + pour créer deux seuils un peu différents. Mets 100 nF sur l'alimentation. Une moitié inutilisée garde ses entrées sur des résistances de 1 à 10 kΩ et sa sortie en l'air.

## conc-registre-595 | 74HC595 : ajouter huit sorties
mots: 74hc595, registre à décalage, sorties, 595, hct
pieces: registre_595
source: Nexperia, 74HC595 | https://assets.nexperia.com/documents/data-sheet/74HC_HCT595.pdf
Un 74HC595 donne huit sorties avec trois fils et se chaîne par la broche Q7S. Toute la puce ne doit pas dépasser 70 mA : avec huit LED, reste vers 8 mA chacune. En 5 V, une version HC demande environ 3,5 V pour lire un 1 : le 3,3 V d'un ESP32 n'est pas garanti. Prends alors une version HCT, qui lit un 1 dès 2,0 V, ou alimente la version HC en 3,3 V. Relie MR au + et OE à la masse si tu ne t'en sers pas. Pour garder les sorties éteintes au démarrage, mets 10 kΩ entre OE et le + et commande OE par une broche.

## conc-expandeur | MCP23017 : seize entrées-sorties en I2C
mots: mcp23017, expandeur, i2c, entrées sorties, 23017
pieces: expandeur_i2c
source: ProtoSupplies, MCP23017 | https://protosupplies.com/product/mcp23017/
Un MCP23017 ajoute seize broches avec les deux fils I2C. Il marche de 1,8 à 5,5 V : alimente-le à la même tension que la carte. Chaque broche donne 25 mA au plus, mais la puce entière est limitée à 150 mA, donc environ 9 mA par LED pour seize LED. A0, A1 et A2 choisissent l'adresse de 0x20 à 0x27 et ne doivent jamais rester en l'air. RESET va au + par 10 kΩ. Huit puces peuvent partager le même bus. Ses entrées ont un rappel interne d'environ 100 kΩ, utile pour des boutons proches.

## conc-pont-h | L293D : ce qu'il reste pour le moteur
mots: l293d, pont en h, moteur, sens de rotation, driver
pieces: pont_h
source: ST, L293D | https://users.ece.utexas.edu/~valvano/Datasheets/L293D_ST.pdf
source: TI, DRV8833 | https://ti.com/document-viewer/lit/html/SLVSAR1E/layout
Un L293D fournit 0,6 A par voie, avec 1,2 A en pointe, et supporte jusqu'à 36 V. Il perd environ 2,6 V au total à 0,6 A, et jusqu'à 3,6 V : un moteur alimenté en 5 V n'en reçoit que 2,4 V. Prévois donc 3 V de plus que la tension du moteur. Sa logique veut au moins 4,5 V d'alimentation mais lit un 1 dès 2,3 V : une carte en 3,3 V peut le commander. Ses quatre broches de masse du milieu évacuent la chaleur : soude-les sur une grande plage de cuivre. Le courant de blocage du moteur doit rester sous la limite. Un pilote à MOSFET comme le DRV8833 perd bien moins ; il veut 10 µF collé à son alimentation.

## conc-moteur-parasites | Moteur à courant continu : éviter les parasites
mots: moteur, parasites, balais, condensateur moteur, reset moteur
pieces: pont_h mosfet_n condensateur
source: Pololu, parasites des moteurs | https://www.pololu.com/docs/0j15/9
Soude au moins un condensateur céramique de 0,1 µF directement entre les bornes du moteur. Pour mieux faire, ajoute-en deux autres, de chaque borne vers la carcasse. Garde les fils du moteur courts, torsadés et loin des fils de signal. Pololu a vu des pointes de 20 V dans les circuits voisins. Près de l'électronique, mets une réserve de plusieurs centaines de µF, d'une tension au moins double de l'alimentation. Relie la masse du moteur à l'entrée d'alimentation, pas au milieu des capteurs.

## conc-servo | Alimenter un servomoteur
mots: servo, sg90, mg996, redémarre, brownout, alimentation servo
pieces: connecteur_3 condensateur_polarise
source: Universal Solder, une carte qui redémarre | https://www.universal-solder.ca/troubleshooting-arduino-resets-randomly/
N'alimente pas un servomoteur depuis la broche 5 V de la carte : même un petit tire plusieurs centaines de milliampères au démarrage ou en butée. Donne-lui sa propre alimentation de 5 ou 6 V et relie les masses. Mets un gros condensateur près de son connecteur, par exemple 470 µF. Le signal vient directement de la broche de la carte. Fais des pistes larges pour son + et sa masse, et garde ce courant hors de la masse de la carte. Le message « brownout detector » d'un ESP32 montre que l'alimentation s'est écroulée.

## conc-buzzer | Buzzer : actif, passif, magnétique ou piézo
mots: buzzer, bip, piézo, magnétique, son
pieces: buzzer
source: Arrow, bases des buzzers | https://www.arrow.com/en/research-and-events/articles/buzzer-basics-technologies-tones-and-drive-circuits
Un buzzer actif sonne dès qu'il reçoit du courant continu, toujours avec la même note. Un buzzer passif a besoin d'un signal carré : c'est lui qui joue des notes. Un modèle magnétique marche de 1,5 à 12 V mais tire plus de 20 mA : commande-le par un transistor, avec une diode en parallèle. Un modèle piézo consomme moins, demande plus de tension et n'a pas besoin de diode. Une broche de carte peut souvent piloter directement un petit piézo, avec 100 Ω en série. Vérifie sur la notice le sens et le courant.

## conc-neopixel | LED adressables WS2812B
mots: ws2812, neopixel, led adressable, ruban, 5v, 74ahct125
pieces: led_adressable
source: Adafruit, bonnes pratiques NeoPixel | https://learn.adafruit.com/adafruit-neopixel-uberguide/best-practices?view=all
source: Worldsemi, WS2812B | https://cdn.shopify.com/s/files/1/0174/1800/files/WS2812B-LED-datasheet.pdf
Compte 60 mA au plus par LED en blanc à fond, et environ 20 mA en usage normal : 30 LED peuvent donc tirer 1,8 A. Mets 500 à 1 000 µF sur l'alimentation du ruban et 300 à 500 Ω sur la donnée, près de la première LED. Mets aussi 100 nF par LED sur ta carte. En 5 V, la donnée doit atteindre 3,5 V : le 3,3 V d'un ESP32 n'est pas garanti, un 74AHCT125 règle le problème. Relie les masses avant de brancher la donnée. Alimente un long ruban aux deux bouts.

## conc-choix-diode | Quelle diode pour quel usage
mots: diode, 1n4007, 1n4148, schottky, 1n5819, zener, redressement
pieces: diode diode_signal diode_schottky diode_zener
source: TI SLVA139, protection contre l'inversion | https://ti.com/lit/pdf/SLVA139
Une 1N4007 convient au redressement lent et aux bobines de relais. Une 1N4148 convient aux signaux et aux toutes petites bobines. Une Schottky comme la 1N5819 perd moins de tension et commute vite : prends-la pour un convertisseur à découpage, une protection de polarité ou deux sources. Une Zener limite une tension, toujours avec une résistance en série qui limite son courant. Choisis une tension inverse au moins double de celle du circuit. La barre du boîtier est la cathode, côté − pour une diode qui conduit.
