# Dossier de transfert vers Claude

Le code à la racine est la livraison exacte de Atlas-MoE Ultimate v0.6.0.
Les fichiers ajoutés au transfert documentent le contexte et la suite du développement.

**Pour Claude Code :**
1. Décompresser cette archive dans un nouveau dossier.
2. Ouvrir ce dossier (celui contenant CLAUDE.md et le répertoire atlas) dans Claude Code.
3. Demander de lire CLAUDE.md et ATLAS_CONTEXTE_CLAUDE.md, puis de reprendre le travail sur la v0.7.
4. Commencer par les tests existants et l'audit, avant les nouveaux développements.

**Pour une conversation Claude :**
- Transférer le document de contexte séparé en premier.
- Transférer ensuite cette archive si l'interface accepte les ZIP. Sinon, utiliser le fichier texte des sources complètes fourni séparément, ou charger les dossiers source/tests/documents décompressés.
- Si le contexte est trop volumineux, fournir progressivement les fichiers indiqués dans l'inventaire.

Les archives v0.1–0.5 sont pour l'historique uniquement, ne pas les développer en parallèle.
Les modèles IA (poids), bibliothèques installées, données privées et secrets ne sont pas inclus.
Les dépendances devront être installées sur la machine cible. Aucune modification du code d'origine n'a été effectuée dans ce transfert.
