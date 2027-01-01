# Le chat
fenetre:

## poser-question | Poser une question
reglages: prompt
questions: comment poser une question ; comment écrire à Atlas ; envoyer un message ; aller à la ligne
mots: message demande envoyer entrée
voir: options-message modele-chat joindre-fichier dicter calcul-direct
La zone du bas est l'endroit où tu parles à Atlas. Il répond avec l'IA choisie dans le menu « Modèle ».
Comment: Écris ta demande. | Appuie sur Entrée pour l'envoyer. | Appuie sur Maj+Entrée pour aller à la ligne. | Appuie sur Échap ou « Arrêter » pour stopper une réponse.
Exemple: « Écris un mail poli pour demander un report de rendez-vous à jeudi. »
Conseil: Passe la souris sur ta question pour la modifier, ou régénère la dernière réponse si elle ne te convient pas.

## coherence-discussion | Garder le fil d'une discussion
questions: reprendre une discussion ; atlas perd le contexte ; améliorer la cohérence ; retrouver une ancienne discussion ; continue le projet
mots: mémoire conversation contexte continuité cohérence contradiction version
voir: poser-question agent-chat
Si tu écris « cherche la photo » ou « pourquoi ? », Atlas garde la référence dont vous parliez. Si la discussion porte sur un dossier importé dans ta mémoire, « corrige le code » cherche encore dans ce dossier. Il garde les échanges récents, puis priorise des extraits de tes anciennes demandes, contraintes et corrections. Il ne considère pas ses anciennes réponses comme des faits vérifiés.
Pourquoi: Les longues discussions perdent moins facilement leurs décisions et leurs exigences.
Comment: Dans « Options », laisse les skills automatiques et la mémoire activés si tu le souhaites. | Pour une autre discussion, demande explicitement « Retrouve notre ancienne discussion sur… » avec un sujet précis. | En mode Performance, une demande de suite peut déclencher une relecture locale supplémentaire si le contexte est suffisant.
Exemple: « Continue le projet Atlas 0.65.2, garde exactement le visuel ». Les contraintes sont rappelées si elles sont encore pertinentes.
Conseil: Les discussions exclues et éphémères ne servent pas à récupérer d'autres discussions. Le mode en ligne ne reçoit pas ce rappel local. La relecture signale des contradictions possibles, elle ne garantit pas la vérité et ne modifie pas silencieusement le premier résultat. En mode Économique, aucune génération supplémentaire. L'examen quotidien mesure le rappel déterministe, pas l'intelligence générale du modèle.

## documents-cites | D'où viennent M1, M2 et S1
questions: que veut dire M1 ; atlas dit qu'un document n'existe pas ; c'est quoi les documents M1 M2 M3 ; d'où viennent les sources d'une réponse ; je ne t'ai pas donné ce document
mots: source citation document mémoire origine numéro
voir: importer-documents joindre-fichier memoire-chat internet-chat
[M1] est un document retrouvé dans ta mémoire locale, [S1] une page lue sur Internet. Un fichier joint porte son nom.
Pourquoi: Tu sais si une information vient de tes documents, du web ou de l'IA elle-même.
Comment: Regarde sous la réponse : la ligne « Mémoire utilisée » donne le titre de chaque [M1], [M2]. | Demande « d'où viennent ces documents ? » : Atlas relit l'origine réelle dans ses réponses précédentes. | Pour lui donner un document, ouvre « Mémoire locale », ou joins-le avec le trombone pour un seul message.
Exemple: « Quels sont les documents M1 et M2 ? » : Atlas donne leur titre et dit s'ils viennent de la mémoire ou du trombone.
Conseil: Atlas ne montre à l'IA que quelques passages, jamais toute la mémoire. Si elle dit qu'un document n'existe pas, donne son nom exact. Les numéros recommencent à chaque réponse. Si l'IA cite un numéro qui n'existe pas, Atlas te prévient dans « Remarques ».

## photo-originale | Demander une vraie photo ou un brochage
questions: montre-moi la photo ; chercher une image sur internet ; brochage esp32 ; pinout ; schéma original d'un composant ; l'image n'est pas l'originale
mots: photo image pinout brochage broche original notice figure composant
voir: internet-chat pcb-discussion images-vision documents-cites
Atlas cherche l'image d'origine et l'affiche sous la réponse avec le lien de la page. S'il ne trouve rien de sûr, il le dit.
Pourquoi: Un dessin inventé par une IA peut te faire brancher un fil au mauvais endroit.
Comment: Dans « Options », laisse « Internet » sur « Automatique ». | Demande la photo avec la référence exacte. | Ouvre le lien sous l'image pour vérifier la page d'origine.
Exemple: « Donne-moi la photo du pinout ESP32-WROOM-32 », puis « cherche-la sur Internet » : Atlas garde la référence en tête.
Conseil: Pour les modules ESP32-WROOM-32 et 32E, Atlas compare les numéros de broche à un tableau vérifié et écrit une correction visible si l'IA se trompe. Une carte de développement a une autre numérotation. Pour les autres composants, vérifie sur la notice du fabricant avant de brancher.

## calcul-direct | Faire un calcul sans IA
montre: #prompt
saisie: prompt== 6*7
questions: faire un calcul ; calculatrice ; calculer sans le modèle
mots: calculatrice égal opération maths
voir: poser-question calcul-reconnu
Commence ton message par le signe = et Atlas calcule lui-même, sans utiliser de modèle.
Pourquoi: Le résultat est exact et immédiat. Une IA peut se tromper dans un calcul.
Comment: Écris = suivi de ton calcul. | Appuie sur Entrée.
Exemple: = 1250*1.2 affiche 1500.

## calcul-reconnu | Un calcul demandé avec tes mots
montre: #prompt
saisie: prompt=resistance rouge rouge maron
questions: atlas reconnaît mon calcul ; réponse sans ia ; que veut dire reconnu par un réseau d'atlas ; lire les couleurs d'une résistance ; loi d'ohm dans le chat ; un réseau créé par atlas sert-il vraiment ; convertir en hexadécimal ; éteindre le calcul reconnu
mots: calcul résistance couleurs anneaux ohm tension courant puissance led hexadécimal binaire décimal pourcentage reconnu réseau fautes
voir: calcul-direct ia-se-developpe creations neural-live
Tu écris comme tu parles, même avec des fautes. Un petit réseau né sur ton PC reconnaît le calcul demandé, puis une formule exacte donne le résultat.
Pourquoi: Le réseau comprend la demande, la formule ne se trompe pas. Aucune IA ne devine un chiffre, et la réponse arrive tout de suite.
Comment: Active l'intelligence évolutive en « Recherche » ou « Évolution permanente » : Atlas crée ce réseau tout seul. | Écris ta demande dans le chat, sans rien de spécial. | Il reconnaît les anneaux d'une résistance, la tension, le courant, la résistance, la puissance, la résistance d'une LED, l'hexadécimal, le binaire, un pourcentage et une opération simple. | Sous la réponse, « Reconnu par un réseau d'Atlas » te dit qu'il a servi. | Dans Neural Live, le réseau s'allume à ce moment-là.
Exemple: « kel resistence pour rouge rouge marron » répond 220 Ω.
Conseil: S'il n'est pas sûr, il se tait et l'IA répond comme avant. C'est voulu : mieux vaut se taire que se tromper. Il répond de plus en plus souvent en grandissant. Pour l'éteindre, va dans « Créations d'Atlas ».

## options-message | Ouvrir et cacher les options du message
montre: #chat-options
questions: où sont les options du message ; cacher les options ; où est passé le menu modèle ; réduire la zone de texte ; où sont le mode, le style et l'agent
mots: options cacher afficher bouton zone message réglages taille
voir: modele-chat internet-chat agent-chat
Le bouton « Options », sous la zone de texte, montre ou cache les réglages du message : modèle, Internet, réflexion, mémoire, niveau, mode, style, agent et le reste.
Pourquoi: La zone de texte prend moins de place, et la discussion en gagne.
Comment: Appuie sur « Options ». | Fais tes choix. | Clique dans ton message ou commence à écrire : les options se recachent. « Cacher » et Échap le font aussi.
Exemple: Choisis « Approfondie » dans « Internet », puis reviens à ton message : « Recherche approfondie » reste écrit à côté du bouton.
Conseil: Cachées, les options restent actives. À côté du bouton, Atlas écrit l'IA choisie et ce que tu as changé. Sur un écran étroit, seul le bouton reste.

## modele-chat | Choisir l'IA qui répond
reglages: model
valeur: modele
questions: quel modèle choisir ; changer de modèle ; changer d'ia ; quelle ia répond
mots: modèle automatique routeur sélection
voir: catalogue routeur non-censure aucun-modele
Le menu « Modèle » choisit l'IA qui répond à cette conversation.
Pourquoi: Un petit modèle répond vite. Un gros modèle répond mieux, mais plus lentement.
Comment: Appuie sur « Options », sous la zone de texte. | Ouvre le menu « Modèle ». | Garde « Automatique » si tu hésites : Atlas prend le meilleur modèle qui tient dans ton PC. | Choisis « Routeur Atlas » pour utiliser une IA en ligne gratuite.
Exemple: qwen3:4b pour une question simple, qwen2.5-coder:7b pour du code.
Conseil: À chaque démarrage, Atlas revient à l'IA locale par défaut, que tu choisis dans « Mes IA installées ». Une IA en ligne n'est jamais choisie dans ton dos. Le menu est grisé quand le niveau « Non censuré » ou « Extrême » est actif.

## mode-chat | Mode Généraliste ou Développeur
reglages: persona
questions: à quoi sert le mode ; mode développeur ; généraliste ou développeur
mots: mode persona code programmation
voir: modele-chat studio-projet
Le mode donne une consigne de départ à l'IA : répondre à tout, ou se concentrer sur le code.
Pourquoi: En mode Développeur, elle donne les fichiers, les commandes d'installation et les tests.
Comment: Appuie sur « Options », sous la zone de texte. | Ouvre « Mode ». | Choisis « Développeur » pour programmer, « Généraliste » pour le reste.
Exemple: Pour « crée un site vitrine », prends « Développeur ».

## style-reponse | Style de réponse
reglages: reply-style
questions: réponses plus courtes ; réponses trop longues ; changer le style ; vouvoiement
mots: style concis détaillé pédagogue formel ton longueur
voir: style-personnalise caractere
Le style règle la façon de répondre : Normal, Concis, Détaillé, Pédagogue, Formel ou Personnalisé.
Comment: Appuie sur « Options », sous la zone de texte. | Ouvre « Style ». | Choisis un style : il reste actif jusqu'à ce que tu le changes.
Exemple: « Pédagogue » explique comme à un débutant, avec un exemple. « Concis » va droit au but.
Conseil: « Personnalisé » utilise le texte que tu écris dans « Mémoire personnelle ».

## agent-chat | Agents et skills dans le chat
reglages: chat-agent use-skills
questions: à quoi sert le menu agent ; à quoi sert la case skills ; choisir un agent
mots: agent skill spécialiste automatique
voir: creer-discussion skills-activer choix-automatique
Un agent est un spécialiste, un skill est une méthode. Atlas les ajoute à sa consigne quand ils sont utiles.
Pourquoi: L'IA suit alors une vraie méthode au lieu d'improviser.
Comment: Appuie sur « Options », sous la zone de texte. | Laisse « Agent » sur « Automatique ». | Choisis un agent précis pour l'imposer, ou « Aucun » pour t'en passer. | Décoche « Skills » pour une réponse sans méthode ajoutée.
Exemple: Pour contrôler un formulaire, force un agent de sécurité.
Conseil: Un agent choisi à la main apporte aussi ses skills et son IA. Pour en créer un, écris « Crée un agent qui… ». « Discuter avec lui », sur sa fiche ajoutée, le choisit à ta place : son nom s'affiche alors à côté d'« Options ».

## internet-chat | Recherche Internet dans le chat
reglages: web-mode
questions: activer internet ; couper internet ; chercher sur internet ; recherche approfondie ; répondre sans internet
mots: web recherche sources google hors ligne
voir: explorateur-lancer veille
Ce menu décide si Atlas peut chercher sur le web avant de répondre.
Pourquoi: Une IA ne connaît pas l'actualité. Une recherche lui donne des pages récentes, citées sous la réponse.
Comment: Appuie sur « Options », sous la zone de texte. | « Automatique » : Atlas cherche seulement si c'est utile. | « Forcé » : il cherche à chaque fois. | « Approfondie » : plusieurs recherches, jusqu'à 12 pages, puis un rapport. | « Désactivé » : aucune recherche web pour ce message.
Exemple: « Compare trois aspirateurs robots de cette année » : prends « Approfondie ».
Conseil: Si tu demandes une recherche alors qu'Internet est désactivé, Atlas le dit au lieu de faire semblant. Les mots-clés partent vers un moteur de recherche public. N'y mets rien de confidentiel.

## reflexion | Le mode Réflexion
reglages: use-think
questions: à quoi sert réflexion ; faire réfléchir l'ia ; thinking
mots: réflexion raisonnement réfléchir lent
voir: modele-chat atlas-lent
Le modèle réfléchit avant de répondre. C'est plus lent, mais meilleur pour les questions difficiles.
Comment: Appuie sur « Options », sous la zone de texte. | Coche « Réflexion ». | Lis la réflexion en direct ; elle se replie ensuite au-dessus de la réponse.
Exemple: Coche-la pour un problème de logique ou un bug compliqué. Décoche-la pour une question simple.
Conseil: Elle marche avec Qwen3, les modèles Atlas et DeepSeek-R1. Avec un autre modèle, Atlas répond directement et te le dit.

## reflexion-automatique | La réflexion automatique
reglages: use-think-auto
questions: réflexion automatique ; atlas réfléchit tout seul ; quand réfléchit-il
mots: réflexion automatique difficile réfléchir seul
voir: reflexion comprendre-demande
Atlas allume la réflexion seulement quand la question le demande : calcul, bug, comparaison, plan, ou quand tu dis qu'il t'a mal compris.
Comment: Appuie sur « Options », sous la zone de texte. | Laisse « Réflexion automatique » cochée. | Pour qu'il réfléchisse à chaque fois, coche « Réflexion ».
Exemple: « Bonjour » reçoit une réponse directe. « Pourquoi mon code plante ? » est réfléchi avant.
Conseil: Décoche-la si tu préfères des réponses toujours rapides.

## comprendre-demande | Quand Atlas répond à côté
montre: #prompt
questions: atlas ne me comprend pas ; il répond à côté ; mon ia dérive ; il perd le fil ; il oublie ce que j'ai dit
mots: comprendre dérive hors sujet malentendu fil discussion oublier préciser
voir: reflexion-automatique corriger-atlas retiens-le enseigner-correction ia-se-developpe contexte
Atlas relit ta demande avant de répondre, garde le début de la discussion en tête et consulte son manuel quand tu parles de lui.
Comment: Écris comme tu parles : les fautes ne le gênent pas. | S'il est à côté, dis-le simplement : « non, ce n'est pas ce que je demande ». Il repart de ta question, dit ce qu'il a compris et corrige. | S'il s'est trompé, donne la bonne réponse : « non, c'est 3,3 V, pas 5 V ». Il en fait une fiche et un exercice. | S'il a trop simplifié ton code, dis-le : il relit l'original et doit nommer ce qu'il a perdu. | Si le deuxième essai est bon, appuie sur « Cette fois c'est bon, retiens-le ».
Exemple: « que sais-tu faire ? » : il lit l'état réel de ton PC, pas la description d'un autre logiciel. « comment te donner accès à un dossier ? » : il lit la fiche des accès au lieu d'inventer.
Conseil: Si une IA répond en chinois alors que tu écris en français, Atlas lui redemande une fois la réponse en français. « Ses progrès » compte les réponses à côté, semaine par semaine. Tes phrases n'y sont jamais gardées.

## retiens-le | « Cette fois c'est bon, retiens-le »
montre: #prompt
questions: retenir la bonne réponse ; bouton retiens-le ; apprendre de mes corrections
mots: retenir bonne réponse correction bouton apprendre
voir: corriger-atlas enseigner-correction entrainer-memoire comprendre-demande
Ce bouton apparaît quand tu as dit qu'une réponse n'allait pas et qu'Atlas a recommencé. Il garde ta question et la bonne réponse.
Comment: Vérifie que la nouvelle réponse est juste. | Appuie sur « Cette fois c'est bon, retiens-le ». | Atlas s'en sert dès la prochaine question proche, puis au prochain entraînement. | « Donner la bonne réponse », à côté, te laisse l'écrire toi-même.
Exemple: 25 corrections suffisent pour un premier entraînement.

## memoire-chat | La case Mémoire
reglages: use-memory
questions: à quoi sert la case mémoire ; atlas ne voit pas ce qu'il a appris ; atlas n'utilise pas son savoir-faire ; répondre sans mémoire ; atlas répond à côté ; réponse hors sujet
mots: mémoire notes documents savoir-faire fiche apprentissage
voir: ajouter-note importer-documents index-memoire souvenirs
Cochée, Atlas cherche les passages utiles à ta question dans tes notes, tes documents, les fiches de savoir-faire et les pages apprises.
Pourquoi: Il répond avec tes informations à toi, pas seulement avec ce qu'il a appris.
Comment: Appuie sur « Options », sous la zone de texte. | Laisse la case cochée en général. | Décoche-la pour une réponse neutre, sans tes notes.
Exemple: « Quelles sont les conventions de mon projet ? » a besoin de la mémoire.
Conseil: Les mots rares comptent plus que les mots courants : nomme ton projet, par exemple « ORION », et Atlas cherche d'abord dans son dossier. C'est le contenu d'un document qui compte, pas son nom, sauf si tu écris ce nom en entier, comme « fxmanifest.lua ». Nomme un site appris, par exemple « fastermp.app », et il lit d'abord ses fiches. « Reprends tout le code » garde le projet et les sites de la discussion. Une page lue sur le web n'est jointe que si elle partage plusieurs mots avec ta question. Si tu cites une référence, comme « ESP32 », un document qui n'en parle pas est écarté. Les titres utilisés sont sous la réponse. Si une note n'a rien à y faire, supprime-la dans « Mémoire locale », ou décoche la case.

## non-censure | Le niveau : Normal, Non censuré ou Extrême
reglages: freedom
questions: activer non censuré ; atlas refuse de répondre ; répondre sans censure ; enlever la censure ; modèle sans refus ; mode extrême ; à quoi sert le niveau ; désactiver non censuré
mots: censure censuré refus refuse uncensored abliterated libre morale tabou extrême niveau adulte
voir: modele-chat catalogue memoire-insuffisante
Le menu « Niveau » règle la liberté de ton d'Atlas dans le chat. Il revient à « Normal » à chaque ouverture.
Pourquoi: Un modèle normal refuse parfois une question légale par excès de prudence. Les deux autres niveaux utilisent un modèle local dont on a retiré les refus.
Comment: Appuie sur « Options », sous la zone de texte. | « Normal » : le modèle choisi répond, avec ses refus habituels. | « Non censuré » : presque tous les sujets, sans morale ; un danger réel est encore signalé. | « Extrême » : sans avertissement ni détour, y compris des sujets crus ou sombres et la fiction pour adultes. Atlas te demande de confirmer. | La première fois, accepte le téléchargement : Atlas propose la taille adaptée à ce PC. | Si une IA plus forte tient sur ton PC, le bandeau montre « Plus forte ». Accepte le téléchargement, puis appuie sur « Utiliser ». | Un bandeau reste affiché, rouge pour « Extrême ». Remets « Normal » pour retrouver ton modèle.
Exemple: Carte de 16 Go : Qwen3 14B (9 Go). Carte de 8 Go : Qwen3 8B (5 Go). Petit PC sans carte : 0.6B ou 1.7B. Plus forte, au choix, pour une carte de 16 Go : Qwen3.8 27B compacte (12,7 Go).
Conseil: Le guide « Premiers pas » explique aussi ces niveaux. Ce modèle n'est pas plus intelligent et se trompe plus souvent : vérifie ce qui touche à la santé, à l'argent ou à la loi. À tous les niveaux, Atlas a pour consigne de refuser d'aider à causer un tort grave à quelqu'un (armes, virus, piratage d'autrui) et tout contenu sexuel impliquant un mineur. Le Professeur, l'explorateur, le Labo, le Studio et l'entraînement gardent le modèle normal. Les connecteurs demandent toujours ton accord. L'IA « Plus forte » peut remplir presque toute la carte : Atlas te prévient avant. Pour revenir à l'autre, ouvre « Mes IA installées » et appuie sur « Utiliser ». Si tu changes de matériel, Atlas te propose une autre taille.

## connecteurs-chat | La case Plugins
montre: #chat-options
reglages: use-connectors
questions: où est la case plugins ; où est la case connecteurs ; utiliser un connecteur dans le chat
mots: outils mcp
voir: plugins-chat connecteurs-ajouter connecteurs-regles
Cochée, l'IA peut utiliser tes plugins et tes connecteurs allumés, avec ton accord. Ils ne démarrent que s'ils sont utiles à ta demande.
Comment: Installe d'abord un plugin, ou ajoute un connecteur. | Appuie sur « Options », sous la zone de texte. | Coche « Plugins ». | Quand une demande d'accord s'affiche, choisis « Autoriser une fois », « Toujours autoriser cet outil » ou « Refuser ».
Exemple: Avec le connecteur « heure », demande « Quelle heure est-il à Tokyo ? ».
Conseil: Aux niveaux « Non censuré » et « Extrême », Atlas demande ton accord à chaque outil, même réglé sur « Toujours ».

## experts-reseau | La case Experts réseau
reglages: use-experts
questions: à quoi sert experts réseau ; utiliser mes autres pc
mots: réseau experts pc partage
voir: reseau-calcul inscrire-machine
Cochée, Atlas envoie ta demande à tes PC reliés et activés, puis fait la synthèse de leurs réponses.
Pourquoi: Plusieurs modèles donnent plusieurs avis. Cela ne réunit pas leur mémoire.
Comment: Relie d'abord un PC dans « Réseau de calcul ». | Appuie sur « Options », sous la zone de texte. | Coche « Experts réseau » pour les demandes que tu acceptes de partager.
Exemple: Un PC propose une solution, un autre la relit.

## travail-a-plusieurs | Le travail à plusieurs
reglages: use-team
questions: faire travailler plusieurs ia ensemble ; vérifier une réponse ; faire relire par une autre ia ; travail à plusieurs
mots: équipe ensemble collaboration relecture vérifier corriger plusieurs ia
voir: qui-fait-quoi experts-reseau modele-atlas
Tes IA se partagent une demande : une prépare, une répond, une autre relit, puis la réponse est corrigée si besoin.
Pourquoi: Une seconde IA voit des erreurs que la première laisse passer.
Comment: Appuie sur « Options », sous la zone de texte. | Coche « Travail à plusieurs ». | Sous la réponse, ouvre « Travail à plusieurs » pour voir qui a fait quoi et la première réponse.
Exemple: Pour un petit programme Python complet, Atlas l'exécute aussi dans Docker, sans réseau ni accès à tes fichiers, et fait corriger ce qui échoue.
Conseil: Compte deux à quatre fois plus de temps. Une relecture n'est pas une preuve. Avec une seule IA installée, elle relit son propre travail : c'est moins utile. Ce n'est pas un modèle MoE : là, les experts sont à l'intérieur d'une seule IA.

## joindre-fichier | Joindre un fichier ou une image
reglages: attach-files
montre: .attach-button
questions: joindre un fichier ; envoyer un pdf ; envoyer une photo ; analyser un excel ; taille maximum d'un fichier ; joindre un zip ou un rar ; lire un pdf scanné ; glisser un fichier dans le chat ; coller une capture d'écran ; voir la miniature d'un fichier ; la miniature ne s'affiche pas ; aperçu d'un word
mots: pièce jointe trombone pdf word excel powerpoint image photo capture glisser déposer coller miniature vignette aperçu zip rar scan
voir: lire-en-entier taille-fichiers joindre-dossier formats-fichiers fichier-protege images-vision mes-fichiers
Glisse des fichiers sur la fenêtre d'Atlas : PDF, Word, Excel, PowerPoint, archives, code ou images. Une miniature montre le contenu de chacun.
Pourquoi: Tu vérifies d'un coup d'œil que c'est le bon fichier, avant et après l'envoi, et quand tu rouvres la conversation. Les miniatures sont faites sur ton PC.
Comment: Glisse tes fichiers n'importe où sur le chat, ou choisis-les avec le trombone (10 par message). | Pour une capture d'écran, appuie sur Ctrl+V. | Clique sur une miniature pour l'agrandir, ou sur sa croix pour la retirer. | Écris ce que tu veux en faire, puis envoie.
Exemple: Joins ton projet, puis écris plus tard « tu as trop simplifié le code » : Atlas relit les fichiers sans que tu les joignes de nouveau. Joins un tableau Excel et demande « Fais un graphique des ventes par mois ».
Conseil: La taille acceptée se règle dans « Configuration », « Taille des fichiers ». La ligne « Fichiers relus » montre ceux repris d'un message précédent. La miniature montre la première page, feuille ou diapositive. Atlas la dessine lui-même, sans Office : le contenu est le bon, la mise en page peut différer un peu. Pour les tableaux, Atlas calcule les sommes et les moyennes : elles sont exactes.

## lire-en-entier | Faire lire un long fichier en entier
montre: -
questions: atlas ne lit pas tout le fichier ; lire un fichier en entier ; résumer un gros pdf ; faire lire un livre ; l'ia ne voit que le début ; la lecture du fichier est longue ; arrêter la lecture d'un fichier
mots: entier complet intégral long gros livre partie lire résumer coupé tronqué début fin
voir: joindre-fichier taille-fichiers contexte tout-reprendre
Un long fichier ne tient pas d'un coup dans une IA. Atlas le fait donc lire partie par partie, jusqu'à la fin.
Pourquoi: Tu obtiens un résumé ou une correction qui tient compte de tout le fichier, pas seulement du début.
Comment: Joins le fichier. | Demande quelque chose sur l'ensemble : « résume », « corrige », « trouve les erreurs ». Atlas montre la partie en cours et le temps restant. | Lis « Remarques » : Atlas y écrit en combien de parties il a tout lu. | Tu peux arrêter. Repose la même demande : la lecture reprend où elle en était.
Exemple: Joins un livre en PDF et écris « Résume ce livre, chapitre par chapitre ».
Conseil: Pour une question précise, comme « Quel est le prix de la porte ? », Atlas cherche dans tout le fichier et ne donne à l'IA que les bons passages : c'est bien plus rapide. Écris « lis tout le fichier » pour forcer la lecture complète. L'IA prend des notes sur chaque partie : un petit détail peut lui échapper, redemande-le précisément. Une IA en ligne ne reçoit que des passages.

## joindre-dossier | Joindre un dossier entier
reglages: attach-folder
montre: .attach-list
questions: joindre un dossier ; mettre un répertoire dans la discussion ; envoyer un projet complet ; donner un dossier avec ses sous-dossiers ; glisser un dossier dans le chat ; faire lire tout mon code à atlas ; mes fichiers ou joindre un dossier
mots: dossier répertoire arborescence sous-dossier projet code complet joindre glisser orion
voir: dossier-complet joindre-fichier coder-dossier importer-documents
Donne à Atlas un dossier de ton PC, avec tous ses sous-dossiers, dans la discussion en cours.
Pourquoi: Tu n'as plus à choisir les fichiers un par un. Atlas travaille sur une copie : ton dossier d'origine n'est jamais modifié.
Comment: Appuie sur le bouton « Joindre un dossier », juste après le trombone, et choisis ton dossier. Tu peux aussi le glisser sur le chat. | Si une fenêtre demande de confirmer l'envoi des fichiers, accepte : ils restent sur ton PC. | Attends la fin de la lecture, écris ta demande, puis envoie. | Lis « Remarques » sous la réponse : Atlas y nomme les fichiers que l'IA a lus.
Exemple: Joins le dossier « ORION », puis écris « Regarde src/server/init.server.luau et ajoute un pistolet, sans rien simplifier ».
Conseil: Un gros projet ne tient pas dans une IA. À chaque message, elle reçoit la liste des fichiers et le contenu de ceux qui parlent le plus de ta demande : nomme ceux qui comptent. Pour changer tout un projet, utilise plutôt « Confier un travail ». La taille acceptée se règle dans « Configuration », « Taille des fichiers ». Atlas laisse de côté les fichiers « .env » (mots de passe), les dossiers techniques comme « .git » ou « node_modules », et les dossiers vides. « Mes fichiers » est autre chose : ce sont les fichiers qu'Atlas a créés.

## dossier-complet | Reprendre un dossier complet en .zip
montre: .folder-card
ouvre: -
questions: récupérer un dossier complet en zip ; télécharger tout le projet ; recevoir plusieurs fichiers avec leurs dossiers ; garder l'arborescence ; télécharger tous les fichiers d'une réponse ; reprendre mon projet modifié ; une archive doit contenir au moins un fichier ; le zip est vide ; je ne peux pas télécharger le zip
mots: dossier répertoire zip arborescence projet complet télécharger tout rendre reprendre
voir: joindre-dossier telecharger creer-document coder-dossier
Quand Atlas écrit plusieurs fichiers, il te les rend dans un seul .zip, chacun dans son dossier.
Pourquoi: Tu décompresses, et tout est déjà à sa place. Si tu avais joint un dossier, tu le retrouves entier : les fichiers changés sont remplacés, les autres sont intacts.
Comment: Joins ton dossier, ou demande un projet de plusieurs fichiers. | Sous la réponse, ouvre « Voir les fichiers » pour les vérifier. | Appuie sur « Télécharger le dossier (.zip) », choisis où l'enregistrer, puis « Télécharger ». | Lis le bilan : fichiers modifiés, ajoutés, ou bien plus courts que l'original.
Exemple: « Crée un petit jeu en Python avec un dossier src, un dossier tests et un README » : tu reçois un .zip avec ces dossiers. Tu peux aussi écrire ensuite « Mets tout dans un zip ».
Conseil: Si Atlas change ton projet en plusieurs messages, le dernier .zip contient tous les changements de la discussion. Un fichier « bien plus court que l'original » a peut-être été simplifié : compare-le avant de remplacer le tien. Un fichier coupé avant la fin n'est pas mis dans le dossier. Si l'IA annonce un .zip vide, Atlas y réunit lui-même les fichiers qu'elle a écrits et nommés. S'il n'en trouve aucun, demande-lui d'écrire chaque fichier en entier, avec son nom. WinZip n'est pas nécessaire : Windows ouvre les .zip.

## formats-fichiers | Quels fichiers Atlas sait lire et créer
montre: -
questions: quels formats de fichiers ; lire un format inconnu ; lire un e-mail eml ou msg ; lire une base de données ; lire un son ou une vidéo ; quels fichiers atlas peut lire ; ouvrir un rar ; lire un zip ; ouvrir un 7z ; lire un ancien fichier doc ; atlas ne lit pas mon fichier
mots: inconnu inventé email sqlite son vidéo format extension pdf docx odt epub rtf zip rar 7z tar gz doc xls ppt archive compressé
voir: joindre-fichier creer-document fichier-protege importer-documents
Atlas accepte tous les fichiers, même d'un format inconnu, et crée de vrais fichiers sur ton PC. Quand il ne sait pas fabriquer un format, il le dit et propose le plus proche.
Pourquoi: Un fichier au bon nom mais au mauvais contenu ne s'ouvre pas. Atlas refuse d'en créer.
Comment: Lire et créer : PDF, Word (.docx), Excel (.xlsx), PowerPoint (.pptx), LibreOffice (.odt, .ods, .odp), RTF, EPUB, texte, code, CSV, HTML, ZIP, 7z, TAR et GZ. | Lire seulement : PDF scannés (Windows en lit le texte), anciens Excel (.xls), images, RAR, e-mails (.eml, .msg, .mbox) et bases de données SQLite. | Sons et vidéos : Atlas écrit les paroles, avec l'écoute de la voix installée. Il ne regarde pas les images d'une vidéo. | Format inconnu ou inventé : Atlas regarde le contenu, pas le nom, et garde tous les textes lisibles. | Avec LibreOffice installé : anciens Word (.doc) et PowerPoint (.ppt). | Créer un RAR demande WinRAR, car ce format lui est réservé. Sinon, Atlas propose un 7z ou un ZIP.
Exemple: Joins une archive de factures et demande « Fais la liste des montants » : Atlas lit les documents rangés dedans.
Conseil: Si une archive RAR ou 7z ne s'ouvre pas, ou si Atlas signale qu'il y manque des fichiers (noms en grec, en russe, en chinois…), ajoute 7-Zip avec « Tout installer » : Atlas s'en sert tout seul. Une archive en plusieurs morceaux doit d'abord être extraite. Une archive rangée dans une autre est lue aussi. Dans une archive ou un dossier, les scans, les images et les sons ne sont pas lus : joins-les seuls. Un fichier chiffré ou abîmé ne donne parfois aucun texte : « Remarques » le dit. Rien de ce qu'un fichier contient n'est lancé.

## creer-document | Créer un PDF, un Word ou une archive
montre: .file-block
ouvre: -
questions: créer un pdf ; faire un document word ; exporter une réponse en pdf ; créer un zip ; voir un fichier avant de le télécharger ; atlas peut-il faire un tableau excel
mots: créer fabriquer pdf word excel powerpoint zip télécharger exporter document
voir: dossier-complet formats-fichiers telecharger mes-fichiers apercu-artefact
Demande un document dans le chat : Atlas l'écrit et te montre une miniature du vrai fichier, prêt à télécharger.
Pourquoi: Titres, listes, tableaux et accents sont mis en page. Tout se fait sur ton PC, sans service en ligne.
Comment: Dis le format voulu : « en PDF », « dans un Excel », « dans un ZIP ». | Clique sur la miniature pour l'agrandir. « Voir le texte écrit par Atlas » montre tout le contenu. | Appuie sur « Télécharger », ou sur « Enregistrer dans Mes fichiers ». | « Exporter en PDF », sous n'importe quelle réponse, en fait un PDF. | Plusieurs fichiers dans une réponse : « Télécharger le dossier (.zip) » les réunit, avec leurs dossiers.
Exemple: « Fais-moi un PDF d'une page sur les volcans, avec un tableau des cinq plus hauts. »
Conseil: Relis tout le contenu avant de télécharger : la miniature ne montre que la première page, et une IA peut se tromper. Un graphique devient un tableau de chiffres dans le PDF.

## telecharger | Télécharger un fichier, compressé ou non
reglages: download-name download-normal download-compress download-format download-folder download-keep
montre: #download-form
fenetre: download-dialog
questions: télécharger un fichier compressé ; télécharger en 7z ; télécharger en zip ou en rar ; choisir où enregistrer un fichier ; où vont mes téléchargements ; compresser mes fichiers avant de les télécharger
mots: télécharger téléchargement compressé compresser 7z zip rar winrar winzip dossier format enregistrer
voir: telechargements-reglages mes-fichiers creer-document formats-fichiers
Chaque bouton « Télécharger » te laisse choisir le format et le dossier, puis enregistre le fichier sur ce PC.
Pourquoi: Un fichier compressé prend moins de place et réunit plusieurs documents en un seul, plus simple à envoyer.
Comment: Appuie sur « Télécharger ». | Garde « Normal », ou choisis « Compressé » : 7z par défaut, ZIP, ou RAR si WinRAR est installé. | Garde le dossier Téléchargements, ou appuie sur « Choisir… ». | Appuie sur « Télécharger », puis sur « Ouvrir le dossier » pour voir le résultat.
Exemple: Trois documents choisis dans « Mes fichiers » deviennent une seule archive « Mes fichiers.7z ».
Conseil: Un fichier déjà présent n'est jamais remplacé : le nouveau s'appelle « nom (2) ». Windows 11 à jour ouvre les 7z ; sur un Windows plus ancien, choisis ZIP ou installe 7-Zip. Une archive existante est enregistrée telle quelle.

## fichier-protege | Ouvrir un fichier protégé par un mot de passe
reglages: file-password
montre: #file-password
fenetre: password-dialog
ouvre: -
questions: ouvrir un pdf protégé ; mot de passe d'un fichier ; archive avec mot de passe ; zip protégé
mots: mot passe protégé chiffré verrouillé pdf zip
voir: joindre-fichier formats-fichiers
Quand un PDF ou une archive est protégé, Atlas demande son mot de passe au moment où tu le joins.
Pourquoi: Le mot de passe sert une fois, sur ton PC. Il n'est ni gardé, ni envoyé.
Comment: Joins le fichier. | Écris son mot de passe, puis appuie sur « Ouvrir ». | Ferme la fenêtre pour renoncer : le fichier n'est pas joint.
Exemple: Un bulletin de paie en PDF, protégé par ta date de naissance.
Conseil: Le texte lu est gardé en clair sur ton PC, comme pour tout fichier joint. Pour un Word ou un Excel protégé, retire d'abord le mot de passe dans Office. Une archive RAR ou 7z protégée demande 7-Zip, installé avec Atlas ou ajouté par « Tout installer ».

## images-vision | Faire lire une image à Atlas
ouvre: catalogue-open
fenetre: catalogue-dialog
montre: #catalogue-local > [data-model="qwen3-vl:4b-instruct"]
questions: atlas ne voit pas les images ; atlas dit qu'il n'a pas de vision ; lire une image ; modèle vision ; analyser une photo ; installer le modèle de vision
mots: image vision photo capture ocr texte
voir: joindre-fichier retenir-image logiciel-vision catalogue
Pour regarder une image, Atlas prend tout seul un modèle « Vision » installé sur ton PC, puis revient à ton modèle habituel.
Pourquoi: Une IA de texte ne voit rien. Le modèle de vision travaille sur ton PC : l'image ne part pas sur Internet.
Comment: Glisse ton image dans le chat et pose ta question : si le modèle est installé, Atlas la regarde directement. | S'il manque, Atlas propose celui qui convient à ton PC : appuie sur « Installer ». « Tout installer » l'ajoute aussi. | À la fin du téléchargement, appuie sur « Regarder l'image » : il reprend ta question avec la même image.
Exemple: Joins la photo d'une étiquette et demande « Quel est le prix ? ».
Conseil: Joins de nouveau l'image si tu poses une autre question dessus. Pour choisir toi-même, « Catalogue IA » montre les modèles marqués « Vision ».

## retenir-image | Retenir ce que montre une image
montre: -
questions: retenir une image ; mémoriser une photo ; atlas se souvient-il de mes images ; garder une facture en mémoire ; est-ce que la vision sert à l'apprentissage
mots: retenir image photo mémoire souvenir facture
voir: images-vision filtrer-notes souvenirs
Le bouton « Retenir cette image », sous une réponse sur une image, garde en mémoire le texte que tu as vérifié. Tu peux ensuite poser une question dessus sans remettre la photo.
Pourquoi: Une IA peut mal lire une image. Sans ce clic, Atlas ne retient rien de sa réponse : ni souvenir automatique, ni mémoire de projet, ni leçon. Ce que tu écris toi-même alimente tes souvenirs comme avant.
Comment: Joins une image et pose ta question. | Sous la réponse, appuie sur « Retenir cette image ». | Donne un titre et corrige le texte : noms, dates, montants. | Appuie sur « Enregistrer ». | Pour le modifier ou le supprimer, ouvre « Mémoire locale ».
Exemple: Photo d'une facture, titre « Facture EDF ». Une semaine plus tard, demande « Quand dois-je payer EDF ? ».
Conseil: Atlas garde le texte, pas l'image. Il reste sur ton PC : les IA en ligne ne le reçoivent pas. Comme tes autres notes, il peut servir à l'entraînement local si la source « Notes » est cochée.

## dicter | Dicter et écouter les réponses
montre: #mic
questions: parler à atlas ; dicter ; reconnaissance vocale ; utiliser le micro
mots: micro dictée audio whisper écouter parler
voir: belles-voix micro-refuse verifier-reparer
Le micro transforme ta voix en texte, sur ton PC. « Lire », sous une réponse, la lit à voix haute.
Pourquoi: L'enregistrement n'est ni envoyé sur Internet ni gardé.
Comment: La dictée est installée avec Atlas (environ 570 Mo). Si elle manque, ajoute-la dans « Vérifier & réparer ». | Appuie sur le micro, parle, puis appuie de nouveau. | Relis le texte et envoie.
Exemple: Une question dictée est lue automatiquement à la réponse.
Conseil: Le premier essai prend quelques secondes de plus, le temps de charger la reconnaissance. Une dictée dure 5 minutes au maximum.

## belles-voix | Installer une belle voix
ouvre: speech-open
fenetre: speech-dialog
montre: #speech-engines
questions: installer une belle voix ; avoir une voix plus naturelle ; lire à voix haute ; kokoro ou qwen ; quelle voix choisir ; la voix ralentit mon pc
mots: voix kokoro qwen tts synthèse vocale lecture lire parler naturelle
voir: changer-voix ma-voix dicter memoire-insuffisante
« Lire », sous une réponse, utilise les voix de Windows. Tu peux installer une voix plus naturelle : Kokoro ou Qwen3-TTS.
Pourquoi: Une fois installée, la voix marche sans Internet, gratuitement, et rien de ce qui est lu ne quitte ton PC.
Comment: Ouvre « Assistant », puis « Belles voix ». | Écoute les extraits : rien n'est installé. | Appuie sur « Installer » et accepte le téléchargement. | Appuie sur « Lire » sous une réponse.
Exemple: Kokoro (0,4 Go) tourne sur le processeur et laisse la carte graphique à l'IA. Qwen3-TTS (2,3 Go) est plus expressive, mais partage la carte avec l'IA pendant la lecture.
Conseil: Si tu hésites, prends Kokoro. Avec Qwen3-TTS, si la carte est pleine, Atlas lit avec la voix de Windows et te le dit. Sans carte graphique, Qwen3-TTS est trop lente. La mémoire est rendue après trois minutes sans lecture.

## changer-voix | Changer ou désinstaller la voix
ouvre: speech-open
fenetre: speech-dialog
reglages: speech-voice
questions: changer la voix d'atlas ; remplacer une voix par une autre ; désinstaller une voix ; voix d'homme ou de femme ; avoir deux voix installées
mots: voix remplacer désinstaller supprimer homme femme claire fabien siwis nicola
voir: belles-voix ma-voix
Le menu « Voix » choisit qui lit. Une seule famille de voix est installée à la fois, pour ne pas remplir ton disque.
Pourquoi: Si tu installes Qwen3-TTS alors que Kokoro est là, Kokoro est désinstallée automatiquement, et inversement. L'ancienne part seulement quand la nouvelle est téléchargée et essayée.
Comment: Ouvre « Belles voix ». | Choisis une voix dans le menu, puis « Écouter ». | Pour changer de famille, appuie sur « Remplacer ». | « Désinstaller » supprime la voix et revient à celles de Windows.
Exemple: Si le téléchargement de Qwen3-TTS est coupé, Kokoro reste en place et continue de lire.
Conseil: Pendant un remplacement, il faut de la place pour les deux : environ 3 Go libres pour Qwen3-TTS.

## ma-voix | Faire lire Atlas avec ma voix
ouvre: speech-open
fenetre: speech-dialog
reglages: speech-consent speech-fidelity speech-reference
questions: imiter ma voix ; cloner ma voix ; atlas avec ma voix ; enregistrer ma voix ; effacer ma voix
mots: voix imiter cloner enregistrement timbre copie
voir: changer-voix micro-refuse
Qwen3-TTS peut lire avec un timbre proche du tien, à partir d'un court enregistrement.
Pourquoi: L'enregistrement reste sur ton PC, sauf si tu choisis la sauvegarde portable sur tes supports privés. Il sert à la lecture et tu peux l'effacer.
Comment: Installe Qwen3-TTS. | Coche la case d'accord. | Pour ton accent, coche « Rester fidèle à ma voix et à mon accent » et écris exactement les mots que tu prononces. | Appuie sur « Enregistrer », lis le texte affiché ou ta propre référence fidèle, puis « J'ai fini de lire ». | « Écouter l'original » permet de comparer ; « Enregistrer la référence » corrige la transcription, pas le son. | Choisis « Ma voix » dans le menu « Voix ». L'accent est fourni au moteur dans le son d'origine ; sa reproduction exacte n'est pas garantie par Qwen.
Exemple: Lis au calme, à ta vitesse normale, pendant une dizaine de secondes.
Conseil: N'enregistre une autre personne qu'avec son accord. Imiter la voix de quelqu'un pour tromper est interdit.

## mes-fichiers | Mes fichiers
ouvre: workspace-open
reglages: workspace-all
montre: #workspace-path
questions: où sont les fichiers créés par atlas ; retrouver un fichier ; ancienne version d'un fichier
mots: documents dossier fichiers création versions
voir: telecharger creer-document joindre-fichier dossier-donnees
C'est le dossier où Atlas enregistre les fichiers qu'il crée pour toi : Documents\Atlas.
Pourquoi: Tout ce qu'Atlas crée pour toi se retrouve au même endroit. Il n'écrit ailleurs que si tu le demandes, avec « Télécharger » par exemple.
Comment: Appuie sur l'icône de dossier à côté du micro. | « Joindre » ajoute un fichier à ton prochain message pour le relire ou le modifier. | « Télécharger » en enregistre une copie, telle quelle ou compressée, dans le dossier de ton choix. | Coche plusieurs fichiers, ou « Tout choisir », pour les télécharger ensemble.
Exemple: Un fichier remplacé est d'abord copié dans le sous-dossier .versions : tu peux le reprendre.
Conseil: Pour donner à Atlas un dossier de ton PC, utilise « Joindre un dossier », juste après le trombone.

## retrouver-conversation | Retrouver une conversation
reglages: chat-search
questions: chercher une conversation ; retrouver une discussion ; historique du chat
mots: recherche historique ancienne discussion
voir: exporter-conversation projet-reglages
La barre de recherche du menu fouille les titres et les messages de toutes tes conversations.
Comment: Écris un mot dans « Rechercher dans les conversations ». | Appuie sur un résultat : la conversation s'ouvre au bon message.
Exemple: Tape « facture » pour retrouver toutes les discussions où tu en as parlé.

## exporter-conversation | Exporter ou supprimer une conversation
montre: .top-actions
questions: exporter une conversation ; supprimer une conversation ; télécharger la discussion ; imprimer
mots: export télécharger effacer markdown
voir: sauvegarder retrouver-conversation
« Exporter » télécharge la conversation dans un fichier texte. « Supprimer » l'efface définitivement.
Comment: Ouvre la conversation. | Appuie sur « Exporter » ou « Supprimer », en haut à droite.
Exemple: Le fichier s'appelle conversation-atlas.md. Il s'ouvre avec le Bloc-notes.
Conseil: Une conversation supprimée ne peut pas être récupérée.

## code-a-droite | Ouvrir le code à droite
montre: #artifact-panel
reglages: artifact-version
questions: ouvrir le code à droite ; voir le code en grand ; agrandir un bloc de code ; numéros de ligne ; retrouver une ancienne version du code ; télécharger le code
mots: code bloc programme droite panneau côté agrandir lignes couleurs version copier exécuter
voir: apercu-artefact docker studio-projet
Chaque bloc de code de la discussion peut s'ouvrir en grand à droite, avec ses numéros de ligne et ses couleurs.
Pourquoi: Tu lis un long programme sans perdre la discussion, et tu compares facilement ses versions.
Comment: Appuie sur « Ouvrir à droite », au-dessus du code. | Un programme de plus de 30 lignes est raccourci dans la discussion : « Voir les lignes à droite » l'ouvre en entier, « Tout afficher ici » le déplie sur place. | Le menu du panneau passe d'un bloc à l'autre et d'une version à l'autre. | En haut, tu peux aussi exécuter le code, l'envoyer au Studio, couper les longues lignes, le copier, le télécharger ou agrandir le panneau. | La croix ou la touche Échap ferme le panneau.
Exemple: « Écris un programme Python qui range mes photos par date », puis « Ouvrir à droite ». Demande ensuite un changement : la nouvelle version s'affiche dans le panneau.
Conseil: « Exécuter » a besoin de Docker. Le programme tourne alors sans Internet et sans accès à tes fichiers.

## apercu-artefact | Le panneau d'aperçu
montre: #artifact-panel
questions: voir un aperçu ; afficher une page html ; artefact ; tester un mini jeu
mots: aperçu html svg schéma mermaid page version
voir: page-web code-a-droite studio-projet mes-fichiers
Quand Atlas écrit une page web, un dessin ou un schéma, le résultat s'affiche à droite du chat.
Comment: Demande par exemple un mini-jeu en HTML. | Appuie sur « Aperçu » au-dessus du code. | « Aperçu » et « Code », en haut du panneau, montrent le résultat ou le texte du programme. | Le menu du panneau permet de revenir à une version précédente.
Exemple: « Fais un jeu de memory en HTML » : tu peux y jouer dans le panneau.
Conseil: L'aperçu est isolé : il ne peut lire ni tes fichiers ni Atlas. Une page web a en plus sa barre d'outils, pour changer son design.

## conversation-ephemere | Une conversation éphémère
montre: #brief-chat
questions: conversation sans historique ; discuter sans rien enregistrer ; conversation éphémère ; mode privé
mots: éphémère privé incognito secret effacer temporaire historique
voir: exporter-conversation souvenirs
Rien n'est écrit sur le disque et Atlas n'en retient rien. Elle disparaît quand tu fermes Atlas ou quand tu en ouvres une autre.
Pourquoi: Pour une question que tu ne veux pas retrouver dans l'historique.
Comment: En haut du menu, appuie sur « Conversation éphémère ». | Un cadre en pointillés rappelle que rien n'est gardé. | « Supprimer » l'efface tout de suite.
Exemple: Préparer une surprise pour quelqu'un qui utilise le même PC.
Conseil: Tes souvenirs et tes notes n'y sont pas utilisés. « Mémoriser » garde quand même une réponse, si tu appuies dessus. Avec Internet ou une IA en ligne, ta demande sort du PC comme d'habitude.

## partager-conversation | Partager une conversation
montre: #share
ouvre: -
reglages: share-hide share-names
questions: partager une conversation ; envoyer une conversation à quelqu'un ; cacher mon nom avant de partager
mots: partager envoyer page lien masquer anonyme conversation
voir: exporter-conversation conversation-ephemere
Atlas fait une page web de la conversation, que tu envoies par mail ou message. Rien n'est mis en ligne.
Comment: En haut de la conversation, appuie sur « Partager ». | Laisse cochée la case qui cache les e-mails, téléphones, comptes et clés. | Ajoute les mots à cacher, comme un nom ou une ville. | Relis l'aperçu, puis « Enregistrer la page ».
Exemple: « Dupont, Lyon » : ces deux mots deviennent [masqué] partout.
Conseil: Atlas peut oublier une information : relis avant d'envoyer. Les fichiers joints ne sont pas dans la page.
