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
voir: entrainer-memoire ajouter-note
Tu donnes une question et la bonne réponse. Atlas s'en sert tout de suite, puis à l'entraînement.
Comment: Écris la question. | Écris la réponse que tu as vérifiée. | Appuie sur « Enseigner cette correction ».
Exemple: « Quelle est la capitale de l'Australie ? » Réponse : Canberra.
Conseil: Il faut au moins 20 exemples d'entraînement et 5 de validation pour entraîner le modèle.

## entrainer-memoire | Entraîner avec ma mémoire
reglages: mt-target
questions: entraîner mon modèle ; à quoi sert l'entraînement ; où entraîner ; entraîner sans carte graphique ; combien de temps dure l'entraînement
mots: entraînement lora poids mémoire machine gpu cpu
voir: entrainement-limites versions-modele examen-passer poids-prepares
L'entraînement modifie vraiment le modèle avec tes souvenirs, tes notes et tes corrections.
Pourquoi: La mémoire est relue à chaque question ; l'entraînement, lui, change ce que le modèle sait.
Comment: Ouvre « Atlas-MoE & évolution ». | Décoche les sources que tu ne veux pas lui apprendre. | Laisse « Où entraîner » sur « Automatique ». | Appuie sur « Entraîner avec ma mémoire ».
Exemple: Avec une carte compatible, c'est assez rapide. Sur le processeur, compte environ une heure pour « mini » sur 8 cœurs.
Conseil: Branche le PC sur le secteur. Sans carte compatible, seuls « mini » et « light » sont possibles, avec 16 ou 32 Go de mémoire.

## poids-prepares | Préparer les poids et les modules
reglages: evolution-base
montre: #mt-prepare
questions: préparer les poids ; installer les modules d'entraînement ; checkpoint ; base neuronale
mots: poids checkpoint hugging face pytorch modules base
voir: entrainer-memoire verifier-reparer
Pour entraîner, il faut le modèle complet, plus gros que celui du chat, et des modules de calcul.
Comment: Appuie sur « Installer les modules d'entraînement ». | Appuie sur « Préparer les poids « mini » » (environ 4 Go). | Laisse « Base neuronale » sur « Automatique ».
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
Comment: « Étapes » : 40 au départ, de 10 à 1 000. Plus il y en a, plus c'est long. | « Exemples » : 256 au départ, de 32 à 2 000. | « Progrès minimal » : 2 % au départ. En dessous, la nouvelle version est refusée. | Appuie sur « Enregistrer le programme ».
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
