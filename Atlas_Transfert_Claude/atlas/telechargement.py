"""Téléchargements (v0.44.0) : enregistre un fichier sur ce PC, tel quel ou compressé, dans le dossier choisi.

- Dossier : Téléchargements de Windows par défaut, même s'il a été déplacé. Gardé dans ``telechargement.json``.
- Formats : 7z (format compressé par défaut) et ZIP sans logiciel en plus, RAR seulement si WinRAR est installé.
- Un fichier déjà présent n'est jamais remplacé : le nouveau s'appelle « nom (2).ext ».
"""
import base64
import io
import os
import shutil
import subprocess
import zipfile
from pathlib import Path

from . import archives
from .files import safe_name
from .installation import read, write

FILE = "telechargement.json"
FORMATS = (".7z", ".zip", ".rar")
MAX_ARCHIVE = 200 * 1024 * 1024      # tout est préparé en mémoire avant d'être compressé
MAX_BODY = 280 * 1024 * 1024         # la même taille, encodée en base64


def downloads():
    """Dossier Téléchargements de la personne. Windows permet de le déplacer sur un autre disque."""
    if os.name == "nt":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
                found = os.path.expandvars(str(winreg.QueryValueEx(key, "{374DE290-123F-4565-9164-39C4925E467B}")[0]))
            if found and Path(found).is_absolute():
                return Path(found)
        except OSError:
            pass
    return Path.home() / "Downloads"


def winzip():
    """WinZip est-il installé ? Un .zip fait par Atlas s'ouvre avec lui comme avec Windows."""
    roots = [os.environ.get(v) for v in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)")]
    return os.name == "nt" and any((Path(r) / "WinZip" / exe).is_file() for r in roots if r for exe in ("WINZIP64.EXE", "WINZIP32.EXE"))


def formats():
    return [e for e in FORMATS if archives.can_create(e)]


class Downloads:
    def __init__(self, path, files, projects):
        self.path, self.files, self.projects, self.saved = Path(path), files, projects, set()

    # ------------------------------------------------------------------ réglages
    def load(self):
        c, ready = read(self.path, FILE), formats()
        return {"folder": str(c.get("folder") or ""), "compress": c.get("compress") is True, "ask": c.get("ask") is not False,
                "format": c["format"] if c.get("format") in ready else ready[0]}

    def view(self):
        c = self.load()
        return {**c, "folder": c["folder"] or str(downloads()), "default": str(downloads()), "formats": formats(), "winzip": winzip()}

    def configure(self, data):
        new = self.load()
        for k in ("compress", "ask"):
            if k in data:
                new[k] = data[k] is True
        if "format" in data:
            if data["format"] not in formats():
                raise ValueError("Ce format n'est pas disponible sur ce PC.")
            new["format"] = data["format"]
        if "folder" in data:
            folder = self.folder(data["folder"])
            new["folder"] = "" if folder == downloads() else str(folder)
        write(self.path, FILE, new)
        return self.view()

    def folder(self, text):
        """Dossier demandé, ou Téléchargements. Un dossier absent n'est pas créé : c'est souvent une faute de frappe ou un disque débranché."""
        text = str(text or "").strip().strip('"')
        default = downloads()
        if not text or Path(text) == default:
            default.mkdir(parents=True, exist_ok=True)
            return default
        p = Path(text)
        if not p.is_absolute():
            raise ValueError("Écris le chemin complet du dossier, par exemple D:\\Mes documents.")
        if not p.is_dir():
            raise ValueError(f"Le dossier « {text} » est introuvable. Vérifie son nom, ou que son disque est branché.")
        return p

    # ------------------------------------------------------------------ enregistrement
    def save(self, data):
        """data : {"name", "data"} ou {"names", "project"} (Mes fichiers), "bundle" (ce .zip réunit plusieurs fichiers), "format" et "folder"."""
        wanted = data.get("format") or ""
        if wanted and wanted not in formats():
            raise ValueError("Seul WinRAR peut créer un fichier .rar, et il n'est pas installé sur ce PC." if wanted == ".rar"
                             else "Ce format n'est pas disponible sur ce PC.")
        base = self.folder(data.get("folder") if "folder" in data else self.load()["folder"])
        try:
            if "names" in data:
                done = self._workspace(data, wanted, base)
            else:
                done = self._sent(data, wanted, base)
        except PermissionError as exc:
            raise ValueError(f"Windows refuse l'écriture dans « {base} ». Choisis un autre dossier.") from exc
        except OSError as exc:
            raise ValueError(f"Le fichier n'a pas pu être enregistré dans « {base} » : {exc.strerror or exc}.") from exc
        self.saved.add(str(base))
        return {"folder": str(base), "paths": [str(p) for p in done], "names": [p.name for p in done]}

    def _sent(self, data, wanted, base):
        name = safe_name(data.get("name"), "fichier")
        try:
            raw = base64.b64decode(str(data.get("data", "")), validate=True)
        except ValueError as exc:
            raise ValueError("Fichier mal transmis.") from exc
        if data.get("bundle") is True:
            if wanted == ".zip":
                return [put(base, name, raw)]
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                members = archives.unique([(archives.member_path(i.filename, safe_name), z.read(i)) for i in z.infolist() if not i.is_dir()])
            stem = name.removesuffix(".zip") or "atlas"
            if not wanted and all(p.startswith(stem + "/") for p, _ in members):       # pas de « ORION » dans « ORION »
                members = [(p[len(stem) + 1:], data) for p, data in members]
            return [pack(base, stem, members, wanted)] if wanted else [spread(base, stem, members)]
        if not wanted or archives.archive_ext(name):          # une archive est déjà compressée
            return [put(base, name, raw)]
        return [pack(base, Path(name).stem, [(name, raw)], wanted)]

    def _workspace(self, data, wanted, base):
        names = data["names"]
        if not isinstance(names, list) or not names or len(names) > 500:
            raise ValueError("Choisis au moins un fichier.")
        source = self.projects.folder(self.projects.get(int(data["project"]))) if data.get("project") else self.files.work
        rows = [Path(source) / safe_name(n) for n in dict.fromkeys(map(str, names))]
        for p in rows:
            if not p.is_file():
                raise ValueError(f"« {p.name} » n'est plus dans Mes fichiers.")
        if not wanted or (len(rows) == 1 and archives.archive_ext(rows[0].name)):
            return [copy(p, base) for p in rows]
        if sum(p.stat().st_size for p in rows) > MAX_ARCHIVE:
            raise ValueError(f"Plus de {MAX_ARCHIVE // 1048576} Mo à compresser : télécharge ces fichiers au format normal, ou en plusieurs fois.")
        return [pack(base, rows[0].stem if len(rows) == 1 else "Mes fichiers", [(p.name, p.read_bytes()) for p in rows], wanted)]

    def reveal(self, folder):
        """Ouvre dans l'Explorateur un dossier où Atlas vient d'enregistrer quelque chose, et aucun autre."""
        if str(folder) not in self.saved or not Path(folder).is_dir():
            raise ValueError("Ce dossier n'est plus disponible.")
        if os.name == "nt":
            os.startfile(folder)       # noqa: S606 - dossier choisi par la personne
        else:
            subprocess.Popen(["xdg-open", folder], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **archives.NO_WINDOW)
        return {"ok": True}


def free(base, name, folder=False):
    """« nom.ext », « nom (2).ext », « nom (3).ext »… dans l'ordre."""
    ext = "" if folder else archives.archive_ext(name) or Path(name).suffix
    stem = name[:len(name) - len(ext)]
    yield Path(base) / name
    for n in range(2, 10000):
        yield Path(base) / f"{stem} ({n}){ext}"
    raise ValueError(f"Trop de fichiers s'appellent déjà « {name} » dans ce dossier.")


def _write(base, name, fill):
    for target in free(base, name):
        try:
            f = open(target, "xb")         # jamais par-dessus un fichier existant
        except FileExistsError:
            continue
        try:
            with f:
                fill(f)
        except BaseException:
            target.unlink(missing_ok=True)
            raise
        return target


def put(base, name, raw):
    return _write(base, name, lambda f: f.write(raw))


def pack(base, stem, members, ext):
    return put(base, safe_name(stem, "atlas") + ext, archives.make_archive(ext, members))


def copy(source, base):
    with open(source, "rb") as s:
        return _write(base, source.name, lambda f: shutil.copyfileobj(s, f, 1 << 20))


def spread(base, name, members):
    """Plusieurs fichiers non compressés : un nouveau dossier à leur nom."""
    for target in free(base, safe_name(name, "atlas"), folder=True):
        try:
            target.mkdir()
        except FileExistsError:
            continue
        try:
            for path, raw in members:
                (target / path).parent.mkdir(parents=True, exist_ok=True)
                (target / path).write_bytes(raw)
        except BaseException:
            shutil.rmtree(target, ignore_errors=True)
            raise
        return target
