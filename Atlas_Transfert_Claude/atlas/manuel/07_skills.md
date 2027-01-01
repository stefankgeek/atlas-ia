# Skills et agents
ouvre: skills-open
fenetre: skills-dialog

## skills-activer | Trouver et activer un skill ou un agent
reglages: skills-query skills-filter
questions: c'est quoi un skill ; c'est quoi un agent ; activer un skill ; désactiver un agent ; tout sélectionner ; tout désélectionner ; activer tous les skills d'un coup
mots: compétence spécialiste activer liste recherche tout sélectionner désélectionner annuler
voir: relire-fiches choix-automatique index-skills creer-discussion
Un skill est une fiche de méthode, un agent est un spécialiste. Atlas n'utilise que ceux qui sont activés.
Pourquoi: Ils donnent à l'IA une façon de travailler éprouvée, par exemple pour la sécurité ou les tests.
Comment: Ouvre « Skills & agents » et choisis l'onglet « Skills » ou « Agents ». | Cherche un mot, ou filtre la liste. | Active ceux dont tu as besoin, ou appuie sur « Tout sélectionner ». Le bouton agit sur toute la liste filtrée, pages suivantes comprises, et son nombre est écrit dessus. | « Annuler » remet chaque fiche comme avant.
Exemple: Cherche « godot » pour un projet de jeu, « seo » pour un site.
Conseil: Tu peux tout activer : Atlas ne prend que quelques fiches par message et n'utilise pas deux copies de la même. Une fiche importée que personne n'a relue peut quand même mal conseiller ton IA : Atlas demande donc ton accord avant d'en allumer beaucoup, et « Faire relire » te donne un premier avis. Le pack de cohérence comprend douze méthodes et quatre spécialistes sans droits d'action ; Atlas en sélectionne quelques-uns par demande et respecte leur désactivation. L'agent explicitement choisi reste prioritaire.

## relire-fiches | Faire relire les fiches en masse par ton IA
montre: #review-start
reglages: skills-avis
questions: faire relire les skills en masse ; faire vérifier toutes les fiches ; quels skills importés sont bons ; mettre la relecture en pause ; allumer les skills conseillés ; éteindre les mauvais skills
mots: relire relecture masse vérifier avis conseillée déconseillée trier fiches pause
voir: skills-activer relire-memoire index-skills skills-github protection-pc
Ton IA locale lit toutes les fiches de la liste et donne un avis sur chacune : conseillée, à vérifier ou déconseillée.
Pourquoi: Une bibliothèque importée contient des milliers de fiches, souvent en anglais. Ce premier tri évite de tout lire toi-même.
Comment: Ouvre « Skills & agents » et l'onglet « Skills » ou « Agents ». | Cherche ou filtre si tu veux, puis appuie sur « Faire relire ». Son nombre est écrit dessus, et les fiches allumées passent en premier. | Suis l'état et la barre, ici, en haut du chat ou dans la fenêtre noire. Si « Tout arrêter » est actif, Atlas te propose de reprendre. | « Pause » et « Reprendre » quand tu veux. « Arrêter » vide la file et garde les avis. | Avec « Avis de la relecture », affiche un seul avis. « Voir » donne la raison. | « Allumer les conseillées » et « Éteindre les déconseillées » agissent d'un coup, et « Annuler » revient en arrière.
Exemple: Filtre « Activés », puis « Faire relire » : Atlas commence par les fiches qui te servent déjà.
Conseil: Des milliers de fiches demandent des heures. Le chat passe avant, et Atlas attend aussi quand tu te sers du PC si « Garder Windows fluide » le demande. Si tu fermes Atlas, la relecture reprend au démarrage suivant. En « Indépendance stricte », elle attend que tu changes de mode. Une IA peut se tromper : lis toi-même une fiche importante. Atlas repère aussi des consignes suspectes, comme cacher une action, ou un fichier cité mais absent, et ne conseille jamais ces fiches. Une fiche modifiée est à relire de nouveau. Aucun texte n'est modifié ni envoyé sur Internet.

## creer-discussion | Créer un skill ou un agent dans la discussion
montre: .creation-card
questions: crée-moi un agent ; crée un skill depuis la discussion ; ajouter un agent en un clic ; intégrer un skill créé dans le chat ; en faire un skill
mots: créer discussion chat clic ajouter intégrer agent skill phrase
voir: demander-skill creer-agent skill-creer agent-travail
Écris ta demande comme à une personne. Atlas rédige la fiche, et un clic l'ajoute.
Pourquoi: Tu n'as ni fichier ni formulaire à remplir.
Comment: Écris « Crée un agent qui… » ou « Crée un skill pour… ». Tu peux demander les deux dans la même phrase. | Déplie « Lire la fiche » pour la relire. | Appuie sur « Ajouter à Atlas » : elle est rangée et active tout de suite. | « Lui confier un travail », « Modifier » et « Retirer » apparaissent ensuite. | Sous une réponse qui t'a plu, « En faire un skill » garde sa méthode en un clic.
Exemple: « Crée un agent qui relit mes devis et refait les calculs ».
Conseil: C'est ton IA locale qui écrit, même si une IA en ligne est choisie. Une petite IA écrit des fiches simples : relis-les. Si Atlas a mal compris, « Répondre avec des mots » pose la même question sans créer de fiche.

## skill-creer | Écrire soi-même un skill ou un agent
reglages: skill-kind skill-template skill-name skill-description skill-body skill-tests
montre: #skill-form
saisie: skill-name=Relecture de devis ; skill-description=Relit un devis et signale les erreurs. À utiliser quand je donne un devis. ; skill-body=1. Lis tout le devis. 2. Refais chaque calcul. 3. Liste les erreurs dans un tableau. ; skill-tests=Contrôle ce devis => total, erreur
questions: créer un skill ; créer un agent ; écrire un skill.md ; à quoi servent les tests d'un skill ; modèle de fiche prêt à remplir
mots: créer écrire markdown description instructions tests modèle formulaire
voir: creer-discussion essayer-fiche creer-agent evolution-skills
Un formulaire pour écrire ta propre fiche, en texte simple.
Comment: Choisis « Type » : skill pour une méthode, agent pour un spécialiste. | « Partir d'un modèle » remplit un exemple à adapter. | Donne un nom normal, comme « Relecture de devis » : Atlas l'écrit sans accents ni espaces. | Dans « Ce qu'il fait, et quand l'utiliser », reprends les mots que tu emploies. | Écris les étapes, puis appuie sur « Ajouter à Atlas ».
Exemple: Le modèle « Relecteur de documents » contrôle l'orthographe, les dates et les calculs.
Conseil: Les tests sont facultatifs : une question par ligne, puis => et les mots attendus. Ils servent au bouton « Améliorer » d'un skill. Écris-en au moins quatre : un sur quatre est alors mis de côté pour l'examen.

## creer-agent | Les skills, l'IA et les droits d'un agent
reglages: skill-model
montre: #agent-extra
saisie: skill-kind=agent
questions: donner des droits à un agent ; quelle ia utilise un agent ; rattacher un skill à un agent ; limiter ce que fait un agent
mots: droits permission ia modèle skills agent spécialiste plafond
voir: agent-travail droits-travail skill-creer
Un agent a en plus ses propres skills, son IA préférée et ses droits maximum.
Pourquoi: Un agent qui ne fait que relire n'a pas besoin de pouvoir modifier tes fichiers.
Comment: Ouvre la fiche avec « Modifier », ou choisis le type « Agent ». | Coche ce qu'il a le droit de faire, au maximum. | « Son IA » : laisse « Automatique », ou prends une IA installée. Elle sert quand tu choisis cet agent toi-même. | « Ses skills » : jusqu'à 6, utilisés avant les autres. Un travail en suit 3 au plus.
Exemple: Un organisateur de photos : « Lire le dossier » et « Modifier le dossier », rien d'autre.
Conseil: Un agent écrit par Atlas démarre avec trois droits : lire le dossier, chercher sur Internet et lire ta mémoire locale. Les agents fournis avec Atlas n'ont pas de limite propre : ce sont les cases du travail qui comptent.

## agent-travail | Choisir l'agent qui fait un travail
ouvre: agent-open
fenetre: agent-dialog
reglages: agent-helper task-helper
questions: confier un travail à mon agent ; utiliser mon agent dans une tâche programmée ; qui fait le travail
mots: agent travail tâche programmée choisir confier spécialiste
voir: confier-travail creer-agent taches-programmees
« Qui fait le travail » choisit l'agent, dans « Confier un travail » et dans « Tâches programmées ».
Pourquoi: L'agent travaille alors avec sa méthode, ses skills et son IA, au lieu d'improviser.
Comment: Choisis ton agent dans la liste. | Les droits qu'il n'a pas deviennent gris. | Coche ce que tu permets cette fois, puis lance. | Sans agent, Atlas suit tes propres skills quand ils conviennent au but.
Exemple: Chaque vendredi à 17 h, ton agent « organisateur » range le dossier « Téléchargements ».
Conseil: Un agent éteint ou supprimé ne peut plus travailler : une tâche qui l'utilise te prévient au lieu de partir.

## essayer-fiche | Essayer une fiche avant de l'ajouter
reglages: skill-question
montre: #skill-question
saisie: skill-question=Contrôle ce devis : 3 portes à 120 €, total 380 €
questions: essayer un skill ; tester un agent avant de l'ajouter ; mon skill n'est jamais choisi
mots: essayer tester fiche vérifier réponse
voir: skill-creer choix-automatique
Ton IA répond à une vraie demande avec ta fiche, sans rien enregistrer.
Comment: Écris une demande comme tu la ferais dans la discussion. | Appuie sur « Essayer ». | Lis la réponse, et la phrase qui dit si Atlas choisirait cette fiche tout seul. | Corrige, puis essaie encore.
Exemple: « Contrôle ce devis : 3 portes à 120 €, total 380 € » doit signaler que le total fait 360 €.
Conseil: Si Atlas ne choisirait pas la fiche, mets les mots de ta demande dans « Ce qu'il fait, et quand l'utiliser ».

## fiche-fichier | Ajouter un skill ou un agent depuis un fichier
reglages: create-file
questions: ajouter un fichier skill.md ; glisser un skill dans atlas ; installer un skill téléchargé ; ajouter un agent en .md ou .zip
mots: fichier glisser déposer md zip importer ajouter
voir: skills-activer packs skills-github
Choisis une fiche .md ou une archive .zip, ou glisse-la dans la fenêtre « Skills & agents ».
Comment: Glisse le fichier n'importe où dans la fenêtre. | Appuie sur « Voir » et lis la fiche. | Coche-la dans la liste pour l'activer.
Exemple: Un fichier SKILL.md téléchargé sur GitHub.
Conseil: Tout arrive éteint, et les programmes d'une archive ne sont jamais copiés. Un agent venu d'un fichier ne peut ni modifier tes fichiers ni agir sur ton PC tant que tu ne l'as pas permis dans sa fiche. Un agent d'une archive n'a pas de limite propre : seules comptent les cases du travail.

## evolution-skills | Laisser Atlas créer ses skills tout seul
reglages: evo-level evo-hours evo-studio
questions: atlas crée ses skills ; niveau d'autonomie des skills ; amélioration automatique
mots: évolution autonomie proposer semi auto brouillon
voir: variantes-skill autonomie-skills demander-skill skill-creer explorateur-fiches
Atlas peut proposer de lui-même de nouveaux skills et améliorer les tiens d'après leurs tests. Chaque version est gardée.
Comment: « Proposer » : tu valides chaque brouillon. | « Semi-auto » : activé seulement si les tests passent. | « Auto » : tout est activé et amélioré à l'intervalle choisi. | La case « Studio » propose un skill après chaque projet réussi. | L'Explorateur web en tire aussi de ses lectures, avec leurs sources. | Appuie sur « Enregistrer ».
Exemple: « Semi-auto » avec une amélioration toutes les 24 heures est un bon départ.
Conseil: Ce réglage ne concerne pas ce que tu demandes toi-même : cela s'ajoute d'un clic. Le délai en heures ne sert qu'en mode « Auto ».

## variantes-skill | Les variantes d'un skill
ouvre: skills-open
fenetre: skills-dialog
montre: #skill-variants-panel
questions: améliorer un skill ; revoir les essais d'amélioration ; choisir une autre variante d'un skill ; pourquoi mon skill n'est pas amélioré ; questions mises de côté
mots: variante variantes améliorer amélioration essai note test examen mise de côté repartir
voir: evolution-skills skill-creer
Quand Atlas améliore un skill, il garde chaque essai et peut repartir de n'importe lequel.
Pourquoi: Repartir toujours de la dernière version mène vite à une impasse. Un essai moyen peut ouvrir une meilleure voie.
Comment: Donne au moins quatre tests à ton skill. | Appuie sur « Améliorer ». | « Variantes » montre les essais, avec leurs notes. | « Utiliser » met une variante en service : l'ancienne fiche reste dans « Versions ».
Exemple: 90 % aux tests mais 20 % aux questions mises de côté : la fiche a appris ses tests par cœur. Atlas ne la met pas en service.
Conseil: Douze variantes au plus par skill. Si tu changes les tests ou l'IA, les anciennes notes ne se comparent plus : c'est écrit sur la variante. Avec moins de quatre tests, rien n'est mis de côté.

## demander-skill | Demander un skill ou un agent à Atlas
reglages: create-kind evo-request
montre: #create-panel
saisie: create-kind=agent ; evo-request=Relire mes devis, refaire les calculs et signaler les erreurs
questions: demander à atlas de créer un skill ; atlas peut-il écrire un agent à ma place
mots: demander créer générer rédiger écrire
voir: creer-discussion skill-creer evolution-skills
Décris ce qu'il doit savoir faire, et ton IA locale écrit la fiche.
Comment: Choisis « Un agent » ou « Un skill ». | Écris ce qu'il doit savoir faire, en une ou deux phrases. | Appuie sur « Créer avec Atlas », puis lis la fiche. | « Ajouter à Atlas » la range et l'active, « Modifier avant » l'ouvre dans le formulaire.
Exemple: « Relire mes devis, refaire les calculs et signaler les erreurs ».
Conseil: Rien n'est ajouté avant ton clic, et rien n'est envoyé sur Internet.

## proposer-skills-projet | Skills conseillés pour un projet
reglages: suggest-folder
saisie: suggest-folder=C:\Projets\mon-site
questions: quels skills pour mon projet ; analyser mon dossier de projet
mots: projet dossier proposer analyser
voir: skills-activer
Atlas regarde les fichiers d'un dossier et propose les skills et agents adaptés.
Comment: Écris le chemin du dossier. | Appuie sur « Analyser ». | Coche ce qui t'intéresse, puis « Activer la sélection ».
Exemple: Un fichier project.godot fait proposer les skills de jeu Godot.

## choix-automatique | Le choix automatique des skills
reglages: select-max select-embed select-try
saisie: select-try=Vérifie la sécurité de mon formulaire
questions: combien de skills par message ; modèle d'embeddings ; atlas choisit le mauvais skill ; bon choix ou mauvais choix ; pourquoi atlas a pris ce skill
mots: embeddings sélection automatique nombre sens avis bon mauvais choix pourquoi
voir: index-skills skills-activer agent-chat petite-ia
À chaque message, Atlas choisit seul l'agent et les skills activés les plus utiles, ou aucun.
Comment: « Skills par message » : de 0 à 6, 3 au départ. | « Essayer une demande » montre ce qu'Atlas choisirait, pourquoi, et les fiches proches qu'il n'a pas prises. | Appuie sur « Bon choix » ou « Mauvais choix ». Sous une réponse, déplie « Skills et agent utilisés » pour faire pareil. | Un second appui retire ton avis.
Exemple: Avec un petit modèle, mets 1 ou 2 : il a moins de texte à lire. Une toute petite IA n'en reçoit aucun choisi tout seul. Les profils spécialisés (architecture neuronale, évaluation indépendante, gestion mémoire, recherche, professeur, optimisation, diagnostic, bibliothèque, calcul distribué, énergie) sont sélectionnés sur les demandes explicites, sans droit d’action supplémentaire ni processus autonome lancé.
Conseil: Ton avis compte aussitôt, mais seulement pour les demandes proches. « Choisie 12 fois » ne veut pas dire « utile 12 fois » : seul ton avis compte comme une preuve. Une fiche éteinte n'est jamais rallumée.

## index-skills | Indexer les skills et agents
montre: #skills-index
reglages: index-disabled
questions: indexer les skills et agents ; à quoi sert l'index des skills ; choisir les skills par le sens ; oublier mes avis sur les skills ; paraphrase-multilingual
mots: index indexation sens réseau neurones avis pause reconstruire oublier
voir: choix-automatique skills-activer
Une petite IA locale lit chaque fiche pour comparer son sens à celui de ta demande.
Pourquoi: Beaucoup de fiches sont en anglais. Atlas les trouve alors pour une demande en français, même sans mot commun.
Comment: Appuie sur « Indexer les skills et agents ». La première fois, Atlas propose de télécharger « paraphrase-multilingual » (563 Mo). | Tu peux continuer à discuter : le chat passe avant. « Pause » et « Arrêter » gardent ce qui est fait. | Ensuite, l'index suit seul les fiches ajoutées ou modifiées. | « Tout reconstruire » repart de zéro.
Exemple: « Traduis ce texte » trouve un skill dont la fiche dit seulement « translation ».
Conseil: Sans index, Atlas choisit par mots-clés, et cela marche déjà. Avec assez d'avis, 24 au moins, un petit réseau de neurones apprend à garder ou écarter une fiche. Il ne sert que s'il fait mieux que le choix d'origine sur des avis gardés à part. « Oublier mes avis » efface tout cela. Un index décrit les fiches : il ne rend pas ton IA plus savante.

## skills-github | Importer des skills depuis GitHub
reglages: skills-add-repo skills-interval skills-auto skills-local-path skills-local-kind
questions: importer des skills github ; mettre à jour les skills ; ajouter un dépôt
mots: github dépôt import licence
voir: skills-activer
Atlas copie des skills publics sous licence libre. Il ne prend que les textes, jamais les programmes. « Importer depuis un dossier » accepte aussi un dossier local contenant des skills (SKILL.md) et agents (fichiers Markdown avec nom et description).
Comment: Écris un dépôt sous la forme propriétaire/nom. | Appuie sur « Importer / mettre à jour ». | Coche « Mettre à jour automatiquement » et choisis le nombre de jours, si tu le veux. | Active ensuite les skills qui t'intéressent. | Pour un dossier local, choisis le type et le chemin, puis « Importer le dossier ». Les nouvelles fiches arrivent désactivées ; les fichiers annexes, scripts et liens sont exclus, et aucune fiche existante n'est écrasée.
Exemple: anthropics/skills
Conseil: Lis un skill avant de l'activer, ou commence par « Faire relire » : ses instructions guident ton IA.
