"""Mise à jour d'Atlas depuis les « Releases » GitHub, sans dépendance externe.

Fonctionnement :
1. ``check`` lit la liste des Releases du dépôt et compare la plus récente à ``atlas.__version__``.
2. ``apply`` télécharge le zip de la Release et vérifie son empreinte SHA-256 dans
   ``SHA256SUMS.txt``. Il sauvegarde ensuite la version actuelle dans ``_backups/`` et
   remplace les fichiers du programme.
3. L'essentiel de la nouvelle version est vérifié (``atlas/verification.py``) : un échec restaure la
   sauvegarde. Les tests complets ont déjà réussi sous Windows avant la publication ; ``--tests-complets``
   les relance ici : jusqu'à ``MAX_MINOR`` échecs, la version est gardée avec un avertissement ; au-delà,
   elle est annulée.
4. Chaque étape est écrite dans ``_backups/avancement.json``, que la fenêtre Atlas-IA.exe affiche.
5. Le résultat est écrit dans ``_backups/derniere-maj.json`` et affiché dans l'interface.

Le dépôt est public : aucun jeton n'est nécessaire. Pour surveiller une copie privée, un jeton GitHub
(lecture seule) peut être mis dans la variable d'environnement ``ATLAS_GITHUB_TOKEN`` ou dans le fichier ``.env`` du dossier d'Atlas.
Le jeton n'est jamais affiché ni écrit ailleurs.

Les données personnelles (mémoire, coffre, modèles) sont dans ``%LOCALAPPDATA%`` :
la mise à jour n'y touche jamais.
"""
import argparse
import hashlib
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from . import __version__

APP_DIR = Path(__file__).resolve().parent.parent
DEFAULT_REPO = "stefankgeek/atlas-ia"
API = "https://api.github.com"
SUMS_NAME = "SHA256SUMS.txt"
ASSET_RE = re.compile(r"^atlas_v[0-9][0-9A-Za-z.\-]*\.zip$")
# Jamais remplacés, sauvegardés ni supprimés par une mise à jour.
PROTECTED = {".env", ".venv", ".venv_pipeline", ".venv_neural", "_backups",
             "historique_versions", "__pycache__", ".git", "unins000.exe", "unins000.dat",
             "atlas-bureau.log"}
OLD_SUFFIX = ".ancien"
STAGE_PREFIX = ".maj-"        # dossier de travail d'une mise à jour, dans _backups/
KEEP_NAME = "a-conserver.txt"  # présent si le retour arrière a échoué : le dossier contient alors l'ancienne version
# Sous Windows, n'ouvre pas de console pour les sous-processus (pip, tests).
NO_WINDOW = {"creationflags": 0x08000000} if os.name == "nt" else {}
KEEP_BACKUPS = 5
STAGE_REST = 2 * 3600          # un dossier de mise à jour plus récent peut encore servir au retour en arrière
MAX_DOWNLOAD = 500 * 1024 * 1024


class UpdateError(Exception):
    """Erreur lisible par l'utilisateur."""


# --- Configuration ---------------------------------------------------------------------------

def read_env(path=None):
    """Lit un fichier .env simple (CLE=valeur, # commentaires). Ne lève jamais d'erreur."""
    path = Path(path or APP_DIR / ".env")
    values = {}
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return values
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def settings(env_file=None):
    env = read_env(env_file)
    get = lambda k, d="": os.getenv(k) or env.get(k) or d
    return {
        "token": get("ATLAS_GITHUB_TOKEN"),
        "repo": get("ATLAS_UPDATE_REPO", DEFAULT_REPO),
        # auto : versions expérimentales proposées seulement si la version actuelle l'est aussi.
        "canal": get("ATLAS_UPDATE_CANAL", "auto").lower(),
        "actif": get("ATLAS_UPDATE_AUTO", "1") not in ("0", "non", "false", "off"),
    }


# --- Versions --------------------------------------------------------------------------------

def parse_version(text):
    """'v0.8.1-exp' -> ((0, 8, 1), 'exp'). Lève ValueError si le format est inconnu."""
    m = re.fullmatch(r"v?(\d+)\.(\d+)(?:\.(\d+))?(?:[-+.]?([0-9A-Za-z.\-]+))?", str(text).strip())
    if not m:
        raise ValueError(f"version illisible : {text!r}")
    nums = (int(m[1]), int(m[2]), int(m[3] or 0))
    return nums, (m[4] or "")


def version_key(text):
    """Clé de tri : une version finale passe devant une préversion de même numéro."""
    nums, suffix = parse_version(text)
    return nums, 0 if suffix else 1, suffix


def is_newer(candidate, current):
    return version_key(candidate) > version_key(current)


def is_prerelease(text):
    return bool(parse_version(text)[1])


# --- GitHub ----------------------------------------------------------------------------------

def _request(url, token, accept="application/vnd.github+json"):
    req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": "atlas-updater",
                                               "X-GitHub-Api-Version": "2022-11-28"})
    if token:
        # En-tête non transmis lors d'une redirection : le téléchargement final se fait sur un
        # stockage signé qui refuse un second mode d'authentification.
        req.add_unredirected_header("Authorization", f"Bearer {token}")
    return req


def _open(url, token, timeout, accept="application/vnd.github+json"):
    try:
        return urllib.request.urlopen(_request(url, token, accept), timeout=timeout)
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403, 404) and token:
            # Un ancien jeton expiré ou limité à un autre dépôt ne doit pas bloquer un dépôt public.
            return _open(url, "", timeout, accept)
        if exc.code == 404:
            raise UpdateError("Dépôt introuvable. Vérifie ATLAS_UPDATE_REPO dans .env ; un dépôt privé demande ATLAS_GITHUB_TOKEN "
                              "(voir GUIDE_INSTALLATION.md).")
        if exc.code == 403:
            raise UpdateError("GitHub limite les requêtes pour le moment. Réessaie plus tard.")
        raise UpdateError(f"GitHub a répondu {exc.code}.")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise UpdateError(f"GitHub injoignable ({getattr(exc, 'reason', exc)}).")


def fetch_releases(cfg, timeout=10):
    with _open(f"{API}/repos/{cfg['repo']}/releases?per_page=30", cfg["token"], timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def pick_release(releases, current=__version__, canal="auto"):
    """Choisit la Release la plus récente compatible avec le canal, ou None."""
    allow_pre = canal == "exp" or (canal == "auto" and is_prerelease(current))
    best = None
    for rel in releases:
        if rel.get("draft"):
            continue
        try:
            version = rel.get("tag_name", "")
            key = version_key(version)
        except ValueError:
            continue
        if (rel.get("prerelease") or is_prerelease(version)) and not allow_pre:
            continue
        assets = {a.get("name"): a for a in rel.get("assets", [])}
        zips = [a for n, a in assets.items() if n and ASSET_RE.match(n)]
        if not zips or SUMS_NAME not in assets:
            continue
        if best is None or key > best[0]:
            best = (key, {"version": version.lstrip("v"), "notes": rel.get("body") or "",
                          "zip": zips[0], "sums": assets[SUMS_NAME], "url": rel.get("html_url", "")})
    return best[1] if best else None


def check(cfg=None, current=__version__, timeout=10):
    cfg = cfg or settings()
    rel = pick_release(fetch_releases(cfg, timeout), current, cfg["canal"])
    newer = bool(rel) and is_newer(rel["version"], current)
    return {"current": current, "latest": rel["version"] if rel else current,
            "newer": newer, "release": rel}


def download(asset, token, dest, timeout=60, show=lambda done, size: None):
    url = asset.get("url") or asset["browser_download_url"]
    accept = "application/octet-stream"
    total = 0
    try:
        with _open(url, token, timeout, accept) as r, open(dest, "wb") as out:
            while True:
                chunk = r.read(1024 * 256)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_DOWNLOAD:
                    raise UpdateError("Téléchargement anormalement gros : abandon.")
                out.write(chunk)
                if asset.get("size"):
                    show(min(total, asset["size"]), asset["size"])
    except (OSError, http.client.HTTPException) as exc:
        raise UpdateError(f"Téléchargement interrompu ({exc}). Rien n'a été modifié.") from exc
    return dest


# --- Vérifications ---------------------------------------------------------------------------

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_sums(text):
    sums = {}
    for line in text.splitlines():
        parts = line.strip().split()
        if len(parts) == 2 and re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]):
            sums[parts[1].lstrip("*")] = parts[0].lower()
    return sums


def verify(path, name, sums_text):
    expected = parse_sums(sums_text).get(name)
    if not expected:
        raise UpdateError(f"{name} absent de {SUMS_NAME} : mise à jour refusée.")
    if sha256(path) != expected:
        raise UpdateError("Empreinte SHA-256 incorrecte : fichier corrompu ou modifié. Mise à jour refusée.")


def safe_extract(zip_path, dest):
    """Extrait en refusant les chemins absolus ou remontants (zip slip). Retourne la racine."""
    dest = Path(dest).resolve()
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            target = (dest / info.filename).resolve()
            if target != dest and dest not in target.parents:
                raise UpdateError(f"Chemin dangereux dans l'archive : {info.filename}")
        z.extractall(dest)
    root = dest
    entries = [p for p in dest.iterdir() if p.name != "__MACOSX"]
    if len(entries) == 1 and entries[0].is_dir() and not (dest / "atlas").exists():
        root = entries[0]
    if not (root / "atlas" / "__init__.py").is_file():
        raise UpdateError("Archive invalide : dossier atlas/ introuvable.")
    return root


# --- Sauvegarde, remplacement, retour arrière ------------------------------------------------

def backup(app_dir, label):
    folder = Path(app_dir) / "_backups"
    folder.mkdir(exist_ok=True)
    stamp = time.strftime("%Y-%m-%d_%H%M%S")
    target = folder / f"avant-maj_{label}_{stamp}.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for item in sorted(Path(app_dir).iterdir()):
            if item.name in PROTECTED or item.name.endswith(OLD_SUFFIX):
                continue
            paths = [item] if item.is_file() else [p for p in item.rglob("*") if p.is_file()]
            for p in paths:
                if "__pycache__" in p.parts:
                    continue
                z.write(p, p.relative_to(app_dir).as_posix())
    old = sorted(folder.glob("avant-maj_*.zip"), key=lambda p: p.stat().st_mtime)
    for extra in old[:-KEEP_BACKUPS]:
        extra.unlink(missing_ok=True)
    return target


def _rename(src, dst, attempts=6):
    """Déplace d'un bloc, sans rien effacer. Réessaie si un fichier est tenu un instant (antivirus)."""
    for i in range(attempts):
        try:
            os.rename(src, dst)
            return
        except OSError:
            if i == attempts - 1:
                raise
            time.sleep(0.3 * (i + 1))


def cleanup_old(app_dir=APP_DIR, rest=STAGE_REST):
    """Efface les restes des mises à jour précédentes (un exécutable en cours d'usage ne peut l'être qu'ensuite).

    Un dossier de moins de ``rest`` secondes est laissé : une mise à jour en cours y garde l'ancienne version."""
    for old in Path(app_dir).glob("*" + OLD_SUFFIX):
        try:
            old.unlink()
        except OSError:
            pass
    for stage in (Path(app_dir) / "_backups").glob(STAGE_PREFIX + "*"):
        try:
            recent = time.time() - stage.stat().st_mtime < rest
        except OSError:
            continue
        if not recent and not (stage / KEEP_NAME).exists():
            shutil.rmtree(stage, ignore_errors=True)


def replace(app_dir, new_root, stage, done=None):
    """Remplace les éléments de premier niveau fournis par la nouvelle version.

    Rien n'est effacé : l'ancien élément est mis de côté dans ``stage/ancien`` par un simple changement de nom.
    Windows refuse ce changement d'un bloc si un fichier est utilisé, donc le programme n'est jamais à moitié
    supprimé. ``done`` reçoit (nom, existait avant) au fur et à mesure, pour ``undo``."""
    done = [] if done is None else done
    old = Path(stage) / "ancien"
    old.mkdir(parents=True, exist_ok=True)
    for item in sorted(Path(new_root).iterdir()):
        if item.name in PROTECTED:
            continue
        target = Path(app_dir) / item.name
        existed = os.path.lexists(target)
        if existed:
            _rename(target, old / item.name)
        done.append((item.name, existed))
        _rename(item, target)
    return done


def undo(app_dir, stage, done):
    """Remet les éléments mis de côté par ``replace``. Continue malgré une erreur, puis la signale."""
    rejected = Path(stage) / "rejete"
    rejected.mkdir(parents=True, exist_ok=True)
    failure = None
    for name, existed in reversed(done):
        target = Path(app_dir) / name
        try:
            if os.path.lexists(target):
                _rename(target, rejected / name)
            if existed:
                _rename(Path(stage) / "ancien" / name, target)
        except OSError as exc:
            failure = exc
    if failure:
        raise failure


def restore(app_dir, saved, done):
    """Dernier recours quand ``undo`` échoue : remet depuis la sauvegarde ce que ``replace`` avait changé."""
    app_dir = Path(app_dir)
    names = {name for name, existed in done if existed}
    with zipfile.ZipFile(saved) as z:
        for member in z.infolist():
            if member.filename.split("/")[0] not in names or member.is_dir():
                continue
            target = app_dir / member.filename
            if target.is_file() and target.read_bytes() == z.read(member):
                continue                       # déjà le bon fichier, peut-être utilisé en ce moment
            z.extract(member, app_dir)


def other_instances(app_dir=APP_DIR):
    """Programmes d'Atlas déjà lancés depuis ce dossier, hors celui-ci et ceux qui l'ont lancé."""
    try:
        import psutil
    except ImportError:
        return []
    root = os.path.normcase(os.path.realpath(app_dir)) + os.sep
    try:
        mine = {os.getpid()} | {p.pid for p in psutil.Process().parents()}
    except psutil.Error:
        mine = {os.getpid()}
    found = []
    for p in psutil.process_iter(["pid", "name", "exe"]):
        exe = p.info["exe"]   # Windows nomme ses processus internes sans chemin (« Registry ») : à ignorer
        if exe and os.path.isabs(exe) and p.info["pid"] not in mine and os.path.normcase(os.path.realpath(exe)).startswith(root):
            found.append(p.info["name"] or str(p.info["pid"]))
    return found


BUSY = ("Atlas est déjà ouvert, ou une de ses tâches tourne encore. Ferme toutes ses fenêtres. "
        "Si aucune n'est visible, redémarre le PC.")


# --- Vérification de la nouvelle version -----------------------------------------------------

MAX_MINOR = 10   # au-delà, trop de choses sont cassées pour garder la nouvelle version
FAILED_RE = re.compile(r"^(?:ERROR|FAIL): \w+ \((test_\w+\.\w+\.\w+)\)", re.M)
HEAD_RE = re.compile(r"^(?:ERROR|FAIL|UNEXPECTED SUCCESS): (.+)$", re.M)
COUNT_RE = re.compile(r"^FAILED \((.*)\)\s*$", re.M)
RAN_RE = re.compile(r"^Ran (\d+) tests?", re.M)
# Nom compréhensible de ce que vérifie chaque fichier de tests, pour les avertissements.
AREAS = {"ajouts": "Mes ajouts", "capacites": "Ce qu'Atlas sait faire", "reprise_totale": "Reprise de tout l'apprentissage", "lecture": "Lecture des fichiers en entier", "formats": "Formats de fichiers", "tailles": "Taille des fichiers", "familles": "Familles de réseaux et variantes des skills", "journaux": "Journaux", "pouls": "Fenêtre figée", "conscience": "Ce qu'Atlas sait de son travail", "routes": "Routes d'Atlas", "fiches": "Mes fiches de savoir-faire", "ecran": "Voir l'écran, souris, clavier et jeux", "travaux": "Travaux confiés à un autre PC", "acces_pc": "Accès total au PC, apprentissage et rangement", "suivi": "Suivi de la relecture et de l'index", "sens": "Index de la mémoire : mots et sens", "relecture": "Relecture des skills et agents", "rappel": "Mémoire : bon dossier, sujet gardé et souvenirs", "dossiers": "Dossiers complets dans la discussion", "petite_ia": "Consignes courtes des toutes petites IA", "releve": "Relève quand une machine s'éteint", "reprise": "Fichiers relus au message suivant, code complet et réponse en français", "place": "Mémoire de la carte pleine", "tableau": "Tableau de notes : Atlas face aux autres IA", "skill_index": "Skills et agents", "copies": "Copie d'une IA depuis un autre PC", "savoir_web": "Fiches et skills tirés d'Internet", "erreurs": "Erreurs corrigées et exercices", "fidelite": "Réponses fidèles : sujet, sources, photos et brochages", "autonomy_067": "Synthèse par aspects, graphes de programmes, division et examen multimoteur", "intelligence_067": "Routeur appris, fusion, raisonnement et savoir-faire natifs", "cooperation_067": "Compétences composées et fédération contrôlée", "synthesis": "Synthèse inductive locale", "autonomy_lots_16_19": "Contexte, corrections et programmes natifs",
    "native_066": "Compréhension native et réponses documentées sans LLM",
    "cognitive_066": "Mémoire cognitive et conservation des acquis", "conversation_coherence": "Cohérence des discussions", "strata": "Intégration Strata", "strata_updates": "Maintenance de Strata", "web_neural": "Fiches progressives et apprentissage neuronal", "vault_multiple": "Destinations de sauvegarde multiples", "model_learning": "Apprentissage des modèles IA", "expertise": "Expertise et exercices neuronaux", "parc_long": "Entraînement distribué modulaire", "intensif": "Mode Intensif des appareils reliés", "briques": "Créations d'Atlas", "morceaux": "Entraînement de l'IA morceau par morceau", "comprehension": "Compréhension des demandes", "croissance": "Croissance des petits réseaux", "page": "Pages web", "noyau": "Noyau et appareils connectés", "liaisons": "Réseaux reliés et calcul reconnu", "neural_live": "Atlas Neural Live", "neural_branches": "Branches de la vue en 3D", "parc": "Mini-datacenter", "sonnette": "Mes autres PC", "echange": "Apprentissage partagé entre PC", "partage": "Choix de ce que chaque PC partage",
    "agent": "Travaux confiés à Atlas", "commandes": "Travail sur du code", "programme": "Le programme d'Atlas", "createur": "Création de skills et d'agents", "taches": "Tâches programmées", "reflexes": "Réflexes", "navigateur": "Navigateur d'Atlas", "pc": "Contrôle des logiciels", "plus": "Agent, accès et téléphone",
         "activity": "Activité en direct", "analyse": "Analyse de données", "artifacts": "Aperçus", "code_panel": "Panneau de code", "options_chat": "Options du message", "discuter": "Boutons « Discuter »", "chat_confort": "Chat", "connectors": "Connecteurs", "plugins": "Plugins",
    "core": "Fonctions de base", "direction": "Direction d'Atlas", "engine_orphan": "Moteur local",
    "evolutive": "Intelligence évolutive", "fiabilite_neuronale": "Fiabilité neuronale et mini-datacenter", "exam": "Examen", "explorer": "Explorateur web", "site_web": "Apprendre un site", "veille": "Apprentissage web approfondi", "files": "Fichiers", "import_folder": "Dossier dans la mémoire", "documents": "Documents et archives", "telechargement": "Téléchargements", "tls": "Connexion sécurisée", "miniatures": "Miniatures des fichiers",
    "neurolab": "Laboratoire neuronal", "fluidite": "Windows fluide", "puissance": "Configuration et arrêt général", "stockage": "Rangement, protection du PC et machines", "routeur": "Choix de l'IA et travail à plusieurs", "interface": "Apparence, menu et arrêt général", "logo_anime": "Logo animé et fenêtre de démarrage", "installation": "Installation des IA", "hub": "Catalogue et mises à jour des IA", "llamacpp": "Second moteur (llama.cpp)", "installed": "Mes IA installées",
    "generation": "Réponses du modèle", "gpu": "Carte graphique", "guide": "Premiers pas", "http": "Interface",
    "labo": "Labo sécurité", "load": "Charge du PC", "manual": "Manuel", "languages": "Langages du Studio", "memory_training": "Entraînement avec la mémoire",
    "moe": "Atlas-MoE", "pcb": "Atelier PCB", "savoir": "Savoir technique", "online": "IA en ligne", "personal": "Mémoire personnelle", "pipeline": "Réseau de calcul",
    "pipeline_neural": "Réseau de calcul", "projects": "Projets", "raccourcis": "Raccourcis Windows", "scripts_bat": "Scripts Windows",
    "setup_auto": "Vérifier et réparer", "install_all": "Tout installer", "instance": "Un seul Atlas à la fois", "skill_evolution": "Skills et agents", "skill_select": "Skills et agents",
    "skills": "Skills et agents", "teacher": "Mode Professeur", "think": "Réflexion du modèle", "uncensored": "Niveaux du chat",
    "updater": "Mises à jour", "uninstall": "Désinstallation et reprise des données", "vision": "Images", "voice": "Voix", "speech": "Belles voix",
}


def describe(name):
    """'test_exam.ExamTests.test_limites' -> 'Examen (test_limites)'."""
    m = re.search(r"test_(\w+)", name)
    area = AREAS.get(m[1]) if m else None
    return f"{area} ({name.rsplit('.', 1)[-1].strip(' )')})" if area else name


def essential_check(app_dir, python=None, timeout=300):
    """Lance le contrôle fourni par la nouvelle version. Renvoie (problème ou None, sortie)."""
    if not (Path(app_dir) / "atlas" / "verification.py").is_file():
        return "La nouvelle version est incomplète (atlas/verification.py absent).", ""
    try:
        r = subprocess.run([python or sys.executable, "-m", "atlas.verification"], cwd=app_dir, timeout=timeout,
                           capture_output=True, text=True, errors="replace", **NO_WINDOW)
    except subprocess.TimeoutExpired:
        return "La nouvelle version ne répond pas.", ""
    except OSError as exc:
        return f"La nouvelle version ne se lance pas ({exc}).", ""
    output = r.stdout + r.stderr
    if r.returncode == 0:
        return None, output[-3000:]
    said = re.findall(r"^GRAVE: (.+)$", r.stdout, re.M)
    return (said[-1] if said else "La nouvelle version s'arrête au démarrage") + ".", output[-3000:]


def count_failures(output):
    """Nombre d'échecs annoncé par unittest, ou None si les tests ne sont pas allés jusqu'au bout."""
    count = COUNT_RE.findall(output)
    if not count or not RAN_RE.search(output):
        return None
    return sum(int(n) for n in re.findall(r"(?:failures|errors|unexpected successes)=(\d+)", count[-1]))


def run_tests(app_dir, python=None, timeout=1800):
    """Lance tous les tests. Renvoie (problème grave ou None, avertissements, sortie).

    Quelques échecs sont relancés une seule fois, seuls : un antivirus qui tient un fichier un instant ne mérite
    même pas un avertissement."""
    python = python or sys.executable
    # Les tests relancés par leur nom sont dans tests/, et importent atlas/ depuis le dossier de l'application.
    env = dict(os.environ, PYTHONPATH=os.pathsep.join((str(Path(app_dir) / "tests"), str(app_dir))))

    def launch(*args, **kw):
        r = subprocess.run([python, "-m", "unittest", *args], cwd=app_dir, timeout=timeout, capture_output=True,
                           text=True, errors="replace", **kw, **NO_WINDOW)
        # Le bilan d'unittest est sur stderr ; stdout peut contenir le texte affiché par les tests eux-mêmes.
        return r.returncode == 0, r.stdout + r.stderr, r.stderr

    try:
        ok, output, report = launch("discover", "-s", "tests")
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, ["La vérification complète n'a pas pu se terminer."], str(exc)
    if ok:
        return None, [], output[-3000:]
    total = count_failures(report)
    if total is None:
        return "La vérification s'est arrêtée brutalement.", [], output[-3000:]
    if total > MAX_MINOR:
        return f"{total} vérifications sur {RAN_RE.findall(report)[-1]} ont échoué.", [], output[-3000:]
    names = FAILED_RE.findall(report)
    if len(names) != total:   # échec sans nom de test (préparation d'un groupe, fichier illisible) : pas de relance
        return None, sorted({describe(h) for h in HEAD_RE.findall(report)}) or ["Échec non identifié"], output[-3000:]
    names = sorted(set(names))
    print("Tests relancés une fois : " + ", ".join(names) + "\n" + output[-3000:], flush=True)
    try:
        ok, output, report = launch(*names, env=env)
    except (OSError, subprocess.TimeoutExpired) as exc:
        ok, output, report = False, str(exc), ""
    if ok:
        return None, [], output[-3000:]
    return None, [describe(n) for n in sorted(set(FAILED_RE.findall(report))) or names], output[-3000:]


# --- Résultat de la dernière mise à jour, affiché dans l'interface ---------------------------

def installed_version(app_dir):
    text = (Path(app_dir) / "atlas" / "__init__.py").read_text(encoding="utf-8")
    m = re.search(r"""__version__\s*=\s*["']([^"']+)""", text)
    return m[1] if m else "?"


def _result_file(app_dir):
    return Path(app_dir) / "_backups" / "derniere-maj.json"


def write_result(app_dir, data):
    """Ne lève jamais d'erreur : ne pas pouvoir noter le résultat ne doit pas changer le résultat."""
    path = _result_file(app_dir)
    try:
        path.parent.mkdir(exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(path)
    except OSError as exc:
        print(f"Résultat de la mise à jour non enregistré : {exc}", flush=True)


def last_result(app_dir=APP_DIR):
    try:
        data = json.loads(_result_file(app_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def notice(app_dir=APP_DIR, current=__version__):
    """Ce que l'interface doit signaler, ou {} : avertissement ou annulation pas encore lus, et toujours actuels."""
    r = last_result(app_dir)
    about = {"avertissement": r.get("version"), "annulee": r.get("previous")}.get(r.get("state"))
    return r if about == current and not r.get("seen") else {}


def mark_seen(app_dir=APP_DIR):
    r = last_result(app_dir)
    if r:
        write_result(app_dir, {**r, "seen": True})


def _progress_file(app_dir):
    return Path(app_dir) / "_backups" / "avancement.json"


def show_progress(app_dir, text, percent):
    """Étape en cours, lue par la fenêtre Atlas-IA.exe. Un échec d'écriture n'arrête jamais la mise à jour."""
    path = _progress_file(app_dir)
    try:
        path.parent.mkdir(exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"text": text, "percent": percent}, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
    except OSError:
        pass                      # fichier tenu un instant par la fenêtre qui le lit : l'étape suivante s'affichera


def install_requirements(app_dir, before, python=None):
    req = Path(app_dir) / "requirements.txt"
    if not req.exists() or req.read_bytes() == before:
        return True
    print("Les dépendances ont changé : installation…", flush=True)
    r = subprocess.run([python or sys.executable, "-m", "pip", "install", "-r", str(req)], cwd=app_dir,
                       capture_output=True, text=True, errors="replace", **NO_WINDOW)
    print(r.stdout[-2000:] + r.stderr[-2000:], flush=True)
    return r.returncode == 0


def apply_archive(zip_path, app_dir=APP_DIR, label=__version__, tests=True, python=None, log=print, complete=False,
                  show=lambda text, percent: None):
    """Installe une archive déjà vérifiée. Renvoie (sauvegarde, avertissements).

    ``tests`` : vérifie l'essentiel. ``complete`` : lance aussi toute la suite de tests, plusieurs minutes.

    Un problème grave restaure la sauvegarde ; un petit défaut est seulement signalé."""
    app_dir = Path(app_dir)
    req = app_dir / "requirements.txt"
    req_before = req.read_bytes() if req.exists() else b""
    # Sur le même disque que le programme : tout le remplacement se fait par changement de nom.
    (app_dir / "_backups").mkdir(exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=STAGE_PREFIX, dir=app_dir / "_backups"))
    try:
        new_root = safe_extract(zip_path, stage / "nouveau")
        version = installed_version(new_root)
        show("Sauvegarde de ta version actuelle…", 45)
        saved = backup(app_dir, label)
        log(f"Sauvegarde : {saved}")
        result = {"version": version, "previous": label, "date": time.strftime("%Y-%m-%d %H:%M"), "warnings": [],
                  "reason": "", "detail": "", "seen": False}
        done, warnings, output = [], [], ""
        try:
            show("Remplacement des fichiers d'Atlas…", 60)
            try:
                replace(app_dir, new_root, stage, done)
            except OSError as exc:
                raise UpdateError(f"Un fichier d'Atlas est utilisé par un autre programme ({exc}).") from exc
            if req.exists() and req.read_bytes() != req_before:
                show("Installation des modules Python qui ont changé…", 70)
            if not install_requirements(app_dir, req_before, python):
                raise UpdateError("Installation des dépendances échouée.")
            if tests:
                log("Vérification de l'essentiel…")
                show("Vérification de la nouvelle version…", 80)
                problem, output = essential_check(app_dir, python)
                if not problem and complete:
                    log("Vérification complète (tests)…")
                    show("Tests complets : plusieurs minutes…", 90)
                    problem, warnings, output = run_tests(app_dir, python)
                if problem or warnings:
                    log(output)
                if problem:
                    raise UpdateError(problem)
        except BaseException as exc:
            log(f"Mise à jour annulée : {type(exc).__name__} : {exc}")
            show("Problème rencontré : retour à la version précédente…", 90)
            req_new = req.read_bytes() if req.exists() else b""
            try:
                undo(app_dir, stage, done)
            except OSError as failure:
                log(f"Retour en arrière incomplet ({failure}) : fichiers repris dans la sauvegarde.")
                try:
                    restore(app_dir, saved, done)
                except (OSError, zipfile.BadZipFile) as last:
                    (stage / KEEP_NAME).write_text(f"Version {label} mise de côté : {last}", encoding="utf-8")
                    raise UpdateError(f"{exc} Le retour à la version {label} n'a pas pu se terminer ({last}). "
                                      f"Ferme Atlas, puis décompresse {saved} par-dessus son dossier.") from exc
            if req.exists() and not install_requirements(app_dir, req_new, python):
                log("Les dépendances de l'ancienne version n'ont pas pu être remises : utilise « Vérifier & réparer ».")
            write_result(app_dir, {**result, "state": "annulee", "reason": str(exc) or type(exc).__name__,
                                   "detail": output})
            if isinstance(exc, Exception):
                raise UpdateError(f"{exc} Retour à la version {label} effectué.") from exc
            raise
    finally:
        if not (stage / KEEP_NAME).exists():
            shutil.rmtree(stage, ignore_errors=True)
    write_result(app_dir, {**result, "state": "avertissement" if warnings else "ok", "warnings": warnings,
                           "detail": output if warnings else ""})
    return saved, warnings


# --- Version personnelle : copie de travail modifiée par Atlas et acceptée par la personne (programme.py) ---

LOCAL_ZIP, LOCAL_NOTE = "version-perso.zip", "version-perso.json"          # en attente du prochain démarrage
OFFICIAL_ZIP, CUSTOM_NOTE = "version-officielle.zip", "version-perso-installee.json"


def _read_note(app_dir, name):
    try:
        data = json.loads((Path(app_dir) / "_backups" / name).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_note(app_dir, name, data):
    path = Path(app_dir) / "_backups" / name
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def custom(app_dir=APP_DIR):
    """Note de la version personnelle en service, ou {}."""
    return _read_note(app_dir, CUSTOM_NOTE)


def official_ready(app_dir=APP_DIR):
    return bool(custom(app_dir)) and (Path(app_dir) / "_backups" / OFFICIAL_ZIP).is_file()


def pending_local(app_dir=APP_DIR):
    """Installation préparée pour le prochain démarrage, ou {}."""
    note = _read_note(app_dir, LOCAL_NOTE)
    return note if note.get("sha256") and (Path(app_dir) / "_backups" / LOCAL_ZIP).is_file() else {}


def drop_local(app_dir=APP_DIR):
    for name in (LOCAL_NOTE, LOCAL_ZIP):
        (Path(app_dir) / "_backups" / name).unlink(missing_ok=True)


def prepare_local(app_dir, contents, note):
    """Range la version à poser. ``contents`` : {chemin: octets}. La note est écrite en dernier : sans elle, rien ne s'installe."""
    drop_local(app_dir)
    folder = Path(app_dir) / "_backups"
    folder.mkdir(exist_ok=True)
    with zipfile.ZipFile(folder / LOCAL_ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        for rel, body in sorted(contents.items()):
            z.writestr(rel, body)
    _write_note(app_dir, LOCAL_NOTE, {**note, "sha256": sha256(folder / LOCAL_ZIP), "at": time.time()})


def prepare_official(app_dir=APP_DIR):
    if not official_ready(app_dir):
        raise ValueError("Aucune version officielle n'est gardée : la version en service est déjà l'officielle.")
    drop_local(app_dir)
    folder = Path(app_dir) / "_backups"
    shutil.copy2(folder / OFFICIAL_ZIP, folder / LOCAL_ZIP)
    _write_note(app_dir, LOCAL_NOTE, {"kind": "officielle", "title": "Version officielle", "sha256": sha256(folder / LOCAL_ZIP), "at": time.time()})


def apply_local(app_dir=APP_DIR, log=print, tests=True, python=None):
    """Pose la version préparée. Renvoie sa note, ou None. Même sauvegarde, même contrôle et même retour en arrière qu'une mise à jour."""
    app_dir = Path(app_dir)
    note = pending_local(app_dir)
    if not note:
        return None
    folder = app_dir / "_backups"
    if other_instances(app_dir):
        raise UpdateError(BUSY)
    official = note.get("kind") == "officielle"
    # Retirée de l'attente avant de commencer : une version qui échoue n'est jamais réessayée en boucle.
    ready = folder / f"pose-{LOCAL_ZIP}"
    os.replace(folder / LOCAL_ZIP, ready)
    drop_local(app_dir)
    title = ("Retour à la version officielle" if official else "Installation de ta version modifiée") + "\n"
    show = lambda text, percent: show_progress(app_dir, title + text, percent)
    try:
        if sha256(ready) != note["sha256"]:
            raise UpdateError("Le fichier préparé a été modifié : installation refusée.")
        before = custom(app_dir)
        saved, _ = apply_archive(ready, app_dir, installed_version(app_dir), tests, python, log, show=show)
        if official:
            for name in (CUSTOM_NOTE, OFFICIAL_ZIP):
                (folder / name).unlink(missing_ok=True)
        else:
            if not before:
                shutil.copy2(saved, folder / OFFICIAL_ZIP)
            for name in note.get("removed") or []:       # le remplacement ne retire pas un fichier absent de la nouvelle version
                if re.fullmatch(r"[\w .()-]+", str(name)) and name not in PROTECTED:
                    (app_dir / name).unlink(missing_ok=True)
            _write_note(app_dir, CUSTOM_NOTE, {"title": note.get("title", ""), "at": time.time()})
        show("Terminé.", 100)
    finally:
        ready.unlink(missing_ok=True)
    return note


def local_step(app_dir=APP_DIR, box=None, log=print):
    """Au démarrage : pose la version préparée, s'il y en a une. Vrai si le démarrage doit continuer sans chercher d'autre mise à jour."""
    if not pending_local(app_dir):
        return False
    while box and other_instances(app_dir):
        if box(f"{BUSY}\n\nClique ensuite sur Réessayer, ou sur Annuler pour garder ta version actuelle.", "Atlas IA – installation", 0x05 | 0x30) != 4:
            return True
    try:
        note = apply_local(app_dir, log)
        said, icon = ("Atlas est revenu à la version officielle." if note.get("kind") == "officielle" else "Ta version modifiée d'Atlas est en service. Pour revenir en arrière : « Confier un travail », "
                      "« Le programme d'Atlas », ou REVENIR_VERSION_OFFICIELLE.bat dans le dossier d'Atlas."), 0x40
    except UpdateError as exc:
        said, icon = f"L'installation n'a pas abouti :\n{exc}", 0x10
    log(said)
    if box:
        box(said, "Atlas IA – installation", icon)
    return True


def warning_text(warnings):
    n = len(warnings)
    return (f"L'essentiel fonctionne, mais {n} petite{'s' * (n > 1)} vérification{'s' * (n > 1)} "
            f"{'ont' if n > 1 else 'a'} échoué :\n" + "\n".join("- " + w for w in warnings))


def update(cfg=None, info=None, app_dir=APP_DIR, tests=True, log=print, complete=False):
    cfg = cfg or settings()
    info = info or check(cfg)
    if not info["newer"]:
        return None
    if other_instances(app_dir):
        raise UpdateError(BUSY)
    rel = info["release"]
    title = f"Mise à jour vers la version {rel['version']}\n"
    show = lambda text, percent: show_progress(app_dir, title + text, percent)
    show("Téléchargement…", 0)
    with tempfile.TemporaryDirectory(prefix="atlas-dl-", ignore_cleanup_errors=True) as tmp:
        log(f"Téléchargement de la version {rel['version']}…")
        zip_path = download(rel["zip"], cfg["token"], Path(tmp) / rel["zip"]["name"],
                            show=lambda done, size: show(f"Téléchargement : {done / 1e6:.0f} Mo sur {size / 1e6:.0f} Mo", 40 * done // size))
        sums = download(rel["sums"], cfg["token"], Path(tmp) / SUMS_NAME).read_text("utf-8")
        verify(zip_path, rel["zip"]["name"], sums)
        log("Empreinte SHA-256 vérifiée.")
        saved = apply_archive(zip_path, app_dir, info["current"], tests, log=log, complete=complete, show=show)
        drop_local(app_dir)                          # préparée pour l'ancienne version : elle la remettrait
        for name in (CUSTOM_NOTE, OFFICIAL_ZIP):
            (Path(app_dir) / "_backups" / name).unlink(missing_ok=True)
        show("Terminé.", 100)
        return saved


# --- Ligne de commande -----------------------------------------------------------------------

def _ask(question):
    try:
        return input(f"{question} [O/N] ").strip().lower() in ("o", "oui", "y", "yes")
    except EOFError:
        return False


def _message_box(text, title, flags):
    """Boîte de dialogue Windows native. Renvoie le bouton choisi (6 = Oui) ou None hors Windows."""
    if os.name != "nt":
        return None
    import ctypes
    MB_TOPMOST, MB_SETFOREGROUND = 0x40000, 0x10000
    return ctypes.windll.user32.MessageBoxW(None, text, title, flags | MB_TOPMOST | MB_SETFOREGROUND)


CUSTOM_WARNING = ("Attention : elle remplacera les changements faits au programme d'Atlas. Ils restent dans « Le programme d'Atlas », "
                  "où tu pourras les reporter.\n\n")


def gui(cfg):
    """Mode utilisé par la fenêtre Atlas-IA.exe : aucune console, questions en boîte de dialogue."""
    title = "Atlas IA – mise à jour"
    if local_step(box=_message_box if os.name == "nt" else None, log=lambda *a: print(*a, flush=True)):
        return 0
    if not cfg["actif"]:
        return 0
    try:
        info = check(cfg, timeout=5)
    except UpdateError as exc:
        print(f"Mise à jour non vérifiée : {exc}", flush=True)
        return 0
    if not info["newer"]:
        return 0
    rel = info["release"]
    notes = rel["notes"][:600] + ("…" if len(rel["notes"]) > 600 else "")
    last = last_result()
    again = ("Attention : l'installation de cette version a déjà été annulée une fois.\n"
             f"Raison : {last.get('reason', '')[:300]}\n\n"
             if last.get("state") == "annulee" and last.get("version") == rel["version"] else "")
    question = (f"Une nouvelle version d'Atlas est disponible : {rel['version']}\n"
                f"Version installée : {info['current']}\n\n{again}{CUSTOM_WARNING if custom() else ''}{notes}\n\n"
                "L'installer maintenant ? Atlas sauvegarde ta version, installe la nouvelle et la vérifie. "
                "La fenêtre d'Atlas montre l'avancement : laisse-la ouverte.")
    if _message_box(question, title, 0x04 | 0x20) != 6:  # MB_YESNO | MB_ICONQUESTION
        return 0
    while other_instances():
        if _message_box(f"{BUSY}\n\nClique ensuite sur Réessayer, ou sur Annuler pour garder ta version.",
                        title, 0x05 | 0x30) != 4:  # MB_RETRYCANCEL | MB_ICONWARNING, IDRETRY
            return 0
    try:
        _, warnings = update(cfg, info, log=lambda *a: print(*a, flush=True))
    except UpdateError as exc:
        print(f"Échec de la mise à jour : {exc}", flush=True)
        _message_box(f"La mise à jour a échoué :\n{exc}", title, 0x10)  # MB_ICONERROR
        return 1
    done = f"Atlas est passé en version {rel['version']}."
    if warnings:
        _message_box(f"{done}\n\n{warning_text(warnings)}\n\nTu peux utiliser Atlas normalement.", title, 0x30)  # MB_ICONWARNING
    else:
        _message_box(done, title, 0x40)  # MB_ICONINFORMATION
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description="Mise à jour d'Atlas depuis GitHub")
    p.add_argument("action", choices=["check", "apply", "demarrage", "gui", "officielle"], nargs="?", default="apply")
    p.add_argument("--oui", action="store_true", help="Installer sans demander confirmation")
    p.add_argument("--sans-tests", action="store_true", help="Ne rien vérifier après la mise à jour")
    p.add_argument("--tests-complets", action="store_true", help="Lancer aussi toute la suite de tests (plusieurs minutes)")
    args = p.parse_args(argv)
    cfg = settings()
    cleanup_old()
    if args.action == "gui":
        return gui(cfg)
    if args.action == "officielle":                  # secours, si l'écran d'une version modifiée ne marche plus
        try:
            prepare_official()
        except ValueError as exc:
            print(exc)
            return 0
        local_step()
        return 0
    quiet = args.action == "demarrage"
    if quiet and local_step():
        return 0
    if quiet and not cfg["actif"]:
        return 0
    try:
        info = check(cfg, timeout=5 if quiet else 15)
    except UpdateError as exc:
        print(("Mise à jour non vérifiée : " if quiet else "") + str(exc))
        return 0 if quiet else 1
    if not info["newer"]:
        if not quiet:
            print(f"Atlas est à jour (version {info['current']}).")
        return 0
    rel = info["release"]
    print(f"\nNouvelle version d'Atlas disponible : {rel['version']} (installée : {info['current']}).")
    if rel["notes"]:
        print("Nouveautés :\n" + rel["notes"][:1500])
    if args.action == "check":
        return 0
    if not (args.oui or _ask("Installer maintenant ?")):
        print("Mise à jour reportée.")
        return 0
    try:
        _, warnings = update(cfg, info, tests=not args.sans_tests, complete=args.tests_complets)
    except UpdateError as exc:
        print(f"Échec de la mise à jour : {exc}")
        return 1
    print(f"Atlas est passé en version {rel['version']}.")
    if warnings:
        print(warning_text(warnings))
    return 0


if __name__ == "__main__":
    sys.exit(main())
