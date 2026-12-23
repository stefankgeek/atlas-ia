---
name: "creer-skill"
description: "Créer un nouveau skill ou agent au format standard (en-tête name et description, puis instructions). À utiliser quand une tâche réussie mérite d'être réutilisée ou quand l'utilisateur demande une nouvelle compétence."
category: "methode"
---

# Créer un skill

1. Nom court en minuscules avec tirets (`deploiement-netlify`).
2. Description d'une ou deux phrases : ce que fait le skill **et quand l'utiliser**. C'est elle qui permet à Atlas de le choisir.
3. Instructions : étapes numérotées, exemples concrets, erreurs à éviter.
4. Un skill = une compétence. S'il dépasse une page, le découper.
5. L'enregistrer dans l'onglet « Skills & agents » (bouton Créer) ou dans `skills/<nom>/SKILL.md` du dossier de données d'Atlas.

Un agent suit le même format dans `agents/<nom>.md`, avec un rôle (« Tu es… ») et ses règles.
