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
