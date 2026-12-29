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
