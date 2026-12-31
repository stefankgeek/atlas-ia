# Développer Atlas

Organisation du code, lancement depuis les sources, tests et publication.

Retour au [README](../README.md).

[![Version Atlas](https://github.com/stefankgeek/atlas-ia/actions/workflows/release.yml/badge.svg)](https://github.com/stefankgeek/atlas-ia/actions/workflows/release.yml)

L'application est en Python, avec une interface en HTML, CSS et JavaScript sans framework. La fenêtre Windows utilise Tauri (Rust) et WebView2.

```text
atlas-ia/
├── Atlas_Transfert_Claude/   l'application, livrée aux utilisateurs
│   ├── atlas/                code Python
│   │   ├── server.py         serveur local et API
│   │   ├── assistant.py      chat, recherche et mémoire
│   │   ├── agent.py          travaux confiés
│   │   ├── commandes.py      commandes et tests lancés dans un dossier, avec accord
│   │   ├── programme.py      copie de travail du programme d'Atlas
│   │   ├── createur.py       skills et agents créés à la demande
│   │   ├── skill_index.py    index par le sens et choix appris
│   │   ├── agent_outils.py   dossier confié et outils de l'agent
│   │   ├── taches.py         tâches programmées
│   │   ├── methodes.py       méthodes apprises de tes avis
│   │   ├── reflexes.py       petits réseaux créés par Atlas
│   │   ├── briques.py        créations d'Atlas : éteindre, supprimer, reprendre
│   │   ├── google.py         Gmail, Agenda et Drive
│   │   ├── navigateur.py     navigateur de l'agent
│   │   ├── pc.py             logiciels Windows autorisés
│   │   ├── telephone.py      accès depuis le téléphone
│   │   ├── parc/             mini-datacenter : porte, invitations, client, tâches, contrôle, IA répartie, petits réseaux
│   │   ├── ollama.py         moteur local
│   │   ├── llamacpp.py       second moteur
│   │   ├── hub.py            catalogue et mises à jour des IA
│   │   ├── routeur.py        choix de l'IA selon la demande
│   │   ├── stockage.py       rangement des IA
│   │   ├── protection.py     chaleur et mémoire
│   │   ├── online.py         routeur des IA en ligne
│   │   ├── uncensored.py     niveaux du chat
│   │   ├── connexions/       hébergeurs gratuits
│   │   ├── studio.py         écrire, tester, corriger
│   │   ├── sandbox.py        exécution dans Docker
│   │   ├── evolution.py      entraînement et versions du modèle
│   │   ├── evolutive/        ACEE, DNGE, ANRE et Guardian
│   │   ├── neurolab.py       Laboratoire neuronal
│   │   ├── pcb/              Atelier PCB
│   │   ├── savoir/           fiches de dépannage et bibliothèques
│   │   ├── labo/             Labo sécurité
│   │   ├── manuel/           fiches du manuel intégré
│   │   ├── updater.py        mises à jour
│   │   └── static/           interface
│   └── tests/                tests automatiques
├── bureau/                   fenêtre Windows (Tauri)
├── installeur/               installeur Windows (Inno Setup)
├── outils/                   fabrication des versions, captures et aide GitHub
├── docs/                     manuel complet et images de cette page
└── .github/workflows/        tests, fabrication et publication
```

**Lancer depuis les sources** (Python 3.10 ou plus récent, [Ollama](https://ollama.com/download) pour le modèle local) :

```bash
git clone https://github.com/stefankgeek/atlas-ia.git
cd atlas-ia/Atlas_Transfert_Claude
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
python -m pip install -r requirements.txt
python lancer.py --port 8765     # puis http://127.0.0.1:8765/
```

`--no-browser` n'ouvre pas le navigateur et `--data-dir <dossier>` utilise un autre dossier de données, pratique pour essayer sans toucher aux tiennes.

**Tester**, depuis `Atlas_Transfert_Claude` :

```bash
python -m unittest discover -s tests -v    # tous les tests
python -m atlas.verification               # contrôle de l'essentiel
python -m atlas.setup_auto diagnostic      # composants présents ou manquants
```

**Publier une version** : change le numéro dans `atlas/__init__.py`, `atlas/evolutive/__init__.py` et `bureau/src-tauri/`, ajoute une section en haut de
[HISTORIQUE.md](../Atlas_Transfert_Claude/HISTORIQUE.md), fusionne sur `main`, puis lance le workflow « Version Atlas » avec « Publier ».

**Mettre l'aide à jour** avec chaque modification : fiches du manuel (`atlas/manuel/`), boutons « i », infobulles, [FONCTIONS.md](FONCTIONS.md) et README. Puis, à la racine :

```bash
python outils/aide_github.py    # réécrit docs/MANUEL.md et la liste des hébergeurs
```

Un test échoue si `docs/MANUEL.md` est en retard ou si une fiche du manuel n'est pas citée dans `docs/FONCTIONS.md`.
[Détails de la publication](../Atlas_Transfert_Claude/GUIDE_INSTALLATION.md#5-publier-une-nouvelle-version-développeur)
