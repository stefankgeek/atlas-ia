"""Lire n'importe quel fichier (v0.88.0) : le contenu décide, pas l'extension.

1. ``sniff`` reconnaît le vrai type d'après les premiers octets : un PDF nommé « .xyz » reste un PDF.
2. ``special`` lit les formats sans bibliothèque : e-mails, bases SQLite, listes de propriétés Apple, sons et vidéos (avec la dictée).
3. ``unknown`` prend le reste : nature probable, puis tous les textes lisibles trouvés dans le fichier. Ce qui n'est pas compris est dit.

Rien n'est lancé : un programme est lu comme une suite d'octets.
"""
import collections
import io
import math
import os
import re
import sqlite3
import tempfile
import zipfile
from pathlib import Path

OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
SOUND = {".mp3", ".wav", ".ogg", ".oga", ".opus", ".flac", ".m4a", ".aac", ".wma", ".aiff", ".amr"}
MOVIE = {".mp4", ".m4v", ".mov", ".mkv", ".webm", ".avi", ".wmv", ".flv", ".mpg", ".mpeg", ".3gp"}
SPECIAL = SOUND | MOVIE | {".sqlite", ".plist", ".msg", ".eml", ".mbox", ".mht", ".mhtml"}
FOUND = "TEXTES LISIBLES :"
STRINGS = 4_000_000                  # caractères lisibles gardés d'un fichier inconnu
# (début du fichier, ce que c'est, extension que les autres lecteurs d'Atlas connaissent ou "")
MAGIC = [(b"%PDF", "PDF", ".pdf"), (b"{\\rtf", "RTF", ".rtf"), (b"\x89PNG\r\n", "image PNG", ".png"), (b"\xff\xd8\xff", "image JPEG", ".jpg"),
         (b"GIF8", "image GIF", ".gif"), (b"II*\0", "image TIFF", ".tif"), (b"MM\0*", "image TIFF", ".tif"),
         (b"Rar!\x1a\x07", "archive RAR", ".rar"), (b"7z\xbc\xaf\x27\x1c", "archive 7z", ".7z"), (b"\x1f\x8b\x08", "fichier compressé GZ", ".gz"),
         (b"BZh", "fichier compressé BZ2", ".bz2"), (b"\xfd7zXZ\0", "fichier compressé XZ", ".xz"),
         (b"SQLite format 3\0", "base de données SQLite", ".sqlite"), (b"bplist00", "liste de propriétés Apple", ".plist"),
         (b"ID3", "son MP3", ".mp3"), (b"\xff\xfb", "son MP3", ".mp3"), (b"fLaC", "son FLAC", ".flac"), (b"OggS", "son Ogg", ".ogg"), (b"\x1aE\xdf\xa3", "vidéo Matroska ou WebM", ".webm"),
         (b"MZ", "programme Windows", ""), (b"\x7fELF", "programme Linux", ""), (b"\xca\xfe\xba\xbe", "programme Java ou Mac", ""), (b"\0asm", "programme WebAssembly", ""),
         (b"GGUF", "modèle d'IA GGUF", ""), (b"8BPS", "image Photoshop", ".psd"), (b"glTF", "objet 3D glTF", ""), (b"Kaydara FBX", "objet 3D FBX", ""), (b"AC10", "dessin AutoCAD DWG", ""),
         (b"\0\1\0\0\0", "police de caractères", ""), (b"OTTO", "police de caractères", ""), (b"wOF", "police de caractères web", ""),
         (b"PAR1", "table Parquet", ""), (b"\x89HDF", "données HDF5", ""), (b"\x93NUMPY", "tableau NumPy", ""), (b"!BDN", "boîte Outlook PST", ""),
         (b"\x28\xb5\x2f\xfd", "fichier compressé Zstandard", ""), (b"Salted__", "fichier chiffré par OpenSSL", ""), (b"LUKS", "disque chiffré", ""), (b"-----BEGIN PGP MESSAGE", "message chiffré PGP", "")]


def _zip_type(raw):
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names = set(z.namelist())
            mime = z.read("mimetype")[:100].decode("ascii", "replace").strip() if "mimetype" in names else ""
    except (zipfile.BadZipFile, KeyError, OSError, RuntimeError, NotImplementedError):
        return "archive ZIP", ".zip"
    for start, label, ext in (("word/document.xml", "document Word", ".docx"), ("xl/workbook.xml", "classeur Excel", ".xlsx"), ("ppt/presentation.xml", "présentation PowerPoint", ".pptx")):
        if start in names:
            return label, ext
    for end, label, ext in (("opendocument.text", "document LibreOffice", ".odt"), ("opendocument.spreadsheet", "classeur LibreOffice", ".ods"), ("opendocument.presentation", "présentation LibreOffice", ".odp"), ("epub+zip", "livre EPUB", ".epub")):
        if mime.endswith(end):
            return label, ext
    return "archive ZIP", ".zip"


def sniff(raw):
    """(ce que c'est, extension d'un lecteur d'Atlas ou ""), ou ("", "") si le début ne dit rien."""
    if raw[:4] == b"PK\x03\x04":
        return _zip_type(raw)
    if raw[:8] == OLE:
        names = {"WordDocument": ("ancien document Word", ".doc"), "Workbook": ("ancien classeur Excel", ".xls"), "PowerPoint Document": ("ancienne présentation PowerPoint", ".ppt"), "__properties_version1.0": ("e-mail Outlook", ".msg")}
        return next((v for k, v in names.items() if k.encode("utf-16-le") in raw), ("document composé de Microsoft", ""))
    if raw[:4] == b"RIFF" and len(raw) > 12:
        return {b"WAVE": ("son WAV", ".wav"), b"WEBP": ("image WebP", ".webp"), b"AVI ": ("vidéo AVI", ".avi")}.get(raw[8:12], ("conteneur RIFF", ""))
    if raw[4:8] == b"ftyp":
        brand = raw[8:12]
        return ("image AVIF ou HEIC", ".avif") if brand in (b"avif", b"heic", b"heix", b"mif1") else ("son M4A", ".m4a") if brand == b"M4A " else ("vidéo MP4", ".mp4")
    if raw[:2] == b"BM" and len(raw) > 6 and int.from_bytes(raw[2:6], "little") == len(raw):
        return "image BMP", ".bmp"
    if raw[257:262] == b"ustar":
        return "archive TAR", ".tar"
    return next(((label, ext) for start, label, ext in MAGIC if raw.startswith(start)), ("", ""))


# ---------------------------------------------------------------------------- e-mails
def _html(source):
    from .files import HTMLText
    p = HTMLText()
    p.feed(source)
    return p.result()


def _message(m, read, depth=0):
    """Texte d'un message, pièces jointes comprises. ``read(nom, octets)`` lit une pièce."""
    out = [f"{label} : {m[key]}" for key, label in (("Subject", "Objet"), ("From", "De"), ("To", "À"), ("Cc", "Copie"), ("Date", "Date")) if m[key]]
    body = m.get_body(("plain", "html"))
    if body is not None:
        text = body.get_content()
        out += ["", _html(text) if body.get_content_subtype() == "html" else text.strip()]
    for part in m.iter_attachments():
        name = part.get_filename() or "pièce jointe"
        content = part.get_content()
        if hasattr(content, "iter_attachments"):
            text = _message(content, read, depth + 1) if depth < 5 else ""
        else:
            text = read(name, content.encode("utf-8") if isinstance(content, str) else content)
        out.append(f"\n=== Pièce jointe : {name} ===\n{text or '(pas de texte lisible)'}")
    return "\n".join(out)


def read_eml(raw, read):
    from email import message_from_bytes, policy
    return _message(message_from_bytes(raw, policy=policy.default), read)


def read_mbox(raw, read):
    parts = re.split(rb"(?m)^From [^\n]*\n", raw)
    return "\n\n".join(f"## Message {i}\n{read_eml(p, read)}" for i, p in enumerate((p for p in parts if p.strip()), 1))


def read_msg(raw, read):
    """E-mail d'Outlook : ses textes sont des flux nommés par leur numéro."""
    from xlrd.compdoc import CompDoc
    box = CompDoc(raw, logfile=io.StringIO())

    def stream(name):
        mem, base, size = box.locate_named_stream(name)
        return bytes(mem[base:base + size]) if mem is not None and size else b""

    def text(where, code):
        return stream(f"{where}__substg1.0_{code}001F").decode("utf-16-le", "replace") or stream(f"{where}__substg1.0_{code}001E").decode("cp1252", "replace")
    out = [f"{label} : {v}" for code, label in (("0037", "Objet"), ("0C1A", "De"), ("0E04", "À"), ("0E03", "Copie")) if (v := text("", code).strip("\0 "))]
    body = text("", "1000") or _html(stream("__substg1.0_10130102").decode("utf-8", "replace"))
    out += ["", body.strip()]
    for i in range(1000):
        where = f"__attach_version1.0_#{i:08X}/"
        name = text(where, "3707") or text(where, "3704")
        data = stream(where + "__substg1.0_37010102")
        if not name and not data:
            break
        out.append(f"\n=== Pièce jointe : {name or 'sans nom'} ===\n{(read(name, data) if data else '') or '(pas de texte lisible)'}")
    return "\n".join(out)


# ---------------------------------------------------------------------------- bases, listes, sons
def read_sqlite(raw):
    """Toutes les tables, ligne par ligne. La base est ouverte en lecture seule, dans une copie."""
    def shown(v):
        return "" if v is None else f"<{len(v)} octets>" if isinstance(v, bytes) else str(v).replace("\n", " ")
    fd, path = tempfile.mkstemp(suffix=".sqlite")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
        base = sqlite3.connect(Path(path).as_uri() + "?mode=ro&immutable=1", uri=True)
        try:
            base.text_factory = lambda b: b.decode("utf-8", "replace")
            out = []
            for name, kind in base.execute("SELECT name,type FROM sqlite_master WHERE type IN ('table','view') ORDER BY name").fetchall():
                try:
                    rows = base.execute('SELECT * FROM "' + name.replace('"', '""') + '"') if kind == "table" else None
                    out.append(f"## {'Table' if rows else 'Vue'} {name}")
                    if rows:
                        out.append(";".join(c[0] for c in rows.description))
                        out += [";".join(map(shown, r)) for r in rows]
                except sqlite3.Error as exc:
                    out.append(f"(table non lue : {exc})")
            return "\n".join(out)
        except sqlite3.DatabaseError as exc:
            raise ValueError("base abîmée ou chiffrée") from exc
        finally:
            base.close()
    finally:
        os.remove(path)


def read_plist(raw):
    import json
    import plistlib
    return json.dumps(plistlib.loads(raw), ensure_ascii=False, indent=1, default=lambda v: f"<{len(v)} octets>" if isinstance(v, bytes) else str(v))


def read_sound(raw, ext):
    """(texte prononcé, remarque)."""
    from . import voice
    if not voice.available():
        return "", "Pour que les paroles soient écrites, installe la dictée dans « Vérifier & réparer », puis joins de nouveau ce fichier."
    ram = None
    try:
        import psutil
        ram = psutil.virtual_memory().total / 1024 ** 3
    except Exception:
        pass
    try:
        said = voice.transcribe(raw, ext, ram, limit=None)["text"]
    except Exception as exc:                 # format rare, piste absente…
        return "", f"Les paroles n'ont pas pu être écrites ({str(exc)[:150] or type(exc).__name__})."
    return said, "" if said else "Aucune parole reconnue."


# ---------------------------------------------------------------------------- tout le reste
def entropy(raw):
    """0 : un seul octet répété. 8 : hasard parfait, donc compressé ou chiffré."""
    step = max(1, len(raw) // 1_000_000)
    counts = collections.Counter(raw[::step])
    total = sum(counts.values())
    return -sum(n / total * math.log2(n / total) for n in counts.values()) if total else 0.0


def strings(raw, least=5):
    """Textes lisibles d'un fichier binaire, dans l'ordre, en UTF-8 ou sur deux octets. Renvoie (texte, tout est là ?)."""
    old = raw[:8] == OLE                         # anciens documents de Microsoft : accents sur un octet
    wide = rb"(?:[\x20-\x7e\xa0-\xff\t]\x00){%d,}" % least
    plain = rb"[\x20-\x7e\t\xa0-\xff\x91-\x97\x9c]{%d,}" % least if old else rb"(?:[\x20-\x7e\t]|[\xc3-\xc5][\x80-\xbf]|\xe2\x80[\x80-\xbf]){%d,}" % least
    seen, out, size = set(), [], 0
    for m in re.finditer(wide + b"|" + plain, raw):
        b = m.group()
        text = (b.decode("utf-16-le", "replace") if b[1:2] == b"\0" else b.decode("cp1252" if old else "utf-8", "replace")).strip()
        if len(text) < least or text in seen or not re.search(r"[^\W\d_]{3}", text):
            continue
        seen.add(text)
        out.append(text)
        size += len(text) + 1
        if size > STRINGS:
            return "\n".join(out), False
    return "\n".join(out), True


def unknown(name, raw, label="", why=""):
    """(type, texte, remarque) pour un fichier qu'aucun lecteur ne comprend."""
    ext = Path(name).suffix.lower()
    chaos = entropy(raw)
    closed = chaos > 7.9 and len(raw) > 2000
    found, whole = strings(raw, 10 if closed else 5)
    head = [f"FORMAT NON RECONNU : {name} ({ext or 'sans extension'}), {len(raw)} octets." if not label else f"{label[0].upper() + label[1:]} : {name}, {len(raw)} octets."]
    if why:
        head.append("Lecture normale impossible : " + why)
    if closed:
        head.append("Son contenu ressemble à du hasard : il est compressé ou chiffré.")
    head.append("Début du fichier (hexadécimal) : " + raw[:64].hex(" "))
    head.append("Atlas ne connaît pas la structure de ce fichier. Il en a tiré les textes lisibles ci-dessous, sans pouvoir dire ce que signifie le reste. Ne devine pas ce qui manque."
                if found else "Aucun texte lisible à l'intérieur. Dis-le, et ne devine pas son contenu.")
    if not whole:
        head.append(f"Seuls les {STRINGS // 1_000_000} premiers millions de caractères lisibles sont gardés.")
    note = f"{name} : " + (label or "format inconnu") + (", sans doute compressé ou chiffré" if closed else "") + ". " + (why.rstrip(". ") + ". " if why else "") + (
        "Atlas en a tiré les textes lisibles, pas tout le reste." if found else "Atlas n'y trouve aucun texte lisible.")
    return label[0].upper() + label[1:] if label else "Inconnu", "\n".join(head) + ("\n\n" + FOUND + "\n" + found if found else ""), note


def special(name, raw, ext, label, read, inside=False, plain=False):
    """(type, texte, remarque) pour les formats lus ici, sinon None. ``plain`` : du code ou du texte, qui peut citer un e-mail sans en être un."""
    head = raw[:3000]
    if ext == ".msg" and raw[:8] == OLE:
        return "E-mail", read_msg(raw, read), ""
    if ext == ".mbox" or not plain and head.startswith(b"From ") and re.search(rb"(?m)^(?:Subject|Received|Message-ID): ", head):
        return "E-mails", read_mbox(raw, read), ""
    if ext in (".eml", ".mht", ".mhtml") or not plain and len(re.findall(rb"(?mi)^(?:From|To|Subject|Date|Message-ID|MIME-Version|Received): ", head)) >= 4:
        return "E-mail", read_eml(raw, read), ""
    if ext == ".sqlite" or raw.startswith(b"SQLite format 3\0"):
        return "Base SQLite", read_sqlite(raw), ""
    if ext == ".plist":
        return "PLIST", read_plist(raw), ""
    if ext in SOUND | MOVIE and (label or b"\0" in raw[:4096]):
        kind = "Vidéo" if ext in MOVIE else "Son"
        said, note = ("", "Dans un dossier ou une archive, les sons ne sont pas écoutés : joins ce fichier seul.") if inside else read_sound(raw, ext)
        text = f"{kind} : {name}, {len(raw)} octets." + ("\nLes images de la vidéo ne sont pas regardées." if kind == "Vidéo" else "") \
            + ("\nParoles écrites sur ce PC (erreurs possibles) :\n" + said if said else "\n" + note)
        return kind, text, f"{name} : {note}" if note else f"{name} : seules les paroles sont lues, pas les images." if kind == "Vidéo" else ""
    return None
