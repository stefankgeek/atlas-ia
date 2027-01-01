# Installer, mettre à jour et désinstaller Atlas sous Windows

## 1. Installer

**Méthode conseillée : `Atlas-IA-Setup-<version>.exe`**

1. Télécharge `Atlas-IA-Setup-<version>.exe` dans la dernière Release :
   https://github.com/stefankgeek/atlas-ia/releases/latest
2. Lance-le. Aucun droit administrateur n'est demandé. Atlas s'installe dans
   `%LOCALAPPDATA%\Programs\Atlas IA`.
3. Aucun compte ni jeton GitHub n'est nécessaire : les mises à jour sont publiques.
4. Laisse cochée « Préparer Python et vérifier Atlas ». Une fenêtre noire installe
   l'environnement Python puis vérifie l'essentiel. Si Python 3.12 manque, elle l'installe, même à côté d'une version plus récente : avec
   winget s'il est présent, sinon depuis python.org (signature de l'installateur vérifiée).
5. Menu Démarrer > **Atlas IA** contient : Atlas IA, Mettre à jour Atlas, Réparer l'installation,
   Guide d'installation, Désinstaller Atlas.

Windows SmartScreen peut afficher « Windows a protégé votre ordinateur », car l'installeur n'est
pas signé avec un certificat payant. Clique sur « Informations complémentaires » puis
« Exécuter quand même ».

**Méthode dossier (sans installeur)** : télécharge `atlas_v<version>.zip`, décompresse-le, puis
lance `INSTALLER.bat` et `DEMARRER.bat` comme avant.

## Installation automatique

Sous « Préparer Python », sept cases supplémentaires, cochées par défaut. Tout garder demande plus de 15 Go à télécharger et environ 30 Go sur le disque.
L'installeur écrit sous les cases la place qu'il faut et la place libre, et prévient s'il en manque :

| Case | Ce qui est fait | Téléchargement |
|---|---|---|
| Moteur neuronal PyTorch | Crée `.venv_neural` et installe PyTorch officiel : CUDA si un GPU NVIDIA compatible est détecté, ROCm sur les configurations AMD prises en charge, sinon CPU. DNGE et ANRE démarrent dès qu'il est prêt. | ~200 Mo (CPU) ou ~2,5 Go (CUDA) |
| Intelligence évolutive | Active le mode « évolution » sous ATLAS Guardian. L'observation du chat reste désactivée tant que tu ne l'actives pas. | aucun |
| Ollama et modèle Atlas | Installe Ollama s'il manque (winget, sinon l'installateur officiel d'ollama.com, signature vérifiée), puis le modèle Atlas qui tient dans la mémoire du PC. Une boîte Oui/Non affiche sa taille avant téléchargement. | 1,4 à 19 Go |
| Dictée, navigateur, contrôle du PC et 7-Zip | Modules rangés dans le dossier d'Atlas, avec le modèle de reconnaissance vocale. Aucun accès n'est ouvert sans toi. | ~620 Mo |
| WSL 2 et Docker | Installés avec l'autorisation de Windows. Un redémarrage est proposé à la fin : Atlas se rouvre et télécharge les images. | ~1,4 Go |
| KiCad | Avec son traceur de pistes, pour l'Atelier PCB. Autorisation de Windows. | 1 Go, 10 Go sur le disque |
| Tailscale | Pour Atlas sur ton téléphone. Autorisation de Windows, puis connexion à ton compte, gratuit. | ~165 Mo |

**Déjà installé avec un autre Python ?** Ferme Atlas et relance le dernier Setup : l'environnement est refait avec Python 3.12, l'ancien est remis
en place si quelque chose échoue, et tes données ne bougent pas. La dictée n'existe pas pour Python 3.15.

Une veille web de départ (documentation Python, MDN, Wikipédia) est créée si aucune n'existe ;
elle ne remplace jamais ta propre configuration.

**Tout installer** : dans Atlas, « Vérifier & réparer » puis « Tout installer » ajoute tout ce que tu avais décoché
ou qui a échoué, et l'IA qui regarde les images (1,9 à 6,2 Go selon le PC), d'un seul accord. Si Windows doit redémarrer, Atlas se
rouvre seul ensuite (clé RunOnce) et termine. Chaque logiciel est expliqué dans le manuel, chapitre
« Logiciels installés avec Atlas ». Restent à toi : les fenêtres d'autorisation de Windows (KiCad, Tailscale, WSL 2, Docker), la connexion à Tailscale,
le contrat de Docker à son premier lancement et, si elle est coupée, la virtualisation dans le BIOS.

**Téléchargement d'une IA** : Atlas affiche la quantité reçue, la vitesse et le temps restant. Une coupure ou la fermeture d'Atlas
ne fait rien perdre : le téléchargement reprend. L'IA n'est annoncée prête qu'après avoir répondu à une question.

**Ce qui ne peut pas être automatique** : la mise à jour du pilote graphique (AMD Adrenalin :
https://www.amd.com/fr/support/download/drivers.html, NVIDIA : https://www.nvidia.com/fr-fr/drivers/).
L’entraînement LoRA accéléré dépend de la compatibilité du matériel et du moteur d’entraînement ; la discussion, la veille,
ACEE, DNGE et ANRE fonctionnent sur CPU.

**Relier plusieurs PC** : le partage des connaissances et le calcul entre PC autorisés ne nécessitent pas de carte graphique dédiée. Sur AMD sous Windows ou sans GPU compatible, DNGE/ANRE peuvent utiliser le CPU ; l’accélération de l’inférence locale dépend du moteur et du pilote. Active les machines de confiance dans « Mes autres PC » et consulte « Apprentissage partagé » dans le manuel. Par défaut les appareils échangent uniquement réseaux et exercices ; choisis « Tout » sur les deux PC pour partager aussi tes discussions. Les documents joints ne sont pas transférés par ce partage.

**Vérifier & réparer** (barre latérale) : à chaque démarrage Atlas vérifie modules, PyTorch, Ollama,
modèle Atlas, veille web et intelligence évolutive. Les modules et PyTorch manquants sont réparés
automatiquement (sauf si tu as décoché le moteur neuronal à l'installation) ; le reste en un clic,
avec un journal. En ligne de commande : `.venv\Scripts\python.exe -m atlas.setup_auto diagnostic`.

## Démarrer Atlas

Double-clique sur **Atlas IA** (Bureau ou menu Démarrer), ou sur `Atlas-IA.exe` dans le dossier.
Atlas s'ouvre dans sa propre fenêtre, avec son icône, sans navigateur.
Une fenêtre noire s'ouvre à côté et fait défiler son activité en direct : tu peux la fermer sans arrêter Atlas,
ou ne plus l'ouvrir (menu « Activité en direct »). Fermer la fenêtre d'Atlas arrête tout.

Un seul Atlas peut être ouvert à la fois. Le relancer ramène la fenêtre existante au premier plan. Si
l'ancien est bloqué, sans fenêtre ou en mode console, Atlas propose de le fermer et de continuer.

- La fenêtre utilise WebView2, le moteur web intégré à Windows 10/11 (déjà présent sur la
  plupart des PC). S'il manque, l'installeur le télécharge chez Microsoft, contrôle sa signature et l'installe. En cas d'échec :
  https://developer.microsoft.com/microsoft-edge/webview2/
- Les messages techniques sont écrits dans `atlas-bureau.log` (dossier d'Atlas).
- `DEMARRER.bat` lance `Atlas-IA.exe`. Pour le mode avec console et navigateur :
  `DEMARRER.bat /console` (raccourci « Atlas IA (mode console) »).

## 2. Mettre à jour

- **Automatique** : à chaque lancement, Atlas demande à GitHub s'il existe une version plus récente.
  Avec `Atlas-IA.exe`, la question s'affiche dans une boîte de dialogue Windows (Oui/Non) ; en mode
  console, `DEMARRER.bat` demande à GitHub s'il existe une version
  plus récente. Si oui, il affiche les nouveautés et demande `Installer maintenant ? [O/N]`.
  Sans Internet ou sans jeton, Atlas démarre normalement avec un message d'une ligne.
- **Manuelle** : raccourci « Mettre à jour Atlas » ou `METTRE_A_JOUR.bat`. Ferme Atlas avant.
- **Retour à la version officielle**, si tu as installé une version modifiée par Atlas : `REVENIR_VERSION_OFFICIELLE.bat`, Atlas fermé.

Ce que fait la mise à jour, dans l'ordre :
1. Télécharge `atlas_v<version>.zip` et `SHA256SUMS.txt` depuis la Release GitHub.
2. Refuse le fichier si son empreinte SHA-256 ne correspond pas, ou si l'archive contient un chemin
   dangereux.
3. Sauvegarde la version actuelle dans `_backups\avant-maj_<version>_<date>.zip` (les 5 dernières
   sont gardées).
4. Vérifie qu'aucun autre Atlas n'est ouvert, puis remplace les fichiers du programme. Les anciens sont mis
   de côté, jamais effacés avant la fin. Ne touche jamais à `.env`, `.venv*`, `_backups`,
   `historique_versions` ni aux données de `%LOCALAPPDATA%\Atlas IA Local`.
5. Réinstalle les dépendances si `requirements.txt` a changé.
6. Vérifie l'essentiel : Atlas démarre, refuse un accès sans jeton, garde une conversation et saura
   installer la version suivante. **Sinon, l'ancienne version est restaurée automatiquement.**

La fenêtre d'Atlas montre chaque étape. Compte une à deux minutes, plus si des modules sont à télécharger. Les tests complets tournent sous
Windows avant chaque publication ; pour les relancer chez toi, Atlas fermé : `.venv\Scripts\python.exe -m atlas.updater apply --tests-complets`.

Le résultat est noté dans `_backups\derniere-maj.json`.

Retour arrière manuel : décompresse un zip de `_backups\` par-dessus le dossier d'Atlas.

Réglages dans `.env` (modèle complet : `.env.example`) :

| Clé | Rôle | Défaut |
|---|---|---|
| `ATLAS_GITHUB_TOKEN` | Inutile, sauf pour surveiller ta propre copie privée | vide |
| `ATLAS_UPDATE_CANAL` | `auto`, `stable` ou `exp` | `auto` |
| `ATLAS_UPDATE_AUTO` | `0` pour ne plus vérifier au démarrage | `1` |
| `ATLAS_UPDATE_REPO` | Dépôt surveillé | `stefankgeek/atlas-ia` |

Canal `auto` : les versions expérimentales (`-exp`) sont proposées seulement si la version installée
est déjà expérimentale.

## 3. Jeton GitHub : plus nécessaire

Depuis la v0.22.1, le dépôt d'Atlas est public et les mises à jour marchent sans jeton. Un ancien jeton resté
dans `.env` ne gêne pas, même expiré : tu peux effacer la ligne `ATLAS_GITHUB_TOKEN` et supprimer ce jeton sur
https://github.com/settings/personal-access-tokens

## 4. Désinstaller

- **Installé avec Setup.exe** : Paramètres > Applications > Applications installées > Atlas IA >
  Désinstaller (ou menu Démarrer > Atlas IA > Désinstaller Atlas).
- **Version dossier** : lance `DESINSTALLER.bat`, puis supprime le dossier à la main.

Une fenêtre s'ouvre, en trois écrans. Rien n'est supprimé avant la confirmation finale, et « Annuler » laisse tout en place.

1. **Tes données**, type par type, avec leur taille : discussions, souvenirs, projets, fichiers créés, apprentissage, skills,
   réglages et clés, sauvegardes. **Garder** (choix de départ), **Exporter puis retirer** ou **Supprimer**.
2. **Modèles et logiciels** : Ollama, Docker Desktop, WSL 2, KiCad, Tailscale, Python, modèles d'IA, fichiers d'origine, voix, images Docker. Seul ce qu'Atlas a installé
   lui-même est coché, et il est décoché si autre chose s'en sert. « Origine inconnue » reste, sauf si tu le coches.
3. **Résumé** : ce qui part, ce qui reste. Une case à cocher est demandée si des données vont être effacées.

L'export est relu fichier par fichier avant toute suppression ; s'il échoue, rien n'est effacé. S'il contient tes réglages, il
contient tes clés : ne le partage pas.

**Réinstaller** : les données gardées reviennent seules. Pour un export, ouvre « Vérifier & réparer » > « Reprendre mes données ».

L'accès de ton téléphone est refermé dans Tailscale à chaque désinstallation, même si tu gardes Tailscale.

**Restent en place** : les copies faites sur un NAS ou un autre disque, l'option Windows « Plateforme de machine virtuelle », et un
dossier de travail choisi avec `ATLAS_WORKSPACE`. Une désinstallation silencieuse (`/VERYSILENT`) garde toutes les données et tous les logiciels.

## 5. Publier une nouvelle version (développeur)

1. Change `__version__` dans `atlas/__init__.py` (par exemple `0.87.0-exp`).
2. Fusionne sur `main`, puis crée le tag correspondant (`git tag v0.87.0-exp && git push origin v0.87.0-exp`),
   ou lance Actions > « Version Atlas » > Run workflow avec la case « Publier » cochée.
3. GitHub Actions (`.github/workflows/release.yml`) lance les tests, fabrique le zip et le Setup.exe
   avec Inno Setup, calcule `SHA256SUMS.txt` et publie la Release. Les PC la voient au démarrage suivant.

## Ce qui est validé

Essayé automatiquement sur un vrai Windows, chez GitHub :
- `INSTALLER.bat`, l'installation d'Ollama et d'une IA, puis sa première réponse ;
- `Setup.exe` sans case cochée, puis séparément la dictée, le navigateur, 7-Zip et Tailscale ;
- KiCad et son traceur de pistes ;
- une mise à jour, avec la vraie fenêtre d'Atlas ;
- la désinstallation, avec données gardées, exportées ou supprimées.

**Pas essayé** : `Setup.exe` avec toutes les cases cochées d'une seule traite, WSL 2 et Docker avec le redémarrage de Windows,
la connexion d'un téléphone par Tailscale, l'installation de WebView2 sur un PC qui ne l'a vraiment pas.
