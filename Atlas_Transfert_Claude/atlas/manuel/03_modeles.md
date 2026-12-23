# Modèles et moteur local
ouvre: settings-open
fenetre: settings-dialog

## catalogue | Choisir et installer une IA locale
ouvre: catalogue-open
fenetre: catalogue-dialog
montre: #catalogue-general
valeur: materiel
questions: quelle ia pour mon pc ; quel modèle installer sur mon pc ; installer une ia ; télécharger un modèle ; quelle ia choisir
mots: catalogue modèle qwen gpt-oss installer télécharger
voir: mes-ia modele-chat carte-graphique memoire-insuffisante
Le catalogue liste les IA qui peuvent tourner sur ton PC et indique lesquelles tiennent dans ta mémoire.
Pourquoi: Un modèle trop gros est très lent ou refuse de démarrer. Le conseil d'Atlas tient compte de ta mémoire et de ta place libre.
Comment: Ouvre « Catalogue IA locales ». | Appuie sur « Installer le généraliste conseillé », ou « le codeur conseillé » pour programmer. Tu peux aussi appuyer sur la disquette d'une IA de la liste. | Atlas démarre le moteur s'il est arrêté, télécharge, puis pose une question à l'IA pour vérifier qu'elle répond.
Exemple: 8 Go de mémoire : qwen3:1.7b ou qwen2.5:3b. 16 Go : qwen3:4b ou qwen3:8b. Carte de 16 Go : qwen3:14b.
Conseil: Compte un peu plus de place sur le disque que la taille affichée. La nouvelle IA est choisie dans le chat dès qu'elle a répondu à la question d'essai.

## mes-ia | Mes IA installées
ouvre: installed-open
fenetre: installed-dialog
montre: #installed-list
questions: voir mes ia installées ; plusieurs ia sur mon pc ; combien de place prennent les ia ; quelle ia est chargée ; installer plusieurs modèles ; à quoi sert la disquette ; tester une ia ; vérifier qu'une ia marche
mots: installées tester essai liste taille disque place chargée mémoire disquette plusieurs
voir: supprimer-ia catalogue modele-chat economie-vram
Cette page montre les IA présentes sur ton PC, la place que prend chacune et celle qui est en mémoire.
Pourquoi: Tu peux garder plusieurs IA, par exemple une pour discuter et une pour le code. Elles prennent de la place sur le disque, mais une IA qui ne sert pas ne ralentit pas ton PC.
Comment: Ouvre « Mes IA installées ». | « Utiliser » choisit cette IA pour le chat. | La disquette verte installe une autre IA, l'essaie, puis la choisit dans le chat. | « Tester » pose une question à une IA et mesure sa vitesse. | La poubelle rouge supprime une IA, après une question.
Exemple: « Essai réussi · 38 tokens/s » : cette IA a vraiment répondu, à cette vitesse. « En mémoire · 100 % GPU » : elle est chargée dans la carte graphique et répond vite.
Conseil: Si la mémoire manque quand tu changes d'IA, le moteur décharge l'ancienne tout seul : la première réponse est plus lente. Au redémarrage, Atlas revient à « Automatique ».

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
Conseil: Le « Catalogue IA locales » est plus simple : il dit aussi ce qui tient dans ton PC.

## contexte | Contexte maximal
reglages: num-ctx
valeur: contexte
questions: à quoi sert le contexte ; atlas oublie le début de la conversation ; augmenter le contexte ; num_ctx
mots: contexte tokens mémoire longueur oublie fenêtre
voir: reponse-maximale economie-vram
Le contexte est la quantité de texte que le modèle garde sous les yeux : la conversation, tes fichiers et sa réponse.
Pourquoi: Trop petit, il oublie le début d'une longue discussion. Trop grand, il remplit la mémoire et ralentit.
Comment: Ouvre « Diagnostics & modèles », partie « Capacité de génération ». | Garde « Automatique », ou choisis une valeur. | Reviens à « Automatique » si Atlas devient lent.
Exemple: 4 096 tokens font environ 2 900 mots. 16 384 conviennent à un gros fichier joint.
Conseil: Ce réglage revient à « Automatique » quand tu redémarres Atlas.

## reponse-maximale | Réponse maximale
reglages: num-predict
questions: réponse coupée ; la réponse s'arrête au milieu ; réponse plus longue
mots: longueur réponse limite coupée tokens
voir: contexte style-reponse
C'est la longueur maximale d'une réponse avant qu'Atlas ne demande la suite au modèle.
Comment: Ouvre « Diagnostics & modèles », partie « Capacité de génération ». | Augmente la valeur si tes réponses longues sont coupées.
Exemple: 4 096 tokens pour un long programme, « Automatique » pour le reste.
Conseil: Pour des réponses plus courtes, change plutôt le « Style ». Ce réglage revient à « Automatique » au redémarrage.
