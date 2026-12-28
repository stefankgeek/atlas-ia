"""Bibliothèque sur disque/NAS. SQLite actif reste local; snapshots SQLite cohérents."""
import hashlib
import json
import math
import os
import shutil
import sqlite3
import tempfile
import threading
import time
from contextlib import ExitStack, closing
from pathlib import Path
from .worker import secure_write
from .memory import LOCAL_SOURCES

# Les champs historiques restent lisibles par les anciens clients et fichiers de réglages.
DEFAULT={"enabled":False,"directory":"","location_kind":"local","interval_minutes":30,"budget_gib":100,"backup_database":False,"max_sources":10000,"extra_destinations":[]}
MAX_DESTINATIONS = 8
CHUNK = 1024 * 1024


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
    first = destination(data, enabled)
    extras = data.get("extra_destinations", [])
    if not isinstance(extras, list) or len(extras) >= MAX_DESTINATIONS:
        raise ValueError(f"Au plus {MAX_DESTINATIONS} destinations.")
    extras = [destination(d, True) for d in extras]
    paths = [_path_key(x["directory"]) for x in [first, *extras] if x["directory"]]
    if len(set(paths)) != len(paths):
        raise ValueError("Chaque destination doit être différente.")
    return {**first, "enabled": enabled, "interval_minutes": interval, "backup_database": data.get("backup_database") is True,
            "max_sources": sources, "extra_destinations": extras}

def digest(raw):return hashlib.sha256(raw).hexdigest()
def atomic_file(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".atlas-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def safe_snapshot(db,dest):
    src=sqlite3.connect(str(db),timeout=30);dst=sqlite3.connect(str(dest))
    try:
        src.backup(dst,pages=128,sleep=.05)
        if dst.execute("PRAGMA quick_check").fetchone()[0]!="ok":raise RuntimeError("Snapshot SQLite invalide.")
    finally:dst.close();src.close()

class Vault:
    """Archive indépendante par destination, avec mesures de copie réelles et reprise par objet."""
    QUERY = "SELECT n.id,n.title,n.text,n.kind,n.updated,l.url AS source FROM notes n LEFT JOIN learned l ON l.note=n.id ORDER BY n.id"

    def __init__(self, path, memory):
        self.path = Path(path) / "vault.json"
        self.memory, self.lock = memory, threading.RLock()
        self.stop, self.cancel = threading.Event(), threading.Event()
        self.cfg, self.result, self.jobs = dict(DEFAULT), {}, []
        self.running, self.last, self.worker = False, 0, None
        try:
            self.cfg.update(validate(json.loads(self.path.read_text(encoding="utf-8"))))
        except (OSError, ValueError, TypeError):
            pass
        self.memory.max_sources=self.cfg["max_sources"] if self.cfg["enabled"] else LOCAL_SOURCES
        self.thread = threading.Thread(target=self.schedule, daemon=True)
        self.thread.start()

    def configure(self, data):
        with self.lock:
            if self.running:
                raise ValueError("Synchronisation en cours.")
            cfg = validate({**data, "extra_destinations": data.get("extra_destinations", self.cfg.get("extra_destinations", []))})
            if cfg["enabled"]:
                roots = []
                for item in destinations(cfg):
                    root = Path(item["directory"])
                    if not root.is_dir():
                        raise ValueError(f"Dossier inaccessible : {root}. Monte d'abord le partage NAS.")
                    real = root.resolve()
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
            self.memory.max_sources = cfg["max_sources"] if cfg["enabled"] else LOCAL_SOURCES
            self.last, self.result, self.jobs = 0, {}, []
        return self.status()

    def status(self):
        with self.lock:
            return {"config": {**self.cfg, "extra_destinations": [dict(x) for x in self.cfg["extra_destinations"]]},
                    "running": self.running, "last": self.last, "result": dict(self.result),
                    "destinations": [dict(x) for x in self.jobs],
                    "local_db_bytes": self.memory.db.stat().st_size if self.memory.db.exists() else 0}

    def trigger(self):
        with self.lock:
            if self.running:
                raise ValueError("Synchronisation en cours.")
            if not self.cfg["enabled"]:
                raise ValueError("Active et configure le stockage.")
            self.cancel.clear()
            self.running = True
            self.jobs = [{**x, "state": "attente", "phase": "En attente", "done_bytes": 0, "total_bytes": None,
                          "speed_bps": None, "eta_seconds": None, "progress": None, "notes": 0} for x in destinations(self.cfg)]
            self.worker = threading.Thread(target=self.run, args=(dict(self.cfg),), daemon=True)
            self.worker.start()
        return self.status()

    def interrupt(self):
        self.cancel.set()
        return self.status()

    def schedule(self):
        while not self.stop.wait(5):
            with self.lock:
                due = self.cfg["enabled"] and not self.running and time.time() - self.last >= self.cfg["interval_minutes"] * 60
            if due:
                try:
                    self.trigger()
                except Exception:
                    pass

    def _check(self):
        if self.stop.is_set() or self.cancel.is_set():
            raise InterruptedError("Synchronisation arrêtée. Les archives déjà validées sont conservées.")

    def _update(self, idx, **changes):
        with self.lock:
            self.jobs[idx].update(changes)

    def _hash(self, file):
        h = hashlib.sha256()
        with file.open("rb") as stream:
            while chunk := stream.read(CHUNK):
                self._check()
                h.update(chunk)
        return h.hexdigest()

    def _matches(self, path, size, key):
        return path.is_file() and not path.is_symlink() and path.stat().st_size == size and self._hash(path) == key

    def _copy(self, idx, path, source, size, key, advanced, allowance):
        """Écrit dans un fichier temporaire, vérifie le contenu, puis remplace atomiquement."""
        self._check()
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
                out.flush()
                os.fsync(out.fileno())
            self._update(idx, phase="Vérification : " + path.name)
            if tmp.stat().st_size != size or self._hash(tmp) != key:
                raise OSError("Copie altérée ou fichier source modifié : " + path.name)
            self._check()
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)

    def _one(self, idx, cfg, conn, snapshot, updated):
        result = {"new_objects": 0, "notes": 0, "adapters": 0, "ok": False}
        root = Path(cfg["directory"])
        self._update(idx, state="analyse", phase="Analyse des fichiers")
        self._check()
        if not root.is_dir():
            raise OSError("Disque/NAS hors ligne ; base locale conservée.")
        dest = root / "AtlasVault"
        dest.mkdir(exist_ok=True)
        data = dest / "objects"
        data.mkdir(exist_ok=True)
        used = 0
        for p in dest.rglob("*"):
            self._check()
            if p.is_file() and not p.is_symlink():
                used += p.stat().st_size
        limit = int(cfg["budget_gib"] * 1024 ** 3)
        def allowance(path, n):
            old = path.stat().st_size if path.is_file() else 0
            if used + max(0, n - old) > limit or shutil.disk_usage(root).free < n + 64 * 1024 ** 2:
                raise OSError("Quota ou espace disponible insuffisant ; bibliothèque locale intacte.")
        catalog, missing = [], {}
        for row in conn.execute(self.QUERY):
            self._check()
            obj = dict(row)
            raw = json.dumps(obj, ensure_ascii=False, sort_keys=True).encode()
            key = digest(raw)
            path = data / key[:2] / (key + ".json")
            if not self._matches(path, len(raw), key):
                missing[key] = len(raw)
            catalog.append({"id": obj["id"], "sha256": key, "title": obj["title"], "kind": obj["kind"]})
            if len(catalog) % 50 == 0:
                self._update(idx, notes=len(catalog))
        catalog_raw = json.dumps({"format": 1, "updated": updated, "notes": catalog}, ensure_ascii=False).encode()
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
                    if not self._matches(target / name, size, key):
                        copies.append((target / name, src, size, key))
                if copies or not self._matches(target / "manifest.json", len(manifest), digest(manifest)):
                    copies.append((target / "manifest.json", manifest, len(manifest), digest(manifest)))
                    plans.append(copies)
        snapshot_size = snapshot.stat().st_size if snapshot else 0
        total = sum(missing.values()) + len(catalog_raw) + snapshot_size + sum(x[2] for p in plans for x in p)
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
        for row in conn.execute(self.QUERY):
            self._check()
            raw = json.dumps(dict(row), ensure_ascii=False, sort_keys=True).encode()
            key = digest(raw)
            if key in missing:
                copy(data / key[:2] / (key + ".json"), raw, len(raw), key)
                missing.pop(key)
                result["new_objects"] += 1
        for plan in plans:
            for args in plan:
                copy(*args)
            result["adapters"] += 1
        if snapshot:
            copy(dest / "latest.sqlite3", snapshot, snapshot_size, self._hash(snapshot))
            result["snapshot"] = "latest.sqlite3"
        # Le catalogue ne désigne jamais un objet partiellement écrit.
        copy(dest / "catalog.json", catalog_raw, len(catalog_raw), digest(catalog_raw))
        result.update(ok=True, notes=len(catalog), used_gib=round(used / 1024**3, 4), free_gib=round(shutil.disk_usage(root).free / 1024**3, 2))
        return result

    def run(self, cfg):
        results = []
        try:
            with ExitStack() as stack:
                snapshot = None
                if cfg["backup_database"]:
                    self._update(0, state="analyse", phase="Préparation de la sauvegarde SQLite")
                    tmp = Path(stack.enter_context(tempfile.TemporaryDirectory(dir=self.memory.db.parent)))
                    snapshot = tmp / "atlas.sqlite3"
                    safe_snapshot(self.memory.db, snapshot)
                    conn = stack.enter_context(closing(sqlite3.connect(snapshot)))
                    conn.row_factory = sqlite3.Row
                else:
                    conn = stack.enter_context(self.memory.connect())
                conn.execute("BEGIN")
                # Fixe le même instant de lecture pour toutes les destinations.
                conn.execute("SELECT COUNT(*) FROM notes").fetchone()
                updated = time.time()
                for idx, item in enumerate(destinations(cfg)):
                    try:
                        self._check()
                        result = self._one(idx, item, conn, snapshot, updated)
                        self._update(idx, state="terminé", phase="Sauvegarde vérifiée", progress=100, eta_seconds=0, **result)
                    except Exception as exc:
                        result = {"ok": False, "error": str(exc)[:500]}
                        self._update(idx, state="arrêté" if isinstance(exc, InterruptedError) else "échec", phase=result["error"], eta_seconds=None, **result)
                    results.append(result)
        except Exception as exc:
            with self.lock:
                for job in self.jobs:
                    if job["state"] not in ("terminé", "échec", "arrêté"):
                        job.update(state="échec", phase=str(exc)[:500], error=str(exc)[:500], ok=False)
            results.append({"ok": False, "error": str(exc)[:500]})
        finally:
            with self.lock:
                self.running, self.last = False, time.time()
                # Compatibilité historique : les clients à une destination gardent le même résultat.
                if len(results) == 1:
                    self.result = results[0]
                else:
                    self.result = {"ok": bool(results) and all(r["ok"] for r in results),
                                   "succeeded": sum(bool(r["ok"]) for r in results), "total": len(self.jobs),
                                   "notes": max((r.get("notes", 0) for r in results), default=0),
                                   "new_objects": sum(r.get("new_objects", 0) for r in results)}
                    if not self.result["ok"]:
                        self.result["error"] = "Certaines destinations n'ont pas abouti. Voir le détail de chaque sauvegarde."

    def close(self):
        self.stop.set()
        self.thread.join(timeout=2)
        if self.worker:
            self.worker.join(timeout=2)


def restore_documents(source,dest):
    """Reconstruit une nouvelle bibliothèque locale, sans écraser un Atlas existant."""
    from .memory import Memory,chunks
    source=Path(source);dest=Path(dest)
    if dest.exists():raise ValueError("Choisis un nouveau fichier SQLite, jamais une base active.")
    catalog=json.loads((source/"catalog.json").read_text(encoding="utf-8"))
    memory=Memory(dest);count=0
    with memory.connect() as c:
        for entry in catalog["notes"]:
            key=entry["sha256"]
            if len(key)!=64 or any(ch not in "0123456789abcdef" for ch in key):raise ValueError("Empreinte invalide.")
            raw=(source/"objects"/key[:2]/(key+".json")).read_bytes()
            if digest(raw)!=key:raise ValueError("Objet documentaire altéré.")
            doc=json.loads(raw);nid=c.execute("INSERT INTO notes(title,text,kind,updated) VALUES(?,?,?,?)",(doc["title"],doc["text"],doc["kind"],doc["updated"])).lastrowid
            c.executemany("INSERT INTO pieces(note,text) VALUES(?,?)",[(nid,p) for p in chunks(doc["text"])])
            if doc.get("source"):c.execute("INSERT INTO learned(url,note,digest,retrieved) VALUES(?,?,?,?)",(doc["source"],nid,key,doc["updated"]))
            count+=1
    return count

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description="Restaurer la bibliothèque documentaire vers une nouvelle base locale.")
    parser.add_argument("--source",type=Path,required=True,help="Dossier AtlasVault")
    parser.add_argument("--destination",type=Path,required=True,help="Nouveau fichier SQLite")
    args=parser.parse_args()
    print(restore_documents(args.source,args.destination),"documents restaurés.")
