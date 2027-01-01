# Confier un travail à Atlas
ouvre: agent-open
fenetre: agent-dialog

## confier-travail | Confier un travail à Atlas
reglages: agent-goal agent-folder agent-where
saisie: agent-goal=Range les factures de ce dossier par année, puis fais un tableau avec la date, le fournisseur et le montant ; agent-folder=D:\Factures
montre: #agent-form
questions: confier un travail à atlas ; atlas peut-il travailler tout seul ; c'est quoi le mode agent ; ranger mes fichiers automatiquement ; lui donner un dossier
mots: agent autonome tâche but dossier trier ranger seul mission
voir: droits-travail travail-distance coder-dossier continuer-travail suivre-travail agent-travail avis-travail
Tu donnes un but et, si besoin, un dossier. Atlas prépare un plan, agit étape par étape, contrôle le résultat et te rend compte.
Pourquoi: Dans le chat, Atlas te répond. Ici, il fait : il lit, trie, calcule, écrit des fichiers.
Comment: Ouvre « Assistant », puis « Confier un travail ». | Décris le résultat que tu veux, pas la méthode. | Avec « Choisir… », donne un dossier, ou un disque ouvert dans « Accès d'Atlas », si le travail porte sur des fichiers. Atlas ne sort jamais de ce dossier, sauf par une commande que tu autorises. | Coche ce qu'il a le droit de faire, puis « Confier ce travail ».
Exemple: « Range les factures de ce dossier par année, puis fais un tableau avec la date, le fournisseur et le montant ». Il peut aussi rendre un PDF, un Word ou une archive ZIP.
Conseil: Commence par un but court et un dossier de quelques fichiers. La réussite dépend de ton IA : une petite se perd vite. Vérifie toujours le résultat.

## droits-travail | Ce qu'Atlas a le droit de faire
montre: #agent-rights
questions: qu'est-ce que l'agent a le droit de faire ; permissions d'un travail ; atlas peut-il supprimer mes fichiers ; est-ce que l'agent est dangereux
mots: permission droit autorisation agent sécurité supprimer case
voir: confier-travail acces-atlas avis-travail
Chaque case ouvre une possibilité pour ce travail seulement. Ce qui n'est pas coché est bloqué par Atlas, pas par l'IA.
Pourquoi: Une IA peut se tromper, ou lire un texte piégé dans une page ou un mail. Le blocage ne dépend donc pas d'elle.
Comment: Coche seulement ce dont le travail a besoin. | Une case grise n'est pas prête, ou n'est pas permise à l'agent choisi : la raison est écrite dessous. | Quand Atlas veut envoyer, acheter ou publier, il s'arrête et te demande. Réponds « Autoriser cette fois » ou « Refuser ».
Exemple: Pour trier des photos, « Lire le dossier » et « Modifier le dossier » suffisent.
Conseil: Un fichier modifié ou supprimé est d'abord copié. « Annuler les changements » remet le dossier comme avant.

## coder-dossier | Coder avec Atlas dans un dossier
montre: #agent-runs .approval-card
questions: coder avec atlas ; utiliser atlas comme claude code ; corriger un programme dans un dossier ; lancer des commandes ; atlas peut-il lancer les tests de mon projet ; autoriser une commande
mots: code programme développer projet commande terminal test git corriger bug dossier
voir: continuer-travail avant-apres programme-atlas droits-travail
Atlas lit ton projet, trouve les bonnes lignes, les modifie, lance les tests et corrige d'après leur résultat.
Pourquoi: Un programme se vérifie en le lançant. Sans les tests, une IA croit souvent avoir réussi alors que non.
Comment: Dans « Confier un travail », donne le dossier de ton projet. | Coche « Lire le dossier », « Modifier le dossier » et « Lancer des commandes et des tests dans le dossier ». | Quand Atlas veut lancer une commande, lis-la, puis choisis « Autoriser cette fois », « Autoriser pour tout ce travail » ou « Refuser ».
Exemple: « Corrige l'erreur quand le panier est vide, ajoute un test et lance tous les tests ».
Conseil: Une commande a les mêmes droits que toi sur ce PC, et Atlas ne peut pas la limiter au dossier : refuse celle que tu ne comprends pas. Écris les habitudes de ton projet dans un fichier ATLAS.md, AGENTS.md ou CLAUDE.md : il le lit à chaque fois.

## continuer-travail | Continuer la conversation sur un travail
montre: #agent-runs .agent-follow
questions: continuer un travail terminé ; ajouter une demande à un travail ; donner une précision pendant qu'il travaille ; parler à l'agent
mots: continuer suite conversation précision ajouter demande travail
voir: suivre-travail avant-apres coder-dossier
Un travail est une conversation : Atlas garde le dossier, ses notes et ce qu'il a déjà fait.
Comment: Ouvre le travail dans la liste. | Pendant qu'il travaille, écris une précision puis « Ajouter » : il la lit avant sa prochaine action. | Quand il a fini, écris la suite puis « Envoyer ».
Exemple: « Maintenant, fais la même chose pour la page des clients ».
Conseil: « Annuler les changements » défait tout le travail, suites comprises. Pour un but sans rapport, confie plutôt un nouveau travail.

## avant-apres | Voir l'avant et l'après d'un fichier
montre: #agent-runs .agent-diff
questions: voir les lignes modifiées ; comparer avant et après ; qu'est-ce qu'atlas a changé dans mes fichiers
mots: avant après différence comparer lignes modifiées vert rouge diff changement
voir: suivre-travail coder-dossier continuer-travail
Chaque fichier changé s'ouvre avec les lignes retirées en rouge et les lignes ajoutées en vert.
Pourquoi: C'est la façon la plus sûre de vérifier : tu vois ce qui a changé, pas ce que l'IA raconte.
Comment: Ouvre un travail, puis « Avant et après ». | Clique sur un fichier pour montrer ou cacher ses lignes.
Exemple: « modifié · calcul.py +1 −1 » : une ligne remplacée par une autre.
Conseil: Les fichiers changés par une commande y sont aussi, et s'annulent comme les autres. Seuls les très gros dossiers, au-delà de 500 Mo, ne sont pas copiés en entier : Atlas le dit.

## ajouter-fonction | Demander une nouvelle fonction à Atlas
ouvre: extras-open
fenetre: extras-dialog
reglages: extras-goal
saisie: extras-goal=Un minuteur avec trois durées et un son à la fin
montre: #extras-form
questions: atlas peut-il s'ajouter une fonction ; atlas peut-il se coder tout seul ; est-ce qu'atlas peut s'auto-évoluer ; demander une nouvelle fonction ; ajouter un minuteur à atlas
mots: ajout fonction autocoder auto-évoluer auto-programmer module nouveauté créer coder
voir: gerer-ajouts programme-atlas capacites-atlas
Tu demandes une fonction dans la discussion. Atlas montre son plan, l'écrit avec l'IA de ton PC, l'essaie, puis te laisse l'installer.
Pourquoi: La fonction est un petit module à part. S'il est raté, le reste d'Atlas marche toujours, et une mise à jour ne l'efface pas.
Comment: Écris « ajoute un minuteur à Atlas », puis appuie sur « Commencer ». Ou ouvre « Mes ajouts » et décris la fonction. | Atlas écrit la page, l'ouvre dans un cadre caché, remplit ses champs et appuie sur ses boutons. Si ça rate, il corrige : trois essais au plus. Garde la fenêtre d'Atlas ouverte. | « Essayer », puis « Installer » si elle te va. Elle arrive dans le menu « Assistant ». | Pour changer l'écran d'Atlas lui-même, prends « Modifier plutôt le programme » : il travaille alors sur une copie.
Exemple: « Ajoute à Atlas un calculateur de TVA : prix hors taxe, taux, et le total ».
Conseil: Demande une petite chose précise. Un module n'a ni Internet, ni accès à tes fichiers. L'essai automatique trouve les pannes, pas tous les mauvais calculs : vérifie avec un résultat que tu connais. Sur un PC sans carte graphique, l'écriture prend plusieurs minutes.

## gerer-ajouts | Ouvrir, changer ou enlever un ajout
ouvre: extras-open
fenetre: extras-dialog
montre: #extras-list
questions: où sont mes ajouts ; éteindre une fonction ajoutée ; supprimer un ajout d'atlas ; changer une fonction ajoutée ; revenir à la version d'avant d'un ajout
mots: ajout liste éteindre rallumer supprimer changer version avant
voir: ajouter-fonction creations programme-atlas
« Mes ajouts » montre chaque fonction qu'Atlas s'est ajoutée, avec son état et ses boutons.
Pourquoi: Tu gardes la main : rien n'entre en service sans ton clic, et tout s'enlève.
Comment: « Ouvrir » la lance, ou clique sur son nom dans le menu « Assistant ». Dans la discussion, « ouvre » suivi de son nom marche aussi. | « Changer… » demande une modification. La version en service reste jusqu'à ce que tu installes la nouvelle. | « Version d'avant » échange avec la précédente. | « Éteindre » l'enlève du menu sans rien effacer. « Supprimer » efface aussi ce qu'elle avait gardé.
Exemple: « Changer… », puis « ajoute un bouton pause ».
Conseil: Atlas se sert de tes ajouts installés comme exemples pour écrire les suivants.

## capacites-atlas | Une IA dit « je ne peux pas » alors qu'Atlas sait le faire
questions: pourquoi l'ia dit qu'elle ne peut pas ; qwen refuse ce qu'atlas sait faire ; l'ia ne connaît pas les fonctions d'atlas ; que veut dire correction d'atlas
mots: refuse incapable qwen gemma modèle capacités connaître correction nie
voir: ajouter-fonction non-censure
Atlas donne à toutes tes IA la même fiche de ce qu'il sait faire. Si l'une d'elles nie une de ces fonctions, il écrit « Correction d'Atlas » sous sa réponse.
Pourquoi: Une IA ne connaît que ce qu'elle a lu pendant son entraînement. Elle ne sait pas qu'elle tourne dans Atlas.
Comment: Tu n'as rien à régler : la fiche suit chaque question, même si tu changes d'IA. | Suis l'indication écrite sous « Correction d'Atlas ».
Exemple: Tu demandes « peux-tu te coder ? ». L'IA répond non. Atlas ajoute : écris « ajoute un minuteur à Atlas ».
Conseil: Une petite IA peut encore se tromper. La fiche n'enlève pas les refus appris à l'entraînement : pour cela, change d'IA. Discuter ne change jamais ses poids.

## programme-atlas | Faire travailler Atlas sur son propre programme
montre: #program-panel
questions: atlas peut-il modifier son propre programme ; améliorer atlas ; changer l'écran d'atlas ; atlas travaille sur lui-même ; copie de travail d'atlas
mots: programme atlas lui-même améliorer modifier fonction copie source évoluer
voir: ajouter-fonction corriger-panne programme-installer coder-dossier avant-apres mises-a-jour
Atlas copie son programme dans tes Documents et travaille dans cette copie. L'Atlas que tu utilises ne bouge pas.
Pourquoi: Un programme qui se modifie en marche peut se casser. La copie permet d'essayer sans risque pour ton Atlas.
Comment: Dans la discussion, écris ce que tu veux changer, par exemple « ajoute-toi un bouton pour effacer ma question », puis « Commencer ». Si les tests échouent, Atlas corrige, deux fois au plus. | Ou dans « Confier un travail », ouvre « Le programme d'Atlas », puis « Créer la copie de travail ». | « Donner du travail à Atlas » prépare le formulaire : écris ce que tu veux changer. | « Tester » démarre la copie et lance tous ses tests, plusieurs minutes. | « Essayer » l'ouvre dans ton navigateur, avec des données vides.
Exemple: « Ajoute un bouton pour effacer le texte de ma question ».
Conseil: Demande une petite chose à la fois. Le programme d'Atlas est grand : une IA de moins de 14 milliards de paramètres s'y perd vite.

## corriger-panne | Faire corriger une panne par Atlas
ouvre: journals-open
fenetre: journals-dialog
montre: #journals-list .journal-row
questions: atlas peut-il corriger ses bugs ; corriger une erreur du journal ; préparer une correction ; atlas se corrige tout seul ; réparer un bug d'atlas
mots: corriger correction bug panne erreur journal copie test auto-modification code
voir: journaux-erreurs programme-atlas programme-installer
À partir d'une erreur de ses journaux, Atlas cherche la cause dans une copie de son programme, la corrige et la teste.
Pourquoi: Tu n'as pas à recopier l'erreur, et ton Atlas ne bouge pas.
Comment: Dans « Journaux », « Erreurs et bugs », appuie sur « Préparer une correction ». | Atlas fait une copie neuve et y travaille. Il te demande ton accord avant de lancer des commandes. | S'il a changé quelque chose, tous les tests partent seuls : plusieurs minutes. | « À relire », dans « Le programme d'Atlas » : lis les lignes changées, puis « Installer… » si elles te vont. | « Pas réussie » : tu peux recommencer. L'essai suivant sait ce qui a raté.
Exemple: « Page : KeyError », vue cinq fois. Atlas lit le fichier nommé, corrige la ligne et ajoute un test.
Conseil: Le bouton est là pour « Bug d'Atlas » et « Bug de l'écran » seulement. Une correction à la fois. Une IA locale échoue souvent à ce travail : prends-en une de plus de 14 milliards de paramètres. Des tests réussis ne prouvent pas que la panne est réglée.

## programme-installer | Installer ta version d'Atlas, ou revenir en arrière
montre: #program-panel .program-copy
questions: installer la version modifiée d'atlas ; revenir à la version officielle ; retirer un changement fait à atlas ; ma version modifiée ne marche plus ; reporter mes changements après une mise à jour
mots: installer version modifiée officielle retour arrière retirer remettre reporter changement secours
voir: programme-atlas mises-a-jour sauvegarder
Toi seul peux installer une copie : Atlas n'a aucun outil pour le faire.
Comment: « Installer… » s'active quand la copie est testée, et essayée si l'écran change. Relis les lignes, puis confirme. | Ferme Atlas et rouvre-le : il sauvegarde l'ancienne version, pose la nouvelle et la contrôle. Si elle ne démarre pas, il remet l'ancienne. | « Changements installés » permet de retirer ou de remettre un changement. | « Revenir à la version officielle » défait tout, au prochain démarrage.
Exemple: Une mise à jour officielle remplace ton programme modifié. Au démarrage suivant, Atlas reporte seul tes changements dans une copie neuve et la teste. Il te prévient si les mêmes lignes ont changé. Toi seul l'installes.
Conseil: Si l'écran ne marche plus, ferme Atlas et lance REVENIR_VERSION_OFFICIELLE.bat dans son dossier. Tes discussions et tes données ne changent jamais.

## travail-a-blanc | Essayer un travail à blanc
reglages: agent-blank
questions: mode à blanc ; voir ce qu'atlas ferait sans rien changer ; simuler un travail ; essayer sans risque
mots: blanc essai simulation prévoir risque sans changer
voir: plan-travail protections-pc confier-travail
Coché, Atlas lit et réfléchit comme d'habitude, mais ne change aucun fichier. Il note ce qu'il aurait fait.
Pourquoi: Tu vois ses choix avant de lui confier un disque.
Comment: Coche « À blanc » avant de confier le travail. | Ouvre ensuite son journal : chaque action prévue a un rond. | Si cela te convient, confie le même travail sans la case.
Exemple: « Range mes téléchargements par année », d'abord à blanc.
Conseil: Les logiciels, le navigateur et les commandes sont coupés à blanc. Au vrai passage, l'IA peut choisir un peu autrement.

## plan-travail | Voir le plan avant de commencer
reglages: agent-plan
questions: voir le plan avant de commencer ; corriger le plan de l'agent ; valider le plan
mots: plan étapes valider agent avant
voir: confier-travail suivre-travail
Coché, Atlas te montre ses étapes et attend ton accord avant d'agir.
Comment: Garde « Me montrer le plan avant de commencer » coché. | Quand le plan s'affiche, corrige-le si besoin, une étape par ligne. | Appuie sur « Valider et commencer ».
Exemple: Ajoute une ligne « Ne touche pas au dossier 2024 ».
Conseil: Même décoché, Atlas te montre le plan quand un travail proche avait été « à revoir ».

## suivre-travail | Suivre un travail, l'arrêter ou l'annuler
montre: #agent-runs
questions: suivre un travail en cours ; annuler les changements de l'agent ; arrêter un travail ; reprendre un travail interrompu ; atlas attend ma réponse
mots: journal étapes arrêter reprendre annuler travail agent historique
voir: continuer-travail avant-apres avis-travail reglages-agent tout-arreter
La liste montre tes travaux. Ouvre-en un pour voir son compte rendu, son plan, chaque action, et l'avant et l'après de chaque fichier.
Pourquoi: Le journal dit ce qui a vraiment été fait, pas ce que l'IA raconte.
Comment: « T'attend » : Atlas a une question ou demande un accord, ouvre le travail pour répondre. | « Arrêter » coupe tout de suite, « Reprendre » continue là où il en était. | « Annuler les changements » remet les fichiers comme avant, sauf ceux que tu as modifiés depuis.
Exemple: Le PC redémarre au milieu d'un tri : Atlas reprend à l'action suivante.
Conseil: Discuter pendant ce temps est possible : le chat passe avant, et le travail attend son tour.

## avis-travail | Ton avis lui apprend à mieux travailler
montre: #agent-methods-panel
questions: comment l'agent apprend ; à quoi sert bon résultat ; atlas retient ses méthodes ; apprendre de ses erreurs ; en faire un skill
mots: méthode apprise avis bon revoir remarque leçon agent progrès
voir: reflexes suivre-travail skill-creer
Quand tu dis « Bon résultat », Atlas garde la façon de faire et s'en inspire pour un travail proche. Avec « À revoir », il garde ta remarque.
Pourquoi: Sans ton avis, il n'apprend rien : il ne peut pas savoir seul si c'est bien ce que tu voulais.
Comment: À la fin d'un travail, écris une remarque si tu veux. | Appuie sur « Bon résultat » ou « À revoir ». | « Méthodes apprises » montre tout ce qu'il a retenu. « Oublier » efface une méthode.
Exemple: « À revoir : garde les noms d'origine ». La fois suivante, cette remarque est sous ses yeux.
Conseil: Après trois réussites du même genre, Atlas te propose d'en faire un skill, que tu valides.

## reglages-agent | Régler l'agent
reglages: agent-max-steps agent-max-minutes agent-ask-write agent-resume
questions: régler l'agent ; limite de temps d'un travail ; me demander avant chaque modification de fichier ; reprendre tout seul après une coupure
mots: réglage limite minutes actions agent coupure modification
voir: suivre-travail droits-travail
Ces réglages valent pour tous les travaux.
Comment: « Actions au maximum » et « Minutes au maximum » : au-delà, Atlas s'arrête et tu peux le faire reprendre. | « Me demander avant chaque modification » : plus lent, mais tu vois tout. | « Reprendre tout seul après une coupure » : deux fois au plus par travail.
Exemple: 40 actions et 60 minutes suffisent pour un dossier d'une vingtaine de fichiers. Pour coder, monte à 100 actions.

## taches-programmees | Programmer une tâche
ouvre: tasks-open
fenetre: tasks-dialog
reglages: task-goal task-name task-kind
saisie: task-goal=Cherche les nouveautés de la semaine sur les panneaux solaires et résume-les ; task-name=Veille solaire
montre: #task-form
questions: programmer une tâche ; faire quelque chose tous les matins ; travail automatique chaque semaine ; planifier un travail
mots: programmer planifier horaire tous les jours semaine automatique régulier matin
voir: tache-quand agent-travail tache-rappel suivre-tache confier-travail
Atlas lance un travail à l'heure que tu choisis, puis te prévient.
Comment: Ouvre « Assistant », puis « Tâches programmées ». | Décris le travail et choisis quand. | Coche seulement les droits utiles, puis « Programmer ».
Exemple: Dans le chat, écris « Chaque lundi à 9 h, résume les nouvelles de mon secteur » : Atlas prépare la tâche, tu confirmes avec « Programmer ».
Conseil: Atlas doit être ouvert et le PC allumé. Une action sensible attend ton accord, même la nuit.

## tache-quand | Choisir quand la tâche part
ouvre: tasks-open
fenetre: tasks-dialog
reglages: task-time task-every task-at task-catch
saisie: task-time=08:30
questions: choisir l'heure d'une tâche ; le pc était éteint à l'heure prévue ; toutes les deux heures ; une seule fois à une date
mots: heure jour date fréquence éteint rattraper retard tâche
voir: taches-programmees suivre-tache
Tous les jours, certains jours, toutes les x heures ou une seule fois.
Comment: Choisis « Quand », puis l'heure, le nombre d'heures ou la date. | Laisse cochée la case « Si le PC était éteint à cette heure, le faire au retour » pour un rattrapage unique.
Exemple: « Certains jours », lundi et jeudi, à 08:30.
Conseil: Si ton PC est presque toujours éteint à cette heure, Atlas te propose une heure qui marche mieux.

## tache-rappel | Un simple rappel
ouvre: tasks-open
fenetre: tasks-dialog
reglages: task-remind
questions: me rappeler quelque chose ; créer un rappel ; rappelle-moi de
mots: rappel rappeler alarme pense-bête notification
voir: taches-programmees notifications
Coché, Atlas ne travaille pas : il te rappelle seulement ta phrase, à l'heure dite.
Comment: Écris le rappel, coche « Seulement me le rappeler, sans travailler », puis choisis quand.
Exemple: « Sortir les poubelles », le jeudi à 19:00. Tu peux aussi l'écrire dans le chat : « Rappelle-moi demain à 9 h d'appeler le garage ».

## suivre-tache | Ses résultats et tes remarques
ouvre: tasks-open
fenetre: tasks-dialog
reglages: task-folder
saisie: task-folder=D:\Factures
montre: #tasks-list
questions: voir le résultat d'une tâche ; corriger une tâche programmée ; mettre une tâche en pause ; donner un dossier à une tâche
mots: résultat historique remarque pause modifier tâche dossier
voir: taches-programmees avis-travail tache-quand
Chaque tâche garde ses dernières fois et les remarques que tu lui as faites.
Pourquoi: Une remarque donnée sur un résultat est relue à chaque fois suivante : la tâche s'améliore avec toi.
Comment: Ouvre « Les dernières fois », puis « Voir » pour lire un résultat et donner ton avis. | « Active » met la tâche en pause sans l'effacer. | « Modifier » change l'heure, les droits ou le dossier confié.
Exemple: Remarque « Cinq lignes au plus » : les résumés suivants sont courts.
Conseil: « Atlas te propose » apparaît quand tu confies le même travail au moins trois jours différents.

## notifications | Les notifications d'Atlas
ouvre: -
montre: -
questions: atlas envoie des notifications ; recevoir une notification windows ; je ne vois pas les notifications
mots: notification alerte prévenir bulle windows centre
voir: tache-rappel suivre-travail
Atlas te prévient quand un travail est fini, quand il attend ton accord et quand un rappel arrive.
Comment: La notification s'affiche dans Windows et dans la fenêtre d'Atlas. | « Voir » ouvre directement le travail.
Exemple: « Atlas t'attend : un plan est à valider ».
Conseil: Rien dans Windows ? Ouvre Paramètres de Windows, Système, Notifications, et coupe « Ne pas déranger ». Le message reste visible dans Atlas.
