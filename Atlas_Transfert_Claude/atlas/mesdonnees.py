"""Données personnelles d'Atlas, rangées par type (v0.23.0) : mesurer, exporter, supprimer, reprendre.

Sert à la désinstallation (``uninstall.py``) et au bouton « Reprendre mes données ». Tout se fait sur ce PC, sans réseau.

La base ``atlas.sqlite3`` contient plusieurs types de données : TABLES dit à qui appartient chaque table, et un test vérifie
qu'aucune n'est oubliée. Un fichier inconnu de ce module est rangé dans « réglages » : il est donc gardé avec eux, jamais perdu.
"""
import hashlib
import json
import os
import re
import shutil
import sqlite3
import tempfile
import time
from pathlib import Path

DB = "atlas.sqlite3"
FORMAT = "atlas-export-1"
MANIFEST = "atlas-export.json"
PENDING = "reprise_en_attente.json"     # reprise à faire au prochain démarrage, avant d'ouvrir la base
DONE = "reprises.json"                  # exports déjà repris : une seconde fois créerait des doublons
RESULT = "reprise_resultat.json"

# (identifiant, nom affiché, ce que cela contient)
CATEGORIES = (
    ("discussions", "Discussions", "Tes conversations avec Atlas et les fichiers joints."),
    ("souvenirs", "Souvenirs et mémoire", "Ce qu'Atlas sait de toi, tes notes, ses leçons, ta mission et tes objectifs."),
    ("projets", "Projets", "Tes projets, leurs fichiers de connaissances et le code écrit par le Studio."),
    ("documents", "Fichiers créés par Atlas", "Le dossier Documents\\Atlas."),
    ("apprentissage", "Apprentissage de l'IA", "Modèles entraînés, examens, séances du Professeur, explorations, Labo et intelligence évolutive."),
    ("skills", "Skills et agents", "Les skills et agents installés, écrits ou améliorés."),
    ("reglages", "Réglages et clés", "Tes réglages, tes clés API, ta voix enregistrée et l'identité de ce PC sur ton réseau."),
    ("sauvegardes", "Sauvegardes", "Les copies de sécurité faites avant les mises à jour et avant de modifier un projet."),
)
IDS = tuple(c[0] for c in CATEGORIES)
LABELS = {c[0]: c[1] for c in CATEGORIES}

TABLES = {
    "discussions": ("chats", "messages", "retouches"),
    "souvenirs": ("notes", "pieces", "learned", "lessons", "mistakes", "note_reviews", "note_sketches", "personal_facts", "personal_settings", "direction", "echange_avant"),
    "projets": ("projects", "project_files", "project_pieces"),
    "apprentissage": ("experience", "teacher_items", "exam_questions", "exam_runs", "board_runs", "explorer_trips", "explorer_visits", "web_crafts",
                      "sites", "site_pages", "site_images", "site_sheets", "site_sheet_coverage",
                      "lab_targets", "lab_reports", "lab_defis"),
    "reglages": ("online_calls",),
}
INTERNAL = {"echange", "local_index_meta", "sqlite_sequence", "sqlite_stat1"}       # et l'index pieces_fts*, recalculé tout seul

# Liens entre tables : colonne -> table visée. Les numéros sont décalés ensemble pendant une reprise.
LINKS = {"messages": {"chat": "chats"}, "retouches": {"chat": "chats"}, "chats": {"project": "projects"}, "pieces": {"note": "notes"}, "learned": {"note": "notes"},
         "lessons": {"note": "notes"}, "mistakes": {"note": "notes"}, "note_reviews": {"note": "notes", "copie": "notes"}, "note_sketches": {"note": "notes"}, "experience": {"note": "notes"}, "project_files": {"project": "projects"},
         "project_pieces": {"file": "project_files", "project": "projects"},
         "site_pages": {"site": "sites", "note": "notes"}, "site_images": {"site": "sites"}, "site_sheets": {"site": "sites", "note": "notes"}, "site_sheet_coverage": {"site": "sites"}}
NUMBERED = {"chats", "messages", "retouches", "notes", "pieces", "personal_facts", "direction", "projects", "project_files", "project_pieces",
            "teacher_items", "exam_questions", "exam_runs", "board_runs", "explorer_trips", "sites", "site_sheets", "lab_targets", "lab_reports", "online_calls", "echange_avant"}

# Premier niveau du dossier de données -> type. Le reste : réglages, sauf ce qui est technique.
FOLDERS = {"fichiers": "discussions", "projets": "projets", "pcb": "projets", "neuronal": "apprentissage", "evolutive": "apprentissage",
           "examen": "apprentissage", "labo": "apprentissage", "professeur": "apprentissage", "distributed_versions": "apprentissage",
           "remote_jobs": "apprentissage", "skills": "skills", "agents": "skills", "skills_corbeille": "skills",
           "skills_versions": "skills", "skills_variantes": "skills", "_backups": "sauvegardes",
           "briques.json": "apprentissage", "ajouts": "projets", "agent": "projets", "reflexes": "apprentissage", "routes.json": "apprentissage", "conscience": "apprentissage", "journaux": "apprentissage", "parc-reseaux": "apprentissage"}
# sens.sqlite3 : index de la mémoire et lexique, gardés depuis la v0.75.1. Repris à part sous le nom INDEX_BACK : les numéros des notes ont pu changer,
# et ``sens.py`` y retrouve chaque texte par son empreinte au lieu de tout recalculer.
INDEX, INDEX_BACK = "sens.sqlite3", "sens_repris.sqlite3"
FOLDERS.update({INDEX: "souvenirs", "sens.json": "souvenirs"})
TECHNICAL = {"acces_pc.json", "apprendre_pc.json", "apprendre_pc.sqlite3", "apprendre_pc.sqlite3-journal", "rangement_pc.json", INDEX_BACK, INDEX_BACK + "-journal", "sens.sqlite3-wal", "sens.sqlite3-shm", "sens.sqlite3-journal", DB, DB + "-wal", DB + "-shm", DB + "-journal", "atlas.verrou", "ollama.pid", "cache", "traceur-pcb", "catalogue-pcb", "arduino", "arduino-pico", "arduino-esp32", "composants-kicad.sqlite", "composants-kicad.json", "telechargements", "telechargement_ia.json", "essais_ia.json", "maj_ia.json", "catalogue_ia.json", "moteur-llama", "7zip", "7zip.tmp", "redemarrage_requis.txt", "llama.log", "setup.json",
             "installation_en_attente.json", "logiciels_installes.json", "python_installe_par_atlas.txt", "activite.log", PENDING, RESULT, DONE,
             "coffre.bin", "telephone.json", "navigateur", "parc.json", "parc-savoir.json", "parc-releve.json", "parc-reprise.json", "parc-ia-copies.json", "parc-travaux.json", "parc-porte", "parc-client", "parc-ia", "bibliotheques", "vault_index.json", "plugins_programmes", "connecteurs_outils.json"}      # accès liés à ce PC : jamais exportés


class Places:
    """Tous les dossiers où Atlas écrit. Calculés une fois, pour que les tests puissent les déplacer."""

    def __init__(self, data=None, app=None, home=None, local=None):
        self.home = Path(home) if home else Path.home()
        self.local = Path(local) if local else Path(os.getenv("LOCALAPPDATA", self.home / ".local/share"))
        self.data = Path(data) if data else self.local / "Atlas IA Local"
        self.app = Path(app) if app else Path(__file__).resolve().parent.parent
        self.worker = self.local / "Atlas IA Worker"
        self.mobile = self.home / ".atlas-mobile"
        self.webview = self.local / "fr.atlas.ia.local"          # cache de la fenêtre Atlas-IA.exe
        self.documents = self.home / "Documents" / "Atlas"
        self.custom_workspace = os.getenv("ATLAS_WORKSPACE") or ""

    @property
    def env(self):
        return self.app / ".env"


# ---------------------------------------------------------------------------- fichiers
def is_link(path):
    """Lien ou jonction Windows : jamais suivi, son contenu n'appartient pas forcément à Atlas."""
    path = Path(path)
    return path.is_symlink() or bool(getattr(os.path, "isjunction", lambda p: False)(path))


def walk(root):
    """Fichiers réels sous ``root``, sans suivre les liens."""
    root = Path(root)
    if is_link(root):
        return
    if root.is_file():
        yield root
        return
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if not is_link(Path(folder) / d)]
        for name in files:
            p = Path(folder) / name
            if not is_link(p):
                yield p


def size(root):
    total = 0
    for p in walk(root):
        try:
            total += p.stat().st_size
        except OSError:
            pass
    return total


def human(n):
    for unit in ("octets", "Ko", "Mo", "Go"):
        if n < 1000 or unit == "Go":
            return (f"{n:.0f} {unit}" if unit in ("octets", "Ko") else f"{n:.1f} {unit}").replace(".", ",")
        n /= 1000


def _pieces(places):
    """(type, préfixe dans l'export, chemin) de chaque élément personnel, hors base de données.

    Les modèles téléchargés (``neuronal/bases`` sauf ``native``) et les moteurs de voix n'y sont pas : ils se retéléchargent."""
    if places.data.is_dir() and not is_link(places.data):
        for p in sorted(places.data.iterdir()):
            if p.name in TECHNICAL or p.name.endswith((".log", ".tmp")):
                continue
            if p.name == "voix":
                for name in ("ma-voix.wav", "voix.json"):
                    if (p / name).is_file():
                        yield "reglages", "donnees/voix/" + name, p / name
            elif p.name == "neuronal" and p.is_dir():
                for q in sorted(p.iterdir()):
                    if q.name != "bases":
                        yield "apprentissage", "donnees/neuronal/" + q.name, q
                    elif (q / "native").is_dir():
                        yield "apprentissage", "donnees/neuronal/bases/native", q / "native"
            else:
                kind = FOLDERS.get(p.name) or ("skills" if p.name.startswith("skills_") else "reglages")
                yield kind, "donnees/" + p.name, p
    if places.documents.is_dir() and not places.custom_workspace:
        yield "documents", "documents", places.documents
    if places.env.is_file():
        yield "reglages", "programme/.env", places.env
    if (places.app / "_backups").is_dir():
        yield "sauvegardes", "programme/_backups", places.app / "_backups"
    if places.worker.is_dir():
        yield "reglages", "noeud", places.worker
    if places.mobile.is_dir():
        yield "reglages", "mobile", places.mobile


# ---------------------------------------------------------------------------- base de données
def _connect(db):
    c = sqlite3.connect(str(db), timeout=20)
    c.execute("PRAGMA foreign_keys=ON")
    return c


def _tables(c, schema="main"):
    return {r[0] for r in c.execute(f"SELECT name FROM {schema}.sqlite_master WHERE type='table'")}


def owner(table):
    """Type auquel appartient une table, ou None si elle est technique."""
    if table in INTERNAL or table.startswith("pieces_fts"):
        return None
    return next((k for k, names in TABLES.items() if table in names), "reglages")


def _counts(places):
    """Nombre de lignes et poids approché de la base, par type."""
    out = {k: 0 for k in IDS}
    detail = {}
    if not (places.data / DB).is_file():
        return out, detail
    c = _connect(places.data / DB)
    try:
        for t in _tables(c):
            kind = owner(t)
            if kind is None:
                continue
            columns = [r[1] for r in c.execute(f'PRAGMA table_info("{t}")')]
            weight = "+".join(f'COALESCE(LENGTH(CAST("{x}" AS BLOB)),0)' for x in columns)
            n, total = c.execute(f'SELECT COUNT(*),COALESCE(SUM({weight}),0) FROM "{t}"').fetchone()
            detail[t] = n
            out[kind] += total
    finally:
        c.close()
    return out, detail


def _phrase(n, one, many):
    return f"{n} {one if n < 2 else many}"


def inventory(places):
    """Une ligne par type : {"id","label","hint","bytes","size","detail","empty"}. Ne modifie rien."""
    try:
        weights, rows = _counts(places)
    except sqlite3.DatabaseError:
        weights, rows = {k: 0 for k in IDS}, {}
    files = {k: 0 for k in IDS}
    for kind, _, path in _pieces(places):
        files[kind] += size(path)
    detail = {
        "discussions": _phrase(rows.get("chats", 0), "conversation", "conversations"),
        "souvenirs": _phrase(rows.get("personal_facts", 0), "souvenir", "souvenirs") + ", " + _phrase(rows.get("notes", 0), "note", "notes"),
        "projets": _phrase(rows.get("projects", 0), "projet", "projets"),
        "apprentissage": _phrase(rows.get("exam_runs", 0), "examen", "examens") + ", " + _phrase(rows.get("teacher_items", 0), "exercice", "exercices"),
        "documents": str(places.documents),
    }
    return [{"id": i, "label": label, "hint": hint, "bytes": weights[i] + files[i], "size": human(weights[i] + files[i]),
             "detail": detail.get(i, ""), "empty": not weights[i] and not files[i]} for i, label, hint in CATEGORIES]


def purge_tables(db, kinds):
    """Vide les tables de ces types et réécrit la base : rien d'effacé n'y reste lisible."""
    c = _connect(db)
    try:
        c.execute("PRAGMA secure_delete=ON")
        present = _tables(c)
        with c:
            if "echange" in present and kinds & {"discussions", "souvenirs"}:
                c.execute("DROP TABLE echange")       # vider CE PC n'est pas une suppression à répéter sur les autres PC reliés
                for t in ("echange_chat", "echange_souvenir", "echange_note"):
                    c.execute(f"DROP TRIGGER IF EXISTS {t}")
            for t in sorted(present - {"echange"}):
                if owner(t) in kinds:
                    c.execute(f'DELETE FROM "{t}"')
            if "projets" in kinds and "chats" in present and "project" in [r[1] for r in c.execute("PRAGMA table_info(chats)")]:
                c.execute("UPDATE chats SET project=NULL")       # la conversation reste, sans son projet
            if "souvenirs" in kinds:
                for t in present & {"site_pages", "site_sheets"}:
                    c.execute(f"UPDATE {t} SET note=NULL")       # un numéro de note libéré peut resservir
            if "souvenirs" in kinds and "pieces_fts" in present:
                c.execute("INSERT INTO pieces_fts(pieces_fts) VALUES('rebuild')")
        c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        c.execute("VACUUM")
        c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    finally:
        c.close()


# ---------------------------------------------------------------------------- export
def long_path(path):
    """Sous Windows, autorise plus de 260 caractères sous ce dossier. Ailleurs, le chemin tel quel."""
    text = os.path.abspath(path)
    if os.name != "nt" or text.startswith("\\\\?\\"):
        return Path(path)
    return Path("\\\\?\\UNC\\" + text[2:] if text.startswith("\\\\") else "\\\\?\\" + text)


def _hash(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _copy(source, target):
    """Copie puis relit la copie : l'original ne sera supprimé que si elle est exacte."""
    target.parent.mkdir(parents=True, exist_ok=True)
    before = _hash(source)
    shutil.copy2(source, target)
    if _hash(target) != before:
        raise OSError(f"Copie inexacte de {source}")
    return before


def _slug(text):
    return re.sub(r"[^\w -]+", "", str(text), flags=re.UNICODE).strip()[:60] or "sans titre"


def _readable(db, folder, kinds):
    """Copies lisibles sans Atlas : une page Markdown par conversation, et les souvenirs."""
    c = _connect(db)
    c.row_factory = sqlite3.Row
    try:
        present = _tables(c)
        if "discussions" in kinds and "chats" in present:
            out = folder / "discussions"
            out.mkdir(parents=True, exist_ok=True)
            for chat in c.execute("SELECT * FROM chats ORDER BY id"):
                text = [f"# {chat['title']}", ""]
                for m in c.execute("SELECT role,content FROM messages WHERE chat=? ORDER BY id", (chat["id"],)):
                    text += ["## " + ("Moi" if m["role"] == "user" else "Atlas"), "", m["content"], ""]
                (out / f"{chat['id']:04d} {_slug(chat['title'])}.md").write_text("\n".join(text), encoding="utf-8")
        if "souvenirs" in kinds:
            text = ["# Ce qu'Atlas savait", ""]
            if "personal_facts" in present:
                text += ["- " + r["text"] for r in c.execute("SELECT text FROM personal_facts ORDER BY id")]
            if "notes" in present:
                for r in c.execute("SELECT title,text FROM notes ORDER BY id"):
                    text += ["", "## " + r["title"], "", r["text"]]
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "souvenirs.md").write_text("\n".join(text) + "\n", encoding="utf-8")
    finally:
        c.close()


def _inside(path, parent):
    try:
        Path(path).resolve().relative_to(Path(parent).resolve())
        return True
    except ValueError:
        return False


def export(places, kinds, destination, log=print):
    """Copie ces types dans un nouveau dossier de ``destination``, vérifie tout, et renvoie ce dossier.

    En cas d'échec, le dossier incomplet est retiré et l'erreur remonte : l'appelant ne doit alors rien supprimer."""
    from . import __version__
    kinds = [k for k in IDS if k in kinds]
    if not kinds:
        raise ValueError("Rien à exporter.")
    if not str(destination).strip():
        raise ValueError("Choisis un dossier pour l'export.")
    destination = Path(destination).expanduser()
    if not destination.is_absolute() or not destination.is_dir():
        raise ValueError("Le dossier choisi pour l'export n'existe pas.")
    for place in (places.data, places.app, places.documents, places.worker, places.mobile):
        if _inside(destination, place):
            raise ValueError("Choisis un dossier d'export en dehors de ceux d'Atlas : ils peuvent être supprimés.")
    pieces = [(k, prefix, p) for k, prefix, p in _pieces(places) if k in kinds]
    db = places.data / DB
    need = sum(size(p) for _, _, p in pieces) + (2 * db.stat().st_size if db.is_file() else 0)
    if shutil.disk_usage(destination).free < need * 1.05 + 50e6:
        raise ValueError(f"Pas assez de place dans ce dossier : il faut environ {human(need * 1.05 + 50e6)}.")
    stamp = time.strftime("Atlas-export-%Y-%m-%d-%Hh%M")
    folder, n = destination / stamp, 2
    while folder.exists():
        folder, n = destination / f"{stamp}-{n}", n + 1
    folder.mkdir()
    try:
        files = {}
        for _, prefix, path in pieces:
            log("Copie : " + prefix)
            for p in walk(path):
                rel = prefix if p == path else prefix + "/" + p.relative_to(path).as_posix()
                if p.name == INDEX:                 # une base se copie par SQLite : l'index a pu être en train de s'écrire
                    from .vault import safe_snapshot
                    (folder / rel).parent.mkdir(parents=True, exist_ok=True)
                    safe_snapshot(p, folder / rel, -1)
                    files[rel] = _hash(folder / rel)
                else:
                    files[rel] = _copy(p, folder / rel)
        with_db = db.is_file() and any(k in TABLES for k in kinds)
        if with_db:
            log("Copie : base de données")
            from .vault import safe_snapshot
            safe_snapshot(db, folder / "base.sqlite3")
            purge_tables(folder / "base.sqlite3", set(IDS) - set(kinds))
            c = _connect(folder / "base.sqlite3")
            try:
                if c.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise OSError("La copie de la base est abîmée.")
                source = _connect(db)
                try:
                    for t in _tables(source):
                        if owner(t) in kinds:
                            q = f'SELECT COUNT(*) FROM "{t}"'
                            if c.execute(q).fetchone() != source.execute(q).fetchone():
                                raise OSError(f"La copie de la base est incomplète ({t}).")
                finally:
                    source.close()
                c.execute("PRAGMA journal_mode=DELETE")
            finally:
                c.close()
            _readable(folder / "base.sqlite3", folder / "a-lire", kinds)
            files["base.sqlite3"] = _hash(folder / "base.sqlite3")
        secret = "\nATTENTION : ce dossier contient tes clés et tes réglages. Ne le partage pas.\n" if "reglages" in kinds else ""
        (folder / "LISEZ-MOI.txt").write_text(
            "Données d'Atlas IA, exportées le " + time.strftime("%d/%m/%Y à %H:%M") + "\n\nContenu : " + ", ".join(LABELS[k] for k in kinds) + ".\n" + secret +
            "\nPour les retrouver dans Atlas : installe Atlas, ouvre « Vérifier & réparer », puis « Reprendre mes données ».\n"
            "Garde le dossier entier, sans renommer ce qu'il contient. Le sous-dossier « a-lire » s'ouvre sans Atlas.\n", encoding="utf-8")
        manifest = {"format": FORMAT, "id": os.urandom(8).hex(), "version": __version__, "date": time.time(), "types": kinds, "files": files}
        tmp = folder / (MANIFEST + ".tmp")
        tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, folder / MANIFEST)          # écrit en dernier : sans lui, l'export est incomplet
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    log(f"Export vérifié : {folder}")
    return folder


# ---------------------------------------------------------------------------- suppression
def _force(func, path, _):
    """Fichier en lecture seule (Git en crée) : Windows refuse de l'effacer tant qu'il l'est."""
    try:
        os.chmod(path, 0o700)
        func(path)
    except OSError:
        pass


def remove(path):
    """Supprime un fichier ou un dossier. Un lien est retiré sans toucher à ce qu'il vise. Vrai si plus rien ne reste."""
    path = Path(path)
    try:
        if path.is_symlink():
            path.unlink()
        elif is_link(path):
            os.rmdir(path)
        elif path.is_dir():
            shutil.rmtree(path, onerror=_force)
        elif path.exists():
            try:
                path.unlink()
            except PermissionError:
                os.chmod(path, 0o700)
                path.unlink()
    except OSError:
        pass
    return not os.path.lexists(path)


def delete(places, kinds, log=print):
    """Supprime ces types. Renvoie la liste de ce qui a résisté (fichier ouvert par un autre programme…)."""
    kinds, left = set(kinds), []
    for kind, _, path in list(_pieces(places)):
        if kind in kinds and not remove(path):
            left.append(str(path))
    db = places.data / DB
    if db.is_file():
        if set(TABLES) <= kinds:
            for name in (DB, DB + "-wal", DB + "-shm", DB + "-journal"):
                if not remove(places.data / name):
                    left.append(str(places.data / name))
        elif kinds & set(TABLES):
            try:
                purge_tables(db, kinds)
            except sqlite3.DatabaseError as exc:
                left.append(f"{db} ({exc})")
    for k in IDS:
        if k in kinds:
            log("Supprimé : " + LABELS[k])
    return left


# ---------------------------------------------------------------------------- reprise
def read_export(folder):
    """Vérifie un dossier exporté et renvoie son manifeste. Aucune donnée d'Atlas n'est modifiée."""
    folder = Path(str(folder).strip().strip('"')).expanduser()
    if not folder.is_absolute() or not folder.is_dir():
        raise ValueError("Ce dossier n'existe pas.")
    try:
        data = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError("Ce dossier n'est pas un export d'Atlas complet (atlas-export.json manque).") from exc
    if not isinstance(data, dict) or data.get("format") != FORMAT or not isinstance(data.get("files"), dict):
        raise ValueError("Cet export vient d'une version d'Atlas que celle-ci ne sait pas lire.")
    data["types"] = [k for k in IDS if k in (data.get("types") or [])]
    data["id"] = str(data.get("id", ""))
    for rel, digest in data["files"].items():
        parts = rel.split("/")
        if "\\" in rel or ":" in rel or any(x in ("", ".", "..") for x in parts) or parts[0] not in (
                "donnees", "documents", "programme", "noeud", "mobile", "base.sqlite3"):
            raise ValueError("Export refusé : il contient un chemin interdit.")
        if parts[0] == "programme" and rel != "programme/.env" and parts[1] != "_backups":
            raise ValueError("Export refusé : il contient un fichier de programme.")
        p = folder / rel
        if is_link(p) or not p.is_file() or _hash(p) != digest:
            raise ValueError(f"Export abîmé ou incomplet : {rel}")
    return folder, data


def find_exports(places):
    """Exports trouvés dans Documents, Bureau et Téléchargements, du plus récent au plus ancien."""
    out = []
    done = _json(places.data / DONE, [])
    for name in ("Documents", "Desktop", "Downloads", "OneDrive/Documents", "OneDrive/Desktop", "OneDrive/Bureau"):
        try:
            for m in (places.home / name).glob("Atlas-export-*/" + MANIFEST):
                data = _json(m, {})
                if isinstance(data, dict) and data.get("format") == FORMAT and isinstance(data.get("date"), (int, float)):
                    out.append({"folder": str(m.parent), "date": data["date"], "done": data.get("id") in done,
                                "types": [LABELS[k] for k in IDS if k in (data.get("types") or [])]})
        except OSError:
            pass
    return sorted(out, key=lambda x: -x["date"])


def _json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def plan_restore(places, folder):
    """Bouton « Reprendre » : contrôle l'export, puis prévoit la reprise au prochain démarrage d'Atlas."""
    folder = Path(str(folder).strip().strip('"')).expanduser()
    if folder.is_absolute() and not (folder / MANIFEST).is_file() and (folder / "catalog.json").is_file():
        from .vault_pack import read
        data, _ = read(folder)
    else:
        folder, data = read_export(folder)
    if data["id"] in _json(places.data / DONE, []):
        raise ValueError("Cet export a déjà été repris : recommencer créerait des doublons.")
    _save(places.data / PENDING, {"folder": str(folder)})
    return {"types": [LABELS[k] for k in data["types"]], "restart": True}


def _merge_db(source, db, kinds):
    """Ajoute les lignes de l'export à la base. Les numéros sont décalés si la base en contient déjà : rien n'est écrasé."""
    c = _connect(db)
    try:
        c.execute("PRAGMA foreign_keys=OFF")
        c.execute("ATTACH DATABASE ? AS x", (str(source),))
        theirs, ours = _tables(c, "x"), _tables(c)
        with c:
            wanted = [t for k in kinds for t in TABLES.get(k, ()) if t in theirs]
            shift = {}
            for t in wanted:
                if t not in ours:
                    c.execute(c.execute("SELECT sql FROM x.sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()[0])
                if t in NUMBERED:
                    shift[t] = c.execute(f'SELECT COALESCE(MAX(id),0) FROM main."{t}"').fetchone()[0]
            for t in wanted:
                mine = [r[1] for r in c.execute(f'PRAGMA main.table_info("{t}")')]
                columns = [r[1] for r in c.execute(f'PRAGMA x.table_info("{t}")')]
                if "project" in columns and "project" not in mine:
                    c.execute(f'ALTER TABLE main."{t}" ADD COLUMN project INTEGER')
                    mine.append("project")
                columns = [x for x in columns if x in mine]
                values = []
                for x in columns:
                    target = LINKS.get(t, {}).get(x)
                    if x == "id" and t in NUMBERED:
                        values.append(f'"{x}"+{shift[t]}')
                    elif target:
                        values.append(f'"{x}"+{shift[target]}' if target in shift else "NULL")
                    else:
                        values.append(f'"{x}"')
                names = ",".join(f'"{x}"' for x in columns)
                c.execute(f'INSERT OR IGNORE INTO main."{t}"({names}) SELECT {",".join(values)} FROM x."{t}"')
        c.execute("DETACH DATABASE x")
    finally:
        c.close()


def _merge_words(source, target):
    """Ajoute les corrections du lexique de l'export. Celles faites ici ne sont jamais remplacées."""
    ours, theirs = _json(target, {}), _json(source, {})
    if not isinstance(ours, dict) or not isinstance(theirs, dict):
        return
    words = [x for d in (theirs, ours) for x in d.get("lexique") or [] if isinstance(x, dict)]
    merged = {tuple(sorted((str(x.get("a")), str(x.get("b"))))): x for x in words}
    _save(target, {**theirs, **ours, "actif": ours.get("actif") is True or theirs.get("actif") is True, "lexique": list(merged.values())})


def _merge_env(source, target):
    """Reprend les clés de l'export, sans remplacer celles déjà renseignées."""
    from .updater import read_env
    current, old = read_env(target), read_env(source)
    from .online import write_env
    for key, value in old.items():
        if value and not current.get(key):
            write_env(target, key, value)


def restore(places, folder, log=print):
    """Remet les données d'un export. Un fichier différent déjà présent est d'abord copié dans _backups."""
    folder, data = read_export(folder)
    done = _json(places.data / DONE, [])
    if data["id"] in done:
        raise ValueError("Cet export a déjà été repris.")
    places.data.mkdir(parents=True, exist_ok=True)
    saved = places.data / "_backups" / time.strftime("avant-reprise-%Y%m%d-%H%M%S")
    roots = {"donnees": places.data, "documents": places.documents, "noeud": places.worker, "mobile": places.mobile, "programme": places.app}
    with tempfile.TemporaryDirectory() as tmp:
        if "base.sqlite3" in data["files"]:
            from .memory import Memory
            from .vault import safe_snapshot
            if (places.data / DB).is_file():
                saved.mkdir(parents=True, exist_ok=True)
                safe_snapshot(places.data / DB, saved / DB)
            Memory(places.data / DB)                # crée les tables de base sur une installation neuve
            copy = Path(tmp) / "base.sqlite3"       # l'export n'est jamais ouvert en écriture
            shutil.copy2(folder / "base.sqlite3", copy)
            _merge_db(copy, places.data / DB, data["types"])
            log("Base de données reprise.")
    count = 0
    for rel in sorted(data["files"]):           # une base passe avant son journal « -wal »
        if rel == "base.sqlite3":
            continue
        if rel == "programme/.env":
            _merge_env(folder / rel, places.env)
            continue
        top, _, rest = rel.partition("/")
        target = roots[top] / rest
        if rel == "donnees/" + INDEX:
            target = places.data / INDEX_BACK
            remove(target)
        if rel == "donnees/sens.json" and target.is_file():
            _merge_words(folder / rel, target)
            continue
        if target.is_file():
            if _hash(target) == data["files"][rel]:
                continue
            _copy(target, saved / rel)
            for end in ("-wal", "-shm"):        # journal de l'ancienne base SQLite : il abîmerait celle qui arrive
                old = target.with_name(target.name + end)
                if old.is_file():
                    _copy(old, saved / (rel + end))
                    remove(old)
        _copy(folder / rel, target)
        count += 1
    _save(places.data / DONE, [*done, data["id"]])
    log(f"{count} fichiers repris.")
    return {"types": [LABELS[k] for k in data["types"]], "files": count}


def resume(places, log=print):
    """Au démarrage, avant d'ouvrir la base : fait la reprise demandée. N'empêche jamais Atlas de démarrer."""
    pending = places.data / PENDING
    if not pending.is_file():
        return None
    folder = _json(pending, {}).get("folder", "")
    remove(pending)                     # un seul essai : un export abîmé ne doit pas bloquer chaque démarrage
    try:
        source = Path(folder)
        if not (source / MANIFEST).is_file() and (source / "catalog.json").is_file():
            from .vault_pack import materialize
            with tempfile.TemporaryDirectory(dir=long_path(tempfile.gettempdir())) as temp:
                export = materialize(source, Path(temp)/"export", places.data)
                result = {"ok": True, **restore(places, export, log)}
        else:
            result = {"ok": True, **restore(places, folder, log)}
    except Exception as exc:
        result = {"ok": False, "error": str(exc)}
        log(f"Reprise des données impossible : {exc}")
    try:
        _save(places.data / RESULT, result)
    except OSError:
        pass
    return result


def take_result(places):
    """Résultat de la dernière reprise, montré une seule fois."""
    path = places.data / RESULT
    result = _json(path, None)
    if result is not None:
        remove(path)
    return result
