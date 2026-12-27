# Intelligence évolutive
ouvre: evotab:acee
fenetre: ev8-dialog

## ia-se-developpe | Comment ton IA se développe, et comment t'en rendre compte
ouvre: evotab:progres
montre: #ev8-tab-progres section.panel
questions: comment mon ia se développe ; est-ce que mon ia progresse ; comment savoir si l'ia apprend ; mon ia crée des neurones ; voir les nouveaux neurones ; l'ia évolue seule ; est-ce que les nouveaux neurones servent ; relier les réseaux entre eux ; auto évolution
mots: progrès développement évolution neurones liaison relier interconnexion grandir apprendre score examen seule autonome
voir: calcul-reconnu exercices-inventes entrainer-morceaux neural-live dnge-anre retiens-le creations
Ton IA avance de trois façons, et « Ses progrès » montre ce qui a vraiment été mesuré.
Pourquoi: Une IA ne grandit pas parce qu'on lui parle. Elle grandit quand quelque chose de nouveau est créé, passe un examen et est gardé.
Comment: Ses petits réseaux : ils naissent, gagnent des neurones et passent un examen. Un changement n'est gardé que si la note ne baisse pas. | Ses liaisons : un réseau peut s'appuyer sur ce qu'un autre a appris. Il en reçoit une copie, qu'il adapte ; l'autre ne change pas. | L'IA qui te parle : elle apprend tes corrections et tes notes pendant un entraînement. Elle ne change pas entre deux entraînements. | Sa façon de t'écouter : elle relit plus de la discussion, consulte le manuel et réfléchit seule quand la question est difficile. | Pour le voir : ouvre « Laboratoire IA », puis « Ses progrès ». Compare « Score au départ » et « Score aujourd'hui ». | Dans Atlas Neural Live, le cadre en haut à gauche compte les nouveaux neurones. Ils brillent en doré pendant 24 heures. Un trait doré entre deux réseaux est une liaison. Clique sur un réseau de la liste pour lire sa note et la machine qui l'a entraîné.
Exemple: « Nombres hexadécimaux : 8 % au départ, 95 % aujourd'hui, 96 neurones puis 160 » veut dire que ce réseau a grandi et réussit mieux.
Conseil: Un réseau est en service dès qu'il a réussi son examen, mais la plupart servent à progresser sur des exercices, pas à te répondre. Trois sortes te servent directement : celui qui reconnaît tes calculs dans le chat, les Réflexes, et celui qui choisit la machine. Ils ne rendent pas l'IA du chat plus savante. Pour elle, regarde « Versions de l'IA du chat entraînées » et « À côté, selon toi ».

## exercices-inventes | Elle s'invente des exercices et se règle seule
ouvre: evotab:progres
montre: #ev8-tab-progres section.panel:nth-of-type(3)
questions: exercices inventés ; atlas invente ses exercices ; auto-réglage ; atlas s'optimise tout seul ; quelle machine pour quelle tâche
mots: inventer exercice niveau autonome réglage optimiser vitesse machines répartir
voir: ia-se-developpe parc-reseaux limites-guardian
Quand elle réussit ses exercices, elle en crée de plus difficiles, dans cinq matières : calcul, code, électronique, texte et bases de numération.
Comment: Active l'intelligence évolutive en mode « Évolution permanente ». | Atlas essaie plusieurs réglages de calcul sur ce PC et garde le plus rapide. Il recommence si le matériel change. | Il crée un réseau, l'agrandit et le relie aux autres en priorité, puis s'invente un exercice du niveau suivant. | Avec au moins deux appareils reliés et 150 mesures, un réseau apprend quelle machine confier à quelle tâche.
Exemple: Un PC portable lent sur les gros calculs en reçoit moins, sans réglage de ta part.
Conseil: Le réseau des machines n'est utilisé que s'il fait mieux que la règle simple. Sinon, Atlas garde la règle simple.

## evolutive-mode | Les modes de l'intelligence évolutive
reglages: ev8-mode
questions: à quoi sert l'intelligence évolutive ; quel mode choisir ; mode strict ; mode classique ; indépendance stricte
mots: acee dnge anre guardian mode élève hybride observation autonomie
voir: acee dnge-anre limites-guardian
Un second système, à côté du modèle de langage, apprend et cherche tout seul. Il est expérimental.
Comment: Ouvre « Laboratoire IA », puis « Intelligence cognitive — ACEE », pour choisir le mode avant d'activer. | « Observation » : il regarde sans intervenir. | « Élève » : il étudie avec tes modèles locaux. | « Hybride » : il vérifie les réponses du chat. | « Autonomie partielle » : il répond seul dans ce qu'il maîtrise. | « Recherche » et « Évolution permanente » : il crée de petits réseaux. | Appuie sur « Activer ».
Exemple: Pour essayer sans rien changer au chat, prends « Observation ».
Conseil: « Indépendance stricte » coupe tous les modèles de langage, le chat aussi. « Revenir au mode classique » arrête tout. Le grand bouton « Activer l'intelligence évolutive ATLAS » du « Laboratoire IA », lui, démarre tout de suite.

## evolutive-urgence | Pause et arrêt d'urgence
montre: #ev8-emergency
questions: arrêter l'intelligence évolutive ; arrêt d'urgence ; mettre en pause ; réarmer guardian
mots: stop pause urgence arrêter réarmer
voir: limites-guardian evolutive-mode
Ces boutons arrêtent les moteurs qui travaillent en arrière-plan.
Comment: « Pause » suspend, « Reprendre » relance. | « Revenir au mode classique » arrête proprement. | « ARRÊT D'URGENCE » coupe tout de suite. | Après une urgence, appuie sur « Réarmer Guardian » avant de réactiver.
Exemple: Ton PC souffle fort pendant que tu travailles : appuie sur « Pause ».

## acee | ACEE : raisonner sans modèle de langage
ouvre: evotab:acee
montre: #ev8-tab-acee input[placeholder^="Ex."]
questions: c'est quoi acee ; parler à acee ; observer mes conversations
mots: acee cognitif raisonnement faits règles curiosité
voir: evolutive-mode dnge-anre
ACEE apprend des faits et des règles, puis raisonne sans modèle de langage : calcul, suites, logique, comparaison.
Comment: Ouvre « Intelligence cognitive — ACEE ». | Dans « Parler à ACEE », écris une phrase simple. | « Demander » pose la question, « Enseigner » ajoute le fait.
Exemple: Enseigne « les chats sont des mammifères », puis demande « est-ce que le chat est un mammifère ? ».
Conseil: Il n'observe tes conversations que si tu coches la case prévue, et masque les données sensibles.

## dnge-anre | DNGE et ANRE : créer des réseaux
ouvre: evotab:anre
montre: #ev8-tab-anre .memory-toggle
questions: c'est quoi dnge ; c'est quoi anre ; pytorch absent dans la croissance neuronale ; pytorch ne démarre pas ; accepter une expérience ; préautoriser les expériences
mots: dnge anre réseau neuronal architecture recherche expérience pytorch
voir: evolutive-mode limites-guardian poids-prepares
DNGE fait grandir de petits réseaux neuronaux et les relie entre eux. ANRE invente et compare de nouvelles architectures.
Comment: Ouvre « Croissance neuronale — DNGE » ou « Recherche neuronale — ANRE ». | Accepte ou refuse les expériences proposées. | Coche « Préautoriser les expériences courtes » pour qu'elles démarrent seules. | DNGE a trois façons d'agrandir : « élargir » ajoute des neurones à une couche, « approfondir » ajoute une couche, « relier » ajoute ce qu'un autre réseau a appris. | Un essai qui n'aide pas est rejeté. Après quatre essais sans progrès, ce réseau se repose et laisse la place aux autres. | Dans DNGE, « Restaurer » remet un ancien réseau.
Exemple: La case « PyTorch » montre la version installée, comme « 2.16.0+cpu ». « +cpu » veut dire version processeur : elle suffit pour ces petits réseaux.
Conseil: Si « PyTorch absent » s'affiche, appuie sur « Vérifier & réparer ». « PyTorch ne démarre pas » veut dire qu'il est installé mais que Windows refuse un de ses fichiers : la raison est écrite dessous. Atlas agrandit tant que la mémoire libre le permet : plus ton PC en a, plus ses réseaux peuvent grandir. Ces réseaux sont petits et spécialisés. Ils ne remplacent pas l'IA du chat.

## limites-guardian | Guardian : protéger le PC
ouvre: evotab:guardian
montre: #ev8-tab-guardian .evo-limits
questions: limiter le processeur ; limiter la température ; mon pc chauffe ; pause sur batterie ; limiter la mémoire des moteurs ; autoriser le gpu dans guardian
mots: guardian limite température batterie cpu ram gpu chauffe protection budget
voir: evolutive-urgence charge-pc
Guardian surveille ton PC et ralentit, suspend ou arrête les moteurs évolutifs qui dépassent tes limites.
Comment: Ouvre « Protection — Guardian ». | « Budget CPU » : 40 % au départ. | « Threads » : 0 veut dire la moitié des cœurs. « RAM maximum » : 0 veut dire 25 %. | Réserves : 2 Gio de mémoire pour Windows et 10 Gio de disque. | Températures : pause à 85 °C et arrêt à 95 °C pour le processeur, 80 et 90 °C pour la carte. | « Autoriser le GPU » est décoché au départ. | Pauses : sur batterie, sous 40 % de batterie, ou pendant que tu utilises Atlas. | Appuie sur « Appliquer les limites ».
Exemple: PC portable qui chauffe : budget CPU à 20 %, pause à 75 °C.
Conseil: Windows ne donne pas toujours la température du processeur : « non mesurable » s'affiche alors.

## rapport-jour | Le rapport du jour
ouvre: evotab:report
montre: .evo-tabs
questions: qu'a appris atlas aujourd'hui ; rapport d'évolution
mots: rapport jour bilan résumé
voir: acee dnge-anre
Le rapport résume ce que les moteurs ont appris, créé et rejeté dans la journée.
Comment: Ouvre l'intelligence évolutive. | Appuie sur « Rapport du jour ». | Change la date pour voir un autre jour.
Exemple: « 0 réseau créé » est normal si le mode ne lance pas DNGE.
