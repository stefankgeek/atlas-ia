# Atlas IA

Ton assistant IA personnel, qui tourne sur ton propre PC, avec une interface en français. Version expérimentale.

La présentation complète, avec les captures, est sur https://github.com/stefankgeek/atlas-ia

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
