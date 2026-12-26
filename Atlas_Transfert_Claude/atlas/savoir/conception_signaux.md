# Relier les signaux et les bus
domaine: conception

## conc-pull-up | Résistance de rappel : choisir la valeur
mots: pull-up, pull-down, rappel, entrée flottante, bouton, 10k
pieces: bouton interrupteur resistance
source: SparkFun, résistances de rappel | https://learn.sparkfun.com/tutorials/pull-up-resistors/all
Une entrée non reliée flotte et lit n'importe quoi : il lui faut une résistance vers le + ou vers la masse. 10 kΩ convient presque toujours. Plus petit, le courant monte quand on appuie : 5 kΩ sous 5 V donne 1 mA. Plus grand, le signal devient lent et sensible aux parasites. Beaucoup de cartes ont un rappel interne, activé par INPUT_PULLUP : le bouton se met alors simplement entre la broche et la masse. Sur l'ESP32, GPIO34, 35, 36 et 39 n'ont pas de rappel interne : ajoute la résistance.

## conc-anti-rebond | Bouton : supprimer les rebonds
mots: rebond, debounce, bouton, appuis multiples, antirebond
pieces: bouton interrupteur
source: Jack Ganssle, guide de l'anti-rebond | https://my.eng.utah.edu/%7Ecs5780/debouncing.pdf
Un bouton rebondit plusieurs fois avant de se stabiliser : 1,6 ms en moyenne sur les modèles mesurés, 6,2 ms au pire, sauf un cas isolé à 157 ms. Dans le programme, attends 20 à 50 ms avant de valider un appui. Avec des composants, un filtre résistance et condensateur suivi d'une entrée à trigger de Schmitt fait le même travail. Un condensateur de 100 nF seul aide, mais ne remplace pas l'attente dans le programme. Pour un bouton au bout d'un long fil, ajoute 1 kΩ en série pour protéger la broche.

## conc-i2c-rappels | I2C : calculer les résistances
mots: i2c, sda, scl, pull-up, 4.7k, bus, capacité
pieces: expandeur_i2c resistance
source: TI SLVA689, rappels I2C | https://ti.com/lit/SLVA689
Un bus I2C a besoin de deux résistances de rappel, une sur SDA et une sur SCL, et de deux seulement pour tout le bus. La plus petite valeur vaut (tension − 0,4 V) ÷ 3 mA : 967 Ω en 3,3 V. La plus grande dépend des fils : temps de montée ÷ (0,8473 × capacité), avec 1 000 ns à 100 kHz et 300 ns à 400 kHz. Exemple à 400 kHz avec 200 pF : entre 967 Ω et 1,77 kΩ. Pour des pistes courtes, 4,7 kΩ à 100 kHz et 2,2 kΩ à 400 kHz conviennent. Attention aux modules du commerce : chacun ajoute souvent ses propres résistances, et ensemble elles deviennent trop petites.

## conc-i2c-pannes | I2C : règles de câblage
mots: i2c, adresse, longueur, conflit, bloqué, 3.3v 5v
pieces: expandeur_i2c esp32 arduino_uno arduino_nano raspberry_pi
source: TI SLVA689, rappels I2C | https://ti.com/lit/SLVA689
source: NXP AN10441, adaptation de niveau | https://www.mouser.com/pdfDocs/AN10441.pdf
La capacité totale du bus ne doit pas dépasser 400 pF : reste sous quelques dizaines de centimètres entre cartes. Deux puces ne peuvent pas avoir la même adresse : vérifie les broches d'adresse avant de dessiner. Les résistances de rappel vont à la tension de la puce la plus fragile, donc 3,3 V avec un ESP32 ou un Raspberry Pi. Pour mélanger 3,3 V et 5 V, mets un MOSFET N par ligne. Garde un fil de masse à côté des signaux. Pour des mètres de fil, choisis plutôt le RS-485.

## conc-niveaux | Passer de 3,3 V à 5 V et l'inverse
mots: niveau logique, level shifter, 3.3v vers 5v, 5v vers 3.3v, bss138
pieces: mosfet_n_petit resistance esp32 raspberry_pico raspberry_pi
source: NXP AN10441, adaptation de niveau | https://www.mouser.com/pdfDocs/AN10441.pdf
Pour un signal lent de 5 V vers 3,3 V, un diviseur suffit : 1 kΩ en série et 2 kΩ à la masse donnent 3,33 V. Pour l'I2C, qui va dans les deux sens, mets un petit MOSFET N par ligne : grille au 3,3 V, source côté 3,3 V, drain côté 5 V, et une résistance de rappel de chaque côté. Pour un signal rapide de 3,3 V vers 5 V, prends une puce de la famille 74AHCT ou 74HCT, qui lit un 1 dès 2 V. Une entrée 5 V ordinaire peut exiger 3,5 V : elle marche parfois en 3,3 V, sans garantie. Les broches d'un ESP32, d'un Pico et d'un Raspberry Pi ne supportent pas 5 V.

## conc-spi | SPI : des sélections toujours au repos
mots: spi, cs, chip select, miso, mosi, carte sd
pieces: registre_595 esp32 arduino_uno raspberry_pico
source: PJRC, mieux concevoir un bus SPI | https://pjrc.com/better-spi-bus-design-in-3-steps
Mets une résistance de rappel de 10 kΩ sur chaque fil de sélection CS : sans elle, une puce encore inactive au démarrage répond à la place d'une autre. Toutes les puces doivent lâcher MISO quand elles ne sont pas choisies ; certains modules ne le font pas et bloquent le bus. Pour le vérifier, mets deux résistances de 10 kΩ sur MISO, vers le + et vers la masse : au repos, il doit être à la moitié. Garde les fils courts. Si les fronts sont rapides ou les fils longs, ajoute 22 à 47 Ω en série à la sortie de l'horloge. Dans le programme, encadre chaque échange par une transaction avec sa vitesse et son mode.

## conc-uart | Liaison série UART
mots: uart, série, tx, rx, serial, débogage, rs232
pieces: connecteur_4 esp32 arduino_uno raspberry_pi
source: Altium, tracer I2C, SPI et UART | https://resources.altium.com/p/i2c-vs-spi-vs-uart-how-layout-these-common-buses
Croise les fils : TX de l'un vers RX de l'autre, et relie les masses. Vérifie que les deux côtés ont la même tension logique ; un vrai port RS-232 sort plus de 5 V et des tensions négatives, il lui faut un convertisseur comme le MAX3232. Sur un ESP32, Espressif conseille 499 Ω en série sur U0TXD. Prévois un connecteur avec masse, TX et RX sur chaque carte : c'est le moyen le plus simple de la programmer et de comprendre une panne. Sur un Arduino Uno ou Nano, les broches 0 et 1 servent déjà à l'USB : laisse-les libres.

## conc-rs485 | RS-485 : longue distance
mots: rs485, max485, max3485, modbus, terminaison, 120 ohms
pieces: rs485
source: TI, guide de conception RS-485 | https://e2e.ti.com/cfs-file/__key/telligent-evolution-components-attachments/13-143-00-00-00-26-49-78/RS_2D00_485-Design-Guide.pdf
source: Analog Devices, MAX3485 | https://www.analog.com/en/products/max3485.html
Relie les appareils en chaîne, jamais en étoile, avec une paire torsadée. Mets 120 Ω entre A et B aux deux extrémités, et nulle part ailleurs. Garde les dérivations très courtes. Une résistance vers le + sur A et une vers la masse sur B tiennent la ligne au repos ; TI donne environ 523 Ω dans son exemple. Un bus classique accepte 32 appareils. DE et /RE se relient ensemble à une seule broche de la carte. Avec un ESP32 ou un Pico, prends un MAX3485 en 3,3 V : la sortie d'un MAX485 en 5 V dépasserait ce que la broche supporte. Fais aussi passer un fil de masse, ou isole les deux côtés.

## conc-onewire | DS18B20 et bus 1-Wire
mots: ds18b20, 1-wire, onewire, température, sonde, 4.7k
pieces: ds18b20
source: Maxim, DS18B20 | https://www.mouser.com/pdfdocs/DS18B20.pdf
Mets une seule résistance de 4,7 kΩ entre la donnée et le +, même avec plusieurs sondes. La sonde marche de 3,0 à 5,5 V : en 3,3 V avec un ESP32, en 5 V avec un Arduino Uno. Sa précision est de ±0,5 °C entre −10 et +85 °C. Une mesure à pleine résolution prend 750 ms, et 94 ms en 9 bits. Alimente-la avec trois fils : le mode à deux fils est déconseillé au-dessus de 100 °C. Pour un long câble, relie les sondes en ligne et non en étoile. Une lecture de 85 °C signifie souvent que la mesure n'était pas finie.

## conc-dht | DHT11 et DHT22
mots: dht11, dht22, am2302, humidité, température
pieces: dht11
source: Aosong, DHT11 | https://ece-classes.usc.edu/ee459/library/datasheets/DHT11.pdf
source: Aosong, DHT22 | https://cdn.sparkfun.com/assets/f/7/d/9/c/DHT22.pdf
Mets environ 5 kΩ entre la donnée et le +, et 100 nF sur l'alimentation. Attends une seconde après la mise sous tension. Lis un DHT11 au plus une fois par seconde et un DHT22 toutes les deux secondes. Le DHT11 mesure de 0 à 50 °C à ±2 °C et de 20 à 90 % d'humidité à ±5 %. Le DHT22 est bien plus précis : ±0,5 °C et ±2 %. Éloigne-les du régulateur et de l'ESP32, qui chauffent l'air autour d'eux. Un câble de 20 m est possible, de préférence blindé.

## conc-adc-diviseur | Mesurer une tension plus haute que la carte
mots: diviseur de tension, adc, mesurer, batterie, 12v, analogique
pieces: resistance esp32 arduino_uno raspberry_pico
source: Microchip, diviseur de tension | https://onlinedocs.microchip.com/oxy/GUID-B97996CA-7F69-407B-9F0B-3195F01DDC9F-en-US-1/GUID-14C17302-34E9-4EEE-9369-9BA6D09BF19D.html
source: DigiKey, choisir les résistances | https://forum.digikey.com/t/how-to-select-resistors-for-higher-voltage-microcontroller-measurements/37643
Tension lue = tension mesurée × R2 ÷ (R1 + R2), avec R2 à la masse. Les deux résistances en parallèle doivent rester sous 10 kΩ environ, sinon la mesure est fausse. Exemple pour une batterie de 12 V sur un ESP32 : 47 kΩ et 10 kΩ donnent 2,1 V à 12 V et 2,4 V à 13,9 V. Pour consommer moins, prends de plus grandes résistances et ajoute 33 à 100 nF en parallèle de R2 : la mesure devient plus lente mais reste juste. Calcule avec la tension la plus haute possible, pas la tension normale. Pour une cellule lithium, 100 kΩ et 100 kΩ avec 100 nF donnent 2,1 V à 4,2 V et ne consomment que 21 µA.

## conc-adc-esp32 | Entrées analogiques de l'ESP32
mots: adc esp32, analogread, adc2, wifi, gpio34, mesure imprécise
pieces: esp32 esp32s3 esp32c3
source: Espressif, schéma ESP32 | https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32/schematic-checklist.html
Sur l'ESP32, utilise l'ADC1, soit GPIO32 à 39 : l'ADC2 ne marche pas quand le Wi-Fi est actif. Il ne lit pas bien jusqu'à 3,3 V : la plage conseillée la plus large va de 150 à 2 450 mV. Prévois donc 2,4 V au plus sur la broche. Ajoute 100 nF entre la broche et la masse. Un ESP32-S3 lit jusqu'à 2 900 mV environ et un ESP32-C3 jusqu'à 2 500 mV. Sur l'ESP32-C3, n'utilise que l'ADC1. Pour une mesure précise, préfère un convertisseur externe en I2C.

## conc-photoresistance | Mesurer la lumière avec une photorésistance
mots: photorésistance, ldr, gl5528, lumière, luminosité, crépusculaire
pieces: photoresistance resistance
source: Série GL55 | https://cdn.shopify.com/s/files/1/0699/1344/4452/files/GL55_Series_Photoresistor.pdf
Une photorésistance baisse de valeur quand la lumière monte : monte-la en diviseur avec une résistance fixe. Prends une résistance fixe proche de la valeur du capteur à la lumière où tu veux basculer ; 10 kΩ est un bon départ. Capteur côté +, résistance côté masse : la tension monte avec la lumière. Le GL5528 supporte 150 V et 100 mW, et voit surtout le vert, vers 540 nm. Il réagit lentement et varie beaucoup d'une pièce à l'autre : règle le seuil sur place. Pour une mesure en lux, prends un capteur numérique.

## conc-ntc | Mesurer une température avec une thermistance
mots: thermistance, ntc, 10k, 3950, beta, température
pieces: thermistance resistance
source: Vishay, choisir une thermistance | https://www.vishay.com/docs/33001/seltherm.pdf
Monte la NTC en diviseur avec une résistance fixe égale à sa valeur à 25 °C, donc 10 kΩ pour une 10 kΩ, à 1 %. La formule B donne la température : R = R0 × exp(B × (1/T − 1/T0)), avec T en kelvins. Elle s'écarte de plus de 1 °C sur une plage de 0 à 100 °C ; la formule de Steinhart-Hart descend vers 0,15 °C. Le courant de mesure chauffe la sonde : avec 3 mW par degré, 0,3 mW faussent déjà de 0,1 °C. En 3,3 V avec 10 kΩ et 10 kΩ, la sonde dissipe 0,27 mW. Pour réduire cela, alimente le diviseur seulement pendant la mesure.

## conc-quartz | Quartz : calculer ses deux condensateurs
mots: quartz, oscillateur, 16 mhz, 22pf, condensateurs de charge
pieces: quartz atmega328p
source: ST AN2867, oscillateurs | https://www.st.com/resource/en/application_note/an2867-oscillator-design-guide-for-stm32-microcontrollers-stmicroelectronics.pdf
source: Atmel AVR042 | https://www.electro-tech-online.com/custompdfs/2010/02/doc2521.pdf
Chaque condensateur vaut 2 × (charge demandée par le quartz − capacité parasite). Compte 5 à 10 pF de parasites. Exemple : quartz de 15 pF et 5 pF de parasites, deux fois 20 pF. Pour un ATmega328P en 16 MHz, 22 pF est la valeur habituelle et Atmel donne une plage de 22 à 33 pF. Prends des condensateurs C0G. Colle le quartz et ses condensateurs à la puce, avec des pistes courtes et égales, la masse dessous, et aucun signal rapide à côté. La valeur demandée est écrite sur la notice du quartz : elle change d'un modèle à l'autre.
