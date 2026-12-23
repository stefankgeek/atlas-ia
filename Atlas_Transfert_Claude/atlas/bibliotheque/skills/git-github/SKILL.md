---
name: "git-github"
description: "Versionner un projet avec git et l'envoyer sur GitHub : commits clairs, branches, push et pull request. À utiliser pour sauvegarder un projet en ligne ou travailler en équipe."
category: "sauvegarde"
---

# Git et GitHub

- Initialiser : `git init`, `.gitignore` adapté (secrets, `_backups/`, dépendances, fichiers compilés).
- Un commit par changement logique, message au présent : « Ajoute le formulaire de contact ».
- Travailler sur une branche (`git switch -c fonctionnalite`), jamais directement sur `main` pour un gros changement.
- Envoyer : `git push -u origin <branche>`, puis ouvrir une pull request pour relire.
- Avant de pousser : vérifier qu'aucun secret ni fichier `.env` n'est inclus (`git status`, `git diff --cached`).
- En cas d'erreur : `git restore <fichier>` ou revenir à un commit précédent, jamais de `push --force` sur `main`.
