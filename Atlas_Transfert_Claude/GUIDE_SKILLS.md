# Skills et agents dans Atlas

Atlas gère des **skills** (compétences) et des **agents** (spécialistes) au format Markdown
standard, le même que celui des dépôts publics (Agent Skills, sous-agents Claude Code).
On peut donc en ajouter par simple copie de dossier, en créer depuis l'interface, ou en
importer des milliers depuis GitHub.

## Où sont les fichiers

Dans le dossier de données d'Atlas (`%LOCALAPPDATA%\Atlas IA Local\` sous Windows) :

| Dossier | Contenu | Modifiable |
|---|---|---|
| `skills/<nom>/SKILL.md` | Tes skills | Oui, à la main ou dans l'interface |
| `agents/<nom>.md` | Tes agents | Oui |
| `skills/_bibliotheque/<source>/` | Skills importés de GitHub, avec `LICENSE.txt` et `SOURCE.json` | Remplacés à chaque mise à jour |
| `agents/_bibliotheque/<source>/` | Agents importés | Remplacés à chaque mise à jour |
| `skills_state.json` | Ce qui est activé ou désactivé | Par l'interface |
| `skills_index.npz` | L'index par le sens, recalculable | Non |
| `skills_choix.json` | Tes avis, avec les seuls mots utiles de chaque demande | « Oublier mes avis » |
| `skills_corbeille/` | Copies de sauvegarde avant modification ou suppression | — |

Le pack Atlas (12 agents et 6 skills) est fourni dans `atlas/bibliotheque/` et reste en
lecture seule : pour le modifier, utilise « Copier pour modifier ».

## Format d'un fichier

```markdown
---
name: deploiement-netlify
description: Déployer un site statique sur Netlify. À utiliser quand l'utilisateur veut mettre un site en ligne.
---

1. Vérifier que le build fonctionne…
```

La description est essentielle : c'est elle qui permettra à Atlas de choisir le bon skill
(voir « Choix automatique » plus bas). Après une modification à la main, clique sur
**Recharger** dans l'onglet.

## Pack de départ

- **Agents Atlas** : cto, project-manager, backup, design, marketing, security, database,
  tester, docs, game-engineer, mobile, env-manager.
- **Skills Atlas** : plan-avant-action, todo-projet, sauvegarde-backups, git-github,
  choisir-skills, creer-skill.
- Après le premier import, environ 27 skills et 15 agents choisis dans les dépôts publics sont
  activés (Superpowers, Anthropic, UI/UX Pro Max, Marketing Skills, OWASP, jeu vidéo, VoltAgent).
  Tes choix manuels ne sont jamais écrasés.

## Import depuis GitHub

Onglet **Skills & agents → Import depuis GitHub → Importer / mettre à jour**.

- 19 dépôts sous licence libre sont cochés par défaut (environ 1 160 skills et 730 agents
  lors de l'essai du 20/12/2026). La grosse collection `sickn33/agentic-awesome-skills`
  (archive d'environ 700 Mo, plus de 4 000 skills supplémentaires) est décochée par défaut.
- Tu peux ajouter n'importe quel dépôt `propriétaire/nom` ; sa licence est détectée à l'import.
- **Licences** : seuls MIT, Apache-2.0, BSD, ISC, CC0, CC-BY et CC-BY-SA sont acceptés. Un
  skill sans licence reconnue ou marqué « Proprietary » est ignoré. La licence et l'adresse
  d'origine de chaque élément sont conservées et affichées.
- **Sécurité** : seuls les fichiers Markdown et les licences sont extraits de l'archive. Les
  scripts d'origine ne sont ni copiés ni exécutés ; les skills qui en avaient portent la
  mention « scripts d'origine non importés ».
- Les éléments importés arrivent **désactivés** (sauf le pack de départ). Coche ceux qui t'intéressent.
- Mise à jour automatique optionnelle, tous les 1 à 90 jours.
- Téléchargement : archive ZIP depuis `codeload.github.com`, ou `git clone --depth 1` si le
  ZIP échoue et que git est installé.

## Choix automatique dans le chat (lot 2)

- À chaque message, Atlas choisit **l'agent** et **les 3 skills activés** les plus pertinents
  (réglable de 0 à 6) et les ajoute à sa consigne. Les skills désactivés ne sont jamais utilisés.
- Le choix se fait par mots-clés, avec un petit dictionnaire français → anglais, qui reconnaît aussi
  les verbes conjugués et les fautes de frappe. Deux copies de la même fiche ne sont jamais prises ensemble.
- **Tout sélectionner / Tout désélectionner** agit sur toute la liste filtrée, demande ton accord pour les
  fiches importées, et s'annule.
- **Indexer les skills et agents** ajoute le choix par le sens, avec `paraphrase-multilingual` (563 Mo,
  français et anglais), que le bouton installe. Calcul sur le processeur, en arrière-plan, avec pause.
- **Bon choix / Mauvais choix**, sous une réponse, compte aussitôt pour les demandes proches. À partir de
  24 avis, un petit réseau de neurones s'entraîne ; il ne sert que s'il fait mieux à un examen.
- Sous la zone de saisie : **Agent** (Automatique, Aucun ou un agent précis) et la case **Skills**
  pour couper le mécanisme. Sous chaque réponse, Atlas affiche les skills et l'agent utilisés.
- La place accordée aux skills dépend du contexte : rien à 2 048 jetons, environ 1 800 caractères
  à 4 096, 6 000 à 8 192 et 12 000 au-delà.
- **Proposer pour un projet** : indique un dossier ; Atlas reconnaît le type de projet
  (package.json, project.godot, android/, .env, Dockerfile…) et propose les agents et skills
  adaptés, que tu actives d'un clic.

## Créer à la demande (v0.39.0)

- **Dans la discussion** : « Crée un agent qui… », « Crée un skill pour… ». L'IA locale rédige, tu relis, « Ajouter à Atlas »
  range et active. « Retirer » met la fiche dans `skills_corbeille/`.
- **Sous une réponse** : « En faire un skill » ajoute la méthode en un clic.
- **À la main** : formulaire avec modèles et bouton « Essayer ». **Depuis un fichier** : `.md`, `.zip` ou `.skill`, toujours éteint à l'arrivée.
- Un agent a trois lignes de plus dans son en-tête :

```markdown
skills: "user:skill:relecture-devis, plan-avant-action"
ia: "qwen3:8b"
droits: "dossier, web, memoire"
```

  `skills` accepte un identifiant ou un nom. `ia` est une IA locale installée, sinon le choix est automatique. `droits` est un
  **plafond** pour « Confier un travail » et les tâches programmées ; `aucun` interdit tout, et sans cette ligne l'agent ne limite rien.
  Valeurs : dossier, ecriture, web, code, memoire, connecteurs, google, google_ecrire, navigateur, pc.
- Un agent écrit par Atlas reçoit toujours `dossier, web, memoire` : c'est le code qui l'impose, pas l'IA.

## Évolution autonome (lot 4)

Atlas peut **créer** et **améliorer** ses propres skills.

- **Créer** : après un projet réussi du Studio, ou d'après une méthode réussie trois fois dans « Confier un travail ».
- **Tester** : chaque skill peut avoir des tests (`tests.json`, ou dans le formulaire :
  `question => mot1, mot2`). Le score vérifie deux choses : le skill est-il choisi pour ces
  questions, et la réponse du modèle local contient-elle les mots attendus ?
- **Améliorer** : bouton « Améliorer ». Le modèle réécrit le skill d'après les tests échoués, et la
  nouvelle version ne remplace l'ancienne que si son score est meilleur.
- **Niveaux d'autonomie**, que toi seul peux changer :
  - *Proposer* : tout reste en brouillon jusqu'à ta validation.
  - *Semi-auto* (par défaut) : un brouillon s'active seul si son score atteint 60 %.
  - *Auto* : tout s'active, et les skills qui ont des tests sont améliorés régulièrement.
- **Versions et retour arrière** : chaque changement est copié dans `skills_versions/` et noté dans
  le journal (`skills_journal.jsonl`). Si git est installé, il est aussi commité dans un dépôt git
  local du dossier de données, qui ne suit que tes skills et agents. « Revenir à cette version »
  restaure n'importe quel état.
- **Garde-fous techniques** : le modèle ne touche jamais aux fichiers, il produit du texte rangé
  dans `skills/_brouillons`. Le pack Atlas, les skills importés et les réglages d'autonomie ne sont
  jamais modifiés par lui. Les noms protégés (security, env-manager, backup, cto) reçoivent le
  suffixe `-atlas`, et un skill créé par Atlas ne contient jamais de script.

## Ce qui reste à faire (lots suivants)

- Étape 7 du plan : mémoire vectorielle longue, routeur de modèles, multimodal, outils MCP.

## Vérification

```
python -m unittest tests.test_skills tests.test_skill_select tests.test_skill_evolution tests.test_createur tests.test_languages tests.test_http -v
```
