# Atlas IA : consignes pour Claude Code et les autres assistants de code

Numéro de la version en cours : `atlas/__init__.py`. Nouveautés : [HISTORIQUE.md](HISTORIQUE.md). Présentation complète : le `README.md` à la racine du dépôt.

## Mission

Atlas est un assistant IA personnel et local, pour Windows, entièrement en français. Il est utilisé tous les jours : on améliore le logiciel réel, on ne repart pas de zéro et on ne livre ni écran factice ni simple étude.

L'objectif de fond reste un cerveau neuronal local, réparti entre les appareils que la personne a volontairement reliés. Il faut toujours distinguer :
1. la répartition réelle des poids et du calcul d'un même modèle (objectif principal) ;
2. plusieurs modèles ou agents indépendants, qui s'ajoutent sans être ce cerveau partagé ;
3. la mémoire et les fiches, qui ne changent pas les poids ;
4. l'entraînement réel : LoRA, morceau par morceau, petits réseaux ;
5. taille, mémoire, vitesse et consommation, qui sont des mesures différentes.

## Où est le code

| Chemin | Rôle |
|---|---|
| `atlas/server.py`, `atlas/assistant.py` | Serveur local et déroulement d'une réponse |
| `atlas/comprehension.py`, `conversation.py`, `direction.py`, `routeur.py` | Comprendre la demande, garder le fil, règles de la personne, choix de l'IA |
| `atlas/static/` | Interface, sans étape de compilation |
| `atlas/manuel/` | Fiches du manuel intégré et lexique |
| `atlas/evolutive/` | Intelligence évolutive : ACEE, DNGE, ANRE, Guardian et moteurs natifs sans modèle de langage |
| `atlas/morceaux.py`, `evolution.py`, `neural_runtime.py` | Entraînement de l'IA, examen, retour en arrière |
| `atlas/tableau.py`, `tableau_questions.py` | « Tableau de notes » : mêmes 40 questions pour Atlas et d'autres IA |
| `atlas/puissance.py` | Menu « Configuration » : puissance, profils, horaire |
| `atlas/parc/`, `cluster.py` | Mini-datacenter et PC reliés |
| `atlas/vault.py` | Sauvegardes sur disques et NAS |
| `atlas/plugins.py`, `plugin_*.py`, `mcp.py` | Plugins : catalogue (`outils/catalogue_plugins.py`), installation, choix, connecteurs |
| `atlas/ajouts.py`, `capacites.py`, `programme.py` | Fonctions ajoutées à la demande (modules isolés), fiche donnée à toutes les IA, copie de travail du programme |
| `atlas/online.py`, `connexions/` | IA en ligne facultatives |
| `atlas/updater.py`, `verification.py` | Mise à jour et contrôle de l'essentiel |
| `../bureau/` | Fenêtre Windows (Tauri) |
| `../outils/` | Essais réels, captures, fabrication d'une version |

Données de la personne : `%LOCALAPPDATA%\Atlas IA Local`, jamais dans ce dossier.

`GUIDE_V05.md` à `GUIDE_V08.md` et `historique_versions/` décrivent d'anciennes versions. Ils servent à comprendre d'où vient le projet, pas son état actuel.

## Confidentialité du dépôt public

Ce dépôt est public. Ne jamais y écrire d'échange avec le propriétaire : ni ses phrases ou ses demandes, ni son prénom, ni son matériel ou ses projets personnels, ni un lien vers une session ou une discussion Claude. Cela vaut pour les fichiers, les tests, les messages de commit, les PR, les issues, les commentaires et les notes de version. Décrire seulement ce que le programme fait.

## Règles de développement

- **Ne jamais perdre les données de la personne** : modèles, réglages, mémoire, corpus. Toute migration se fait avec une sauvegarde.
- **Garder ce qui existe** : fonctions, modes et thèmes restent, sauf demande contraire.
- **Local par défaut**. Les IA en ligne sont coupées au départ et gratuites uniquement : pas d'OpenRouter ni d'appel payant, un module par fournisseur, secours local, jamais de mémoire ni de notes envoyées. Leurs réponses ne servent à l'entraînement que si le droit est établi.
- **Appareils** : inscription volontaire, connexion chiffrée et authentifiée, aucun service RPC brut exposé, limites choisies par la personne. Le RPC de llama.cpp reste expérimental.
- **Code produit par une IA** : essayé dans un environnement isolé. Jamais de secret dans le dépôt, les journaux ou les archives.
- **Matériel varié** : Windows d'abord, avec ou sans carte graphique, NVIDIA ou AMD. Un calcul peut arrêter net le programme sur certains processeurs : essaie-le dans un programme à part (voir `best_type` dans `atlas/morceaux.py`).
- **Honnêteté** : séparer ce qui est codé, essayé, simulé ou non vérifié. Ne jamais inventer un résultat, une vitesse ou un test. Les moteurs natifs sont bornés et ne remplacent pas un modèle de langage.
- Plusieurs assistants travaillent sur ce dépôt : regarde les branches et demandes de fusion ouvertes, et n'écrase jamais les commits d'un autre.

## Toute modification met l'aide à jour

Dans la même version, quand c'est concerné : fiches du manuel, lexique et captures, boutons « i », infobulles, guide « Premiers pas », `docs/FONCTIONS.md` (chaque fiche y est citée) et README (court : seulement les nouveautés de la dernière version, les précédentes vont dans `docs/ANCIENNES_NOUVEAUTES.md`). Ensuite, à la racine du dépôt :

```bash
python outils/aide_github.py    # réécrit docs/MANUEL.md
```

Écris court, avec des mots simples.

## Tester

Depuis ce dossier :

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m atlas.verification
```

Sans PyTorch, les tests neuronaux sont ignorés : ils demandent aussi `torch` et `requirements-pipeline.txt`. Chaque correction ajoute son test. Un nouveau fichier de tests a aussi son nom dans `AREAS` de `atlas/updater.py` ; s'il entraîne un réseau, ajoute-le à l'étape `neurones-cpu` de `.github/workflows/release.yml`. Un test qui échoue se répare, il ne se désactive pas.

## Publier

1. Changer le numéro dans `atlas/__init__.py`, `atlas/evolutive/__init__.py` et l'en-tête de `atlas/static/index.html`, ainsi que dans `../bureau/src-tauri/` si la fenêtre change.
2. Ajouter une section en haut de `HISTORIQUE.md`, et ce qui a été vérifié ou non dans `VALIDATION.txt`.
3. Attendre que tous les essais GitHub réussissent, puis fusionner sur `main`.
4. Lancer le workflow « Version Atlas » avec « Publier », seulement avec l'accord de la personne.
