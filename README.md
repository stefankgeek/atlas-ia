# Atlas IA

**Ton assistant IA personnel, qui tourne sur ton propre PC.** Atlas discute, programme, lit tes fichiers, cherche sur le web et
apprend de tes corrections. Sans abonnement et sans quota, avec une interface entièrement en français.

### [⬇ Télécharger Atlas pour Windows](https://github.com/stefankgeek/atlas-ia/releases/latest)

[Manuel complet](docs/MANUEL.md) · [Toutes les fonctions](docs/FONCTIONS.md) · [Historique des versions](Atlas_Transfert_Claude/HISTORIQUE.md)

| Thème clair | Thème sombre |
|---|---|
| ![Écran d'accueil d'Atlas](docs/captures/accueil.webp) | ![Le même écran en sombre](docs/captures/accueil-sombre.webp) |

> **Projet expérimental.** Les versions portent le suffixe `-exp`. Lis [Ce qui est vérifié](#ce-qui-est-vérifié-et-ce-qui-ne-lest-pas) avant de t'y fier.

## Installer Atlas

**Il te faut** Windows 10 ou 11 en 64 bits, une connexion Internet pour l'installation, et de la place sur le disque :
de 1 à 20 Go pour la plupart des modèles. Une carte graphique accélère beaucoup les réponses, mais n'est pas obligatoire.

1. Télécharge `Atlas-IA-Setup-<version>.exe` depuis la [dernière version](https://github.com/stefankgeek/atlas-ia/releases/latest).
   Aucun compte GitHub n'est nécessaire.
2. Lance-le. Atlas lui-même ne demande aucun droit administrateur ; KiCad, Tailscale, WSL 2 et Docker, oui.
3. Garde les cases cochées pour tout avoir dès la première fois : Python 3.12, Ollama et une IA adaptée à ton PC, le moteur d'entraînement, la dictée, 7-Zip,
   KiCad, Tailscale, WSL 2 et Docker. Prévois plus de 15 Go à télécharger et environ 30 Go sur le disque. Décoche ce qui ne te sert pas.
   Réponds Oui aux fenêtres d'autorisation de Windows, et redémarre si l'installeur le propose : Atlas se rouvre et termine seul.
4. Ouvre **Atlas IA** depuis le Bureau ou le menu Démarrer.

L'installeur n'est pas signé, donc Windows peut afficher « Windows a protégé votre ordinateur ». Clique sur
« Informations complémentaires », puis « Exécuter quand même ».

**Sans installeur** : télécharge `atlas_v<version>.zip`, décompresse-le, lance `INSTALLER.bat`, puis `DEMARRER.bat`.

À quoi sert chaque logiciel, sa taille et ce qui manque sans lui : [les logiciels installés avec Atlas](docs/FONCTIONS.md#les-logiciels-installés-avec-atlas).
En cas de doute, suis le [guide d'installation](Atlas_Transfert_Claude/GUIDE_INSTALLATION.md).

## Premiers pas

Dans **Paramètres**, « Premiers pas » te guide en six étapes : installer une IA, choisir sa liberté de parole, essayer une IA gratuite en ligne, écrire ton objectif, passer
un premier examen et lancer une première leçon. Rien ne démarre sans un clic, et chaque étape peut être passée.

**La mémoire d'Atlas est vide au départ.** L'IA a des connaissances générales, mais elle ne connaît ni toi, ni tes sujets. Donne-lui [tes propres fiches](docs/MANUEL.md#mes-fiches),
[des documents](docs/MANUEL.md#importer-documents), [des sites](docs/MANUEL.md#apprendre-site), [des thèmes à suivre](docs/MANUEL.md#veille) et [des corrections](docs/MANUEL.md#corriger-atlas) : la dernière page du guide y mène.

- **Il manque un composant ?** Ouvre « Vérifier & réparer », puis « Tout installer ». Tu coches ce que tu veux, tu valides une fois.
- **Une question sur un réglage ?** Ouvre « Manuel » et écris-la en français courant. La réponse est immédiate et n'utilise aucun modèle.

## Ce qu'Atlas sait faire

| Tu veux… | Atlas |
|---|---|
| **[Discuter](docs/FONCTIONS.md#le-chat)** | Répond à l'écrit ou à la voix avec une IA de ton PC, et cherche sur le web en citant ses sources. |
| **[Travailler sur tes fichiers](docs/MANUEL.md#joindre-fichier)** | Lit PDF, Word, Excel, PowerPoint, archives, code et images, et crée de vrais documents. |
| **[Confier un travail](docs/FONCTIONS.md#confier-un-travail)** | Avance étape par étape dans le dossier que tu donnes, puis te rend compte. Il peut aussi [travailler à heure fixe](docs/MANUEL.md#taches-programmees). |
| **[Programmer](docs/FONCTIONS.md#studio-autonome)** | Écrit, teste et corrige du code en 18 langages, dans un bac à sable. Il fait aussi des [pages web](docs/MANUEL.md#page-web). |
| **[Faire de l'électronique](docs/FONCTIONS.md#atelier-pcb)** | Prépare schémas et cartes, les simule, et aide à [trouver une panne](docs/FONCTIONS.md#savoir-technique). |
| **[Choisir ton IA](docs/FONCTIONS.md#mes-ia-et-catalogue-ia)** | Trie les IA selon ton PC, et choisit laquelle répond selon ta demande. |
| **[Qu'il apprenne](docs/FONCTIONS.md#comment-atlas-progresse)** | Garde tes préférences, tes notes et tes corrections. |
| **[Ajouter des savoir-faire](docs/FONCTIONS.md#skills-et-agents)** | Se sert de skills, d'agents et de [plugins](docs/FONCTIONS.md#plugins) quand ils sont utiles. |
| **[Relier tes appareils](docs/FONCTIONS.md#appareils-connectés)** | Réunit tes PC, ton téléphone et ton NAS. Le mode « Intensif » les fait travailler sans temps mort. |
| **[Demander du renfort](docs/FONCTIONS.md#ia-en-ligne)** | Fait appel à des IA en ligne gratuites, coupées au départ. |
| **[Garder la main](docs/MANUEL.md#creations)** | Montre tout ce qu'il a créé. Tu éteins, tu supprimes ou tu [arrêtes tout](docs/MANUEL.md#tout-arreter). |

![Le catalogue des IA](docs/captures/catalogue.webp)

La liste complète, écran par écran : [toutes les fonctions d'Atlas](docs/FONCTIONS.md).

## Nouveautés de la 0.85 (expérimentale)

Elle réunit aussi les 0.81 à 0.84.

- **0.85.1** : l'IA se prépare de nouveau pendant que tu écris, le mini-datacenter n'est plus annoncé immobile quand il travaille, l'aide « i » de « Qui fait quoi » est la bonne, et l'installeur montre [la place libre](docs/MANUEL.md#logiciels-atlas).
- **Tous tes essais en 3D** : en qualité « Maximale », la partie verte montre [chaque essai et chaque ancien réseau](docs/MANUEL.md#neural-live), avec tous ses neurones.
- **Toute ta mémoire en 3D** : en qualité « Maximale », [un point pour chaque fiche](docs/MANUEL.md#neural-live), note, message et mot du lexique. Le lexique passe en fuchsia.
- **[Le mode « Intensif »](docs/MANUEL.md#parc-intensif)** : tes appareils reliés travaillent sans temps mort.
- **[Demande-lui ce qu'il fait](docs/MANUEL.md#conscience)** : « Que fais-tu en ce moment ? », « Qu'as-tu fait aujourd'hui ? », « Pourquoi ça n'avance pas ? ». Il lit son état réel et ne devine rien.
- **Il apprend à se connaître** : ses propres petits réseaux apprennent à prévoir la durée et les blocages de ses travaux, et peuvent se relier entre eux.
- **[Il te prévient](docs/MANUEL.md#conscience-prevenir)** quand un appareil part en plein travail ou qu'un travail échoue.
- **[Il se répare](docs/MANUEL.md#conscience-reparer)** : quatre pannes connues, trois essais au plus, et il te dit ce qu'il a fait.
- **Atlas trace ses propres routes** : il mesure chaque étape d'une réponse, [essaie un chemin plus court](docs/MANUEL.md#routes) et le garde seulement s'il est vraiment plus rapide.
- **Tu vois où passe le temps** : le détail est sous chaque réponse, et la durée habituelle de chaque étape dans « Réflexes ».
- **Des réponses gardées** : [garde une réponse](docs/MANUEL.md#garder-reponse), et la même question la redonne tout de suite.
- **En jaune citron dans la 3D** : chaque route a son point dans [Neural Live](docs/MANUEL.md#neural-live-couleurs), avec le temps gagné.

Versions d'avant : [résumé de la 0.64 à la 0.80](docs/ANCIENNES_NOUVEAUTES.md) et [historique complet](Atlas_Transfert_Claude/HISTORIQUE.md).

## Quelle IA pour ton PC ?

Dans « Catalogue IA », « La meilleure IA pour mon PC » mesure ton matériel et choisit pour toi. Repères tirés de la sélection d'Atlas :

| IA | Téléchargement | Pour |
|---|---:|---|
| Qwen3.5 2B | 1,9 Go | Petit PC |
| Qwen3.5 4B | 3,4 Go | Usage léger |
| Gemma 4 E4B | 6,1 Go | Usage léger, faite par Google |
| Qwen3.5 9B | 6,6 Go | Usage polyvalent, carte de 8 à 12 Go |
| Gemma 4 12B | 7,2 Go | Usage polyvalent, faite par Google |
| Qwen3.8 27B compacte | 13 Go | Meilleures réponses, carte de 16 Go |
| Qwen3.8 27B | 17,5 Go | Meilleures réponses, carte de 24 Go |
| Qwen4 35B | 32,9 Go, dont 11,5 restent sur le disque | PC très bien équipé, avec le second moteur |

Toutes voient les images. La sélection propose aussi des versions sans refus, et la recherche donne accès aux autres IA publiées en GGUF.

Il faut plus de mémoire libre que la taille du téléchargement. La mémoire de la carte graphique compte plus que la RAM pour la vitesse.

**Cartes graphiques** : pour discuter, Ollama utilise les cartes NVIDIA et AMD prises en charge, et le second moteur (llama.cpp) passe par Vulkan ; le réglage est dans « Diagnostics & modèles ».
Pour entraîner, une carte compatible CUDA ou ROCm est plus rapide. Sans elle, Atlas lit l'IA couche par couche depuis le disque et calcule sur le processeur, plus lentement.

## Vie privée et sécurité

- **Local par défaut** : l'IA et l'interface tournent sur ton PC et n'écoutent que lui.
- **Ce qui peut sortir** : une recherche web envoie ta requête à un moteur public. Dans le chat, « Internet » est sur « Automatique » au départ :
  choisis « Désactivé » pour une demande privée.
- **Fermés au départ** : IA en ligne, Google, navigateur, logiciels du PC, téléphone et mini-datacenter. Si tu actives les IA en ligne, ta demande part chez un hébergeur.
- **Tes clés** restent dans le fichier `.env` ou le coffre de ton PC. Ne les partage jamais.
- **Une IA peut se tromper** ou inventer : vérifie ce qui est important. Les niveaux « Non censuré » et « Extrême » se trompent plus souvent.

À lire avant d'ouvrir un accès ou de relier un appareil : [vie privée et sécurité, en détail](docs/VIE_PRIVEE.md).

## Mettre à jour, sauvegarder, désinstaller

- **[Mettre à jour](docs/MANUEL.md#mises-a-jour)** : Atlas vérifie GitHub à chaque démarrage et demande ton accord. Il contrôle le fichier reçu, sauvegarde l'ancienne version
  dans `_backups` et la remet en cas de problème. Une barre montre chaque étape : laisse la fenêtre ouverte, une à deux minutes en général. À la main : `METTRE_A_JOUR.bat`, Atlas fermé.
- **Sauvegarder** : tes conversations, souvenirs et réglages sont dans `%LOCALAPPDATA%\Atlas IA Local`. Ferme Atlas et copie ce dossier, ou règle
  une copie automatique dans « Disques & NAS ».
- **[Désinstaller](docs/MANUEL.md#desinstaller)** : Paramètres de Windows > Applications > Atlas IA. Une fenêtre te demande, type par type, s'il faut garder, exporter ou supprimer tes données, puis quels modèles et logiciels retirer. Par défaut, tes données sont gardées, et seul ce qu'Atlas a installé lui-même est coché. L'accès de ton téléphone est toujours refermé.
- **[Reprendre tes données](docs/MANUEL.md#reprendre-donnees)** : gardées, elles reviennent seules à la réinstallation ; exportées, elles se reprennent dans « Vérifier & réparer ».

Le [fichier `.env`](docs/MANUEL.md#jeton-github) garde tes clés et quelques réglages, tous expliqués dans [`.env.example`](Atlas_Transfert_Claude/.env.example).

## Ce qui est vérifié, et ce qui ne l'est pas

| | Fonctions |
|---|---|
| **Utilisables** | Chat, fichiers, projets, mémoire, catalogue et mises à jour des IA, second moteur, choix de l'IA selon la demande, travail à plusieurs, rangement des IA, protection du PC |
| **Expérimentales** | Travaux confiés, tâches programmées, Google, navigateur, logiciels du PC, téléphone, mini-datacenter, réflexes, Atelier PCB, Laboratoire neuronal, entraînement, intelligence évolutive (ACEE, DNGE, ANRE), modèle réparti, rig, Android |
| **Limites connues** | Pas d'entraînement rapide sur une carte AMD sous Windows, processeur sans température lisible sous Windows, une seule IA du second moteur à la fois, Heretic et Unsloth étudiés mais pas intégrés |

Partie par partie, avec les conditions de chaque essai : [ce qui a été essayé pour de vrai](docs/ESSAIS.md).

## En cas de problème

| Symptôme | À essayer |
|---|---|
| [Aucun modèle, ou pas de réponse](docs/MANUEL.md#aucun-modele) | « Vérifier & réparer » > « Réparer automatiquement », puis installe un modèle depuis le catalogue |
| [Atlas est lent](docs/MANUEL.md#atlas-lent) | Prends un modèle plus petit, ou ferme les programmes qui occupent la carte graphique |
| [Mémoire insuffisante](docs/MANUEL.md#memoire-insuffisante) | Réduis le contexte dans « Diagnostics & modèles », ou change de modèle |
| [« Port 11435 occupé »](docs/MANUEL.md#port-occupe) | Ferme toutes les fenêtres d'Atlas, puis rouvre-le |
| [Un téléchargement échoue](docs/MANUEL.md#telechargement-bloque) | Vérifie la place libre, la connexion et la date du PC, puis appuie sur « Reprendre » : la partie reçue est gardée |
| [Une mise à jour a été annulée](docs/MANUEL.md#maj-annulee) | La raison s'affiche dans Atlas ; si un fichier est occupé, redémarre le PC puis réessaie. Si Atlas ne s'ouvre plus, relance le dernier Setup : tes données restent |
| [Le micro ne marche pas](docs/MANUEL.md#micro-refuse) | Autorise le micro dans Windows et installe la dictée |
| La fenêtre ne s'ouvre pas | Lance `DEMARRER.bat /console` et lis `atlas-bureau.log` dans le dossier d'Atlas |

D'autres cas : [tout le dépannage](docs/FONCTIONS.md#en-cas-de-problème).

## En savoir plus

- [Manuel complet](docs/MANUEL.md) : toutes les fiches, les captures et le lexique.
- [Toutes les fonctions](docs/FONCTIONS.md), avec la [liste des guides](docs/FONCTIONS.md#tous-les-guides).
- [Développer Atlas](docs/DEVELOPPER.md) : code, tests et publication.

## Licences

Aucune licence n'est encore choisie pour le code d'Atlas : par défaut, tous les droits sont réservés. Les logiciels, voix et modèles
utilisés ont leurs propres conditions : [détail des licences](docs/LICENCES.md).
