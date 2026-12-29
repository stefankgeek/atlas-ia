# Studio et projets
ouvre: studio-open
fenetre: studio-dialog

## studio-projet | Créer un programme avec le Studio
reglages: studio-spec studio-runtime studio-attempts
saisie: studio-spec=Écrire une bibliothèque de calcul de résistances en série et en parallèle, avec validation des entrées.
questions: créer un programme ; faire un projet autonome ; à quoi sert le studio ; quel langage choisir
mots: studio code programme langage python javascript essais tests
voir: docker studio-options studio-bibliotheques
Le Studio écrit un programme, le teste, puis corrige ses erreurs tout seul.
Pourquoi: Tu reçois un code qui a vraiment été lancé et testé, pas seulement écrit.
Comment: Décris le programme dans « Cahier des charges ». | Choisis le langage. | « Essais » : combien de fois Atlas peut corriger, 3 au départ. | Appuie sur « Créer, tester, corriger ».
Exemple: « Une bibliothèque Python qui calcule des résistances en série et en parallèle, et refuse les valeurs négatives. »
Conseil: Donne des exemples de résultats attendus. Docker doit être installé et ouvert.

## studio-corriger | Corriger un code existant
reglages: studio-source studio-tests
questions: corriger mon code ; donner mes propres tests ; réparer un programme
mots: corriger bug code existant tests
voir: studio-projet labo-code
Le Studio peut partir de ton code au lieu d'en créer un nouveau.
Comment: Déplie « Corriger un code existant ou imposer mes propres tests ». | Colle ton fichier principal. | Colle tes tests si tu en as ; sinon, Atlas les écrit avant de corriger. | Décris le problème dans « Cahier des charges ».
Exemple: « La fonction total() oublie la dernière ligne du panier. »

## studio-options | Demander l'avis d'autres PC
reglages: studio-experts studio-remote-review
questions: revue distante du code ; consulter les pc de confiance
mots: experts réseau revue partage
voir: inscrire-machine experts-reseau
Le Studio peut consulter les PC que tu as inscrits.
Comment: « Consulter les PC de confiance » leur envoie le cahier des charges. | « Autoriser aussi la revue distante » leur envoie aussi le code et les journaux de tests.
Exemple: Laisse les deux cases décochées si tu n'as qu'un PC.

## studio-bibliotheques | Autoriser des bibliothèques externes
reglages: studio-libraries packages-python packages-javascript
questions: utiliser numpy dans le studio ; ajouter une bibliothèque ; installer un paquet
mots: bibliothèque paquet pip npm numpy pandas
voir: studio-projet docker
Cochée, cette option laisse le programme utiliser des bibliothèques de PyPI ou npm.
Pourquoi: Elles sont installées dans un espace isolé, sans toucher à ton PC.
Comment: Coche « Autoriser les bibliothèques externes ». | Pour une bibliothèque peu connue, écris son nom dans la liste approuvée, une par ligne. | Appuie sur « Enregistrer les approbations ».
Exemple: numpy, pandas, requests, lodash et express sont déjà permis.
Conseil: Vérifie l'orthographe exacte : un nom presque identique peut être un paquet piégé.

## studio-resultats | Retrouver un projet du Studio
reglages: studio-jobs studio-files
montre: #studio-jobs
questions: télécharger mon programme ; voir les fichiers du studio ; retrouver un projet réalisé
mots: résultat zip télécharger fichiers
voir: studio-projet telecharger
Tes projets et leurs résultats de tests restent dans « Projets réalisés ».
Comment: Choisis un projet dans la liste. | Choisis un fichier pour le lire. | Appuie sur « Télécharger le projet » pour tout récupérer, dans un dossier ou une seule archive.
Exemple: « Arrêter le projet » stoppe un travail en cours. Si les tests ont déjà été figés, « Reprendre dans une copie » relance le dernier code et les mêmes tests dans un nouveau projet ; l'original est intact et aucun avis distant n'est réautorisé. Sélectionne une IA locale. Le Studio sert à créer et éprouver un programme isolé ; « Confier un travail » agit sur un dossier réel avec les droits autorisés, et conserve sa propre reprise et son journal.

## docker | Docker, le bac à sable
ouvre: studio-open
montre: #studio-check
questions: à quoi sert docker ; docker absent ; docker n'est pas démarré ; installer docker
mots: docker bac à sable conteneur image isolé
voir: docker-desktop docker-pannes tout-installer studio-projet
Docker lance le code dans une boîte isolée, sans Internet ni accès à tes fichiers.
Pourquoi: Un programme mal écrit ne peut pas abîmer ton PC.
Comment: Installe-le avec « Tout installer » ou « Vérifier & réparer » : Atlas active WSL 2, installe Docker Desktop et le démarre. | Redémarre Windows si on te le demande : Atlas termine seul ensuite. | Accepte le contrat de Docker à son premier lancement. | Dans le Studio, appuie sur « Vérifier Docker & image ».
Exemple: Sans Docker, le chat marche normalement. Seuls le Studio, « Exécuter » et les exercices de code sont bloqués.

## projet-reglages | Créer et régler un projet
ouvre: project-new
fenetre: project-dialog
reglages: project-name project-description project-instructions project-model project-persona project-web project-agent chat-project
questions: créer un projet ; à quoi sert un projet ; mettre des instructions pour un projet ; ranger mes conversations
mots: projet instructions dossier ranger conversation
voir: projet-fichiers projet-memoire projet-exporter
Un projet regroupe des conversations qui partagent les mêmes consignes et les mêmes fichiers.
Comment: Appuie sur le dossier « + » à côté de « Projets ». | Donne un nom et une description. | Écris les « Instructions » : elles s'ajoutent à chaque conversation du projet. | Choisis un modèle, un mode, Internet ou un agent, ou laisse « Comme d'habitude ». | Appuie sur « Enregistrer ».
Exemple: Projet « Mon jeu vidéo », instructions « Réponds en C# pour Unity, avec du code complet ».
Conseil: Le menu « Projet », en haut du chat, déplace une conversation dans un projet.

## projet-fichiers | Ajouter des fichiers à un projet
ouvre: -
montre: #project-files
reglages: project-file-add project-search
questions: ajouter des fichiers à un projet ; chercher dans un projet
mots: connaissances fichiers projet recherche
voir: projet-reglages importer-documents
Atlas lit les fichiers du projet et donne au modèle les passages utiles à chaque question.
Comment: Ouvre le projet. | Dans « Connaissances du projet », appuie sur « Ajouter des fichiers ». | La barre de recherche fouille les conversations du projet.
Exemple: Ajoute le règlement d'un concours, puis demande « Quelle est la date limite ? ».

## projet-memoire | La mémoire d'un projet
ouvre: -
reglages: project-memory
questions: résumé du projet ; mémoire du projet
mots: résumé décisions mémoire projet
voir: projet-reglages
Atlas tient à jour un résumé des décisions prises dans le projet.
Comment: Lis le résumé dans « Mémoire du projet ». | Corrige-le si besoin, puis appuie sur « Enregistrer ». | « Mettre à jour avec Atlas » le réécrit tout de suite.
Exemple: « Moteur choisi : Unity. Style : pixel art. »

## projet-exporter | Exporter, importer ou archiver un projet
montre: #project-import-btn
reglages: project-import
questions: exporter un projet ; importer un projet ; partager un projet
mots: zip exporter importer archiver épingler
voir: sauvegarder projet-reglages
Un projet entier tient dans un fichier .zip, que tu peux garder ou ouvrir sur un autre PC.
Comment: Ouvre le projet et appuie sur « Exporter (.zip) ». | Sur l'autre PC, appuie sur « Importer un projet » à côté de « Projets ». | « Archiver » range le projet sans le supprimer.
Exemple: Exporte ton projet avant de le supprimer.
