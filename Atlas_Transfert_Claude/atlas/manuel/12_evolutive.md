# Intelligence évolutive
ouvre: evotab:acee
fenetre: ev8-dialog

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
questions: c'est quoi dnge ; c'est quoi anre ; accepter une expérience ; préautoriser les expériences
mots: dnge anre réseau neuronal architecture recherche expérience pytorch
voir: evolutive-mode limites-guardian poids-prepares
DNGE fait grandir de petits réseaux neuronaux. ANRE invente et compare de nouvelles architectures.
Comment: Ouvre « Croissance neuronale — DNGE » ou « Recherche neuronale — ANRE ». | Accepte ou refuse les expériences proposées. | Coche « Préautoriser les expériences courtes » pour qu'elles démarrent seules. | Dans DNGE, « Restaurer » remet un ancien réseau.
Exemple: Si « PyTorch absent » s'affiche, installe-le depuis « Vérifier & réparer ».
Conseil: Ces réseaux sont petits et spécialisés. Ils ne remplacent pas l'IA du chat.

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
