# Skills et agents
ouvre: skills-open
fenetre: skills-dialog

## skills-activer | Trouver et activer un skill ou un agent
reglages: skills-query skills-filter
questions: c'est quoi un skill ; c'est quoi un agent ; activer un skill ; désactiver un agent
mots: compétence spécialiste activer liste recherche
voir: choix-automatique skill-creer skills-github
Un skill est une fiche de méthode, un agent est un spécialiste. Atlas n'utilise que ceux qui sont activés.
Pourquoi: Ils donnent à l'IA une façon de travailler éprouvée, par exemple pour la sécurité ou les tests.
Comment: Ouvre « Skills & agents » et choisis l'onglet « Skills » ou « Agents ». | Cherche un mot, ou filtre la liste. | Active ceux dont tu as besoin.
Exemple: Cherche « godot » pour un projet de jeu, « seo » pour un site.
Conseil: N'active pas tout : des skills trop nombreux rendent le choix automatique moins précis.

## skill-creer | Créer un skill ou un agent
reglages: skill-kind skill-name skill-description skill-body skill-tests
saisie: skill-name=deploiement-netlify ; skill-description=Déployer un site statique sur Netlify. À utiliser quand je veux mettre un site en ligne. ; skill-body=1. Vérifier le dossier de sortie. ; skill-tests=Comment déployer mon site sur Netlify ? => netlify, build, dossier
questions: créer un skill ; créer un agent ; écrire un skill.md ; à quoi servent les tests d'un skill
mots: créer markdown description instructions tests
voir: evolution-skills skills-activer
Tu peux écrire ta propre fiche de méthode, en texte simple.
Comment: « Type » : skill pour une méthode, agent pour un spécialiste. | « Nom » : en minuscules, avec des tirets. | « Description » : ce qu'il fait et quand l'utiliser. C'est ce texte qui sert à le choisir. | « Instructions » : les étapes à suivre. | « Tests » : une question par ligne, puis => et les mots attendus. | Appuie sur « Créer ».
Exemple: Nom deploiement-netlify, test « Comment déployer mon site ? => netlify, build ».
Conseil: Soigne la description : trop vague, le skill ne sera jamais choisi.

## evolution-skills | Laisser Atlas créer ses skills
reglages: evo-level evo-hours evo-studio
questions: atlas crée ses skills ; niveau d'autonomie des skills ; amélioration automatique
mots: évolution autonomie proposer semi auto brouillon
voir: autonomie-skills demander-skill skill-creer
Atlas peut écrire de nouveaux skills et les améliorer d'après leurs tests. Chaque version est gardée.
Comment: « Proposer » : tu valides chaque brouillon. | « Semi-auto » : activé seulement si les tests passent. | « Auto » : tout est activé et amélioré à l'intervalle choisi. | La case « Studio » propose un skill après chaque projet réussi. | Appuie sur « Enregistrer ».
Exemple: « Semi-auto » avec une amélioration toutes les 24 heures est un bon départ.
Conseil: Le délai en heures ne sert qu'en mode « Auto ».

## demander-skill | Demander un skill à Atlas
reglages: evo-request
saisie: evo-request=Un skill pour écrire des tests Playwright pour mes sites
questions: demander à atlas de créer un skill ; brouillon de skill
mots: demander créer brouillon générer
voir: evolution-skills skill-creer
Décris la compétence voulue, et Atlas écrit la fiche et ses tests.
Comment: Écris ta demande dans « Demander un nouveau skill à Atlas ». | Appuie sur « Créer avec Atlas ». | Relis le brouillon dans « Brouillons à valider », puis accepte ou refuse.
Exemple: « Un skill pour écrire des tests Playwright pour mes sites. »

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
Exemple: Avec un petit modèle, mets 1 ou 2 : il a moins de texte à lire.

## skills-github | Importer des skills depuis GitHub
reglages: skills-add-repo skills-interval skills-auto
questions: importer des skills github ; mettre à jour les skills ; ajouter un dépôt
mots: github dépôt import licence
voir: skills-activer
Atlas copie des skills publics sous licence libre. Il ne prend que les textes, jamais les programmes.
Comment: Écris un dépôt sous la forme propriétaire/nom. | Appuie sur « Importer / mettre à jour ». | Coche « Mettre à jour automatiquement » et choisis le nombre de jours, si tu le veux. | Active ensuite les skills qui t'intéressent.
Exemple: anthropics/skills
Conseil: Lis un skill avant de l'activer : ses instructions guident ton IA.
