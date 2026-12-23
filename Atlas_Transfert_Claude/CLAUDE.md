# Atlas-MoE Ultimate — consignes de reprise pour Claude Code

## Mission

Reprendre le projet Atlas-MoE Ultimate **v0.6.0** existant, pour son auteur, en français. Lire immédiatement `ATLAS_CONTEXTE_CLAUDE.md`, `GUIDE_V06.md`, `GUIDE_CERVEAU_PARTAGE.md` et `VALIDATION.txt`. Ne pas recommencer à zéro ni substituer des écrans factices au logiciel réel. L'utilisateur veut le code source et des versions installables, pas uniquement une étude ou une proposition.

## Exigence déterminante

Un cerveau neuronal **unique** et local, réparti entre tous les appareils compatibles et volontairement inscrits : PC Windows/Linux, GPU de rigs futurs, CPU/RAM de téléphones Android, tablettes, mini-PC et éventuellement autres équipements. Le NAS Synology stocke les modèles, corpus, bibliothèque, mémoires et versions. Démarrage possible sur le seul PC actuel ; le matériel de L'utilisateur n'a pas encore été identifié, aucun rig ne lui appartient pour l'instant.

Il faut distinguer :
1. Répartition réelle des poids/couches/tensors/experts et du calcul d'un même modèle (objectif principal).
2. Pool d'agents/modèles indépendants (complément, pas le cerveau partagé recherché).
3. RAG/mémoire/connaissances (ne change pas les poids).
4. Entraînement neuronal réel, LoRA et éventuellement pré-entraînement natif.
5. Taille du modèle, mémoire utilisable, nombre de paramètres actifs MoE, vitesse et consommation (indicateurs différents).

L'inférence reste locale par défaut. Depuis la v0.11.0, à la demande de l'utilisateur, des IA en ligne facultatives (`atlas/online.py`) peuvent répondre quand il les choisit : coupées par défaut, gratuites uniquement (pas d'OpenRouter ni d'appel payant), un module par fournisseur dans `atlas/connexions/`, routeur interne avec secours local, jamais de mémoire ni de notes envoyées, réponses utilisées pour l'entraînement seulement si le droit est établi. Les téléchargements initiaux de modèles sont permis après accord et peuvent être automatiques. Internet sert aussi aux recherches et à l'enrichissement. Les modules/opérations doivent rester contrôlables et compatibles avec les droits et ressources des appareils.

## Étape immédiate (v0.7)

Développer un gestionnaire universel de ressources authentifié, en conservant les branches locales opérationnelles. D'abord auditer le code et exécuter les tests. Unifier l'inventaire, les capacités et budgets, les identités, états et heartbeats, la gestion d'erreur et la reconnexion ; relier véritablement les appareils au moteur de partition supporté. Privilégier un prototype testable petit et sûr plutôt qu'une déclaration non vérifiée de support universel. Le protocole llama.cpp RPC est expérimental et intrinsèquement fragile ; ne pas l'exposer ni le présenter comme production. La branche Android existante est une expérimentation Termux/CPU, pas un APK ni un support Android universel.

## Règles de développement

- Ne jamais écraser des modèles, paramètres, corpus ou données de l'utilisateur ; migration et sauvegarde explicites.
- Conserver l'exécution locale et la compatibilité Windows ; tests sur Linux en plus, puis Android matériel réel. Ne pas supposer plusieurs GPU ni serveur NAS disponible.
- Inscription volontaire, TLS éprouvé ou tunnel authentifié, identités persistantes, authentification au minimum, vérification des empreintes, aucun service RPC brut exposé. Ne jamais collecter des secrets ou installer sur un appareil tiers sans autorisation.
- Choix manuels CPU/RAM/GPU/VRAM/disque, marges de sécurité, protection système, budget thermique/énergie conforme aux API disponibles ; ne pas prétendre imposer un vrai quota sans mécanisme mesuré.
- Code généré exécuté/testé dans un environnement isolé, sans accès arbitraire au système hôte. Toute action externe significative doit être signalée.
- Séparer ce qui a été implémenté, exécuté, simulé, ignoré ou reste à développer. Ne jamais inventer un résultat matériel, un APK, une performance ou un test.
- Utiliser des versions de dépendances et poids identifiables, licences à vérifier, pas de téléchargement/exécution automatique d'un dépôt arbitraire.

## Validation minimale

Lancer depuis ce dossier : `python -m unittest discover -s tests -v`. Avant les changements, consulter les trois fichiers requirements et les scripts d'installation. Le dernier résultat de v0.6.0 est 85 tests collectés, 80 réussis, 5 ignorés faute de dépendances neuronales. Les scripts Windows, les téléphones, le matériel GPU, Synology et llama.cpp réel ne sont pas validés. Pour chaque évolution, ajouter des tests de non-régression et des tests de la nouvelle fonctionnalité, documenter comment la reproduire sur les vraies machines.

Les archives de versions antérieures dans `historique_versions/` servent uniquement à l'historique et à la récupération. Le code à développer est celui à la racine (v0.6.0).
