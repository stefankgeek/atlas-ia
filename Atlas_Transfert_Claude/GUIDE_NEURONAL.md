# Atlas-MoE — modèle local et évolution neuronale (v0.3.0)

## 1. Ce qu'est réellement Atlas-MoE

Atlas repose sur un **vrai modèle neuronal préentraîné Qwen3** qui s'exécute sur ton PC. Atlas crée une variante locale personnalisée, avec son identité et ses paramètres, à partir de ces poids. Il ne fait aucun appel obligatoire à ChatGPT, Claude, Gemini ou à une API de génération distante.

**Atlas-MoE n'est pas un modèle de fondation entraîné de zéro.** Le ZIP contient le logiciel, les scripts d'installation et d'entraînement, pas les dizaines de gigaoctets de poids. L'alias Ollama est une personnalisation locale initiale sans changement significatif des poids neuronaux. La première véritable modification de paramètres intervient lors d'un cycle LoRA réalisé sur ton GPU.

| Variante d'inférence | Base | Architecture | Taille approximative quantifiée téléchargée |
|---|---|---|---:|
| atlas-dense:1.7b | qwen3:1.7b | dense | 1,4 Go |
| atlas-dense:4b | qwen3:4b | dense | 2,5 Go |
| atlas-dense:8b | qwen3:8b | dense | 5,2 Go |
| atlas-dense:14b | qwen3:14b | dense | 9,3 Go |
| atlas-moe:30b | qwen3:30b | MoE | 19 Go |

Le vrai modèle Qwen3-30B-A3B comporte environ 30,5 milliards de paramètres, dont environ 3,3 milliards activés par token, et 128 experts dont 8 choisis par token. Ce n'est pas un modèle de 3 milliards de paramètres stockés : les poids des experts doivent être accessibles. Ces tailles indicatives correspondent aux variantes quantifiées Ollama, et non à toute la mémoire requise en exécution. Le contexte, le cache et le système consomment également de la mémoire. Les modèles Qwen3 sont distribués sous Apache 2.0 ; conserve les notices d'origine si tu redistribues des adaptations.

## 2. Installation simple — intelligence locale

1. Décompresse le ZIP entièrement dans un nouveau dossier. Ferme l'ancien Atlas.
2. Lance INSTALLER.bat (Python 3.12 64 bits et Ollama à jour nécessaires). Puis DEMARRER.bat.
3. Dans « Atlas-MoE & évolution », choisis Automatique et clique « Installer le modèle Atlas ». Le programme détecte la RAM et la VRAM NVIDIA, sélectionne une variante estimée compatible, télécharge ses poids et demande à Ollama de créer son alias local. Il vérifie l'architecture réelle déclarée par Ollama.
4. Retourne au chat et laisse le modèle sur Automatique (matériel). Atlas privilégie une variante Atlas installée et compatible. Un PC insuffisant pour le 30B utilisera explicitement une variante dense, jamais un faux MoE.
5. Le téléchargement de poids nécessite Internet. Après installation, désactive Internet dans le chat pour utiliser le modèle hors ligne.
6. Mesure la vitesse réelle dans Diagnostics → « Mesurer le modèle sélectionné ». Le débit en tokens/s est une mesure de vitesse, pas un score d'intelligence.

La sélection est une estimation conservatrice fondée sur le matériel disponible, et ne garantit pas la vitesse ou l'absence d'erreurs de mémoire. Les GPU AMD/Intel sont utilisables selon Ollama ; Atlas ne mesure pas leur VRAM dans ce prototype. Si le PC est juste en mémoire, sélectionne une variante plus légère.

## 3. Deux formes d'amélioration

### A. Mémoire permanente (pour tous les PC)

- La veille Internet déjà intégrée collecte des sources publiques sur les thèmes/domaines choisis ; active-la dans Apprentissage web.
- Dans une réponse, clique « Enseigner une correction » puis écris la réponse que tu as vérifiée. Atlas crée simultanément une connaissance locale, réutilisable immédiatement, et un exemple d'apprentissage validé.
- Dans Atlas-MoE & évolution, active « Retenir automatiquement les projets dont les tests ont réussi » si tu veux garder ces expériences de programmation. Cette option enregistre un extrait du projet avec son contexte et le résultat des tests. La réussite de tests générés ne constitue pas une preuve absolue, donc ces expériences ne deviennent pas automatiquement des cibles neuronales.
- Les documents, connaissances web et expériences peuvent contenir des erreurs. Le modèle traite leurs extraits comme des données à vérifier, pas des ordres. La mémoire n'est pas un changement de poids.

### B. Apprentissage neuronal (réel, optionnel, CUDA NVIDIA)

Le système entraîne un adaptateur LoRA de rang 8 sur les projections q/v des couches d'attention. Le moteur de base est quantifié NF4 par bitsandbytes lors du chargement. Les experts de la variante MoE restent ceux du modèle de base ; les matrices LoRA d'attention sont modifiées. Ce n'est pas un réentraînement de tous les paramètres ni de tous les experts.

Le processus d'entraînement nécessite beaucoup plus de ressources que l'inférence quantifiée Ollama : le checkpoint Transformers d'origine sera téléchargé une seule fois séparément, dans le profil utilisateur. Sa révision distante est fixée avant le téléchargement, puis les fichiers locaux sont vérifiés en structure. Le checkpoint n'est pas écrasé par les entraînements. Le format HF et le format Ollama sont distincts, et leurs révisions quantifiées peuvent différer.

**Profils prudents d'entraînement, indicatifs, pas des garanties (Go) :**

| Base HF | VRAM NVIDIA libre minimale estimée | RAM totale minimale estimée | Disque libre conseillé au téléchargement |
|---|---:|---:|---:|
| Qwen/Qwen3-1.7B | 8 | 10 | 9 |
| Qwen/Qwen3-4B | 12 | 16 | 15 |
| Qwen/Qwen3-8B | 20 | 24 | 27 |
| Qwen/Qwen3-14B | 32 | 40 | 42 |
| Qwen/Qwen3-30B-A3B | 44 | 64 | 95 |

Ces marges concernent la VRAM réellement libre sur une seule carte. Une carte annoncée à 8 Go peut ne pas avoir 8 Go libres. Suivant les versions/kernel, les tenseurs MoE et buffers d'activation peuvent dépasser ces estimations ; un OOM arrête le cycle sans activation. Le partage de VRAM entre PC et l'entraînement distribué ne sont pas implémentés. La v0.3 entraîne uniquement un GPU CUDA local. Les PC plus modestes continuent l'amélioration de la mémoire.

## 4. Préparer l'entraînement (optionnel)

1. Ferme Atlas. Lance INSTALLER_NEURONAL.bat. Le script crée un environnement Python séparé et installe PyTorch CUDA et Transformers/PEFT. Choisis la version CUDA adaptée à ton pilote ; consulte https://pytorch.org/get-started/locally/. Le diagnostic doit indiquer available=true.
2. Lance PREPARER_NEURONAL.bat. La variante d'entraînement est proposée automatiquement en fonction du GPU, de la RAM et du disque. Tu dois confirmer le téléchargement du checkpoint complet. Cette opération peut demander plusieurs dizaines de Go. Elle ne télécharge que la famille officielle Qwen3 prédéfinie.
3. Relance Atlas ; ouvre Atlas-MoE & évolution. Vérifie que le checkpoint est préparé, le matériel compatible et CUDA visible.
4. Ajoute des corrections vérifiées au fil du temps. Le jeu est dédupliqué par question normalisée ; une partition stable (environ 80/20) réserve des exemples de validation qui ne sont jamais entraînés. Minimum **20 exemples d'entraînement et 5 de validation** utilisables dans le contexte ; le total nécessaire peut être supérieur à 25.
5. Active « Réentraîner automatiquement » et enregistre. Tu peux conserver l'activation automatique des candidats validés ou la désactiver pour les activer manuellement.
6. Le planificateur se déclenche uniquement lorsque Atlas fonctionne, qu'il est disponible depuis au moins 10 minutes, que le délai minimal est écoulé, que de nouveaux exemples ont été ajoutés et que les prérequis matériels sont respectés. Il suspend/annule sur batterie détectée, annulation utilisateur, arrêt de l'application ou après huit heures. Il n'exécute pas de commandes hôte générées par le modèle. Pour démarrer immédiatement : Entraîner maintenant.
7. Le moteur Ollama d'Atlas est déchargé avant le cycle afin de libérer la mémoire. Les requêtes d'Atlas attendent la fin de l'entraînement. Les autres applications du PC peuvent néanmoins utiliser des ressources ; contrôle l'utilisation et arrête si nécessaire.

## 5. Comment Atlas décide si une nouvelle version est meilleure

Pour une même base HF et le même jeu de validation, le processus calcule :

1. La perte moyenne des tokens de la réponse sur un jeu distinct avant l'adaptation ; les tokens du prompt sont masqués dans les labels.
2. Les résultats d'une suite de huit petits tests déterministes (calcul, logique, code).
3. Entraînement supervisé des matrices LoRA (AdamW, lot de taille 1 et accumulation de gradients).
4. Les mêmes mesures après l'entraînement.
5. Acceptation seulement si la perte de validation diminue d'au moins 2 % **et** aucun test auparavant réussi ne devient incorrect, avec au moins cinq exemples de validation utilisables. Le processus vérifie la cohérence du rapport avant promotion.

Le résultat est enregistré avec son parent et sa révision de base. Aucune modification du modèle déjà actif si le candidat est refusé ou si le cycle échoue. La version active peut être remplacée automatiquement si l'option est autorisée ; sinon sélectionne un candidat accepté, ou Revenir au modèle de base. Au prochain chat en mode Automatique, une adaptation active et compatible est chargée dans un processus neuronal privé (stdin/stdout), sans serveur distant et avec HF offline/local_files_only. Le modèle adapté fonctionne également pour le Studio, même si les sorties JSON peuvent nécessiter les tentatives de correction habituelles.

**Attention :** il s'agit d'une petite suite de régression et d'une mesure de perte, non d'une preuve d'amélioration générale ou d'un niveau supérieur à ChatGPT. Le premier cycle compare le checkpoint HF d'origine, pas nécessairement le modèle quantifié Ollama de la même famille. Une adaptation peut améliorer le jeu de validation tout en dégradant d'autres tâches, notamment si les corrections sont fausses ou trop homogènes. Les versions sont conservées et l'activation est révocable. Le logiciel ne prétend pas s'inventer de nouvelles architectures ou s'auto-réécrire.

## 6. Confidentialité et stockage

- Bases, correctifs, rapports et modèles dans `%LOCALAPPDATA%\Atlas IA Local\neuronal\`. Base mémoire et corrections dans atlas.sqlite3.
- Les poids HF sont téléchargés avec consentement ; l'entraînement et l'inférence des adaptations utilisent les fichiers locaux et ne transmettent pas les données au Hub. Les journaux sont locaux. Les dossiers ne sont pas chiffrés par Atlas : protège ton compte Windows.
- Les corrections ne sont pas envoyées aux nœuds de calcul. Si tu actives les experts réseau dans un chat, seules les données explicitement autorisées pour cette tâche sont communiquées.
- Supprimer une correction via le menu Évolution retire son exemple et sa note, mais **ne désapprend pas un adaptateur déjà entraîné**. Pour retirer son influence, reviens au modèle de base et réentraîne un nouvel adaptateur avec un autre jeu de données. Ne sauvegarde pas de secrets dans les corrections.
- Le stockage de versions peut grossir ; ne supprime pas manuellement les fichiers d'une version active. Sauvegarde le dossier neuronal + la base SQLite après avoir fermé Atlas.

## 7. Validation et limites du prototype

La logique de profils, création d'alias (API simulée), génération/évaluation du jeu, décision de promotion et retour en arrière a été testée automatiquement. Aucun GPU adéquat, Ollama, PyTorch, Transformers ou Docker n'était disponible dans l'environnement de développement ; la création réelle de l'alias, le téléchargement des checkpoints, la compatibilité des dépendances CUDA/PEFT et l'entraînement sur Qwen3 doivent être validés sur ton PC avant une utilisation régulière. Cela inclut particulièrement le modèle MoE 30B. L'installation optionnelle peut demander un ajustement de versions compatible avec ton pilote. Atlas reste utilisable avec Ollama et la mémoire même si cette branche expérimentale ne fonctionne pas.

Sources :
- https://huggingface.co/Qwen/Qwen3-30B-A3B
- https://ollama.com/library/qwen3
- https://docs.ollama.com/api/create
- https://huggingface.co/docs/peft/package_reference/lora
- https://huggingface.co/docs/transformers/main/quantization/bitsandbytes
- https://pytorch.org/get-started/locally/
