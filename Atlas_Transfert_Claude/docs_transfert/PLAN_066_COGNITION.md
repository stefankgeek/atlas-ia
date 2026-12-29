# Note pour Claude — Atlas 0.66.0-exp, candidate cognitive

## Base et ordre de fusion

Branche basée sur la proposition 0.65.2 (PR #56, précédée des PR #54 et #55).
Ne pas fusionner directement dans main tant que les branches précédentes et leurs tests
ne sont pas validés. Pas de suppression de fonctionnalité, de refonte de thème, ni de
téléchargement automatique de nouvelles bibliothèques. Le numéro 0.66.0-exp identifie
la candidate ; ne pas le publier avant résolution des dépendances et réussite des CI.
La migration ajoute uniquement un index SQLite ; les données et formats existants restent lisibles.

## Implémentation de ce premier lot

- `evolutive/cognitive.py` : vue non destructrice des preuves par matière (comptage des
  sources, corrections et discussions autorisées, état ACEE, version et résultat scellé d'un
  réseau DNGE actif). Statuts des architectures ANRE et faits comptés, sans transfert du texte
  ni déclaration de vérité sur la seule foi d'une page. La vue ne duplique pas les mémoires.
- `evolutive/consolidation.py` : relecture des examens enregistrés avec leur empreinte,
  révision espacée des niveaux antérieurs, entraînement séparé, puis nouvel examen sans
  professeur. Ne rétrograde pas le niveau courant ; une régression observée bloque
  la préférence native autonome du domaine jusqu'à un nouveau contrôle réussi.
  Le même jeu scellé mesure la conservation, pas la généralisation sur des questions inédites.
- `evolutive/technical.py`, `exercises.py`, `inventer.py`, `curriculum.py` :
  grammaire fermée de quatre calculs techniques (transfert entier, stockage, énergie, loi d'Ohm),
  réponses avec unités ; nouvelles familles DNGE transfert/stockage/tension, même partition
  stable des exemples pour les appareils. ANRE peut rechercher sur ces familles comme sur
  celles existantes. Les thèmes web et discussions orientent le programme, sans exécutabilité
  de texte libre. Les familles restent conçues et vérifiées par les développeurs.
- `controller.py`, `server.py` : préférence ACEE validée en évolution permanente,
  uniquement dans les conditions de sélection automatique des experts. Aucun changement de
  la voie de calcul stricte, du choix manuel ni de la politique des outils. Comptage des routes
  de réponses explicitement marquées, en excluant les discussions configurées et éphémères.
  Les anciennes réponses non marquées restent non classées ; route native != réponse correcte.
- `machines.py` : médiane des durées mesurées des tâches de même taille et genre
  (minimum 3 observations par appareil, fenêtre des dernières mesures) comme départage
  des tâches à priorité égale sans réseau disponible. Ni watts, ni accélération matérielle
  universelle supposée. Les critères de compatibilité et protections existants restent prioritaires.
- `progres.py`, `static/app.js`, `neural_live/carte.py` : réutilisation des panneaux,
  tables, couleurs et graphe existants ; liens de domaines documentés comme associations de
  matière, et non comme activation neuronale mesurée.

## Vérification

Depuis Atlas_Transfert_Claude :

```sh
python -m unittest discover -s tests -p test_cognitive_066.py -v
python -m unittest discover -s tests -v
node --check atlas/static/app.js
```

La CI doit confirmer sur Windows, Linux et les autres jobs préexistants, y compris PyTorch CPU.
Les tests matériels AMD/ROCm/NVIDIA, réseau entre vrais appareils, NAS, Android et consommation
électrique requièrent un vrai équipement ; ne pas présenter une exécution CPU ou une simulation
comme validation matérielle.

## Suite nécessaire (non implémentée dans ce lot)

- Mémoire cognitive réellement interopérable avec graphe de provenance détaillé et recherche
  sémantique locale ; pas encore unification des bases ou fusion des poids.
- Matières arbitraires avec générateurs déclaratifs, validateurs indépendants, registres
  versionnés et partage compatible. Interdire l'exécution de code reçu de pages ou de pairs.
- Entraînement continu du langage avec corpus autorisés, séparation des données et jeux d'évaluation
  indépendants renouvelés. L'amélioration mesurable de la couverture native doit précéder toute
  réduction supplémentaire de l'assistance LLM.
- Méta-apprentissage des architectures, nouveaux opérateurs et optimisation multiobjectif
  avec benchmarking indépendant ; ne pas confondre l'ajout de familles avec une nouvelle IA générale.
- Savoir-faire pratiques validés dans les simulateurs (PCB, code, autres domaines), tests de
  non-régression et transfert contrôlé ; ne pas assimiler une fiche à une compétence acquise.
- Mesure énergétique fiable, optimisation du cluster hétérogène sous vraie charge et tests matériels.
  Ne pas prétendre agréger transparentement toute la RAM/VRAM de téléphones et PC.
- Consolidation globale de la mémoire, monde symbolique, compétences réutilisables, mécanismes de
  rollback et conservation des acquis interdomaines ; garder les fonctionnalités et interface existantes.

## Lot 2 : composition, provenance et méta-apprentissage (0.66)

- `recipes.py` : registre d'opérations typées, composition déterministe de deux à quatre étapes.
  Atlas choisit automatiquement une procédure nouvelle dont les thèmes sont demandés ou dont
  les prérequis sont maîtrisés, dans le budget de matières ouvertes. Les recettes ont une
  identité stable, un calcul natif et un oracle rationnel distinct. Elles peuvent rejoindre le
  programme DNGE/ANRE et la synchronisation d'exercices existante. Exemples : stockage → transfert ;
  résistances en série → tension → puissance → énergie. Les primitives sont bornées et admises
  dans le code ; un texte Web ou un pair ne peut fournir du code exécutable. Pas de création
  arbitraire de disciplines inédites en dehors de ce registre. L'interface PROC est un langage
  formel expérimental, pas une compréhension naturelle générale.
- `benchmark.py` : 50 problèmes indépendants pour le nouveau domaine des procédures, réservés
  sur tous ses niveaux dès leur introduction et exclus des entraînements symboliques. Le
  rapport journalier des modes d'étude les exécute sans professeur : aucune note globale ni
  comparaison trompeuse avec les examens de l'IA conversationnelle.
- `curriculum.py` / `cognitive.py` : liens vers les identifiants réels des notes actives
  et expériences de projets autorisées, types de preuve explicites, suppression immédiatement
  prise en compte. Les notes du Studio ne deviennent pas des exemples d'entraînement ; leurs
  tests ne prouvent pas la généralisation. La mémoire textuelle privilégie la couverture de
  la demande parmi les candidats déjà pertinents, sans dégrader le filtre anti-hors-sujet.
  Ceci reste un rapprochement lexical, non un moteur sémantique préentraîné.
- `cogmem.py` : une répétition provenant de la même source ne hausse plus la confiance.
  Deux identifiants de source différents ne prouvent pas à eux seuls leur indépendance réelle.
- `anre.py` : politique de mutation par tâche, avec un a priori partagé et exploration non
  nulle. `worker.py` : stratégie de croissance par matière apprise à partir de la validation
  et de la taille, sans utiliser le test scellé pour apprendre ces préférences.
  Les gates de non-régression et la confirmation de l'architecture restent en place.
- `sensors.py` : lecture réelle des capteurs Linux amdgpu via sysfs, si disponibles.
  Guardian applique les limites de température existantes. Une valeur indisponible est None.
  Sur Windows, aucun watt AMD n'est inventé ; le mode CPU demeure utilisable.
  Pas encore de véritable ordonnanceur énergétique distribué (pas de mesures de joules par
  tâche sur l'ensemble des machines).
- La vue « Ses progrès » réutilise le panneau du lot 1. Aucun CSS, thème, bouton ni écran
  existant supprimé ou remplacé.

Les travaux de recherche restants sont ceux qui ne sont pas démontrés par ces fonctionnalités :
compréhension libre du langage, modèle du monde général, invention de validateurs indépendants
pour des disciplines arbitraires, continuité neuronale interdomaines, apprentissage linguistique
général, recherche sémantique avancée et efficacité énergétique matérielle multi-appareils.
Ne pas présenter cette version candidate comme indépendante de tous les LLM.

## Lot 3 : réponses documentées sans LLM, langage contrôlé et sûreté logique

- `native_answers.py` : les demandes courantes « Explique… », « Qu'est-ce
  que… », « À quoi sert… » peuvent retrouver de vrais extraits de notes
  actives et de pages collectées, en mode strict, après abstention d'ACEE.
  Les termes doivent apparaître dans le corps de l'extrait, pas simplement
  dans le titre ; les identifiants chiffrés doivent correspondre. Deux copies
  du même contenu ne valent pas deux preuves. Une page modifiée après
  collecte n'est pas citée comme copie originale (empreinte SHA-256).
  La commande explicite « Sources web sur… » reste disponible ; en mode
  évolution/autonomie et choix automatique des experts, elle peut également
  répondre sans LLM. Ce sont des citations locales, pas une synthèse, ni une
  validation du fond, ni un moteur d'embedding.
- `acee.py`, `acl.py` : en chat seulement, logique en monde ouvert.
  Une question fermée inconnue ne renvoie plus une négation implicite.
  Une négation doit avoir une preuve explicite (ou déduite d'une règle).
  Deux conclusions contradictoires entraînent une abstention. Une borne de
  200 000 rapprochements protège le chaînage en conversation ; un calcul
  interrompu n'est pas présenté comme complet. Les examens historiques à
  monde fermé restent inchangés. Les faits et règles apprises ne sont pas
  consultés dans un chat éphémère, exclu ou avec la mémoire désactivée ;
  les faits du contexte explicite et les règles de départ restent permis.
- `server.py` : la demande native peut désormais nourrir l'observation
  autorisée (sans auto-confirmation par sa propre réponse). La réponse est
  une affirmation à vérifier, pas une déclaration d'acquisition immédiate.
  Aucun accès aux fiches ou observation depuis les chats exclus ou
  éphémères, ni à partir d'une pièce jointe non analysée. Le mode strict
  ne réactive pas un LLM, et les autres modes restent disponibles.
- `technical.py`, `recipes.py` : huit variantes de questions techniques
  ou composées reconnues en français courant, avec unités et valeurs
  explicites ; aucun changement des générateurs historiques des examens.
  Le courant unique d'un circuit série est transmis aux deux opérations U
  et P ; il s'agit d'un modèle idéal, pas d'une validation d'un PCB réel.
  Les topics du curriculum associent également ces formulations aux
  familles DNGE/ANRE existantes.
- `benchmark.run_language` : 72 calculs à formulation contrôlée, distincts
  des exercices historiques, et 8 demandes hors domaine. Mesure des
  résultats, des réponses et des abstentions, sans entraînement sur ces
  questions. Conserver cette mesure séparée du benchmark de procédures
  et du taux des routes de chat. Les formes sont conçues par les
  développeurs ; ce n'est pas une capacité linguistique générale apprise.
- `tests/test_native_066.py`, `tests/test_plus.py` : calculs, provenance,
  contradictions, limite de calcul, désactivation de la mémoire, chats
  exclus et éphémères, moteur simulé interdit dans le chat strict.
  Mise à jour du libellé de la suite dans l'updater.

**Limites restantes :** Atlas ne peut pas apprendre tout langage ni inventer
un validateur fiable pour une discipline arbitraire. Il faut encore des
corpus autorisés et des tests de généralisation réellement indépendants,
un moteur de langage appris, davantage de tâches pratiques vérifiées
dans des simulateurs, des mesures matérielles et la conservation des
acquis interdomaines. Ne pas supprimer Ollama ou déclarer une indépendance
totale. Conserver la candidate en brouillon jusqu'aux validations.

Le budget de chaînage du chat utilise un index temporaire par position du
triplet : les faits hors sujet ne consomment pas toute la jointure. Test
avec 5 000 faits sans rapport et une déduction transitive. Le mode hybride
respecte aussi la désactivation de la mémoire dans sa note ACEE. Une base
momentanément inaccessible ne produit pas de source fictive.

## Lot 4 — Interprète de langue appris, local et autonome (prototype)

- `understanding.py` : un perceptron structuré apprend des poids numériques
  pour trois intentions (définition, explication, fonction) et les limites du
  sujet dans une phrase. Ce n'est pas une liste de réponses ni un appel LLM ;
  les caractéristiques sont des cadres de mots autour d'un sujet. Les sujets
  de pages publiques actives fournissent des exemples synthétiques supplémentaires,
  sans prendre leur contenu pour une vérité. Pas de corpus privé, pas d'appel
  réseau. Entraînement initial sur CPU, puis quotidien via Guardian/ACEE.
  En cas d'interruption le modèle validé reste utilisable.
- Jeux de calibration et de contrôle distincts des exemples d'entraînement :
  sujets et formulations différents, test d'abstention et couverture minimale.
  Calibration des seuils uniquement sur le jeu de validation. Ces petits jeux
  sont construits par le développeur et ne constituent pas une évaluation
  indépendante externe de compréhension générale. Ne pas optimiser sur le
  test réservé ; prévoir de nouveaux tests externes avant toute généralisation.
  Résultat initial : 18/30 sujets et intentions exactement reconnus, 12
  abstentions sur questions prises en charge, 26/26 abstentions hors domaine.
- L'interprète est consulté par le chat strict seulement après échec des
  moteurs existants, et uniquement quand la mémoire est autorisée. Il ne
  peut ni exécuter des ordres ni générer des faits. Les résultats restent
  des extraits réellement présents dans les fiches actives, avec provenance.
  Aucun accès supplémentaire dans les discussions éphémères ou exclues.
- Un changement des titres publics admissibles invalide le modèle dérivé et
  provoque le repli sur le modèle de départ validé, sans corpus local.
  Les métadonnées et paramètres sont enregistrés dans la table meta existante
  (aucune nouvelle table, aucune suppression). Le tableau « Ses progrès »
  expose les mesures du dernier candidat, sans modification de style.
- Le modèle n'est ni un LLM, ni un moteur génératif, ni un remplacement complet
  d'Ollama. Il ne comprend pas encore de façon générale les échanges, la
  coréférence, les raisonnements ouverts, les langues étrangères ou les tâches
  inédites. DNGE/ANRE poursuivent leurs recherches existantes ; les poids de
  cet interprète ne sont pas un réseau DNGE et ne doivent pas apparaître
  comme de nouveaux neurones fictifs. L'objectif de recherche reste ouvert.

## Lot 5 — Reprises de discussion et savoir-faire vérifié par simulation

- `native_answers.followup` reprend un sujet documenté dans le dernier
  message assistant de **la même** conversation. Les reprises explicites
  « Et son rôle ? », « Un exemple ? », « Et les sources ? » sont reliées
  au sujet ; les extraits doivent contenir les termes du sujet et un
  marqueur de fonction ou d'exemple lorsque pertinent. Les liens vers
  l'ancien message sont des identifiants ; les sources sont relues à
  chaque demande, et ne sont jamais reconstituées à partir des citations
  anciennes. Après changement de sujet, discussion exclue ou éphémère,
  mémoire désactivée, ou résultat absent, la reprise n'est pas forcée.
  Une liste de sujets reste ambiguë. Ceci ne résout pas la coréférence
  libre ni le contexte de toutes les discussions.
- `circuit_skill.py` : solveur nodal CC idéal borné, avec rationnels
  exacts et vérification de Kirchhoff, plus oracle fermé distinct pour
  diviseurs à vide et résistances en parallèle. Le chat ACEE peut donner
  les résultats en mV/ohms, avec mention explicite de la simulation
  idéale. Les valeurs sont positives et l'alimentation est limitée à
  12 V. Pas de validation matérielle ou de fabrication PCB. 48 cas
  réservés à l'évaluation native, pas aux apprentissages.
- `inventer.py` / `curriculum.py` : nouvelle famille partagée
  `inv-parallele-N` à cible entière, partition déterministe entraînement/
  validation/scellé, compatible avec les moteurs et le partage existants.
  Une fiche ou demande sur le sujet oriente les exercices. Un échantillon
  des cibles scellées est vérifié par le solveur indépendant. Les anciennes
  familles et empreintes ne changent pas.
- Le panneau « Ses progrès » montre les résultats de la simulation, sans
  modification du thème. Les tests couvrent la confidentialité et la
  suppression des sources en chat, les cas invalides et le partage de
  la nouvelle famille d'exercices.

Restent hors de cette candidate : compréhension générale et génération
ouverte de langage, vérification de disciplines arbitraires, validation
matérielle des simulations, entraînement continu d'un modèle de langue
génératif, validation de la conservation globale des acquis et des
économies d'énergie sur de vrais appareils. Ne pas déclarer une
indépendance générale des LLM.

Les exercices, examens scellés et révisions en logique à contexte
fermé utilisent désormais uniquement les règles de départ, et non les
règles apprises dans les conversations. Une règle de symétrie erronée
introduite en mémoire ne fausse donc plus le résultat de l'examen.
Les questions réelles continuent à utiliser les règles autorisées.

## Lot 6 — Déclarations web et oppositions lexicales

- `web_claims.py` : lecture bornée (60 notes web actives récentes, 1 500
  phrases au maximum) ; vérification de l'empreinte du contenu collecté,
  déduplication des copies exactes, repérage de déclarations françaises
  simples de classification/possession, avec négation explicite. Le
  rapprochement lexical ne constitue ni une vérification sémantique ni
  une validation scientifique. Des hôtes distincts ne prouvent pas
  l'indépendance des sources.
- En mode strict, si ACEE ne possède pas de réponse, une question fermée
  reconnue peut retrouver ces déclarations et leurs négations. Atlas
  affiche les extraits exacts, leurs références et son incertitude.
  Aucun ajout automatique de faits/règles et aucun appel au LLM. Les
  notes retirées, modifiées ou désactivées ne sont pas utilisées. La
  fonction respecte la mémoire désactivée, les chats exclus/éphémères
  et la désactivation du programme web.
- Le bilan journalier affiche les comptes de déclarations et oppositions
  du dernier contrôle dans « Ses progrès », sans nouveau thème ni
  fausse mesure de fiabilité. Tests unitaires et HTTP avec un moteur
  interdit et vérification de l'absence de promotion dans ACEE.
- Le français libre, la vérification indépendante des contenus, la
  généralisation des connaissances et le raisonnement causal restent
  hors du périmètre de cette extraction expérimentale.

Contrôle de régression : le faux solveur du test du professeur accepte
désormais les deux paramètres d'isolation logique ajoutés au moteur.
Les assertions historiques restent inchangées (le professeur n'est
jamais cru sans correction indépendante). Un test du bilan web vérifie
également la lecture seule et la désactivation du programme web.

## Lot 7 — Savoir-faire de programmation contrôlé sans LLM

- `code_skill.py` : registre Python fermé de quatre fonctions (factorielle,
  PGCD, tri croissant non mutateur, primalité). Reconnaissance d'un
  petit vocabulaire de demandes explicites en français. Le texte utilisateur,
  les notes et les réponses des pairs ne sont jamais compilés ou exécutés.
- Chaque extrait littéral du registre est contrôlé localement avant
  restitution : 40 cas déterministes par fonction, limites et cas usuels,
  comparés à math.factorial, math.gcd, sorted et un oracle naïf de primalité.
  En cas d'échec, le code n'est pas proposé. Aucun accès réseau, installation,
  exécution de projet utilisateur ou appel à Ollama.
- Le mode strict dispose de ces exemples même sans mémoire. Le mode de
  programmation habituel et les choix de modèles restent inchangés.
  « Ses progrès » indique 160 contrôles et les quatre fonctions connues.
- Il s'agit de savoir-faire codés, non de code arbitraire inventé par Atlas,
  d'une intelligence générale ou d'un apprentissage de poids du modèle.
  La validation de nouvelles primitives, la composition de programmes
  complexes et l'entraînement génératif restent des travaux de recherche.

## Correctif Guardian pendant les contrôles du lot 7

Une pause demandée pendant un cycle de calcul est appliquée sous le verrou
de commande, sans attendre la prochaine boucle. La reprise du worker utilise
le même verrou pour éviter qu'un cycle ancien réactive les moteurs après
la commande de pause. La mesure CPU ne réécrit pas le statut de pause.
Le fichier journal du sous-processus est fermé côté parent. Les contrôles
CPU/RAM et la pause restent testés avec un vrai processus local ; validation
Windows et matériel à confirmer par CI/essais réels.

## Lot 8 — Raisonnement conditionnel sourcé, sans LLM

- Extension de `web_claims.py` : lecture des règles universelles françaises
  explicites « Tout X est un Y », « Chaque X a un Y ». Aucun apprentissage
  d'une règle générale à partir d'un exemple individuel. Correspondance
  lexicale exacte, sans inférence par similitude ni singularisation.
- En mode strict, si la question fermée n'a pas de réponse propre, une
  chaîne constituée d'une affirmation de classification et de trois
  règles universelles au plus peut fournir une conclusion conditionnelle.
  Chaque étape cite la fiche active et son extrait exact ; les prémisses
  contredites sont exclues et une négation de la conclusion est signalée.
  Les cycles et le budget de 128 concepts limitent le travail. La recherche
  documentaire apprise ne prend pas la priorité sur cette question fermée.
- Aucun fait ou règle n'est ajouté à ACEE. Pas de LLM, réseau, stockage
  supplémentaire, ni exécution de texte. Les fiches retirées ou désactivées
  ne sont plus utilisables. Le bilan affiche le nombre de règles déclarées.
- Tests avec suppression d'une source, négation intermédiaire, opposition
  finale, cycle, profondeur maximale et API avec Ollama interdit.
  La grammaire et l'échantillon de fiches restent bornés : absence de preuve
  n'est pas preuve d'absence. Il faut vérifier la vérité et le contexte des
  prémisses séparément ; ce n'est pas une validation scientifique.

## Lot 9 — Lecture native des documents joints

- `document_skill.py` : aperçu extractif (jusqu'à trois passages exacts),
  recherche littérale et comptage de mots du texte déjà extrait par Atlas.
  40 000 caractères au plus par fichier, 10 fichiers maximum, positions
  dans le texte et limite de lecture indiquées. Aucune synthèse factuelle
  inventée, aucune analyse de l'image ou de la mise en page.
- En mode strict, les demandes explicites de résumé, comptage et recherche
  ont une route native. Les autres demandes restent signalées comme non
  comprises ; aucun appel au LLM ni exécution d'instructions présentes
  dans un document. Les extraits sont affichés en texte littéral, sans
  interprétation Markdown ou création d'actions de fichier.
- La réponse utilise uniquement les fichiers explicitement joints,
  indépendamment de l'autorisation de consulter la mémoire générale.
  Le chemin natif conserve désormais les fiches de pièces jointes dans
  la discussion, comme le chemin habituel ; cela permet notamment leur
  suppression dans les conversations éphémères. Pas d'apprentissage du
  texte des pièces jointes par ACEE. Mode classique non modifié.
- Tests : provenance exacte des extraits, limites, recherche, comptage,
  refus d'ordres hors grammaire et des images, API sans LLM, vérification
  de la suppression des pièces jointes et de l'absence de persistance
  hors du dossier fichiers pour une discussion éphémère.

## Lot 10 — Composition de programmes Python natifs

- `code_pipeline.py` : à partir d'une demande explicite, Atlas assemble
  deux à quatre opérations typées du registre (filtre des nombres
  premiers, nombres positifs, déduplication, tri, inversion, somme,
  comptage). Une opération renvoyant un entier termine la chaîne.
  La fonction générée traite une liste de 1000 entiers au plus, bornés
  à ±1 000 000, sans modification de l'entrée.
- La demande ne fournit que des identifiants de primitives ; aucun
  fragment de code utilisateur n'est inséré ou exécuté. Le programme
  généré est contrôlé sur 40 cas, avec un oracle distinct et vérification
  de la non-mutation. Tout échec entraîne l'abstention. Huit compositions
  du banc journalier (320 cas) et toutes les compositions valides de
  deux opérations testées. La demande incompatible est refusée.
- Exemple : « Écris une fonction Python pour supprimer les doublons
  puis trier la liste puis calculer la somme ». Disponible en mode
  strict, même avec mémoire désactivée. Le Studio habituel et les choix
  de modèles restent intacts. Le panneau de progrès affiche les mesures.
- C'est une synthèse combinatoire bornée de savoir-faire écrits, non
  une compréhension universelle ou une capacité à inventer des
  algorithmes quelconques. Les étapes non reconnues ne sont pas exécutées.

## Lot 11 — Recherche des sigles à partir de la mémoire web

- `web_claims.py` / `web_aliases.py` : reconnaissance de développements
  explicitement écrits (« RAM signifie mémoire vive ») parmi les
  fiches publiques actives dont l'empreinte est intacte. Aucune
  synonymie déduite d'une proximité de texte ou d'un seul mot.
- Une question explicite sur un sigle retrouve les passages originaux.
  Avec un seul développement, Atlas retrouve aussi des extraits web
  pertinents sur le terme développé. Si plusieurs développements
  existent, ils sont présentés sans choix automatique ; plusieurs
  langues ou synonymes peuvent être compatibles et ne sont donc pas
  déclarés contradictoires. Les instructions présentes dans le texte
  ne sont pas exécutées ni converties en expansions.
- Mode strict, programme web et mémoire autorisés uniquement. Aucune
  persistance de nouvelles données, de poids ou de faits. Les fiches
  désactivées/modifiées disparaissent immédiatement des résultats.
  Le nombre de développements déclarés apparaît dans le bilan web.
- Tests de correspondance, ambiguïté, retrait, instruction parasite,
  confidentialité et API sans LLM. Ce mécanisme d'association
  documentaire est borné et non une recherche sémantique générale.

## Lot 12 — Interprète de programmation appris et révision de programmes

- `program_language.py` : apprentissage discriminant local à partir de
  45 formulations étiquetées. Prototypes par classe, caractéristiques
  lexicales et sous-mots ; seuils calibrés sur un jeu distinct. Les
  opérations acceptées doivent également satisfaire un garde sémantique
  explicite (polarité des filtres, choix du tri, type de transformation).
  Il ne faut pas confondre « retirer les négatifs » et « garder les
  négatifs ». Les formulations inconnues ou incompatibles sont refusées.
  L'examen séparé mesure 16/22 formulations comprises correctement,
  6 abstentions, 12/12 abstentions hors domaine. Il ne prouve pas une
  compréhension générale. Aucune conversation n'est utilisée pour
  entraîner cet interprète de départ.
- Le registre Python ajoute filtrage pair/impair/négatif et tri décroissant.
  Le plan peut être exprimé par plusieurs formulations, avec conjugaison
  et séparateurs explicites ; les étapes restent typées. Le banc journalier
  passe à 12 compositions et 480 contrôles.
- `program_workbench.py` : en mode strict et avec mémoire autorisée,
  reprendre le programme du dernier échange de cette même discussion,
  ajouter/retirer une étape puis revalider, ou tester un plan sur une
  liste JSON d'au plus 100 entiers bornés. Un programme n'est jamais
  reconstruit en exécutant le contenu du chat : seul le registre
  compile des fragments du dépôt. Le résultat réel doit correspondre
  à l'oracle distinct ; l'entrée n'est pas modifiée. Changement de
  sujet, discussion exclue ou éphémère, absence de mémoire : pas de
  reprise. Aucun projet ou fichier utilisateur n'est exécuté.
- Le bilan des reformulations est affiché dans « Ses progrès ».
  Tests unitaires et HTTP, moteur LLM interdit, négations, confusion
  d'intention, données de test, modification et contexte. Le Studio
  complet et le fonctionnement avec Ollama sont inchangés ; la
  programmation universelle autonome reste à développer.

## Lot 13 — Orchestrateur natif multidomaine

- `native_router.py` centralise l'ordre des routes du chat strict :
  ACEE, compétences Python, interprètes, mémoire, reprises, raisonnement
  conditionnel. Les demandes simples gardent leur fonctionnement.
- Un plan explicite (« Réponds aux questions suivantes : » suivi de
  lignes ou de demandes séparées par un point-virgule) peut traiter
  deux à cinq demandes indépendantes de domaines différents, sans LLM.
  Chaque sous-demande a une route et un statut ; une abstention ne
  bloque pas les autres. Le plan ne transfère pas de données ou de
  réponses entre sous-demandes, ne fait pas de reprise de contexte ni
  d'exécution de projet. Pas d'observation du texte agrégé ambigu ;
  aucune promotion des réponses en connaissances.
- Les sources portent un numéro de sous-demande dans le panneau,
  les extraits restent inchangés. Aucune mémoire consultée si le chat
  est exclu/éphémère ou que la mémoire est désactivée. Les routes
  de proposition de tâches et les experts ne prennent pas la priorité
  sur un plan explicite. Les fichiers joints restent traités par leur
  voie propre.
- Tests multidomaines (calcul, recherche documentaire, code, abstention)
  unitaires et HTTP avec interdiction du LLM. Cette orchestration est
  une étape vers la compréhension générale, non un moteur linguistique
  universel, ni une planification libre avec effets sur le système.

## Lot 14 — Réparation autonome bornée de programmes

- `code_pipeline.py` : variantes indépendantes pour la déduplication,
  le tri et la primalité. Si la première composition échoue aux
  contrôles, Atlas essaie une autre implémentation du même plan, sans
  modifier les sources du logiciel. Elle n'est proposée qu'après deux
  séries de 40 cas réussis, avec oracle indépendant et non-mutation
  des données. Si l'alternative échoue, abstention. Aucun texte
  utilisateur ne devient une instruction exécutée.
- La variante sélectionnée et le premier score sont visibles dans
  les métadonnées et le texte de la réponse ; le banc journalier
  contrôle également les variantes de repli. La reprise et l'essai
  de programme utilisent la variante effectivement proposée, pas
  le premier programme ayant échoué.
- Tests avec défaut volontaire du premier algorithme, double défaut,
  vérification de la variante utilisée sur une donnée explicite.
  Ce mécanisme relève de la sélection de stratégies écrites et
  vérifiées, pas de l'auto-modification générale du code d'Atlas,
  de la réparation de logiciels arbitraires ou du remplacement
  complet du Studio avec LLM.

### Lot 15 — Synthèse inductive extensible à partir d'exemples (note Claude)

- Base GitHub f5dc27c (lots précédents conservés) : les quatre workflows
  de ce SHA avaient réussi au moment de la reprise.
- Nouveau module `atlas/evolutive/synthesis.py` : recherche déterministe
  d'une expression typée par taille croissante, déduplication sur les
  signatures d'entraînement, 30 000 tentatives et 5 nœuds maximum.
  Une ou deux entrées entières ou textuelles, sortie entière, texte ou
  booléen ; aucune dépendance GPU, Ollama ou réseau. Les opérations
  sont des primitives, pas des solutions spécifiques à chaque demande.
- Format JSON ou lignes entrée -> résultat ; commandes explicites
  françaises et anglaises. Validation distincte, jamais utilisée pour
  la sélection du candidat. Si le premier candidat échoue, abstention
  sans nouvelle recherche sur les cas réservés. Le code Python émis
  provient exclusivement des patrons internes ; comparaison de
  l'artefact compilé avec l'oracle des exemples et l'interprète.
- Nouveau compteur journalier dans « Ses progrès », avec le style
  existant ; 3/4 fonctions du banc validées, une hypothèse ambiguë
  écartée. Tests supplémentaires sur cas inédits, entrées mixtes
  interdites dans un même rôle, rejet des doublons et de code injecté,
  limite de calcul, appel HTTP strict sans LLM, mémoire désactivée.
- Aucun changement de base de données, pas de sauvegarde autonome
  des exemples dans le corpus d'apprentissage ACEE, pas de modification
  du logiciel ou des projets utilisateur. L'historique normal du chat
  reste inchangé. Pas de nouvelle architecture neuronale fictive.
- Limites : apprentissage inductif dans une grammaire de taille bornée,
  pas de compréhension universelle, ni génération libre de projets,
  ni garantie de généralisation, ni langage naturel multilingue ouvert.
  Prochaine étape de recherche : types structurés, logique conditionnelle
  et boucles bornées, contrats vérifiables, intégration à l'atelier dans
  un environnement isolé et examens externes adaptatifs. Ne pas augmenter
  les scores en réutilisant le jeu réservé pour sélectionner les candidats.
  Conserver tous les modes existants et attendre la CI du nouveau SHA.

### Lots 16–19 — Contexte, corrections, petits programmes et contrôle (note Claude)

- **Lot 16 :** `context_learning.py` décrit la voie de réponse effective
  (« Qu'as-tu compris de ma demande ? ») et résout une reprise explicite
  vers un nouveau sujet documentaire (« Même question sur : ... »).
  Dernier échange natif seulement, provenance active relue, aucune
  résolution de coréférence arbitraire. Les autres moteurs conservent
  leur priorité hors commandes explicites.
- **Lot 17 :** les synthèses admissibles conservent leurs exemples dans
  les métadonnées de la discussion autorisée, pas dans la base évolutive,
  sans observation ACEE de ces commandes. Les corrections explicites
  enrichissent/remplacent les exemples d'entraînement ; de nouveaux
  contrôles sont obligatoires et distincts de tous les anciens.
  Les résultats réservés précédents non explicitement corrigés sont
  également contrôlés (régression), après sélection du candidat. Une
  fonction historiquement fausse ne peut être promue par sélection
  opportuniste de contrôles faciles. En cas de syntaxe invalide, le
  dernier jeu d'exemples est conservé. Pas de partage inter-chat,
  pas d'apprentissage dans un chat exclu/éphémère ou sans mémoire.
- **Lot 18 :** `structured_program.py` compose jusqu'à huit étapes
  map/filter/reduce de listes d'entiers, chaînes ou dictionnaires
  à valeurs scalaires. AST restreint, conditions, comparaison, calcul,
  lecture littérale des champs, agrégations, bornes de taille ; refus
  des imports, attributs, appels libres, comprehensions utilisateur,
  accès disque/réseau. Interprète et artefact compilé comparés aux
  résultats attendus par type et valeur. Aucun fichier/projet modifié.
  Le Python émis n'est pas un exécuteur de texte libre ; il est destiné
  aux entrées conformes, pas garanti sûr ou correct sur tous les futurs
  scénarios. Ne pas l'utiliser comme sandbox pour code arbitraire.
- **Lot 19 :** banc de quatre mini-applications synthétiques (stocks,
  capteurs, documents et scolarité), 12 contrôles intégrés ; test
  supplémentaire d'artefacts réels Python dans des processus -I -S
  avec dossiers temporaires, délai maximal et quatre entrées inédites.
  Ces tests ne sont pas un benchmark externe ni des projets complets.
  Les résultats du banc sont visibles dans le panneau existant avec
  le style existant. Tests API stricts avec moteur LLM interdit.
- Aucune nouvelle dépendance, aucun changement de thème/architecture
  graphique, aucune migration destructrice ; CPU/AMD/NVIDIA via les
  fonctions existantes restent disponibles. Aucun changement de règle
  de GPU ni de distribution. Conserver Ollama et les autres modes.
- **Limites et suite de recherche :** ces quatre lots implémentent
  des capacités bornées, pas la compréhension universelle, ni
  l'apprentissage autonome de tout savoir-faire, ni un développeur
  de logiciels généraliste. L'indépendance réelle nécessite à terme
  corpus et évaluations externes, apprentissage transférable, contrats,
  gestion de projets multifichiers, exécution de code non fiable dans
  un vrai bac à sable et validation auprès d'utilisateurs. Ne jamais
  annoncer 100 % d'indépendance sur la base de ces tests. Attendre la
  suite intégrale et CI de ce SHA avant toute publication.

### Correctif de validation avant publication

La suite intégrale du lot 15 (1522 tests, 40 ignorés sans PyTorch)
a détecté un seul échec : le libellé de la nouvelle suite de tests
synthesis manquait dans l'assistant de mise à jour. Ajouter aussi
autonomy_lots_16_19 dans AREAS, sans supprimer ou contourner le test
test_nom_comprehensible. La publication reste soumise à une nouvelle CI.
