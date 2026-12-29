"""Entretien explicite d'une installation Strata locale, jamais en tâche autonome."""
import json
import os
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path

from . import local_backend
from .worker import secure_write

ORIGINS = {
    "https://github.com/t-crypt/strata", "https://github.com/niko1221/strata",
    "git@github.com:t-crypt/strata", "git@github.com:niko1221/strata",
}
FILE = "strata_maintenance.json"


def _origin(folder):
    """L'origine d'une copie Git doit être celle indiquée dans la documentation."""
    git = shutil.which("git")
    if not git:
        raise ValueError("Git est nécessaire pour mettre à jour ce dépôt Strata.")
    try:
        result = subprocess.run([git, "config", "--local", "--get", "remote.origin.url"],
                                cwd=folder, capture_output=True, text=True, timeout=5,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=True)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("Origine Git Strata non vérifiable.") from exc
    url = result.stdout.strip().lower().rstrip("/")
    if url.endswith(".git"):
        url = url[:-4]
    if url not in ORIGINS:
        raise ValueError("Origine Git inattendue : utilise le dépôt Strata demandé ou son amont officiel.")
    return True


def installation(raw):
    folder = Path(str(raw or "").strip().strip('"')).expanduser()
    if not folder.is_absolute() or not folder.is_dir():
        raise ValueError("Choisis un dossier Strata local existant et absolu.")
    if os.name == "nt" and str(folder).startswith("\\\\"):
        raise ValueError("Choisis une installation Strata sur ce PC, pas sur un chemin réseau.")
    folder = folder.resolve()
    names = ("UPDATE.bat", "START-HERE.bat") if os.name == "nt" else ("update.sh", "setup.sh")
    for name in names:
        p = folder / name
        if not p.is_file() or p.is_symlink() or p.resolve().parent != folder:
            raise ValueError("Scripts Strata absents ou redirigés : " + name)
    git = (folder / ".git").exists()
    if git:
        _origin(folder)
    return folder, git


def _occupied(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=.5):
            return True
    except ConnectionRefusedError:
        return False
    except OSError:
        # Un état incertain ne doit pas autoriser une mise à jour concurrente.
        return True


def _same_process(pid, created):
    try:
        import psutil
        p = psutil.Process(int(pid))
        return p.is_running() and abs(p.create_time() - float(created)) < .1
    except (ImportError, ValueError, TypeError, OSError):
        return True  # état inconnu : pas de deuxième mise à jour
    except Exception as exc:
        import psutil
        return not isinstance(exc, psutil.NoSuchProcess)


class Maintenance:
    def __init__(self, root):
        self.root = Path(root)
        self.lock = threading.RLock()
        self.process = None
        self.log = None
        try:
            self.data = json.loads((self.root / FILE).read_text(encoding="utf-8"))
            if not isinstance(self.data, dict):
                self.data = {}
        except (OSError, ValueError):
            self.data = {}

    def _save(self):
        secure_write(self.root / FILE, json.dumps(self.data, ensure_ascii=False).encode())

    def view(self):
        with self.lock:
            if self.process is not None:
                code = self.process.poll()
                if code is not None:
                    self.data.update(running=False, exit_code=code, ended=time.time())
                    self.process = None
                    if self.log is not None:
                        self.log.close()
                        self.log = None
                    self._save()
            elif self.data.get("running") and not _same_process(self.data.get("pid"), self.data.get("created")):
                # Si Atlas a été fermé, il ne connaît plus le code de retour.
                self.data.update(running=False, exit_code=None, ended=time.time())
                self._save()
            out = {k: self.data.get(k) for k in ("folder", "git", "running", "exit_code", "started", "ended", "log")}
            if out["running"]:
                out["message"] = "Mise à jour en cours. Observe la console Strata." if os.name == "nt" else "Mise à jour en cours. Consulte le journal local."
            elif out["exit_code"] == 0:
                out["message"] = "Le script a terminé sans erreur. Redémarre Strata et teste la liaison." + ("" if out["git"] else " Copie ZIP : les fichiers du projet ne sont pas actualisés par ce script.")
            elif out["exit_code"] is not None:
                out["message"] = "Le script a échoué (code " + str(out["exit_code"]) + "). Consulte la console ou le journal."
            elif out["started"]:
                out["message"] = "Résultat inconnu après redémarrage d'Atlas. Vérifie Strata avant de relancer."
            else:
                out["message"] = "Aucune mise à jour lancée."
            return out

    def start(self, raw, confirm=False):
        if confirm is not True:
            raise ValueError("Confirme explicitement le lancement du script Strata de ton dossier de confiance.")
        with self.lock:
            if self.view()["running"]:
                raise ValueError("Une mise à jour Strata est déjà en cours.")
            folder, git = installation(raw)
            cfg = local_backend.config(self.root)
            port = int(cfg.get("port") or local_backend.STRATA_PORT) if cfg.get("profile") == "strata" else local_backend.STRATA_PORT
            if _occupied(port):
                raise ValueError("Arrête Strata (ou libère son port local) avant la mise à jour.")
            # Commandes fixes : aucun argument choisi par le navigateur, aucun shell
            # interpolant un chemin fourni. Le script local reste sous le contrôle
            # de l'utilisateur, qui doit avoir vérifié sa provenance.
            env = dict(os.environ)
            env.pop("ATLAS_STRATA_API_KEY", None)
            self.root.mkdir(parents=True, exist_ok=True)
            log = None
            try:
                if os.name == "nt":
                    system = Path(os.environ.get("SystemRoot", r"C:\Windows"))
                    cmd = [str(system / "System32" / "cmd.exe"), "/d", "/c", "UPDATE.bat"]
                    proc = subprocess.Popen(cmd, cwd=folder, env=env, creationflags=subprocess.CREATE_NEW_CONSOLE)
                else:
                    log = (self.root / "strata-update.log").open("wb")
                    proc = subprocess.Popen(["/bin/sh", "./update.sh"], cwd=folder, env=env,
                                            stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, creationflags=0)
            except OSError as exc:
                if log:
                    log.close()
                raise ValueError("Impossible de démarrer le script Strata.") from exc
            self.process, self.log = proc, log
            try:
                import psutil
                created = psutil.Process(proc.pid).create_time()
            except Exception:
                created = time.time()
            self.data = {"folder": str(folder), "git": git, "running": True, "pid": proc.pid,
                         "created": created, "started": time.time(), "exit_code": None,
                         "log": str(self.root / "strata-update.log") if log else None}
            self._save()
            return self.view()
