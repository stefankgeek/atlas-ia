# Mesurer comme un technicien
domaine: depannage

## mesure-multimetre | Bien utiliser un multimètre
mots: multimètre mesurer tension volt ohm ampère continuité calibre com utiliser tester bip voltmètre
danger: En position ampères, le multimètre est presque un court-circuit. Ne le pose jamais ainsi sur une prise ou une batterie.
source: Fluke, guide du multimètre | https://www.fluke.com/en-ie/learn/blog/maintenance-monitoring/how-to-use-a-multimeter-guide
Tension : appareil sous tension, pointe noire sur COM et sur la masse, pointe rouge sur le point à mesurer. V continu pour une carte, V alternatif pour le secteur.
Résistance, continuité, diode : toujours appareil débranché et condensateurs déchargés, sinon la mesure est fausse et l'appareil peut griller.
Continuité : un bip signale une liaison ou une très faible résistance. Un bip sur un cœur de processeur n'est pas forcément un court-circuit.
Courant : le multimètre se place en série, pointe rouge sur la borne A. Remets-la sur V juste après.
Ordre : branche COM en premier, retire-le en dernier. Vérifie que l'appareil et ses cordons sont prévus pour la tension.

## mesure-diode | Tester une diode
mots: diode tester mode diode sens passant inverse court-circuit coupée redresseur pont schottky
source: Fluke, test des diodes | https://www.fluke.com/en-us/learn/blog/digital-multimeters/how-to-test-diodes
source: RepairFAQ, test des semi-conducteurs | https://repairfaq.org/sam/semitest.htm
Mesure : appareil débranché, mode diode, pointe rouge sur l'anode et noire sur la cathode (le trait). Inverse ensuite les pointes.
Bonne, au silicium : 0,5 à 0,8 V dans un sens, OL dans l'autre. Germanium : 0,2 à 0,3 V. Une Schottky lit aussi une valeur basse.
Coupée : OL dans les deux sens. En court-circuit : une valeur faible, presque la même dans les deux sens.
Piège : sur la carte, les pièces voisines faussent la mesure. Dessoude une patte pour être sûr.
Zener : elle se teste ainsi dans le sens passant. Sa tension se mesure avec une alimentation et une résistance en série, environ 2 kΩ jusqu'à 20 V.
Certaines diodes de redressement ne lâchent qu'en charge : si tout le reste est bon, essaie une pièce neuve.

## mesure-mosfet | Tester un MOSFET
mots: mosfet transistor grille drain source tester court-circuit canal n puissance carte mère alimentation gate
source: PNW Computers, test des MOSFET | https://pnw-computers.github.io/IT-Manual/diagnostics/mosfet_diagnostics/
source: RepairFAQ, test des semi-conducteurs | https://repairfaq.org/sam/semitest.htm
Repère : sur beaucoup de boîtiers SO-8 d'ordinateur portable, broches 1 à 3 source, 4 grille, 5 à 8 drain. Vérifie toujours la fiche technique.
Prépare : carte débranchée, court-circuite les trois pattes pour vider la grille.
Canal N, mode diode : rouge sur source et noir sur drain, 0,4 à 0,9 V. Pointes inversées : OL. Grille vers drain et grille vers source : OL dans les deux sens.
Mauvais : bip entre drain et source, ou faible résistance entre la grille et une autre patte.
Piège : un condensateur voisin en court-circuit imite un MOSFET mort. Si tu lis 0 Ω sur la carte, dessoude puis remesure.
Après remplacement : contrôle aussi la résistance de grille (souvent 1 à 47 Ω) et le circuit de commande, sinon le neuf grillera.

## mesure-transistor | Tester un transistor bipolaire
mots: transistor bipolaire npn pnp base collecteur émetteur tester darlington bc547 2n2222 bjt
source: RepairFAQ, test des semi-conducteurs | https://repairfaq.org/sam/semitest.htm
Principe : hors circuit, un transistor se lit comme deux diodes, base-émetteur et base-collecteur.
NPN bon : rouge sur la base, noir sur l'émetteur puis sur le collecteur, 0,45 à 0,9 V. Pointes inversées : OL. Collecteur-émetteur : OL dans les deux sens. PNP : la même chose avec la pointe noire sur la base.
Mauvais : 0 Ω entre deux pattes, quelles qu'elles soient.
Pièges : un Darlington lit 1,2 à 1,4 V. Un transistor de puissance peut contenir une diode entre collecteur et émetteur et environ 50 Ω entre base et émetteur. Un transistor à résistances intégrées se lit souvent OL.

## mesure-triac | Tester un triac, un thyristor
mots: triac thyristor scr gâchette variateur électroménager carte tester mt1 mt2
danger: Un triac d'appareil ménager est relié au 220 V. Mesure seulement appareil débranché.
source: RepairFAQ, test des semi-conducteurs | https://repairfaq.org/sam/semitest.htm
Triac hors circuit : gâchette-MT1 se lit comme une jonction dans les deux sens. MT1-MT2 et gâchette-MT2 doivent être ouverts.
Thyristor : gâchette-cathode comme une diode. Anode-cathode ouvert dans les deux sens.
Mauvais : 0 Ω entre MT1 et MT2. L'appareil reste alors toujours en marche.
Limite : un multimètre trouve un triac en court-circuit, mais ne prouve pas qu'un triac « bon » s'amorce.

## mesure-condensateur | Trouver un condensateur fatigué
mots: condensateur chimique électrolytique gonflé fuit esr capacité tester mesurer bombé µf redémarre
danger: Décharge le condensateur et contrôle 0 V avant de le mesurer.
source: Giangrandi, dépannage d'alimentations | https://giangrandi.org/electronics/smpsfix/smpsfix.shtml
source: Altium, durée de vie des condensateurs | https://resources.altium.com/p/electrolytic-capacitor-lifespan
Regarde : dessus bombé, fuite, dépôt brun. Un condensateur visiblement abîmé se remplace sans mesure.
Mesure : la capacité seule ne suffit pas. En vieillissant, la capacité baisse et la résistance interne (ESR) monte. Compare l'ESR avec une pièce neuve du même type.
Ordre de grandeur : dans l'exemple d'Altium, l'ESR passe de 0,16 Ω à environ 1 Ω en fin de vie.
Signes : démarrage lent, redémarrages, LED qui clignote, ondulation, panne qui disparaît à chaud.
Un condensateur peut être mauvais sans aucun signe visible.

## mesure-ondulation | Mesurer l'ondulation d'une alimentation
mots: oscilloscope ondulation ripple bruit alimentation sonde 20 mhz masse courte parasites
danger: Mesure la sortie basse tension seulement. La masse de l'oscilloscope est reliée à la terre.
source: Bel Fuse, mesure de l'ondulation | https://www.belfuse.com/resource-library/blog/how-to-measure-ripple-and-transient-in-power-supplies
source: RepairFAQ, alimentations à découpage | https://repairfaq.org/sam/smpsfaq.htm
Réglage : couplage alternatif, bande limitée à 20 MHz, sonde au plus près du condensateur de sortie.
Sonde : retire le long fil à pince, qui capte les parasites. Utilise le petit ressort de masse.
Charge : mesure à la charge prévue par la fiche technique, souvent la pleine charge.
Lecture : une ondulation à 100 Hz (réseau 50 Hz redressé) accuse le condensateur d'entrée. Une ondulation à plusieurs dizaines de kHz accuse ceux de sortie.

## mesure-relais | Tester un relais
mots: relais bobine contacts collés claque tester 12v tester relais commutation
danger: Les contacts d'un relais peuvent porter 220 V. Retire le relais ou débranche l'appareil.
source: DigiKey, test d'un relais | https://forum.digikey.com/t/how-to-test-a-power-relay-with-a-multimeter-g7l-2a-tub/19552/3
Au repos : contrôle la continuité entre les contacts. Applique ensuite la tension de la bobine : les contacts doivent changer d'état.
Un claquement montre que la bobine marche, pas que les contacts sont bons.
Pas de tension sur la bobine : la panne est avant, souvent le transistor de commande.
Contacts collés : la charge reste alimentée, même bobine coupée. Remplace le relais.

## mesure-usb-c | Lire un testeur USB-C pour diagnostiquer une charge
mots: usb-c testeur ampèremètre charge 15v 5v consommation négociation power delivery ne charge pas
source: iFixit, Switch qui ne s'allume pas | https://www.ifixit.com/Wiki/Nintendo_Switch_Will_Not_Turn_On
source: iFixit, Steam Deck qui ne charge pas | https://www.ifixit.com/Wiki/Steam_Deck_Not_Charging
source: Repair Wiki, Switch Lite | https://repair.wiki/w/Nintendo_Switch_Lite_Not_Charging
Branche le testeur entre le chargeur d'origine et l'appareil, puis lis la tension et le courant.
Switch : environ 15 V et 1,2 A en charge normale. Steam Deck au repos : environ 15 V et 1,6 A.
Bloqué à 5 V : l'appareil ne négocie pas. Suspecte le port, puis la puce de gestion USB-C (M92T36 sur Switch).
0 A : câble, port coupé, fusible ou batterie. Essaie le câble dans les deux sens : un seul sens qui marche accuse le port ou cette puce.
