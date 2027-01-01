# Explorateur et apprentissage web
ouvre: explorer-open
fenetre: explorer-dialog

## apprendre-site | Apprendre un site entier
ouvre: site-open
fenetre: site-dialog
reglages: site-url site-goal site-part
saisie: site-url=https://www.forum-exemple.fr/electronique/ ; site-goal=Dépanner des alimentations
questions: apprendre un site entier ; lire tout un forum ; donner un lien à atlas pour qu'il apprenne ; atlas part sur wikipédia au lieu de rester sur mon site
mots: site forum lien adresse cours tutoriel tuto discussion apprendre surfer pages wikipedia
voir: apprendre-site-suivi apprendre-site-reglages windows-fluide explorateur-lancer veille
Tu colles un lien, et Atlas lit tout ce site : rubriques, discussions, tutoriels, cours, PDF, schémas et photos. Il n'ouvre jamais un autre site.
Pourquoi: Il en tire des fiches de savoir-faire (pannes, causes, mesures, solutions, méthodes) dès les premières pages. La première fiche est disponible pendant la lecture ; les suivantes par lots de cinq pages ou après environ une minute d'attente, lors de la prochaine étape. Le chat peut déjà les utiliser. Les fiches intermédiaires sont remplacées seulement quand la consolidation finale a réussi.
Comment: Ouvre « Apprendre un site », dans « Apprentissage ». | Colle l'adresse du site. | Écris ce que tu veux savoir faire, si tu as un but précis : ces pages passent en premier. | « Seulement cette partie du site » limite la lecture à la rubrique de ton lien. | Appuie sur « Apprendre ce site ».
Exemple: Un forum d'électronique, avec « Dépanner des alimentations ».
Conseil: Sur un site immense, colle le lien d'une rubrique et choisis « Seulement cette partie du site ». La lecture attend quand tu te sers du PC : voir « Choisir quand Atlas apprend ». Une fiche peut contenir une erreur : les sources sont en bas, vérifie avant de toucher au 230 V.

## apprendre-site-suivi | Suivre la lecture d'un site
ouvre: site-open
fenetre: site-dialog
montre: #site-list
questions: où en est la lecture du site ; mettre en pause l'apprentissage d'un site ; voir les fiches de savoir-faire ; oublier un site
mots: progression pause reprendre fiches conclusion oublier nouveautés
voir: apprendre-site apprendre-site-reglages filtrer-notes
« Mes sites » montre les pages apprises, le temps restant et les fiches disponibles au fur et à mesure, marquées « en cours de lecture », puis la conclusion.
Pourquoi: Une page prend souvent 30 à 60 secondes : un gros forum demande plusieurs heures. Le chat passe toujours avant.
Comment: « Mettre en pause » garde tout ; « Reprendre » continue à la page suivante. | « Faire les fiches maintenant » conclut avec ce qui est déjà lu. | « Continuer » lit la suite quand la limite de pages est atteinte. | « Chercher les nouveautés » repasse dans les rubriques d'un site terminé. | « Oublier ce site » efface ses notes et ses fiches.
Exemple: Tu fermes Atlas le soir : le lendemain, la lecture repart toute seule où elle s'était arrêtée.
Conseil: Les thèmes des fiches, y compris celles reçues des PC autorisés, orientent automatiquement ACEE, DNGE et ANRE si l'intelligence évolutive et son programme web sont actifs. Seules les matières ayant des exercices vérifiables sont entraînées par cette voie ; le texte d'une fiche n'est pas une réponse d'examen. « Dernières pages ouvertes » dit pourquoi une page n'a pas été gardée : réservée aux membres, refusée aux robots, déjà vue ou sans information.

## apprendre-site-reglages | Régler la lecture des sites
ouvre: site-open
fenetre: site-dialog
reglages: site-pages site-images site-start-hour site-end-hour
questions: combien de pages lire sur un site ; regarder les schémas d'un site ; apprendre un site la nuit
mots: limite pages images schémas photos nuit horaire
voir: apprendre-site apprendre-site-suivi joindre-fichier
Ces réglages fixent la quantité de pages, les images et les heures de travail.
Comment: « Pages à apprendre par site » : 1 000 au départ, 50 000 au maximum. Chaque page est lue et gardée en entier. | « Regarder aussi les schémas et les photos » demande une IA locale qui voit. | Choisis les heures de travail. | Appuie sur « Enregistrer les réglages ».
Exemple: De 23 h à 7 h, pour qu'il lise pendant la nuit.
Conseil: Les horaires valent aussi pour un site en cours. Sans IA qui voit, les images attendent : installe-la, puis appuie sur « Reprendre » ou « Chercher les nouveautés ».

## explorateur-lancer | Lancer une exploration
reglages: explorer-topic
saisie: explorer-topic=Les bases de données pour débutants
questions: à quoi sert l'explorateur ; faire chercher atlas tout seul ; lancer une exploration
mots: explorateur web lire pages notes
voir: explorateur-fiches explorateur-horaires explorateur-sites apprendre-site veille
Ton IA locale cherche sur le web, lit des pages, note l'adresse de chaque source, puis écrit une fiche.
Comment: Ouvre « Explorateur web ». | Écris un sujet, ou laisse vide pour suivre tes objectifs. | Appuie sur « Partir ». | « Stop » arrête tout.
Exemple: « Les bases de données pour débutants. »
Conseil: Il cherche sur tout le web. Pour lire un site précis sans en sortir, utilise « Apprendre un site ». Il ne fait que lire : ni compte, ni achat, ni publication. Une page peut se tromper, vérifie ce qui est important.

## explorateur-fiches | Apprendre sur Internet : fiches et méthodes avec leurs sources
reglages: explorer-craft
montre: #explorer-trips
questions: apprends sur internet ; atlas apprend tout seul sur internet ; créer une fiche depuis le web ; tirer une méthode de pages web ; d'où vient ce que dit la fiche
mots: apprendre internet fiche sources confirmé preuve
voir: explorateur-lancer explorateur-horaires evolution-skills creations
Après une exploration, Atlas écrit une fiche où chaque point cite sa page. S'il trouve une vraie méthode, il en fait aussi un skill.
Pourquoi: Une IA peut inventer. Ici, un point sans page qui le dit, ou avec un nombre absent de cette page, est retiré.
Comment: Écris dans le chat « Apprends sur Internet comment… », ou lance une exploration. | Lis le résultat dans « Explorateur web », partie « Journal ». | « Après une exploration » choisit ce qu'Atlas écrit : fiche et skill, fiche seule, ou notes seules. | Pour qu'il parte seul, coche « Explorer régulièrement ».
Exemple: « Apprends sur Internet comment régler la carburation d'une tondeuse. » La fiche indique « confirmé par 2 sites » ou « un seul site » après chaque point.
Conseil: Un skill demande au moins trois étapes et deux sites différents. Le niveau choisi dans « Skills et agents » décide s'il s'active seul ; s'il contient une commande à lancer, il attend toujours ton accord. Une fiche que tu as corrigée n'est jamais remplacée. Une fiche ou un skill supprimé ne revient pas tout seul. « Confirmé par 2 sites » n'est pas une garantie : deux sites peuvent se tromper ensemble.

## explorateur-horaires | Explorer régulièrement
reglages: explorer-enabled explorer-ask explorer-every explorer-start-hour explorer-end-hour
questions: explorer automatiquement ; explorer la nuit ; atlas me demande mon accord ; horaires de l'explorateur
mots: horaire automatique accord fréquence nuit
voir: explorateur-lancer explorateur-pages
Ces réglages laissent Atlas explorer seul, aux heures que tu choisis.
Comment: Coche « Explorer régulièrement quand Atlas est ouvert ». | « Avant chaque départ » : il demande ton accord ou part seul. | Choisis la fréquence en heures, 6 au départ. | Choisis l'heure de début et de fin. | Appuie sur « Enregistrer les réglages ».
Exemple: De 1 h à 6 h, toutes les 3 heures, pour qu'il travaille la nuit.
Conseil: Mets la même heure aux deux endroits pour toute la journée. Atlas doit rester ouvert.

## explorateur-sites | Les sites permis et interdits
reglages: explorer-zone explorer-sites explorer-blocked explorer-extra
saisie: explorer-zone=liste ; explorer-sites=docs.python.org ; explorer-blocked=exemple.com ; explorer-extra=Histoire du jeu vidéo
questions: interdire un site ; limiter les sites ; choisir les sites de l'explorateur
mots: sites liste interdit zone domaine
voir: explorateur-lancer
Tu décides où l'explorateur peut aller.
Comment: « Zone » : tout le web public, ou seulement ta liste. | « Sites permis » et « Sites interdits » : un par ligne. | « Sujets en plus » : des thèmes qui ne sont pas dans tes objectifs. | Appuie sur « Enregistrer les réglages ».
Exemple: Zone « Seulement les sites de ma liste » avec docs.python.org.
Conseil: Un site interdit n'est jamais ouvert, même si une autre page y renvoie.

## explorateur-pages | Limiter le nombre de pages
reglages: explorer-trip explorer-day
questions: combien de pages par exploration ; limiter l'explorateur
mots: pages limite jour quantité
voir: explorateur-horaires
Ces deux nombres limitent le travail de l'explorateur.
Pourquoi: Plus de pages donnent des notes plus complètes, mais occupent ton PC plus longtemps.
Comment: « Pages par exploration » : 6 au départ, 30 au maximum. | « Pages par jour » : 30 au départ, 300 au maximum. | Appuie sur « Enregistrer les réglages ».
Exemple: 3 pages par exploration sur un petit PC.

## veille | La veille automatique (Apprentissage web)
ouvre: learning-open
fenetre: learning-dialog
reglages: learning-topics learning-domains
saisie: learning-topics=Programmation Python ; learning-domains=docs.python.org
questions: à quoi sert l'apprentissage web ; ajouter des sites à apprendre ; différence entre explorateur et apprentissage web
mots: veille thèmes domaines collecte documentation
voir: veille-profonde veille-suivi veille-rythme explorateur-lancer apprendre-site
La veille étudie tes thèmes dans les sites de ta liste, l'un après l'autre, et garde le résultat dans la mémoire locale.
Pourquoi: Tu peux ensuite poser tes questions hors ligne. L'explorateur, lui, choisit ses recherches sur tout le web. « Apprendre un site » lit un seul site en entier.
Comment: Ouvre « Apprentissage web ». | Écris un thème par ligne et un site de confiance par ligne. | Ou déplie « Pack documentation officielle des langages » et coche tes langages. | Ou déplie « Pack intelligence artificielle et réseaux neuronaux » et ajoute les thèmes et domaines pédagogiques à ta liste existante. | Coche « Activer la collecte périodique » si tu veux la veille en arrière-plan, puis appuie sur « Enregistrer ».
Exemple: Thème « Programmation Python », site docs.python.org.
Conseil: Jusqu'à 100 thèmes et 500 sites. Retire de la liste un site qui ne t'intéresse pas, comme Wikipédia : Atlas n'ouvre que les sites écrits ici. La veille ne modifie pas le modèle. En mode Indépendance stricte, elle collecte le texte brut sans LLM ; les thèmes vérifiables orientent ACEE, DNGE et ANRE si leur programme web est activé. Les réponses aux exercices viennent de calculs indépendants, non des pages.

## veille-profonde | La lecture approfondie de tes thèmes
ouvre: learning-open
fenetre: learning-dialog
reglages: learning-deep learning-images learning-site-pages
questions: l'apprentissage web lit-il les liens et les photos ; apprendre un thème en profondeur ; regarder les schémas pendant la veille
mots: approfondie liens schémas photos fiches thème images
voir: veille veille-suivi apprendre-site
Atlas lit les pages entières, suit les liens qui parlent de ton thème, regarde les schémas et les photos, puis écrit des fiches de savoir-faire.
Pourquoi: Le chat consulte ces fiches en premier. Sans la lecture approfondie, Atlas garde seulement le début du texte des pages.
Comment: Coche « Lecture approfondie ». | « Regarder aussi les schémas et les photos » demande une IA locale qui voit. | « Pages par site à chaque visite » : 10 au départ. La visite suivante continue plus loin. | Appuie sur « Enregistrer ».
Exemple: Thème « Dépanner une alimentation » : Atlas suit les discussions sur ce sujet et laisse les autres.
Conseil: Compte 30 à 60 secondes par page, plus les images. Sur un petit PC, décoche la case ou baisse le nombre de pages.

## veille-suivi | Suivre ce qu'Atlas étudie
ouvre: learning-open
fenetre: learning-dialog
montre: #learning-visits
questions: voir ce que la veille a appris ; arrêter la lecture de la veille ; lire en entier un site de ma liste
mots: visites fiches arrêter oublier progression entier
voir: veille-profonde apprendre-site filtrer-notes
« Ce qu'Atlas étudie » montre chaque visite : le thème, le site, les pages apprises, les images et les fiches.
Comment: Déplie « fiches de savoir-faire » pour les lire. | « Dernières pages ouvertes » dit pourquoi une page a été écartée. | « Arrêter la lecture » coupe tout, même une visite qui attend son tour ; un prochain cycle continuera. Tant que « Arrêt en cours… » s'affiche, Atlas finit de couper : c'est parfois long si une page ou l'IA est en train de se charger. | « Oublier cette visite » efface ses notes et ses fiches. | « Lire un de ces sites en entier », sous ta liste, l'envoie dans « Apprendre un site ».
Exemple: « hors de ton thème » : la page parlait d'autre chose, Atlas ne l'a pas gardée.
Conseil: Un site choisi dans « Apprendre un site » passe avant la veille. Une fiche peut contenir une erreur : vérifie avec les sources.

## veille-rythme | Le rythme de la veille
ouvre: learning-open
reglages: learning-interval learning-pages learning-enabled
questions: à quelle fréquence atlas apprend ; activer la collecte ; apprendre maintenant
mots: intervalle minutes cycle pages activer
voir: veille veille-profonde
Ces réglages fixent la fréquence et la quantité de pages lues.
Comment: Coche « Activer la collecte périodique ». | « Intervalle » : 60 minutes au départ, 15 au minimum. | « Pages par cycle » : 20 au départ, 100 au maximum. | Appuie sur « Enregistrer », ou sur « Apprendre maintenant » pour un cycle immédiat.
Exemple: Toutes les 1440 minutes, soit une fois par jour, avec 20 pages.
Conseil: Un cycle attend que le précédent soit lu. « Tester la recherche » vérifie que ta connexion fonctionne.
