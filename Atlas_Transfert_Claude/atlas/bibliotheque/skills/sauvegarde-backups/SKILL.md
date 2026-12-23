---
name: "sauvegarde-backups"
description: "Sauvegarder les fichiers dans _backups/ avant chaque modification et savoir les restaurer. À utiliser systématiquement avant de modifier un fichier."
category: "sauvegarde"
---

# Sauvegarde avant modification

1. Créer `_backups/AAAA-MM-JJ_HHMM/` à la racine du projet.
2. Y copier chaque fichier qui va changer, en gardant son chemin relatif.
3. Vérifier que les copies existent et ont la même taille.
4. Ajouter `_backups/` au `.gitignore` (les sauvegardes restent locales).
5. Faire la modification.

Restauration : recopier les fichiers depuis le dossier daté choisi, puis relancer les tests.
