# Skills et agents
ouvre: skills-open
fenetre: skills-dialog

## skills-activer | Trouver et activer un skill ou un agent
reglages: skills-query skills-filter
questions: c'est quoi un skill ; c'est quoi un agent ; activer un skill ; désactiver un agent
mots: compétence spécialiste activer liste recherche
voir: choix-automatique creer-discussion skills-github
Un skill est une fiche de méthode, un agent est un spécialiste. Atlas n'utilise que ceux qui sont activés.
Pourquoi: Ils donnent à l'IA une façon de travailler éprouvée, par exemple pour la sécurité ou les tests.
Comment: Ouvre « Skills & agents » et choisis l'onglet « Skills » ou « Agents ». | Cherche un mot, ou filtre la liste. | Active ceux dont tu as besoin.
Exemple: Cherche « godot » pour un projet de jeu, « seo » pour un site.
Conseil: N'active pas tout : des skills trop nombreux rendent le choix automatique moins précis. Le pack de cohérence comprend douze méthodes et quatre spécialistes sans droits d'action ; Atlas en sélectionne quelques-uns par demande et respecte leur désactivation. L'agent explicitement choisi reste prioritaire.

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
Conseil: Les tests sont facultatifs : une question par ligne, puis => et les mots attendus. Ils servent au bouton « Améliorer » d'un skill.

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
voir: autonomie-skills demander-skill skill-creer explorateur-fiches
Atlas peut proposer de lui-même de nouveaux skills et améliorer les tiens d'après leurs tests. Chaque version est gardée.
Comment: « Proposer » : tu valides chaque brouillon. | « Semi-auto » : activé seulement si les tests passent. | « Auto » : tout est activé et amélioré à l'intervalle choisi. | La case « Studio » propose un skill après chaque projet réussi. | L'Explorateur web en tire aussi de ses lectures, avec leurs sources. | Appuie sur « Enregistrer ».
Exemple: « Semi-auto » avec une amélioration toutes les 24 heures est un bon départ.
Conseil: Ce réglage ne concerne pas ce que tu demandes toi-même : cela s'ajoute d'un clic. Le délai en heures ne sert qu'en mode « Auto ».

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
questions: combien de skills par message ; nomic-embed-text ; modèle d'embeddings ; atlas choisit le mauvais skill
mots: embeddings sélection automatique nombre sens
voir: skills-activer agent-chat
À chaque message, Atlas choisit les skills activés les plus utiles.
Comment: « Skills par message » : de 0 à 6, 3 au départ. | « Modèle d'embeddings » : laisse vide pour un choix par mots-clés, ou écris nomic-embed-text pour un choix par le sens. | « Essayer une demande » montre ce qu'Atlas choisirait.
Exemple: Avec un petit modèle, mets 1 ou 2 : il a moins de texte à lire. Les profils spécialisés (architecture neuronale, évaluation indépendante, gestion mémoire, recherche, professeur, optimisation, diagnostic, bibliothèque, calcul distribué, énergie) sont sélectionnés sur les demandes explicites, sans droit d’action supplémentaire ni processus autonome lancé.

## skills-github | Importer des skills depuis GitHub
reglages: skills-add-repo skills-interval skills-auto skills-local-path skills-local-kind
questions: importer des skills github ; mettre à jour les skills ; ajouter un dépôt
mots: github dépôt import licence
voir: skills-activer
Atlas copie des skills publics sous licence libre. Il ne prend que les textes, jamais les programmes. « Importer depuis un dossier » accepte aussi un dossier local contenant des skills (SKILL.md) et agents (fichiers Markdown avec nom et description).
Comment: Écris un dépôt sous la forme propriétaire/nom. | Appuie sur « Importer / mettre à jour ». | Coche « Mettre à jour automatiquement » et choisis le nombre de jours, si tu le veux. | Active ensuite les skills qui t'intéressent. | Pour un dossier local, choisis le type et le chemin, puis « Importer le dossier ». Les nouvelles fiches arrivent désactivées ; les fichiers annexes, scripts et liens sont exclus, et aucune fiche existante n'est écrasée.
Exemple: anthropics/skills
Conseil: Lis un skill avant de l'activer : ses instructions guident ton IA.
