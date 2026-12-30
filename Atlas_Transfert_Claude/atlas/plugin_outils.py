"""Installation du programme d'un plugin (v0.79.0) : version fixe, empreinte vérifiée, dossier à lui, rien d'autre changé sur le PC.

- Node.js et uv viennent de leurs sites officiels, en version portable, dans le dossier d'Atlas. Le PATH de Windows n'est pas touché.
- Un paquet npm est installé sans lancer ses scripts d'installation. Un paquet Python est pris sous forme déjà construite.
- Les bibliothèques dont il dépend sont celles qui existaient à la date du catalogue : une version piégée publiée ensuite n'entre pas.
- Tout se fait dans un dossier neuf. Il ne sert que si l'installation va au bout ; sinon il est effacé.
- Les protections de Windows gardent le dernier mot : un programme qu'elles refusent n'est pas lancé autrement, l'erreur est montrée.
"""
import hashlib
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import threading
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

from .commandes import SECRET, descendants
from .neural_live import paquets

NODE = "26.15.1"
UV = "0.14.0"
RUNTIMES = {
    "node": {"name": "Node.js", "version": NODE, "size": 40, "files": {
        "win-x64": (f"node-v{NODE}-win-x64.zip", "d2547f11d5f9b9d227c73ae32ce7c47ea9acfdf1fe77421268909c5e0c37de1e"),
        "win-arm64": (f"node-v{NODE}-win-arm64.zip", "41319cc1ed09ff2ec785fcc23343867d03e9479c5ebed3546a7fa50fb220729a"),
        "linux-x64": (f"node-v{NODE}-linux-x64.tar.gz", "1866b4e5a0116e006cdffd40c32980429760613406df18fa5e8900efd0a662cd"),
        "linux-arm64": (f"node-v{NODE}-linux-arm64.tar.gz", "445cbe20f8dd106dabd470c81bcb0f7758684dac81dc2b68dffcb8af6de927b5"),
        "mac-arm64": (f"node-v{NODE}-darwin-arm64.tar.gz", "61736b6519adcc3142aba5a7cffe0763cd750f96b58a27ea4c95f109d9fe6515"),
        "mac-x64": (f"node-v{NODE}-darwin-x64.tar.gz", "e03baed9ebdf74d98987bff133984d3546458ace517fe6669c6e995ff0c61a32")}, "url": f"https://nodejs.org/dist/v{NODE}/"},
    "uv": {"name": "uv", "version": UV, "size": 25, "files": {
        "win-x64": ("uv-x86_64-pc-windows-msvc.zip", "4599e5fcab7f4eb1c1524c2ead0a95f825971b5d32015cdc22477193b4b7e27f"),
        "win-arm64": ("uv-aarch64-pc-windows-msvc.zip", "8499027486706f43a068b484e8ff22cc2eafe84d9207da46de848832544ff404"),
        "linux-x64": ("uv-x86_64-unknown-linux-gnu.tar.gz", "5ef099434875a9c9178db4c6d058b829f9b0619aaf9258ee38dec848acc216b9"),
        "linux-arm64": ("uv-aarch64-unknown-linux-gnu.tar.gz", "8c02faed8eca1fba99194a9ee56c4795ff78d894bb28559cc2898257d7a88fef"),
        "mac-arm64": ("uv-aarch64-apple-darwin.tar.gz", "9f29a3f22aff771cb5695eb5e3f77e359177e6d09ea0278b0aa3928ec6b63fb1"),
        "mac-x64": ("uv-x86_64-apple-darwin.tar.gz", "07fdb9ee2c47f75a690aa112499a47795d16f4d4c6003e1fb039d129a7f75f45")}, "url": f"https://github.com/astral-sh/uv/releases/download/{UV}/"},
}
PACKAGE = {"npm": re.compile(r"(?:@[a-z0-9~-][a-z0-9._~-]*/)?[a-z0-9~-][a-z0-9._~-]*"), "pypi": re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")}
VERSION = re.compile(r"[0-9][\w.+-]{0,60}")
MAX_FILES, MAX_SIZE, MAX_FILE = 20000, 400 * 1024 * 1024, 100 * 1024 * 1024
RESERVED = re.compile(r"(?i)^(?:con|prn|aux|nul|com\d|lpt\d)(?:\..*)?$")


class Cancelled(RuntimeError):
    pass


def system():
    arm = platform.machine().lower() in ("arm64", "aarch64")
    return ("win" if os.name == "nt" else "mac" if sys.platform == "darwin" else "linux") + ("-arm64" if arm else "-x64")


def long(path):
    """Un dossier node_modules dépasse vite la limite de 260 caractères de Windows."""
    path = str(Path(path).resolve())
    return "\\\\?\\" + path if os.name == "nt" and not path.startswith("\\\\") else path


def remove(path):
    def again(func, name, _):
        try:
            os.chmod(name, stat.S_IWRITE)
            func(name)
        except OSError:
            pass
    if Path(path).exists():
        shutil.rmtree(long(path), onerror=again)


def get_json(url, timeout=25):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "Atlas-IA-Local"}), timeout=timeout) as r:
            return json.loads(r.read(60_000_000))
    except urllib.error.HTTPError as exc:
        raise ValueError("Introuvable en ligne : le nom a changé, ou la page a été retirée." if exc.code == 404 else f"Le site a répondu une erreur ({exc.code}). Réessaie plus tard.") from exc
    except (OSError, ValueError) as exc:
        raise ValueError("Impossible de lire cette page. Vérifie Internet.") from exc


def download(url, target, sha256="", say=lambda text, share=None: None, stop=lambda: False, limit=MAX_SIZE, label="Téléchargement"):
    """Télécharge vers un fichier et vérifie son empreinte. Un fichier incomplet ou différent est effacé. Renvoie l'empreinte."""
    if not url.startswith("https://"):
        raise ValueError("Adresse sécurisée (https) attendue.")
    target, digest, done, shown = Path(target), hashlib.sha256(), 0, 0.0
    site = "site:" + paquets.host(url)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Atlas-IA-Local"}), timeout=60) as r, open(target, "wb") as out:
            total = int(r.headers.get("Content-Length") or 0)
            while chunk := r.read(1 << 18):
                if stop():
                    raise Cancelled("Installation arrêtée.")
                done += len(chunk)
                if done > limit:
                    raise ValueError("Fichier trop gros : téléchargement refusé.")
                digest.update(chunk)
                out.write(chunk)
                paquets.emit("PKT", site, "s:connecteurs", "Téléchargement d'un plugin", None, len(chunk))
                if time.monotonic() - shown > 0.3:
                    shown = time.monotonic()
                    say(f"{label} : {done / 1e6:.0f} Mo" + (f" sur {total / 1e6:.0f}" if total else ""), done / total if total else None)
        if total and done != total:
            raise ValueError("Téléchargement coupé en route : recommence.")
        if sha256 and digest.hexdigest() != sha256:
            raise ValueError("L'empreinte du fichier n'est pas celle attendue : il a été refusé et effacé.")
        return digest.hexdigest()
    except urllib.error.HTTPError as exc:
        target.unlink(missing_ok=True)
        raise ValueError("Ce fichier n'existe plus en ligne." if exc.code == 404 else f"Le site a répondu une erreur ({exc.code}). Réessaie plus tard.") from exc
    except OSError as exc:
        target.unlink(missing_ok=True)
        raise ValueError(f"Téléchargement impossible. Vérifie Internet et la place libre. (Détail : {str(getattr(exc, 'reason', exc))[:160]})") from exc
    except BaseException:
        target.unlink(missing_ok=True)
        raise


def safe_name(name):
    """Chemin d'une archive, ou None s'il faut l'ignorer. Un chemin qui sort du dossier fait refuser toute l'archive."""
    raw = str(name).replace("\\", "/")
    path = PurePosixPath(raw)
    if raw.startswith("/") or re.match(r"[A-Za-z]:", raw) or ".." in path.parts or "\0" in raw:
        raise ValueError("Archive refusée : elle essaie d'écrire en dehors de son dossier.")
    if any(":" in p or RESERVED.match(p) or p != p.rstrip(" .") for p in path.parts):
        return None                                # impossible sous Windows
    return path if path.parts else None


def unzip(source, target, strip=0, inside="", limit=MAX_SIZE):
    """Extrait une archive .zip sans lien ni chemin dangereux. ``inside`` : seulement ce sous-dossier. Renvoie le nombre de fichiers."""
    target, inside, size, count = Path(target), PurePosixPath(inside or "."), 0, 0
    try:
        z = zipfile.ZipFile(source)
    except (zipfile.BadZipFile, OSError) as exc:
        raise ValueError("Ce fichier n'est pas une archive .zip lisible.") from exc
    with z:
        rows = [i for i in z.infolist() if not i.is_dir()]
        if len(rows) > MAX_FILES * 3:
            raise ValueError("Archive refusée : trop de fichiers.")
        names = [(i, safe_name(i.filename)) for i in rows]             # tout est contrôlé avant d'écrire quoi que ce soit
        for i, path in names:
            if path is None or (i.external_attr >> 16) & 0o170000 == 0o120000:
                continue
            path = PurePosixPath(*path.parts[strip:]) if len(path.parts) > strip else None
            if path is None or str(inside) != "." and inside not in path.parents:
                continue
            path = path.relative_to(inside) if str(inside) != "." else path
            count, size = count + 1, size + i.file_size
            if count > MAX_FILES or size > limit or i.file_size > MAX_FILE or i.file_size > 1_000_000 and i.file_size > 200 * max(1, i.compress_size):
                raise ValueError("Archive refusée : son contenu est démesuré.")
            out = target.joinpath(*path.parts)
            os.makedirs(long(out.parent), exist_ok=True)
            written = 0
            try:
                with z.open(i) as src, open(long(out), "wb") as dst:
                    while chunk := src.read(1 << 18):
                        written += len(chunk)
                        if written > i.file_size:
                            raise ValueError("Archive refusée : son contenu est démesuré.")
                        dst.write(chunk)
            except (zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError) as exc:
                raise ValueError("Archive abîmée ou protégée par un mot de passe.") from exc
        return count


class Tools:
    """Node.js et uv d'Atlas, et les commandes qui installent un paquet."""

    def __init__(self, home):
        self.home = Path(home) / "outils"
        self.proc, self.stopped = None, threading.Event()

    def stop(self):
        self.stopped.set()
        proc = self.proc
        if proc and proc.poll() is None:
            self._kill(proc)

    @staticmethod
    def _kill(proc):
        for p in [*descendants(proc.pid), proc]:
            try:
                p.kill()
            except Exception:
                pass

    def folder(self, what):
        return self.home / f"{what}-{RUNTIMES[what]['version']}"

    def program(self, what):
        return self.folder(what) / (("node.exe" if os.name == "nt" else "bin/node") if what == "node" else "uv.exe" if os.name == "nt" else "uv")

    def ready(self, what):
        return self.program(what).is_file()

    def status(self):
        return {k: {"name": r["name"], "version": r["version"], "size": r["size"], "ready": self.ready(k)} for k, r in RUNTIMES.items()}

    def ensure(self, what, say):
        """Télécharge l'outil s'il manque, vérifie son empreinte, puis le met en place d'un seul geste."""
        if self.ready(what):
            return self.program(what)
        row = RUNTIMES[what]
        if system() not in row["files"]:
            raise ValueError(f"{row['name']} n'existe pas pour ce type de PC.")
        name, sha = row["files"][system()]
        self.home.mkdir(parents=True, exist_ok=True)
        work = self.home / f"{what}.preparation"
        remove(work)
        work.mkdir()
        try:
            archive = work / name
            download(row["url"] + name, archive, sha, say, self.stopped.is_set, label=f"Téléchargement de {row['name']} {row['version']}")
            say(f"Mise en place de {row['name']}…", None)
            out = work / "contenu"
            if name.endswith(".zip"):
                unzip(archive, out, strip=1 if what == "node" else 0)
            else:                                                  # l'empreinte officielle vient d'être vérifiée
                with tarfile.open(archive) as t:
                    t.extractall(out, filter="tar") if hasattr(tarfile, "tar_filter") else t.extractall(out)
                inner = [p for p in out.iterdir() if p.is_dir()]
                out = inner[0] if len(inner) == 1 else out
            remove(self.folder(what))
            os.replace(out, self.folder(what))
        finally:
            remove(work)
        return self.program(what)

    def environment(self):
        env = {k: v for k, v in os.environ.items() if not SECRET.search(k) and not re.match(r"(?i)npm_config_|uv_|pip_", k)}
        cache = self.home / "cache"
        return {**env, "PATH": os.pathsep.join([str(self.program("node").parent), env.get("PATH", "")]), "UV_CACHE_DIR": str(cache / "uv"), "UV_PYTHON_INSTALL_DIR": str(self.home / "python"),
                "UV_NO_PROGRESS": "1", "NO_COLOR": "1", "npm_config_cache": str(cache / "npm")}

    def run(self, argv, cwd, timeout=900):
        """Lance une commande d'installation. Son texte ne sert qu'à expliquer un échec."""
        if self.stopped.is_set():
            raise Cancelled("Installation arrêtée.")
        kw = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}
        proc = self.proc = subprocess.Popen([str(a) for a in argv], cwd=str(cwd), env=self.environment(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **kw)
        timer = threading.Timer(timeout, self._kill, (proc,))
        timer.start()
        try:
            log = proc.communicate()[0].decode("utf-8", "replace")
        finally:
            timer.cancel()
            self.proc = None
        if self.stopped.is_set():
            raise Cancelled("Installation arrêtée.")
        if proc.returncode:
            lines = [x.strip() for x in log.splitlines() if re.search(r"(?i)err|fail|no solution|because|not found|unable|requires", x)] or log.splitlines()
            raise ValueError("L'installation a échoué. " + " ".join(lines[-4:])[-500:])
        return log

    # ------------------------------------------------------------------ paquets
    def install(self, spec, target, say):
        """Installe ``spec`` {kind: npm|pypi|source, package, version, integrity, python, before, script} dans ``target``. Renvoie {command, args, path, version, integrity}."""
        target = Path(target)
        target.mkdir(parents=True, exist_ok=True)
        return (self._npm if spec["kind"] == "npm" else self._python)(spec, target, say)

    @staticmethod
    def _checked(spec):
        name, version = str(spec.get("package", "")), str(spec.get("version", ""))
        if not PACKAGE["npm" if spec["kind"] == "npm" else "pypi"].fullmatch(name) or not VERSION.fullmatch(version):
            raise ValueError("Nom ou version de paquet incorrect.")
        return name, version

    def _npm(self, spec, target, say):
        name, version = self._checked(spec)
        node = self.ensure("node", say)
        npm = node.parent / "node_modules/npm/bin/npm-cli.js" if os.name == "nt" else node.parent.parent / "lib/node_modules/npm/bin/npm-cli.js"
        (target / "package.json").write_text('{"private": true}', encoding="utf-8")
        say(f"Installation de {name} {version}…", None)
        self.run([node, npm, "install", f"{name}@{version}", "--save-exact", "--ignore-scripts", "--omit=dev", "--no-fund", "--registry=https://registry.npmjs.org/",
                  *([f"--before={spec['before']}"] if spec.get("before") else [])], target)
        lock = json.loads((target / "package-lock.json").read_text(encoding="utf-8"))["packages"].get("node_modules/" + name, {})
        if spec.get("integrity") and lock.get("integrity") != spec["integrity"]:
            raise ValueError("L'empreinte du paquet n'est pas celle du catalogue : il a été refusé et effacé.")
        info = json.loads((target / "node_modules" / name / "package.json").read_text(encoding="utf-8"))
        bins = info.get("bin")
        bins = {name.split("/")[-1]: bins} if isinstance(bins, str) else bins or {}
        entry = bins.get(spec.get("script")) or bins.get(name.split("/")[-1]) or next(iter(bins.values()), "")
        program = (target / "node_modules" / name / entry).resolve()
        if not entry or target.resolve() not in program.parents or not program.is_file():
            raise ValueError("Ce paquet ne contient pas de programme à lancer.")
        return {"command": str(node), "args": [str(program)], "path": [str(node.parent)], "version": info.get("version", version), "integrity": lock.get("integrity", "")}

    def _python(self, spec, target, say):
        uv = self.ensure("uv", say)
        venv, seen = target / "venv", ""
        bins, exe = venv / ("Scripts" if os.name == "nt" else "bin"), ".exe" if os.name == "nt" else ""
        python = bins / ("python" + exe)
        say("Préparation de Python…", None)
        self.run([uv, "venv", "--no-project", "--python", spec.get("python") or "3.12", venv], target)
        limit = ["--exclude-newer", spec["before"]] if spec.get("before") else []
        if spec["kind"] == "source":                               # projet non publié : construit à partir de son code, à la demande de la personne
            what = [str(spec["folder"])]
            say("Construction du programme à partir de son code…", None)
        else:
            name, version = self._checked(spec)
            data = get_json(f"https://pypi.org/pypi/{name}/{version}/json")
            wheels = [u for u in data.get("urls", []) if u.get("packagetype") == "bdist_wheel" and u["filename"].endswith("-none-any.whl") and not u.get("yanked")]
            if wheels:
                w = wheels[0]
                if spec.get("integrity") and spec["integrity"] != "sha256-" + w["digests"]["sha256"]:
                    raise ValueError("L'empreinte du paquet n'est pas celle du catalogue : il a été refusé.")
                file = target / re.sub(r"[^\w.+-]", "", w["filename"])
                seen = "sha256-" + download(w["url"], file, w["digests"]["sha256"], say, self.stopped.is_set, label=f"Téléchargement de {name} {version}")
                what = [str(file)]
            elif spec.get("integrity"):
                raise ValueError("Ce paquet n'est plus en ligne sous la forme vérifiée.")
            else:
                what = [f"{name}=={version}"]
            what += ["--only-binary", ":all:"]
            say(f"Installation de {name} {version}…", None)
        self.run([uv, "pip", "install", "--python", python, "--default-index", "https://pypi.org/simple", *limit, *what], target)
        for f in target.glob("*.whl"):
            f.unlink()
        listing = "import json;from importlib.metadata import entry_points as e;print(json.dumps([[x.name,x.dist.name,x.dist.version] for x in e(group='console_scripts')]))"
        scripts = json.loads(self.run([python, "-I", "-c", listing], target).strip().splitlines()[-1])

        def plain(text):
            return re.sub(r"[-_.]+", "-", str(text).lower())
        package = plain(spec.get("package") or "")
        names = [s[0] for s in scripts if not package or plain(s[1]) == package]
        script = spec.get("script") if spec.get("script") in [s[0] for s in scripts] else next((n for n in names if plain(n) == package), "") or next((n for n in names if "mcp" in n), "") or next(iter(names), "")
        program = bins / (str(script) + exe)
        if not script or not program.is_file():
            raise ValueError("Ce paquet ne contient pas de programme à lancer.")
        return {"command": str(program), "args": [], "path": [str(self.program("node").parent)] if self.ready("node") else [], "version": next((s[2] for s in scripts if s[0] == script), spec.get("version", "")), "integrity": seen}


def python_for(rule):
    """La version de Python à préparer pour une règle comme « >=3.11,<3.15 »."""
    low = max([int(m) for m in re.findall(r">=\s*3\.(\d+)", str(rule or ""))] or [10])
    return f"3.{max(12, low)}"


def latest(kind, name, repo=""):
    """Version publiée aujourd'hui. ``repo`` : le paquet doit déclarer ce dépôt, sinon un autre auteur a pu prendre le même nom."""
    if not PACKAGE[kind].fullmatch(name):
        raise ValueError("Nom de paquet incorrect.")
    if kind == "npm":
        d = get_json("https://registry.npmjs.org/" + name.replace("/", "%2f") + "/latest")
        claims, out = json.dumps(d.get("repository") or ""), {"version": d.get("version", ""), "integrity": (d.get("dist") or {}).get("integrity", ""), "license": str(d.get("license") or "")[:40], "python": ""}
    else:
        d = get_json(f"https://pypi.org/pypi/{name}/json")
        info = d.get("info") or {}
        claims = json.dumps([info.get("project_urls"), info.get("home_page")])
        wheel = next((u for u in d.get("urls", []) if u["filename"].endswith("-none-any.whl")), None)
        out = {"version": info.get("version", ""), "integrity": "sha256-" + wheel["digests"]["sha256"] if wheel else "", "license": str(info.get("license_expression") or info.get("license") or "")[:40], "python": python_for(info.get("requires_python"))}
    if repo and not re.search(r"github\.com[/:]" + re.escape(repo) + r"(?:\.git|[\"/#]|$)", claims, re.I):
        raise LookupError("Ce paquet ne dit pas venir de ce dépôt.")
    return out
