"""Rétro-ingénierie : lecture d'un fichier sans jamais le lancer. Aucune donnée extraite n'est exécutée ni envoyée.

Les formats sont lus à la main avec des bornes : un fichier abîmé ou piégé donne une analyse partielle, pas une erreur.
"""
import datetime
import hashlib
import io
import math
import re
import struct
import zipfile

from ..online import find_secret

MAX_STRINGS = 300
MACHINES = {0x14C: "x86 (32 bits)", 0x8664: "x86-64 (64 bits)", 0xAA64: "ARM64", 0x1C0: "ARM"}
ELF_MACHINES = {3: "x86 (32 bits)", 62: "x86-64 (64 bits)", 183: "ARM64", 40: "ARM", 243: "RISC-V"}
# Ce que des fonctions Windows permettent : un indice à comprendre, pas une preuve de malveillance.
ABILITIES = [
    ("Écrire dans un autre programme", ("WriteProcessMemory", "CreateRemoteThread", "VirtualAllocEx", "QueueUserAPC")),
    ("Surveiller le clavier ou l'écran", ("SetWindowsHookEx", "GetAsyncKeyState", "BitBlt")),
    ("Lancer d'autres programmes", ("CreateProcess", "ShellExecute", "WinExec")),
    ("Utiliser Internet", ("InternetOpen", "WinHttpOpen", "URLDownloadToFile", "WSAStartup")),
    ("Modifier le registre Windows", ("RegSetValue", "RegCreateKey")),
    ("Chiffrer des données", ("CryptEncrypt", "BCryptEncrypt")),
    ("Repérer un débogueur", ("IsDebuggerPresent", "CheckRemoteDebuggerPresent", "NtQueryInformationProcess")),
]
INTERESTING = [("Adresses web", re.compile(r"https?://[^\s\"'<>\\]{4,200}")), ("Registre Windows", re.compile(r"(?:HKEY_[A-Z_]+|SOFTWARE)\\[^\s\"]{3,150}", re.I)),
               ("Chemins", re.compile(r"(?:[A-Za-z]:\\[^\"<>|*?\r\n]{3,150}|/(?:etc|usr|home|var|tmp)/[\w./-]{2,150})")),
               ("Bibliothèques", re.compile(r"\b[\w.+-]{1,60}\.(?:dll|so(?:\.\d+)*)\b", re.I))]


def entropy(data):
    if not data:
        return 0.0
    n = len(data)
    return -sum(c / n * math.log2(c / n) for c in (data.count(bytes([b])) for b in range(256)) if c)


def strings(data):
    found = [m.decode("ascii") for m in re.findall(rb"[\x20-\x7e]{6,400}", data)[:200000]]
    found += [m.decode("utf-16-le") for m in re.findall(rb"(?:[\x20-\x7e]\x00){6,400}", data)[:50000]]
    return list(dict.fromkeys(found))


def finding(level, title, detail, advice="", where=""):
    return {"level": level, "title": title, "detail": detail, "advice": advice, "where": where}


def _cstring(data, at, size=200):
    if not 0 <= at < len(data):
        return ""
    end = data.find(b"\0", at, at + size)
    return data[at:end if end >= 0 else at + size].decode("ascii", "replace")


def _sections_findings(sections):
    return [finding("moyen", f"Section {n or '(sans nom)'} compressée ou chiffrée", f"Son contenu ressemble à du hasard ({e:.1f} sur 8).",
                    "Fréquent avec un installateur ou un programme compressé. Compare l'empreinte avec celle du site officiel.")
            for n, size, e in sections if e > 7.2 and size > 4096][:5]


def pe(data):
    facts, found = [], []
    at = struct.unpack_from("<I", data, 0x3C)[0]
    if data[at:at + 4] != b"PE\0\0":
        return None
    machine, count, stamp, _, _, opt_size, _ = struct.unpack_from("<HHIIIHH", data, at + 4)
    opt = at + 24
    plus = struct.unpack_from("<H", data, opt)[0] == 0x20B
    entry = struct.unpack_from("<I", data, opt + 16)[0]
    base = struct.unpack_from("<Q", data, opt + 24)[0] if plus else struct.unpack_from("<I", data, opt + 28)[0]
    subsystem, flags = struct.unpack_from("<HH", data, opt + 68)
    dirs = opt + (112 if plus else 96)
    sections, table = [], []
    for i in range(min(count, 96)):
        row = opt + opt_size + 40 * i
        name = data[row:row + 8].rstrip(b"\0").decode("ascii", "replace")
        vsize, rva, size, raw = struct.unpack_from("<IIII", data, row + 8)
        table.append((rva, max(vsize, size), raw))
        sections.append((name, size, entropy(data[raw:raw + min(size, 4_000_000)])))

    def offset(rva):
        return next((raw + rva - a for a, size, raw in table if a <= rva < a + size), -1)
    imports, functions = {}, []
    row = offset(struct.unpack_from("<I", data, dirs + 8)[0])
    for _ in range(300):
        if row < 0 or row + 20 > len(data):
            break
        lookup, _, _, name, first = struct.unpack_from("<IIIII", data, row)
        if not name:
            break
        names, thunk, width = [], offset(lookup or first), 8 if plus else 4
        for k in range(2000):
            if thunk < 0 or thunk + (k + 1) * width > len(data):
                break
            value = int.from_bytes(data[thunk + k * width:thunk + (k + 1) * width], "little")
            if not value:
                break
            if not value >> (width * 8 - 1):
                names.append(_cstring(data, offset(value & 0x7FFFFFFF) + 2))
        imports[_cstring(data, offset(name))] = [n for n in names if n]
        functions += names
        row += 20
    signed = struct.unpack_from("<I", data, dirs + 36)[0] > 0
    facts += [("Type", "Programme ou bibliothèque Windows (PE)"), ("Processeur", MACHINES.get(machine, hex(machine))),
              ("Genre", {2: "Fenêtre", 3: "Console", 1: "Pilote"}.get(subsystem, str(subsystem))), ("Adresse d'entrée", hex(base + entry)),
              ("Sections", " · ".join(f"{n} {e:.1f}/8" for n, _, e in sections)[:600])]
    try:
        facts.append(("Date inscrite", datetime.datetime.fromtimestamp(stamp, datetime.timezone.utc).strftime("%d/%m/%Y") + " (peut être fausse)"))
    except (ValueError, OSError, OverflowError):
        pass
    for bit, title in ((0x40, "adresses aléatoires (ASLR)"), (0x100, "mémoire non exécutable (DEP)")):
        if not flags & bit:
            found.append(finding("moyen", "Protection absente : " + title, "Le programme n'active pas cette protection de Windows contre l'exploitation de bugs.",
                                 "Si c'est ton programme : active l'option dans ton compilateur (/DYNAMICBASE, /NXCOMPAT)."))
    if not signed:
        found.append(finding("info", "Pas de signature numérique", "Rien ne prouve qui a fabriqué ce fichier.", "Télécharge-le seulement depuis le site officiel."))
    for title, names in ABILITIES:
        hits = [f for f in functions if f.startswith(names)]
        if hits:
            found.append(finding("info", "Capacité : " + title, "Fonctions importées : " + ", ".join(dict.fromkeys(hits))[:300],
                                 "Normal pour certains logiciels. À rapprocher de ce que le programme est censé faire."))
    lists = [("Fonctions importées", [f"{lib} : {', '.join(n)[:400]}" for lib, n in imports.items()][:80])]
    return facts, found + _sections_findings(sections), lists, base + entry


def elf(data):
    wide, order = data[4] == 2, "<" if data[5] == 1 else ">"
    kind, machine = struct.unpack_from(order + "HH", data, 16)
    entry, _, shoff = struct.unpack_from(order + ("QQQ" if wide else "III"), data, 24)
    size, count, names = struct.unpack_from(order + "HHH", data, 58 if wide else 46)
    rows, sections = [], []
    for i in range(min(count, 200)):
        row = shoff + i * size
        name, _ = struct.unpack_from(order + "II", data, row)
        off, length = struct.unpack_from(order + ("QQ" if wide else "II"), data, row + (24 if wide else 16))
        rows.append((name, off, length))
    for name, off, length in rows:
        sections.append((_cstring(data, rows[names][1] + name) if names < len(rows) else "", length, entropy(data[off:off + min(length, 4_000_000)])))
    labels = [s[0] for s in sections]
    facts = [("Type", {2: "Programme Linux (ELF)", 3: "Programme ou bibliothèque Linux (ELF)"}.get(kind, "Fichier ELF")),
             ("Processeur", ELF_MACHINES.get(machine, str(machine))), ("Adresse d'entrée", hex(entry)),
             ("Symboles", "présents" if ".symtab" in labels else "retirés"), ("Sections", " · ".join(f"{n} {e:.1f}/8" for n, _, e in sections if n)[:600])]
    found = [] if kind == 3 else [finding("info", "Adresses fixes en mémoire", "Le programme n'est pas compilé avec des adresses aléatoires (PIE).",
                                          "Si c'est ton programme : compile avec -fPIE -pie.")]
    return facts, found + _sections_findings(sections), [], entry


def archive(data):
    facts, found, lists = [], [], []
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        rows = z.infolist()
        names = [i.filename for i in rows]
        android = "AndroidManifest.xml" in names
        office = any(n.startswith(("word/", "xl/", "ppt/")) for n in names)
        facts += [("Type", "Application Android (APK)" if android else "Document Office" if office else "Archive Java (JAR)" if "META-INF/MANIFEST.MF" in names else "Archive ZIP"),
                  ("Fichiers", str(len(rows))), ("Taille une fois ouvert", f"{sum(i.file_size for i in rows) / 1e6:.1f} Mo")]
        lists.append(("Contenu", [f"{i.filename} ({i.file_size} octets)" for i in rows[:200]]))
        if any(n.endswith("vbaProject.bin") for n in names):
            found.append(finding("moyen", "Macros présentes", "Ce document contient du code qui peut s'exécuter.", "N'active les macros que si tu connais l'auteur."))
        if any(n.startswith("/") or ".." in n.replace("\\", "/").split("/") for n in names):
            found.append(finding("eleve", "Chemins piégés", "Un fichier essaie de sortir du dossier à l'extraction.", "N'extrais pas cette archive."))
        if sum(i.file_size for i in rows) > 200 * max(1, len(data)):
            found.append(finding("eleve", "Archive démesurée", "Elle devient énorme une fois ouverte.", "Ne l'extrais pas : elle peut remplir le disque."))
        if android and z.getinfo("AndroidManifest.xml").file_size < 5_000_000:
            raw = z.read("AndroidManifest.xml")
            text = raw.decode("utf-16-le", "ignore") + raw.decode("latin-1") + raw[1:].decode("utf-16-le", "ignore")
            rights = sorted(set(re.findall(r"android\.permission\.([A-Z_]{3,60})", text)))
            lists.append(("Autorisations demandées", rights))
            risky = [r for r in rights if re.search("SMS|CONTACTS|LOCATION|RECORD_AUDIO|CAMERA|CALL_LOG|ACCESSIBILITY|INSTALL_PACKAGES|ALERT_WINDOW", r)]
            if risky:
                found.append(finding("moyen", "Autorisations sensibles", ", ".join(risky), "Demande-toi si l'application en a vraiment besoin."))
    return facts, found, lists, None


def pdf(data):
    found = []
    for mark, title in ((rb"/(?:JavaScript|JS)\b", "Code JavaScript dans le PDF"), (rb"/Launch\b", "Lancement d'un programme"), (rb"/EmbeddedFile\b", "Fichier caché dans le PDF"),
                        (rb"/OpenAction\b", "Action à l'ouverture")):
        n = len(re.findall(mark, data))
        if n:
            found.append(finding("moyen" if b"Open" not in mark else "info", title, f"Vu {n} fois.", "Ouvre-le dans un lecteur à jour, ou dans le navigateur."))
    return [("Type", "Document PDF"), ("Pages (estimation)", str(len(re.findall(rb"/Type\s*/Page\b", data))))], found, [], None


def analyse(name, data):
    """(rapport, adresse d'entrée ou None). ``name`` sert seulement à l'affichage."""
    reader, label = None, "Inconnu"
    if data[:2] == b"MZ":
        reader = pe
    elif data[:4] == b"\x7fELF":
        reader = elf
    elif data[:4] == b"PK\x03\x04":
        reader = archive
    elif data[:5] == b"%PDF-":
        reader = pdf
    elif data[:4] in (b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe"):
        label = "Programme macOS ou classe Java"
    elif b"\0" not in data[:4096]:
        label = "Texte ou script"
    result = None
    if reader:
        try:
            result = reader(data)
        except (struct.error, IndexError, ValueError, KeyError, RuntimeError, NotImplementedError, zipfile.BadZipFile, OSError):
            label = "Format reconnu, mais fichier abîmé ou protégé"
    facts, found, lists, entry = result or ([("Type", label)], [], [], None)
    texts = strings(data)
    facts = [("Fichier", str(name)[:200]), ("Taille", f"{len(data)} octets"), *facts, ("SHA-256", hashlib.sha256(data).hexdigest()), ("Désordre moyen", f"{entropy(data):.1f} sur 8")]
    for title, rx in INTERESTING:
        hits = list(dict.fromkeys(m for t in texts for m in rx.findall(t)))[:60]
        if hits:
            lists.append((title, hits))
    secret = next((s for s in map(find_secret, texts[:20000]) if s), "")
    if secret:
        found.append(finding("moyen", "Le fichier contient peut-être " + secret, "Atlas ne l'affiche pas.", "Si c'est ton programme : retire ce secret du code et change-le."))
        texts = [t for t in texts if not find_secret(t)]
        lists = [(t, [r for r in rows if not find_secret(r)]) for t, rows in lists]
    lists.append(("Textes lisibles", texts[:MAX_STRINGS]))
    return {"facts": facts, "findings": found, "lists": lists}, entry
