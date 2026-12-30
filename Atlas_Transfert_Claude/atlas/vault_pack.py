"""Instantanés portables des acquis. Aucun fichier d'un modèle téléchargé ni jeton de liaison.
Les objets sont adressés par leur contenu et le manifeste est publié en dernier.
Les copies SQLite et les fichiers stables sont préparés localement, jamais sur une base active NAS.
"""
import hashlib
import json
import os
import shutil
import sqlite3
import time
from contextlib import closing
from pathlib import Path, PurePosixPath, PureWindowsPath

from . import mesdonnees
from .vault import CHUNK, digest, safe_snapshot, _archive

CATEGORIES = ("discussions", "souvenirs", "projets", "documents", "apprentissage", "skills", "reglages")
# Seulement les ensembles de données connus ; ne jamais archiver des clés API, le
# coffre, les identifiants des autres PC, les caches, les fichiers temporaires ou .env.
GROUPS = set(mesdonnees.FOLDERS) - {"remote_jobs", "_backups"}
SETTINGS = {"voix", "direction.json", "brain.json", "apparence.json", "protection.json", "preferences.json",
            "interface.json", "fluidite.json", "reglages.json", "teacher.json", "exam.json", "sites.json",
            "veille.json", "explorer.json", "labo.json", "skills_state.json", "skills_select.json",
            "skills_evolution.json", "skills_import.json", "evolution.json"}
TRANSIENT = {"__pycache__", ".git", ".env", "guardian_status.json", "guardian.err", "atlas.verrou"}


def _allowed(rel):
    parts = rel.split("/")
    if len(parts) < 2:
        return False
    if parts[0] == "donnees":
        top = parts[1]
        if top not in GROUPS and top not in SETTINGS and not top.startswith("skills_"):
            return False
        if parts[1:3] == ["neuronal","bases"] and parts[3:4] != ["native"]:
            return False
        if top == "voix" and rel not in ("donnees/voix/ma-voix.wav","donnees/voix/voix.json"):
            return False
    return (parts[0] in ("donnees", "documents")
            and all(x and x not in (".", "..") and not x.startswith(".en-cours-") and x not in TRANSIENT
                    and not x.endswith(("-wal", "-shm", "-journal", ".tmp", ".log", ".err", ".pyc")) for x in parts)
            and not any(x in rel for x in ("\\", ":")))


def _network_rel(value):
    """Le chemin portable est indépendant des lettres de lecteur, alias 8.3 et jonctions."""
    if not isinstance(value, str) or not _allowed("donnees/evolutive/reseaux/" + value):
        raise ValueError("Chemin de réseau portable invalide.")
    return PurePosixPath(value)


def _relocated_network(data, nid, original):
    paths = data.get("network_paths")
    if paths is not None:
        return _network_rel(paths.get(str(nid)))
    # Compatibilité avec les premiers manifestes portables. Ne pas convertir
    # le chemin source via Path : son système peut être différent du destinataire.
    old = data["source_data"]
    path_class = PureWindowsPath if "\\" in old or ":" in old else PurePosixPath
    relative = path_class(original).relative_to(path_class(old) / "evolutive" / "reseaux")
    return _network_rel(relative.as_posix())


def _hex(key):
    return isinstance(key, str) and len(key) == 64 and all(c in "0123456789abcdef" for c in key)


def _checked_file(path, root):
    if not path.is_file() or any(mesdonnees.is_link(p) for p in (path, *path.parents) if p == root or root in p.parents):
        raise ValueError(f"Fichier d'archive inaccessible ou redirigé : {path.name}")


class _Changed(OSError):
    pass


def _copy_stable(source, target, check, pace):
    for attempt in range(3):
        try:
            return _copy_once(source, target, check, pace)
        except _Changed:
            if attempt == 2:
                raise
            time.sleep(.2)


def _copy_once(source, target, check, pace):
    before = source.stat()
    target.parent.mkdir(parents=True, exist_ok=True)
    # Les journaux WAL ne sont pas des sauvegardes. Une base active est copiée via SQLite.
    with source.open("rb") as f:
        sqlite = f.read(16) == b"SQLite format 3\x00"
    if sqlite:
        check()
        safe_snapshot(source, target)
    else:
        with source.open("rb") as src, target.open("wb") as out:
            while chunk := src.read(CHUNK):
                check()
                out.write(chunk)
                pace()
        after = source.stat()
        if (before.st_size, before.st_mtime_ns, before.st_ino) != (after.st_size, after.st_mtime_ns, after.st_ino):
            raise _Changed("Un fichier d'apprentissage a changé pendant sa copie ; réessai : " + source.name)
    h = hashlib.sha256()
    with target.open("rb") as f:
        while chunk := f.read(CHUNK):
            check()
            h.update(chunk)
            pace()
    return h.hexdigest(), target.stat().st_size, sqlite


def stage(root, primary, folder, primary_key, check, pace, known=None, prepared=lambda n: None):
    """Prépare un export réutilisable sur un nouveau PC. Les réseaux publiés sont contrôlés.

    ``known`` retient l'empreinte des fichiers du passage précédent. Un fichier inchangé n'est ni relu
    ni recopié ; s'il change pendant l'envoi, l'empreinte ne correspond plus et la copie est refusée."""
    from . import __version__
    root, folder = Path(root), Path(folder)
    places = mesdonnees.Places(data=root)
    files = {"base.sqlite3": primary_key}
    objects = {primary_key: (primary, primary.stat().st_size)}
    seen, evo = {}, None
    # La liste est déterminée avant la copie ; un nouveau réseau créé ensuite sera
    # pris au prochain passage. Les copies SQLite sont prises à leur propre instant.
    for kind, prefix, source in mesdonnees._pieces(places):
        if prefix == "documents":
            accepted = True
        elif prefix.startswith("donnees/"):
            top = prefix.split("/")[1]
            accepted = top in GROUPS or top in SETTINGS or top.startswith("skills_")
        else:
            accepted = False
        if not accepted:
            continue
        for path in mesdonnees.walk(source):
            check()
            rel = prefix if path == source else prefix + "/" + path.relative_to(source).as_posix()
            if not _allowed(rel):
                continue
            # Ne jamais reprendre les exécutables du moteur de voix ou des poids téléchargés.
            if prefix.startswith("donnees/voix/") and rel not in ("donnees/voix/ma-voix.wav", "donnees/voix/voix.json"):
                continue
            # Nom court : sous Windows, le chemin d'origine rallongé par ce dossier dépasserait 260 caractères.
            target = folder / str(len(files))
            try:
                info = path.stat()
            except FileNotFoundError:
                continue                # retiré depuis le listage : il n'a plus à être sauvegardé
            old = known.get(rel) if known is not None else None
            if old and old[:2] == [info.st_size, info.st_mtime_ns]:
                key, size, target = old[2], info.st_size, path
                seen[rel] = old
            else:
                try:
                    key, size, sqlite = _copy_stable(path, target, check, pace)
                except FileNotFoundError:
                    if path.exists():
                        raise
                    continue
                # Ni les bases (leur journal change à part), ni un fichier qui vient d'être écrit.
                if not sqlite and time.time() - info.st_mtime > 2:
                    seen[rel] = [info.st_size, info.st_mtime_ns, key]
                    if known is not None:
                        known[rel] = seen[rel]      # gardé même si ce passage échoue : la reprise sera courte
            if len(files) % 100 == 0:
                prepared(len(files))
            files[rel] = key
            objects.setdefault(key, (target, size))
            if rel == "donnees/evolutive/evolutive.sqlite3":
                evo = target
    if known is not None:
        known.clear()
        known.update(seen)
    # Les fichiers d'un réseau actif doivent tous exister dans le même export.
    network_paths = {}
    if evo:
        with closing(sqlite3.connect(evo)) as c:
            if c.execute("SELECT 1 FROM sqlite_master WHERE name='networks' AND type='table'").fetchone():
                for nid, path, state in c.execute("SELECT id,path,state FROM networks"):
                    try:
                        rel = _network_rel(Path(path).resolve().relative_to((root / "evolutive" / "reseaux").resolve()).as_posix()).as_posix()
                    except (ValueError, OSError):
                        if state == "actif":
                            raise ValueError("Un réseau actif pointe hors de ses données ; vérifie le laboratoire.")
                        continue
                    if state == "actif" and any("donnees/evolutive/reseaux/"+rel+"/"+name not in files for name in ("model.pt","spec.adl.json","metrics.json")):
                        raise ValueError("Un réseau actif est incomplet ; la sauvegarde sera réessayée.")
                    network_paths[str(nid)] = rel
    identity = digest(json.dumps(files, ensure_ascii=False, sort_keys=True).encode())
    manifest = json.dumps({"format": mesdonnees.FORMAT, "id": identity, "version": __version__,
                           "types": list(CATEGORIES), "files": files,
                           "source_data": str(root.resolve()), "network_paths": network_paths}, ensure_ascii=False, sort_keys=True).encode()
    return {"key": digest(manifest), "manifest": manifest, "objects": objects, "files": len(files)}


def read(source, verify=True):
    """Contrôle le manifeste, les chemins et les objets d'une génération ; aucune écriture."""
    source = Path(source)
    catalog, root = _archive(source)
    key = catalog.get("recovery")
    if not _hex(key):
        raise ValueError("Cette version ne contient pas de sauvegarde portable.")
    manifest = root / "recoveries" / (key + ".json")
    _checked_file(manifest, root)
    raw = manifest.read_bytes()
    if digest(raw) != key:
        raise ValueError("Manifeste de sauvegarde altéré.")
    data = json.loads(raw)
    if data.get("format") != mesdonnees.FORMAT or not isinstance(data.get("files"), dict) or set(data.get("types", [])) != set(CATEGORIES):
        raise ValueError("Format de sauvegarde inconnu.")
    files = data["files"]
    if not _hex(data.get("id")) or not isinstance(data.get("source_data"), str):
        raise ValueError("Identité de sauvegarde invalide.")
    if "network_paths" in data:
        paths = data["network_paths"]
        if not isinstance(paths, dict) or any(not isinstance(nid, str) or not nid.isdecimal() for nid in paths):
            raise ValueError("Index des réseaux portable invalide.")
        for relative in paths.values():
            _network_rel(relative)
    if "base.sqlite3" not in files or files["base.sqlite3"] != catalog.get("snapshot"):
        raise ValueError("La base et la sauvegarde ne correspondent pas.")
    for rel, key in files.items():
        if not _hex(key) or not (rel == "base.sqlite3" or _allowed(rel)):
            raise ValueError("Chemin de sauvegarde interdit.")
        path = root / "recovery_objects" / key[:2] / key
        _checked_file(path, root)
        if verify and mesdonnees._hash(path) != key:
            raise ValueError("Objet de sauvegarde altéré : " + rel)
    return data, root


def materialize(source, folder, target_data):
    """Reconstitue un export compatible avec Reprendre mes données.
    Les chemins neuronaux absolus sont relogés dans le dossier du nouveau PC.
    """
    folder = Path(folder)
    data, root = read(source, verify=False)
    data["date"] = _archive(source)[0]["updated"]
    if folder.exists():
        raise ValueError("Choisis un nouveau dossier de reprise.")
    folder.mkdir()
    try:
        for rel, key in data["files"].items():
            path = root / "recovery_objects" / key[:2] / key
            target = folder / rel
            if mesdonnees._copy(path, target) != key:
                raise ValueError("Objet de sauvegarde altéré : " + rel)
        evo = folder / "donnees/evolutive/evolutive.sqlite3"
        if evo.is_file():
            with closing(sqlite3.connect(evo)) as c:
                if c.execute("SELECT 1 FROM sqlite_master WHERE name='networks' AND type='table'").fetchone():
                    with c:
                        for nid, path, state in c.execute("SELECT id,path,state FROM networks").fetchall():
                            try:
                                rel = _relocated_network(data, nid, path)
                                if state == "actif" and any(
                                    "donnees/evolutive/reseaux/" + rel.as_posix() + "/" + name not in data["files"]
                                    for name in ("model.pt", "spec.adl.json", "metrics.json")
                                ):
                                    raise ValueError("Réseau actif incomplet.")
                            except ValueError:
                                if state == "actif":
                                    raise ValueError("Chemin d'un réseau actif invalide.")
                                continue
                            c.execute("UPDATE networks SET path=? WHERE id=?", (str(Path(target_data)/"evolutive"/"reseaux"/Path(*rel.parts)),nid))
                        # Les caches de réponses attestés par date de fichier seront reconstruits.
                    c.execute("PRAGMA journal_mode=DELETE")
            data["files"]["donnees/evolutive/evolutive.sqlite3"] = mesdonnees._hash(evo)
        (folder / mesdonnees.MANIFEST).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        mesdonnees.read_export(folder)
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return folder
