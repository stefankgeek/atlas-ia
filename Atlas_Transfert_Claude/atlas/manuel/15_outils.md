# Connecteurs, disques et NAS
ouvre: connectors-open
fenetre: connectors-dialog

## connecteurs-ajouter | Ajouter un connecteur
reglages: cn-name cn-command cn-args cn-env
saisie: cn-name=Mes documents ; cn-command=npx ; cn-args=-y @modelcontextprotocol/server-filesystem "C:\Projets"
questions: à quoi sert un connecteur ; ajouter un serveur mcp ; connecter un outil ; npx introuvable
mots: mcp connecteur outil npx uvx serveur commande arguments
voir: connecteurs-regles connecteurs-chat
Un connecteur donne un outil à ton IA : lire des fichiers, ouvrir une page web, utiliser Git.
Comment: Le plus simple : « Ajouter en un clic ». | Sinon, écris un nom et la commande qui lance l'outil. | « Arguments » : ce qui suit la commande. | « Variables d'environnement » : une par ligne, NOM=valeur, pour une clé par exemple. | Appuie sur « Ajouter », puis « Tester ».
Exemple: Commande npx, arguments -y @modelcontextprotocol/server-filesystem "C:\Projets"
Conseil: Un connecteur tourne avec tes droits. N'ajoute que ceux en qui tu as confiance. Les connecteurs officiels demandent Node.js ou uv.

## connecteurs-regles | Autoriser ou bloquer un outil
montre: #connectors-list
questions: ne plus demander l'autorisation ; bloquer un outil ; atlas demande toujours mon accord
mots: autorisation accord toujours demander désactivé
voir: connecteurs-ajouter connecteurs-chat
Chaque outil d'un connecteur a sa propre règle.
Comment: Appuie sur « Tester » pour voir la liste des outils. | Choisis la règle : « Demander », « Toujours autoriser » ou « Désactivé ».
Exemple: « Toujours autoriser » pour lire l'heure, « Demander » pour écrire un fichier.

## bibliotheque-externe | Utiliser un disque externe ou un NAS
ouvre: storage-open
fenetre: storage-dialog
reglages: vault-kind vault-path vault-enabled
saisie: vault-kind=nas ; vault-path=\\NAS\Atlas
questions: utiliser mon nas ; connecter un nas synology ; mettre atlas sur un disque externe ; chemin du nas
mots: nas synology disque ssd partage réseau chemin archive
voir: bibliotheque-limites sauvegarder
Atlas peut archiver ses connaissances sur un autre disque ou sur un NAS.
Comment: Crée d'abord le dossier sur le disque ou le NAS. | Ouvre « Disques & NAS » et choisis le type de support. | Écris le chemin complet du dossier. | Coche « Activer l'archivage automatique », puis « Enregistrer ».
Exemple: Z:\Atlas pour un partage relié à une lettre, \\NAS\Atlas pour un partage réseau.
Conseil: Si Atlas dit « Dossier inaccessible », ouvre le partage dans l'Explorateur Windows pour te connecter, puis réessaie.

## bibliotheque-limites | Taille et rythme de l'archive
ouvre: storage-open
reglages: vault-budget vault-interval vault-sources
questions: quota de la bibliothèque ; fréquence de synchronisation ; nombre de sources web
mots: quota gio synchronisation minutes sources
voir: bibliotheque-externe veille
Ces réglages limitent la place prise par l'archive et sa fréquence.
Comment: « Quota » : 100 Gio au départ. | « Synchronisation » : 30 minutes au départ, 5 au minimum. | « Nombre maximum de sources Web » : 10 000 au départ. | Appuie sur « Enregistrer ».
Exemple: Un NAS presque plein : quota à 20 Gio.
