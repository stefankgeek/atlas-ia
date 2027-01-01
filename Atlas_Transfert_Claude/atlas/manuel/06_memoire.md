# Mémoire
ouvre: memory-open
fenetre: memory-dialog

## facons-apprendre | Comment Atlas apprend vraiment
ouvre: -
montre: [data-group=apprentissage]
questions: comment atlas apprend ; est-ce que l'ia apprend toute seule ; différence entre mémoire et entraînement ; atlas devient plus intelligent
mots: apprendre apprentissage mémoire neurones entraînement évoluer compétence intelligent
voir: souvenirs index-memoire agent-chat entrainer-memoire labo-neuronal
Atlas progresse de quatre façons différentes. Seules les deux dernières changent des neurones.
Pourquoi: Se souvenir d'une information n'est pas la même chose que devenir plus intelligent. Une étiquette dans le menu dit de quoi il s'agit.
Comment: « Souvenirs » : Atlas relit tes notes, les pages lues et les leçons au moment de répondre. L'IA elle-même ne change pas. | « Skills et agents » : des méthodes écrites, ajoutées à la consigne. L'IA ne change pas non plus. | « Neurones » : un entraînement modifie vraiment les paramètres d'une petite IA et crée une variante. | « Nouvelle IA » : installer un modèle plus récent est souvent le progrès le plus net.
Exemple: Tu donnes ta date d'anniversaire : c'est un souvenir. Tu entraînes un modèle sur 200 exercices corrigés : ce sont ses neurones.
Conseil: Les réseaux qui grandissent (DNGE, ANRE) sont expérimentaux et ne remplacent pas l'IA du chat. L'entraînement demande une carte compatible. Le Laboratoire neuronal modifie aussi des neurones, sans entraînement, et mesure si la variante est meilleure.

## ajouter-note | Ajouter une connaissance
reglages: note-title note-text
saisie: note-title=Conventions de mes projets Python ; note-text=Noms de variables en français. Tests avec unittest.
questions: ajouter une note ; apprendre quelque chose à atlas ; enregistrer une information
mots: note connaissance mémoriser information
voir: importer-documents souvenirs memoire-chat
La mémoire locale contient tes notes et tes documents. Atlas y cherche les passages utiles à ta question.
Pourquoi: Tu n'as plus à répéter les mêmes informations dans chaque conversation.
Comment: Ouvre « Mémoire locale ». | Donne un titre clair et écris le contenu. | Appuie sur « Mémoriser ».
Exemple: Titre « Conventions de mes projets Python », contenu « Noms de variables en français, tests avec unittest ».
Conseil: Mets dans le titre les mots que tu utiliseras dans tes questions. N'y écris pas de mot de passe.

## mes-fiches | Écrire mes fiches de savoir-faire
ouvre: fiches-open
fenetre: fiches-dialog
reglages: fiche-sujet fiche-quand fiche-etapes fiche-eviter fiche-verifier
saisie: fiche-sujet=Nettoyer une buse d'imprimante 3D bouchée ; fiche-quand=Le fil ne sort plus ou sort mal ; fiche-eviter=Forcer à froid ; fiche-verifier=Le fil sort droit et régulier
questions: ajouter une fiche de savoir-faire ; écrire une fiche ; créer mes propres fiches ; apprendre une méthode à atlas ; expliquer ma méthode à atlas ; supprimer une fiche de savoir-faire ; modifier une fiche ; éteindre une fiche
mots: fiche savoir-faire méthode étapes écrire ajouter créer supprimer procédure
voir: fiches-ia ajouter-note memoire-chat creer-discussion
Une fiche explique comment faire une chose, étape par étape. Atlas la donne à ton IA quand ta question en parle, et la cite sous sa réponse.
Pourquoi: L'IA a des connaissances générales, mais elle ne connaît pas ta façon de faire. Tes fiches comblent ce manque.
Comment: Ouvre « Apprentissage », puis « Mes fiches ». | Donne le sujet, dis quand s'en servir et écris une étape par ligne. « À éviter » et « Comment vérifier » sont facultatifs. | Appuie sur « Enregistrer la fiche » : Atlas s'en sert dès ta prochaine question. | Plus bas, chaque fiche a ses boutons « Modifier », « Éteindre » et « Supprimer ».
Exemple: Après cette fiche, demande « ma buse est bouchée, que faire ? » avec la case « Mémoire » cochée.
Conseil: Mets dans le sujet les mots de tes futures questions. Une fiche par sujet marche mieux qu'une très longue. Si une fiche semblable existe, Atlas te prévient avant d'enregistrer. « Supprimer » efface pour de bon ; « Éteindre » garde la fiche sans s'en servir. Une fiche reste sur ce PC : le partage entre tes PC ne l'envoie pas. N'y écris pas de mot de passe.

## fiches-ia | Faire écrire une fiche par une IA, ou en importer
ouvre: fiches-open
fenetre: fiches-dialog
montre: .fiche-ways
reglages: fiche-raw fiche-topic fiche-paste fiche-files fiche-checked fiches-find
questions: faire écrire une fiche par l'ia ; prompt pour faire une fiche ; demander une fiche à chatgpt ; importer des fiches de savoir-faire ; importer plusieurs fiches ; fiche à vérifier
mots: fiche prompt copier coller importer ia chatgpt claude vérifier doublon savoir-faire
voir: mes-fiches importer-documents apprendre-site
Tu n'as pas à remplir les cases toi-même : ton IA peut le faire, ou une autre IA avec le prompt prêt à copier.
Comment: « Écrire avec mon IA » : explique avec tes mots, appuie sur « Préparer la fiche », relis, puis enregistre. | « Autre IA ou fichiers » : écris ton sujet, appuie sur « Copier le prompt » et donne-le à l'autre IA. Colle sa réponse, puis « Ranger dans les cases ». | « Importer des fichiers » : texte, Markdown, Word, PDF ou JSON. Un fichier peut contenir plusieurs fiches, chacune avec sa ligne « Sujet : » et ses « Étapes : ». | Relis chaque fiche reçue, puis appuie sur « C'est vérifié ».
Exemple: Écris « quand la buse est bouchée, je la chauffe, je retire le fil et je passe l'aiguille » : ton IA en fait trois étapes.
Conseil: Une IA peut se tromper ou inventer. Une fiche venue d'ailleurs reste « à vérifier » : Atlas s'en sert, mais le signale à ton IA et ne s'entraîne pas dessus. Une fiche semblable à une autre n'est pas ajoutée : « Comparer et choisir » te laisse décider. N'écris rien de privé dans une IA en ligne.

## importer-documents | Importer des documents
reglages: import-files import-folder
montre: .import-choices
questions: importer un pdf dans la mémoire ; importer un dossier entier ; ajouter tous les fichiers d'un dossier à la mémoire ; apprendre un document ; ajouter un livre ; importer un word dans la mémoire
mots: importer document dossier sous-dossier répertoire pdf texte word excel epub
voir: ajouter-note relire-memoire joindre-dossier joindre-fichier formats-fichiers taille-fichiers tout-reprendre projet-fichiers
Atlas découpe tes documents et les garde en mémoire pour toutes tes conversations.
Comment: Ouvre « Mémoire locale ». | « Choisir des fichiers » : PDF, Word, Excel, PowerPoint, LibreOffice, EPUB, e-mail, texte, code, archive ou tout autre format. | « Choisir un dossier » : Atlas lit tous ses fichiers, sous-dossiers compris. Si une fenêtre demande de confirmer l'envoi des fichiers, accepte : ils restent sur ton PC. | Garde Atlas ouvert jusqu'à la fin. « Arrêter » garde ce qui est déjà ajouté. | Ouvre « Voir les fichiers non lus » pour savoir ce qui manque, et pourquoi.
Exemple: Choisis le dossier « Notices » de ta maison, puis demande « Comment réinitialiser la chaudière ? ».
Conseil: Écris le nom du dossier dans ta question : Atlas y cherche en premier et s'en souvient dans la suite de la discussion. Il faut au moins cinq fichiers dans ce dossier. Tu peux choisir de nouveau le même dossier plus tard : Atlas ajoute seulement les fichiers nouveaux ou modifiés. L'ancienne version d'un fichier modifié reste, à toi de la supprimer. Le texte est gardé en entier. La taille acceptée se règle dans « Configuration », « Taille des fichiers ». Dans un dossier, les vidéos, la musique et les programmes sont laissés de côté. Windows lit le texte d'un PDF scanné ou d'une photo, avec parfois des erreurs. Pour une seule discussion, utilise plutôt le trombone ou « Joindre un dossier ».

## filtrer-notes | Retrouver, modifier ou supprimer une note
reglages: note-filter
questions: supprimer une note ; modifier une note ; atlas a retenu quelque chose de faux
mots: filtrer modifier supprimer corriger note
voir: ajouter-note relire-memoire souvenirs
La liste « Connaissances enregistrées » montre tout ce que contient la mémoire locale.
Comment: Écris un mot dans « Filtrer les titres ». | Utilise les boutons de la note pour la modifier ou la supprimer.
Exemple: Filtre « web » pour revoir les pages collectées.

## index-memoire | Trouver les fiches par leur contenu
montre: #sense
reglages: sense-query lexicon-word lexicon-other
saisie: sense-query=comment faire payer le joueur ; lexicon-word=FiveM ; lexicon-other=fxmanifest
questions: à quoi sert créer l'index ; créer l'index comment faire ; faut-il faire une recherche pour créer l'index ; atlas ne trouve pas la bonne fiche ; indexer la mémoire ; chercher par le sens ; créer un lexique ; relier deux mots ; atlas prend un document sans rapport ; tester la recherche dans la mémoire ; effacer l'index
mots: index indexer indexation lexique sens recherche contenu fiche mémoire vecteur embeddinggemma relier synonyme
voir: tout-reprendre memoire-chat relire-memoire importer-documents facons-apprendre
Atlas lit le contenu de chaque texte et le retrouve par les mots et par le sens. Le nom d'un fichier importé ne compte pas.
Pourquoi: Avec les mots seuls, une question en français trouve mal du code ou une page en anglais.
Comment: Ouvre « Mémoire locale », partie « Index du contenu ». | Appuie une seule fois sur « Créer l'index » : tu n'as aucune recherche à faire. Atlas demande ton accord avant de télécharger le petit modèle (622 Mo). Si tu refuses, il peut faire l'index avec les mots seulement. | « Pause » et « Reprendre » quand tu veux. La barre avance ici, en haut du chat et dans la fenêtre noire. | Ensuite, une fiche créée ou modifiée est indexée toute seule en quelques secondes. | « Vérifier avec une recherche » est facultatif : il montre les passages qu'Atlas donnerait à l'IA, sans lui poser la question. | Dans « Lexique », écris un mot : appuie sur un mot lié pour le séparer, ou relie-en un autre.
Exemple: Essaie « comment faire payer le joueur » : Atlas peut trouver un code qui contient « removeMoney ».
Conseil: Les fiches d'Atlas et les pages apprises passent d'abord, tes documents en dernier. Des dizaines de milliers de documents demandent plusieurs nuits, et tu peux déjà t'en servir avant la fin. Pendant un gros index, la relecture, l'apprentissage web et l'intelligence évolutive attendent leur tour, le chat non ; « Pause » les laisse repartir. Une fiche créée pendant la pause ou « Tout arrêter » est indexée à la reprise. Chaque texte est indexé du début à la fin. Un index fait avant la version 0.88 se complète avec « Seulement ce qui était coupé ». Un texte trop éloigné de la question n'est plus joint. Deux textes identiques ne sont calculés qu'une fois. L'index et le lexique vont dans la sauvegarde portable. « Effacer l'index » ne supprime aucun texte. En « Indépendance stricte », seuls les mots servent.

## tout-reprendre | Tout reprendre en entier, en un clic
montre: #again-box
questions: refaire tout l'apprentissage ; recommencer l'apprentissage web ; relire tous les sites déjà appris ; réindexer toutes mes fiches ; relire mes documents en entier ; les documents ont été coupés ; refaire toutes les fiches ; compléter l'index ; combien de temps pour tout reprendre ; supprimer les doublons de la mémoire
mots: reprendre recommencer réindexer refaire relire entier complet coupé index fiches documents sites web pages doublons
voir: index-memoire apprendre-pc apprendre-site-suivi veille-suivi taille-fichiers lire-en-entier relire-memoire
Un seul bouton refait ce qu'Atlas a appris : documents, fiches, sites, apprentissage web et index. Il trie ensuite les doublons.
Pourquoi: Avant la version 0.88, Atlas coupait les longs textes et les longues pages web.
Comment: Ouvre « Mémoire locale », partie « Index du contenu ». | Appuie sur « Tout reprendre en entier », ou sur « Seulement ce qui était coupé », bien plus rapide. | Atlas montre combien il y a à refaire et le temps estimé. Décoche ce que tu ne veux pas. | « Démarrer » lance les étapes dans l'ordre. Chaque texte relu et chaque nouvelle fiche partent à l'index aussitôt. | « Pause » et « Reprendre » quand tu veux. « Arrêter » garde l'ancienne version de ce qui reste. | À la fin, « Ce qui n'a pas pu être relu » donne la liste, avec la raison. « Annuler le tri » remet les doublons en service.
Exemple: Commence par « Seulement ce qui était coupé », avec la seule case « Sites appris ». Si les fiches te vont, lance tout.
Conseil: Tout reprendre peut durer des jours : le chat passe avant, et Atlas continue après une fermeture. Retire d'abord les sites qui ne te servent plus. Rien n'est vidé : chaque texte sert jusqu'à son remplacement, et ce que tu as corrigé reste. Les sites sont relus aux heures choisies dans « Apprendre un site ». Un site muet est réessayé trois fois. Une page disparue d'Internet garde son ancien texte. Pour les doublons, le texte le plus complet reste, l'autre est mis de côté sans être supprimé ; tes notes ne sont jamais triées. Un document importé à la main, et coupé à l'époque, est à importer de nouveau.

## relire-memoire | Faire relire les fiches de savoir et les documents
montre: #reread
reglages: reread-query reread-kind reread-avis reread-state-filter
questions: rien ne se passe quand je clique sur faire relire ; où voir l'avancement de la relecture ; faire relire toute la mémoire ; faire relire les fiches écrites par atlas ; trier mes documents importés ; trouver les documents en double ; éteindre les pages inutiles ; atlas utilise un mauvais document ; vérifier les pages lues sur internet
mots: relire relecture trier tri masse avis bon douteux hors sujet double doublon éteindre rallumer fiche savoir document page
voir: filtrer-notes relire-fiches creations importer-documents
Ton IA locale lit les textes de la mémoire et donne un avis : bon, douteux ou hors sujet. Atlas trouve lui-même les textes en double.
Pourquoi: Une grande mémoire contient des menus de site, des copies et des textes confus. Ils prennent la place des bons passages dans les réponses.
Comment: Ouvre « Mémoire locale », partie « Trier et faire relire ». | « Quoi » choisit les fiches écrites par Atlas, les pages lues, tes documents ou tes notes. « Rechercher » garde un seul site ou un seul dossier. | Appuie sur « Faire relire ». Si « Tout arrêter » est actif, Atlas te propose de reprendre. | Suis l'état et la barre, ici, en haut du chat ou dans la fenêtre noire. « × » masque le suivi du chat, le travail continue. L'avis s'écrit sous chaque texte. | « Pause » et « Reprendre » quand tu veux. « Arrêter » vide la file et garde les avis. | Avec « Avis de la relecture », affiche un seul avis. « Lire » ouvre le texte. | « Éteindre » agit sur toute la liste, pages suivantes comprises. « Rallumer » la remet, et « Annuler » défait ton dernier geste groupé.
Exemple: Choisis « Pages lues sur Internet » et l'avis « Hors sujet », vérifie quelques lignes, puis « Éteindre ».
Conseil: Commence par « Fiches écrites par Atlas » dans « Quoi ». Le premier avis est le plus long, car l'IA se charge. La relecture et l'index ne tournent jamais ensemble : la relecture attend, et l'écran le dit. « Lire » marche toujours. Si la mémoire ou le disque est presque plein, un avertissement s'affiche, sans rien bloquer. Des dizaines de milliers de documents demandent plusieurs jours : le chat passe avant, et la relecture reprend quand tu relances Atlas. En « Indépendance stricte », elle attend que tu changes de mode. L'IA ne connaît pas la vérité : « Bon » veut dire clair et cohérent, pas vérifié. Au-delà de 6 000 caractères, elle lit le début et la fin, et Atlas l'écrit. Éteindre ne supprime rien : le texte ne sert plus aux réponses. Une copie ne s'éteint en groupe que si son original est allumé. Un texte modifié est à relire de nouveau. Skills, agents et mémoire partagent la même file.

## souvenirs | La mémoire personnelle
ouvre: personal-open
fenetre: personal-dialog
reglages: personal-enabled personal-auto
questions: que sait atlas sur moi ; atlas retient mes préférences ; empêcher atlas d'apprendre sur moi ; atlas ne retient aucun souvenir ; effacer mes souvenirs
mots: souvenir préférence retenir oublier vie privée
voir: ajouter-souvenir retenir-image ajouter-note style-personnalise
Atlas retient de courtes phrases sur toi, d'une conversation à l'autre. Elles restent sur ton PC.
Comment: « Utiliser ma mémoire personnelle » : Atlas s'en sert pour répondre. | « Apprendre automatiquement » : il en ajoute seul de temps en temps, juste après une réponse, quand le moteur est libre. L'activité affiche alors « Souvenir retenu ». Ses réponses sur une image sont laissées de côté. | « Tout effacer » supprime tous les souvenirs.
Exemple: Décoche « Apprendre automatiquement » si tu veux ajouter les souvenirs toi-même.
Conseil: Après « Tout arrêter », Atlas n'apprend plus rien seul : appuie sur « Reprendre ». Les conversations exclues ne servent pas aux souvenirs. Atlas refuse de garder un mot de passe, une clé, un numéro de carte ou un IBAN.

## ajouter-souvenir | Ajouter un souvenir
ouvre: personal-open
reglages: personal-new
saisie: personal-new=Je travaille sous Windows et je débute en Python
questions: retiens que ; dire quelque chose à atlas sur moi ; ajouter un souvenir
mots: retiens souvenir retenir
voir: souvenirs
Un souvenir est une phrase courte qu'Atlas utilisera dans toutes tes conversations.
Comment: Ouvre « Mémoire personnelle », écris la phrase et appuie sur « Ajouter ». | Ou écris dans le chat une phrase qui commence par « Retiens que ».
Exemple: « Retiens que je travaille sous Windows et que je débute en Python. »

## style-personnalise | Écrire mon propre style
ouvre: personal-open
reglages: personal-custom
saisie: personal-custom=Tutoie-moi, sois direct, termine par les étapes concrètes à faire.
questions: créer mon style ; style personnalisé
mots: style personnalisé tutoiement
voir: style-reponse caractere
Ce texte est utilisé quand le style « Personnalisé » est choisi dans le chat.
Comment: Ouvre « Mémoire personnelle », partie « Style personnalisé ». | Écris comment Atlas doit te répondre. | Appuie sur « Enregistrer le style ». | Dans le chat, choisis « Personnalisé » dans « Style ».
Exemple: « Tutoie-moi, sois direct, termine par les étapes concrètes à faire. »
