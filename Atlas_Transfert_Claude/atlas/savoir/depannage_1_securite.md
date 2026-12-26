# Sécurité avant toute réparation
domaine: depannage

## securite-secteur | Travailler sur un appareil branché au 220 V
mots: danger secteur 220 230 volts électrocution prise débrancher isolement ouvrir appareil sécurité règles
danger: Le 220 V et les condensateurs d'une alimentation peuvent tuer, même appareil débranché.
source: RepairFAQ, sécurité et alimentations | https://repairfaq.org/sam/smpsfaq.htm
source: Giangrandi, dépannage d'alimentations | https://giangrandi.org/electronics/smpsfix/smpsfix.shtml
Avant : débranche la fiche, ne te contente pas de l'interrupteur. Retire montre et bijoux. Ne travaille ni seul, ni fatigué.
Dedans : les radiateurs du côté primaire peuvent être reliés au secteur. Le gros condensateur garde environ 325 V après redressement du 230 V : décharge-le et contrôle 0 V avant de toucher.
Mesure sous tension : seulement si elle est indispensable, avec un transformateur d'isolement et une main hors de l'appareil. Un autotransformateur (Variac) n'isole pas.
Oscilloscope : sa masse est reliée à la terre. La poser sur le primaire d'une alimentation provoque un court-circuit. Ne supprime jamais la terre de l'oscilloscope.
Solution de rechange : remplacer le bloc d'alimentation complet évite tout travail sur le primaire.

## securite-condensateur | Décharger un condensateur sans danger
mots: décharger condensateur chargé haute tension résistance alimentation vider tension résiduelle
danger: Ne court-circuite jamais un gros condensateur avec un tournevis : étincelle, projection, pièce abîmée.
source: RepairFAQ, décharge des condensateurs | https://repairfaq.org/sam/smpsfaq.htm
source: RepairFAQ, réparation d'alimentations | https://www.repairfaq.org/REPAIR/F_SwitcherPS.html
Méthode : appareil débranché, relie les deux bornes par une résistance de puissance tenue par des pinces isolées. Attends, puis mesure en volts continus : il faut lire presque 0 V.
Valeurs : 2 kΩ 10 W convient à un condensateur de 400 µF 200 V, environ 1 seconde par 100 µF. Avec 20 kΩ 10 W, compte environ 1 minute pour 1000 µF.
Choix : la résistance et sa pince doivent tenir la tension présente. Ne compte pas sur la résistance de décharge de l'appareil : elle peut être coupée.
Recontrôle juste avant de toucher : un condensateur peut reprendre un peu de tension.

## securite-batterie | Batterie au lithium gonflée, chaude ou percée
mots: batterie lithium gonflée gonfle chauffe fumée percée téléphone ordinateur console feu pile accu
danger: Une batterie au lithium abîmée peut prendre feu. Ne la charge pas, ne la perce pas, ne la plie pas.
source: iFixit, batterie gonflée | https://www.ifixit.com/Wiki/What_to_do_with_a_swollen_battery
Chaude, fumée ou odeur : n'essaie pas de la retirer. Éloigne ce qui brûle, aère, ne respire pas les fumées et surveille de loin.
Gonflée mais froide : ne la recharge pas. Éteins l'appareil et place-le dans un récipient qui ne brûle pas, dehors si possible.
Retrait : lunettes, gants, outils en plastique, pièce aérée. Au moindre doute, laisse faire un réparateur.
Feu : étouffe avec du sable, utilise un extincteur mousse, ABC ou CO2, ou beaucoup d'eau, puis éloigne-toi et appelle les secours.
Ensuite : dépose-la en déchetterie ou en point de collecte. Ni poubelle, ni envoi par la poste.

## securite-micro-ondes | Four à micro-ondes : pourquoi ne pas l'ouvrir
mots: micro-ondes microonde four magnétron ne chauffe plus haute tension condensateur diode réparer étincelles
danger: Jusqu'à 5000 V avec un fort courant. C'est l'un des appareils les plus mortels à réparer.
source: RepairFAQ, fours à micro-ondes | https://repairfaq.org/sam/micfaq.htm
Sans ouvrir : essaie la prise avec un autre appareil et vérifie que la porte ferme bien.
Ce qui tombe en panne : les interrupteurs de sécurité de porte sont souvent en cause, selon RepairFAQ. Viennent ensuite fusible, fusible haute tension, protection thermique, diode, condensateur ou magnétron.
Technicien seulement : le condensateur haute tension reste chargé après débranchement, et le retour de la haute tension passe par le châssis. Il se décharge avec une résistance d'environ 100 kΩ prévue pour 5 kV, puis se contrôle.
Ne neutralise jamais un interrupteur de porte : il empêche la fuite de micro-ondes.
Solution de rechange : pour un appareil bon marché, le remplacement est souvent plus raisonnable que la réparation.

## securite-tube-cathodique | Vieux téléviseur ou moniteur à tube
mots: crt tube cathodique télé ancienne moniteur borne arcade haute tension anode décharger implosion
danger: Le tube garde plusieurs dizaines de milliers de volts et peut imploser.
source: iFixit, risques des tubes cathodiques | https://www.ifixit.com/Wiki/CRT_Repair_Risks_and_Safety
Ordre de grandeur : environ 1 kV par pouce de diagonale, soit 27 kV pour un tube couleur de 27 pouces.
Avant tout travail : appareil débranché, décharge l'anode vers la masse du tube avec un outil prévu pour cela, une seule main dans l'appareil. Attendre une journée réduit le risque mais ne remplace pas la décharge.
Ne tiens jamais le tube par son col et ne frappe pas sa surface. Le verre contient du plomb : déchetterie.
Solution de rechange : confie la partie haute tension à un spécialiste, garde pour toi les boutons, la prise et le nettoyage extérieur.

## securite-statique | Protéger une carte de l'électricité statique
mots: esd statique décharge électrostatique bracelet antistatique mémoire processeur mosfet manipuler carte
source: Dell, PC qui ne démarre pas | https://www.dell.com/support/kbdoc/en-us/000130881
source: Techspray, bombe de froid | https://techspray.com/using-freeze-spray-to-diagnose-faulty-electronics
Une décharge que tu ne sens pas peut abîmer un MOSFET, une mémoire ou un processeur.
Fais : débranche, touche une masse métallique, porte un bracelet antistatique, tiens la carte par ses bords et range les pièces dans un sachet antistatique.
Évite : tapis, pull en laine, sac plastique ordinaire. Une bombe de froid ordinaire crée aussi de la statique : prends un modèle antistatique.
Exception : n'utilise pas de bracelet relié à la terre pour mesurer un appareil ouvert et branché au 220 V.
