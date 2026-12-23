# Laboratoire neuronal
ouvre: neurolab-open
fenetre: neurolab-dialog

## labo-neuronal | Fabriquer une variante d'une IA
montre: #neurolab-new
reglages: neurolab-kind neurolab-source neurolab-serie
questions: modifier une ia ; créer ma propre ia ; laboratoire neuronal ; expérimenter sur les neurones ; améliorer une ia
mots: laboratoire neuronal variante expérience modifier neurones essai créer
voir: noter-ia facons-apprendre outils-labo
Le Laboratoire neuronal modifie l'intérieur d'une IA, écrit le résultat dans un nouveau fichier, puis le compare à l'originale.
Pourquoi: Tu cherches une IA plus légère ou meilleure pour ton usage, avec des mesures et pas seulement une impression.
Comment: Ouvre « Laboratoire IA », puis « Laboratoire neuronal ». | Choisis ce que tu veux faire et l'IA de départ. | Appuie sur « Lancer l'essai ». Tu peux discuter pendant ce temps : tes messages passent avant.
Exemple: Coche « Essayer trois réglages » : Atlas fait trois variantes, les note et désigne la meilleure.
Conseil: C'est expérimental. L'IA de départ n'est jamais modifiée. Commence par une petite IA : un essai dure quelques minutes, contre une heure ou plus pour une grande.

## alleger-ia | Alléger une IA
montre: #neurolab-new
reglages: neurolab-format
questions: rendre une ia plus légère ; quantifier un modèle ; faire tenir une ia dans ma carte graphique ; que veut dire q4 q5 q8
mots: alléger quantification quantifier q4 q5 q6 q8 format taille mémoire
voir: labo-neuronal noter-ia economie-vram
Alléger garde la même IA dans un fichier plus petit, avec des nombres moins précis. On dit aussi quantifier.
Pourquoi: Une IA plus petite tient mieux dans la carte graphique et répond souvent plus vite.
Comment: Choisis « Alléger une IA ». | Choisis un format : Q8 est presque sans perte, Q4 est le plus courant, Q3 perd davantage. | Lance l'essai et regarde la note.
Exemple: Une IA de 8,5 Go en Q8 devient un fichier d'environ 5 Go en Q4.
Conseil: Pars du fichier le plus précis que tu as. Alléger une IA déjà en Q4 l'abîme plus que télécharger la bonne version dans « Catalogue IA ».

## melanger-ia | Mélanger deux IA
montre: #neurolab-new
reglages: neurolab-second neurolab-part neurolab-method
saisie: neurolab-kind=melanger ; neurolab-part=25
questions: fusionner deux ia ; mélanger deux modèles ; combiner les qualités de deux ia ; mergekit
mots: fusion fusionner mélanger mélange merge mergekit combiner moyenne arc
voir: labo-neuronal noter-ia
Mélanger calcule la moyenne des neurones de deux IA de la même famille et de la même taille.
Pourquoi: Le mélange garde parfois les qualités des deux, sans aucun entraînement ni carte graphique.
Comment: Choisis « Mélanger deux IA de la même famille ». | La liste « Seconde IA » ne montre que les IA compatibles. | Règle la part de la seconde, puis lance l'essai.
Exemple: Deux variantes de Qwen3 8B, l'une douée en code, l'autre en français, à 50 %.
Conseil: Un mélange peut aussi être moins bon que les deux. Le premier essai télécharge 60 Mo d'outils, et il faut de la place : environ 16 Go pendant le travail pour une IA de 8 milliards de paramètres.

## retirer-couches | Essayer une nouvelle architecture
montre: #neurolab-new
reglages: neurolab-layers
saisie: neurolab-kind=couches ; neurolab-layers=2
questions: retirer des couches ; changer l'architecture d'une ia ; raccourcir une ia ; élagage
mots: couches architecture élagage retirer raccourcir structure
voir: labo-neuronal noter-ia
Une IA est un empilement de couches. Atlas peut en retirer quelques-unes, là où elles se ressemblent le plus en général.
Pourquoi: Une IA plus courte calcule moins à chaque mot. C'est aussi une façon simple de voir à quoi servent ses couches.
Comment: Choisis « Retirer des couches ». | Commence par 1 ou 2. | Lance l'essai.
Exemple: Une IA de 28 couches passe à 26.
Conseil: Le résultat est souvent moins bon, surtout avec une petite IA. Atlas le mesure et refuse alors de la mettre par défaut.

## noter-ia | Savoir si une IA est meilleure
montre: #neurolab-results
questions: quelle ia est la meilleure ; comparer l'intelligence de deux ia ; tester les capacités d'une ia ; une ia sans refus est-elle plus intelligente ; que veut dire à peu près pareil
mots: note épreuves comparer score capacité calcul logique refus meilleure évaluation benchmark
voir: comparer-ia adopter-variante non-censure
Les deux IA répondent aux mêmes 48 questions : calcul, logique, connaissances, français, code et respect des consignes. Atlas corrige lui-même.
Pourquoi: Sans les mêmes questions et les mêmes réglages, une comparaison ne prouve rien.
Comment: Pour deux IA déjà installées, choisis « Comparer deux IA déjà installées ». | Lis le résultat dans « Mes essais ». | « Voir le détail » montre la note de chaque capacité, la vitesse et la taille.
Exemple: 34 bonnes réponses contre 33 : « À peu près pareil », car un si petit écart peut venir du hasard.
Conseil: Les refus inutiles sont comptés à part et ne changent jamais la note : une IA qui refuse moins n'est pas plus intelligente. 48 questions donnent une idée, pas une vérité sur tous les sujets.

## adopter-variante | Utiliser une variante, ou revenir en arrière
montre: #neurolab-results
questions: utiliser mon ia modifiée ; revenir à l'ancienne ia ; annuler une variante ; supprimer mes essais ; restauration automatique
mots: adopter revenir restaurer régression variante défaut supprimer ménage meilleure
voir: ia-par-defaut noter-ia supprimer-ia
« Adopter » fait d'une variante ton IA par défaut. Atlas la vérifie aussitôt en service.
Pourquoi: Une variante peut être bonne à l'essai et décevante ensuite. Si elle régresse, Atlas remet l'IA précédente tout seul.
Comment: Dans « Mes essais », appuie sur « Adopter ». | Attends la fin de la vérification. | « Revenir à l'IA précédente » annule quand tu veux. | « Ne garder que les meilleures » efface les autres fichiers.
Exemple: Après une mise à jour du moteur, « Refaire les épreuves » vérifie que ta variante tient toujours ses résultats.
Conseil: Une variante moins bonne que l'originale, ou issue d'une IA sans refus, ne peut pas être mise par défaut. Elle reste utilisable dans la liste du chat.

## outils-labo | Les outils étudiés pour le labo
montre: #neurolab-tools-panel
questions: qu'est-ce que heretic ; unsloth dans atlas ; utiliser mergekit ; lm evaluation harness ; pourquoi heretic n'est pas installé
mots: heretic unsloth mergekit lora qlora peft pytorch harness outils recherche
voir: melanger-ia entrainer-memoire non-censure
Cette liste dit quels outils connus Atlas utilise, lesquels sont ailleurs, et lesquels il a seulement étudiés.
Pourquoi: Plusieurs demandent PyTorch et une carte bien prise en charge. Atlas préfère le dire plutôt que montrer un bouton qui échoue.
Comment: « Intégré » : il sert dans cet écran. | « Ailleurs dans Atlas » : ouvre l'écran indiqué. | « Étudié, pas installé » : lis pourquoi.
Exemple: Heretic retire les refus d'une IA en modifiant ses neurones. Atlas ne le lance pas, mais il peut noter une IA déjà modifiée ainsi et la comparer à l'originale.
