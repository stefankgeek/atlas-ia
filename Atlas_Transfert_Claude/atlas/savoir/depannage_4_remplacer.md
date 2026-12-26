# Choisir une pièce de remplacement
domaine: depannage

## remplacer-regles | Trouver un composant équivalent
mots: équivalent équivalence remplacer remplacement substitut composant introuvable obsolète alternative référence pièce compatible
source: Giangrandi, dépannage d'alimentations | https://giangrandi.org/electronics/smpsfix/smpsfix.shtml
source: RepairFAQ, alimentations à découpage | https://repairfaq.org/sam/smpsfaq.htm
Règle générale : tension, courant et puissance égaux ou supérieurs, même brochage, même boîtier, même rôle.
À ne pas « améliorer » : une résistance fusible ou ignifugée se remplace par la même, jamais plus puissante. Un fusible garde son courant et son type. Un condensateur de sécurité relié au secteur (X ou Y) se remplace par un modèle certifié de même classe.
Pièces d'alimentation : change aussi celles que la panne a pu fatiguer autour.
Ordre de recherche : référence exacte, même référence d'une autre marque, équivalent conseillé par un fabricant, puis pièce prélevée sur une carte identique.
Compare toujours les deux fiches techniques. Un site d'équivalences donne une piste, pas une preuve.
Achète chez un distributeur reconnu : les puces de console et les MOSFET sont souvent contrefaits.

## remplacer-mosfet | Équivalent d'un MOSFET
mots: mosfet équivalent remplacer irf rds vds vgs grille courant canal transistor alternative
source: Texas Instruments, équivalences de MOSFET | https://ti.com/lit/SSZT826
source: Giangrandi, dépannage d'alimentations | https://giangrandi.org/electronics/smpsfix/smpsfix.shtml
Dans l'ordre : 1. même type (canal N ou P), même boîtier et même brochage. 2. Tension VDS égale ou supérieure. 3. Résistance RDS(on) proche, à environ 20 % près, ou plus basse.
Vérifie ensuite : tension maximale de grille, tension de seuil proche, et RDS(on) donnée pour la tension de commande réelle (3,3 V, 4,5 V ou 10 V).
En découpage : la charge ou capacité de grille ne doit pas dépasser celle d'origine, sinon il chauffe malgré une bonne RDS(on).
Piège : une tension VDS bien plus haute que nécessaire donne souvent une RDS(on) plus élevée.

## remplacer-condensateur | Remplacer un condensateur électrolytique
mots: condensateur chimique remplacer valeur tension 105 degrés polarité esr équivalent µf volts recap
danger: Un condensateur monté à l'envers peut éclater. Repère le moins avant de dessouder.
source: DigiKey, questions sur les condensateurs | https://forum.digikey.com/t/faqs-for-aluminum-electrolytic-capacitors/52286
source: Giangrandi, dépannage d'alimentations | https://giangrandi.org/electronics/smpsfix/smpsfix.shtml
source: Altium, durée de vie des condensateurs | https://resources.altium.com/p/electrolytic-capacitor-lifespan
Valeurs : même capacité ou très proche, tension égale ou supérieure, 105 °C plutôt que 85 °C, faible ESR dans une alimentation à découpage.
Taille : diamètre, hauteur et écart des pattes doivent convenir.
Polarité : photographie avant de dessouder. Le trait marque le moins. Le dessin de la carte est parfois faux.
Durée de vie : elle double à peu près chaque fois que la température baisse de 10 °C. Éloigne-le d'un radiateur si tu le peux.
Vieux stock : après deux ans, un condensateur se réveille avec une tension montée lentement, à travers une résistance.

## remplacer-diode | Équivalent d'une diode ou d'un pont
mots: diode équivalent remplacer schottky rapide redressement pont 1n4007 uf4007 courant tension inverse
source: Giangrandi, dépannage d'alimentations | https://giangrandi.org/electronics/smpsfix/smpsfix.shtml
source: RepairFAQ, alimentations à découpage | https://repairfaq.org/sam/smpsfaq.htm
Tension inverse et courant : égaux ou supérieurs.
Vitesse : au moins aussi rapide que l'originale. Une 1N4007 convient au redressement 50 Hz, jamais au secondaire d'une alimentation à découpage.
Schottky : garde une Schottky, sa faible chute évite l'échauffement.
Si la nouvelle diode chauffe fort : elle est trop lente ou trop petite, ou un court-circuit reste en aval.

## remplacer-solutions | Quand la pièce est introuvable
mots: solution alternative introuvable pièce rare carte donneuse remplacer bloc module réparation impossible contourner rentable
source: iFixit, Switch qui ne s'allume pas | https://www.ifixit.com/Wiki/Nintendo_Switch_Will_Not_Turn_On
source: PNW Computers, étages d'alimentation | https://pnw-computers.github.io/IT-Manual/diagnostics/power_stages_diag/
Du plus simple au plus long :
1. Changer le sous-ensemble : bloc d'alimentation, nappe, connecteur, module.
2. Prendre la pièce sur une carte donneuse de la même référence.
3. Monter un équivalent après comparaison des fiches techniques.
4. Remplacer une alimentation basse tension morte par un module du commerce, de même tension et de courant suffisant, avec un fusible.
5. Confier la microsoudure à un atelier, ou remplacer la carte.
Une puce d'alimentation se remplace rarement par une autre référence : les brochages varient. Une puce liée à l'appareil (processeur, stockage chiffré) ne se transplante pas seule.
Compte le prix des pièces, le temps et le risque. Les données passent avant l'appareil.
