"""Tailles acceptées (v0.88.0) : réglage de la personne pour les fichiers, les dossiers et l'import dans la mémoire.

- ``SIZES`` est lu partout où un fichier entre dans Atlas. 0 veut dire « sans limite fixe ».
- Même sans limite, Atlas vérifie la place libre sur le disque et la mémoire vive : un fichier trop gros pour ce PC est refusé avec la raison.
- Un gros fichier arrive en morceaux, écrits au fur et à mesure dans le dossier de données (``Deposits``).
"""
import base64
import re
import secrets
import shutil
import threading
import time
from pathlib import Path

from .installation import read, write

MO = 1024 * 1024
FILE = "tailles.json"
DEFAULT = {"fichier": 200, "dossier": 1000, "nombre": 10_000, "memoire": 100}
HIGHEST = {"fichier": 100_000, "dossier": 500_000, "nombre": 200_000, "memoire": 100_000}
LABELS = {"fichier": "Fichier joint", "dossier": "Dossier joint", "nombre": "Nombre de fichiers", "memoire": "Import dans la mémoire"}
MARGIN = 1024 * MO                  # place toujours laissée libre sur le disque
PIECE = 20 * MO                     # plus gros morceau accepté
KEEP = 6 * 3600                     # un envoi abandonné est effacé après ce temps, en secondes


def available_ram():
    """Octets de mémoire vive libres, ou None si on ne sait pas."""
    try:
        import psutil
        return psutil.virtual_memory().available
    except Exception:
        return None


def size_text(n):
    return f"{n / 1024 / MO:.1f} Go".replace(".", ",") if n >= 1024 * MO else f"{max(1, round(n / MO))} Mo"


class Sizes:
    def __init__(self):
        self.path, self.config = None, dict(DEFAULT)

    def load(self, path):
        self.path, self.config = path, dict(DEFAULT)
        try:
            self.config = self._clean(read(path, FILE))
        except ValueError:                       # réglage abîmé : valeurs de départ
            pass

    def _clean(self, data):
        out = dict(self.config)
        for k in DEFAULT:
            if k in data:
                v = data[k]
                if isinstance(v, bool) or not isinstance(v, (int, float)) or v != int(v) or not 0 <= v <= HIGHEST[k]:
                    raise ValueError(f"{LABELS[k]} : écris un nombre entier entre 1 et {HIGHEST[k]}, ou choisis « Sans limite ».")
                out[k] = int(v)
        return out

    def configure(self, data):
        self.config = dict(DEFAULT) if data.get("reset") is True else self._clean(data)
        if self.path:
            write(self.path, FILE, self.config)
        return self.view()

    def view(self):
        free = shutil.disk_usage(self.path).free if self.path and Path(self.path).is_dir() else None
        return {"config": dict(self.config), "default": dict(DEFAULT), "highest": dict(HIGHEST), "disk": free, "ram": available_ram()}

    def bytes(self, kind):
        """Octets acceptés, ou None sans limite."""
        return self.config[kind] * MO or None

    def check(self, size, kind="fichier", name="", folder=None):
        """Lève ValueError si ``size`` octets dépassent le réglage ou ce que ce PC peut prendre."""
        lead = f"{name} : " if name else ""
        limit = self.bytes(kind)
        if limit and size > limit:
            raise ValueError(f"{lead}{size_text(size)}, plus que ton réglage ({size_text(limit)} maximum). "
                             "Change-le dans « Configuration », « Taille des fichiers ».")
        self.fits(size, lead, folder)

    def fits(self, size, lead="", folder=None):
        if size < 16 * MO:
            return
        where = folder or self.path
        if where and Path(where).exists():
            free = shutil.disk_usage(where).free
            if size * 2 + MARGIN > free:
                raise ValueError(f"{lead}trop gros pour la place libre sur le disque ({size_text(free)}).")
        ram = available_ram()
        if ram is not None and size * 2 > ram:            # le fichier, et le texte qui en sort
            raise ValueError(f"{lead}trop gros pour la mémoire vive libre ({size_text(ram)}). Ferme d'autres programmes, ou coupe le fichier en plusieurs parties.")


SIZES = Sizes()


def unpacked():
    """Octets qu'une archive ou un document peut remplir une fois décompressé : protège des fichiers piégés, sans couper un vrai gros fichier."""
    ram = available_ram()
    return max(200 * MO, min(8 * 1024 * MO, ram // 4)) if ram is not None else 1024 * MO


class Deposits:
    """Gros fichiers reçus en morceaux. Chaque envoi est un fichier temporaire du dossier de données."""

    def __init__(self, data_dir):
        self.dir, self.lock, self.jobs = Path(data_dir) / "depots", threading.Lock(), {}

    def step(self, data):
        action = data.get("step")
        if action == "start":
            return self.start(str(data.get("name", "")), data.get("size"), str(data.get("use", "fichier")))
        if action == "add":
            return self.add(str(data.get("id", "")), data.get("at"), data.get("data"))
        if action == "cancel":
            self.drop(str(data.get("id", "")))
            return {"ok": True}
        raise ValueError("Étape inconnue.")

    def _file(self, job):
        if not re.fullmatch(r"[0-9a-f]{16}", job) or job not in self.jobs:
            raise ValueError("L'envoi de ce fichier a été interrompu : recommence.")
        return self.dir / job

    def start(self, name, size, use):
        if use not in ("fichier", "memoire", "dossier") or isinstance(size, bool) or not isinstance(size, int) or size <= 0:
            raise ValueError("Envoi non valide.")
        self.dir.mkdir(parents=True, exist_ok=True)
        with self.lock:
            for old in self.dir.iterdir():
                if old.name not in self.jobs or time.time() - self.jobs[old.name]["time"] > KEEP:
                    self.jobs.pop(old.name, None)
                    old.unlink(missing_ok=True)
            SIZES.check(size, "memoire" if use == "memoire" else "fichier", name[:150], self.dir)
            job = secrets.token_hex(8)
            (self.dir / job).touch()
            self.jobs[job] = {"size": size, "time": time.time()}
        return {"id": job, "piece": PIECE}

    def add(self, job, at, data):
        try:
            raw = base64.b64decode(str(data or ""), validate=True)
        except ValueError as exc:
            raise ValueError("Morceau mal transmis.") from exc
        with self.lock:
            target = self._file(job)
            have = target.stat().st_size
            if at != have or not raw or len(raw) > PIECE or have + len(raw) > self.jobs[job]["size"]:
                raise ValueError("Morceau mal transmis.")
            with open(target, "ab") as f:
                f.write(raw)
            self.jobs[job]["time"] = time.time()
            return {"have": have + len(raw)}

    def take(self, job):
        """Octets du fichier reçu. Il reste rangé : un mot de passe peut être demandé, puis le fichier relu."""
        with self.lock:
            target = self._file(job)
            if target.stat().st_size != self.jobs[job]["size"]:
                raise ValueError("Le fichier n'est pas arrivé en entier : recommence.")
            return target.read_bytes()

    def drop(self, job):
        with self.lock:
            if self.jobs.pop(job, None) is not None:
                (self.dir / job).unlink(missing_ok=True)

    def read(self, data, use):
        """Octets d'une demande : ``data`` (base64, petit fichier) ou ``depot`` (gros fichier déjà reçu). Renvoie (octets, fin)."""
        job = str(data.get("depot") or "")
        if job:
            return self.take(job), lambda: self.drop(job)
        try:
            raw = base64.b64decode(str(data.get("data", "")), validate=True)
        except ValueError as exc:
            raise ValueError("Fichier mal transmis.") from exc
        SIZES.check(len(raw), use, str(data.get("name", ""))[:150])
        return raw, lambda: None
