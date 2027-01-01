# Mini-datacenter
ouvre: parc-open
fenetre: parc-dialog

## mini-datacenter | Réunir la puissance de tes appareils
reglages: parc-mode parc-auto
questions: que tout appareil relié prête sa puissance ; mini datacenter ; réunir la puissance de mes appareils ; utiliser plusieurs pc et téléphones ensemble ; quel mode de calcul choisir ; économie d'énergie du calcul
mots: datacenter puissance appareils pool distribué mode performance économie énergie capacité
voir: parc-intensif parc-ajouter parc-ia parc-limites parc-securite
Tes PC, téléphones, tablettes, Raspberry Pi et NAS peuvent aider Atlas. Chacun reçoit seulement ce qu'il sait faire, et un appareil qui ralentit l'ensemble est laissé de côté.
Pourquoi: Tu profites d'appareils que tu as déjà, sans abonnement et sans service sur Internet.
Comment: Ouvre « Appareils connectés », puis « Mini-datacenter », et appuie sur « Démarrer ». Un téléphone relié le démarre tout seul. | « Tout appareil relié prête sa puissance » est coché d'avance : chacun travaille dès sa connexion. |  « Automatique » convient à presque tout le monde. | « Performance » garde tous les appareils prêts, et ce PC prend lui-même ses notes de fond tant qu'il est libre. | « Intensif » fait travailler tes appareils sans temps mort. | « Capacité maximale » utilise d'abord leur mémoire. | « Économie d'énergie » choisit la réponse qui consomme le moins. | « Apprentissage continu » lance une petite expérience par quart d'heure, même sans autre appareil.
Exemple: PC allumé, vieux portable branché, mode Automatique : le PC répond, le portable entraîne de petits réseaux.
Conseil: Demande dans le chat « Vois-tu les téléphones connectés ? » : Atlas répond avec leur état réel. Une IA en ligne ne le reçoit jamais. Ajoute, change ou retire une machine ou une carte quand tu veux : Atlas la mesure de nouveau et s'adapte. Les mémoires des appareils ne fusionnent pas : chacun garde sa part et le réseau les relie. Les watts marqués « estimés » sont des ordres de grandeur, le reste est mesuré.

## parc-intensif | Faire travailler tes appareils à fond
reglages: parc-mode
questions: mes appareils ne travaillent pas assez ; calcul trop léger sur mes pc et téléphones ; mode intensif ; utiliser la carte graphique de mon autre pc ; le calcul s'arrête quand je bouge la souris
mots: intensif fond puissance maximum carte graphique gpu cuda pytorch souris jeu ralentir téléphone chauffe
voir: parc-puissance parc-limites parc-reseaux savoir-partage
Avec le mode « Intensif », chaque appareil relié reçoit un nouveau travail dès qu'il a fini le précédent. Coupé au départ.
Pourquoi: Dans les autres modes, Atlas lance au plus une petite expérience par quart d'heure : tes appareils attendent presque tout le temps.
Comment: « Appareils connectés », « Mini-datacenter », puis « Mode » : choisis « Intensif ». | Monte le curseur de chaque appareil. Sur un autre PC, monte aussi celui de « Mes autres PC », « Ce que ce PC prête » : le plus bas des deux gagne. | Chaque appareil entraîne des réseaux à sa taille, sur sa carte graphique si c'est possible. | Tes autres PC relisent aussi tes fiches et préparent l'index, si tu leur donnes ce type de contenu dans « Ce que ce PC partage ». | Pour revenir au calme, remets « Automatique ».
Exemple: Le PC du salon entraîne des réseaux sur sa carte graphique pendant que tu écris un courrier dessus ; tu lances un jeu, il baisse sa part, puis remonte à la fin.
Conseil: La carte graphique d'un autre PC sert s'il a Atlas, le moteur d'entraînement (PyTorch) et une carte compatible, avec 1,5 Go libre. Sinon son processeur travaille. Le petit modèle de l'index doit être le même sur les deux PC. Ce PC garde sa puissance pour te répondre. Un téléphone doit être branché, page ouverte ; il reste bien plus faible qu'un PC. Le navigateur cache sa température : Atlas utilise moins de cœurs quand sa vitesse chute. Tout cela consomme plus d'électricité, et n'accélère pas les réponses du chat.

## parc-autres-pc | Inviter un autre PC d'un clic
ouvre: pcs-open
fenetre: pc-dialog
reglages: pc-bell pc-home bell-time
questions: inviter un autre pc ; relier deux pc sans copier de lien ; prêt éphémère ou permanent ; mon autre pc n'apparaît pas ; accepter une invitation ; relier deux pc sans tailscale
mots: inviter invitation bouton accepter éphémère permanent autre pc code tailscale réseau local sonnette
voir: savoir-partage reseau-calcul parc-puissance parc-securite
Ton PC trouve tes autres PC où Atlas est ouvert. Tu cliques sur « Inviter », tu acceptes sur l'autre PC, et c'est relié : aucun lien à copier.
Pourquoi: Le plus difficile était de transporter le lien. Ici il voyage tout seul, chiffré, entre tes deux PC.
Comment: Ouvre Atlas et Tailscale sur les deux PC, avec le même compte. | Sur le PC à aider : « Appareils connectés », « Mes autres PC », puis « Inviter ». | Sur l'autre PC, une fenêtre s'ouvre : vérifie que le code est le même. | Règle la puissance, choisis la durée, puis « Accepter ». | Pour 1, 4, 12 ou 24 heures, le prêt s'arrête tout seul, ou dès que tu fermes Atlas. « Toujours » reprend à chaque ouverture. | Atlas demande ensuite, sur chaque PC, ce que tu veux partager.
Exemple: Le soir, le PC fixe invite le PC du salon pour 4 heures à 80 %.
Conseil: Les deux Atlas doivent avoir la version 0.63.0 ou plus, et 0.75.0 pour choisir ce qui se partage. Sans Tailscale, coche « Aussi sur le réseau de la maison » sur les deux PC : rien ne sort alors de chez toi, mais Windows peut demander une autorisation, et son pare-feu bloque souvent un réseau classé « Public ». Tailscale connaît le nom et l'adresse de tes appareils, jamais ce qu'ils s'échangent.

## travail-distance | Confier un travail à ton autre PC
ouvre: pcs-open
fenetre: pc-dialog
montre: #pc-work-panel
questions: atlas peut-il travailler sur mon autre pc ; bureau à distance ; utiliser un logiciel d'un autre pc ; confier un travail à distance ; autoriser un pc à commander celui-ci
mots: distance autre pc bureau travail confier télécommande salon
voir: parc-autres-pc confier-travail logiciels-pc acces-total
Tu écris le but ici, et l'Atlas de l'autre PC fait le travail là-bas. Coupé au départ, sur chaque PC.
Pourquoi: Pas besoin de changer de chaise ni d'un bureau à distance : l'autre PC se sert de ses propres logiciels et de ses propres fichiers.
Comment: Relie les deux PC dans « Mes autres PC ». | Sur le PC qui travaillera, active l'interrupteur de « Travail confié à ce PC ». | Ouvre là-bas les lieux et les logiciels utiles, dans son « Accès d'Atlas ». | Ici, dans « Confier un travail », choisis ce PC dans « Sur quel PC ». | Suis les étapes et réponds à ses demandes d'accord sous « Travaux sur tes autres PC ».
Exemple: Depuis le fixe : « Range les téléchargements », sur le PC du salon, avec le dossier D:\Téléchargements.
Conseil: Ne le permets qu'entre tes propres PC : celui qui confie le travail répond aussi aux demandes d'accord. Les commandes, Google et les connecteurs ne servent jamais à distance. Couper l'interrupteur, ou tenir Échap sur l'autre PC, arrête tout là-bas. Les deux Atlas doivent avoir la version 0.77.0 ou plus.

## savoir-partage | Partager l'apprentissage entre tes PC
ouvre: pcs-open
fenetre: pc-dialog
montre: #pc-linked
questions: partager l'apprentissage entre mes pc ; synchroniser deux atlas ; est-ce que mes pc apprennent ensemble ; partager avec plusieurs pc ; retirer ce qui vient d'un autre pc ; mes discussions sont-elles partagées
mots: partager partage apprentissage synchroniser synchronisation réseaux neurones fiches index lexique pc reliés plusieurs retirer
voir: partage-choix versions-remplacees parc-autres-pc parc-reseaux
Ce qu'un PC apprend sert aussi aux autres, dans les deux sens, avec deux PC ou plus. Toutes les minutes, ils comparent ce qu'ils savent et s'envoient seulement ce qui manque.
Pourquoi: Un site lu ou un réseau entraîné sur un PC n'est plus à refaire sur l'autre.
Comment: Ouvre « Mes autres PC », partie « Tes PC reliés ». | Sous chaque PC, lis ce qu'il donne, ce qu'il reçoit et ce qui reste à copier. | « Choisir ce qui est partagé » change tes réponses quand tu veux. | « Retirer ce qui vient de ce PC » enlève d'ici ce qu'il a envoyé et arrête la réception. L'autre PC garde tout.
Exemple: Le portable lit un site le soir ; le lendemain, le PC fixe répond avec ses fiches.
Conseil: Tes discussions ne partent jamais, ni les leçons et corrections qui en viennent. Avec trois PC ou plus, le PC principal fait le relais : s'il est éteint, l'échange attend son retour. Un PC absent rattrape son retard en revenant. Un réseau reçu repasse l'examen ici, et il faut PyTorch. L'index voyage avec son texte, donc il n'est pas à refaire. Une leçon ou un souvenir supprimé l'est aussi sur les PC avec qui tu le partages. Un prêt de quelques heures ne partage que les réseaux et les exercices. Des dizaines de milliers de documents demandent plusieurs minutes la première fois.

## partage-choix | Choisir ce que ce PC donne et reçoit
ouvre: pcs-open
fenetre: share-dialog
montre: #share-types
questions: veux-tu partager avec ce pc ; choisir ce que je partage avec un autre pc ; partager mes souvenirs entre pc ; partager mes documents avec un autre pc ; ne rien partager avec un pc
mots: donner recevoir question accord privé souvenirs notes documents cocher case tous mes pc
voir: savoir-partage versions-remplacees dossier-donnees
Quand deux PC sont reliés, Atlas pose les mêmes questions sur chacun : que veux-tu donner, et que veux-tu recevoir ? Rien ne part sans les deux accords.
Pourquoi: Tu gardes la main sur chaque type de données, dans chaque sens.
Comment: Coche « Donner » et « Recevoir » pour chaque type. | Les réseaux, fiches, leçons, skills et mots du lexique sont cochés d'avance. | Les souvenirs, notes et documents sont privés : à toi de les cocher. | Pour un type privé, choisis « Seulement pour ce PC » ou « Pour tous mes PC reliés ». | « Valider ce choix », puis réponds aussi sur l'autre PC.
Exemple: Tu coches « Donner » pour les fiches ici et « Recevoir » là-bas : les fiches d'ici arrivent sur l'autre PC.
Conseil: « Plus tard » ne partage rien de nouveau : la question revient à la prochaine ouverture. La question est aussi posée pour les PC déjà reliés. Décocher arrête les envois, mais ce qui est déjà copié reste sur l'autre PC : utilise là-bas « Retirer ce qui vient de ce PC ». Un skill reçu arrive éteint. Un texte qui contient un mot de passe ou une clé n'est pas envoyé quand Atlas le reconnaît ; il peut en manquer.

## versions-remplacees | Reprendre une version remplacée par un autre PC
ouvre: pcs-open
fenetre: versions-dialog
montre: #versions-list
questions: reprendre l'ancienne version d'une note ; un autre pc a remplacé ma note ; deux versions différentes sur deux pc ; récupérer une version remplacée
mots: version ancienne remplacée conflit récente reprendre note document souvenir
voir: savoir-partage partage-choix
Si la même note change sur deux PC, la plus récente gagne. L'ancienne n'est pas perdue : elle reste ici 60 jours.
Pourquoi: Une modification faite sur un autre PC ne doit pas effacer ton travail sans retour possible.
Comment: Ouvre « Mes autres PC ». | Appuie sur « Versions remplacées » : le bouton apparaît seulement s'il y en a. | Appuie sur « Reprendre » à côté de la bonne version.
Exemple: Tu as corrigé une note ici, puis une autre fois sur le portable. Tu peux reprendre celle d'ici.
Conseil: La version reprise redevient la plus récente et part aussi vers les autres PC. Atlas garde les 500 dernières. Une page ou une fiche que tu as modifiée ici n'est jamais remplacée. L'heure des deux PC doit être juste, car c'est elle qui décide.

## parc-puissance | Choisir la puissance prêtée, en %
ouvre: pcs-open
fenetre: pc-dialog
montre: #pc-lent
questions: régler le pourcentage de puissance partagée ; limiter la puissance prêtée ; combien de puissance prêter ; le pc est lent quand il prête sa puissance ; prêter seulement quand je ne suis pas là
mots: puissance pourcentage curseur slider maximum prêter partage limite cœurs carte graphique pause
voir: parc-releve parc-autres-pc parc-limites
Un curseur de 10 à 100 % fixe la part de chaque appareil qu'Atlas peut utiliser au plus.
Comment: Sur le PC qui prête : « Mes autres PC », « Ce que ce PC prête ». | Sur le PC aidé : « Mini-datacenter », sous chaque appareil, y compris « Ce PC ». | Si les deux réglages diffèrent, le plus bas gagne. | « Quand tu te sers de cette machine » a trois choix. « Intelligent », choisi d'avance : la souris, le texte ou une vidéo n'arrêtent rien, et la part baisse petit à petit si un jeu ou un gros logiciel a besoin de puissance. « Toujours à fond » ne baisse pas. « Attendre que je parte » reprend après 2 minutes sans souris ni clavier. | Le changement s'applique en quelques secondes, sans couper le prêt.
Exemple: À 50 %, un PC de 16 cœurs en prête 8, avec la moitié de sa mémoire libre.
Conseil: Une carte graphique ne se ralentit pas : à 50 %, elle écrit un texte à pleine vitesse, puis se repose aussi longtemps. Quand elle porte une partie de l'IA du chat, seule sa mémoire est limitée. Si l'Atlas du PC qui prête te répond, il arrête aussitôt son travail pour l'autre. « Intelligent » règle l'entraînement des petits réseaux ; un texte en cours va jusqu'au bout. « Attendre que je parte » marche sous Windows et macOS. Trop de chaleur, une batterie basse ou une mémoire presque pleine mettent toujours en pause.

## parc-releve | Quand une machine s'éteint
ouvre: pcs-open
fenetre: pc-dialog
reglages: pc-relay
questions: que se passe-t-il si un pc tombe en panne ; un appareil s'éteint pendant un calcul ; continuer le travail quand le pc principal est éteint ; reprendre un entraînement interrompu ; coupure de courant pendant un entraînement ; mon pc travaille alors que l'autre est éteint
mots: panne tombe éteint coupure relève reprise continuer secours interrompu sauvegarde pc principal
voir: parc-reseaux parc-autres-pc parc-puissance savoir-partage
Si une machine s'éteint, les autres continuent. Le travail repart du dernier point gardé, pas de zéro.
Pourquoi: Une coupure, une batterie vide ou un PC qu'on ferme ne fait plus perdre un long entraînement.
Comment: Rien à régler. | Un appareil s'éteint : une autre machine reprend son entraînement. | Ton PC principal s'éteint : sans nouvelles pendant une minute, chaque PC relié pour toujours continue l'expérience de son côté. | Il revient : il récupère le travail fait sans lui, puis refait l'examen. | Pour l'empêcher, sur le PC qui prête : « Mes autres PC », puis décoche « Continuer le travail si l'autre PC s'éteint ».
Exemple: Le PC fixe s'éteint à la manche 5 sur 15. Le portable avance jusqu'à la manche 11. Au retour, le PC fixe reprend à la 12.
Conseil: Au plus une dizaine de secondes de calcul se perd, ou une manche si c'est le PC principal qui tombe. Le PC qui continue ne dépasse pas la puissance que tu as choisie, et s'arrête si tu lui parles. « Tout arrêter », ou éteindre le mini-datacenter, n'est pas une panne : personne ne continue. Cela concerne les petits réseaux. Chaque PC répond dans son propre chat avec sa propre IA. Un téléphone ou un Raspberry Pi relié seulement au PC principal attend son retour. Il faut la version 0.71.0 sur les deux PC.

## parc-ajouter | Ajouter un appareil au mini-datacenter
montre: #parc-add
questions: ajouter un appareil au mini datacenter ; relier un raspberry pi ; relier un nas synology ; ajouter une tablette android ; détection automatique des appareils
mots: ajouter relier invitation qr code raspberry nas synology linux mac termux détection
voir: parc-autres-pc mini-datacenter parc-telephone parc-securite
Un appareil se relie avec une invitation valable 10 minutes, une seule fois.
Comment: Appuie sur « Ajouter un appareil ». | Téléphone ou tablette : « Relier un téléphone », sans rien installer d'autre que Tailscale. | Android écran éteint : ouvre « Android avec Termux », installe Termux depuis F-Droid et colle la ligne dedans. | Raspberry Pi, NAS, Linux ou Mac : colle la même ligne dans un terminal. Il faut Python 3.7 ou plus récent. | Autre PC : ouvre Atlas dessus, puis invite-le d'un clic dans « Mes autres PC ».
Exemple: Sur un Raspberry Pi, la ligne copiée installe le client, le relie et le lance à chaque démarrage.
Conseil: Hors de chez toi, installe Tailscale sur les deux appareils. « Détection automatique » montre les appareils que ton PC connaît déjà, sans rien leur envoyer. Pour arrêter le démarrage automatique sur l'appareil : python3 ~/.atlas-appareil/appareil.py demarrage non.

## parc-ia | Faire tourner une IA sur plusieurs appareils
reglages: parc-model
questions: ia plus grosse que ma mémoire ; utiliser le ssd pour une grosse ia ; mélanger carte nvidia et amd ; répartir une ia sur plusieurs appareils ; charger une ia trop grosse pour mon pc ; optimiser automatiquement le calcul distribué ; démarrer le calcul distribué ; répartir les experts moe
mots: répartir réparti distribué couches experts moe optimiser essais mémoire trop grosse ssd disque nvidia amd
voir: mini-datacenter modele-reparti second-moteur parc-limites
Quand une IA ne tient pas sur ce PC, Atlas pose une partie de ses couches ou de ses experts sur d'autres appareils. Ce qui ne tient nulle part est relu sur le SSD.
Pourquoi: Tu peux charger une IA plus grosse. En échange, le réseau ralentit chaque mot : si l'IA tient déjà sur ta carte graphique, ton PC seul est presque toujours plus rapide.
Comment: Choisis une IA du chat : une IA qui sert à l'index de la mémoire n'écrit pas et ne se répartit pas. | « Optimiser automatiquement » essaie pour de vrai le PC seul, les couches réparties, les experts à part et l'écriture anticipée, puis garde le meilleur. Compte quelques minutes. | « Démarrer le calcul distribué » fait un seul essai, avec les appareils. | « L'utiliser dans le chat » choisit cette répartition pour tes prochaines questions.
Exemple: Le tableau montre la vitesse réelle de chaque façon de faire, en tokens par seconde.
Conseil: Choisis une IA « MoE » pour dépasser ta mémoire : à chaque mot, seuls quelques experts servent, donc le SSD relit bien moins. Même ainsi, compte plusieurs secondes par mot si une grande part reste sur le disque. Des cartes AMD et NVIDIA peuvent travailler ensemble. Relie les appareils par câble si tu peux. Si l'un d'eux disparaît pendant une réponse, Atlas la reprend sans lui après quelques secondes, à condition que l'IA tienne encore. L'IA d'origine reste dans la liste, inchangée.

## parc-limites | Choisir ce qu'un appareil prête
montre: #parc-devices
questions: limiter la puissance d'un appareil ; calculer seulement pendant la charge ; température maximale d'un appareil ; batterie minimale ; combien de cœurs prêter ; retirer un appareil du mini datacenter
mots: limite cœurs ram batterie charge secteur température chaleur ressources autorisées retirer
voir: parc-puissance mini-datacenter parc-securite
Chaque appareil a ses propres limites : cœurs, mémoire, température, batterie, et ce qu'il accepte de faire.
Comment: Le curseur « Puissance prêtée au plus » suffit presque toujours. | Pour aller plus loin, ouvre « Configurer les ressources autorisées » sous l'appareil. | 0 veut dire automatique : la part choisie avec le curseur. | « Seulement pendant la charge » protège la batterie d'un téléphone. | Appuie sur « Enregistrer ».
Exemple: Téléphone : 4 cœurs, seulement pendant la charge, 40 °C de batterie au plus.
Conseil: Un appareil trop chaud ou à la batterie basse s'arrête tout seul. Tu peux aussi poser des limites sur l'appareil lui-même : les plus prudentes l'emportent toujours. « Non lisible » veut dire que le système cache sa température ; c'est le cas de Windows.

## parc-reseaux | Entraîner de petits réseaux à plusieurs
reglages: parc-task parc-how parc-cycles parc-multiplier parc-learn-auto
questions: entraîner des réseaux sur plusieurs appareils ; concours d'architectures ; apprentissage fédéré ; que font mes appareils au repos
mots: entraîner réseaux neurones concours architectures commun fédéré dnge expérience appareils
voir: parc-releve mini-datacenter dnge-anre reflexes
Tes appareils peuvent entraîner ensemble de tout petits réseaux de neurones, pour l'usine neuronale d'Atlas.
Pourquoi: Même un vieux téléphone peut entraîner un petit réseau. C'est le travail qui se partage le mieux.
Comment: Sans rien faire : quand un appareil relié est mesuré, disponible et autorisé à calculer, Atlas lance une expérience si la case de démarrage automatique et le mode du mini-datacenter l'autorisent. Les expériences périodiques continuent comme avant. Un appareil supplémentaire rejoint les tâches en cours, sans créer une seconde expérience. Ce PC se repose, et il la continue seul si l'appareil s'en va, là où il en était. Le mode économie ne lance pas ces expériences automatiquement. | Pour en lancer une toi-même, choisis un exercice. | « Concours d'architectures » : huit réseaux partent, les moins bons sont éliminés. | « Entraînement en commun » : chaque appareil apprend sur sa part des exemples, puis Atlas fait la moyenne. | « Agrandir le réseau en service » : tes machines lui ajoutent des neurones ou des couches, et le grand ne le remplace que s'il répond mieux. | « Perfectionner un réseau existant » reprend les poids sauvegardés, ou ceux du réseau en service. | « Entraînement intensif » : pendant 10 minutes par cycle, chaque appareil reçoit un nouveau réseau à sa taille dès qu'il a fini. | Choisis 1 à 1 000 cycles et un multiplicateur de ×1 à ×10, aussi utilisés pour les prochaines expériences automatiques. 1 ×1 garde le budget d'origine. Le concours prolonge le réseau sélectionné, le commun répète les tours ; chaque tâche reste courte. | Appuie sur « Lancer l'expérience ». La progression indique les étapes terminées, le temps écoulé et une estimation du temps restant. Le bouton d'arrêt conserve le dernier point de sauvegarde.
Exemple: « Inverser une suite de 5 chiffres », entraîné en commun par un PC et un téléphone.
Conseil: Ton IA principale n'est jamais modifiée par une autre machine. Ce PC refait chaque note et garde un test que personne n'a vu : un réseau moins bon que celui en service est refusé. Pour le mettre en service, ce PC a besoin de PyTorch ; sans lui, le réseau est gardé de côté. Les exercices sont modulaires : 7 exercices initiaux, 15 familles de problèmes générés (dont proportionnalité, décalages binaires, énergie électrique et résistances en série), avec d'autres niveaux ouverts progressivement. Les entraînements longs peuvent durer des heures ou des jours ; ce n'est pas une accélération ×10 du matériel ni une garantie de progrès. Ces petits réseaux ne réentraînent pas directement ton modèle de chat.

## parc-petites | Répartir les notes et les fiches entre tes machines
reglages: parc-small
questions: répartir l'apprentissage sur toutes les machines ; qui écrit les fiches ; installer une petite ia sur un appareil ; confier des tâches à une petite ia ; faire travailler le téléphone pendant que je discute
mots: petite ia appareil texte tâche fond installer qwen
voir: parc-limites mini-datacenter travail-a-plusieurs
Quand Atlas lit un site, chaque machine libre prend une page ou une fiche pendant que ton PC fait la suivante. Un appareil sans Atlas reçoit une petite IA, une seule fois ; un PC qui a Atlas prête aussi la sienne, sans la modifier.
Pourquoi: Les notes de l'Explorateur et d'« Apprendre un site » n'occupent plus ta carte graphique.
Comment: Les petites IA prennent les notes. Une fiche demande une IA au moins à moitié aussi grosse que celle de ton PC. | Rien à faire si « Tout appareil relié prête sa puissance » est coché : Atlas mesure l'appareil, puis lui installe une IA adaptée. | Pour choisir une autre IA sur un PC, un Raspberry Pi ou Termux : sous l'appareil, ouvre « Configurer les ressources autorisées », puis « Installer cette IA ». | Pour refuser : au même endroit, décoche « Faire tourner une petite IA ». | La case ci-dessus lui confie aussi des travaux plus difficiles pendant que tu discutes.
Exemple: Un téléphone de 8 Go reçoit Qwen3 1.7B, 1,3 Go, en wifi.
Conseil: Ton PC contrôle chaque texte reçu : une information dont le nombre n'est pas dans la page lue est retirée, et si la moitié est douteuse il refait le travail. Un téléphone est bien plus lent qu'une carte graphique : une page à lire lui prend souvent quelques minutes. Ton PC reste libre, mais une longue lecture avance moins vite ; le mode « Performance » la rend au PC. Si l'appareil part, le PC reprend. Sans la case, Atlas n'utilise qu'une IA au moins à moitié aussi grosse que celle du PC : une petite IA se trompe plus souvent.

## parc-rejoindre | Prêter ce PC à un autre Atlas
reglages: parc-invitation
saisie: parc-invitation=atlas:192.168.1.20:47814:12345678:empreinte-de-l-autre-pc
questions: prêter mon pc à un autre atlas ; l'autre pc ne répond pas ; rejoindre ne marche pas ; coller une invitation ; relier deux pc windows au mini datacenter ; ne plus prêter ce pc
mots: prêter rejoindre invitation autre pc windows aider
voir: parc-autres-pc parc-puissance parc-securite
Le plus simple est l'invitation d'un clic, dans « Mes autres PC ». Coller une invitation reste possible quand les deux PC ne se trouvent pas.
Comment: Sur le PC qui sera aidé, « Ajouter un appareil », puis copie la ligne « atlas: » sous « Un autre PC ». | Sur le PC qui aide, colle-la et appuie sur « Rejoindre ». | « L'autre PC ne répond pas » : allume Tailscale sur les deux PC, et vérifie que le mini-datacenter de l'autre est démarré. | « Ne plus prêter ce PC » coupe tout et efface le lien.
Exemple: Le PC fixe garde tes discussions, le portable lui prête sa mémoire.
Conseil: Quand Windows classe le réseau en « Public », son pare-feu bloque la liaison directe ; Tailscale l'évite. Rien n'est partagé tant que tu n'as pas répondu sur les deux PC. Atlas doit rester ouvert sur les deux PC, à la même version.

## parc-telephone | Faire calculer un iPhone ou un Android sans rien installer
ouvre: phone-open
fenetre: phone-dialog
montre: -
questions: pourquoi mon téléphone ne partage pas sa puissance ; pourquoi mon téléphone est une télécommande ; faire calculer mon iphone ; prêter la puissance de mon téléphone ; onglet calcul du téléphone ; calcul écran éteint
mots: iphone ipad android téléphone calcul onglet page puissance charge
voir: telephone-atlas parc-ajouter parc-limites
Un téléphone relié aide ton PC dès que sa page d'Atlas est ouverte : il entraîne de petits réseaux et, avec assez de mémoire, prend des notes. Aucune application à installer.
Comment: Relie le téléphone dans « Mon téléphone », puis garde sa page ouverte : il commence tout seul. | La première fois, un téléphone Android de 8 Go reçoit une petite IA de ton PC : 1,3 Go, seulement en wifi. | En haut de la page, « Relié · prêt à calculer » confirme que ça marche. Dans l'onglet « Calcul », le logo tourne lentement quand il attend, vite quand il calcule, et se fige en pause. Si les animations sont coupées sur le téléphone, par exemple par l'économie de batterie, son anneau s'éclaire doucement au lieu de tourner. | Pour arrêter : onglet « Calcul » du téléphone, « Arrêter ». Il ne reprend plus seul ; « Commencer », ou « Utiliser sa puissance » sur le PC, le relance.
Exemple: Pixel posé sur son chargeur, écran allumé : il lit les pages de l'Explorateur pendant que tu discutes sur le PC.
Conseil: Un iPhone entraîne seulement de petits réseaux. Il n'accélère pas les réponses du chat : une page ne peut pas prêter sa mémoire à une IA, ni travailler écran éteint : Apple et Google l'interdisent. Sur Android, Termux permet les deux. Sous 30 % de batterie, le téléphone se met en pause. En mode « Intensif », branché, il entraîne plusieurs réseaux à la fois, et en fait moins s'il chauffe.

## parc-securite | Sécurité et arrêt d'urgence du mini-datacenter
montre: #parc-stop
questions: arrêt d'urgence du mini datacenter ; le mini datacenter est-il sûr ; port 47814 ; port 47815 ; que voit tailscale ; qui peut rejoindre mon mini datacenter ; mes conversations partent-elles sur les appareils
mots: sécurité arrêt urgence chiffré port 47814 pare-feu empreinte jeton confidentiel
voir: ports-reseau parc-limites parc-ajouter
Tout est chiffré, chaque appareil a son propre jeton, et rien n'est ouvert vers Internet.
Pourquoi: Le programme de partage de mémoire de llama.cpp n'est pas sûr tout seul. Atlas ne l'expose jamais : il reste enfermé dans le lien chiffré de l'appareil.
Comment: « Arrêt d'urgence » coupe chaque calcul en quelques secondes. | « Tout éteindre » ferme en plus la porte. | « Retirer l'appareil » lui enlève l'accès tout de suite.
Exemple: Au premier démarrage, Windows demande s'il faut autoriser Atlas sur le réseau : accepte pour les réseaux privés seulement.
Conseil: La porte utilise le port 47814, les invitations le port 47815, et chacun refuse toute adresse extérieure à ta maison ou à Tailscale. Ne l'ouvre jamais sur ta box. Un appareil qui porte des couches d'une IA voit passer des calculs tirés de tes questions : n'ajoute que des appareils à toi. Le partage entre PC n'envoie jamais tes discussions.
