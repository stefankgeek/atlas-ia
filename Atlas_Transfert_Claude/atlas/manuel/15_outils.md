# Connecteurs, disques et NAS
ouvre: connectors-open
fenetre: connectors-dialog

## connecteurs-ajouter | Ajouter un connecteur
reglages: cn-name cn-command cn-args cn-env
saisie: cn-name=Mes documents ; cn-command=npx ; cn-args=-y @modelcontextprotocol/server-filesystem "C:\Projets"
questions: à quoi sert un connecteur ; ajouter un serveur mcp ; connecter un outil ; npx introuvable
mots: mcp connecteur outil npx uvx serveur commande arguments
voir: plugins connecteurs-regles connecteurs-chat
Un connecteur donne un outil à ton IA : lire des fichiers, ouvrir une page web, utiliser Git.
Comment: Le plus simple : un plugin tout prêt, dans « Plugins ». Ici, tu relies un outil à la main. | « Ajouter en un clic » propose les connecteurs officiels. | Sinon, écris un nom et la commande qui lance l'outil. | « Arguments » : ce qui suit la commande. | « Variables d'environnement » : une par ligne, NOM=valeur, pour une clé par exemple. | Appuie sur « Ajouter », puis « Tester ».
Exemple: Commande npx, arguments -y @modelcontextprotocol/server-filesystem "C:\Projets"
Conseil: Un connecteur tourne avec tes droits. N'ajoute que ceux en qui tu as confiance. Les connecteurs officiels demandent Node.js ou uv. Un connecteur ne démarre que s'il est utile, puis s'arrête après dix minutes sans travail. Les clés écrites ici vont dans le coffre de ce PC.

## connecteurs-regles | Autoriser ou bloquer un outil
montre: #connectors-list
questions: ne plus demander l'autorisation ; bloquer un outil ; atlas demande toujours mon accord
mots: autorisation accord toujours demander désactivé
voir: connecteurs-ajouter connecteurs-chat
Chaque outil d'un connecteur a sa propre règle.
Comment: Appuie sur « Tester » pour voir la liste des outils. | Choisis la règle : « Demander », « Toujours autoriser » ou « Désactivé ». | Si un outil change après une mise à jour, « Toujours autoriser » redevient « Demander ».
Exemple: « Toujours autoriser » pour lire l'heure, « Demander » pour écrire un fichier.

## connecteur-en-ligne | Ajouter un connecteur en ligne
reglages: cr-name cr-url cr-key
saisie: cr-name=Notion ; cr-url=https://mcp.notion.com/mcp
montre: #remote-form
questions: ajouter un connecteur en ligne ; connecteur distant ; se connecter à un connecteur
mots: connecteur distant adresse http service clé connexion oauth notion
voir: connecteurs-ajouter connecteurs-regles
Certains services donnent une simple adresse à la place d'un programme à installer.
Comment: Écris un nom et colle l'adresse donnée par le service. | Remplis « Clé » seulement s'il t'en a donné une. | Appuie sur « Ajouter », puis sur « Se connecter » si le service demande un compte. | « Tester » montre ses outils.
Exemple: Adresse https://mcp.notion.com/mcp, puis « Se connecter ».
Conseil: Ce qu'Atlas envoie à ces outils part chez l'éditeur du service. La clé est gardée chiffrée sur ce PC.

## packs | Installer ou créer un pack
reglages: pack-file pack-name
montre: #pack-file
questions: installer un pack ; créer un pack ; partager mes skills ; installer un plugin claude code
mots: pack plugin zip skills agents connecteurs partager installer
voir: skills-activer connecteurs-ajouter connecteur-en-ligne
Un pack est un fichier .zip qui réunit des skills, des agents et des connecteurs. Les plugins de Claude Code ont la même forme.
Comment: Choisis le fichier dans « Installer un pack ». | Active ensuite ce que tu veux : tout arrive éteint. | Pour en créer un, ouvre « Faire mon pack », donne un nom, coche, puis « Créer le fichier ».
Exemple: Un pack « Mes outils » avec trois skills à toi, à copier sur ton autre PC.
Conseil: Un pack installé se retrouve aussi dans « Plugins ». Les programmes contenus dans un pack ne sont jamais installés ici : pour cela, passe par « Plugins ». Ton pack ne contient pas tes clés.

## ou-sont-mes-fichiers | Où Atlas range ses fichiers
ouvre: storage-open
fenetre: storage-dialog
montre: #places-list
questions: où sont rangées les ia ; combien de place prend atlas ; sur quel disque sont mes fichiers ; où sont les données d'entraînement
mots: rangement place disque dossier fichiers ia archives journaux entraînement taille
voir: deplacer-ia bibliotheque-externe dossier-donnees
Cette liste montre chaque sorte de fichier, son dossier, sa taille et la place libre du disque.
Pourquoi: Les IA pèsent des dizaines de gigaoctets. Tu vois tout de suite quel disque se remplit.
Comment: Ouvre « Appareils connectés », puis « Disques & NAS ».
Exemple: « IA d'Ollama · 46 Go utilisés · 219 Go libres ».
Conseil: Les conversations et les souvenirs restent sur ce PC : une base ouverte sur un NAS s'abîme à la moindre coupure. L'archivage, plus bas, en garde une copie ailleurs.

## deplacer-ia | Déplacer les IA sur un autre disque
ouvre: storage-open
fenetre: storage-dialog
reglages: move-path
saisie: move-path=D:\IA
montre: #move-panel
questions: mettre les ia sur un autre disque ; déplacer les modèles ollama ; mon disque c est plein ; changer le dossier des ia ; mettre les ia sur le nas
mots: déplacer disque d plein ssd nas dossier ollama_models changer
voir: ou-sont-mes-fichiers copie-rapide supprimer-ia
Atlas peut mettre toutes les IA d'Ollama sur un autre disque, sans les retélécharger.
Pourquoi: Le disque de Windows se remplit vite.
Comment: Ouvre « Disques & NAS ». | Écris le nouveau dossier, puis « Déplacer mes IA ». Tu peux continuer à discuter. | Quand tout marche, appuie sur « Effacer l'ancienne copie » pour libérer la place.
Exemple: D:\IA : tes IA iront dans D:\IA\modeles-ollama.
Conseil: Choisis un SSD local pour les IA actives et le NAS pour les sauvegardes. Déplacer les fichiers libère de l'espace sur C: ; cela n'ajoute ni RAM ni VRAM. Sur un disque dur ou un NAS, la vitesse de lecture et les coupures réseau peuvent ralentir surtout le chargement, et aussi le calcul si le moteur lit les poids depuis le disque en cours de réponse. Si le disque est débranché, Atlas te demande de le rebrancher et ne perd rien. L'application Ollama, si tu l'utilises à côté d'Atlas, cherche toujours dans l'ancien dossier.

## copie-rapide | Garder une copie rapide d'une IA du NAS
ouvre: storage-open
fenetre: storage-dialog
montre: #places-list
questions: ia lente à charger depuis le nas ; utiliser une ia sans le nas ; copie locale d'une ia
mots: cache copie rapide nas externe réseau lent charger débranché
voir: ajouter-gguf deplacer-ia
Une IA du second moteur rangée sur un NAS ou un disque externe peut avoir une copie sur ce PC.
Pourquoi: Elle se charge plus vite, et elle marche même si le NAS est éteint.
Comment: Ouvre « Disques & NAS ». | Dans « Copie rapide », appuie sur « Copier sur ce PC ». Ce cadre n'apparaît que si une de tes IA est sur un disque réseau ou externe. | « Retirer la copie » libère la place, sans toucher au fichier du NAS.
Exemple: Une IA de 20 Go sur un NAS à 100 Mo par seconde met plus de 3 minutes à se charger.

## bibliotheque-externe | Utiliser un disque externe ou un NAS
ouvre: storage-open
fenetre: storage-dialog
reglages: vault-kind vault-path vault-enabled
saisie: vault-kind=nas ; vault-path=\\NAS\Atlas
questions: utiliser mon nas ; connecter un nas synology ; mettre atlas sur un disque externe ; chemin du nas
mots: nas synology disque ssd partage réseau chemin archive
voir: bibliotheque-limites sauvegarder
Atlas peut archiver ses connaissances sur plusieurs disques ou NAS indépendants (jusqu'à huit destinations).
Comment: Crée d'abord le dossier sur le disque ou le NAS. | Ouvre « Disques & NAS » et, dans « Archives et sauvegardes », choisis le type de support. | Écris le chemin complet du dossier ou utilise « Parcourir ». | « Ajouter une destination » permet une seconde sauvegarde, avec son propre quota, sur un autre disque ou un NAS. | Coche « Activer l'archivage automatique », puis « Enregistrer ». | « Synchroniser maintenant » montre les octets copiés, le pourcentage, le débit et le temps restant estimé ; le suivi reste visible en haut du chat.
Exemple: Z:\Atlas pour un partage relié à une lettre, \\NAS\Atlas pour un partage réseau.
Conseil: Chaque destination conserve une archive indépendante. Les destinations se synchronisent en parallèle depuis la même copie SQLite. Si l'une est hors ligne, l'autre avance indépendamment ; la destination en échec est réessayée après environ une minute, puis de plus en plus rarement (30 minutes au plus) si l'erreur dure. Une opération réseau bloquée peut rester au délai d'attente du système. « Arrêter » préserve les fichiers déjà validés ; retire une destination sans effacer ses archives. La base active reste locale. La copie de la base complète inclut des conversations privées : n'utilise que des destinations de confiance. Si Atlas dit « Dossier inaccessible », ouvre le partage dans l'Explorateur Windows pour te connecter, puis réessaie.

## bibliotheque-limites | Taille et rythme de l'archive
ouvre: storage-open
reglages: vault-budget vault-interval vault-sources vault-history vault-learning vault-intelligence
questions: ma sauvegarde prend trop de place ; ma sauvegarde est trop longue ; quota de la bibliothèque ; fréquence de synchronisation ; nombre de sources web
mots: quota gio synchronisation minutes sources taille place énorme to corbeille recovery_objects
voir: bibliotheque-externe veille
Ces réglages limitent la place prise par chaque archive et la fréquence commune des synchronisations.
Comment: « Quota » : 100 Gio au départ. | « Synchronisation » : 30 minutes au départ, 5 au minimum, comptées depuis la fin de la sauvegarde précédente. | « Nombre maximum de sources Web » : 10 000 au départ. | « Versions historiques à garder » : trois versions par défaut, 0 pour désactiver, 30 au maximum ; les objets valides identiques ne sont pas recopiés. | « Synchroniser aussi après de nouveaux savoir-faire » : en dehors du chat, au plus une fois par minute pour les fiches seules, et toutes les 15 minutes si la base complète est sauvegardée. | Coche « Sauvegarde portable » pour garder aussi l'index de la mémoire et le lexique, les acquis neuronaux, les poids, les projets, les skills, les agents, les pièces jointes et la voix personnelle. La base complète est alors requise. | Appuie sur « Enregistrer ».
Exemple: Un NAS presque plein : quota à 20 Gio.
Conseil: La première sauvegarde portable peut durer longtemps, car des milliers de petits fichiers sont préparés sur ce PC puis envoyés un par un. Les suivantes ne reprennent que les fichiers nouveaux ou modifiés et la base ; toutes les une à deux semaines, Atlas relit aussi ce qui est déjà sauvegardé. Si une sauvegarde échoue, son erreur reste affichée sous la destination et dans « Activité en direct » ; Atlas réessaie de lui-même, de plus en plus rarement, en gardant le travail déjà fait. La copie portable exige de la place temporaire locale ; les bases SQLite sont cohérentes chacune à leur instant, pas toutes à un instant global. À chaque passage, Atlas retire les copies portables qu'aucune version conservée n'utilise et les copies interrompues, une heure au moins après leur écriture ; la place occupée et la place libérée s'affichent sous la destination. Compte environ deux fois la taille de ta base pour la dernière sauvegarde portable, et autant par version historique. Les fiches archivées, elles, sont toujours conservées. Sur un NAS, vide aussi la corbeille du partage : les fichiers remplacés ou retirés peuvent y rester. Dans les Propriétés de Windows, lis la ligne « Taille » : pour un partage réseau, « Taille sur le disque » peut afficher un chiffre bien plus grand que la réalité. La place vraiment utilisée se lit dans l'outil de stockage du NAS. Le débit est réduit pendant les réponses. Les modèles téléchargés, clés API, liaisons et caches ne sont pas archivés. Les archives sont en clair : choisis des supports privés. Pour récupérer, ouvre « Vérifier & réparer », puis « Reprendre mes données », et choisis le dossier AtlasVault ou une version de son sous-dossier history. La reprise vérifie les empreintes, s'effectue au redémarrage et n'est jamais lancée sans ton accord.
