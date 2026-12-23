# Atlas v0.7 — skills, agents, langages et évolution autonome

Version du 20 décembre 2026. Elle s'installe et se lance comme la v0.6 (`INSTALLER.bat`, puis
`DEMARRER.bat`). Les données existantes sont conservées : la v0.7 ajoute des fichiers au dossier de
données sans rien modifier d'autre.

## Nouveautés

| Domaine | Ce qui change | Guide |
|---|---|---|
| Skills et agents | Onglet « Skills & agents », pack Atlas (12 agents, 6 skills), création et modification manuelles | GUIDE_SKILLS.md |
| Import GitHub | 19 dépôts sous licence libre (plus de 1 100 skills et 700 agents), plus de 5 000 skills avec la grosse collection, dépôts ajoutables | GUIDE_SKILLS.md |
| Chat | Choix automatique de l'agent et des skills à chaque message, sélecteur d'agent, skills utilisés affichés | GUIDE_SKILLS.md |
| Projets | Propositions de skills selon les fichiers d'un dossier | GUIDE_SKILLS.md |
| Studio | 18 langages, bibliothèques Python/JavaScript à la demande, agent et skills dans le cahier des charges | GUIDE_LANGAGES.md |
| Documentation | Pack documentation officielle des langages pour la veille | GUIDE_LANGAGES.md |
| Évolution | Atlas crée, teste et améliore ses skills ; versions, journal, retour arrière, 3 niveaux d'autonomie | GUIDE_SKILLS.md |

## Premiers pas

1. Lance Atlas et ouvre **Skills & agents**.
2. Clique sur **Importer / mettre à jour** : quelques minutes suffisent avec les sources par défaut.
   Le pack de départ s'active tout seul.
3. Dans le chat, laisse **Agent : Automatique** et la case **Skills** cochée. Sous chaque réponse,
   Atlas indique les skills et l'agent qu'il a utilisés.
4. Pour un projet existant : **Proposer des skills pour un projet**, puis indique son dossier.
5. Facultatif : télécharge un modèle d'embeddings (par exemple `nomic-embed-text`) et indique son
   nom dans « Choix automatique », pour un choix fondé aussi sur le sens.
6. Pour le Studio, lance `PREPARER_TESTS.bat` et choisis les langages voulus.

## Ce qui a été vérifié, et ce qui ne l'a pas été

- 126 tests automatiques : tous réussis, 5 ignorés (dépendances neuronales absentes).
- Les vrais conteneurs Docker de 11 langages ont été essayés, ainsi que l'installation réelle de
  bibliothèques (pip et npm).
- L'interface a été rendue dans Chromium, en largeur ordinateur et mobile.
- **Pas vérifié** : Windows, le téléchargement ZIP depuis GitHub (bloqué dans l'environnement de
  test, le secours git a fonctionné), et un vrai modèle Ollama pour la rédaction et l'évaluation
  des skills. C# est reporté. Détails dans VALIDATION.txt.

## Prochaine étape du plan

Mémoire vectorielle longue (Qdrant ou LanceDB), routeur de modèles, multimodal (Whisper, Piper,
génération d'images), outils via MCP, LoRA de nuit à partir des tâches réussies.
