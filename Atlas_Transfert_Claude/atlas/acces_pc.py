"""Accès au PC complet (v0.76.0) : disques, dossiers du réseau, et protections que seule la personne peut couper.

- Coupé au départ. La personne coche un disque, un dossier ou un partage du réseau (``\\\\NAS\\Photos``).
- Cinq protections, chacune avec son interrupteur. Une protection se coupe pour toujours, ou pour un seul travail : elle revient alors toute seule.
- C'est ce fichier qui décide, jamais l'IA : aucun texte lu dans un fichier, une page ou un mail ne peut ajouter un lieu ni couper une protection.
- Les données et le programme d'Atlas en service restent hors d'atteinte, sans interrupteur : les abîmer ferait perdre la mémoire de la personne.
"""
import json
import os
import re
import shutil
import stat
import threading
import time
from pathlib import Path, PureWindowsPath

from .agent_outils import SKIP, Folder, Tool, ToolError
from .worker import secure_write

FILE = "acces_pc.json"
PROTECTIONS = (
    ("systeme", "Windows et les programmes : regarder sans modifier", "Une erreur ici peut empêcher Windows ou un logiciel de démarrer."),
    ("secrets", "Mots de passe, clés et données de navigateur : jamais lus", "Ils pourraient se retrouver dans les fiches d'Atlas et dans ses sauvegardes."),
    ("accord", "Déplacer, renommer ou modifier un fichier : avec ton accord", "Une IA locale se trompe parfois. Les changements restent annulables."),
    ("supprimer", "Supprimer : avec ton accord à chaque fois", "Le fichier va dans la corbeille d'Atlas, et peut être remis."),
    ("internet", "Internet, Google et connecteurs coupés pendant un travail sur tout le PC", "Un fichier piégé pourrait pousser Atlas à envoyer tes documents dehors."),
)
IDS = tuple(p[0] for p in PROTECTIONS)
NETWORK = {"web", "connecteurs", "google", "google_ecrire", "navigateur"}
SECONDS, MAX_WALK = 60, 200_000             # un parcours demandé par l'IA s'arrête là, et le dit
MAX_TRASH = 2 * 1024 ** 3                   # au-delà, la corbeille d'Atlas remplirait le disque de Windows
MAX_PLACES = 40

SYSTEM_NAMES = {"windows", "program files", "program files (x86)", "programdata", "$recycle.bin", "system volume information", "recovery", "$windows.~bt", "$windows.~ws", "windows.old", "boot", "efi", "msocache", "perflogs"}
SYSTEM_FILES = {"pagefile.sys", "hiberfil.sys", "swapfile.sys", "bootmgr", "bootnxt", "ntldr", "ntuser.dat"}
SECRET_DIRS = {"appdata", ".ssh", ".gnupg", ".aws", ".azure", ".kube", ".docker", ".config", ".local", ".password-store", "keepass", "keepassxc", "bitwarden", "1password", "user data", "firefox", "thunderbird"}
SECRET_NAMES = re.compile(r"^\.env(?:\..*)?$|^\.(?:netrc|pgpass|git-credentials|npmrc|pypirc)$|^_netrc$|^id_(?:rsa|dsa|ecdsa|ed25519)|\.(?:kdbx?|pem|key|pfx|p12|ppk|jks|keystore|ovpn|rdp)$|^wallet\.dat$"
                          r"|^(?:cookies|logins|key[34]|signons|login data|web data)(?:\.\w+)?$|mots?[ _.-]*de[ _.-]*passes?|pass ?words?|passwd|identifiants?|credentials?|codes?[ _.-]*secrets?|seed[ _.-]*phrase", re.I)
SECRET_TEXT = re.compile(r"-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----|\b(?:mots? de passe|mdp|password|passwd|code secret|clé secrète|api[ _-]?key|secret[ _-]?key)\b\s*[:=]\s*[^\s<>{}\[\]]{4,}", re.I)
OWN = {"atlas ia local", "atlas ia worker"}
DEVICE = re.compile(r"^(?:\\\\|//)[?.](?:\\|/)")


def own_paths(data_dir, app=None):
    return [Path(data_dir).resolve(), Path(app or Path(__file__).resolve().parent.parent).resolve()]


def _low(path):
    """Morceaux du chemin sans le disque, en minuscules. Windows ignore les points et les espaces de la fin."""
    p = Path(path)
    return [x.lower().rstrip(" .") for x in p.parts if x != p.anchor]


def system_roots():
    if os.name != "nt":
        return [Path(x) for x in ("/etc", "/usr", "/bin", "/sbin", "/lib", "/boot", "/dev", "/proc", "/sys", "/var")]
    return [Path(v).resolve() for k in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData") if (v := os.environ.get(k))]


def is_system(path):
    """Par le chemin, et aussi par le nom à la racine : Windows d'un autre disque, ou ce PC vu par le réseau."""
    p, low = Path(path), _low(path)
    if any(p == s or s in p.parents for s in system_roots()):
        return True
    return bool(low) and (low[0] in SYSTEM_NAMES or low[-1] in SYSTEM_FILES)


def is_secret(path):
    low = _low(path)
    return bool(set(low) & SECRET_DIRS) or any(SECRET_NAMES.search(x) for x in low)


def is_link(path):
    p = Path(path)
    return p.is_symlink() or bool(getattr(os.path, "isjunction", lambda x: False)(p))


def drives():
    """Disques de ce PC : [{path, name, kind, free, total}]. ``kind`` : local, amovible ou réseau."""
    from .stockage import kind
    if os.name == "nt":
        import ctypes
        mask = ctypes.windll.kernel32.GetLogicalDrives()
        roots = [f"{chr(65 + i)}:\\" for i in range(26) if mask >> i & 1 and ctypes.windll.kernel32.GetDriveTypeW(f"{chr(65 + i)}:\\") in (2, 3, 4)]
    else:
        roots = ["/"]
    out = []
    for r in roots:
        try:
            use = shutil.disk_usage(r)
        except OSError:                     # lecteur vide, ou NAS éteint
            continue
        out.append({"path": r, "name": f"Disque {r[0]}:" if os.name == "nt" else "Disque", "kind": kind(r), "free": use.free, "total": use.total})
    return out


class Access:
    """Lieux ouverts et protections. ``lock`` protège le fichier de réglages."""

    def __init__(self, path, app=None):
        self.data, self.app, self.file, self.lock = Path(path), app, Path(path) / FILE, threading.RLock()
        self.on, self.places, self.off = False, [], []
        try:
            raw = json.loads(self.file.read_text(encoding="utf-8"))
            self.places = [{"path": str(p["path"]), "learn": p.get("learn") is True} for p in raw["places"]][:MAX_PLACES]
            self.off = [i for i in IDS if i in raw.get("off", [])]
            self.on = raw.get("on") is True
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            self.on, self.places, self.off = False, [], []      # réglages illisibles : tout est fermé, toutes les protections actives

    def _save(self):
        self.file.parent.mkdir(parents=True, exist_ok=True)
        secure_write(self.file, json.dumps({"on": self.on, "places": self.places, "off": self.off}, ensure_ascii=False, indent=2).encode())

    # ----- réglages, changés seulement depuis l'écran
    def switch(self, on):
        with self.lock:
            self.on = on is True
            self._save()

    def protect(self, ident, on):
        if ident not in IDS:
            raise ValueError("Protection inconnue.")
        with self.lock:
            self.off = [i for i in IDS if (i in self.off and i != ident) or (i == ident and on is not True)]
            self._save()

    @staticmethod
    def real(path):
        raw = str(path or "").strip().strip('"')
        if not raw:
            raise ValueError("Choisis un disque ou un dossier.")
        if DEVICE.match(raw) or "\x00" in raw:
            raise ValueError("Écris un chemin ordinaire, par exemple D:\\ ou \\\\NAS\\Photos.")
        p = Path(raw + "\\" if re.fullmatch(r"[A-Za-z]:", raw) else raw).expanduser()
        if not p.is_absolute():
            raise ValueError("Écris le chemin complet, par exemple D:\\ ou \\\\NAS\\Photos.")
        share = PureWindowsPath(raw).drive.rstrip("\\")
        if share.startswith("\\\\") and share.endswith("$"):
            raise ValueError("Les partages cachés de Windows, comme C$, ne s'ouvrent pas ici : partage un dossier précis.")
        try:
            if not p.is_dir():
                raise ValueError(f"Introuvable : {p}. Pour un NAS ou un autre PC, ouvre-le d'abord une fois dans l'Explorateur de Windows.")
            return p.resolve()
        except OSError as exc:
            raise ValueError(f"Windows refuse l'accès à {p} : {exc.strerror or exc}.") from exc

    def _is_own(self, p):
        return bool(set(_low(p)) & OWN) or any(p == o or o in p.parents for o in own_paths(self.data, self.app))

    def add(self, path, learn=True):
        p = self.real(path)
        if self._is_own(p):
            raise ValueError("Ce sont les fichiers d'Atlas en service : il n'y touche pas.")
        with self.lock:
            if len(self.places) >= MAX_PLACES:
                raise ValueError(f"{MAX_PLACES} lieux au maximum.")
            self.places = [x for x in self.places if x["path"] != str(p)] + [{"path": str(p), "learn": learn is True}]
            self._save()
        return str(p)

    def add_all(self):
        """« Tout le PC » : chaque disque branché. Un disque du réseau se choisit à part."""
        for d in drives():
            if d["kind"] != "réseau":
                self.add(d["path"])

    def remove(self, path):
        with self.lock:
            self.places = [x for x in self.places if x["path"] != str(path)]
            self._save()

    def learn(self, path, on):
        with self.lock:
            for x in self.places:
                if x["path"] == str(path):
                    x["learn"] = on is True
            self._save()

    # ----- décisions
    def active(self, ident, cut=()):
        return ident not in self.off and ident not in cut

    def folder(self, path):
        """Dossier confié à un travail, s'il est dans un lieu ouvert. Sinon ValueError, avec la raison."""
        p = self.real(path)
        if not self.on:
            raise ValueError("Ce dossier est trop large ou protégé. Pour l'ouvrir : « Accès d'Atlas », puis « Tout le PC ».")
        if not any(p == Path(x["path"]) or Path(x["path"]) in p.parents for x in self.places):
            raise ValueError("Ce dossier n'est pas dans les lieux que tu as ouverts dans « Accès d'Atlas ».")
        if self._is_own(p):
            raise ValueError("Ce sont les fichiers d'Atlas en service : il n'y touche pas.")
        return p

    def view(self):
        return {"on": self.on, "places": [{**x, "there": os.path.isdir(x["path"])} for x in self.places], "windows": os.name == "nt",
                "protections": [{"id": i, "label": t, "why": w, "on": i not in self.off} for i, t, w in PROTECTIONS]}

    def clean_cut(self, cut):
        return [i for i in IDS if isinstance(cut, (list, tuple)) and i in cut]


class WideFolder(Folder):
    """Disque ou grand dossier. Les mêmes outils et la même annulation que ``Folder``, avec les protections en plus."""

    def __init__(self, access, root, keep, ops=None, saved=lambda: None, cut=(), check=lambda: None):
        super().__init__(root, keep, ops, saved)
        self.access, self.cut, self.check, self.stopped = access, tuple(cut), check, False

    def on(self, ident):
        return self.access.active(ident, self.cut)

    def refused(self, p):
        """Pourquoi ce chemin est fermé, ou ""."""
        if self.access._is_own(p):
            return "Ce sont les fichiers d'Atlas en service : refusé."
        if self.on("secrets") and is_secret(p):
            return "Protection « mots de passe, clés et données de navigateur » : refusé. Laisse ce fichier de côté."
        return ""

    def path(self, rel, new=False):
        p = super().path(rel, new)
        why = self.refused(p)
        if why:
            raise ToolError(why)
        return p

    def _writable(self, p):
        super()._writable(p)
        if self.on("systeme") and is_system(p):
            raise ToolError("Protection « Windows et les programmes » : regarder seulement, rien n'est modifié ici.")
        # Déplacer ou supprimer un dossier emporte ce qu'il contient : il ne doit rien contenir de protégé.
        inside = own_paths(self.access.data, self.access.app) + [Path.home().resolve()] + (system_roots() if self.on("systeme") else [])
        if p.is_dir() and any(p == x or p in x.parents for x in inside):
            raise ToolError("Ce dossier contient des fichiers de Windows, d'Atlas ou tout ton compte : il ne bouge pas.")
        return p

    def walk(self, top=None):
        end, count = time.monotonic() + SECONDS, 0
        self.stopped = False
        for folder, dirs, files in os.walk(top or self.root):
            self.check()
            here = Path(folder)
            dirs[:] = sorted(d for d in dirs if d not in SKIP and not is_link(here / d) and not self.refused(here / d))
            for name in sorted(files):
                count += 1
                if count > MAX_WALK or time.monotonic() > end:
                    self.stopped = True
                    return
                p = here / name
                try:
                    ok = not is_link(p) and not self.refused(p) and stat.S_ISREG(p.stat().st_mode)
                except OSError:
                    continue                # fichier tenu par Windows, ou droit refusé
                if ok:
                    yield p

    def _said(self, text):
        return text + ("\n(Parcours arrêté : trop de fichiers. Donne un sous-dossier plus précis.)" if self.stopped else "")

    def list(self, chemin=".", motif="", **_):
        """Sans motif : un seul niveau. Un disque entier remplirait la réponse sans rien apprendre."""
        if str(motif or "").strip():
            return self._said(super().list(chemin, motif))
        top, rows = self.path(chemin), []
        if not top.is_dir():
            raise ToolError("Ce n'est pas un dossier.")
        try:
            entries = sorted(top.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
        except OSError as exc:
            raise ToolError(f"Windows refuse l'accès à ce dossier ({exc.strerror or exc}).") from exc
        for p in entries:
            if is_link(p) or self.refused(p):
                continue
            try:
                rows.append(f"{self.rel(p)}/" if p.is_dir() else f"{self.rel(p)} ({max(1, p.stat().st_size // 1024)} Ko)")
            except OSError:
                continue
        return "\n".join(rows[:200]) + (f"\n… et {len(rows) - 200} autres" if len(rows) > 200 else "") or "(dossier vide)"

    def find(self, texte, chemin=".", **_):
        return self._said(super().find(texte, chemin))

    def grep(self, texte, chemin=".", fichiers="", **_):
        return self._said(super().grep(texte, chemin, fichiers))

    def outline(self, chemin=".", **_):
        return self._said(super().outline(chemin))

    def conventions(self):
        return "", ""                       # un fichier posé à la racine d'un disque ne donne pas de consignes à Atlas

    def _found(self, body):
        return "" if self.on("secrets") and SECRET_TEXT.search(body) else body

    def text(self, p):
        kind, body = super().text(p)
        if self.on("secrets") and SECRET_TEXT.search(body):
            raise ToolError("Ce fichier semble contenir un mot de passe ou une clé : protection active, il n'est pas lu.")
        return kind, body

    def _source(self, p):
        body, style = super()._source(p)
        if self.on("secrets") and SECRET_TEXT.search(body):
            raise ToolError("Ce fichier semble contenir un mot de passe ou une clé : protection active, il n'est pas lu.")
        return body, style

    def _sources(self, chemin, fichiers=""):
        for p, body in super()._sources(chemin, fichiers):
            if not (self.on("secrets") and SECRET_TEXT.search(body)):
                yield p, body

    def compare(self):
        return [r for r in super().compare() if not self.on("secrets") or not is_secret(self.root / r["path"])]

    def delete(self, chemin, **_):
        p = self._writable(self.path(chemin))
        if p.exists() and p != self.root:
            from .stockage import weigh
            if (weigh(p) if p.is_dir() else p.stat().st_size) > MAX_TRASH:
                raise ToolError("Plus de 2 Go : trop gros pour la corbeille d'Atlas. Dis à la personne de le supprimer elle-même.")
        return super().delete(chemin)

    def move_many(self, liste, **_):
        """Une ligne par déplacement : « source -> destination ». Tout est contrôlé avant le premier déplacement."""
        rows = [tuple(x.strip() for x in line.split("->")) for line in str(liste).splitlines() if line.strip()]
        if not rows or any(len(r) != 2 or not all(r) for r in rows) or len(rows) > 200:
            raise ToolError("Donne 1 à 200 lignes, écrites « source -> destination ».")
        for a, b in rows:
            if not self._writable(self.path(a)).exists():
                raise ToolError(f"Fichier introuvable : {a}")
            self._writable(self.path(b, new=True))
        done, left = 0, []
        for a, b in rows:
            self.check()
            try:
                self.move(a, b)
                done += 1
            except (ToolError, OSError) as exc:
                left.append(f"{a} : {exc}")
        return f"{done} déplacé(s)." + ("\nLaissés en place :\n" + "\n".join(left[:20]) if left else "")


CHANGES = {"deplacer": "source", "deplacer_plusieurs": "liste", "ecrire_fichier": "chemin", "ajouter_texte": "chemin", "remplacer_texte": "chemin", "remplacer_lignes": "chemin", "convertir": "destination", "compresser": "destination"}


def wide_tools(folder, run, tools):
    """Outils d'un dossier large : les demandes d'accord dépendent des protections encore actives, relues à chaque action."""
    out = list(tools) + [Tool("deplacer_plusieurs", "ecriture", "ecrire", "déplace ou renomme jusqu'à 200 fichiers en une fois. À préférer pour ranger.", folder.move_many,
                              {"liste": "une ligne par fichier : source -> destination"}, "Ranger plusieurs fichiers")]

    def gate(tool):
        arg = CHANGES[tool.name]
        # Une modification s'autorise pour ce fichier et ce travail ; un déplacement, à chaque liste.
        key = (lambda a: f"{tool.name}:{a.get(arg)}") if arg != "liste" and tool.name != "deplacer" else None

        def why(a):
            if not folder.on("accord") or key and key(a) in (run.data.get("allowed") or []):
                return ""
            if tool.name.startswith("deplacer"):
                return "Déplacer ou renommer dans un grand dossier ?"
            try:
                return "Modifier ce fichier ?" if folder.path(a.get(arg)).exists() else ""
            except ToolError:
                return ""                   # l'outil lui-même refusera, avec la raison
        tool.why, tool.key = why, key
    for t in out:
        if t.name in CHANGES:
            gate(t)
        elif t.name == "supprimer":
            t.why = lambda a: "Mettre ce fichier à la corbeille d'Atlas ?" if folder.on("supprimer") else ""
    return out
