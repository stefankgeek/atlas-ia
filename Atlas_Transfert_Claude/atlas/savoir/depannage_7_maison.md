# Alimentations, électroménager et audio
domaine: depannage

## alim-decoupage | Alimentation à découpage en panne
mots: alimentation à découpage chargeur bloc secteur smps fusible tic tac siffle clignote primaire secondaire flyback réparer
danger: 325 V continus sur le condensateur d'entrée, même débranchée. Décharge et contrôle 0 V.
source: RepairFAQ, alimentations à découpage | https://repairfaq.org/sam/smpsfaq.htm
source: Giangrandi, dépannage d'alimentations | https://giangrandi.org/electronics/smpsfix/smpsfix.shtml
source: Mikrocontroller.net, discussion (allemand) | https://www.mikrocontroller.net/topic/517463
Morte, fusible coupé : transistor de découpage, pont de diodes ou varistance en court-circuit.
Morte, fusible bon : résistance de démarrage coupée, thermistance d'entrée, condensateur d'alimentation de la puce, puce.
Tic-tic régulier : court-circuit au secondaire, régulation coupée, ou charge trop faible.
Démarre lentement, LED qui clignote : condensateurs fatigués.
Siffle avec une tension basse : semi-conducteur en court-circuit ou protection active.
Ordre : regarde, contrôle le fusible, mesure les diodes et transistors, puis les condensateurs, puis la boucle de régulation.
Après un transistor grillé : contrôle aussi sa résistance de source (souvent moins de 1 Ω), sa grille, la puce et les diodes. Sinon le neuf grille aussitôt.
Solution de rechange : un bloc du commerce de même tension, même polarité et courant égal ou supérieur.

## lave-linge-chauffe | Lave-linge qui ne chauffe pas ou fait disjoncter
mots: lave-linge machine à laver ne chauffe pas eau froide résistance disjoncte ohms thermoplongeur électroménager
danger: Débranche la prise et ferme l'eau. Le lave-linge contient du 220 V et de l'eau.
source: Spareka, résistance de lave-linge | https://www.spareka.fr/comment-reparer/electromenager/lave-linge/comment-tester-et-remplacer-la-resistance-d-un-lave-linge
Mesure, fils retirés : la résistance chauffante lit entre 10 et 50 Ω. OL : coupée.
Fuite : entre une borne et le métal, aucune valeur même sur le calibre le plus haut. Une valeur explique le disjoncteur qui saute.
Résistance bonne : sonde de température, câblage, puis relais de chauffage sur la carte.
Remplacement : desserre l'écrou central sans le retirer, pousse, sors l'ensemble. Remets la neuve bien droite et serre pour éviter une fuite.
Le calcaire l'use : détartre selon la dureté de ton eau.

## lave-linge-vidange | Lave-linge qui ne vidange pas ou ne tourne pas
mots: lave-linge machine à laver vidange pompe eau reste tambour ne tourne pas charbons moteur courroie condensateur filtre
danger: Débranche la prise et prévois une bassine : il reste de l'eau.
source: Spareka, pompe de vidange | https://www.spareka.fr/comment-reparer/electromenager/lave-linge/comment-tester-et-changer-la-pompe-de-vidange-d-un-lave-linge
source: Livre « Réparer son lave-linge » (Normandie) | https://neci.normandie.fr/sites/default/files/2024-04/livre-lave-linge.pdf
Vidange : nettoie le filtre, contrôle le tuyau. L'hélice doit tourner par à-coups, pas librement. Bobine de la pompe : environ 200 à 250 Ω.
Tambour immobile : courroie sautée si le moteur tourne. Moteur silencieux : charbons, à changer sous 1 cm environ.
Ronflement ou odeur de brûlé : condensateur de démarrage. Même capacité, et tension au moins égale.
Pas de remplissage : bobine d'électrovanne entre 3000 et 4500 Ω, filtre d'arrivée à nettoyer.
Fait disjoncter : filtre antiparasite ou résistance.
Note le code d'erreur affiché : il donne le circuit concerné, pas forcément la pièce.

## lave-vaisselle | Lave-vaisselle en panne
mots: lave-vaisselle vidange ne lave pas fuite remplit pompe cyclage électrovanne pressostat anti-débordement
danger: Débranche la prise et ferme l'eau avant d'ouvrir le dessous.
source: Livre « Réparer son lave-vaisselle » (Normandie) | https://neci.normandie.fr/sites/default/files/2024-04/livre-lave-vaisselle.pdf
Ne vidange pas, le cas le plus courant : débris dans la turbine de la pompe, clapet antiretour bloqué, tuyau plié.
Lave mal : trous des bras bouchés, filtre sale, pompe de cyclage bloquée.
La pompe ronfle sans tourner : corps étranger ou condensateur, mesuré à 10 % près de sa valeur.
Ne se remplit pas ou sans arrêt : électrovanne (3000 à 4500 Ω), capteur de niveau encrassé.
S'arrête avec une alerte de fuite : eau dans le bac du dessous ou flotteur coincé. Trouve la fuite avant de le remettre.

## cafetiere | Cafetière ou machine à expresso
mots: cafetière expresso machine à café nespresso senseo ne chauffe pas thermofusible calcaire chaudière détartrer
danger: 220 V et eau chaude. Mesure seulement appareil débranché et froid.
source: Spareka, cafetière en panne | https://www.spareka.fr/comment-reparer/electromenager/cafetiere-et-expresso/pourquoi-ma-cafetiere-expresso-ne-fonctionne-plus
D'abord : détartre, un tiers de vinaigre blanc pour deux tiers d'eau si la notice l'accepte.
Mesures en continuité : cordon, interrupteur, puis fusible thermique de la chaudière. OL : il est coupé.
Fusible thermique : remplace-le par la même température et le même courant. Ne le relie jamais par un fil : c'est lui qui évite l'incendie.
Il a sauté pour une raison : calcaire, sonde ou relais collé.
Sonde : sa résistance doit changer avec la température.
Tout est bon : carte électronique, triac ou relais de chauffage.

## lampe-led | Ampoule ou lampe LED morte ou qui clignote
mots: ampoule led lampe clignote grillée spot variateur driver condensateur scintille plafonnier
danger: L'intérieur est relié au 220 V, même sur les LED. Coupe le disjoncteur et attends la décharge.
source: Selectra, ampoule LED qui clignote | https://selectra.info/energie/guides/conso/ampoule/clignote
source: CommentRéparer, lampe LED | https://www.commentreparer.com/18421/Lampe-eclairage/Lampe-a-diode-electroluminescente-LED-grillee-ou-clignotante
Clignote : variateur non prévu pour LED, interrupteur à voyant, douille desserrée. Essaie l'ampoule ailleurs.
Clignote partout : condensateur de l'alimentation interne, souvent bombé. Même capacité et même tension.
Éteinte : les LED sont en série, une seule coupée éteint tout. Un point noir la trahit. En mode diode, elle ne s'allume pas.
Solution de rechange : change l'ampoule, ou l'alimentation séparée du plafonnier par un modèle de même courant et de même plage de tension.
Odeur de brûlé ou douille noircie : coupe le circuit et appelle un électricien.

## batterie-outil | Batterie de perceuse ou de vélo qui ne charge plus
mots: batterie perceuse visseuse outil 18v vélo électrique trottinette cellule 18650 bms équilibrage ne charge plus
danger: Risque de feu et d'explosion. Ne force jamais la charge d'une batterie au lithium trop vidée ou abîmée.
source: SlashGear, pourquoi ne pas réanimer une batterie | https://www.slashgear.com/1978098/why-you-should-not-try-to-revive-dead-power-tool-battery/?zsource=aol
source: iFixit, batterie gonflée | https://www.ifixit.com/Wiki/What_to_do_with_a_swollen_battery
D'abord : autre chargeur et autre batterie sur le même outil, contacts propres, batterie à température ambiante.
Mesure sans danger : la tension aux bornes, et rien d'autre si tu n'es pas formé.
Cause fréquente : une cellule plus faible que les autres. Le circuit de protection bloque alors toute la charge, et il a raison.
Ne la relance pas avec une autre batterie ou une alimentation : une cellule descendue trop bas peut prendre feu plus tard.
Solution de rechange : batterie neuve, ou reconditionnement par un professionnel équipé pour souder et équilibrer les cellules.

## ampli-audio | Amplificateur sans son, avec ronflement ou en protection
mots: ampli amplificateur audio hifi pas de son ronflement protection enceinte souffle grésille transistor sortie
danger: Ses gros condensateurs restent chargés. Décharge-les avec une résistance, et n'essaie jamais avec un casque sur les oreilles.
source: RepairFAQ, amplificateurs | https://repairfaq.org/REPAIR/F_Pwr_Amp.html
D'abord : autre source, autres câbles, enceintes débranchées. L'ampli sort de protection sans enceinte : regarde l'enceinte et ses fils.
Mesure la tension continue sur la sortie, sans enceinte : 0,3 V ou plus indique une panne. Ne rebranche pas d'enceinte, elle grillerait.
Transistors de sortie : ils meurent en court-circuit, facile à voir au multimètre. Contrôle les résistances d'émetteur, moins de 1 Ω.
Ronflement grave : condensateurs de filtrage ou masse. Grésillement : potentiomètre ou relais oxydé.
Après réparation : ampoules de faible puissance en série avec les tensions + et -, puis règle le courant de repos. Environ 10 à 30 mV sur les résistances d'émetteur.
Remplace les transistors par paires et contrôle leurs transistors de commande.
