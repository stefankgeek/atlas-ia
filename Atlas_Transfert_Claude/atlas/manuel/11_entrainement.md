# Modèle Atlas et entraînement
ouvre: brain-open
fenetre: brain-dialog

## modele-atlas | Installer le modèle Atlas
reglages: brain-variant brain-force
questions: installer le modèle atlas ; quelle variante choisir ; dense ou moe ; forcer l'installation
mots: variante mini light medium large moe dense forcer
voir: catalogue entrainer-memoire
C'est un modèle Qwen3 avec l'identité d'Atlas. C'est lui que tu peux entraîner.
Comment: Ouvre « Atlas-MoE & évolution ». | Laisse « Automatique selon le matériel ». | Appuie sur « Installer le modèle Atlas ».
Exemple: « mini » (1,4 Go) marche presque partout ; « medium » (5,2 Go) demande une bonne carte ou beaucoup de mémoire.
Conseil: « Forcer » installe un modèle trop gros pour ta mémoire libre. Il marchera peut-être, mais lentement.

## enseigner-correction | Enseigner une correction
reglages: feedback-question feedback-answer
saisie: feedback-question=Quelle est la capitale de l'Australie ? ; feedback-answer=Canberra
questions: corriger atlas ; atlas s'est trompé ; apprendre la bonne réponse
mots: correction erreur exemple validé
voir: corriger-atlas entrainer-memoire ajouter-note
Tu donnes une question et la bonne réponse. Atlas s'en sert tout de suite, puis à l'entraînement.
Comment: Écris la question. | Écris la réponse que tu as vérifiée. | Appuie sur « Enseigner cette correction ».
Exemple: « Quelle est la capitale de l'Australie ? » Réponse : Canberra.
Conseil: Il faut au moins 20 exemples d'entraînement et 5 de validation pour entraîner le modèle. Chaque correction devient aussi un exercice dans « Erreurs corrigées ».

## entrainer-memoire | Entraîner avec ma mémoire
reglages: mt-target
questions: entraîner mon modèle ; à quoi sert l'entraînement ; où entraîner ; entraîner sans carte graphique ; combien de temps dure l'entraînement
mots: entraînement lora poids mémoire machine gpu cpu
voir: entrainer-morceaux entrainement-limites versions-modele examen-passer poids-prepares
L'entraînement modifie vraiment le modèle avec tes souvenirs, tes notes et tes corrections.
Pourquoi: La mémoire est relue à chaque question ; l'entraînement, lui, change ce que le modèle sait.
Comment: Ouvre « Atlas-MoE & évolution ». | Décoche les sources que tu ne veux pas lui apprendre. | Laisse « Où entraîner » sur « Automatique ». | Appuie sur « Entraîner avec ma mémoire ».
Exemple: « Automatique » prend d'abord une carte compatible, puis une machine reliée, puis ce PC, morceau par morceau.
Conseil: Branche le PC sur le secteur. Sans grosse carte, c'est possible aussi, plus lentement : voir « Entraîner une grande IA sans grosse carte ».

## entrainer-morceaux | Entraîner une grande IA sans grosse carte
reglages: mt-target
questions: entraîner une grande ia ; entraîner sans grosse carte graphique ; entraîner avec une carte amd ; entraîner avec le ssd ; entraîner sur une machine nvidia ; pas assez de vram pour entraîner
mots: morceau couche ssd disque ram carte amd nvidia moe grande vram entraîner lent
voir: entrainer-memoire versions-modele inscrire-machine bits-ia ia-se-developpe
Atlas lit le fichier de ton IA couche par couche depuis le disque. Elle n'a jamais besoin de tenir en entier en mémoire.
Pourquoi: L'IA que tu utilises peut apprendre, même si elle est plus grande que ta carte graphique. Rien de plus n'est téléchargé.
Comment: Installe les modules d'entraînement une fois. | Dans « Où entraîner », laisse « Automatique » ou choisis « Ce PC, morceau par morceau ». | Appuie sur « Entraîner avec ma mémoire ». Le journal annonce la durée la plus longue possible après les deux premières couches. | Continue à te servir d'Atlas : l'entraînement laisse la place aux autres programmes. | À la fin, l'ancienne et la nouvelle version passent le même examen sur ce PC. La nouvelle n'est gardée que si elle fait mieux et n'a rien oublié.
Exemple: Une machine reliée a une carte NVIDIA et la même IA installée : inscris-la dans « Réseau de calcul » en autorisant l'entraînement. Elle calcule, ton PC fait passer l'examen.
Conseil: Pendant qu'elle apprend, l'IA revoit aussi des questions générales, pour ne pas oublier ce qu'elle savait. L'examen en pose d'autres : une seule réponse perdue, et la version est refusée. Garde libre sur le disque deux fois la taille de l'IA. Pour l'instant, seules les IA de la famille Qwen, dont celles d'Atlas, peuvent apprendre ainsi. Ce sont les dernières couches qui apprennent, autant que ta mémoire le permet.

## poids-prepares | Préparer les poids et les modules
reglages: evolution-base
montre: #mt-prepare
questions: préparer les poids ; installer les modules d'entraînement ; checkpoint ; base neuronale
mots: poids checkpoint hugging face pytorch modules base
voir: entrainer-memoire verifier-reparer
Pour entraîner, il faut des modules de calcul. Les poids complets, eux, ne servent qu'à l'entraînement sur une carte graphique compatible.
Comment: Appuie sur « Installer les modules d'entraînement ». Cela suffit pour l'entraînement morceau par morceau. | Avec une carte compatible, appuie sur « Préparer les poids « mini » » (environ 4 Go). | Laisse « Base neuronale » sur « Automatique ».
Exemple: Pour une autre taille, lance PREPARER_NEURONAL.bat dans le dossier d'Atlas.

## evolution-auto | L'entraînement automatique
reglages: evolution-enabled evolution-activate evolution-projects evolution-min evolution-hours
questions: réentraîner automatiquement ; entraînement automatique ; intervalle entre deux entraînements
mots: automatique cycle intervalle exemples activer candidat
voir: entrainement-limites versions-modele
Atlas peut se réentraîner seul quand il est inactif et que tu as ajouté assez d'exemples.
Comment: Coche « Réentraîner automatiquement ». | « Nouveaux exemples avant un cycle » : 10 au départ. | « Intervalle minimal » : 24 heures au départ. | « Activer automatiquement les candidats » met en service une version qui a réussi ses tests. | « Retenir les projets » garde les projets réussis du Studio en mémoire. | Appuie sur « Enregistrer le programme ».
Exemple: 20 nouveaux exemples et 72 heures pour un entraînement de temps en temps.

## entrainement-limites | Étapes, exemples et progrès minimal
reglages: evolution-steps evolution-examples evolution-gain
questions: combien d'étapes d'entraînement ; progrès minimal ; entraînement trop long ; version refusée
mots: étapes exemples gain progrès limite pourcentage
voir: evolution-auto versions-modele
Ces trois nombres fixent la durée et l'exigence de l'entraînement.
Comment: « Étapes » : 40 au départ, de 10 à 1 000. Plus il y en a, plus c'est long. Morceau par morceau, c'est un minimum : Atlas continue tant que l'IA progresse, jusqu'à dix fois plus, puis garde sa meilleure version. | « Exemples » : 256 au départ, de 32 à 2 000. | « Progrès minimal » : 2 % au départ. En dessous, la nouvelle version est refusée. | Appuie sur « Enregistrer le programme ».
Exemple: 100 étapes et 512 exemples si tu as beaucoup de notes et une bonne carte.
Conseil: Trop d'étapes font apprendre par cœur. Augmente peu à peu et compare avec un examen.

## versions-modele | Les versions du modèle
montre: #evolution-active-model
questions: revenir à l'ancien modèle ; annuler un entraînement ; essayer une version refusée ; essayer quand même
mots: version revenir retour base activer refusée
voir: entrainement-limites examen-passer
Chaque entraînement crée une version. Tu peux en changer ou revenir au modèle d'origine.
Comment: Ouvre « Atlas-MoE & évolution », partie « Versions du modèle Atlas ». | Active une version de la liste. | « Revenir au modèle de base » annule tous les entraînements actifs.
Exemple: « Essayer quand même » met une version refusée en service jusqu'à la fermeture d'Atlas.
Conseil: Une version apprise pèse autant que l'IA. Atlas garde les deux dernières prêtes et refait les autres à la demande, en quelques minutes. L'IA d'origine n'est jamais modifiée.
