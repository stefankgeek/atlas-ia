# Note pour Claude — 0.67.0-exp, candidate autonome
Base de développement : 1f329b50bb9a267f4092f5b3abce1e21bd4d0965 (PR 57,
0.66 après correctif de l'assistant de mise à jour). Conserver toutes les
fonctionnalités, l'apparence et les formats de données existants. Pas de
dépendance nouvelle, pas de migration destructrice, pas de modification
des limites Guardian, pas d'appel LLM dans les voies strictes nouvelles.

## Axes regroupés
1. Collaboration : `evolutive/cooperation.py` compose une liste de 1–8
   étapes explicites par références $1 à $8 vers une étape antérieure.
   Le calcul exact vérifie la chaîne. Le cache d'expert existant peut confirmer
   chaque étape sans inférence dans le chat ; chaque voie et chaque identifiant
   réellement consulté est distingué. Ne jamais présenter cela comme un MoE
   neuronal conjoint ou une inférence en direct. Les comptes d'experts ne
   sont pas modifiés, y compris dans les chats exclus.
2. Langage : deux formulations limitées FR/EN pour hexadécimal + addition,
   plus format JSON explicite ; réponse native rédigée avec les valeurs.
   Aucun remplacement de la génération du LLM dans les questions libres.
3. Savoir-faire : nouveau domaine ACEE (trois niveaux) avec exercices
   générés, calcul exact indépendant, entraînement/examen et révision
   existants ; les sujets web de bases et logique numérique peuvent
   orienter le programme. Nouvel exercice DNGE/ANRE `parité-hex-somme`,
   4096 entrées distinctes des exercices isolés, trois partitions.
4. Programmation : `Projet natif :` reçoit le même schéma que le programme
   structuré de la 0.66. Propose traitement.py, main.py et tests à partir
   du code généré et validé par les deux moteurs ; aucun fichier écrit
   sur le PC et aucun code libre exécuté. Les tests générés réutilisent
   les contrôles utilisateur, ne pas les compter comme nouveaux examens.
5. Distribution : à chaque tour fédéré, validation locale de la moyenne
   et repli individuel ou ancien modèle si dégradation. Le test scellé
   reste réservé à l'intégration finale. Protocoles et machines existants.
   Cela ne crée ni VRAM partagée universelle ni nouveaux pilotes mobiles.
6. Neuroplasticité et métacognition : l'amorce d'encodeur d'octets
   depuis un réseau hexadécimal actif et validé (>=90 %) ne copie ni
   sa tête ni ses exemples. Uniquement dimensions identiques, donneur
   intact, comparaison à même architecture, graine et pas avec candidat
   frais ; sélection sur validation avant test scellé. Pas de garantie
   de gain. Conserve l'historique de plasticité lors de la mise en repos.
   Le domaine ACEE nouveau entre dans le bilan et le choix d'apprentissage
   existants. Aucun score n'est inventé.
7. Indépendance : bilan quotidien du corpus de chaînes réservé (nombres
   hors plage du niveau ACEE correspondant), refus hors grammaire, lecture
   via « Bilan autonomie native » et affichage dans « Ses progrès ».
   Ce sont des contrôles symboliques bornés, pas un examen neuronal général
   ou une comparaison externe avec un LLM.

## Tests et publication
`tests/test_cooperation_067.py` : chaînes, erreurs, cache SQLite (fixtures
explicites, pas un résultat neuronal réel), cas séparés, exercices ACEE,
projet multifichiers exécuté dans un vrai processus Python, refus des
poids invalides et non-régression de la moyenne, essai réel du transfert
si PyTorch disponible, API chat strict et éphémère. Le CI neurones-cpu
exécute également cette suite. Tous les tests historiques sont conservés.
Vérifier la suite intégrale, Windows réel, CPU PyTorch et workflows avant
publication ; attendre la publication ordonnée de 0.65/0.65.1/0.65.2/0.66.
Ne pas taguer un candidat non validé.

## Reste de recherche (ne pas annoncer achevé)
Compréhension linguistique ouverte et multilingue, génération native libre,
apprentissage transférable de savoir-faire ouverts, routage neuronal
entraîné multi-experts en temps réel, outils multifichiers généraux bacs
à sable et tests externes, calcul distribué hétérogène pour grands
modèles avec protocoles et tolérance aux pannes, amélioration autonome
de code contrôlée. Le système reste limité à des domaines vérifiés,
Ollama et autres moteurs restent disponibles. Aucun taux d'autonomie
générale ne peut être extrapolé depuis les bancs synthétiques.

Complément : Projet natif accepte aussi le format entrainement/validation
de la synthèse inductive (la fonction est apprise avant génération des fichiers).
Examen externe natif accepte un jeu JSON de 3 à 32 plans distincts et résultats
attendus ; aucun entraînement, aucune promotion, aucune persistance dans la base
évolutive. La provenance indépendante doit être garantie par l'auteur du jeu.
