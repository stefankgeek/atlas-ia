# Modèles et moteur local
ouvre: settings-open
fenetre: settings-dialog

## catalogue | Choisir et installer une IA locale
ouvre: catalogue-open
fenetre: catalogue-dialog
montre: #hub-selection .note-item
valeur: materiel
questions: quelle ia pour mon pc ; quel modèle installer sur mon pc ; installer une ia ; télécharger un modèle ; quelle ia choisir
mots: catalogue modèle qwen gemma installer télécharger sélection
voir: meilleure-ia chercher-ia second-moteur memoire-insuffisante
Le catalogue propose une courte sélection d'IA et indique lesquelles conviennent à ton PC.
Pourquoi: Un modèle trop gros est très lent ou refuse de démarrer. Le conseil d'Atlas tient compte de ta mémoire et de ta place libre.
Comment: Ouvre « Catalogue IA ». | Regarde la couleur : vert, elle convient ; orange, elle sera lente ; rouge, impossible. | Appuie sur la disquette d'une IA. Pour programmer, « Installer le codeur conseillé » est plus bas. | Atlas démarre le moteur s'il est arrêté, télécharge, puis pose une question à l'IA pour vérifier qu'elle répond.
Exemple: PC sans carte graphique et 8 Go de mémoire : Qwen3.5 2B. Carte de 16 Go : Qwen3.8 27B compacte.
Conseil: Compte un peu plus de place sur le disque que la taille affichée. La nouvelle IA est choisie dans le chat dès qu'elle a répondu à la question d'essai.

## meilleure-ia | Choisir la meilleure IA pour mon PC
ouvre: catalogue-open
fenetre: catalogue-dialog
reglages: hub-mode
montre: #hub-best
questions: quelle est la meilleure ia pour mon pc ; mode économique ; mode performance maximale ; quelle ia pour ma carte graphique
mots: meilleure choisir économique équilibré performance maximale mode
voir: catalogue economie-vram atlas-lent
Atlas regarde ta carte graphique et ta mémoire, puis te conseille une seule IA.
Pourquoi: Une IA qui dépasse la carte graphique devient très lente.
Comment: Ouvre « Catalogue IA ». | Choisis « Économique », « Équilibré » ou « Performance maximale ». | Appuie sur la disquette de l'IA proposée.
Exemple: Avec une carte de 16 Go, « Performance maximale » propose Qwen3.8 27B compacte (13 Go).
Conseil: « Économique » libère la mémoire 2 minutes après la dernière réponse et garde moins de texte en tête. « Performance maximale » garde l'IA chargée 30 minutes.

## petite-ia | Se servir d'une toute petite IA
questions: atlas avec une toute petite ia ; ma petite ia répond mal ; pourquoi ma petite ia n'a pas de skill ; gemma 1b dans atlas ; ia pour un vieux pc
mots: toute petite ia gemma 1b qwen 0.6b léger vieux pc consignes courtes
voir: catalogue choix-automatique tableau-notes
Une toute petite IA (1,6 milliard de paramètres au plus, comme gemma3:1b) reçoit d'Atlas des consignes très courtes. Les longues lui font perdre le fil.
Pourquoi: Avec les consignes complètes, gemma3:1b répondait moins bien dans Atlas que toute seule.
Comment: Rien à régler : Atlas lit la taille de l'IA. | Elle ne reçoit pas de skill ni d'agent choisi tout seul. Un agent que tu choisis dans la discussion sert toujours. | Le mode d'emploi des fichiers ne lui est donné que si ta demande nomme un fichier, par exemple « PDF » ou « Excel ».
Exemple: « Combien font 48 × 37 ? » lui arrive presque seule. Avant, Atlas y joignait un agent et deux skills sans rapport.
Conseil: Elle reste une toute petite IA : elle se trompe souvent. Prends-en une plus grande dès que ton PC le permet. Les IA plus grandes gardent les consignes complètes.

## chercher-ia | Chercher une autre IA
ouvre: catalogue-open
fenetre: catalogue-dialog
reglages: hub-query hub-source hub-sort
saisie: hub-query = qwen3.5
questions: chercher une ia ; trouver une ia sur hugging face ; installer une ia de hugging face ; que veut dire q4 k m ; quelle version choisir
mots: chercher recherche hugging face version gguf compression q4 iq3
voir: sources-ia catalogue fichiers-origine
Hugging Face est le site où les éditeurs publient leurs IA. Atlas y cherche et ne montre que celles qu'il peut comprendre.
Comment: Écris une partie du nom. | Choisis où chercher et l'ordre des résultats. | Appuie sur « Chercher ». | Appuie sur « Versions », puis sur la disquette de la version « conseillée ».
Exemple: « Q4_K_M · 6,6 Go » : IA compressée en 4 bits, le compromis habituel. « IQ2 » est plus léger, mais se trompe souvent.
Conseil: Atlas ne télécharge que les poids de l'IA, jamais un programme du dépôt. « Second moteur » : Ollama ne sait pas installer cette version, Atlas la fait tourner avec llama.cpp.

## bits-ia | Les bits : la précision de ton IA
ouvre: evotab:progres
montre: #ev8-tab-progres section.panel:last-child
questions: améliorer les bits ; combien de bits ; 4 bits ou 8 bits ; q4 q5 q6 q8 ; précision de l'ia ; quantification
mots: bits précision compression quantification q4 q5 q6 q8 gguf moe contexte
voir: alleger-ia economie-vram entrainer-morceaux ia-se-developpe
Les bits disent avec quelle précision chaque nombre de l'IA est gardé. Plus de bits : elle est plus juste, mais prend plus de place.
Comment: Ouvre « Ses progrès » : la ligne « Précision de l'IA (bits) » dit si ta carte a la place pour mieux. | Dans « Catalogue IA », la version conseillée est la plus précise qui tient sur ce PC. | Un modèle MoE garde au moins 4 bits en débordant sur la mémoire vive : il n'ouvre que quelques experts à chaque mot.
Exemple: Une IA de 9 Go en 4 bits pèse environ 11 Go en 5 bits, 12,5 Go en 6 bits et 16 Go en 8 bits.
Conseil: Au-delà de 6 bits, le gain est faible. Atlas ne propose pas plus de bits si la discussion relue devait raccourcir.

## sources-ia | Ajouter une source d'IA
ouvre: catalogue-open
fenetre: catalogue-dialog
reglages: hub-add hub-add-free
saisie: hub-add = https://huggingface.co/unsloth
questions: ajouter une source ; ajouter un éditeur d'ia ; ajouter un dépôt hugging face ; ajouter une ia ollama
mots: source éditeur dépôt lien ajouter ollama
voir: chercher-ia non-censure
Une source est un éditeur, un dépôt Hugging Face ou une IA d'Ollama où Atlas peut chercher.
Comment: Ouvre « Mes sources », sous la recherche. | Colle le lien. | Coche « Ses IA sont sans refus » si c'est le cas. | Appuie sur « Ajouter » : Atlas vérifie que la source existe.
Exemple: https://ollama.com/library/qwen3:8b ajoute une seule IA ; « bartowski » ajoute un éditeur entier.
Conseil: Une IA marquée « sans refus » n'est jamais choisie d'office : elle ne sert qu'aux niveaux « Non censuré » et « Extrême ».

## second-moteur | Le second moteur : Qwen4 et les IA en plusieurs fichiers
ouvre: catalogue-open
fenetre: catalogue-dialog
montre: #hub-selection .note-item:nth-last-child(2)
questions: c'est quoi le second moteur ; c'est quoi llama.cpp ; installer qwen4 ; ia découpée en plusieurs fichiers ; pourquoi une ia prend plus de place sur le disque qu'en mémoire
mots: second moteur llama.cpp qwen4 découpée fichiers table ssd
voir: ajouter-gguf chercher-ia moteur-ollama
Atlas a deux moteurs : Ollama pour la plupart des IA, et llama.cpp pour celles qu'Ollama ne sait pas installer, comme Qwen4.
Pourquoi: Certaines IA sont publiées en plusieurs fichiers. Tu n'as rien à régler : Atlas choisit le bon moteur et l'installe tout seul (30 Mo).
Comment: Ouvre « Catalogue IA ». | Les IA de ce moteur portent « Second moteur ». | Installe-les et utilise-les comme les autres.
Exemple: Qwen4 35B prend 32,9 Go sur le disque, mais 21,4 Go en mémoire : une table de 11,5 Go est lue directement sur le disque. Un SSD est conseillé.
Conseil: Une seule IA à la fois. Quand tu passes d'un moteur à l'autre, le premier rend sa mémoire et la nouvelle IA met un moment à se charger.

## ajouter-gguf | Utiliser une IA déjà sur un disque
ouvre: installed-open
fenetre: installed-dialog
reglages: second-path
saisie: second-path = D:\IA\mon-ia.gguf
questions: utiliser une ia déjà téléchargée ; ajouter un fichier gguf ; utiliser les ia de lm studio ; ia sur un autre disque ; ia sur un nas
mots: gguf fichier ajouter disque externe nas lm studio chemin
voir: fichiers-origine second-moteur mes-ia
Atlas peut utiliser un fichier .gguf que tu as déjà, là où il est. Rien n'est copié ni déplacé.
Comment: Ouvre « Mes IA installées ». | Colle le chemin complet du fichier. | Appuie sur « Ajouter » : Atlas lit le fichier, puis pose une question à l'IA.
Exemple: D:\IA\Mistral-Small-Q4_K_M.gguf. Si l'IA est en plusieurs morceaux, colle le chemin du premier, qui finit par 00001-of-00002.gguf.
Conseil: Si le disque est débranché, l'IA attend dans la liste et revient avec lui. Supprimer cette IA dans Atlas n'efface pas ton fichier. Un disque lent ou un NAS rallonge le chargement.

## maj-ia | Mettre à jour mes IA
ouvre: installed-open
fenetre: installed-dialog
reglages: hub-daily
montre: #hub-updates
questions: mettre à jour une ia ; nouvelle version d'une ia ; remplacer une ia par une plus récente ; mon ia est elle à jour
mots: mise à jour ia nouvelle version récente remplacer
voir: mes-ia catalogue mises-a-jour
Quand une IA évolue, Atlas te le propose. C'est toujours toi qui décides.
Comment: Ouvre « Mes IA installées ». | Appuie sur « Chercher maintenant », ou coche « Chercher chaque jour ». | « Mettre à jour » télécharge la nouvelle version. « Ignorer » cache la proposition.
Exemple: Tu as qwen3:14b : Atlas propose Qwen3.8 27B compacte, plus récente, si ta carte peut la porter.
Conseil: Pendant une mise à jour, l'ancienne version est gardée. Si la nouvelle ne répond pas, Atlas remet l'ancienne.

## fichiers-origine | Garder les fichiers d'origine des IA
ouvre: installed-open
fenetre: installed-dialog
reglages: originals-folder originals-auto
questions: garder le fichier d'origine ; où sont les fichiers des ia ; format gguf ; utiliser une ia dans un autre logiciel ; ranger les ia sur un autre disque
mots: original origine gguf fichier dossier disque nas format copie
voir: mes-ia ajouter-gguf bibliotheque-externe
Atlas peut ranger chaque IA telle que son éditeur l'a publiée, sous son vrai nom, dans le dossier de ton choix.
Pourquoi: Ollama garde les IA sous des noms illisibles. Un fichier GGUF bien nommé s'ouvre aussi avec LM Studio ou llama.cpp.
Comment: Choisis le dossier, puis « Enregistrer ». | Appuie sur « Garder l'original » à côté d'une IA. | Coche « Ranger chaque nouvelle IA » pour le faire à chaque installation.
Exemple: D:\IA\unsloth\Qwen3.5-9B-GGUF\Qwen3.5-9B-Q4_K_M.gguf
Conseil: Sur le même disque qu'Ollama, c'est le même fichier avec un second nom : aucune place en plus. Sur un autre disque ou un NAS, c'est une copie vérifiée. Ne modifie pas ces fichiers. Les IA du second moteur sont toujours rangées ici, sous leur vrai nom.

## mes-ia | Mes IA installées
ouvre: installed-open
fenetre: installed-dialog
montre: #installed-list
questions: quelle ia peut apprendre ; est-ce que mon ia est modifiable ; apprentissage neuronal compatible ; voir mes ia installées ; plusieurs ia sur mon pc ; combien de place prennent les ia ; quelle ia est chargée ; installer plusieurs modèles ; à quoi sert la disquette ; tester une ia ; vérifier qu'une ia marche
mots: installées tester essai liste taille disque place chargée mémoire disquette plusieurs
voir: ia-nouveau-pc ia-autres-pc ia-par-defaut comparer-ia maj-ia supprimer-ia
Cette page montre les IA présentes sur ton PC, la place que prend chacune, celle qui est en mémoire et la possibilité de modifier réellement ses poids par la méthode d'apprentissage morceau par morceau.
Pourquoi: Tu peux garder plusieurs IA, par exemple une pour discuter et une pour le code. Elles prennent de la place sur le disque, mais une IA qui ne sert pas ne ralentit pas ton PC.
Comment: Ouvre « Mes IA installées ». | « Utiliser » choisit cette IA pour le chat. | La disquette verte installe une autre IA, l'essaie, puis la choisit dans le chat. | « Tester » pose une question à une IA et mesure sa vitesse. | « Démarrer » la charge en mémoire, « Décharger » l'en retire. | La poubelle rouge supprime une IA, après une question.
Exemple: « Essai réussi · 38 tokens/s » : cette IA a vraiment répondu, à cette vitesse. « En mémoire · 100 % GPU » : elle est chargée dans la carte graphique et répond vite.
Conseil: Les étiquettes d'apprentissage ne remplacent pas « Sans refus », « Voit les images » ou « Installée ». Compatible signifie que le fichier et les contraintes ont été vérifiés ; sous conditions indique les ressources manquantes ; mémoire uniquement indique un format non pris en charge par la méthode actuelle ; à vérifier signifie que le fichier n'a pas encore été confirmé. Les exemples validés et l'examen restent indispensables avant d'activer une nouvelle version. Les anciens noms Atlas sont facultatifs. Si la mémoire manque quand tu changes d'IA, le moteur décharge l'ancienne tout seul : la première réponse est plus lente. Au redémarrage, Atlas revient à ton IA par défaut, ou à son choix automatique.

## ia-nouveau-pc | Retrouver mes IA sur un nouveau PC
ouvre: installed-open
questions: mes ia ont disparu ; je ne trouve plus mes ia ; retrouver mes ia sur un autre pc ; où est l'ia atlas ; où est huihui ; mon ia n'est pas dans le menu ; nouveau pc sans mes ia
mots: nouveau pc retrouver disparu manque huihui atlas non censuré réinstaller
voir: ia-autres-pc catalogue modele-atlas non-censure reprendre-donnees dossier-donnees
Chaque PC garde ses propres IA. Sur un nouveau PC, copie-les depuis l'ancien ou installe-les de nouveau : ce n'est pas une panne.
Pourquoi: Une IA pèse plusieurs gigaoctets. Atlas choisit donc sur chaque PC celles qui vont avec sa mémoire et sa carte.
Comment: L'ancien PC marche encore ? Relie les deux PC, puis « Récupérer » dans « IA de mes autres PC ». | L'IA « Atlas » : ouvre « Atlas-MoE & évolution » et appuie sur « Installer le modèle Atlas ». | L'IA sans refus « Huihui » : elle n'apparaît pas dans le menu Modèle. Choisis « Non censuré » dans « Niveau », sous ton message : Atlas propose de l'installer. | Une autre IA : ouvre le « Catalogue IA ». | Tes discussions et tes souvenirs : « Tout exporter » sur l'ancien PC, puis reprends ce dossier sur le nouveau.
Exemple: Sur le nouveau PC, « Mes IA installées » montre seulement Qwen3. Tu peux déjà discuter avec Qwen3, ou installer la variante Atlas si tu préfères son identité personnalisée. Les variantes Atlas ne sont pas obligatoires.
Conseil: Si le nouveau PC a moins de mémoire, Atlas propose une version plus petite de la même IA. C'est normal.

## ia-autres-pc | Copier une IA depuis un autre PC
ouvre: installed-open
fenetre: installed-dialog
montre: #copies-panel
questions: copier une ia d'un pc à l'autre ; récupérer les ia de mon autre pc ; transférer une ia par le réseau ; laisser copier les ia de ce pc ; ne pas télécharger deux fois une ia
mots: copier copie récupérer transférer transfert ia autre pc relié réseau
voir: ia-nouveau-pc parc-autres-pc savoir-partage mes-ia
Une IA installée sur un PC relié se copie ici par ta liaison chiffrée, sans la télécharger de nouveau d'Internet.
Pourquoi: Une IA pèse plusieurs gigaoctets. Entre deux PC de la maison, la copie est souvent plus rapide que ta connexion Internet.
Comment: Relie d'abord les deux PC dans « Mes autres PC ». | Sur le PC qui a les IA, ouvre « Mes IA installées » et active « Laisser copier les IA de ce PC ». | Sur l'autre, appuie sur « Récupérer » à côté d'une IA, ou sur « Tout récupérer ». | « Annuler » efface ce qui est déjà copié.
Exemple: Le PC du salon a « qwen3:8b ». Tu actives la copie là-bas, tu appuies sur « Récupérer » ici : elle apparaît dans le menu « Modèle » à la fin.
Conseil: La copie est coupée au départ. Elle marche dans les deux sens, reprend après une coupure, et laisse passer le chat. Chaque fichier est vérifié. Une IA déjà installée ici n'est jamais remplacée. Une version apprise avec tes données ne se copie que si la liaison partage « Tout ». Un prêt de quelques heures ne permet pas la copie. Les deux PC doivent avoir une version d'Atlas qui connaît cette fonction.

## ia-par-defaut | Choisir l'IA par défaut
ouvre: installed-open
fenetre: installed-dialog
montre: #installed-list
questions: garder toujours la même ia ; choisir l'ia par défaut ; ia au démarrage
mots: défaut démarrage toujours préférée habituelle
voir: mes-ia modele-chat meilleure-ia
L'IA par défaut répond à chaque ouverture d'Atlas, tant que tu n'en choisis pas une autre dans le chat.
Pourquoi: Sans choix de ta part, Atlas prend l'IA la plus adaptée à la mémoire de ton PC.
Comment: Ouvre « Mes IA installées ». | Appuie sur « Par défaut » à côté d'une IA. | « Ne plus choisir par défaut » rend le choix à Atlas.
Exemple: Le menu « Modèle » du chat affiche alors « Par défaut (qwen3:8b) ».
Conseil: Une IA sans refus ne peut pas être choisie par défaut : elle sert aux niveaux « Non censuré » et « Extrême ».

## qui-fait-quoi | Qui fait quoi : l'IA choisie selon ta demande
ouvre: router-open
fenetre: router-dialog
reglages: router-enabled router-text
montre: #router-dialog .panel
questions: atlas choisit quelle ia ; changer d'ia selon la question ; quelle ia répond au code ; choix automatique de l'ia
mots: routeur choisir automatique sujet spécialiste orchestrateur programmation traduction maths
voir: ia-par-sujet travail-a-plusieurs modele-chat ia-par-defaut
Quand le menu « Modèle » est sur « Automatique », Atlas reconnaît le sujet de ta demande et prend l'IA installée la mieux placée.
Pourquoi: Une IA de code écrit mieux un programme, une grande IA générale explique mieux.
Comment: Ouvre « Mes IA », puis « Qui fait quoi ». | Écris une demande d'essai et appuie sur « Voir qui répondrait » : aucune IA ne tourne. | Décoche la case pour garder toujours la même IA.
Exemple: « Écris une fonction Python » : l'IA de code répond. « Et en plus rapide ? » : la même IA continue.
Conseil: Sous la réponse, Atlas écrit le sujet reconnu et l'IA choisie. Il se fie à des mots-clés et peut se tromper : choisis alors l'IA toi-même dans le chat.

## ia-par-sujet | Donner une IA à un sujet
ouvre: router-open
fenetre: router-dialog
montre: #router-domains
questions: choisir une ia pour la programmation ; une ia différente par sujet ; quelle ia pour l'électronique ; ia pour les images
mots: sujet domaine arduino pcb électronique traduction maths sciences code images attribuer
voir: qui-fait-quoi comparer-ia images-vision
Chaque sujet peut avoir son IA : programmation, Arduino, électronique, traduction, maths, images et d'autres.
Pourquoi: L'estimation d'Atlas vient de la taille et de la spécialité de l'IA. Toi, tu as vu ses réponses.
Comment: Ouvre « Qui fait quoi ». | Choisis une IA à côté d'un sujet. | « Atlas choisit » lui rend la main.
Exemple: Tu trouves Gemma meilleure en anglais : donne-lui « Traduction ».
Conseil: Ton choix passe avant ton IA par défaut, qui passe avant l'estimation d'Atlas.

## comparer-ia | Comparer deux IA
ouvre: installed-open
fenetre: installed-dialog
reglages: compare-a compare-b compare-question
montre: #compare-panel
questions: comparer deux ia ; quelle ia répond le mieux ; quelle ia est la plus rapide chez moi
mots: comparer comparaison différence meilleure rapide duel
voir: mes-ia mesurer-vitesse ia-par-defaut
Atlas pose la même question à deux IA installées et affiche les deux réponses avec leur vitesse.
Pourquoi: C'est le moyen le plus simple de savoir laquelle te convient, sur ton PC et avec tes questions.
Comment: Ouvre « Mes IA installées ». | Choisis deux IA et écris une question. | Appuie sur « Comparer ». Elles répondent l'une après l'autre.
Exemple: Demande un calcul dont tu connais le résultat, ou un texte dans ton style.
Conseil: Une seule question ne suffit pas pour juger : essaie-en trois ou quatre. Rien n'est ajouté à tes conversations.

## supprimer-ia | Supprimer une IA du PC
ouvre: installed-open
fenetre: installed-dialog
montre: #installed-list .trash-button
questions: supprimer une ia ; désinstaller une ia ; désinstaller un modèle ; libérer de la place sur le disque ; à quoi sert la poubelle rouge ; effacer un modèle
mots: supprimer désinstaller effacer enlever poubelle rouge disque place libérer
voir: mes-ia catalogue telechargement-bloque
La poubelle rouge efface une IA du disque. Atlas te demande toujours de confirmer.
Pourquoi: Une IA prend souvent entre 1 et 20 Go. Supprime celles dont tu ne te sers plus.
Comment: Ouvre « Mes IA installées ». | Appuie sur la poubelle rouge de l'IA. | Lis la question : elle indique la place libérée. | Appuie sur « Supprimer », ou sur « Annuler » pour la garder.
Exemple: atlas-dense:8b et qwen3:8b utilisent le même fichier de 5,2 Go. La case « Supprimer aussi » enlève les deux ; sans elle, aucune place n'est libérée.
Conseil: Tes conversations, tes souvenirs et tes réglages restent. Si un autre Ollama est installé sur ce PC, il utilise en général le même dossier : l'IA disparaît aussi de sa liste.

## moteur-ollama | Le moteur Ollama
montre: #engine-message
questions: c'est quoi ollama ; démarrer le moteur ; moteur arrêté ; moteur déconnecté
mots: ollama moteur démarrer serveur 11435
voir: diagnostic-moteur aucun-modele port-occupe
Ollama est le programme qui fait tourner les IA sur ton PC. Atlas lance le sien et le ferme avec lui.
Comment: Ouvre « Diagnostics & modèles ». | Si l'état n'est pas « Connecté », appuie sur « Démarrer le moteur ». | S'il n'est pas installé, utilise « Tout installer ».
Exemple: Le moteur d'Atlas utilise le port 11435, séparé d'un Ollama que tu aurais déjà (port 11434).

## materiel-detecte | Le matériel détecté
montre: #hardware
valeur: materiel
questions: quelle est ma carte graphique ; combien de mémoire j'ai ; matériel de mon pc ; configuration du pc
mots: ram processeur gpu matériel détection cœurs
voir: catalogue carte-graphique charge-pc
Atlas lit la mémoire, le processeur et la carte graphique de ton PC pour choisir des réglages adaptés.
Comment: Ouvre « Diagnostics & modèles ». | Appuie sur « Actualiser le matériel » après un changement ou si une carte manque.
Exemple: Ferme un jeu, puis actualise : la mémoire libre augmente et un plus gros modèle peut être conseillé.

## carte-graphique | Choisir la carte graphique
reglages: gpu-device
questions: utiliser ma carte graphique ; atlas n'utilise pas le gpu ; utiliser le processeur seulement ; choisir le gpu
mots: gpu carte nvidia amd radeon intel cpu accélération
voir: moteur-amd economie-vram charge-pc
Ce réglage dit au moteur quelle carte utiliser pour répondre.
Pourquoi: Une carte graphique répond souvent bien plus vite que le processeur.
Comment: Ouvre « Diagnostics & modèles », partie « Carte graphique ». | Laisse « Automatique », sauf si tu as plusieurs cartes. | Appuie sur « Appliquer et redémarrer le moteur ».
Exemple: Choisis « Processeur seul » pour garder ta carte libre pendant un jeu.
Conseil: Sous les réglages, Atlas affiche la répartition réelle, par exemple « 100 % GPU ». Une part sur le processeur veut dire que le modèle est trop gros pour la carte.

## moteur-amd | Vulkan ou ROCm pour les cartes AMD
reglages: gpu-amd-backend
questions: vulkan ou rocm ; régler ma carte amd ; radeon lente
mots: amd radeon vulkan rocm rx
voir: carte-graphique economie-vram
Vulkan et ROCm sont deux façons de faire calculer une carte AMD.
Pourquoi: Toutes les cartes ne sont pas compatibles avec ROCm. Vulkan marche avec toutes les Radeon récentes.
Comment: Laisse « Automatique » pour commencer. | Si la carte n'est pas utilisée, choisis « Vulkan ». | Appuie sur « Appliquer et redémarrer le moteur ».
Exemple: RX 6800 XT sous Windows : Vulkan. RX 7900 XTX sous Windows : ROCm.

## economie-vram | Économiser la mémoire de la carte
reglages: gpu-memory-saver
questions: économiser la vram ; pas assez de vram ; carte graphique pleine
mots: vram mémoire carte économie contexte 8 bits
voir: carte-graphique contexte memoire-insuffisante
Cochée, cette option range la conversation de façon plus compacte dans la carte.
Pourquoi: Un modèle plus gros ou une conversation plus longue tient alors dans la carte.
Comment: Coche « Économiser la mémoire de la carte ». | Appuie sur « Appliquer et redémarrer le moteur ».
Exemple: Une carte de 8 Go pleine avec qwen3:8b peut retrouver un peu d'air.
Conseil: La perte de précision est en général très faible. Décoche si les réponses te semblent moins bonnes.

## mesurer-vitesse | Mesurer la vitesse de l'IA
montre: #benchmark
questions: mesurer la vitesse ; benchmark ; tokens par seconde ; mon ia est lente
mots: vitesse performance mesure tokens seconde
voir: atlas-lent carte-graphique
Atlas fait écrire un court texte au modèle et mesure sa vitesse en tokens par seconde.
Comment: Choisis le modèle dans le chat. | Ouvre « Diagnostics & modèles ». | Appuie sur « Mesurer le modèle sélectionné ».
Exemple: 5 tokens par seconde suivent à peu près une lecture tranquille. Au-delà de 20, la réponse paraît rapide.
Conseil: Mesure deux fois : la première inclut le chargement du modèle.

## installer-par-nom | Installer un modèle précis
reglages: download-model
questions: installer un modèle par son nom ; télécharger qwen
mots: télécharger modèle liste taille
voir: catalogue
Cette liste sert à télécharger directement un modèle que tu connais.
Comment: Ouvre « Diagnostics & modèles », partie « Installer un modèle local ». | Choisis le modèle dans la liste. | Appuie sur « Télécharger le modèle ».
Exemple: qwen2.5-coder:7b (4,7 Go) pour programmer.
Conseil: Le « Catalogue IA » est plus simple : il dit aussi ce qui tient dans ton PC.

## contexte | Contexte maximal
reglages: num-ctx
valeur: contexte
questions: à quoi sert le contexte ; atlas oublie le début de la conversation ; augmenter le contexte ; num_ctx ; exceeds the available context size ; erreur 4096 tokens ; le contexte est plein
mots: contexte tokens mémoire longueur oublie fenêtre
voir: reponse-maximale economie-vram
Le contexte est la quantité de texte que le modèle garde sous les yeux : la conversation, tes fichiers et sa réponse.
Pourquoi: Trop petit, il oublie le début d'une longue discussion. Trop grand, il remplit la mémoire et ralentit.
Comment: Ouvre « Diagnostics & modèles », partie « Capacité de génération ». | Garde « Automatique », ou choisis une valeur. Une IA qui tient sur ta carte graphique a au moins 8 192 tokens. | Reviens à « Automatique » si Atlas devient lent.
Exemple: 4 096 tokens font environ 2 900 mots. 16 384 conviennent à un gros fichier joint.
Conseil: Si la mémoire est pleine, Atlas réduit le contexte de lui-même pendant 30 minutes. Ce réglage revient à « Automatique » quand tu redémarres Atlas.

## reponse-maximale | Réponse maximale
reglages: num-predict
questions: réponse coupée ; pause pendant une longue réponse ; il manque un morceau de la réponse ; la réponse s'arrête au milieu ; réponse plus longue ; écrire un programme de plusieurs milliers de lignes ; arrêter une réponse trop longue
mots: longueur réponse limite coupée tokens
voir: contexte style-reponse
C'est la longueur d'un morceau de réponse. L'IA reprend ensuite son texte là où il s'est coupé, jusqu'à la fin.
Pourquoi: Une réponse peut ainsi dépasser le contexte et faire des milliers de lignes. Quand le contexte est plein, l'IA relit ta demande, le plan de ce qu'elle a écrit et la fin de son texte : une courte pause est normale, et la ligne sous la réponse le dit.
Comment: Ouvre « Diagnostics & modèles », partie « Capacité de génération ». | Augmente la valeur pour des morceaux plus longs. | Pour arrêter une réponse trop longue, appuie sur le bouton d'arrêt du chat : ce qui est écrit est gardé.
Exemple: 4 096 tokens pour un long programme, « Automatique » pour le reste.
Conseil: Atlas relance l'IA si elle s'arrête au milieu d'un code, et coupe la répétition si elle tourne en rond : une remarque le dit alors à la fin. Pour des réponses plus courtes, change plutôt le « Style ». Ce réglage revient à « Automatique » au redémarrage.
