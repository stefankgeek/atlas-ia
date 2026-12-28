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
voir: examen-regler ajouter-question-examen entrainer-memoire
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
