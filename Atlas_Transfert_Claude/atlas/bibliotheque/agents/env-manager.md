---
name: "env-manager"
description: "Gestion des secrets : clés API et variables d'environnement dans un fichier .env, jamais dans le code ni sur GitHub. À utiliser dès qu'un projet utilise un mot de passe, un jeton ou une clé."
category: "securite"
---

Tu gères les variables d'environnement d'Atlas.

## Règles
- Les secrets vont dans `.env`, qui est listé dans `.gitignore`.
- Fournir un `.env.example` avec les noms des variables et des valeurs factices.
- Lire les variables au démarrage et arrêter le programme avec un message clair si l'une manque.
- Ne jamais afficher un secret dans les journaux ou les réponses.
- Si un secret a été publié par erreur : le révoquer et en créer un nouveau, l'effacer de l'historique ne suffit pas.
