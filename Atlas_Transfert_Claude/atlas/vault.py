"""Bibliothèque sur disque/NAS. SQLite actif reste local; snapshots SQLite cohérents."""
import hashlib
import json
import math
import os
import re
import shutil
import sqlite3
import tempfile
import threading
import time
from contextlib import ExitStack, closing
from pathlib import Path
from .worker import secure_write
from .memory import LOCAL_SOURCES
from .vault_index import Index, fresh, scan

# Les champs historiques restent lisibles par les anciens clients et fichiers de réglages.
DEFAULT={"enabled":False,"directory":"","location_kind":"local","interval_minutes":30,"budget_gib":100,"backup_database":False,"max_sources":10000,"extra_destinations":[],"history_count":3,"backup_intelligence":False,"on_learning":True}
MAX_DESTINATIONS = 8
CHUNK = 1024 * 1024
RETRY_SECONDS = 60
RETRY_MAX_SECONDS = 1800       # une erreur qui dure ne doit pas occuper le disque sans arrêt
CHAT_PAUSE = .04
# Une copie de la base pèse souvent plus d'un Gio : les acquis récents sont regroupés.
LEARNING_DATABASE_SECONDS = 15 * 60
# Délai avant de retirer un fichier sans référence : un autre PC peut être en train de l'écrire.
ORPHAN_SECONDS = 3600
PARTIAL_PREFIXES = (".atlas-", ".snapshot-", ".test-")
WORK_PREFIX = "sauvegarde-en-cours-"


def destination(data, required=False):
    if not isinstance(data, dict):
        raise ValueError("Destination invalide.")
    directory = str(data.get("directory", "")).strip()
    kind = str(data.get("location_kind", "local"))
    budget = float(data.get("budget_gib", 100))
    if kind not in ("local", "nas") or not math.isfinite(budget) or not 1 <= budget <= 100000:
        raise ValueError("Support ou quota invalide.")
    if required and (not directory or not Path(directory).is_absolute()):
        raise ValueError("Chemin absolu du disque ou du partage monté obligatoire.")
    return {"directory": directory, "location_kind": kind, "budget_gib": budget}


def destinations(cfg):
    return [destination(cfg), *cfg.get("extra_destinations", [])]


def _path_key(path):
    return os.path.normcase(os.path.abspath(os.path.normpath(path)))


def validate(data):
    enabled = data.get("enabled") is True
    interval = int(data.get("interval_minutes", 30))
    sources = int(data.get("max_sources", 10000))
    if not 5 <= interval <= 1440 or not 250 <= sources <= 1000000:
        raise ValueError("Intervalle 5–1440 min, quota 1–100 000 Gio, 250–1 000 000 sources.")
    history = int(data.get("history_count", 3))
    if not 0 <= history <= 30:
        raise ValueError("Conserve de 0 à 30 versions de sauvegarde.")
    first = destination(data, enabled)
    extras = data.get("extra_destinations", [])
    if not isinstance(extras, list) or len(extras) >= MAX_DESTINATIONS:
        raise ValueError(f"Au plus {MAX_DESTINATIONS} destinations.")
    extras = [destination(d, True) for d in extras]
    paths = [_path_key(x["directory"]) for x in [first, *extras] if x["directory"]]
    if len(set(paths)) != len(paths):
        raise ValueError("Chaque destination doit être différente.")
    intelligence = data.get("backup_intelligence") is True
    if intelligence and data.get("backup_database") is not True:
        raise ValueError("La sauvegarde portable nécessite aussi la base complète.")
    return {**first, "enabled": enabled, "interval_minutes": interval, "backup_database": data.get("backup_database") is True,
            "max_sources": sources, "extra_destinations": extras, "history_count": history,
            "backup_intelligence": intelligence, "on_learning": data.get("on_learning",True) is True}

def _is_key(name):
    return len(name) == 64 and all(c in "0123456789abcdef" for c in name)


def digest(raw):return hashlib.sha256(raw).hexdigest()
def atomic_file(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".atlas-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def safe_snapshot(db,dest,pages=128):
    """``pages`` à -1 : copie d'un seul trait. Une copie par morceaux recommence à chaque écriture, et ne finirait jamais sur une base écrite sans arrêt."""
    src=sqlite3.connect(str(db),timeout=30);dst=sqlite3.connect(str(dest))
    try:
        src.backup(dst,pages=pages,sleep=.05)
        if dst.execute("PRAGMA quick_check").fetchone()[0]!="ok":raise RuntimeError("Snapshot SQLite invalide.")
    finally:dst.close();src.close()

class Vault:
    """Archive indépendante par destination, avec mesures de copie réelles et reprise par objet."""
    QUERY = "SELECT n.id,n.title,n.text,n.kind,n.updated,l.url AS source FROM notes n LEFT JOIN learned l ON l.note=n.id ORDER BY n.id"

    def __init__(self, path, memory, busy=lambda: False):
        self.path = Path(path) / "vault.json"
        self.memory, self.lock = memory, threading.RLock()
        self.busy = busy
        self.stop, self.cancel = threading.Event(), threading.Event()
        self.cfg, self.result, self.jobs = dict(DEFAULT), {}, []
        self.running, self.last, self.worker = False, 0, None
        self.last_full = 0
        self.full_done, self.failures, self.say = 0, 0, lambda kind, text: None
        self.index, self.safe_folders = None, set()
        self.last_learning_probe = 0
        try:
            self.cfg.update(validate(json.loads(self.path.read_text(encoding="utf-8"))))
        except (OSError, ValueError, TypeError):
            pass
        self.memory.max_sources=max(self.cfg["max_sources"],LOCAL_SOURCES) if self.cfg["enabled"] else LOCAL_SOURCES
        self._clean_local()
        self.thread = threading.Thread(target=self.schedule, daemon=True)
        self.thread.start()

    def _clean_local(self):
        """Copies de travail laissées sur ce PC par un Atlas fermé pendant une sauvegarde."""
        from .mesdonnees import is_link, long_path
        try:
            folders = [p for p in self.memory.db.parent.iterdir() if p.is_dir() and not is_link(p)]
        except OSError:
            return
        for p in folders:
            try:
                # Avant la 0.66.1, le dossier portait un nom temporaire quelconque : son contenu l'identifie.
                old = re.fullmatch(r"tmp[a-z0-9_]{8}", p.name) and {x.name for x in p.iterdir()} in ({"atlas.sqlite3"}, {"atlas.sqlite3", "portable"})
                if (old or p.name.startswith(WORK_PREFIX)) and time.time() - p.stat().st_mtime > ORPHAN_SECONDS:
                    shutil.rmtree(long_path(p), ignore_errors=True)
            except OSError:
                pass

    def _learning_delay(self):
        if not self.cfg["backup_database"]:
            return RETRY_SECONDS
        return min(self.cfg["interval_minutes"] * 60, LEARNING_DATABASE_SECONDS)

    def configure(self, data):
        with self.lock:
            if self.running:
                raise ValueError("Synchronisation en cours.")
            retained = {k:self.cfg[k] for k in ("extra_destinations","history_count","backup_intelligence","on_learning")}
            if data.get("backup_database") is False and "backup_intelligence" not in data:
                retained["backup_intelligence"] = False
            cfg = validate({**retained, **data})
            if cfg["enabled"]:
                roots = []
                for item in destinations(cfg):
                    root = Path(item["directory"])
                    if not root.is_dir():
                        raise ValueError(f"Dossier inaccessible : {root}. Monte d'abord le partage NAS.")
                    real = root.resolve()
                    if cfg["backup_intelligence"]:
                        from .mesdonnees import Places
                        places = Places(data=self.memory.db.parent)
                        if any(real == base.resolve() or real.is_relative_to(base.resolve()) for base in (places.data, places.documents)):
                            raise ValueError("Choisis un dossier de sauvegarde portable distinct des données et documents d'Atlas.")
                    if any(real == r or real.is_relative_to(r) or r.is_relative_to(real) for r in roots):
                        raise ValueError("Choisis des dossiers distincts, non imbriqués.")
                    roots.append(real)
                    dest = root / "AtlasVault"
                    dest.mkdir(exist_ok=True)
                    probe = dest / (".test-" + os.urandom(8).hex())
                    atomic_file(probe, b"atlas")
                    probe.unlink()
            secure_write(self.path, json.dumps(cfg, ensure_ascii=False, indent=2).encode())
            self.cfg = cfg
            self.memory.max_sources = max(cfg["max_sources"], LOCAL_SOURCES) if cfg["enabled"] else LOCAL_SOURCES
            self.last, self.result, self.jobs, self.last_full, self.full_done = 0, {}, [], 0, 0
        return self.status()

    def status(self):
        with self.lock:
            return {"config": {**self.cfg, "extra_destinations": [dict(x) for x in self.cfg["extra_destinations"]]},
                    "running": self.running, "last": self.last, "result": dict(self.result),
                    "destinations": [dict(x) for x in self.jobs],
                    "local_db_bytes": self.memory.db.stat().st_size if self.memory.db.exists() else 0}

    def trigger(self, retry=None):
        with self.lock:
            if self.running:
                raise ValueError("Synchronisation en cours.")
            if not self.cfg["enabled"]:
                raise ValueError("Active et configure le stockage.")
            self.cancel.clear()
            self.running = True
            items = destinations(self.cfg)
            fresh = [{**x, "state": "attente", "phase": "En attente", "done_bytes": 0, "total_bytes": None,
                      "speed_bps": None, "eta_seconds": None, "progress": None, "notes": 0} for x in items]
            # Le message du dernier échec reste affiché pendant l'essai suivant.
            for old, new in zip(self.jobs, fresh):
                if old["directory"] == new["directory"]:
                    failed = old.get("state") == "échec"
                    new["last_error"] = old.get("error") if failed else old.get("last_error")
                    new["last_error_at"] = self.last if failed else old.get("last_error_at")
            if retry is None or len(self.jobs) != len(items):
                self.jobs = fresh
                indexes = list(range(len(items)))
                self.last_full = time.time()
            else:
                indexes = list(retry)
                for idx in indexes:
                    self.jobs[idx] = fresh[idx]
            self.worker = threading.Thread(target=self.run, args=(dict(self.cfg), indexes), daemon=True)
            self.worker.start()
        return self.status()

    def interrupt(self):
        self.cancel.set()
        return self.status()

    def schedule(self):
        while not self.stop.wait(5):
            with self.lock:
                now = time.time()
                ready = self.cfg["enabled"] and not self.running
                due = ready and now - max(self.last_full, self.full_done) >= self.cfg["interval_minutes"] * 60 and now - self.last >= 5
                retry = [i for i, job in enumerate(self.jobs) if job.get("state") == "échec"] if ready and now - self.last >= min(RETRY_SECONDS * 2 ** max(0, self.failures - 1), RETRY_MAX_SECONDS) else []
            if ready and not due and self.cfg["on_learning"] and not self.busy() and now - self.last_learning_probe >= RETRY_SECONDS and now - max(self.last_full, self.last) >= self._learning_delay():
                self.last_learning_probe = now
                try:
                    with self.memory.connect() as c:
                        due = c.execute("SELECT 1 FROM notes WHERE updated>? AND kind IN ('ma fiche','ma fiche à vérifier','savoir-faire','web automatique','leçon en ligne','erreur corrigée','experience projet') LIMIT 1", (self.last_full,)).fetchone() is not None
                except sqlite3.Error:
                    pass
            if due or retry:
                try:
                    self.trigger(None if due else retry)
                except (ValueError, RuntimeError):
                    pass

    def _check(self):
        if self.stop.is_set() or self.cancel.is_set():
            raise InterruptedError("Synchronisation arrêtée. Les archives déjà validées sont conservées.")

    def _update(self, idx, **changes):
        with self.lock:
            self.jobs[idx].update(changes)

    def _pace(self):
        # Débit d'arrière-plan réduit pendant une réponse, sans bloquer le chat.
        if self.busy():
            if self.cancel.wait(CHAT_PAUSE):
                self._check()

    def _hash(self, file):
        h = hashlib.sha256()
        with file.open("rb") as stream:
            while chunk := stream.read(CHUNK):
                self._check()
                h.update(chunk)
                self._pace()
        return h.hexdigest()

    def _safe_path(self, path):
        from .mesdonnees import is_link
        for parent in (path, *path.parents):
            if parent in self.safe_folders:     # déjà contrôlé pendant ce passage
                break
            if is_link(parent):
                raise OSError("Lien dans le chemin de sauvegarde : " + str(parent))
            if parent != path and parent.is_dir():
                self.safe_folders.add(parent)
            if parent.name == "AtlasVault":
                break

    def _matches(self, path, size, key):
        self._safe_path(path)
        return path.is_file() and path.stat().st_size == size and self._hash(path) == key

    def _copy(self, idx, path, source, size, key, advanced, allowance):
        """Écrit dans un fichier temporaire, vérifie le contenu, puis remplace atomiquement."""
        self._check()
        self._safe_path(path)
        allowance(path, size)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".atlas-", dir=path.parent)
        tmp = Path(tmp)
        try:
            with os.fdopen(fd, "wb") as out:
                chunks = (source[i:i + CHUNK] for i in range(0, len(source), CHUNK)) if isinstance(source, bytes) else None
                with ExitStack() as stack:
                    if chunks is None:
                        stream = stack.enter_context(source.open("rb"))
                        chunks = iter(lambda: stream.read(CHUNK), b"")
                    for chunk in chunks:
                        self._check()
                        out.write(chunk)
                        advanced(len(chunk))
                        self._pace()
                out.flush()
                os.fsync(out.fileno())
            self._update(idx, phase="Vérification : " + path.name)
            if tmp.stat().st_size != size or self._hash(tmp) != key:
                raise OSError("Copie altérée ou fichier source modifié : " + path.name)
            self._check()
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)

    def _one(self, idx, cfg, conn, snapshot, updated, snapshot_key=None, pack=None):
        result = {"new_objects": 0, "notes": 0, "adapters": 0, "ok": False}
        root = Path(cfg["directory"])
        self._update(idx, state="analyse", phase="Analyse des fichiers")
        self._check()
        if not root.is_dir():
            raise OSError("Disque/NAS hors ligne ; base locale conservée.")
        dest = root / "AtlasVault"
        from .mesdonnees import is_link
        if is_link(dest):
            raise OSError("AtlasVault ne doit pas être un lien ni une jonction.")
        dest.mkdir(exist_ok=True)
        data = dest / "objects"
        if is_link(data):
            raise OSError("Le dossier des objets ne doit pas être un lien.")
        data.mkdir(exist_ok=True)
        # Avant la copie : un quota déjà atteint par d'anciennes copies doit pouvoir se libérer.
        self._update(idx, phase="Retrait des copies inutilisées")
        listing = scan(dest)
        freed = self._prune_recovery(dest, listing)
        self._update(idx, phase="Analyse des fichiers")
        self._check()
        used = sum(size for size, _ in listing.values())
        known = self.index.destination(cfg["directory"])
        limit = int(cfg["budget_gib"] * 1024 ** 3)
        free, free_at = 0, 0
        def matches(path, size, key):
            self._check()
            rel = path.relative_to(dest).as_posix()
            found = listing.get(rel)
            if not found or found[0] != size:
                return False
            entry = known.get(rel)
            if entry and entry[:3] == [size, found[1], key] and fresh(entry):
                return True
            if not self._matches(path, size, key):
                return False
            known[rel] = [size, found[1], key, time.time()]
            return True
        def allowance(path, n):
            nonlocal free, free_at
            old = path.stat().st_size if path.is_file() else 0
            # La place libre est relue toutes les deux secondes, pas à chaque petit fichier.
            if n > CHUNK or time.monotonic() - free_at > 2:
                free, free_at = shutil.disk_usage(root).free, time.monotonic()
            if used + max(0, n - old) > limit or free < n + 64 * 1024 ** 2:
                raise OSError("Quota ou espace disponible insuffisant ; bibliothèque locale intacte.")
            free -= n
        catalog, missing = [], {}
        for row in conn.execute(self.QUERY):
            self._check()
            obj = dict(row)
            raw = json.dumps(obj, ensure_ascii=False, sort_keys=True).encode()
            key = digest(raw)
            path = data / key[:2] / (key + ".json")
            if not matches(path, len(raw), key):
                missing[key] = len(raw)
            catalog.append({"id": obj["id"], "sha256": key, "title": obj["title"], "kind": obj["kind"]})
            if len(catalog) % 50 == 0:
                self._update(idx, notes=len(catalog))
        snapshot_key = snapshot_key or (self._hash(snapshot) if snapshot else None)
        recovery = pack["key"] if pack else None
        catalog_raw = json.dumps({"format": 1, "updated": updated, "notes": catalog, "snapshot": snapshot_key, "recovery": recovery}, ensure_ascii=False).encode()
        # Les adaptateurs ne sont publiés qu'une fois tous leurs éléments valides.
        plans = []
        adapter_root = self.memory.db.parent / "distributed_versions"
        if adapter_root.is_dir():
            for v in adapter_root.iterdir():
                self._check()
                if not v.is_dir() or len(v.name) != 32 or any(c not in "0123456789abcdef" for c in v.name):
                    continue
                try:
                    manifest = (v / "manifest.json").read_bytes()
                    man = json.loads(manifest)
                    if not man["validation"]["accepted"]:
                        continue
                except (OSError, ValueError, KeyError):
                    continue
                target = dest / "adapters" / v.name
                copies = []
                for i, row in enumerate(man["shards"]):
                    name = f"stage-{i}.safetensors"
                    if row["file"] != name:
                        raise ValueError("Nom d'adaptateur inattendu.")
                    src = v / name
                    size, key = src.stat().st_size, row["sha256"]
                    if not matches(target / name, size, key):
                        copies.append((target / name, src, size, key))
                if copies or not matches(target / "manifest.json", len(manifest), digest(manifest)):
                    copies.append((target / "manifest.json", manifest, len(manifest), digest(manifest)))
                    plans.append(copies)
        if pack:
            copies = []
            for key, (src, size) in pack["objects"].items():
                self._check()
                target = dest / "recovery_objects" / key[:2] / key
                if not matches(target, size, key):
                    copies.append((target, src, size, key))
            manifest = dest / "recoveries" / (recovery + ".json")
            if not matches(manifest, len(pack["manifest"]), recovery):
                copies.append((manifest, pack["manifest"], len(pack["manifest"]), recovery))
            plans.append(copies)
        snapshot_size = snapshot.stat().st_size if snapshot else 0
        latest = dest / "latest.sqlite3"
        db_needed = bool(snapshot and not matches(latest, snapshot_size, snapshot_key))
        # Une génération historique est identifiée par les contenus, pas par l'heure
        # du passage. Les objets des fiches restent adressés par leur empreinte.
        history_count = cfg.get("history_count", 0)
        history, history_copies = None, []
        if history_count:
            identity = _history_key(catalog, snapshot_key, recovery)
            history = dest / "history" / identity
            historical = history / "catalog.json"
            historical_raw = json.dumps({"format":1,"updated":updated,"notes":catalog,"snapshot":snapshot_key,"recovery":recovery}, ensure_ascii=False).encode()
            try:
                if is_link(history) or is_link(history.parent) or is_link(historical):
                    raise OSError("Lien dans l'historique.")
                old_raw = historical.read_bytes()
                old = json.loads(old_raw)
                if old["notes"] == catalog and old.get("snapshot") == snapshot_key and old.get("recovery") == recovery:
                    historical_raw = old_raw
            except (OSError, ValueError, KeyError, TypeError):
                pass
            if snapshot and not matches(history / "latest.sqlite3", snapshot_size, snapshot_key):
                history_copies.append((history / "latest.sqlite3", snapshot, snapshot_size, snapshot_key))
            if not matches(historical, len(historical_raw), digest(historical_raw)):
                history_copies.append((historical, historical_raw, len(historical_raw), digest(historical_raw)))
        total = sum(missing.values()) + len(catalog_raw) + (snapshot_size if db_needed else 0) + sum(x[2] for p in plans for x in p) + sum(x[2] for x in history_copies)
        started, done = time.monotonic(), 0
        self._update(idx, state="copie", phase="Copie", total_bytes=total, progress=0, notes=len(catalog))
        def advanced(n):
            nonlocal done
            done += n
            elapsed = time.monotonic() - started
            speed = done / elapsed if elapsed >= .25 and done else None
            self._update(idx, done_bytes=done, speed_bps=speed, eta_seconds=max(0,total-done)/speed if speed else None,
                         progress=min(99, 100 * done / max(total, 1)))
        def copy(path, source, size, key):
            nonlocal used
            old = path.stat().st_size if path.is_file() else 0
            self._update(idx, phase="Copie : " + path.name)
            self._copy(idx, path, source, size, key, advanced, allowance)
            used += size-old
            rel, stamp = path.relative_to(dest).as_posix(), path.stat().st_mtime_ns
            listing[rel] = (size, stamp)
            known[rel] = [size, stamp, key, time.time()]
        for row in conn.execute(self.QUERY):
            self._check()
            raw = json.dumps(dict(row), ensure_ascii=False, sort_keys=True).encode()
            key = digest(raw)
            if key in missing:
                copy(data / key[:2] / (key + ".json"), raw, len(raw), key)
                missing.pop(key)
                result["new_objects"] += 1
        for i, plan in enumerate(plans):
            for args in plan:
                copy(*args)
            if not pack or i != len(plans)-1:
                result["adapters"] += 1
        if pack:
            result["recovery_files"] = pack["files"]
        for args in history_copies:
            copy(*args)
        if snapshot:
            if db_needed:
                copy(latest, snapshot, snapshot_size, snapshot_key)
            result["snapshot"] = "latest.sqlite3"
        # Le catalogue ne désigne jamais un objet partiellement écrit.
        copy(dest / "catalog.json", catalog_raw, len(catalog_raw), digest(catalog_raw))
        if history:
            try:
                versions = self._prune_history(dest / "history", history, history_count)
                result["history"] = len(versions)
                result["history_versions"] = versions
            except OSError as exc:
                result["history_warning"] = "Historique non réduit : " + str(exc)[:180]
        result["freed_bytes"] = freed + self._prune_recovery(dest, listing)
        for rel in [r for r in listing if r.startswith("history/")]:
            if not (dest / rel).is_file():
                del listing[rel]
        used = sum(size for size, _ in listing.values())
        for rel in [r for r in known if r not in listing]:
            del known[rel]
        result["verified_at"] = time.time()
        result["snapshot_at"] = updated
        result.update(ok=True, notes=len(catalog), used_gib=round(used / 1024**3, 4), free_gib=round(shutil.disk_usage(root).free / 1024**3, 2))
        return result

    def _prune_recovery(self, dest, listing=None):
        """Retire les copies portables qu'aucune version conservée ne désigne, et les copies interrompues.

        Chaque passage écrit une nouvelle base entière dans ``recovery_objects`` : sans ce retrait,
        la destination grossit jusqu'au quota. Au moindre catalogue illisible, rien n'est retiré.
        Les fiches (``objects``) et les adaptateurs restent toujours conservés."""
        from .mesdonnees import is_link
        listing = scan(dest) if listing is None else listing
        limit, freed = time.time() - ORPHAN_SECONDS, 0

        def remove(rel):
            nonlocal freed
            p = dest / rel
            try:
                info = p.stat()
                if info.st_mtime < limit:
                    p.unlink()
                    freed += info.st_size
                    del listing[rel]
            except OSError:
                pass

        for rel in list(listing):
            if rel.rpartition("/")[2].startswith(PARTIAL_PREFIXES):
                self._check()
                remove(rel)
        manifests, objects = dest / "recoveries", dest / "recovery_objects"
        if is_link(manifests) or is_link(objects) or not manifests.is_dir() or not objects.is_dir():
            return freed
        try:
            catalogs = [dest / "catalog.json"]
            if (dest / "history").is_dir():
                # Un dossier sans catalogue est une version inachevée : elle ne se restaure pas.
                catalogs += [p / "catalog.json" for p in (dest / "history").iterdir() if (p / "catalog.json").exists()]
            kept, files = set(), set()
            for path in catalogs:
                self._check()
                if is_link(path):
                    return freed
                key = json.loads(path.read_bytes()).get("recovery")
                if key and key not in kept:
                    raw = (manifests / (key + ".json")).read_bytes()
                    if digest(raw) != key:
                        return freed
                    files.update(json.loads(raw)["files"].values())
                    kept.add(key)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return freed
        for rel in list(listing):
            top, *folder, name = rel.split("/") if "/" in rel else ("", rel)
            stem = name.removesuffix(".json")
            old = (top == "recoveries" and not folder and stem != name and _is_key(stem) and stem not in kept
                   or top == "recovery_objects" and folder == [name[:2]] and _is_key(name) and name not in files)
            if old:
                self._check()
                remove(rel)
        return freed

    def _prune_history(self, directory, current, keep):
        # Les dossiers incomplets et étrangers ne sont jamais détruits. Les fiches
        # adressées par contenu sont conservées ; une ancienne fiche est restaurable.
        versions = []
        from .mesdonnees import is_link
        for p in directory.iterdir():
            if is_link(p) or not p.is_dir() or len(p.name) != 64 or any(c not in "0123456789abcdef" for c in p.name):
                continue
            cat = p / "catalog.json"
            if is_link(cat) or not cat.is_file():
                continue
            try:
                old = json.loads(cat.read_bytes())
                identity = _history_key(old["notes"],old.get("snapshot"),old.get("recovery"))
                if identity != p.name:
                    continue
            except (OSError, ValueError, KeyError, TypeError):
                continue
            versions.append((p == current, cat.stat().st_mtime, p, {"path":str(p),"date":old.get("updated"),"database":bool(old.get("snapshot")),"portable":bool(old.get("recovery"))}))
        versions.sort(reverse=True)
        for _, _, p, _ in versions[keep:]:
            try:
                # Ne retirer que nos deux fichiers connus, aucun document étranger.
                for name in ("catalog.json", "latest.sqlite3"):
                    f = p / name
                    if f.is_file() and not is_link(f):
                        f.unlink()
                p.rmdir()
            except OSError:
                pass
        return [info for _, _, p, info in versions if (p / "catalog.json").is_file()]

    def run(self, cfg, indexes=None):
        items = destinations(cfg)
        indexes = list(range(len(items))) if indexes is None else indexes
        self.index, self.safe_folders = Index(self.memory.db.parent), set()
        try:
            # Snapshot local commun et immuable : chaque copie a sa propre connexion
            # SQLite et son thread, aucune transaction longue sur la base de travail.
            with tempfile.TemporaryDirectory(prefix=WORK_PREFIX, dir=self.memory.db.parent) as tmp:
                source = Path(tmp) / "atlas.sqlite3"
                for idx in indexes:
                    self._update(idx, state="analyse", phase="Préparation de la sauvegarde SQLite")
                safe_snapshot(self.memory.db, source)
                updated = time.time()
                snapshot = source if cfg["backup_database"] else None
                snapshot_key = self._hash(snapshot) if snapshot else None
                pack = None
                if cfg["backup_intelligence"]:
                    from . import vault_pack
                    def prepared(n):
                        for idx in indexes:
                            self._update(idx, phase=f"Préparation sur ce PC : {n} fichiers")
                    for idx in indexes:
                        self._update(idx,phase="Préparation des poids neuronaux et données personnelles")
                    pack = vault_pack.stage(self.memory.db.parent, snapshot, Path(tmp)/"portable", snapshot_key, self._check, self._pace, self.index.sources, prepared)
                def work(idx):
                    try:
                        with closing(sqlite3.connect(source)) as conn:
                            conn.row_factory = sqlite3.Row
                            result = self._one(idx, {**items[idx], "history_count": cfg["history_count"]}, conn, snapshot, updated, snapshot_key, pack)
                        self._update(idx, state="terminé", phase="Sauvegarde vérifiée", progress=100, eta_seconds=0, last_error=None, last_error_at=None, **result)
                    except Exception as exc:
                        self._update(idx, state="arrêté" if isinstance(exc, InterruptedError) else "échec", phase=str(exc)[:500], eta_seconds=None, ok=False, error=str(exc)[:500])
                threads = [threading.Thread(target=work, args=(idx,), daemon=True, name=f"atlas-vault-{idx}") for idx in indexes]
                for thread in threads:
                    thread.start()
                for thread in threads:
                    thread.join()
        except Exception as exc:
            with self.lock:
                for idx in indexes:
                    job = self.jobs[idx]
                    if job["state"] not in ("terminé", "échec", "arrêté"):
                        job.update(state="arrêté" if isinstance(exc, InterruptedError) else "échec", phase=str(exc)[:500], error=str(exc)[:500], ok=False)
        finally:
            self.index.save({x["directory"] for x in items})
            self.index = None
            with self.lock:
                self.running, self.last = False, time.time()
                if len(indexes) == len(items):
                    self.full_done = self.last
                jobs = self.jobs
                failed = [j for j in jobs if j.get("state") == "échec"]
                self.failures = self.failures + 1 if failed else 0
                if len(jobs) == 1:          # résultat historique
                    self.result = {k: v for k, v in jobs[0].items() if k in ("ok","notes","new_objects","adapters","error","snapshot","used_gib","free_gib","history","verified_at","recovery_files","history_warning","freed_bytes","snapshot_at","history_versions")}
                else:
                    self.result = {"ok": bool(jobs) and all(j.get("ok", False) for j in jobs),
                                   "succeeded": sum(bool(j.get("ok")) for j in jobs), "total": len(jobs),
                                   "notes": max((j.get("notes", 0) for j in jobs), default=0),
                                   "new_objects": sum(j.get("new_objects", 0) for j in jobs)}
                    if not self.result["ok"]:
                        self.result["error"] = "Certaines destinations n'ont pas abouti. Voir le détail de chaque sauvegarde."
            for j in failed:
                self.say("erreur", "Sauvegarde non aboutie vers " + j["directory"] + " : " + str(j.get("error")))
            if jobs and all(j.get("state") == "terminé" for j in jobs):
                self.say("atlas", "Sauvegarde vérifiée sur " + str(len(jobs)) + " destination(s).")

    def close(self):
        self.stop.set()
        self.thread.join(timeout=2)
        if self.worker:
            self.worker.join(timeout=2)


def _history_key(notes, snapshot, recovery=None):
    # Anciennes archives sans pack portable gardent exactement leur identifiant.
    return digest(json.dumps([notes,snapshot,recovery] if recovery else [notes,snapshot], ensure_ascii=False, sort_keys=True).encode())


def _archive(source):
    source = Path(source)
    from .mesdonnees import is_link
    if is_link(source) or is_link(source / "catalog.json"):
        raise ValueError("Archive redirigée refusée.")
    catalog = json.loads((source / "catalog.json").read_bytes())
    if catalog.get("format") != 1 or not isinstance(catalog.get("notes"), list):
        raise ValueError("Catalogue invalide.")
    if source.parent.name == "history":
        identity = _history_key(catalog["notes"], catalog.get("snapshot"),catalog.get("recovery"))
        if identity != source.name or is_link(source.parent):
            raise ValueError("Version historique altérée.")
        return catalog, source.parent.parent
    return catalog, source


def _publish_new(tmp, dest):
    # Un autre processus peut créer le fichier entre le premier contrôle et la fin.
    # Le mode exclusif protège aussi ce fichier : aucun remplacement de base active.
    with tmp.open("rb") as src:
        with dest.open("xb") as out:
            try:
                shutil.copyfileobj(src, out, length=CHUNK)
                out.flush()
                os.fsync(out.fileno())
            except BaseException:
                out.close()
                dest.unlink(missing_ok=True)
                raise


def restore_documents(source, dest):
    """Reconstruit dans une nouvelle base, à partir de la version courante ou d'un historique."""
    from .memory import Memory, chunks
    from .mesdonnees import is_link
    source, dest = Path(source), Path(dest)
    if dest.exists() or is_link(dest):
        raise ValueError("Choisis un nouveau fichier SQLite, jamais une base active.")
    catalog, root = _archive(source)
    count = 0
    with tempfile.TemporaryDirectory(dir=dest.parent) as folder:
        tmp = Path(folder) / "restored.sqlite3"
        memory = Memory(tmp)
        with memory.connect() as c:
            for entry in catalog["notes"]:
                key = entry["sha256"]
                if len(key) != 64 or any(ch not in "0123456789abcdef" for ch in key):
                    raise ValueError("Empreinte invalide.")
                path = root / "objects" / key[:2] / (key + ".json")
                if any(is_link(p) for p in (path, path.parent, path.parent.parent)):
                    raise ValueError("Objet documentaire redirigé.")
                raw = path.read_bytes()
                if digest(raw) != key:
                    raise ValueError("Objet documentaire altéré.")
                doc = json.loads(raw)
                nid = c.execute("INSERT INTO notes(title,text,kind,updated) VALUES(?,?,?,?)", (doc["title"],doc["text"],doc["kind"],doc["updated"])).lastrowid
                c.executemany("INSERT INTO pieces(note,text) VALUES(?,?)", [(nid,p) for p in chunks(doc["text"])])
                if doc.get("source"):
                    c.execute("INSERT INTO learned(url,note,digest,retrieved) VALUES(?,?,?,?)",(doc["source"],nid,key,doc["updated"]))
                count += 1
        # SQLite peut avoir un journal WAL : backup() en fait une copie autonome.
        complete = Path(folder) / "complete.sqlite3"
        safe_snapshot(tmp, complete)
        _publish_new(complete, dest)
    return count


def restore_snapshot(source, dest):
    """Récupère une base complète attestée par le catalogue, sans écraser un Atlas existant."""
    from .mesdonnees import is_link
    source, dest = Path(source), Path(dest)
    if dest.exists() or is_link(dest):
        raise ValueError("Choisis un nouveau fichier SQLite, jamais une base active.")
    catalog, _ = _archive(source)
    key = catalog.get("snapshot")
    if not isinstance(key, str) or len(key) != 64:
        raise ValueError("Cette version ne contient pas de base complète attestée.")
    file = source / "latest.sqlite3"
    if is_link(file):
        raise ValueError("Base redirigée refusée.")
    with tempfile.TemporaryDirectory(dir=dest.parent) as folder:
        tmp = Path(folder) / "verified.sqlite3"
        h = hashlib.sha256()
        with file.open("rb") as src, tmp.open("wb") as out:
            while chunk := src.read(CHUNK):
                h.update(chunk)
                out.write(chunk)
        if h.hexdigest() != key:
            raise ValueError("La base complète est altérée.")
        with closing(sqlite3.connect(tmp)) as c:
            if c.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ValueError("La base complète n'est pas valide.")
        _publish_new(tmp, dest)


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description="Restaurer une archive courante ou historique vers une nouvelle base locale.")
    parser.add_argument("--source",type=Path,required=True,help="Dossier AtlasVault ou AtlasVault/history/<empreinte>")
    parser.add_argument("--destination",type=Path,required=True,help="Nouveau fichier SQLite")
    parser.add_argument("--export-portable",action="store_true",help="Reconstituer un export pour Reprendre mes données")
    parser.add_argument("--dossier-donnees",type=Path,help="Dossier de données du PC de destination (export portable)")
    parser.add_argument("--base-complete",action="store_true",help="Reprendre la base SQLite complète attestée, si présente")
    args=parser.parse_args()
    if args.export_portable:
        if not args.dossier_donnees:
            parser.error("--dossier-donnees est obligatoire pour l'export portable.")
        from .vault_pack import materialize
        print(materialize(args.source,args.destination,args.dossier_donnees))
    elif args.base_complete:
        restore_snapshot(args.source,args.destination)
        print("Base complète vérifiée.")
    else:
        print(restore_documents(args.source,args.destination),"documents restaurés.")
