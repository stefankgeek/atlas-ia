# Professeur et examen
ouvre: teacher-open
fenetre: teacher-dialog

## professeur-seance | Lancer une séance du Professeur
reglages: teacher-topic
saisie: teacher-topic=Les boucles en Python
questions: à quoi sert le professeur ; entraîner mon ia avec des exercices ; lancer une séance
mots: professeur exercice séance correction apprendre
voir: professeur-regler professeur-trancher examen-passer enligne-activer
Ton IA locale fait des exercices. Le mode historique consulte deux IA en ligne gratuites. Le mode local indépendant calcule lui-même les bonnes réponses.
Pourquoi: Elle retient les corrections confirmées, et les relit avant de répondre à une question proche.
Comment: Ouvre « Mode Professeur ». | Autorise les IA en ligne pour le mode historique, ou clique « Activer autonomie locale » pour des exercices vérifiables sans réseau. | Écris un sujet, ou laisse vide pour suivre tes objectifs. | Appuie sur « Commencer ».
Exemple: « Les boucles en Python. »
Conseil: Le mode local propose calcul, suites, comparaison, pourcentages, équations, comptage et loi d'Ohm théorique. Il n'apprend pas une matière arbitraire sans correcteur indépendant. Seules les questions et les réponses de code du mode historique partent en ligne.

## professeur-trancher | Choisir la bonne réponse
montre: #teacher-message
questions: à toi de trancher ; les deux ia ne sont pas d'accord ; réponses à valider
mots: trancher désaccord valider choisir
voir: professeur-seance lecons
Quand les deux IA ne sont pas d'accord, rien n'est appris avant ton choix.
Comment: Ouvre « Mode Professeur », partie « À toi de trancher » (elle apparaît quand il y a une question). | Garde une des réponses, écris la tienne ou écarte la question.
Exemple: Tu ne sais pas qui a raison ? Écarte la question : c'est mieux que d'apprendre une erreur.

## professeur-regler | Régler les séances
reglages: teacher-enabled teacher-local teacher-every teacher-session teacher-day teacher-start-hour teacher-end-hour teacher-subjects
questions: séances automatiques ; combien d'exercices par jour ; horaires du professeur
mots: fréquence horaire exercices jour automatique sujets
voir: professeur-seance quotas
Ces réglages laissent le Professeur travailler seul, dans tes limites.
Comment: Coche « Faire des séances régulièrement quand Atlas est ouvert ». | Le bouton « Activer autonomie locale » programme les séances vérifiables sans IA en ligne, et « Suspendre autonomie locale » arrête les départs automatiques. Tu peux aussi choisir le correcteur dans les réglages. | Fréquence : 6 heures au départ. | Exercices par séance : 3 au départ, 10 au maximum. | Exercices par jour : 10 au départ, 100 au maximum. | Choisis les heures et les sujets en plus. | Appuie sur « Enregistrer les réglages ».
Exemple: 5 exercices par séance, de 20 h à 23 h.
Conseil: Le mode en ligne utilise deux ou trois demandes gratuites par exercice ; le mode local ne consomme aucun quota en ligne mais nécessite le modèle local.

## examen-passer | Passer un examen
ouvre: exam-open
fenetre: exam-dialog
montre: #exam-start
questions: mon ia progresse-t-elle ; noter mon ia ; à quoi sert l'examen ; combien de temps dure un examen
mots: examen note progrès mesurer évaluer
voir: examen-regler ajouter-question-examen entrainer-memoire tableau-notes
L'examen pose à ton IA des questions qu'elle n'a jamais apprises, pour mesurer un vrai progrès.
Comment: Passe un examen avant un entraînement. | Entraîne ton IA. | Repasse un examen et regarde « Avant et après ».
Exemple: 12 bonnes réponses sur 30 au départ, 16 après un entraînement.
Conseil: Avec peu de questions, un écart peut venir du hasard. Atlas te le signale.

## examen-regler | Régler l'examen
ouvre: exam-open
reglages: exam-enabled exam-size exam-start-hour exam-end-hour
questions: examen automatique ; combien de questions par examen
mots: automatique questions nombre horaire
voir: examen-passer
Atlas peut passer l'examen tout seul à chaque nouvelle version de ton modèle.
Comment: Coche la case pour l'examen automatique. | « Questions par examen » : 30 au départ, de 5 à 200. | Choisis les heures permises ; la même heure deux fois veut dire toute la journée. | Appuie sur « Enregistrer les réglages ».
Exemple: 60 questions entre 1 h et 6 h pour une mesure plus fiable, la nuit.

## ajouter-question-examen | Ajouter mes propres questions
ouvre: exam-open
reglages: exam-question exam-answer exam-topic
saisie: exam-question=Combien de cordes a une guitare classique ? ; exam-answer=6 ; exam-topic=Musique
questions: ajouter une question d'examen ; mesurer un objectif
mots: question réponse sujet réservée
voir: examen-passer objectifs
Tes questions rendent l'examen utile pour tes propres sujets.
Comment: Écris une question dont tu connais la réponse. | Écris la bonne réponse. | Choisis un sujet ; prends le texte d'un objectif pour mesurer cet objectif. | Appuie sur « Ajouter la question ».
Exemple: « Combien de cordes a une guitare classique ? » Réponse : 6.
Conseil: Si la réponse est un nombre, écris seulement le nombre. Ces questions ne sont jamais apprises.

## tableau-notes | Comparer Atlas aux autres IA
ouvre: tableau-open
fenetre: tableau-dialog
montre: #tableau-board
questions: tableau de notes ; atlas est-il meilleur que chatgpt ; atlas progresse-t-il à chaque version ; classement des ia ; que veut dire l'écart avec atlas
mots: tableau note classement comparer version chatgpt claude écart erreurs progrès
voir: tableau-passer tableau-coller examen-passer comparer-ia
Le « Tableau de notes » pose les mêmes 40 questions à Atlas et à d'autres IA. Tu vois qui répond le mieux, et si chaque version d'Atlas fait mieux que la précédente.
Pourquoi: Une impression ne suffit pas. Des questions qui ne changent jamais montrent un vrai progrès, ou un recul.
Comment: Ouvre « Tableau de notes », dans « Apprentissage ». | « Note » : les bonnes réponses sur 40. | « Écart avec Atlas » : ce que l'IA fait de plus ou de moins. « Peut-être le hasard » veut dire qu'il ne prouve rien. | « Erreurs » : les réponses fausses données avec assurance. Dire « je ne sais pas » n'en est pas une. | « Détail » montre chaque question, la réponse et la bonne. | « Atlas, version par version » garde la note de chaque version.
Exemple: Atlas 31 sur 40, la même IA sans Atlas 28 sur 40 : trois points de plus, peut-être par hasard.
Conseil: Huit sujets : calcul, logique, français, connaissances, programmation, électronique, lecture et pièges. Le tableau ne juge ni le style, ni les longues discussions, ni les images, ni un vrai programme. Les questions sont publiques sur GitHub : une IA pourrait les avoir déjà lues.

## tableau-passer | Lancer le tableau de notes
ouvre: tableau-open
fenetre: tableau-dialog
montre: #tableau-start
reglages: tableau-enabled tableau-start-hour tableau-end-hour
questions: noter atlas ; faire passer les 40 questions ; noter atlas à chaque version ; combien de temps dure le tableau de notes
mots: tableau commencer série automatique horaire version noter
voir: tableau-notes tableau-coller enligne-activer
Tu choisis qui répond : Atlas, tes IA installées seules, ou tes IA en ligne déjà autorisées.
Pourquoi: Comparer Atlas à la même IA seule montre ce qu'Atlas apporte vraiment.
Comment: Coche Atlas et une ou deux IA. | Appuie sur « Commencer ». Tu peux continuer à écrire dans le chat : tu passes avant. | « Arrêter » garde les réponses déjà données : « Commencer » reprend la suite pendant 7 jours. | « Noter Atlas tout seul à chaque nouvelle version » le fait une fois par version, dans les heures choisies. La même heure deux fois veut dire toute la journée.
Exemple: Coche « Noter Atlas tout seul à chaque nouvelle version », de 1 h à 6 h.
Conseil: Atlas répond comme dans la discussion, mais sans ta mémoire, sans Internet et sans connecteur, pour que deux versions restent comparables. En « Indépendance stricte », seul Atlas peut répondre. Une IA en ligne utilise ton quota gratuit : 40 demandes par passage.

## tableau-coller | Ajouter ChatGPT au tableau de notes
ouvre: tableau-open
fenetre: tableau-dialog
montre: #tableau-paste
reglages: tableau-name tableau-text
saisie: tableau-name=ChatGPT ; tableau-text=Q1 = 1776
questions: comparer atlas à chatgpt ; ajouter claude ou gemini au tableau ; coller les réponses d'une autre ia
mots: chatgpt claude gemini copier coller questionnaire
voir: tableau-notes tableau-passer
Une IA qu'Atlas ne peut pas interroger gratuitement entre quand même au tableau : tu fais le messager.
Comment: « Copier les 40 questions ». | Colle-les dans l'autre IA, sans sa recherche sur Internet. | Écris son nom dans Atlas et colle toute sa réponse. | Appuie sur « Noter ses réponses ».
Exemple: Une ligne de sa réponse : « Q1 = 1776 ».
Conseil: Cette IA reçoit les 40 questions d'un coup, Atlas une par une. Garde cette différence en tête : le tableau l'indique par « réponses collées ».
