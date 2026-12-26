# Direction d'Atlas
ouvre: direction-open
fenetre: direction-dialog

## direction-activer | Appliquer ma direction
reglages: direction-enabled
questions: à quoi sert la direction ; atlas ne suit pas mes règles ; donner des consignes permanentes
mots: direction consigne instructions permanentes activer
voir: mission objectifs regles
La direction est le texte qu'Atlas relit avant chaque réponse de l'IA locale : ce qu'elle doit devenir et comment se comporter.
Comment: Ouvre « Direction d'Atlas ». | Coche « Appliquer ma direction dans Atlas ». | Remplis ce que tu veux, puis appuie sur « Enregistrer ».
Exemple: Si Atlas ignore tes règles, vérifie d'abord que cette case est cochée.
Conseil: Un petit modèle peut oublier une règle. Garde un texte court.

## mission | La mission
reglages: direction-mission
saisie: direction-mission=Devenir experte en jeux Unity et en Python, et m'apprendre à programmer pas à pas.
questions: qu'écrire dans la mission ; définir le rôle d'atlas
mots: mission rôle but
voir: objectifs regles
La mission dit en une ou deux phrases ce que ton IA doit devenir.
Comment: Écris le domaine, puis ce que tu attends d'elle. | Appuie sur « Enregistrer ».
Exemple: « Devenir experte en jeux Unity et m'apprendre à programmer pas à pas. »

## objectifs | Les objectifs
montre: #direction-add-objective
questions: ajouter un objectif ; changer l'ordre des objectifs ; à quoi servent les objectifs
mots: objectif but priorité atteint
voir: professeur-seance explorateur-lancer ajouter-question-examen
Un objectif est une chose que ton IA doit savoir faire. Le premier de la liste est le plus important.
Pourquoi: Le mode Professeur et l'Explorateur web choisissent leurs sujets dans cette liste.
Comment: Appuie sur « Ajouter un objectif » et écris-le en une phrase. | Utilise la flèche pour le faire monter. | Passe-le à « Atteint » quand tu es satisfait. | Appuie sur « Enregistrer ».
Exemple: « Savoir expliquer les boucles en Python à un débutant. »
Conseil: Deux ou trois objectifs précis valent mieux que dix objectifs vagues.

## regles | Les règles « Toujours » et « Jamais »
montre: #direction-add-rule
questions: ajouter une règle ; interdire quelque chose à atlas ; toujours répondre en français
mots: règle toujours jamais interdire obliger
voir: caractere direction-essayer
Une règle dit ce qu'Atlas doit toujours ou jamais faire.
Comment: Appuie sur « Ajouter une règle ». | Choisis « Toujours » ou « Jamais », puis écris une phrase courte. | Décoche une règle pour la suspendre sans la perdre. | Appuie sur « Enregistrer ».
Exemple: « Toujours commenter le code en français. » « Jamais utiliser de bibliothèque payante. »

## caractere | Ton, longueur et franchise
reglages: direction-tone direction-length direction-frankness
questions: changer le caractère d'atlas ; atlas plus direct ; atlas plus drôle ; réponses courtes tout le temps
mots: ton humour franc tact personnalité longueur
voir: style-reponse style-personnalise
Ces trois menus règlent la façon de parler de ton IA locale.
Comment: « Ton » : chaleureux, neutre, direct ou avec humour. | « Longueur » : courte, moyenne ou détaillée. | « Franchise » : avec tact, franche ou très critique. | Appuie sur « Enregistrer ».
Exemple: Pour faire relire un texte sans complaisance : ton direct, franchise « Très critique ».
Conseil: Un style choisi dans le chat passe avant ces réglages.

## autonomie-skills | L'autonomie d'Atlas
reglages: direction-autonomy
questions: atlas peut-il créer des skills seul ; valider les compétences ; autonomie
mots: autonomie valider compétence seul
voir: evolution-skills regles
Ce menu dit si Atlas peut activer sans toi les compétences (skills) qu'il écrit de sa propre initiative. Celles que tu lui demandes s'ajoutent d'un clic.
Comment: « Il propose, je valide » : rien ne change sans toi. | « Il l'active si ses tests passent, puis me la montre » : bon équilibre. | « Il l'active et l'améliore seul » : le plus libre.
Exemple: Pour débuter, prends « Il propose, je valide ».
Conseil: C'est le même réglage que « Niveau d'autonomie » dans « Skills & agents ».

## direction-en-ligne | Envoyer ma direction aux IA en ligne
reglages: direction-online
questions: envoyer ma direction en ligne
mots: vie privée hébergeur direction internet
voir: enligne-activer direction-activer
Décochée, ta direction reste sur ton PC. Cochée, son texte part aussi vers l'IA en ligne que tu utilises.
Pourquoi: Les IA en ligne suivent alors les mêmes règles que ton IA locale.
Comment: Relis ta direction et retire tout ce qui est personnel. | Coche la case. | Appuie sur « Enregistrer ».
Exemple: « Répondre en français avec des exemples » peut partir sans risque. Ton nom ou ton adresse, non.

## direction-essayer | Essayer et revenir en arrière
reglages: direction-question
questions: tester ma direction ; annuler un changement de direction ; ancienne version de la direction
mots: comparer essayer historique revenir
voir: direction-activer
« Comparer » pose la même question sans, puis avec ta direction. L'historique garde tes 100 dernières versions.
Comment: Écris une question et appuie sur « Comparer ». | Lis les deux réponses. | Dans « Historique », appuie sur « Revenir » pour reprendre une ancienne version.
Exemple: « Explique-moi une boucle en Python » montre bien l'effet du ton choisi.
