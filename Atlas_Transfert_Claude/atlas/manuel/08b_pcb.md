# Atelier PCB
ouvre: pcb-open
fenetre: pcb-dialog

## atelier-pcb | Créer une carte électronique
montre: #pcb-new
reglages: pcb-idea pcb-model
saisie: pcb-idea=Un détecteur qui allume une LED quand il fait nuit, alimenté en 5 V.
questions: créer un pcb ; faire une carte électronique ; dessiner un circuit imprimé ; faire un schéma électronique ; atelier pcb
mots: pcb carte électronique circuit imprimé schéma électronique composants atelier kicad
voir: installer-kicad pcb-image pcb-corriger pcb-simulation pcb-gerber
L'Atelier PCB va de l'idée au fichier pour le fabricant : ton IA locale décrit le circuit, puis KiCad dessine le schéma, trace les pistes et contrôle la carte.
Pourquoi: Une IA qui discute sait seulement parler d'un circuit. Ici, chaque dessin sort d'un vrai logiciel d'électronique, qui refuse les erreurs qu'il connaît.
Comment: Ouvre « Assistant », puis « Atelier PCB ». | Décris ton circuit et appuie sur « Préparer le circuit », ou choisis un circuit modèle et appuie sur « Ouvrir ce modèle ». | Relis les composants et les fils. | Appuie sur « Simuler », puis sur « Fabriquer la carte ».
Exemple: Dans le chat, écris « crée-moi un PCB qui fait clignoter une LED ». Atlas propose un bouton qui ouvre l'atelier.
Conseil: Reste simple. Une petite IA réussit mieux dix composants que cinquante. Les circuits modèles sont essayés avec KiCad avant chaque version d'Atlas : ce sont les plus sûrs.

## installer-kicad | Installer KiCad
montre: #pcb-kicad
questions: installer kicad ; kicad est absent ; pourquoi il faut kicad ; le bouton fabriquer la carte est grisé ; désinstaller kicad ; kicad ne se télécharge pas
mots: kicad freerouting installer logiciel électronique traceur pistes
voir: atelier-pcb telechargement-bloque desinstaller
KiCad est un logiciel libre et gratuit pour dessiner des cartes. Atlas s'en sert pour le schéma, la carte, les contrôles et la simulation.
Pourquoi: Sans KiCad, tu peux préparer et corriger un circuit, mais ni le simuler ni le fabriquer.
Comment: L'installeur d'Atlas l'ajoute si sa case « KiCad » reste cochée. | Sinon, appuie sur « Installer KiCad » ici, ou passe par « Tout installer ». | Attends la fin du téléchargement, 1 Go. | Réponds « Oui » quand Windows demande l'autorisation. | Atlas télécharge ensuite le traceur de pistes, Freerouting, 123 Mo.
Exemple: Si tu as déjà KiCad 9 ou une version plus récente, Atlas la trouve tout seul.
Conseil: Garde 11 Go libres sur le disque de Windows. Si le téléchargement échoue, Atlas écrit la raison : appuie de nouveau sur « Installer KiCad ». Pour retirer KiCad, passe par la désinstallation d'Atlas ou par les Paramètres de Windows.

## pcb-image | Partir d'une photo ou d'un dessin de schéma
montre: #pcb-photo
reglages: pcb-photo-file pcb-checked
questions: transformer une image en pcb ; créer un pcb depuis une photo ; reproduire un schéma en photo ; scanner un schéma électronique
mots: photo image schéma dessin recopier convertir brouillon comparer pcb
voir: atelier-pcb pcb-corriger images-vision
Une IA qui voit regarde ton image et en recopie les composants et les fils. Le résultat est un brouillon, jamais une copie sûre.
Pourquoi: C'est plus rapide que tout écrire, à condition de vérifier.
Comment: Appuie sur « Partir d'une image » et choisis le fichier. | Appuie sur « Préparer le circuit ». | Compare chaque composant et chaque fil avec ton image, affichée à côté. | Corrige, puis coche « J'ai comparé chaque composant et chaque fil avec mon image ».
Exemple: Un schéma simple, dessiné droit et bien éclairé, avec des repères lisibles : R1, C1, U1.
Conseil: Tant que la case n'est pas cochée, Atlas ne fabrique pas la carte. La photo d'une carte déjà faite ne suffit pas : on n'y voit pas les pistes cachées.

## pcb-corriger | Corriger un circuit
ouvre: -
montre: #pcb-edit
reglages: pcb-name pcb-change
questions: modifier un circuit ; ajouter un composant à mon circuit ; que veut dire R1.2 ; relier deux broches ; le circuit est à corriger
mots: composant fil broche repère liaison valeur corriger modifier circuit masse gnd
voir: atelier-pcb pcb-simulation
Un circuit est une liste de composants et une liste de fils. Chaque fil relie des broches écrites « repère.broche » : R1.2 est la broche 2 de R1.
Pourquoi: C'est ici que tu vérifies le travail de l'IA, avant tout dessin.
Comment: Ouvre un circuit dans « Mes circuits ». | Déplie « Composants » ou « Fils » et change une ligne. | Appuie sur « Enregistrer » : Atlas refait ses vérifications. | Tu peux aussi écrire un changement, puis appuyer sur « Demander ».
Exemple: « Ajoute un interrupteur sur l'alimentation ». Si l'IA n'y arrive pas, ton circuit reste tel quel.
Conseil: Écris le courant d'un fil s'il dépasse 0,5 A : Atlas élargit alors la piste. GND est le nom de la masse.

## pcb-simulation | Simuler un circuit
ouvre: -
montre: #pcb-sim
questions: tester un circuit avant de le fabriquer ; simuler mon circuit ; voir la tension d'un fil ; ma led va-t-elle griller
mots: simulation simuler tension courant volt ampère oscilloscope courbe ngspice tester circuit
voir: pcb-corriger pcb-gerber
La simulation applique l'alimentation et calcule les tensions et les courants, comme si tu branchais un oscilloscope.
Pourquoi: Une LED sans bonne résistance ou une résistance trop chaude se voit avant d'acheter quoi que ce soit.
Comment: Appuie sur « Simuler ». | Passe la souris sur les courbes pour lire les valeurs. | Déplie « Tensions et courants » pour le détail. | Si le circuit a des boutons, coche ceux que tu tiens appuyés.
Exemple: Sur le modèle « Clignotant à NE555 », la sortie change environ une fois par seconde.
Conseil: Les microcontrôleurs, les capteurs et ce que tu branches sur les connecteurs ne sont pas simulés. Atlas écrit ce qu'il a laissé de côté. Un bon résultat encourage, mais ne remplace pas un essai réel.

## pcb-gerber | Obtenir les fichiers Gerber
ouvre: -
montre: #pcb-make
reglages: pcb-holes
questions: créer des fichiers gerber ; commander une carte pcb ; envoyer mon pcb au fabricant ; où sont mes fichiers gerber ; pourquoi il n'y a pas de fichier gerber
mots: gerber fabricant commander perçage pistes carte zip fichier drc erc trous fixation kicad
voir: pcb-danger pcb-simulation installer-kicad
« Fabriquer la carte » place les composants, trace les pistes, contrôle tout, puis prépare le ZIP Gerber que demande un fabricant.
Pourquoi: Les fichiers Gerber sont le langage commun des fabricants de cartes : une couche par fichier, et les trous à part.
Comment: Appuie sur « Fabriquer la carte » et attends, de quelques secondes à quelques minutes. | Regarde le schéma, les pistes et la carte en 3D. | Appuie sur « Télécharger » à côté de « Gerber pour le fabricant ». | « Tout enregistrer dans Documents » garde aussi le projet KiCad.
Exemple: Sur le site du fabricant, envoie le ZIP, garde 2 couches et 1,6 mm d'épaisseur, puis compare son aperçu avec celui d'Atlas.
Conseil: S'il reste une erreur, Atlas l'affiche et ne donne pas de Gerber. Commande d'abord la plus petite quantité, et essaie une carte avant de compter dessus. Atlas ne commande rien et n'envoie rien.

## pcb-danger | Circuits en 230 V ou avec une batterie au lithium
montre: -
questions: faire un circuit en 230 volts ; carte électronique sur le secteur ; circuit avec batterie lithium ; pourquoi atlas affiche un avertissement électrique ; atlas refuse mon circuit en 220 volts ; le composant serait détruit
mots: danger 230 volts secteur électrocution incendie lithium batterie avertissement isolement
voir: pcb-gerber atelier-pcb
Atlas refuse une carte alimentée par la prise de courant ou au-dessus de 60 V : pas de carte, pas de fichier Gerber. Si ton circuit parle seulement du secteur ou d'une batterie au lithium, il affiche un avertissement et attend ton accord.
Pourquoi: Le 230 V peut tuer et une batterie au lithium peut prendre feu. KiCad et Atlas ne vérifient ni les distances d'isolement ni les normes.
Comment: Lis le message rouge ou l'avertissement en haut du circuit. | Remplace le secteur par un bloc d'alimentation du commerce, en basse tension. | Pour le lithium, prends une batterie protégée et un module de charge du commerce.
Exemple: Si une puce reçoit trop de volts, si un régulateur doit fournir trop de courant ou si un composant n'est relié que d'un côté, Atlas bloque aussi la carte et dit pourquoi. Pour une lampe pilotée, garde la carte en 5 V et commande un module relais du commerce, déjà isolé.
Conseil: Appuyer sur « J'ai lu et compris le risque » débloque les fichiers, mais ne rend pas la carte sûre. Fais-la vérifier par une personne du métier. Une carte faite avec une version d'Atlas plus ancienne que la 0.47.2 est contrôlée de nouveau à l'ouverture : si elle passe en « À corriger », ne la commande pas.
