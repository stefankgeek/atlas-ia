"""Archives (v0.34.0) : lire ZIP, RAR, 7z, TAR, GZ, BZ2 et XZ, et créer ZIP, 7z et TAR.

Python lit lui-même ZIP et TAR. Pour RAR et 7z, Atlas utilise l'outil ``tar`` livré avec Windows, puis 7-Zip ou WinRAR s'ils sont
installés. Une archive est une donnée : rien n'est lancé, et les tailles sont bornées contre les « bombes » de décompression.
Le format RAR est réservé à WinRAR : Atlas n'en crée que s'il est installé.
"""
import bz2
import io
import lzma
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import threading
import time
import zipfile
import zlib
from pathlib import Path

from .tailles import unpacked

NO_WINDOW = {"creationflags": 0x08000000} if os.name == "nt" else {}
MAX_ENTRIES = 50_000
LISTED = 5000
TIMEOUT = 600
READ_SECONDS = 1800                 # lecture des documents d'une même archive
DEPTH = 3                           # archives dans une archive
KINDS = {".zip": "ZIP", ".rar": "RAR", ".7z": "7z", ".tar": "TAR", ".gz": "GZ", ".bz2": "BZ2", ".xz": "XZ"}
TAR_ENDS = {".tar.gz": "gz", ".tgz": "gz", ".tar.bz2": "bz2", ".tbz2": "bz2", ".tar.xz": "xz", ".txz": "xz", ".tar": ""}
# Messages de tar, 7-Zip et UnRAR pour une archive protégée (« Encrypted = - » veut dire le contraire).
LOCKED = re.compile(r"(?i)encryption is not|encrypted, but|encrypted file|encrypted archive|crypto codec|passphrase|wrong password|incorrect password"
                    r"|password is incorrect|mot de passe")
VOLUME = re.compile(r"(?i)\.(part\d+\.rar|r\d\d|(?:7z|zip|rar)\.\d{3}|z\d\d)$")


class PasswordNeeded(ValueError):
    """Le fichier est protégé : l'interface demande son mot de passe."""


class ToolMissing(ValueError):
    pass


def archive_ext(name):
    """« .tar.gz », « .zip »… ou "" si ce n'est pas une archive."""
    low = str(name).lower()
    if VOLUME.search(low):
        return ".rar"
    return next((e for e in (*TAR_ENDS, *KINDS) if low.endswith(e)), "")


def kind_of(ext):
    return KINDS.get(ext, "TAR")


# 7-Zip (LGPL, avec le code unRAR) : version et empreintes SHA-256 figées. Atlas le range dans son dossier de données, sans rien ajouter à Windows.
SEVEN = "26.05"
_SEVEN = f"https://github.com/ip7z/7zip/releases/download/{SEVEN}/"
SEVEN_FILES = [{"name": "7zr.exe", "url": _SEVEN + "7zr.exe", "size": 602624, "label": "programme 7-Zip",
                "sha": "9bf582b894dfa665f852d7e9112b02290a1c303c2d95a21fcdc41ffcb03143b7"},
               {"name": "7z-x64.exe", "url": _SEVEN + "7z2605-x64.exe", "size": 1663506, "label": "programme 7-Zip",
                "sha": "fd99e86f57d8f429ef5ed045bf98315af962e2309b0f1ba87a147a44c71647d0"}]
HOME = None               # dossier de données d'Atlas, donné au démarrage


def install_7zip(data, log=print):
    """Télécharge 7-Zip et l'ouvre dans le dossier d'Atlas. Aucun droit administrateur."""
    from .pcb.kicad import fetch
    global HOME
    data = Path(data)
    work, target = data / "7zip.tmp", data / "7zip"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    try:
        log(f"Téléchargement de 7-Zip {SEVEN}…")
        for spec in SEVEN_FILES:
            fetch(spec, work / spec["name"])
        code = subprocess.run([str(work / "7zr.exe"), "x", "-y", "-o" + str(work / "7zip"), str(work / "7z-x64.exe")], stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=120, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode
        if code or not (work / "7zip" / "7z.exe").is_file():
            raise ValueError(f"7-Zip n'a pas pu être préparé (code {code}).")
        shutil.rmtree(target, ignore_errors=True)
        os.replace(work / "7zip", target)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    HOME = data
    log("7-Zip est prêt.")
    return True


def _winrar_folder():
    """WinRAR installé ailleurs que dans Program Files : Windows garde son adresse."""
    import winreg
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(hive, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\WinRAR.exe") as key:
                folder = Path(str(winreg.QueryValueEx(key, "")[0]).strip('"')).parent
            return [folder]
        except OSError:
            continue
    return []


def _tool(kind):
    """Chemin d'un outil d'archives de ce PC, ou None. Sous Windows, jamais le ``tar`` d'un autre programme."""
    if os.name == "nt":
        roots = [Path(os.environ[v]) for v in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)") if os.environ.get(v)]
        winrar = _winrar_folder()
        places = {"tar": [Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "tar.exe"], "7z": [r / "7-Zip" / "7z.exe" for r in roots] + ([Path(HOME) / "7zip" / "7z.exe"] if HOME else []),
                  "unrar": [r / "WinRAR" / "UnRAR.exe" for r in roots] + [d / "UnRAR.exe" for d in winrar], "rar": [r / "WinRAR" / "Rar.exe" for r in roots] + [d / "Rar.exe" for d in winrar]}[kind]
        return next((str(p) for p in places if p.is_file()), None)
    return next((p for n in {"tar": ("bsdtar",), "7z": ("7z", "7zz", "7za"), "unrar": ("unrar",), "rar": ("rar",)}[kind] if (p := shutil.which(n))), None)


# ---------------------------------------------------------------------------- lecture
class _Reader:
    """Accumule les fichiers lus, dans les limites. ``notes`` dit ce qui n'a pas été lu."""

    def __init__(self):
        self.files, self.total, self.cut, self.most = [], 0, "", unpacked()      # octets décompressés que ce PC peut prendre

    def add(self, name, size, load):
        """load(limite) renvoie au plus ``limite`` octets. False : il faut s'arrêter."""
        if len(self.files) >= MAX_ENTRIES:
            self.cut = f"Archive de plus de {MAX_ENTRIES} fichiers : la suite n'est pas lue."
            return False
        data = None
        if size <= self.most:
            data = load(self.most + 1)
            size = max(size, len(data))
            if len(data) > self.most:
                data = None
        self.total += size if data is None else len(data)
        self.files.append((name, size, data))
        if self.total > self.most:
            self.cut = "Archive très grosse une fois décompressée : la suite n'est pas lue."
            return False
        return True


def _read_zip(raw, password):
    r = _Reader()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = [i for i in z.infolist() if not i.is_dir()]
        if any(i.flag_bits & 1 for i in infos):
            if not password:
                raise PasswordNeeded("Cette archive est protégée par un mot de passe.")
            if any(i.compress_type == 99 for i in infos):         # chiffrement AES : absent de Python
                return None
        def load(i):
            def get(limit):
                try:
                    with z.open(i, pwd=password.encode() if password and i.flag_bits & 1 else None) as f:
                        return f.read(limit)
                except (RuntimeError, zlib.error) as exc:
                    if i.flag_bits & 1:
                        raise PasswordNeeded("Mot de passe incorrect.") from exc
                    raise ValueError("archive abîmée.") from exc
            return get
        for i in infos:
            try:
                if not r.add(i.filename, i.file_size, load(i)):
                    break
            except NotImplementedError:              # compression rare : un autre outil la lira
                return None
            except zipfile.BadZipFile as exc:
                if i.flag_bits & 1:
                    raise PasswordNeeded("Mot de passe incorrect.") from exc
                raise
    return r


def _read_tar(stream):
    r = _Reader()
    with tarfile.open(fileobj=stream, mode="r|*") as t:
        for m in t:
            if m.isfile() and not r.add(m.name.removeprefix("./"), m.size, lambda n, m=m: t.extractfile(m).read(n)):
                break
    return r


def _inflate(raw, ext):
    """Contenu d'un .gz, .bz2 ou .xz seul, borné."""
    if ext == ".gz":
        import gzip
        f = gzip.GzipFile(fileobj=io.BytesIO(raw))
    else:
        f = (bz2.BZ2File if ext == ".bz2" else lzma.LZMAFile)(io.BytesIO(raw))
    most = unpacked()
    data = f.read(most + 1)
    if len(data) > most:
        raise ValueError(f"contenu de plus de {most // 1048576} Mo une fois décompressé, trop pour la mémoire libre de ce PC.")
    return data


def _with_tar(exe, folder, name, password):
    """L'outil de Windows convertit l'archive en TAR sur sa sortie, lue ici au fil de l'eau : rien n'est écrit sur le disque."""
    command = [exe, "-c", "-f", "-", "--format", "pax"] + (["--passphrase", password] if password else []) + ["@" + name]
    with open(folder / "erreurs", "w+b") as errors:
        p = subprocess.Popen(command, cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=errors, **NO_WINDOW)
        timer = threading.Timer(TIMEOUT, p.kill)
        timer.start()
        r = None
        try:
            r = _read_tar(p.stdout)
            if not r.cut:
                p.stdout.read()
        except (tarfile.TarError, EOFError, OSError):
            pass
        finally:
            timer.cancel()
            if r is not None and r.cut:
                p.kill()
            p.stdout.close()
            code = p.wait()
        errors.seek(0)
        message = errors.read(4000).decode("utf-8", "replace")
    # Le tar de Windows 10 saute un nom illisible en rendant quand même 0 : le moindre message veut dire « lecture incomplète ».
    if r is not None and (r.cut or (code == 0 and not message.strip())):
        return r, ""
    return None, message or f"code {code}"


def _with_extractor(command, folder, partial=False):
    """Extraction dans un dossier temporaire surveillé, relu puis effacé. ``partial`` : garde ce qui a été extrait malgré des erreurs."""
    out = folder / "sortie"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir()
    with open(folder / "journal", "w+b") as log:
        p = subprocess.Popen(command, cwd=folder, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, **NO_WINDOW)
        end, cut, most = time.monotonic() + TIMEOUT, "", unpacked()
        while p.poll() is None:
            time.sleep(0.1)
            size = sum(f.lstat().st_size for f in out.rglob("*") if not f.is_dir())
            if size > most or time.monotonic() > end:
                cut = "Archive très grosse une fois décompressée : la suite n'est pas lue."
                p.kill()
                p.wait()
        log.seek(0)
        message = log.read(8000).decode("utf-8", "replace")
    if p.returncode and not cut:
        if not partial or LOCKED.search(message) or not any(f.is_file() for f in out.rglob("*")):
            return None, message or f"code {p.returncode}"
    if partial and not cut and (p.returncode or message.strip()):
        cut = "Il manque peut-être des fichiers : l'outil de Windows saute ceux dont le nom est écrit dans un autre alphabet. "\
              "Avec 7-Zip (gratuit, 7-zip.org), Atlas les lit."
    r = _Reader()
    for f in sorted(out.rglob("*")):
        if f.is_symlink() or not f.is_file():
            continue
        def load(limit, f=f):
            with open(f, "rb") as h:
                return h.read(limit)
        if not r.add(f.relative_to(out).as_posix(), f.stat().st_size, load):
            break
    r.cut = r.cut or cut
    return r, ""


def _read_with_tools(raw, ext, password):
    tar, seven, unrar = _tool("tar"), _tool("7z"), _tool("unrar") if ext == ".rar" else None
    messages = []
    with tempfile.TemporaryDirectory(prefix="atlas-archive-", ignore_cleanup_errors=True) as d:
        d = Path(d)
        name = "archive" + ext
        (d / name).write_bytes(raw)
        steps = []
        if tar:
            steps.append(lambda: _with_tar(tar, d, name, password))
        if seven:
            steps.append(lambda: _with_extractor([seven, "x", "-y", "-osortie", "-p" + (password or ""), "--", name], d))
        if unrar:
            steps.append(lambda: _with_extractor([unrar, "x", "-y", "-idq", "-p" + (password or "-"), "--", name, "sortie" + os.sep], d))
        if tar:
            # « @archive » s'arrête au premier nom écrit hors de l'alphabet de Windows ; l'extraction, elle, continue.
            steps.append(lambda: _with_extractor([tar, "-x", "-f", name, "-C", "sortie"] + (["--passphrase", password] if password else []), d, partial=True))
        for step in steps:
            try:
                r, message = step()
            except OSError as exc:
                r, message = None, str(exc)
            if r is not None:
                return r
            messages.append(message)
    if any(LOCKED.search(m) for m in messages):
        if not password:
            raise PasswordNeeded("Cette archive est protégée par un mot de passe.")
        if not seven and not unrar:
            raise ToolMissing("cette protection demande 7-Zip (gratuit, 7-zip.org), absent de ce PC.")
        raise PasswordNeeded("Mot de passe incorrect.")
    if not steps:
        raise ToolMissing("aucun outil de ce PC ne lit ce format. Installe 7-Zip (gratuit, 7-zip.org), puis réessaie.")
    if seven or unrar:
        raise ValueError("archive abîmée, incomplète ou d'un type inconnu.")
    detail = " ".join(messages[-1].split())[:200]
    raise ValueError("Windows n'a pas pu l'ouvrir : elle est protégée par un mot de passe, d'un type rare ou abîmée. "
                     f"Installe 7-Zip (gratuit, 7-zip.org), puis réessaie. Détail : {detail}")


def read_archive(name, raw, password=None):
    """([(chemin, taille, octets ou None)], remarque). Lève ValueError avec un message clair."""
    ext = archive_ext(name)
    if VOLUME.search(name):
        raise ValueError("archive en plusieurs morceaux. Extrais-la d'abord sur ton PC, puis joins les fichiers utiles.")
    try:
        if ext == ".zip":
            r = _read_zip(raw, password)
            if r is None:
                r = _read_with_tools(raw, ext, password)
        elif ext in TAR_ENDS:
            r = _read_tar(io.BytesIO(raw))
        elif ext in (".gz", ".bz2", ".xz"):
            data = _inflate(raw, ext)
            return [(Path(name).name[:-len(ext)] or "contenu", len(data), data)], ""
        else:
            r = _read_with_tools(raw, ext, password)
    except (tarfile.TarError, EOFError, zlib.error, lzma.LZMAError, zipfile.BadZipFile, OSError) as exc:
        raise ValueError("archive abîmée ou incomplète.") from exc
    return r.files, r.cut


def describe(name, raw, extract, password=None, seconds=READ_SECONDS, depth=0):
    """(type, texte) : la liste des fichiers, puis le texte de ceux qu'Atlas sait lire. ``extract(nom, octets)`` lit un document."""
    ext = archive_ext(name)
    files, cut = read_archive(name, raw, password)
    lines = ["Contenu de l'archive (rien n'est exécuté) :"]
    lines += [f"{n} ({s} octets)" for n, s, _ in files[:LISTED]]
    if len(files) > LISTED:
        lines.append(f"(… et {len(files) - LISTED} autres fichiers)")
    if cut:
        lines.append(f"({cut})")
    end, skipped, late = time.monotonic() + seconds, 0, 0
    parts = []
    for n, _, data in files:
        if not data:
            skipped += 1
            continue
        if time.monotonic() > end:
            late += 1
            continue
        try:
            inner = archive_ext(n)
            text = None if inner and depth >= DEPTH else describe(n, data, extract, None, max(1, end - time.monotonic()), depth + 1)[1] if inner else extract(n, data)
        except Exception:                       # un fichier illisible ne doit pas empêcher de lire les autres
            text = None
        if not text:
            skipped += 1
            continue
        parts.append(f"\n=== {n} ===\n{text}")
    if late:
        lines.append(f"({late} fichier(s) non lus : la lecture a pris trop de temps. Extrais l'archive et joins ceux qui comptent)")
    if skipped:
        lines.append(f"({skipped} fichier(s) sans texte lu : images, programmes, fichiers vides, trop gros ou protégés)")
    return "Archive " + kind_of(ext), "\n".join(lines + parts)


# ---------------------------------------------------------------------------- création
HEAD = re.compile(r"^={3,}\s*(.+?)\s*={3,}\s*$")


def split_members(content):
    """« === dossier/nom.ext === » puis le contenu -> [(chemin, contenu)]."""
    out = []
    for line in str(content).split("\n"):
        m = HEAD.match(line.rstrip("\r"))
        if m:
            out.append((m.group(1), []))
        elif out:
            out[-1][1].append(line)
    return [(n, re.sub(r"\A```[^\n]*\n(.*?)\n?```\s*\Z", r"\1", "\n".join(c).strip("\n"), flags=re.S)) for n, c in out]


def member_path(path, safe_name):
    """Chemin sans lettre de disque, ni « .. », ni nom réservé de Windows. « .gitignore » garde son point."""
    parts = [p for p in str(path).replace("\\", "/").replace(":", "_").split("/") if p.strip(" .")][-40:]
    clean = [("." if re.match(r"\.\w", p) else "") + safe_name(p, "fichier") for p in parts]
    if clean:                       # un premier nom en « - » ou « @ » serait pris pour une option par 7-Zip ou tar
        clean[0] = clean[0].lstrip("-@") or "fichier"
    return "/".join(clean) or "fichier.txt"


def unique(files):
    """Deux fichiers du même nom : « nom (2).ext »."""
    seen, out = set(), []
    for name, data in files:
        base, n = Path(name), 1
        while name.lower() in seen:
            n += 1
            name = base.with_name(f"{base.stem} ({n}){base.suffix}").as_posix()
        seen.add(name.lower())
        out.append((name, data))
    return out


def can_create(ext):
    return ext == ".zip" or ext in TAR_ENDS or (ext == ".7z" and bool(_tool("tar") or _tool("7z"))) or (ext == ".rar" and bool(_tool("rar")))


def make_archive(ext, files):
    """files : [(chemin, octets)] -> octets de l'archive."""
    files = unique(files)
    buf = io.BytesIO()
    if ext == ".zip":
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for name, data in files:
                z.writestr(name, data)
        return buf.getvalue()
    if ext in TAR_ENDS:
        with tarfile.open(fileobj=buf, mode="w:" + TAR_ENDS[ext]) as t:
            for name, data in files:
                info = tarfile.TarInfo(name)
                info.size, info.mtime = len(data), int(time.time())
                t.addfile(info, io.BytesIO(data))
        return buf.getvalue()
    with tempfile.TemporaryDirectory(prefix="atlas-archive-", ignore_cleanup_errors=True) as d:
        source, target = Path(d) / "source", Path(d) / ("archive" + ext)
        source.mkdir()
        for name, data in files:
            (source / name).parent.mkdir(parents=True, exist_ok=True)
            (source / name).write_bytes(data)
        tops = sorted(p.name for p in source.iterdir())
        commands = []
        if ext == ".rar" and _tool("rar"):
            commands.append([_tool("rar"), "a", "-r", "-idq", "-y", "--", str(target), *tops])
        elif ext == ".7z":
            if _tool("7z"):
                commands.append([_tool("7z"), "a", "-y", "--", str(target), *tops])
            if _tool("tar"):
                commands.append([_tool("tar"), "-c", "--format", "7zip", "-f", str(target), *tops])
        for command in commands:
            try:
                p = subprocess.run(command, cwd=source, stdin=subprocess.DEVNULL, capture_output=True, timeout=TIMEOUT, **NO_WINDOW)
            except (OSError, subprocess.TimeoutExpired):
                continue
            if p.returncode == 0 and target.is_file():
                return target.read_bytes()
            target.unlink(missing_ok=True)
    raise ValueError(f"L'archive {ext} n'a pas pu être créée sur ce PC : demande un .zip.")
