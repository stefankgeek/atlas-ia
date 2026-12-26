# Arduino, ESP, Raspberry Pi et imprimantes 3D
domaine: depannage

## arduino-televersement | Arduino non reconnu ou téléversement impossible
mots: arduino uno nano mega téléversement avrdude not in sync port com non reconnu usb ch340 bootloader erreur
source: Arduino, erreurs avrdude | https://support.arduino.cc/hc/en-us/articles/4401874331410--Error-avrdude-when-uploading
Dans l'ordre : bonne carte et bon port dans le menu Outils, aucun autre programme sur ce port, bouton RESET.
Câble : beaucoup de câbles USB ne transportent que le courant. Essaie-en un autre, directement sur le PC, sans hub.
Débranche tout ce qui touche les broches 0 (RX) et 1 (TX).
« not in sync » sur une Nano : essaie l'autre choix dans Outils, Processeur (ancien bootloader).
Aucun port n'apparaît : pilote de la puce USB, souvent CH340 sur les copies.
Ensuite : test de boucle, puis regraver le bootloader avec un programmateur.
Voyant éteint ou carte brûlante : débranche, cherche un court-circuit sur le 5 V.

## esp32-brownout | ESP32 qui redémarre : « Brownout detector was triggered »
mots: esp32 brownout redémarre boucle reset alimentation wifi courant tension chute condensateur esp
source: Espressif, questions fréquentes | https://docs.espressif.com/projects/esp-faq/en/latest/development-environment/debugging.html
Selon Espressif, la cause est toujours la tension qui passe sous le seuil, même un très court instant, souvent quand le Wi-Fi démarre.
Essaie : autre câble USB court, autre port, alimentation stable.
Ajoute un condensateur au plus près de l'alimentation du module. Garde moteurs, relais et rubans de LED sur une alimentation séparée, masses reliées.
Mesure le 3,3 V à l'oscilloscope pendant l'émission Wi-Fi : un multimètre ne voit pas ces creux.
Désactiver le détecteur cache le problème et peut corrompre la mémoire : ne le fais que pour un essai.

## esp32-demarrage | ESP32 qui ne se programme pas ou ne démarre pas
mots: esp32 gpio0 gpio2 gpio12 gpio15 boot flash strapping mode téléchargement invalid header esptool bouton boot
source: Espressif, choix du mode de démarrage | https://docs.espressif.com/projects/esptool/en/latest/esp32/advanced-topics/boot-mode-selection.html
Programmer : GPIO0 à la masse pendant le reset. En pratique, tiens BOOT, appuie sur EN, relâche. GPIO2 doit être libre ou à la masse.
Démarrer normalement : GPIO0 à l'état haut. Un montage qui le tire vers le bas bloque le programme.
GPIO12 : à l'état haut au démarrage, la mémoire passe en 1,8 V. Avec une mémoire 3,3 V, la carte ne démarre plus. Débranche ce qui est dessus.
GPIO15 à la masse : les messages de démarrage disparaissent, sans autre effet.
« invalid header » : programme absent ou mal placé, mauvais mode, ou tension faible. Efface la mémoire et reprogramme.
Ces broches sont celles de l'ESP32 classique : S2, S3 et C3 en ont d'autres.

## raspberry-tension | Raspberry Pi : éclair jaune ou plantages
mots: raspberry pi éclair jaune sous-tension under-voltage alimentation plante lent carte sd throttled
source: Pi My Life Up, tension faible | https://pimylifeup.com/raspberry-pi-low-voltage-warning/
L'éclair ou « Under-voltage detected » signale une tension trop basse : chargeur trop faible ou câble trop fin.
Besoins : Pi 3B+, 5 V et 2,5 A. Pi 4, 5,1 V et 3 A. Prends l'alimentation officielle.
Vérifie avec « vcgencmd get_throttled » : 0x0 est bon, 0x50005 montre une sous-tension en cours.
Débranche disques et accessoires USB, ou alimente-les à part avec un hub.
Plantages sans éclair : carte microSD usée. Réécris le système sur une carte neuve.
Cacher l'avertissement ne répare rien.

## imprimante-3d-chauffe | Imprimante 3D : erreur de chauffe
mots: imprimante 3d thermal runaway emballement thermique chauffe buse thermistance cartouche plateau erreur prusa ender
danger: Ne désactive jamais cette protection : elle évite l'incendie. Mesure imprimante froide et débranchée.
source: Prusa, emballement thermique de la XL | https://help.prusa3d.com/article/extruder-thermal-runaway-17204-xl_395841
Le message veut dire que la température ne suit pas la consigne.
Thermistance de 100 kΩ : entre 80 et 125 kΩ dans une pièce à 20 ou 30 °C.
Cartouche chauffante : 12,3 à 15,1 Ω sur la Prusa XL. Une autre machine a une autre valeur : puissance et tension la donnent (R = U² / P).
Bouge les câbles pendant la mesure : une valeur qui saute révèle un fil cassé, panne fréquente sur une tête mobile.
Contrôle aussi connecteurs, vis de la cartouche, chaussette en silicone et ventilateur qui souffle sur le bloc.
