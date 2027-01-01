"""Dossiers complets dans la discussion (v0.72.0) : joindre un dossier avec ses sous-dossiers, et le rendre entier en .zip.

- La page envoie les fichiers par petits lots. Atlas en garde une copie, rangée comme sur le PC, et le texte de ceux qu'il sait lire.
- Un gros projet ne tient pas dans une IA : à chaque question, elle reçoit l'arborescence et les fichiers qui en parlent le plus.
- Pour rendre le dossier, Atlas repart de sa copie : il y met les fichiers écrits par l'IA et laisse tous les autres intacts.

Le dossier d'origine n'est jamais modifié, et rien de ce qu'il contient n'est lancé.
"""
import base64
import io
import json
import math
import re
import secrets
import shutil
import threading
import time
import zipfile
from pathlib import Path, PurePosixPath

from . import archives
from .tailles import MO, SIZES

KIND = "Dossier"
MAX_CHARS = 200_000_000              # texte gardé pour tout le dossier : au-delà, les fichiers suivants sont rangés sans être lus
SECONDS = 1800                       # lecture des documents lents (PDF, Word…) d'un même dossier
PICTURE = 200 * 1024 * 1024          # au-delà, pas de miniature du dossier
DEPOT = "depot-"
KEY_FILES = re.compile(r"(?i)^(?:readme|lisezmoi|agents|claude)(?:\.\w+)?$|^(?:package\.json|pyproject\.toml|cargo\.toml|go\.mod|default\.project\.json|project\.godot|requirements\.txt)$")
RULE = ("Pour modifier ce dossier, écris chaque fichier changé EN ENTIER dans un bloc ```fichier: suivi de son chemin exact ci-dessus. "
        "N'écris que les fichiers changés ou nouveaux : Atlas remet tous les autres et rend le dossier complet en .zip. "
        "Ne modifie pas un fichier dont tu n'as pas lu tout le contenu : dis-le et demande à la personne de le nommer.")


def _safe(path):
    from .files import safe_name
    return archives.member_path(path, safe_name)


class Folders:
    """Dépôt d'un dossier en plusieurs lots, dans le même rangement que les fichiers joints."""

    def __init__(self, files, deposits=None):
        self.deposits = deposits              # gros fichiers du dossier, arrivés en morceaux
        self.files, self.lock, self.jobs = files, threading.Lock(), {}

    def step(self, data):
        action = data.get("step")
        if action == "start":
            return self.start(str(data.get("name", "")))
        job = str(data.get("id", ""))
        if action == "add":
            return self.add(job, data.get("files"))
        if action == "finish":
            return self.finish(job, data.get("left"))
        if action == "cancel":
            return self.cancel(job)
        raise ValueError("Étape inconnue.")

    def _job(self, job):
        if job not in self.jobs:
            raise ValueError("L'envoi de ce dossier a été interrompu : joins-le de nouveau.")
        return self.jobs[job]

    def start(self, name):
        with self.lock:
            for old in self.files.dir.glob(DEPOT + "*"):               # envoi abandonné : fenêtre fermée, Atlas arrêté
                key = old.name[len(DEPOT):]
                if key not in self.jobs or time.time() - self.jobs[key]["time"] > 3600:
                    self.jobs.pop(key, None)
                    shutil.rmtree(old, ignore_errors=True)
            job = secrets.token_hex(8)
            (self.files.dir / (DEPOT + job)).mkdir()
            self.jobs[job] = {"name": _safe(name).split("/")[0], "time": time.time(), "seen": set(), "bytes": 0, "chars": 0, "spent": 0.0, "members": []}
        return {"id": job}

    def add(self, job, rows):
        if not isinstance(rows, list) or not rows:
            raise ValueError("Liste de fichiers attendue.")
        with self.lock:
            j = self._job(job)
            j["time"] = time.time()
            with zipfile.ZipFile(self.files.dir / (DEPOT + job) / "dossier.zip", "a", zipfile.ZIP_DEFLATED) as z:
                for row in rows:
                    path = _safe(row.get("path", ""))
                    depot = str(row.get("depot") or "") if self.deposits else ""
                    try:
                        raw = self.deposits.take(depot) if depot else base64.b64decode(str(row.get("data", "")), validate=True)
                    except ValueError as exc:
                        raise ValueError(f"{path} : fichier mal transmis.") from exc
                    if path.lower() in j["seen"]:
                        raise ValueError(f"{path} : deux fichiers portent ce nom.")
                    most, room = SIZES.config["nombre"], SIZES.bytes("dossier")
                    if most and len(j["seen"]) >= most or room and j["bytes"] + len(raw) > room:
                        raise ValueError("Dossier trop grand pour ton réglage : " + " et ".join(x for x in (f"{most} fichiers" if most else "", f"{room // MO} Mo" if room else "") if x)
                                         + " maximum. Change-le dans « Configuration », « Taille des fichiers ».")
                    SIZES.fits(len(raw), f"{path} : ", self.files.dir)
                    j["seen"].add(path.lower())
                    j["bytes"] += len(raw)
                    z.writestr(path, raw)
                    text = self._text(j, path, raw)
                    j["chars"] += len(text or "")
                    j["members"].append({"path": path, "size": len(raw), "text": text})
                    if depot:
                        self.deposits.drop(depot)
            return {"files": len(j["seen"])}

    @staticmethod
    def _text(j, path, raw):
        """Texte du fichier, ou None s'il n'en a pas ou n'a pas été lu."""
        from .files import _member_text
        if not raw or j["chars"] >= MAX_CHARS or j["spent"] > SECONDS:
            return None
        begin = time.monotonic()
        try:
            text = _member_text(path, raw)
        except Exception:                       # un fichier illisible ne doit pas empêcher de joindre les autres
            text = None
        j["spent"] += time.monotonic() - begin
        return text or None

    def finish(self, job, left=None):
        from .files import THUMB_NAME, thumbnail
        with self.lock:
            j = self._job(job)
            if not j["members"]:
                raise ValueError("Ce dossier ne contient aucun fichier à joindre.")
            place = self.files.dir / (DEPOT + job)
            members = sorted(j["members"], key=lambda m: m["path"].lower())
            stored = j["name"] + ".zip"
            picture = thumbnail(stored, (place / "dossier.zip").read_bytes()) if (place / "dossier.zip").stat().st_size < PICTURE else None
            if picture:
                (place / THUMB_NAME).write_bytes(picture)
            (place / "dossier.zip").replace(place / stored)
            read = sum(m["text"] is not None for m in members)
            meta = {"id": job, "name": j["name"], "stored": stored, "kind": KIND, "thumb": bool(picture), "excerpt": tree(members, 700), "size": j["bytes"],
                    "chars": j["chars"], "count": len(members), "read": read, "left": max(0, int(left or 0)), "time": time.time()}
            (place / "membres.json").write_text(json.dumps(members, ensure_ascii=False), encoding="utf-8")
            (place / "texte.txt").write_text(f"Dossier de {len(members)} fichiers :\n" + tree(members, 20000), encoding="utf-8")
            (place / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
            place.rename(self.files.dir / job)
            del self.jobs[job]
        return meta

    def cancel(self, job):
        with self.lock:
            if self.jobs.pop(job, None):
                shutil.rmtree(self.files.dir / (DEPOT + job), ignore_errors=True)
        return {"ok": True}


# ---------------------------------------------------------------------------- ce que l'IA en lit
def tree(members, room, wanted=frozenset()):
    """« dossier/ : a.py, b.py », une ligne par dossier. Trop long : les dossiers qui parlent de la demande d'abord, les autres comptés."""
    from .memory import subject
    groups = {}
    for m in members:
        folder, _, name = m["path"].rpartition("/")
        groups.setdefault(folder, []).append(name)
    lines = {f: (f + "/ : " if f else "") + ", ".join(names) for f, names in groups.items()}
    if sum(len(x) + 1 for x in lines.values()) <= room:
        return "\n".join(lines.values())
    ranked = sorted(lines, key=lambda f: (-len(wanted & subject(spaced(lines[f]))), f.count("/"), f))
    kept, left = {}, room - 60
    for f in ranked:
        short = f"{f or '.'}/ : {len(groups[f])} fichiers"
        line = lines[f] if len(lines[f]) <= max(300, left // 3) else short
        if len(line) + 1 > left:
            line = short
        if len(line) + 1 <= left:
            kept[f] = line
            left -= len(line) + 1
    missing = len(lines) - len(kept)
    return "\n".join([kept[f] for f in lines if f in kept] + ([f"(… et {missing} autres dossiers)"] if missing else []))[:room]


def spaced(path):
    """« PlayerData.server.luau » contient aussi « player » et « data »."""
    return path + " " + re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", path)


def ranking(members, query):
    """Fichiers lisibles, du plus utile à la demande au moins utile. Un fichier nommé passe devant ; un mot rare compte plus qu'un mot courant."""
    from .fidelite import plain
    from .memory import subject
    said, wanted = " " + plain(query) + " ", subject(query)
    rows = [m for m in members if m["text"]]
    if not wanted:
        return sorted(rows, key=lambda m: (not KEY_FILES.match(PurePosixPath(m["path"]).name), m["path"].count("/"), m["path"].lower()))
    # « .py » ou « .luau » est le nom de tous les fichiers : le compter ne trie rien.
    found = [(wanted & subject(spaced(m["path"])), wanted & subject(m["text"])) for m in rows]
    seen = {w: sum(w in a or w in b for a, b in found) for w in wanted}
    weight = {w: math.log(1 + len(rows) / n) if n else 0 for w, n in seen.items()}

    def score(i):
        path = PurePosixPath(rows[i]["path"])
        name, stem = plain(path.name), plain(path.name.split(".")[0])
        named = 100 if f" {name} " in said else 30 if len(stem) > 3 and f" {stem} " in said else 0
        return named + sum(3 * weight[w] for w in found[i][0]) + sum(weight[w] for w in found[i][1]) + (1 if KEY_FILES.match(path.name) else 0)
    order = sorted(range(len(rows)), key=lambda i: (-score(i), rows[i]["path"].count("/"), rows[i]["path"].lower()))
    return [rows[i] for i in order]


def block(folder, room, query=""):
    """(texte pour l'IA, remarque ou ""). Les fichiers entiers d'abord : une moitié de fichier ne se modifie pas."""
    from .memory import subject
    from .reprise import passages
    members = folder["members"]
    head = f"### Dossier {folder['name']} ({len(members)} fichiers)\n"
    rows = ranking(members, query)
    total = sum(len(m["text"]) + len(m["path"]) + 40 for m in rows)
    listing = tree(members, max(300, room if total < room // 2 else room // 4), subject(query))
    left = room - len(head) - len(listing) - len(RULE) - 200
    shown, cut = {}, []
    for m in rows:
        frame = len(m["path"]) + 40
        if len(m["text"]) + frame <= left:
            shown[m["path"]] = m["text"]
        elif left > 1500 and len(shown) < 3:                    # un gros fichier très utile : son plan et les bons passages
            shown[m["path"]] = passages(m["text"], min(left - frame, max(2500, left * 2 // 3)), query)
            cut.append(m["path"])
        else:
            continue
        left -= len(shown[m["path"]]) + frame
    parts = [f"=== {m['path']}{' (EXTRAITS, pas le fichier entier)' if m['path'] in cut else ''} ===\n{shown[m['path']]}" for m in members if m["path"] in shown]
    hidden = len(members) - len(shown)
    text = head + "ARBORESCENCE :\n" + listing + "\n\n" + RULE + "\n\n" + "\n\n".join(parts)
    if not hidden and not cut:
        return text, ""
    text += f"\n\n[{hidden} fichiers de ce dossier ne te sont pas montrés. Ne décris pas leur contenu.]" if hidden else ""
    names = [p.removeprefix(folder["name"] + "/") + (" (en partie)" if p in cut else "") for p in [m["path"] for m in rows] if p in shown]
    note = (f"Dossier {folder['name']} : l'IA a lu {len(names)} fichiers sur {len(members)} pour cette réponse"
            + (" (" + ", ".join(names[:12]) + (", …" if len(names) > 12 else "") + ")" if names else "") + ". Nomme un fichier pour qu'elle le lise.")
    return text, note


# ---------------------------------------------------------------------------- rendre le dossier complet
def _encode(content, old):
    """Garde les fins de ligne et l'alphabet du fichier d'origine : seul le texte change."""
    content = content.replace("\r\n", "\n")
    if old is None:
        return content.encode("utf-8")
    if old.endswith(b"\n") and content and not content.endswith("\n"):
        content += "\n"
    if b"\r\n" in old:
        content = content.replace("\n", "\r\n")
    if old[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return content.encode("utf-16")
    if old[:3] == b"\xef\xbb\xbf":
        return content.encode("utf-8-sig")
    try:
        old.decode("utf-8")
    except UnicodeDecodeError:
        try:
            return content.encode("cp1252")
        except UnicodeEncodeError:
            pass
    return content.encode("utf-8")


def _place(path, names, root):
    """Chemin du dossier que l'IA veut dire : exact, sans le nom du dossier, ou fin de chemin d'un seul fichier. Sinon, un nouveau fichier."""
    low = path.lower()
    for guess in (low, f"{root}/{path}".lower()):
        if guess in names:
            return names[guess], True
    ends = [p for k, p in names.items() if k.endswith("/" + low)]
    if len(ends) == 1:
        return ends[0], True
    return path if low.startswith(root.lower() + "/") else f"{root}/{path}", False


def rebuild(raw, root, written):
    """Dossier d'origine + fichiers écrits par l'IA -> (octets du .zip, bilan). written : [(chemin, contenu)], le dernier gagne.

    Un troisième élément vrai : l'IA n'a donné que le nom dans un titre. Un bloc bien plus court que l'original est alors un extrait."""
    from .files import BINARY, build
    flat = []
    for path, content, *loose in written:
        inside = archives.split_members(content) if archives.archive_ext(path) else []
        flat += [(*x, False) for x in inside] or [(path, content, bool(loose and loose[0]))]
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist()
        names = {i.filename.lower(): i.filename for i in infos}
        new, changed, added, refused, shorter = {}, [], [], [], []
        for path, content, loose in flat:
            target, known = _place(_safe(path), names, root)
            old = z.read(target) if known else None
            if loose and known and len(content.encode("utf-8")) < len(old) * .5:
                refused.append(f"{target} : ce n'est qu'un extrait, l'original est gardé.")
                continue
            ext = Path(target).suffix.lower()
            try:
                if ext in MADE or ext in BINARY or ext in REFUSED or archives.archive_ext(target):
                    data = build(target, content)[1]
                else:
                    data = _encode(content, old)
            except ValueError as exc:
                refused.append(f"{target} : {exc}")
                continue
            if not known:                               # même nom, autre casse : un seul fichier sous Windows
                target = next((p for p in new if p.lower() == target.lower()), target)
            new[target] = data
            group = changed if known else added
            if target not in group:
                group.append(target)
            if target in shorter:
                shorter.remove(target)
            if known and ext not in MADE and len(old) > 600 and len(data) < len(old) / 2:
                shorter.append(target)
        if not new:
            raise ValueError("Aucun fichier n'a pu être mis dans le dossier. " + (refused[0] if refused else ""))
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
            for i in infos:
                dst.writestr(i.filename, new.pop(i.filename) if i.filename in new else z.read(i))
            for path, data in new.items():
                dst.writestr(path, data)
    return out.getvalue(), {"changed": changed, "added": added, "refused": refused, "shorter": shorter, "count": len(infos) + len(added)}


MADE = {".docx", ".xlsx", ".pptx", ".pdf", ".odt", ".ods", ".odp", ".rtf", ".epub"}
REFUSED = {".exe", ".dll", ".msi", ".scr", ".com", ".lnk", ".doc", ".xls", ".ppt"}
