# Explorateur et apprentissage web
ouvre: explorer-open
fenetre: explorer-dialog

## explorateur-lancer | Lancer une exploration
reglages: explorer-topic
saisie: explorer-topic=Les bases de données pour débutants
questions: à quoi sert l'explorateur ; faire chercher atlas tout seul ; lancer une exploration
mots: explorateur web lire pages notes
voir: explorateur-horaires explorateur-sites veille
Ton IA locale cherche sur le web, lit des pages et écrit une note avec l'adresse de chaque source.
Comment: Ouvre « Explorateur web ». | Écris un sujet, ou laisse vide pour suivre tes objectifs. | Appuie sur « Partir ». | « Stop » arrête tout.
Exemple: « Les bases de données pour débutants. »
Conseil: Il ne fait que lire : ni compte, ni achat, ni publication. Une page peut se tromper, vérifie ce qui est important.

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
voir: veille-rythme explorateur-lancer
La veille collecte des pages sur tes thèmes, dans les sites de ta liste, et les garde dans la mémoire locale.
Pourquoi: Tu peux ensuite poser tes questions hors ligne. L'explorateur, lui, choisit ses recherches et rédige des notes.
Comment: Ouvre « Apprentissage web ». | Écris un thème par ligne et un site de confiance par ligne. | Ou déplie « Pack documentation officielle des langages » et coche tes langages. | Appuie sur « Enregistrer ».
Exemple: Thème « Programmation Python », site docs.python.org.
Conseil: Jusqu'à 100 thèmes et 500 sites. La veille ne modifie pas le modèle.

## veille-rythme | Le rythme de la veille
ouvre: learning-open
reglages: learning-interval learning-pages learning-enabled
questions: à quelle fréquence atlas apprend ; activer la collecte ; apprendre maintenant
mots: intervalle minutes cycle pages activer
voir: veille
Ces réglages fixent la fréquence et la quantité de pages collectées.
Comment: Coche « Activer la collecte périodique ». | « Intervalle » : 60 minutes au départ, 15 au minimum. | « Pages par cycle » : 4 au départ, 100 au maximum. | Appuie sur « Enregistrer », ou sur « Apprendre maintenant » pour un cycle immédiat.
Exemple: Toutes les 1440 minutes, soit une fois par jour, avec 20 pages.
Conseil: « Tester la recherche » vérifie que ta connexion fonctionne.
