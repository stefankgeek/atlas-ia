"""Rangement des fichiers (v0.32.0) : où sont les choses, déplacer les IA d'Ollama, copie rapide d'une IA lente à charger.

Un déplacement copie d'abord, vérifie chaque poids par son empreinte, puis change de dossier et contrôle que le moteur retrouve toutes les IA.
L'ancienne copie n'est effacée que si la personne le demande. Sur le même disque, un second nom est donné aux fichiers : rien n'est copié.
"""
import hashlib
import os
import re
import shutil
import sys
import threading
import time
from pathlib import Path

from .installation import Cancelled, Meter, read, write
from .model_catalog import disk_free, ollama_folder

FILE = "rangement.json"
SUB = "modeles-ollama"
BLOB = re.compile(r"sha256-[0-9a-f]{64}")
CHUNK = 4 << 20
GONE = "Le disque des IA est introuvable ({}). Rebranche le disque ou le NAS, puis démarre le moteur."


def apply(path):
    """Au démarrage : le dossier choisi vaut pour Atlas et pour le moteur qu'il lance."""
    folder = read(Path(path), FILE).get("models")
    if folder:
        os.environ["OLLAMA_MODELS"] = folder
    return folder or ""


def missing(path):
    """Message si le dossier choisi n'est pas là : lancer le moteur créerait un dossier vide et les IA sembleraient perdues."""
    folder = read(Path(path), FILE).get("models")
    return GONE.format(folder) if folder and not Path(folder).is_dir() else ""


def kind(path):
    """« réseau », « amovible » ou « local »."""
    path = Path(path)
    if str(path).startswith("\\\\"):
        return "réseau"
    if sys.platform == "win32":
        import ctypes
        return {4: "réseau", 2: "amovible"}.get(ctypes.windll.kernel32.GetDriveTypeW(path.anchor), "local")
    try:
        mounts = [line.split()[1:3] for line in Path("/proc/mounts").read_text().splitlines()]
        real = str(path.resolve())
        best = max((m for m in mounts if real == m[0] or real.startswith(m[0].rstrip("/") + "/")), key=lambda m: len(m[0]))
        return "réseau" if best[1].startswith(("nfs", "cifs", "smb", "fuse.sshfs")) else "local"
    except (OSError, ValueError, IndexError):
        return "local"


def same_disk(a, b):
    return Path(a).stat().st_dev == Path(b).stat().st_dev


def weigh(folder):
    """Taille d'un dossier en octets, sans suivre les liens."""
    total = 0
    for root, _, files in os.walk(folder):
        for f in files:
            try:
                p = Path(root, f)
                total += 0 if p.is_symlink() else p.stat().st_size
            except OSError:
                pass
    return total


def usable(folder):
    """Dossier absolu où Atlas peut vraiment écrire."""
    target = Path(str(folder or "").strip()).expanduser()
    if not target.is_absolute():
        raise ValueError("Écris le chemin complet du dossier, par exemple D:\\IA.")
    try:
        target.mkdir(parents=True, exist_ok=True)
        probe = target / ".essai-atlas"
        probe.write_bytes(b"ok")
        probe.unlink()
    except OSError as exc:
        raise ValueError(f"Atlas ne peut pas écrire dans ce dossier ({exc.strerror or exc}).") from exc
    return target


def copy(source, target, stop, done=lambda n: None, link=True):
    """Copie sûre : fichier « .part », empreinte vérifiée pour un poids, puis nom définitif. Une copie déjà finie n'est pas refaite."""
    size = source.stat().st_size
    if target.is_file() and target.stat().st_size == size:
        done(size)
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    if link:
        try:
            os.link(source, target)
            done(size)
            return
        except OSError:
            pass                            # autre disque, ou disque sans second nom
    part, sha = target.with_name(target.name + ".part"), hashlib.sha256()
    try:
        with source.open("rb") as src, part.open("wb") as dst:
            while block := src.read(CHUNK):
                if stop.is_set():
                    raise Cancelled
                dst.write(block)
                sha.update(block)
                done(len(block))
            dst.flush()
            os.fsync(dst.fileno())
        if part.stat().st_size != size or BLOB.fullmatch(source.name) and sha.hexdigest() != source.name[7:]:
            raise ValueError(f"Le fichier {source.name[:20]}… est abîmé : rien n'a été changé.")
        os.replace(part, target)
    finally:
        part.unlink(missing_ok=True)


class Storage:
    def __init__(self, state):
        self.state, self.path, self.engine = state, state.path, state.engine
        self.lock, self.stop = threading.Lock(), threading.Event()
        self.job = {"active": False, "text": "", "progress": 0}

    # ------------------------------------------------------------------ vue d'ensemble
    def view(self):
        s, folder = self.state, ollama_folder()
        originals, vault = s.originals.config()["folder"], s.vault.status()["config"]
        rows = [("models", "IA d'Ollama", folder, "Les poids des IA. C'est le plus gros dossier."),
                ("originals", "IA du second moteur et fichiers d'origine", originals, "Se change dans « Mes IA installées »."),
                ("training", "Entraînement et variantes d'Atlas", s.catalog.root(), "Bases d'entraînement, exercices et versions."),
                ("vault", "Archives et sauvegardes", vault.get("directory") or "", "Se règle plus bas : disque externe ou NAS."),
                ("work", "Fichiers créés par Atlas", s.files.work, "Documents, code et images."),
                ("data", "Conversations, souvenirs, réglages et journaux", self.path, "Restent sur ce PC : une base ouverte sur un NAS s'abîme à la moindre coupure.")]
        places = []
        for key, label, where, note in rows:
            p = Path(where) if where else None
            there = bool(p and p.is_dir())
            places.append({"id": key, "label": label, "path": str(where or ""), "note": note, "there": there, "kind": kind(p) if there else "",
                           "used_gb": round(weigh(p) / 1e9, 1) if there and key != "work" else None, "free_gb": round(disk_free(p), 1) if there else None})
        old = read(self.path, FILE).get("old") or {}
        return {"places": places, "job": dict(self.job), "missing": missing(self.path),
                "old": {"path": old["path"], "gb": old["gb"]} if old.get("path") and Path(old["path"]).is_dir() else None, "fast": self.fast_view()}

    # ------------------------------------------------------------------ déplacer les IA d'Ollama
    def _claim(self, text, name=""):
        with self.lock:
            if self.job["active"]:
                raise ValueError("Un rangement est déjà en cours.")
            if self.engine.download["active"]:
                raise ValueError("Un téléchargement est en cours : attends la fin.")
            if self.state.neurolab.running:
                raise ValueError("Le Laboratoire neuronal travaille : attends la fin ou arrête-le.")
            self.stop.clear()
            self.job = {"active": True, "text": text, "progress": 0, "name": name}

    def move(self, folder, confirm=False):
        if confirm is not True:
            raise ValueError("Confirme le déplacement.")
        source, target = ollama_folder(), usable(folder) / SUB
        if not source.is_dir():
            raise ValueError(missing(self.path) or "Aucune IA d'Ollama à déplacer.")
        if target == source or source in target.parents or target in source.parents:
            raise ValueError("Choisis un autre dossier : les IA sont déjà là.")
        size = weigh(source)
        same = same_disk(target.parent, source)
        if not same and disk_free(target.parent) * 1e9 < size + 2e9:
            raise ValueError(f"Place insuffisante : il faut {size / 1e9 + 2:.0f} Go libres, il en reste {disk_free(target.parent):.0f}.")
        self._claim("Préparation du déplacement…")
        threading.Thread(target=self._run, args=(self._move, source, target, size), daemon=True).start()

    def _run(self, work, *args):
        try:
            text = work(*args)
            self.job = {"active": False, "text": text, "progress": 100}
        except Cancelled:
            self.job = {"active": False, "text": "Arrêté. Rien n'a changé ; ce qui est déjà copié servira si tu recommences.", "progress": 0}
        except Exception as exc:
            self.job = {"active": False, "text": f"Échec : {exc}", "progress": 0}

    def _meter(self, size, label):
        meter, seen = Meter(), [0]

        def done(n):
            seen[0] += n
            meter.add("copie", seen[0], size)
            speed = meter.view().get("speed")
            pace = f" · {speed / 1e6:.0f} Mo/s" if speed else ""
            self.job.update(progress=min(99, int(100 * seen[0] / max(1, size))), text=f"{label} : {seen[0] / 1e9:.1f} sur {size / 1e9:.1f} Go{pace}")
        return done

    @staticmethod
    def _files(source):
        """Tous les fichiers utiles : poids, fiches et leurs copies de sécurité ; jamais un téléchargement inachevé."""
        out = []
        for root, _, names in os.walk(source):
            out += [Path(root, n) for n in names if "-partial" not in n and not n.endswith(".part")]
        return out

    def _copy_all(self, source, target, size, link):
        done = self._meter(size, "Copie des IA")
        for f in sorted(self._files(source), key=lambda p: (p.is_symlink(), str(p))):
            if self.stop.is_set():
                raise Cancelled
            to = target / f.relative_to(source)
            if f.is_symlink():
                to.parent.mkdir(parents=True, exist_ok=True)
                to.unlink(missing_ok=True)
                try:
                    os.symlink(os.readlink(f), to)
                except OSError:
                    shutil.copyfile(f, to)
            elif BLOB.fullmatch(f.name):
                copy(f, to, self.stop, done, link)
            else:                               # petite fiche : toujours recopiée, elle a pu changer
                to.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(f, to)

    def _move(self, source, target, size):
        self._copy_all(source, target, size, link=True)
        self.job.update(text="Changement de dossier : Atlas attend la fin de la réponse en cours…")
        while not self.state.share.claim():
            if self.stop.is_set():
                raise Cancelled
            time.sleep(0.3)
        try:
            self._copy_all(source, target, size, link=True)      # une IA ajoutée pendant la copie
            self.job.update(text="Redémarrage du moteur…")
            running = self.engine.ready()
            before = {m["name"] for m in self.engine.installed_ollama()} if running else set()
            config, environ = read(self.path, FILE), os.environ.get("OLLAMA_MODELS")
            self._switch({**config, "models": str(target), "old": {"path": str(source), "gb": round(size / 1e9, 1)}}, str(target), running)
            lost = before - self._after(before) if running else set()
            if lost:
                self._switch(config, environ, running)
                raise ValueError(f"Le moteur ne retrouve pas {', '.join(sorted(lost))} au nouvel endroit. Atlas a gardé l'ancien dossier.")
        finally:
            self.state.chat_lock.release()
        same = same_disk(target.parent, source)
        return f"Tes IA sont maintenant dans {target}. " + ("Aucune copie n'a été nécessaire." if same else "L'ancienne copie est toujours là : tu peux l'effacer quand tout marche.")

    def _switch(self, config, folder, running):
        write(self.path, FILE, config)
        if folder:
            os.environ["OLLAMA_MODELS"] = folder
        else:
            os.environ.pop("OLLAMA_MODELS", None)
        if running:
            self.engine.restart()

    def _after(self, wanted):
        """IA vues par le moteur relancé, en lui laissant le temps de démarrer."""
        end, names = time.monotonic() + 60, set()
        while time.monotonic() < end and not wanted <= names:
            names = {m["name"] for m in self.engine.installed_ollama()}
            time.sleep(0.5)
        return names

    def cancel(self):
        if self.job["active"]:
            self.stop.set()

    def erase_old(self, confirm=False):
        """Efface de l'ancien dossier ce qui est aussi dans le nouveau, à la même taille. Le reste n'est pas touché."""
        if confirm is not True:
            raise ValueError("Confirme la suppression.")
        config = read(self.path, FILE)
        old, now = Path((config.get("old") or {}).get("path") or ""), ollama_folder()
        if not config.get("old") or not old.is_dir() or old == now or not now.is_dir() or missing(self.path):
            raise ValueError("Rien à effacer.")
        if self.job["active"]:
            raise ValueError("Un rangement est en cours.")
        freed, kept = 0, 0
        for f in self._files(old):
            twin = now / f.relative_to(old)
            try:
                if f.is_symlink() or not BLOB.fullmatch(f.name) or twin.is_file() and twin.stat().st_size == f.stat().st_size:
                    if not twin.exists() and not twin.is_symlink():
                        kept += 1
                        continue
                    freed += 0 if f.is_symlink() or os.path.samefile(f, twin) else f.stat().st_size
                    f.unlink()
                else:
                    kept += 1
            except OSError:
                kept += 1
        for root, dirs, files in os.walk(old, topdown=False):
            try:
                os.rmdir(root)
            except OSError:
                pass
        config.pop("old")
        write(self.path, FILE, config)
        return {"freed_gb": round(freed / 1e9, 1), "kept": kept}

    # ------------------------------------------------------------------ copie rapide (second moteur)
    def fast_view(self):
        """IA du second moteur rangées sur un disque réseau ou amovible, ou qui ont déjà une copie rapide."""
        rows = []
        for name, m in self.engine.llama.config()["models"].items():
            copied = all(f.get("fast") and Path(f["fast"]).is_file() for f in m["files"])
            where = kind(m["files"][0]["path"])
            if copied or where != "local":
                rows.append({"name": name, "copied": copied, "kind": where, "gb": round(sum(f.get("size", 0) for f in m["files"]) / 1e9, 1)})
        return rows

    def fast(self, name, on):
        llama = self.engine.llama
        entry = llama.config()["models"].get(name)
        if not entry:
            raise ValueError("Cette IA n'est plus installée.")
        if on is not True:
            if llama.name == name:
                llama.stop()
            llama.drop_fast(name)
            return
        size = sum(Path(f["path"]).stat().st_size for f in entry["files"])
        if disk_free(self.path) * 1e9 < size + 5e9:
            raise ValueError(f"Place insuffisante sur ce PC : il faut {size / 1e9 + 5:.0f} Go libres.")
        self._claim(f"Copie rapide de {name}…", name)
        threading.Thread(target=self._run, args=(self._fast, name, entry, size), daemon=True).start()

    def _fast(self, name, entry, size):
        done, folder, paths = self._meter(size, "Copie rapide"), self.path / "copies-rapides" / hashlib.sha256(name.encode()).hexdigest()[:12], []
        try:
            for f in entry["files"]:
                to = folder / Path(f["path"]).name
                copy(Path(f["path"]), to, self.stop, done, link=False)
                paths.append(str(to))
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)
            raise
        self.engine.llama.set_fast(name, paths)
        return f"{name} se charge maintenant depuis ce PC, même si l'autre disque est débranché."
