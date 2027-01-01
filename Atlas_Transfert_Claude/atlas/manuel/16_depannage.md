# Dépannage
ouvre: diag-open
fenetre: diag-dialog

## aucun-modele | « Aucun modèle » ou Atlas ne répond pas
montre: #diag-list
questions: aucun modèle ; atlas ne répond pas ; moteur non connecté ; aucune ia installée
mots: aucun modèle réponse vide déconnecté
voir: diagnostic-moteur verifier-reparer catalogue
Atlas n'a pas d'IA installée, ou son moteur n'est pas démarré.
Comment: Ouvre « Vérifier & réparer ». | Dans « Moteur des IA », appuie sur « Réparer automatiquement ». | Installe une IA si la ligne « IA locale » le demande. | Attends la fin du téléchargement, puis réessaie.
Exemple: Juste après le démarrage, attends quelques secondes : le moteur se lance.

## diagnostic-moteur | Contrôler et réparer le moteur des IA
montre: #engine-report
questions: réparer le moteur ; le moteur ne répond pas ; ollama ne marche pas ; une ia installée ne répond pas ; réparer automatiquement
mots: moteur ollama diagnostic réparer port journal internet proxy
voir: moteur-ollama telechargement-bloque verifier-reparer
Atlas interroge vraiment le moteur, puis te dit ce qui marche et ce qui bloque.
Pourquoi: Une IA peut être bien installée et rester muette parce que son moteur est arrêté ou figé.
Comment: Ouvre « Vérifier & réparer ». | Lis les lignes de « Moteur des IA ». | Appuie sur « Réparer automatiquement ». | Attends la fin : Atlas refait les contrôles tout seul.
Exemple: « Internet : le serveur des IA ne répond pas » : impossible de télécharger, mais les IA déjà installées marchent.
Conseil: La réparation installe Ollama s'il manque, relance un moteur figé et reprend un téléchargement interrompu. Tes IA et tes conversations ne sont pas touchées.

## atlas-lent | Atlas est lent
ouvre: settings-open
montre: #gpu-placement
questions: atlas est lent ; accélérer atlas ; réponses trop lentes ; ça rame
mots: lent lenteur vitesse accélérer rapide ram
voir: carte-graphique mesurer-vitesse catalogue contexte windows-fluide
La cause la plus fréquente est un modèle trop gros pour la carte graphique.
Comment: Regarde la jauge VRAM, puis « Carte graphique » dans « Diagnostics & modèles ». | Si une part tourne sur le processeur, installe un modèle plus petit. | Remets « Contexte maximal » sur « Automatique ». | Décoche « Réflexion » dans le chat. | Ferme les jeux et les programmes lourds.
Exemple: Passer de qwen3:14b à qwen3:8b sur une carte de 8 Go change tout.
Conseil: Pour une question difficile, essaie une IA en ligne gratuite : ton PC ne travaille presque pas. Si c'est Windows qui rame, lis « Garder Windows fluide ».

## memoire-insuffisante | Mémoire insuffisante
ouvre: catalogue-open
montre: #catalogue-hardware
questions: mémoire insuffisante ; strata.exe ; vmmem ; out of memory ; failed to allocate ; vulkan ; erreur http 500 ; pas assez de ram ; le modèle ne se charge pas ; cuda out of memory
mots: mémoire insuffisante oom ram vram erreur
voir: catalogue economie-vram contexte
Le modèle demande plus de mémoire que ton PC n'en a de libre.
Pourquoi: Un jeu, un autre moteur d'IA ou Docker (vmmem) occupe parfois la mémoire. Atlas mesure la place libre, réduit le contexte, puis partage l'IA avec le processeur. Une ligne sous la réponse le dit et nomme ces programmes.
Comment: Ferme les programmes lourds. | Installe un modèle plus petit depuis le « Catalogue IA ». | Coche « Économiser la mémoire de la carte ». | Réduis le contexte.
Exemple: Avec 8 Go de mémoire, reste sous 3 Go de modèle.
Conseil: Atlas garde les réglages réduits 30 minutes. Pour les oublier plus vite, ferme le programme gourmand et redémarre Atlas.

## port-occupe | « Port 11435 occupé »
ouvre: settings-open
montre: #engine-message
questions: port occupé ; port 11435 occupé ; un autre programme utilise le port
mots: port occupé 11435 conflit
voir: moteur-ollama ports-reseau
Un autre programme, souvent un ancien moteur d'Atlas, utilise déjà la place du moteur.
Comment: Ferme toutes les fenêtres d'Atlas et de NOEUD_ATLAS.bat. | Rouvre Atlas : il arrête son ancien moteur tout seul. | Si le message revient, redémarre le PC.
Exemple: Un même PC ne peut pas être à la fois ton Atlas principal et un nœud.

## telechargement-bloque | Un téléchargement échoue
ouvre: catalogue-open
montre: #catalogue-progress
questions: téléchargement bloqué ; téléchargement échoué ; plus de place sur le disque ; installation interrompue ; annuler un téléchargement ; reprendre un téléchargement ; certificat de sécurité refusé ; CERTIFICATE_VERIFY_FAILED
mots: téléchargement échec annuler reprendre espace disque internet interrompu certificat sécurité ssl date heure
voir: diagnostic-moteur catalogue supprimer-ia
La connexion a coupé, ou il manque de la place sur le disque. Atlas essaie de reprendre tout seul là où il en était, même si tu l'as fermé entre-temps.
Comment: Vérifie la place libre : il faut un peu plus que la taille du modèle. | Vérifie ta connexion. | Appuie sur « Reprendre » : la partie déjà reçue est gardée. | « Annuler » arrête le téléchargement et abandonne cette partie. | « Windows ne reconnaît pas le certificat de sécurité du site » : règle la date et l'heure du PC, puis réessaie. Un antivirus ou le réseau d'une entreprise peut aussi en être la cause.
Exemple: « 1,2 sur 5,2 Go · 26 Mo/s · reste environ 3 min » : quantité reçue, vitesse et temps restant. Ce modèle demande environ 8 Go libres.
Conseil: « Échec : … téléchargée, mais elle ne répond pas » : le fichier est là, mais l'essai a échoué. Lis la raison, puis réessaie avec « Tester » dans « Mes IA installées ».

## maj-annulee | Une mise à jour a été annulée
montre: #diag-state
questions: mise à jour annulée ; la mise à jour échoue ; revenir à l'ancienne version ; atlas ne s'ouvre plus après une mise à jour
mots: mise à jour annulée échec retour version
voir: mises-a-jour une-seule-fenetre verifier-reparer
Après une mise à jour, Atlas vérifie l'essentiel : il démarre, protège l'accès, garde tes conversations et saura se remettre à jour. S'il trouve un problème, il remet l'ancienne version, et tes données restent intactes.
Comment: Lis la raison affichée en haut d'Atlas. | Si un fichier est utilisé par un autre programme, redémarre le PC, ouvre Atlas, puis réponds « Oui ». | Si l'erreur revient, garde ta version et attends la suivante. | Si Atlas ne s'ouvre plus du tout, télécharge le dernier Atlas-IA-Setup sur GitHub et lance-le dans le même dossier : il remet le programme en place et garde tes données. | Le détail est dans le fichier atlas-bureau.log, dans le dossier d'Atlas.
Exemple: Un antivirus qui bloque un fichier peut faire échouer une mise à jour.

## micro-refuse | Le micro ne marche pas
ouvre: diag-open
montre: #diag-list
questions: micro refusé ; le micro ne marche pas ; aucune parole reconnue
mots: micro autorisation windows dictée
voir: dicter
Windows bloque le micro, ou la dictée n'est pas installée.
Comment: Dans Windows, ouvre Paramètres, « Confidentialité et sécurité », « Microphone ». | Autorise les applications de bureau à l'utiliser. | Dans Atlas, vérifie que « Dictée vocale locale » est installée.
Exemple: Si la dictée est en orange dans « Vérifier & réparer », appuie sur « Réparer ». « Aucune parole reconnue » : vérifie que le bon micro est choisi dans Windows.

## noeud-refuse | Un autre PC refuse la connexion
ouvre: cluster-open
montre: #node-refresh
questions: nœud injoignable ; certificat différent ; authentification refusée ; l'autre pc ne répond pas
mots: nœud connexion refusée certificat empreinte pare-feu
voir: inscrire-machine ports-reseau adresse-ip
L'adresse, le secret ou l'empreinte ne correspond pas, ou le pare-feu bloque.
Comment: Vérifie que NOEUD_ATLAS.bat est ouvert sur l'autre PC. | Compare l'adresse IP : la box l'a peut-être changée. | Recopie l'identifiant, le secret et l'empreinte. | Autorise le port 9443 dans le pare-feu de l'autre PC.
Exemple: « Certificat différent » : l'identité a changé. Compare l'empreinte sur l'écran de l'autre PC avant de le réinscrire.

## journal | Lire le journal de réparation
montre: #diag-log
questions: où est le journal ; voir les erreurs ; fichier log
mots: journal log erreur détail
voir: journaux-erreurs activite verifier-reparer dossier-donnees
Le journal garde le détail des réparations. Il aide à comprendre une erreur.
Comment: Ouvre « Vérifier & réparer », partie « Journal de réparation ». | Si la fenêtre d'Atlas ne s'ouvre pas, lis atlas-bureau.log. | Pour les autres erreurs, ouvre « Journaux ». | Pour suivre Atlas en direct, ouvre « Activité en direct ».
Exemple: Avant de partager un journal, relis-le : il peut contenir le nom de ton compte Windows.
