# Atlas IA

Ton assistant IA personnel, qui tourne sur ton propre PC, avec une interface en français. Version expérimentale.

La présentation complète, avec les captures, est sur https://github.com/stefankgeek/atlas-ia

## Lot 0.65, publié avec la 0.66

Sauvegardes parallèles multiples avec suivi réel, historique et reprise portable facultative, réglages par curseurs et information d'apprentissage des IA. L'installation conseillée ne requiert plus les alias Atlas ; les variantes restent accessibles. Les petits réseaux proposent 15 familles modulaires, un perfectionnement, des cycles 1–1 000 et ×1–×10, avec démarrage quand un appareil autorisé est prêt. Les fiches progressives orientent l'apprentissage autonome ; examen ACEE mesuré et révision, Professeur local, import local de skills et agents, référence vocale fidèle, reprise du Studio. Voir la [note pour Claude](docs_transfert/PLAN_065.md) pour les points restant à valider.

## Nouveautés de la 0.64 expérimentale

- Les PC reliés peuvent s'échanger les réseaux neuronaux, les exercices et les connaissances. Le partage de discussions et souvenirs exige le choix « Tout » sur les deux PC ; par défaut seuls réseaux et exercices sont échangés.
- Reconnexion automatique du réseau de calcul, croissance des réseaux faibles et affichage des nouveaux neurones.
- Corrections de fiabilité de la 0.63.2 conservées, y compris les protections de l'activation des réseaux. Le CPU reste utilisable sans GPU dédié.

Voir [l'historique](HISTORIQUE.md), le [guide](GUIDE_INSTALLATION.md) et le menu « Manuel » (rubrique Mini-datacenter).

## Démarrer

- **Installé avec `Atlas-IA-Setup.exe`** : ouvre « Atlas IA » depuis le Bureau ou le menu Démarrer.
- **Dossier décompressé** : lance `INSTALLER.bat` une fois, puis `DEMARRER.bat`.
- Dans Atlas, ouvre « Premiers pas ». S'il manque un composant, ouvre « Vérifier & réparer » puis « Tout installer ».
- Pour toute question sur un réglage, ouvre le menu « Manuel ».

## Fichiers utiles

| Fichier | Rôle |
|---|---|
| `Atlas-IA.exe`, `DEMARRER.bat` | Lancer Atlas (`DEMARRER.bat /console` affiche les messages) |
| `METTRE_A_JOUR.bat` | Installer la dernière version, Atlas fermé |
| `REVENIR_VERSION_OFFICIELLE.bat` | Défaire une version d'Atlas que tu as modifiée, Atlas fermé |
| `INSTALLER.bat` | Installer ou réparer l'environnement Python |
| `TESTER.bat` | Lancer les tests |
| `DESINSTALLER.bat` | Désinstaller la version dossier |
| `.env.example` | Modèle du fichier `.env` : clés, mises à jour |
| [GUIDE_INSTALLATION.md](GUIDE_INSTALLATION.md) | Installer, mettre à jour, désinstaller |
| [HISTORIQUE.md](HISTORIQUE.md) | Nouveautés de chaque version |
| [VALIDATION.txt](VALIDATION.txt) | Ce qui a été vérifié, et ce qui ne l'a pas été |

Tes données sont dans `%LOCALAPPDATA%\Atlas IA Local`, pas dans ce dossier. Une mise à jour n'y touche pas.

### Configuration (0.68.0-exp)

« Paramètres », puis « Configuration » : curseurs du processeur, de la carte graphique et de la mémoire, profils, horaire, intensité des apprentissages et « Extrême ». Le code est dans `atlas/puissance.py`, les réglages dans `puissance.json`. Le profil « Automatique », celui de départ, ne change rien aux réglages existants.

### Strata (0.65.1, publié avec la 0.66)

Le profil facultatif de « Cluster intelligent → Autre moteur local » relie Atlas à un serveur [Strata](https://github.com/T-Crypt/strata) démarré sur le même PC. La réponse s'affiche au fur et à mesure ; les images et les outils des connecteurs passent si le moteur les accepte. Voir [la note d'intégration](docs_transfert/PLAN_0651_STRATA.md). Aucun changement d'Ollama, de thème, de poids Atlas ou d'apprentissage autonome.

### Cohérence conversationnelle (0.65.2, publiée avec la 0.66)

Rappel structuré, recherche volontaire des anciennes discussions, douze skills et quatre agents de cohérence, dix profils de méthode spécialisés. Neural Live : réglages de densité, panneau des ressources, mémoire cognitive et messages anonymisés à la demande. Pack pédagogique IA pour la veille. Voir [la note pour Claude](docs_transfert/PLAN_0652_COHERENCE.md).

### Version 0.66.0-exp : cognition et conservation des acquis

Dans « Ses progrès », la nouvelle vue relie les sources autorisées, les compétences ACEE et les réseaux DNGE. Les anciennes réussites sont contrôlées à nouveau, et une régression est signalée. Trois nouvelles familles de petits réseaux (transfert, stockage, tension) rejoignent le programme. Des calculs techniques exacts peuvent être résolus par ACEE sans modèle de langage. Le style, les thèmes et les autres fonctions restent en place. Voir [la note pour Claude](docs_transfert/PLAN_066_COGNITION.md). Version expérimentale.

Lot 2 de la 0.66 : les procédures composées sont construites dans une grammaire fermée, avec vérification indépendante. Les preuves et le contrôle natif sont accessibles dans « Ses progrès ». ANRE et DNGE adaptent leurs choix aux résultats de validation par matière. Les capteurs AMD/Linux sont lus si le pilote les fournit.

**0.66 (lot 3)** — En indépendance stricte, la recherche
d'extraits locaux est accessible par certaines questions françaises
courantes ; réponse avec provenance, sans synthèse inventée. Les faits
inconnus ou contradictoires entraînent une abstention. Les formulations
techniques et les procédures composées ont un contrôle séparé de 72 calculs
et 8 demandes hors domaine. L'apprentissage reste limité à ces capacités
vérifiées ; le LLM n'est pas supprimé.

**0.66 (lot 4)** — Interprète documentaire entraînable sur CPU,
avec apprentissage quotidien de formulations et sujets, validation séparée et
abstention. Complète le mode strict, ne remplace pas un LLM général.

**0.66 (lot 5)** — Reprises documentaires limitées à la
conversation en cours, simulateur CC résistif idéal vérifié par deux
méthodes, exercices de résistances en parallèle pour DNGE/ANRE.

**0.66 (lot 6)** — Repérage borné des déclarations et négations
simples dans les fiches publiques actives. Réponse sourcée et incertaine
en mode strict, bilan des oppositions lexicales, aucune promotion
automatique en faits vérifiés.

**0.66 (lot 7)** — Registre local de quatre fonctions Python
simples, contrôlé sur 160 cas avec des oracles distincts. Restitution
sans LLM en mode strict, sans exécuter le texte de la discussion.

**0.66 (lot 8)** — Chaînes de raisonnement web conditionnelles
à partir de déclarations et règles universelles explicites ; provenance
par étape, prémisses contredites exclues, aucune promotion en faits ACEE.

**0.66 (lot 9)** — Texte des fichiers joints : aperçu
extractif, recherche littérale, comptage et positions, sans LLM en mode
strict. Suppression des pièces jointes éphémères également sur cette route.

**0.66 (lot 10)** — Synthèse de fonctions Python composées
de deux à quatre opérations du registre, contrôle de 40 cas par demande
et banc journalier de 320 cas, sans exécution de texte libre.

**0.66 (lot 11)** — Associations documentaires explicites
des sigles, avec recherche du terme développé et abstention face aux
ambiguïtés. Les sources web actives restent la seule provenance.

**0.66 (lot 12)** — Interprète de paraphrases de programmation
appris et contrôlé séparément ; quatre opérations supplémentaires,
révision du plan dans la même discussion et essai local sur une liste
d'entiers, sans LLM ni exécution de code libre.

**0.66 (lot 13)** — Orchestrateur natif multidomaine :
demandes indépendantes explicites, sélection des moteurs, sources et
abstentions par sous-demande, sans LLM.

**0.66 (lot 14)** — Réparation bornée des compositions Python
par variantes indépendantes ; double contrôle avant restitution du
programme de repli, essai de la variante réellement sélectionnée.

**0.66 (lot 15)** — Synthèse inductive à partir d'exemples :
Atlas compose une expression Python nouvelle dans une grammaire typée,
sans LLM ni exécution du texte utilisateur. En mode strict, demande
« Apprends une fonction : », puis quatre exemples minimum et un bloc
« Vérifie : » de deux entrées inédites minimum. Entiers, chaînes et
résultats booléens ; aucune garantie de généralisation hors exemples.
Le rapport « Ses progrès » indique les validations réussies.

**0.66 (lots 16–19)** — Reprises documentaires du dernier
échange, explication de la voie réellement comprise, correction de
fonctions par nouveaux exemples (contrôles historiques conservés,
sauf correction explicite) et composition de traitements de données
avec conditions, parcours et agrégations. Banc de quatre mini-applications
(stocks, capteurs, documents, scolarité), interprète et artefact Python
testés séparément ; aucune exécution de projet utilisateur. Fonctionne
localement sur CPU sans LLM en mode strict. La compréhension universelle,
la programmation libre et l'autonomie générale restent non démontrées.

### Version 0.69.0-exp : coopération et autonomie vérifiable
- Composition native typée : « Convertis 0x2A en décimal puis ajoute 5 », ou
  « Chaîne native : » suivie d'étapes JSON ; résultats neuronaux uniquement
  vérifiés, repli exact identifié.
- ACEE : trois niveaux de composition, cursus et examens scellés indépendants.
- DNGE/ANRE : exercice de parité d'une somme hexadécimale, transfert d'encodeur
  expérimental comparé à l'initialisation fraîche sur la validation.
- Mini-datacenter : moyenne fédérée vérifiée localement, repli individuel ou
  conservation des poids précédents si elle régresse.
- Projet natif : trois fichiers locaux proposés après vérification, non écrits ;
  bilan de composition quotidien dans « Ses progrès ».
- Note, limites et plan de recherche : [PLAN_067_AUTONOMIE.md](docs_transfert/PLAN_067_AUTONOMIE.md).

**0.69 — approfondissement :** un routeur neuronal local apprend à choisir
cinq compétences et à composer un plan ; le contrôle des arguments et
l'exécution restent bornés. DNGE expérimente une fusion de réseaux compatibles,
l'inférence causale distingue observation et intervention, et les savoir-faire
numériques appris par exemples sont conservés dans la bibliothèque de skills
existante sur commande explicite. Aucun nouveau moteur LLM requis pour ces voies.

**0.69 — approfondissement multimoteur :** synthèse locale par aspects
avec citations et lacunes déclarées, graphes natifs à sorties multiples,
division/recomposition de groupes neuronaux sous contrôle DNGE, médiane
fédérée de secours et examen multimoteur par cas fournis. Le contrôle
quotidien est synthétique ; ces capacités restent bornées et ne prouvent pas
une autonomie générale.
