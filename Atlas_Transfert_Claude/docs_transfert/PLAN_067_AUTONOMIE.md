# Note pour Claude — 0.67.0-exp, candidate autonome
Base de développement : 1f329b50bb9a267f4092f5b3abce1e21bd4d0965 (PR 57,
0.66 après correctif de l'assistant de mise à jour). Conserver toutes les
fonctionnalités, l'apparence et les formats de données existants. Pas de
dépendance nouvelle, pas de migration destructrice, pas de modification
des limites Guardian, pas d'appel LLM dans les voies strictes nouvelles.

## Axes regroupés
1. Collaboration : `evolutive/cooperation.py` compose une liste de 1–8
   étapes explicites par références $1 à $8 vers une étape antérieure.
   Le calcul exact vérifie la chaîne. Le cache d'expert existant peut confirmer
   chaque étape sans inférence dans le chat ; chaque voie et chaque identifiant
   réellement consulté est distingué. Ne jamais présenter cela comme un MoE
   neuronal conjoint ou une inférence en direct. Les comptes d'experts ne
   sont pas modifiés, y compris dans les chats exclus.
2. Langage : deux formulations limitées FR/EN pour hexadécimal + addition,
   plus format JSON explicite ; réponse native rédigée avec les valeurs.
   Aucun remplacement de la génération du LLM dans les questions libres.
3. Savoir-faire : nouveau domaine ACEE (trois niveaux) avec exercices
   générés, calcul exact indépendant, entraînement/examen et révision
   existants ; les sujets web de bases et logique numérique peuvent
   orienter le programme. Nouvel exercice DNGE/ANRE `parité-hex-somme`,
   4096 entrées distinctes des exercices isolés, trois partitions.
4. Programmation : `Projet natif :` reçoit le même schéma que le programme
   structuré de la 0.66. Propose traitement.py, main.py et tests à partir
   du code généré et validé par les deux moteurs ; aucun fichier écrit
   sur le PC et aucun code libre exécuté. Les tests générés réutilisent
   les contrôles utilisateur, ne pas les compter comme nouveaux examens.
5. Distribution : à chaque tour fédéré, validation locale de la moyenne
   et repli individuel ou ancien modèle si dégradation. Le test scellé
   reste réservé à l'intégration finale. Protocoles et machines existants.
   Cela ne crée ni VRAM partagée universelle ni nouveaux pilotes mobiles.
6. Neuroplasticité et métacognition : l'amorce d'encodeur d'octets
   depuis un réseau hexadécimal actif et validé (>=90 %) ne copie ni
   sa tête ni ses exemples. Uniquement dimensions identiques, donneur
   intact, comparaison à même architecture, graine et pas avec candidat
   frais ; sélection sur validation avant test scellé. Pas de garantie
   de gain. Conserve l'historique de plasticité lors de la mise en repos.
   Le domaine ACEE nouveau entre dans le bilan et le choix d'apprentissage
   existants. Aucun score n'est inventé.
7. Indépendance : bilan quotidien du corpus de chaînes réservé (nombres
   hors plage du niveau ACEE correspondant), refus hors grammaire, lecture
   via « Bilan autonomie native » et affichage dans « Ses progrès ».
   Ce sont des contrôles symboliques bornés, pas un examen neuronal général
   ou une comparaison externe avec un LLM.

## Tests et publication
`tests/test_cooperation_067.py` : chaînes, erreurs, cache SQLite (fixtures
explicites, pas un résultat neuronal réel), cas séparés, exercices ACEE,
projet multifichiers exécuté dans un vrai processus Python, refus des
poids invalides et non-régression de la moyenne, essai réel du transfert
si PyTorch disponible, API chat strict et éphémère. Le CI neurones-cpu
exécute également cette suite. Tous les tests historiques sont conservés.
Vérifier la suite intégrale, Windows réel, CPU PyTorch et workflows avant
publication ; attendre la publication ordonnée de 0.65/0.65.1/0.65.2/0.66.
Ne pas taguer un candidat non validé.

## Reste de recherche (ne pas annoncer achevé)
Compréhension linguistique ouverte et multilingue, génération native libre,
apprentissage transférable de savoir-faire ouverts, routage neuronal
entraîné multi-experts en temps réel, outils multifichiers généraux bacs
à sable et tests externes, calcul distribué hétérogène pour grands
modèles avec protocoles et tolérance aux pannes, amélioration autonome
de code contrôlée. Le système reste limité à des domaines vérifiés,
Ollama et autres moteurs restent disponibles. Aucun taux d'autonomie
générale ne peut être extrapolé depuis les bancs synthétiques.

Complément : Projet natif accepte aussi le format entrainement/validation
de la synthèse inductive (la fonction est apprise avant génération des fichiers).
Examen externe natif accepte un jeu JSON de 3 à 32 plans distincts et résultats
attendus ; aucun entraînement, aucune promotion, aucune persistance dans la base
évolutive. La provenance indépendante doit être garantie par l'auteur du jeu.

## Lot d'approfondissement — routeur, fusion, causalité, savoir-faire

Base : 5188da33b4f31d2b84f25882324bcbda486eae61. Le lot précédent reste intact.
- `learned_router.py` : classifieur neuronal softmax entraîné sur CPU (poids
  réellement ajustés par descente de gradient), six classes dont inconnu,
  cinq compétences FR/EN, trois ensembles de formulations disjoints et
  nombres générés. Le réglage des seuils utilise uniquement la validation ;
  l'examen vérifie la classe ET les arguments, exige zéro fausse réponse
  parmi les réponses données et toutes les abstentions hors périmètre.
  En local : 33/33 plans typés corrects sur le jeu réservé, 24/24 abstentions
  attendues, 21/33 plans corrects et 21/21 abstentions en validation. Les 114
  exemples de départ comprennent plusieurs variations numériques d'une même
  formulation ; ils ne sont pas 114 formulations distinctes. Cela ne mesure
  pas le langage général. « Plan appris : » compose jusqu'à huit clauses
  et valide toute la chaîne avant consultation des experts.
- `fusion.py` : sélection automatique bornée à un modèle actif et un donneur
  archivé, même hash d'architecture, même tâche et <=1 M paramètres. Trois
  interpolations de poids ; candidat sélectionné uniquement sur validation,
  puis contrôle scellé contre le réseau actif et son meilleur score historique.
  Refus si pas de gain, activation atomique et ancien réseau conservé.
  Une tentative par matière par semaine, interruption Guardian respectée.
  Ce n'est pas une fusion arbitraire de réseaux hétérogènes.
- `causal.py` : réseau binaire acyclique fourni explicitement, jusqu'à huit
  variables, trois parents par variable. Probabilités rationnelles, calcul
  exact par énumération, distinction entre conditionnement et intervention,
  rejet des cycles et des conditions impossibles. Aucune découverte de causes
  dans le monde réel ni exécution d'action. 5/5 contrôles synthétiques.
- `native_skills.py` : réutilise la bibliothèque actuelle. La commande
  « Mémorise un savoir-faire natif : » accepte un corpus numérique typé
  séparé, infère une fonction, vérifie les cas réservés puis crée un SKILL.md
  personnel (aucun script exécuté depuis ce fichier). « Utilise un savoir-faire
  natif : » relit le corpus et vérifie avant usage. Pas d'écrasement, pas
  d'apprentissage automatique des discussions, pas d'accès dans les chats
  éphémères/exclus ou mémoire désactivée. Le contrôle ne garantit pas la
  généralisation des nouveaux résultats. La désactivation et la suppression
  habituelles empêchent la réutilisation.
- Tests `test_intelligence_067.py` ajoutés à la CI CPU PyTorch et suite
  intégrale. Le contrôle réel de fusion nécessite PyTorch, absent localement.
  README et manuel GitHub régénérés, aucun changement de thème.
- Toujours à développer : division autonome de réseaux hétérogènes, routage
  généraliste sur problèmes ouverts, compréhension/génération libre,
  apprentissage et programmation tous domaines, auto-réécriture générale,
  distribution universelle de grands réseaux, benchmarks externes réels.
  Ne pas annoncer ces capacités comme achevées.

## Lot 3 — par aspects, graphes, division, fédération et examen
Base GitHub 385447ed2fcc5733636b92ab8ef8e267a96e16d5.
- `document_synthesis.py` : formule explicite FR/EN, jusqu'à cinq aspects.
  Une preuve doit contenir les mots du sujet et de l'aspect dans le corps
  actif ; citation locale, aucune affirmation déduite des titres, lacunes
  visibles, pas d'accès aux discussions exclues ni éphémères. Ce n'est pas
  une compréhension universelle ou une génération libre.
- `program_graph.py` : DAG borné, huit nœuds nommés, sources antérieures,
  embranchements et plusieurs sorties ; pas de code arbitraire, accès
  système, cycle ou nœud inutilisé. Interpréteur existant puis compilateur
  Python sur 3 à 16 cas distincts, sans écrire sur disque. Extension du
  langage map/filter/reduce, pas de programmation tous domaines.
- `partition.py` : deux clones, partition disjointe des lignes d'une
  couche dense et des exemples d'entraînement ; gradients masqués,
  autres poids gelés et recomposition des groupes dans l'architecture
  ADL d'origine. Essai CPU borné par Guardian, au plus hebdomadaire par
  matière ; activation atomique uniquement si progrès en validation
  et non-régression scellée, parent conservé. La topologie ne change
  pas : ne pas annoncer un nouveau réseau de neurones indépendants,
  ni une accélération ou une augmentation du nombre de neurones.
- `parc/apprentissage.py` : mélange des partitions à chaque tour, et
  médiane par paramètre en secours si la moyenne pondérée régresse,
  avec >=3 contributions et contrôle local. Maintien des replis historique
  et individuel. Compatible avec les anciens appareils, aucun nouveau
  protocole ni pilotes GPU. Pas de partage universel de RAM/VRAM.
- `autonomy_exam.py` : corpus fourni par l'utilisateur, 4–32 cas,
  résultats attendus typés, quatre moteurs, disponibilité distincte
  d'une abstention. Aucun entraînement, aucune promotion, aucun enregistrement
  dans la base évolutive. L'échange de chat standard peut conserver le texte.
  Le contrôle quotidien séparé est interne et synthétique ; aucun score
  d'indépendance globale ni provenance indépendante supposée.
- `test_autonomy_067.py` est ajouté à la CI CPU PyTorch et suite entière.
  Tous les tests historiques restent actifs. En local PyTorch absent :
  le test réel des gradients et poids est à valider en CI. Ne pas publier
  sans contrôles terminés. L'interface conserve ses vues et couleurs ;
  seule une ligne de résultats rejoint « Ses progrès ».
- Axes encore ouverts : langage libre multilingue et compréhension
  contextuelle générale, génération fondée sur preuves sur des questions
  ouvertes, programmation à spécifications libres et outils complets,
  fusion/division de graphes neuronaux hétérogènes, calcul de grands
  réseaux sur matériel disparate, examen indépendant à large couverture.

## Lot 4 — Transfert inter-architectures
- `distillation.py` : un donneur archivé de topologie différente transmet
  ses distributions de sortie à un candidat DNGE de la même tâche. Deux
  branches CPU partent des mêmes poids et lots : apprentissage supervisé
  seul et supervisé + distillation (KL, température 2). 200 pas chacun,
  au plus un million de paramètres par réseau, tentative hebdomadaire.
- Guardian planifie `dnge.distill` dans les modes DNGE existants. Activation
  seulement si le candidat bat le parent et le témoin en validation puis
  ne régresse pas sur le test scellé (y compris le meilleur historique).
  Activation atomique, donneur et parent conservés, arrêt contrôlé.
- Tests : politique de décision, entraînement réel CPU, conservation des
  poids des sources, rejet et activation contrôlés, arrêt. PyTorch absent
  localement : exécution réelle requise en CI. Ne pas annoncer une fusion
  universelle : les sorties doivent avoir la même signification.
- Aucun changement des vues ou des fonctionnalités historiques.

## Lot 5 — Comparaison, contexte et programmation inductive
- `document_compare.py` : comparaison de deux sujets sur un aspect,
  formulations explicites FR/EN, extraction par sujet et aspect. Une
  reprise du type « Et sur capacité ? » relit les extraits actifs dans
  la même discussion ; aucun héritage de faits, aucune lecture privée.
  Un manque de données reste une incertitude et aucun verdict de
  supériorité n'est inventé. Pas de traduction ni de compréhension libre.
- `synthesis.py` : si la grammaire historique ne trouve aucune expression,
  recherche bornée d'un seuil sur une entrée entière et de deux branches,
  au moins deux exemples par branche ; uniquement le jeu d'entraînement,
  puis validation et tests de régression historiques. Maximum 16 000
  tentatives supplémentaires. Les hypothèses non validées restent rejetées.
- `autonomy_exam.py` : moteur « fonction », spécification d'exemples et
  entrée externe inédite, aucune persistance des poids ou du corpus dans
  la base évolutive. Le résultat attendu externe ne guide jamais la recherche.
- Tests ciblés, régressions et tests du chat réel ; pas de changement CSS,
  de rendu 3D, d'accès matériel ou de fonctionnalités historiques.
- Cela ne démontre ni langage universel, ni programmation tous domaines,
  ni indépendance complète des LLM. Les preuves restent limitées aux cas.
- Entraînement distribué : lorsque deux contributions ou plus font régresser
  la moyenne et que les replis historiques ne progressent pas, évaluer
  trois fractions de l'écart fédéré (25 %, 50 %, 75 %) sur la validation.
  Garder uniquement un gain strict ; sinon conserver le parent. Pas de
  modification du protocole, ni d'usage du test scellé pour choisir le ratio.
- Résultat local : 111 tests ciblés et de régression, 107 réussis, 4 ignorés
  faute de PyTorch. Vérifications CI et suite intégrale requises avant release.

## Lot 6 — Compression neuronale assistée
- Réutilise l'élagage ADL historique, sans supprimer son fonctionnement.
  Pour une matière maîtrisée (score scellé >= 99,9 %), une couche d'au
  moins 16 neurones et au plus un million de paramètres, Guardian
  expérimente sur CPU le retrait de 25 % des neurones d'une couche.
- Deux clones de la topologie réduite, mêmes lots, 200 pas chacun, avec
  ou sans distillation depuis le réseau parent. Choix en validation
  uniquement, puis contrôle scellé sans perte, y compris par rapport
  au meilleur score historique ; sinon pas d'activation. Parent conservé.
- Tentative hebdomadaire par tâche, interruption Guardian, activation
  conditionnelle au parent actif. Le nombre de paramètres est réel ;
  RAM/VRAM, latence et consommation nécessitent des mesures matérielles.
- Aucun changement des vues/CSS ou du protocole des appareils.
- Tests décisionnels sans PyTorch ; test réel de compression,
  conservation des poids et garde scellée en CI PyTorch.
- Résultat local : 113 tests ciblés et de régression, 108 réussis et 5
  ignorés faute de PyTorch. La suite intégrale et les workflows sur le
  nouveau SHA restent nécessaires. L'autonomie générale n'est pas démontrée.

## Lots 7–12 — Approfondissement natif et critères d'autonomie
7. **Compréhension linguistique** : `document_question.py` reconnaît les
   demandes documentaires simples FR (préfixe explicite), EN, ES et DE,
   avec priorité des moteurs natifs historiques pour les questions
   étrangères. Pas de traduction ni compréhension libre.
8. **Réponse fondée sur le corpus** : extraction de passages contenant tous
   les termes essentiels, lecture des notes actives uniquement, citations
   des notes et pages, compte d'hôtes distincts sans présumer leur
   indépendance. Abstention si rien ne correspond ; aucune génération de
   faits ni conclusion non documentée. Pas de LLM.
9. **Acquisition et curriculum** : seules les pages collectées dont le corps
   correspond au SHA-256 enregistré orientent les exercices Web. Le titre
   et les en-têtes ne suffisent plus, doublons et notes éteintes exclus.
   Le système existant de collecte et de génération d'exercices est conservé ;
   les pages ne deviennent pas des faits prouvés.
10. **Programmation native** : trois primitives composables `sort` (asc/desc,
    entiers), `take` (0–64), `group-count` (champ texte, sortie liste de
    {clé, nombre}), dans les pipelines et graphes. Interpréteur et artefact
    Python vérifiés sur les cas fournis, code généré borné. Aucun accès
    système, déploiement ou programmation tous domaines.
11. **Distribué hétérogène** : pendant un concours, conserver au plus un
    autre réseau de topologie différente, sélection sur validation
    (>=75 %, <=200 000 paramètres), filtre de poids et de tâche. L'usine
    recalcule la validation et le test scellé (>=75 %) avant archivage,
    une fois par semaine, sans remplacement du gagnant ; donneur
    exploitable par la distillation existante. Score du gagnant recalculé
    localement, score annoncé distinct. Aucun changement de protocole,
    aucune fusion physique de RAM/VRAM, pas d'entraînement universel distribué.
12. **Examen et métacognition** : moteur document sur corpus transitoire
    fourni par l'examinateur (question, extraits), mêmes parseur et
    extraction que le chat ; couverture des moteurs, réussite des
    réponses positives et rejets attendus séparés, détection d'un modèle
    de langage modifié durant l'examen. Aucun corpus externe appris.
    Contrôle interne et externe restent distincts et ne prouvent pas
    l'indépendance générale.

Aucune modification de CSS, rendu 3D ou des fonctions existantes.
Les tâches de recherche restantes ne sont pas déclarées achevées :
langage et génération libres sur tous sujets, programmation générale,
entraînement de grands réseaux hétérogènes, autonomie durable vérifiée.
Des tests indépendants de large couverture et essais matériels physiques
restent nécessaires avant toute affirmation d'autonomie totale.

Validation locale : 150 tests ciblés/régression, 139 réussis, 11 ignorés
(dont PyTorch), puis 23 tests de la suite autonomie (19 réussis, 4 ignorés)
après renforcement du test donneur distribué. Vérification du manuel,
compilation Python et contrôle Git réussis. La suite intégrale locale
antérieure a rencontré un accès PyPI interdit par l'environnement ;
les workflows sur le SHA final et les essais CPU PyTorch réels sont
indispensables avant toute publication.
