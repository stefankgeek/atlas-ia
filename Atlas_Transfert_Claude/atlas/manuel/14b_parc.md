# Mini-datacenter
ouvre: parc-open
fenetre: parc-dialog

## mini-datacenter | Réunir la puissance de tes appareils
reglages: parc-mode parc-auto
questions: que tout appareil relié prête sa puissance ; mini datacenter ; réunir la puissance de mes appareils ; utiliser plusieurs pc et téléphones ensemble ; quel mode de calcul choisir ; économie d'énergie du calcul
mots: datacenter puissance appareils pool distribué mode performance économie énergie capacité
voir: parc-ajouter parc-ia parc-limites parc-securite
Tes PC, téléphones, tablettes, Raspberry Pi et NAS peuvent aider Atlas. Chacun reçoit seulement ce qu'il sait faire, et un appareil qui ralentit l'ensemble est laissé de côté.
Pourquoi: Tu profites d'appareils que tu as déjà, sans abonnement et sans service sur Internet.
Comment: Ouvre « Appareils connectés », puis « Mini-datacenter », et appuie sur « Démarrer ». Un téléphone relié le démarre tout seul. | « Tout appareil relié prête sa puissance » est coché d'avance : chacun travaille dès sa connexion. |  « Automatique » convient à presque tout le monde. | « Performance » garde tous les appareils prêts, et ce PC prend lui-même ses notes de fond tant qu'il est libre. | « Capacité maximale » utilise d'abord leur mémoire. | « Économie d'énergie » choisit la réponse qui consomme le moins. | « Apprentissage continu » lance une petite expérience par heure, même sans autre appareil.
Exemple: PC allumé, vieux portable branché, mode Automatique : le PC répond, le portable entraîne de petits réseaux.
Conseil: Demande dans le chat « Vois-tu les téléphones connectés ? » : Atlas répond avec leur état réel. Une IA en ligne ne le reçoit jamais. Les mémoires des appareils ne fusionnent pas : chacun garde sa part et le réseau les relie. Les watts marqués « estimés » sont des ordres de grandeur, le reste est mesuré.

## parc-ajouter | Ajouter un appareil au mini-datacenter
montre: #parc-add
questions: ajouter un appareil au mini datacenter ; relier un raspberry pi ; relier un nas synology ; ajouter une tablette android ; détection automatique des appareils
mots: ajouter relier invitation qr code raspberry nas synology linux mac termux détection
voir: mini-datacenter parc-telephone parc-rejoindre parc-securite
Un appareil se relie avec une invitation valable 10 minutes, une seule fois.
Comment: Appuie sur « Ajouter un appareil ». | Téléphone ou tablette : « Relier un téléphone », sans rien installer d'autre que Tailscale. | Android écran éteint : ouvre « Android avec Termux », installe Termux depuis F-Droid et colle la ligne dedans. | Raspberry Pi, NAS, Linux ou Mac : colle la même ligne dans un terminal. Il faut Python 3.7 ou plus récent. | Autre PC Windows : installe Atlas dessus et colle l'invitation dans « Prêter ce PC à un autre Atlas ».
Exemple: Sur un Raspberry Pi, la ligne copiée installe le client, le relie et le lance à chaque démarrage.
Conseil: Hors de chez toi, installe Tailscale sur les deux appareils. « Détection automatique » montre les appareils que ton PC connaît déjà, sans rien leur envoyer. Pour arrêter le démarrage automatique sur l'appareil : python3 ~/.atlas-appareil/appareil.py demarrage non.

## parc-ia | Faire tourner une IA sur plusieurs appareils
reglages: parc-model
questions: répartir une ia sur plusieurs appareils ; charger une ia trop grosse pour mon pc ; optimiser automatiquement le calcul distribué ; démarrer le calcul distribué ; répartir les experts moe
mots: répartir réparti distribué couches experts moe optimiser essais mémoire trop grosse
voir: mini-datacenter modele-reparti second-moteur parc-limites
Quand une IA ne tient pas sur ce PC, Atlas peut poser une partie de ses couches ou de ses experts sur d'autres appareils.
Pourquoi: Tu peux charger une IA plus grosse. En échange, le réseau ralentit chaque mot : si l'IA tient déjà sur ta carte graphique, ton PC seul est presque toujours plus rapide.
Comment: Choisis l'IA. | « Optimiser automatiquement » essaie pour de vrai le PC seul, les couches réparties, les experts à part et l'écriture anticipée, puis garde le meilleur. Compte quelques minutes. | « Démarrer le calcul distribué » fait un seul essai, avec les appareils. | « L'utiliser dans le chat » choisit cette répartition pour tes prochaines questions.
Exemple: Le tableau montre la vitesse réelle de chaque façon de faire, en tokens par seconde.
Conseil: Relie les appareils par câble si tu peux. Si l'un d'eux disparaît pendant une réponse, Atlas la reprend sans lui après quelques secondes, à condition que l'IA tienne encore. L'IA d'origine reste dans la liste, inchangée.

## parc-limites | Choisir ce qu'un appareil prête
montre: #parc-devices
questions: limiter la puissance d'un appareil ; calculer seulement pendant la charge ; température maximale d'un appareil ; batterie minimale ; combien de cœurs prêter ; retirer un appareil du mini datacenter
mots: limite cœurs ram batterie charge secteur température chaleur ressources autorisées retirer
voir: mini-datacenter parc-securite parc-petites
Chaque appareil a ses propres limites : cœurs, mémoire, température, batterie, et ce qu'il accepte de faire.
Comment: Sous l'appareil, ouvre « Configurer les ressources autorisées ». | 0 veut dire automatique : la moitié des cœurs, et une part de la mémoire libre. | « Seulement pendant la charge » protège la batterie d'un téléphone. | Appuie sur « Enregistrer ».
Exemple: Téléphone : 4 cœurs, seulement pendant la charge, 40 °C de batterie au plus.
Conseil: Un appareil trop chaud ou à la batterie basse s'arrête tout seul. Tu peux aussi poser des limites sur l'appareil lui-même : les plus prudentes l'emportent toujours. « Non lisible » veut dire que le système cache sa température ; c'est le cas de Windows.

## parc-reseaux | Entraîner de petits réseaux à plusieurs
reglages: parc-task parc-how
questions: entraîner des réseaux sur plusieurs appareils ; concours d'architectures ; apprentissage fédéré ; que font mes appareils au repos
mots: entraîner réseaux neurones concours architectures commun fédéré dnge expérience appareils
voir: mini-datacenter dnge-anre reflexes
Tes appareils peuvent entraîner ensemble de tout petits réseaux de neurones, pour l'usine neuronale d'Atlas.
Pourquoi: Même un vieux téléphone peut entraîner un petit réseau. C'est le travail qui se partage le mieux.
Comment: Sans rien faire : quand un appareil relié est libre, Atlas lance une expérience, au plus une par heure. Ce PC se repose, et il la continue seul si l'appareil s'en va. | Pour en lancer une toi-même, choisis un exercice. | « Concours d'architectures » : huit réseaux partent, les moins bons sont éliminés. | « Entraînement en commun » : chaque appareil apprend sur sa part des exemples, puis Atlas fait la moyenne. | Appuie sur « Lancer l'expérience ».
Exemple: « Inverser une suite de 5 chiffres », entraîné en commun par un PC et un téléphone.
Conseil: Ce PC refait chaque note et garde un test que personne n'a vu. Un réseau moins bon que celui en service est refusé. Ces réseaux restent minuscules : ils ne rendent pas ton IA du chat plus savante.

## parc-petites | Confier des tâches de fond à l'IA d'un appareil
reglages: parc-small
questions: installer une petite ia sur un appareil ; confier des tâches à une petite ia ; faire travailler le téléphone pendant que je discute
mots: petite ia appareil texte tâche fond installer qwen
voir: parc-limites mini-datacenter travail-a-plusieurs
Un appareil assez puissant reçoit sa propre petite IA, une seule fois. Elle prend des tâches de fond à la place du PC, même pendant que tu discutes.
Pourquoi: Les notes de l'Explorateur et d'« Apprendre un site » n'occupent plus ta carte graphique. Une nouvelle conversation reçoit aussi un vrai titre.
Comment: Rien à faire si « Tout appareil relié prête sa puissance » est coché : Atlas mesure l'appareil, puis lui installe une IA adaptée. | Pour choisir une autre IA sur un PC, un Raspberry Pi ou Termux : sous l'appareil, ouvre « Configurer les ressources autorisées », puis « Installer cette IA ». | Pour refuser : au même endroit, décoche « Faire tourner une petite IA ». | La case ci-dessus lui confie aussi des travaux plus difficiles pendant que tu discutes.
Exemple: Un téléphone de 8 Go reçoit Qwen3 1.7B, 1,3 Go, en wifi.
Conseil: Un téléphone est bien plus lent qu'une carte graphique : une page à lire lui prend souvent quelques minutes. Ton PC reste libre, mais une longue lecture avance moins vite ; le mode « Performance » la rend au PC. Si l'appareil part, le PC reprend. Sans la case, Atlas n'utilise qu'une IA au moins à moitié aussi grosse que celle du PC : une petite IA se trompe plus souvent.

## parc-rejoindre | Prêter ce PC à un autre Atlas
reglages: parc-invitation
saisie: parc-invitation=atlas:192.168.1.20:47814:12345678:empreinte-de-l-autre-pc
questions: prêter mon pc à un autre atlas ; l'autre pc ne répond pas ; rejoindre ne marche pas ; coller une invitation ; relier deux pc windows au mini datacenter ; ne plus prêter ce pc
mots: prêter rejoindre invitation autre pc windows aider
voir: parc-ajouter inscrire-machine parc-securite
Deux PC qui ont Atlas peuvent s'aider : l'un prête sa puissance, l'autre l'utilise.
Comment: Sur le PC qui sera aidé, « Ajouter un appareil », puis copie la ligne « atlas: » sous « Un autre PC Windows ». | Sur le PC qui aide, colle-la et appuie sur « Rejoindre ». | « L'autre PC ne répond pas » : allume Tailscale sur les deux PC, et vérifie que le mini-datacenter de l'autre est démarré. | « Ne plus prêter ce PC » coupe tout et efface le lien.
Exemple: Le PC fixe garde tes discussions, le portable lui prête sa mémoire.
Conseil: Quand Windows classe le réseau en « Public », son pare-feu bloque la liaison directe ; Tailscale l'évite. Tes conversations et tes fichiers ne sont pas partagés entre les deux Atlas. Atlas doit rester ouvert sur les deux PC, à la même version.

## parc-telephone | Faire calculer un iPhone ou un Android sans rien installer
ouvre: phone-open
fenetre: phone-dialog
montre: -
questions: pourquoi mon téléphone ne partage pas sa puissance ; pourquoi mon téléphone est une télécommande ; faire calculer mon iphone ; prêter la puissance de mon téléphone ; onglet calcul du téléphone ; calcul écran éteint
mots: iphone ipad android téléphone calcul onglet page puissance charge
voir: telephone-atlas parc-ajouter parc-limites
Un téléphone relié aide ton PC dès que sa page d'Atlas est ouverte : il entraîne de petits réseaux et, avec assez de mémoire, prend des notes et trouve des titres. Aucune application à installer.
Comment: Relie le téléphone dans « Mon téléphone », puis garde sa page ouverte : il commence tout seul. | La première fois, un téléphone Android de 8 Go reçoit une petite IA de ton PC : 1,3 Go, seulement en wifi. | En haut de la page, « Relié · prêt à calculer » confirme que ça marche. Dans l'onglet « Calcul », le logo tourne lentement quand il attend, vite quand il calcule, et se fige en pause. Si les animations sont coupées sur le téléphone, par exemple par l'économie de batterie, son anneau s'éclaire doucement au lieu de tourner. | Pour arrêter : onglet « Calcul » du téléphone, « Arrêter ». Il ne reprend plus seul ; « Commencer », ou « Utiliser sa puissance » sur le PC, le relance.
Exemple: Pixel posé sur son chargeur, écran allumé : il lit les pages de l'Explorateur pendant que tu discutes sur le PC.
Conseil: Un iPhone entraîne seulement de petits réseaux. Il n'accélère pas les réponses du chat : une page ne peut pas prêter sa mémoire à une IA, ni travailler écran éteint : Apple et Google l'interdisent. Sur Android, Termux permet les deux. Sous 30 % de batterie, le téléphone se met en pause.

## parc-securite | Sécurité et arrêt d'urgence du mini-datacenter
montre: #parc-stop
questions: arrêt d'urgence du mini datacenter ; le mini datacenter est-il sûr ; port 47814 ; qui peut rejoindre mon mini datacenter ; mes conversations partent-elles sur les appareils
mots: sécurité arrêt urgence chiffré port 47814 pare-feu empreinte jeton confidentiel
voir: ports-reseau parc-limites parc-ajouter
Tout est chiffré, chaque appareil a son propre jeton, et rien n'est ouvert vers Internet.
Pourquoi: Le programme de partage de mémoire de llama.cpp n'est pas sûr tout seul. Atlas ne l'expose jamais : il reste enfermé dans le lien chiffré de l'appareil.
Comment: « Arrêt d'urgence » coupe chaque calcul en quelques secondes. | « Tout éteindre » ferme en plus la porte. | « Retirer l'appareil » lui enlève l'accès tout de suite.
Exemple: Au premier démarrage, Windows demande s'il faut autoriser Atlas sur le réseau : accepte pour les réseaux privés seulement.
Conseil: La porte utilise le port 47814 et refuse toute adresse extérieure à ta maison ou à Tailscale. Ne l'ouvre jamais sur ta box. Un appareil qui porte des couches d'une IA voit passer des calculs tirés de tes questions : n'ajoute que des appareils à toi.
