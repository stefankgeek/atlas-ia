"""Ce que les sauvegardes précédentes ont déjà vérifié, pour ne pas tout relire à chaque passage.

Un fichier est tenu pour identique si sa taille et sa date n'ont pas changé depuis sa vérification.
Côté destination, son contenu est tout de même relu au bout d'une à deux semaines : une altération
silencieuse du disque ne change ni l'une ni l'autre. Sans index lisible, tout est simplement relu."""
import json
import os
import time
from pathlib import Path

NAME = "vault_index.json"
RECHECK_DAYS = 7


def fresh(entry, now=None):
    """Les relectures sont étalées selon l'empreinte, pour ne pas toutes tomber le même jour."""
    age = (now or time.time()) - entry[3]
    return 0 <= age < (RECHECK_DAYS + int(entry[2][:2], 16) % RECHECK_DAYS) * 86400


def scan(root):
    """Fichiers réels sous ``root`` : chemin relatif -> (taille, date). Aucun lien suivi.

    Une seule lecture par dossier : sous Windows, elle donne aussi la taille et la date,
    ce qui évite plusieurs allers-retours par fichier sur un NAS."""
    found, folders = {}, [("", Path(root))]
    while folders:
        prefix, folder = folders.pop()
        try:
            with os.scandir(folder) as entries:
                for e in entries:
                    try:
                        if e.is_symlink() or getattr(e, "is_junction", lambda: False)():
                            continue
                        if e.is_dir(follow_symlinks=False):
                            folders.append((prefix + e.name + "/", Path(e.path)))
                        elif e.is_file(follow_symlinks=False):
                            info = e.stat(follow_symlinks=False)
                            found[prefix + e.name] = (info.st_size, info.st_mtime_ns)
                    except OSError:
                        continue
        except OSError:
            continue
    return found


def _valid(table, size):
    return {k: v for k, v in table.items() if isinstance(v, list) and len(v) == size and isinstance(v[2], str) and len(v[2]) == 64}


class Index:
    def __init__(self, root):
        self.path = Path(root) / NAME
        self.sources, self.destinations = {}, {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.sources = _valid(data["sources"], 3)
            self.destinations = {k: _valid(v, 4) for k, v in data["destinations"].items()}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            self.sources, self.destinations = {}, {}

    def destination(self, directory):
        return self.destinations.setdefault(directory, {})

    def save(self, directories):
        from .vault import atomic_file
        kept = {k: v for k, v in self.destinations.items() if k in directories}
        try:
            atomic_file(self.path, json.dumps({"sources": self.sources, "destinations": kept}).encode())
        except OSError:
            pass                    # le prochain passage relira tout
