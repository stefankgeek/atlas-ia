"""KiCad sur ce PC : le trouver, l'installer avec accord, et lancer ses outils. Atlas n'ouvre jamais la fenêtre de KiCad pour travailler.

Le tracé automatique des pistes est fait par Freerouting (GPL-3.0), un programme Java à part : Atlas le télécharge avec son propre Java, dans son
dossier de données, version et empreinte SHA-256 figées. Rien n'est installé dans Windows pour cela.
"""
import json
import os
import platform
import re
import shutil
import subprocess
import tarfile
import threading
import urllib.request
import zipfile
from pathlib import Path

from ..installation import Cancelled

WINDOWS = os.name == "nt"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
LOW = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
GB = 10                                          # place annoncée par KiCad
OLDEST = 9                                       # version minimale de KiCad
FREEROUTING = "2.5.0"
ROUTER = {"name": f"freerouting-{FREEROUTING}.jar", "url": f"https://github.com/freerouting/freerouting/releases/download/v{FREEROUTING}/freerouting-{FREEROUTING}.jar",
          "size": 64599107, "sha": "f6f51bb02245e8e717f9359bd260cc9c5c0b1bc0acc8b7cb2cd5b8ffeb5de3c7"}
JAVA = "25.0.5_8"
_JAVA = "https://github.com/adoptium/temurin25-binaries/releases/download/jdk-25.0.5%2B8/OpenJDK25U-jre_x64_"
JAVAS = {
    "windows": {"name": f"windows_hotspot_{JAVA}.zip", "size": 58589419, "sha": "da78d54a2fcdbba1e92d5e3f07dd30236f96297891c4a21a781c3f38f5c0beae"},
    "linux": {"name": f"linux_hotspot_{JAVA}.tar.gz", "size": 61736206, "sha": "6fac98f0c8202efc3135a9e9e42aa61963ec42d1c5cbb40caf231e7b14a24ef6"},
}
DOWNLOAD_MB = (ROUTER["size"] + JAVAS["windows"]["size"]) // 10 ** 6


class Stopped(Cancelled):
    """Arrêt demandé par la personne."""


def _version(folder):
    m = re.fullmatch(r"(\d+)\.(\d+)", folder.name)
    return (int(m[1]), int(m[2])) if m else (0, 0)


def find():
    """{"version", "cli", "python", "share", "ngspice", "app"} du KiCad le plus récent, ou None."""
    if WINDOWS:
        roots = [Path(r) / "KiCad" for r in dict.fromkeys(filter(None, (os.getenv("ProgramFiles"), os.getenv("ProgramW6432"), r"C:\Program Files")))]
        roots += [Path(os.getenv("LOCALAPPDATA") or Path.home() / "AppData/Local") / "Programs" / "KiCad"]
        folders = sorted((f for r in roots if r.is_dir() for f in r.iterdir() if (f / "bin" / "kicad-cli.exe").is_file()), key=_version, reverse=True)
        for f in folders:
            if _version(f)[0] >= OLDEST and (f / "bin" / "python.exe").is_file():
                return {"version": f.name, "cli": str(f / "bin" / "kicad-cli.exe"), "python": str(f / "bin" / "python.exe"), "share": str(f / "share" / "kicad"),
                        "ngspice": str(f / "bin" / "ngspice.dll"), "app": str(f / "bin" / "kicad.exe")}
        return None
    cli = shutil.which("kicad-cli")
    share = Path("/usr/share/kicad")
    if not cli or not (share / "symbols").is_dir():
        return None
    try:
        version = subprocess.run([cli, "version"], capture_output=True, text=True, timeout=30, creationflags=NO_WINDOW).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.match(r"(\d+)\.(\d+)", version)
    if not m or int(m[1]) < OLDEST:
        return None
    lib = next((str(p) for d in ("/usr/lib/x86_64-linux-gnu", "/usr/lib/aarch64-linux-gnu", "/usr/lib64", "/usr/lib") for p in sorted(Path(d).glob("libngspice.so*"))), "")
    return {"version": f"{m[1]}.{m[2]}", "cli": cli, "python": "/usr/bin/python3", "share": str(share), "ngspice": lib, "app": shutil.which("kicad") or ""}


# ---------------------------------------------------------------------------- outils lancés à part
class Runner:
    """Lance un outil à la fois, en priorité basse, et sait l'arrêter."""

    def __init__(self):
        self.stop, self.proc = threading.Event(), None

    def __call__(self, args, timeout=300, cwd=None):
        if self.stop.is_set():
            raise Stopped
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
        for k in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV", "JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS"):
            env.pop(k, None)                      # le Python de KiCad a ses propres modules
        self.proc = subprocess.Popen([str(a) for a in args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, cwd=cwd, env=env,
                                     creationflags=NO_WINDOW | LOW)
        try:
            from ..ollama import bind_to_parent
            bind_to_parent(self.proc)
        except Exception:
            pass
        try:
            raw, _ = self.proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.communicate()
            raise ValueError("Cette étape a dépassé le temps prévu : Atlas l'a arrêtée.") from None
        code = self.proc.returncode
        if self.stop.is_set():
            raise Stopped
        return code, raw.decode("utf-8", "replace")

    def halt(self):
        self.stop.set()
        proc = self.proc
        if proc and proc.poll() is None:
            proc.kill()


def worker(run, kicad, action, job_file, timeout=300):
    """Lance ``carte.py`` avec le Python de KiCad et lit son résultat."""
    _, text = run([kicad["python"], Path(__file__).with_name("carte.py"), action, job_file], timeout=timeout)
    line = next((x for x in reversed(text.splitlines()) if x.startswith("{")), "")
    try:
        answer = json.loads(line)
    except ValueError:
        raise ValueError("KiCad s'est arrêté pendant la fabrication de la carte. (Détail : " + " ".join(text.split())[-300:] + ")") from None
    if "erreur" in answer:
        raise ValueError(answer["erreur"])
    return answer


# ---------------------------------------------------------------------------- traceur de pistes
class Router:
    def __init__(self, path):
        self.root = Path(path) / "traceur-pcb"

    @property
    def jar(self):
        return self.root / ROUTER["name"]

    @property
    def java(self):
        found = sorted((self.root / JAVA).glob("*/bin/" + ("java.exe" if WINDOWS else "java")))
        return found[0] if found else None

    @property
    def ready(self):
        return bool(self.java) and self.jar.is_file()

    def prepare(self, show=lambda text: None, stop=None):
        """Télécharge le traceur et son Java s'ils manquent."""
        if self.ready:
            return
        java = JAVAS.get(platform.system().lower()) if platform.machine().lower() in ("amd64", "x86_64") else None
        if not java:
            raise ValueError("Le tracé automatique n'existe pas pour ce type d'ordinateur. Le schéma reste disponible.")
        self.root.mkdir(parents=True, exist_ok=True)
        if not self.jar.is_file():
            fetch(ROUTER, self.jar, show, stop)
        if not self.java:
            archive = self.root / java["name"]
            fetch({**java, "url": _JAVA + java["name"]}, archive, show, stop)
            work = self.root / "nouveau"
            shutil.rmtree(work, ignore_errors=True)
            work.mkdir()
            extract(archive, work)
            archive.unlink()
            shutil.rmtree(self.root / JAVA, ignore_errors=True)
            os.replace(work, self.root / JAVA)
        if not self.ready:
            raise ValueError("Le traceur de pistes est incomplet. Réessaie.")

    def route(self, run, dsn, ses, timeout=600):
        """Trace les pistes. Renvoie le nombre de liaisons restées sans piste, ou None si le traceur ne le dit pas."""
        Path(ses).unlink(missing_ok=True)
        _, text = run([self.java, "-Djava.awt.headless=true", "-Xmx1500m", "-jar", self.jar, "-da", "--gui.enabled=false", "--api_server.enabled=false",
                       f"--user_data_path={self.root / 'donnees'}", "-de", dsn, "-do", ses, "--router.autorouter.max_passes=40"], timeout=timeout, cwd=Path(dsn).parent)
        if not Path(ses).is_file():
            raise ValueError("Le traceur de pistes n'a rien rendu. (Détail : " + " ".join(text.split())[-300:] + ")")
        left = re.findall(r"\((\d+) unrouted", text)
        return int(left[-1]) if left else None


def install(data, log=print, show=None, stop=None):
    """Installe KiCad (installateur officiel, signature vérifiée), puis le traceur de pistes. Ce qui est déjà là n'est pas refait."""
    from ..setup_auto import record_installed
    from ..windows_setup import install_from_web
    if not find():
        told = []

        def tell(line):
            told.append(line)
            log(line)
        ok, _ = install_from_web("kicad", Path(data) / "telechargements", tell)
        if not find():
            raise ValueError("KiCad n'a pas été installé. " + ("Redémarre Windows, puis réessaie." if ok else told[-1] if told else "Réessaie."))
        record_installed(data, "kicad", "téléchargement direct")
    (show or log)("Installation du traceur de pistes…")
    Router(data).prepare(show or log, stop)


def room():
    """Place libre sur le disque de Windows, en Go."""
    return shutil.disk_usage(os.getenv("ProgramFiles") or "C:\\" if WINDOWS else "/").free / 1e9


def extract(archive, folder, without=""):
    """Ouvre une archive déjà vérifiée par son empreinte, en refusant tout chemin qui sortirait du dossier. ``without`` : partie inutile à laisser de côté."""
    if str(archive).endswith(".zip"):
        with zipfile.ZipFile(archive) as z:
            z.extractall(folder, [n for n in z.namelist() if not without or without not in n])      # zipfile retire les « .. » et les chemins absolus
    else:
        with tarfile.open(archive) as t:
            t.extractall(folder, filter="data")


def fetch(spec, target, show=lambda text: None, stop=None):
    """Télécharge un fichier dont la taille et l'empreinte sont connues d'avance. Un fichier différent est effacé."""
    import hashlib
    what = spec.get("label", "traceur de pistes")
    part, digest, got = target.with_name(target.name + ".part"), hashlib.sha256(), 0
    try:
        with urllib.request.urlopen(urllib.request.Request(spec["url"], headers={"User-Agent": "Atlas-IA"}), timeout=60) as r, part.open("wb") as out:
            while chunk := r.read(1 << 20):
                if stop is not None and stop.is_set():
                    raise Stopped
                got += len(chunk)
                if got > spec["size"]:
                    break
                digest.update(chunk)
                out.write(chunk)
                show(f"Téléchargement du {what} : {got * 100 // spec['size']} % de {spec['size'] // 10 ** 6} Mo")
        if got != spec["size"] or digest.hexdigest() != spec["sha"]:
            raise ValueError(f"Le {what} reçu est incomplet ou modifié : Atlas ne l'a pas utilisé. Réessaie.")
        os.replace(part, target)
    except OSError as exc:
        raise ValueError(f"Le {what} n'a pas pu être téléchargé. Vérifie Internet et la place libre. (Détail : {exc})") from exc
    finally:
        part.unlink(missing_ok=True)
