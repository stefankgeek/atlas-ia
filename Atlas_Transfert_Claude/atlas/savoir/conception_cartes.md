# Cartes et microcontrôleurs
domaine: conception

## conc-esp32-minimum | ESP32 seul : le circuit minimum
mots: esp32, wroom, circuit minimum, en, boot, gpio0, module nu
pieces: esp32
source: Espressif, schéma ESP32 | https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32/schematic-checklist.html
Alimente-le en 3,3 V avec au moins 500 mA disponibles. Mets 10 µF à l'arrivée et 0,1 µF près de la broche. EN ne doit jamais flotter : 10 kΩ vers le 3,3 V et 1 µF vers la masse. Un bouton entre EN et la masse redémarre la puce. GPIO0 au 3,3 V au démarrage lance ton programme ; GPIO0 à la masse, avec GPIO2 bas, ouvre le téléchargement. Mets donc un bouton entre GPIO0 et la masse, sans gros condensateur. Sors TX, RX, masse, 3,3 V, EN et GPIO0 sur un connecteur de programmation. Si l'alimentation monte lentement, ajoute un superviseur de 3,0 V.

## conc-esp32-broches | ESP32 : broches à choisir et à éviter
mots: esp32, broches, gpio, strapping, gpio12, gpio2, gpio34, entrée seule
pieces: esp32
source: Espressif, schéma ESP32 | https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32/schematic-checklist.html
GPIO0, 2, 5, 12 et 15 sont lues au démarrage : une charge branchée dessus peut empêcher la carte de démarrer. GPIO12 choisit la tension de la mémoire : garde-la libre. GPIO6 à 11 sont prises par la mémoire interne du module. GPIO34, 35, 36 et 39 sont seulement des entrées, sans résistance de rappel. Pour des sorties sans surprise, prends GPIO16 à 19, 21 à 23, 25 à 27, 32 et 33. Sur un module WROVER, GPIO16 et 17 servent à la mémoire. L'usage est de mettre l'I2C sur 21 et 22 et l'UART de programmation sur 1 et 3. Aucune broche ne supporte 5 V.

## conc-esp32s3 | ESP32-S3 : ce qui change
mots: esp32-s3, esp32s3, usb natif, psram, strapping
pieces: esp32s3
source: Espressif, schéma ESP32-S3 | https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html
L'ESP32-S3 a l'USB intégré : D− sur GPIO19 et D+ sur GPIO20, avec 22 à 33 Ω en série près de la puce. GPIO0, 3, 45 et 46 sont lues au démarrage. GPIO45 choisit la tension de la mémoire : laisse-la libre. Sur les modules avec mémoire PSRAM octale, GPIO33 à 37 sont déjà prises. L'ADC1 est sur GPIO1 à 10 et lit jusqu'à 2 900 mV. EN garde 10 kΩ et 1 µF, comme l'ESP32. Il n'a pas de sortie DAC.

## conc-esp32c3 | ESP32-C3 : ce qui change
mots: esp32-c3, esp32c3, usb, strapping, gpio8, gpio9
pieces: esp32c3
source: Espressif, schéma ESP32-C3 | https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32c3/schematic-checklist.html
L'ESP32-C3 lit GPIO2, 8 et 9 au démarrage. Pour lancer le programme, GPIO2 et GPIO9 doivent être hautes : mets 10 kΩ vers le 3,3 V sur les deux. Pour le téléchargement, GPIO9 est basse et GPIO8 haute. L'USB est sur GPIO18 (D−) et GPIO19 (D+), avec 22 à 33 Ω en série. N'utilise que l'ADC1, jusqu'à 2 500 mV environ. EN garde 10 kΩ vers le 3,3 V et 1 µF vers la masse. Il a moins de broches que l'ESP32 : compte-les avant de le choisir.

## conc-esp32c6 | ESP32-C6 : ce qui change
mots: esp32-c6, esp32c6, zigbee, thread, matter, wifi 6
source: Espressif, schéma ESP32-C6 | https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32c6/schematic-checklist.html
L'ESP32-C6 lit GPIO8, GPIO9, GPIO15, MTMS et MTDI au démarrage. GPIO9 haute lance le programme : mets une résistance de rappel et pas de gros condensateur. Pour le téléchargement, GPIO8 est haute et GPIO9 basse ; les deux basses ensemble sont interdites. L'USB est sur GPIO12 (D−) et GPIO13 (D+). L'ADC1 occupe GPIO0 à 6 et lit jusqu'à 3 300 mV. Même alimentation que les autres : 3,3 V, 500 mA, 10 µF à l'arrivée et 10 kΩ avec 1 µF sur EN. Le brochage n'est pas celui de l'ESP32-C3 : ne remplace pas l'un par l'autre.

## conc-esp8266 | ESP8266 : le circuit minimum
mots: esp8266, esp-12, wemos, nodemcu, gpio15, démarrage
pieces: esp8266
source: Espressif, modes de démarrage ESP8266 | https://docs.espressif.com/projects/esptool/en/latest/esp8266/advanced-topics/boot-mode-selection.html
Pour démarrer, un ESP8266 veut GPIO0 et GPIO2 hautes et GPIO15 basse. Mets 10 kΩ vers le 3,3 V sur GPIO0, GPIO2 et EN, et 10 kΩ vers la masse sur GPIO15. Pour charger un programme, GPIO0 est basse au démarrage. Un condensateur de 1 à 10 µF entre EN et la masse stabilise le démarrage. Ne branche rien sur ces trois broches qui les force dans l'autre sens, surtout pas un relais. GPIO6 à 11 servent à la mémoire. Il n'a qu'une entrée analogique. Pour un nouveau projet, l'ESP32-C3 est un meilleur choix.

## conc-antenne | Placer l'antenne Wi-Fi
mots: antenne, wifi, portée, bluetooth, wroom, zone sans cuivre
pieces: esp32 esp32s3 esp32c3 esp8266 raspberry_pico_w
source: Espressif, tracé ESP32 | https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32/pcb-layout-design.html
Fais dépasser l'antenne du module hors de la carte, ou mets-la au bord. Retire tout le cuivre sous elle et sur ses côtés, sur toutes les faces. Laisse au moins 15 mm libres autour, sans métal, sans fil et sans batterie. Une boîte en métal bloque le Wi-Fi : prends un module avec prise pour antenne externe. Éloigne aussi le quartz, l'USB et le convertisseur à découpage. La piste de 3,3 V fait au moins 0,64 mm de large (25 millièmes de pouce).

## conc-uno | Arduino Uno R3 : limites électriques
mots: arduino uno, uno r3, vin, courant broche, 3.3v
pieces: arduino_uno
source: Waveshare, interfaces de l'Uno R3 | https://docs.waveshare.com/Arduino-UNO-Rev3/Hardware-Interfaces
Compte 20 mA au plus par broche. La sortie 3,3 V ne donne que 50 mA : trop peu pour un ESP8266 ou un module radio gourmand. VIN accepte de 7 à 12 V ; au-dessus de 9 V, le régulateur chauffe vite. Ses signaux sont en 5 V : adapte-les avant un module en 3,3 V. Les broches 0 et 1 servent à l'USB, laisse-les libres. A4 et A5 portent l'I2C. Les broches 10 à 13 portent le SPI. Ne relie jamais un moteur ou une bobine de relais à une broche.

## conc-uno-r4 | Arduino Uno R4 : attention au courant
mots: uno r4, minima, uno r4 wifi, 8 ma, dac
pieces: arduino_uno
source: Waveshare, interfaces de l'Uno R4 Minima | https://docs.waveshare.com/Arduino-UNO-R4-Minima/Hardware-Interfaces
L'Uno R4 a la forme de l'Uno R3, mais ses broches ne donnent que 8 mA chacune et 60 mA au total. Une LED calculée pour 20 mA sur un R3 doit donc être recalculée : 470 Ω à 1 kΩ. VIN accepte de 6 à 24 V. Ses signaux restent en 5 V. A0 peut servir de vraie sortie analogique. Les entrées analogiques montent à 14 bits. Avant de reprendre une ancienne carte d'extension, vérifie le courant demandé à chaque broche.

## conc-atmega328p | ATmega328P sans carte Arduino
mots: atmega328p, arduino nu, standalone, bootloader, isp, reset
pieces: atmega328p quartz
source: Atmel AVR042, conception matérielle | https://www.electro-tech-online.com/custompdfs/2010/02/doc2521.pdf
Mets 100 nF entre VCC et GND, et 100 nF entre AVCC et GND ; AVCC est toujours reliée, même sans entrée analogique. AREF reçoit 100 nF vers la masse. RESET va au + par 10 kΩ. Pour 16 MHz, ajoute un quartz avec deux condensateurs de 22 pF et une alimentation de 5 V. Prévois le connecteur ISP à 6 broches : MISO, VCC, SCK, MOSI, RESET, GND. Pour charger par le port série comme un Arduino, relie DTR à RESET par 100 nF. Si le SPI sert aussi à autre chose, mets des résistances en série vers cette autre puce.

## conc-attiny85 | ATtiny85 : petit mais piégeux
mots: attiny85, tiny, pb5, reset, vitesse
pieces: attiny85
source: Atmel, ATtiny85 | https://ece-classes.usc.edu/ee459/library/documents/Atmel-2586-AVR-8-bit-Microcontroller-ATtiny25-ATtiny45-ATtiny85_Datasheet.pdf
L'ATtiny85 marche de 2,7 à 5,5 V jusqu'à 10 MHz ; à 20 MHz il lui faut au moins 4,5 V. La version V descend à 1,8 V, à 4 MHz. En pratique tu as cinq broches : la sixième, PB5, est RESET. Si tu transformes PB5 en broche normale, le programmateur ISP ordinaire ne marche plus : il faut un programmateur haute tension. Mets 100 nF sur l'alimentation et 10 kΩ sur RESET. Garde accessibles les broches 5, 6 et 7, qui servent à le programmer : ne leur branche rien qui bloque les signaux.

## conc-pico | Raspberry Pi Pico : alimentation et entrées
mots: pico, rp2040, vsys, 3v3, run, adc
pieces: raspberry_pico raspberry_pico_w
source: Raspberry Pi, datasheet du Pico | https://pip-assets.raspberrypi.com/categories/610-raspberry-pi-pico/documents/RP-008307-DS-3-pico-datasheet.pdf
Alimente-le par USB ou par VSYS, de 1,8 à 5,5 V. Sa broche 3V3 peut alimenter tes capteurs si le total reste sous 300 mA. Relier 3V3_EN à la masse éteint la carte. Un bouton entre RUN et la masse la redémarre. Toutes ses broches sont en 3,3 V et ne supportent pas 5 V. Ses trois entrées analogiques sont GPIO26, 27 et 28 ; elles ont environ 30 mV de décalage, et une référence externe de 3,0 V sur ADC_VREF améliore la mesure. Sur un Pico W, laisse l'antenne au bord et sans cuivre autour.

## conc-rp2040-nu | RP2040 ou RP2350 sans carte Pico
mots: rp2040, rp2350, puce nue, quartz 12 mhz, flash, bootsel
source: Raspberry Pi, concevoir avec le RP2040 | https://pip-assets.raspberrypi.com/categories/814-rp2040/documents/RP-008279-DS-2-hardware-design-with-rp2040.pdf
source: Raspberry Pi, concevoir avec le RP2350 | https://pip-assets.raspberrypi.com/categories/1214-rp2350/documents/RP-008280-DS-2-hardware-design-with-rp2350.pdf
Mets 100 nF par broche d'alimentation et 1 µF au régulateur interne du RP2040. Il faut un quartz de 12 MHz avec deux condensateurs de 15 pF et 1 kΩ en série. L'USB passe par deux résistances de 27 Ω près de la puce. Le programme est dans une mémoire flash externe, avec un rappel de 10 kΩ sur sa sélection selon le modèle. Le bouton BOOTSEL tire cette sélection à la masse par 1 kΩ. Le RP2350 ajoute une inductance de 3,3 µH dont le sens compte. Pour une première carte, soude plutôt un Pico entier : c'est plus sûr et presque aussi petit.

## conc-raspberry-gpio | Raspberry Pi : limites des broches
mots: raspberry pi, gpio, 16 ma, 50 ma, 3.3v, i2c, spi
pieces: raspberry_pi
source: Documentation officielle du Raspberry Pi | https://www.raspberrypi.com/documentation//computers/raspberry-pi.html
Les broches sont en 3,3 V et ne supportent jamais 5 V. Compte 16 mA au plus par broche et 50 mA pour toutes ensemble. Les broches 2 et 4 du connecteur portent le 5 V, les broches 1 et 17 le 3,3 V. GPIO2 et GPIO3 ont déjà un rappel de 1,8 kΩ : n'en ajoute pas pour l'I2C. Le SPI est sur GPIO10 (MOSI), 9 (MISO), 11 (SCLK) et 8 ou 7 (sélection). L'UART est sur GPIO14 (TX) et 15 (RX). Le Raspberry Pi n'a pas d'entrée analogique : ajoute un convertisseur I2C ou SPI. Ne relie jamais un moteur à une broche.

## conc-raspberry-hat | Dessiner une carte qui se pose sur un Raspberry Pi
mots: hat, hat+, raspberry pi, carte d'extension, eeprom
pieces: raspberry_pi connecteur_10
source: Raspberry Pi, spécification HAT+ | https://pip-assets.raspberrypi.com/categories/1215-raspberry-pi-hat/documents/RP-008281-DS-2-hat-plus-specification.pdf
Une vraie carte HAT+ se branche sur les 40 broches et porte une petite mémoire d'identification sur GPIO0 et GPIO1, avec 3,9 kΩ vers le 3,3 V. Ne relie rien d'autre à ces deux broches, même si tu ne mets pas la mémoire. Aligne au moins un trou de fixation avec ceux du Raspberry Pi. Prévois des entretoises de 15 à 16 mm. La carte doit supporter que le 5 V soit présent alors que le 3,3 V est coupé. Si elle alimente le Raspberry Pi, elle doit fournir au moins 3 A sous 5,1 V, et 5 A de préférence.
