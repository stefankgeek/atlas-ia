"""Outils du mode agent (v0.36.0) : ce qu'Atlas peut faire tout seul, avec un niveau de prudence écrit dans le code.

Quatre niveaux, qu'aucune IA ne peut changer :
- ``lire`` : sans effet, fait directement ;
- ``ecrire`` : change le dossier confié ; l'état d'avant est toujours gardé, donc annulable ;
- ``commande`` : lance un programme du PC dans le dossier (``commandes.py``) : accord demandé, retenu pour la même commande et ce travail seulement si la personne le veut ;
- ``demander`` : sort du dossier (envoyer, acheter, supprimer en ligne…) : accord demandé à chaque fois, jamais mémorisé.

Un outil fait partie d'un groupe. Une tâche n'a que les groupes que la personne lui a donnés.
"""
import fnmatch
import hashlib
import json
import os
import re
import secrets
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from . import archives
from .assistant import calculate, clean_query
from .files import WINDOWS_RESERVED, CannotCreate, build, extract, safe_name
from .tailles import SIZES
from .web import WebError, public_target, read_page, search, urls_in

GROUPS = {"dossier": "Lire le dossier", "ecriture": "Modifier le dossier", "web": "Chercher et lire sur Internet", "code": "Lancer un programme dans le bac à sable",
          "commandes": "Lancer des commandes et des tests dans le dossier",
          "memoire": "Lire ma mémoire locale", "connecteurs": "Utiliser mes connecteurs", "google": "Lire Gmail, Agenda et Drive",
          "google_ecrire": "Préparer des changements dans Google", "navigateur": "Utiliser le navigateur d'Atlas", "pc": "Utiliser mes logiciels"}
MAX_WRITE = 2_000_000
PAGE = 6000
MAX_LIST = 200
SKIP = {".git", "node_modules", "__pycache__", ".venv", "venv", ".pytest_cache", ".mypy_cache"}       # jamais parcourus : trop gros, et refaits par les outils
DOCUMENTS = (".docx", ".xlsx", ".pptx", ".pdf", ".odt", ".ods", ".odp", ".rtf", ".epub")
IMAGES = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff", ".ico")
CODE = (".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".html", ".htm", ".css", ".rs", ".go", ".java", ".kt", ".c", ".h", ".cpp", ".hpp", ".ino", ".cs", ".php", ".rb", ".sh", ".bat", ".ps1", ".sql")
CONVENTIONS = ("ATLAS.md", "AGENTS.md", "CLAUDE.md")      # consignes d'un projet de code, dans cet ordre
WATCH_FILES, WATCH_TOTAL, WATCH_ONE = 20_000, 500 * 1024 * 1024, 50 * 1024 * 1024
RESERVED = re.compile(r"\s*(" + "|".join(map(re.escape, sorted(WINDOWS_RESERVED | {"conin$", "conout$"}))) + r"|(?:com|lpt)[¹²³])\s*(?:[.:]|$)", re.I)

# Mots d'un bouton qui engage la personne : Atlas s'arrête et demande, même sur un site ou un logiciel autorisé.
SENSITIVE = re.compile(r"\b(achet|pay|command|valid|confirm|envoy|envoi|publi|post|suppr|effac|desinstall|desabonn|resili|sign|souscri|inscri|reserv|transf|vir(?:er|ement)|"
                       r"accept|autoris|approuv|poursuiv|termin|enregistr|formater|reinitialis|"
                       r"buy|purchase|checkout|order|submit|send|publish|delete|remove|uninstall|erase|confirm|subscribe|book|transfer|agree|allow|approve|continue|save|share|partag|ok|oui|yes)", re.I)


def too_big(p):
    """Raison d'un refus d'après le réglage « Taille des fichiers », ou un texte vide."""
    try:
        SIZES.check(p.stat().st_size, name=p.name)
    except ValueError as exc:
        return str(exc)
    return ""


class ToolError(RuntimeError):
    """Erreur expliquée au modèle, qui peut essayer autrement."""


@dataclass
class Tool:
    name: str
    group: str
    level: str
    help: str
    run: object                        # run(arguments) -> texte
    args: dict = field(default_factory=dict)      # nom -> description ; un nom finissant par « ? » est facultatif
    label: str = ""
    why: object = None                 # why(arguments) -> raison de demander, ou "" si l'action est anodine
    target: object = None              # target(arguments) -> nom du bouton visé, gardé dans la méthode apprise
    key: object = None                 # key(arguments) -> ce que la personne peut autoriser pour tout ce travail

    def spec(self):
        return f"- {self.name}({', '.join(self.args)}) : {self.help}" + "".join(f"\n    {k} : {v}" for k, v in self.args.items() if v)

    def clean(self, data):
        if not isinstance(data, dict):
            data = {}
        out = {}
        for key in self.args:
            name = key.rstrip("?")
            value = data.get(name)
            if value is None or value == "":
                if not key.endswith("?"):
                    raise ToolError(f"{self.name} : il manque « {name} ».")
                continue
            out[name] = value if isinstance(value, (str, int, float, bool)) else str(value)
        return out


def sensitive(label):
    from .skill_select import fold
    return bool(SENSITIVE.search(fold(str(label))))


# ---------------------------------------------------------------------------- dossier confié
def check_folder(path, data_dir, home=None, app=None):
    """Dossier que la personne peut confier. Refuse les dossiers du système et ceux d'Atlas."""
    raw = str(path or "").strip().strip('"')
    if not raw:
        raise ValueError("Choisis un dossier.")
    p = Path(raw).expanduser()
    if not p.is_absolute() or raw.startswith(("\\\\", "//")):
        raise ValueError("Écris le chemin complet d'un dossier de ce PC, par exemple C:\\Users\\moi\\Documents\\Factures.")
    if not p.is_dir():
        raise ValueError(f"Dossier introuvable : {p}")
    p = p.resolve()
    home = Path(home or Path.home()).resolve()
    if p == Path(p.anchor) or p == home or p in home.parents:
        raise ValueError("Ce dossier est trop large. Confie un dossier précis, comme « Documents\\Factures ».")
    app = Path(app or Path(__file__).resolve().parent.parent).resolve()
    for own in (Path(data_dir).resolve(), app):
        if p == own or own in p.parents or p in own.parents:
            raise ValueError("Ce dossier contient les fichiers d'Atlas en service : il ne peut pas être confié. Pour modifier son programme, utilise « Le programme d'Atlas », qui travaille sur une copie.")
    system = [os.environ.get(k) for k in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData")] if os.name == "nt" else \
        ["/etc", "/usr", "/bin", "/sbin", "/lib", "/boot", "/dev", "/proc", "/sys", "/var/lib"]
    for s in filter(None, system):
        s = Path(s).resolve()
        if p == s or s in p.parents:
            raise ValueError("Ce dossier appartient au système : Atlas n'y touche pas.")
    parts = {x.lower() for x in p.relative_to(home).parts} if home in p.parents else set()
    if parts & {"appdata", ".ssh", ".gnupg", ".aws", ".config", ".local"}:
        raise ValueError("Ce dossier contient des réglages ou des clés de logiciels : Atlas n'y touche pas.")
    return p


def source_of(raw):
    """Texte d'un fichier de code, avec ce qu'il faut pour le réécrire à l'identique : fins de ligne et marque UTF-8."""
    bom = raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8-sig")
    crlf = "\r\n" in text and text.count("\r\n") == text.count("\n")
    return (text.replace("\r\n", "\n") if crlf else text), {"bom": bom, "crlf": crlf}


def source_bytes(text, style):
    if style.get("crlf"):
        text = text.replace("\r\n", "\n").replace("\n", "\r\n")
    return (b"\xef\xbb\xbf" if style.get("bom") else b"") + text.encode("utf-8")


def numbered(lines, first):
    return "\n".join(f"{i:>5}| {x}" for i, x in enumerate(lines, first))


def syntax_problem(name, text):
    """Erreur d'écriture visible sans rien lancer, ou ""."""
    ext = Path(name).suffix.lower()
    if ext == ".py":
        import warnings
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                compile(text, name, "exec")
        except (SyntaxError, ValueError, RecursionError) as exc:
            return f"ligne {getattr(exc, 'lineno', '?')} : {getattr(exc, 'msg', exc)}"
    elif ext == ".json" and Path(name).name not in ("tsconfig.json", "jsconfig.json"):
        try:
            json.loads(text)
        except ValueError as exc:
            return str(exc)
    return ""


OUTLINE = re.compile(r"^\s*(?:(?:export|default|async|public|private|protected|static|pub)\s+)*(?:function\*?|class|interface|struct|enum|trait|impl|fn|func|def|sub)\s+[\w$]|^(?:const|let|var)\s+[\w$]+\s*=\s*(?:async\s*)?\(|^\s*<(?:dialog|section|form)\b|^#{1,3} ")


def outline(name, text):
    """Fonctions, classes et grandes parties d'un fichier, avec leur ligne."""
    if name.lower().endswith(".py"):
        import ast
        try:
            tree = ast.parse(text)
        except (SyntaxError, ValueError):
            tree = None
        if tree is not None:
            out = []

            def visit(node, depth):
                for n in getattr(node, "body", []):
                    if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                        doc = (ast.get_docstring(n) or "").split("\n")[0][:80]
                        out.append(f"{n.lineno}-{n.end_lineno}: {'  ' * depth}{'class' if isinstance(n, ast.ClassDef) else 'def'} {n.name}" + (f" — {doc}" if doc else ""))
                        if isinstance(n, ast.ClassDef):
                            visit(n, depth + 1)
            visit(tree, 0)
            return out
    return [f"{i}: {line.strip()[:110]}" for i, line in enumerate(text.split("\n"), 1) if len(line) < 2000 and OUTLINE.match(line)]


DEFINED = re.compile(r"\b(?:def|class|function|func|fn|struct|interface|enum)\s+([A-Za-z_]\w*)")


def lost(before, after):
    """Fonctions et classes disparues dans un remplacement. Un simple renommage n'en fait pas partie."""
    old, new = set(DEFINED.findall(before)), set(DEFINED.findall(after))
    return [] if new - old else sorted(old - new)


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


class Folder:
    """Dossier confié. Chaque changement est noté dans ``ops`` avec de quoi l'annuler."""

    def __init__(self, root, keep, ops=None, saved=lambda: None):
        self.root, self.keep, self.saved = Path(root).resolve(), Path(keep), saved
        self.ops = ops if ops is not None else []
        self.base, self.store = {}, None              # copie d'avant une commande : chemin -> (taille, date, copie)

    def path(self, rel, new=False):
        raw = str(rel if rel is not None else ".").strip().strip('"').replace("\\", "/")
        if "\x00" in raw:
            raise ToolError("Chemin invalide.")
        # Avant toute question à Windows : pour Windows 10, « CON » ou « nul.txt » désignent un appareil, pas un fichier.
        for part in raw.split("/"):
            if RESERVED.match(part):
                raise ToolError(f"Nom de fichier interdit : {part}")
        p = Path(raw)
        p = p if p.is_absolute() else self.root / raw
        try:
            p = p.resolve()     # suit les liens : un raccourci vers l'extérieur est donc refusé ici
        except (OSError, RuntimeError, ValueError) as exc:
            raise ToolError("Chemin invalide.") from exc
        if p != self.root and self.root not in p.parents:
            raise ToolError("Ce chemin sort du dossier confié : refusé.")
        for part in p.relative_to(self.root).parts:
            if ":" in part or RESERVED.match(part) or (new and re.search(r'[<>"|?*\x00-\x1f]', part)):
                raise ToolError(f"Nom de fichier interdit : {part}")
        if new and p == self.root:
            raise ToolError("Donne un nom de fichier.")
        return p

    def rel(self, p):
        return Path(p).relative_to(self.root).as_posix() or "."

    def walk(self, top=None):
        for folder, dirs, files in os.walk(top or self.root):
            dirs[:] = sorted(d for d in dirs if not (Path(folder) / d).is_symlink() and not getattr(os.path, "isjunction", lambda x: False)(Path(folder) / d)
                             and d not in SKIP)
            for name in sorted(files):
                p = Path(folder) / name
                if not p.is_symlink():
                    yield p

    # ----- lecture
    def list(self, chemin=".", motif="", **_):
        top, motif = self.path(chemin), str(motif or "").strip()
        if not top.is_dir():
            raise ToolError("Ce n'est pas un dossier.")
        rows, total = [], 0
        for p in self.walk(top):
            if not self._named(p, motif):
                continue
            total += 1
            if len(rows) < MAX_LIST:
                rows.append(f"{self.rel(p)} ({max(1, p.stat().st_size // 1024)} Ko)")
        empty = [] if motif else [self.rel(d) + "/ (dossier vide)" for d in sorted(top.iterdir()) if d.is_dir() and not d.is_symlink() and not any(d.iterdir())][:20]
        return "\n".join(rows + empty) + (f"\n… et {total - len(rows)} autres fichiers" if total > len(rows) else "") or ("Aucun fichier ne correspond." if motif else "(dossier vide)")

    def text(self, p):
        if not p.is_file():
            raise ToolError(f"Fichier introuvable : {self.rel(p)}")
        if why := too_big(p):
            raise ToolError(why)
        try:
            return extract(p.name, p.read_bytes())
        except archives.PasswordNeeded as exc:
            raise ToolError(f"{self.rel(p)} est protégé par un mot de passe : laisse-le de côté et dis-le dans le compte rendu.") from exc
        except ImportError as exc:
            raise ToolError(f"Module manquant ({exc.name}) : ouvre « Vérifier & réparer ».") from exc
        except Exception as exc:
            raise ToolError(str(exc)[:300] or type(exc).__name__) from exc

    def read(self, chemin, debut=0, **_):
        p = self.path(chemin)
        kind, text = self.text(p)
        try:
            start = max(0, int(debut))
        except (TypeError, ValueError):
            start = 0
        out = f"[{kind}, {len(text)} caractères]\n"
        if not start and p.suffix.lower() in (".csv", ".tsv", ".xlsx", ".xlsm"):
            from .analysis import file_profile
            facts = file_profile(p.name, p.read_bytes())
            if facts:
                out += "Chiffres exacts calculés par Atlas :\n" + facts[:2500] + "\n\n"
        out += text[start:start + PAGE]
        if len(text) > start + PAGE:
            out += f"\n[… suite : relire avec debut={start + PAGE}]"
        return out

    @staticmethod
    def _found(body):
        """Texte où « chercher » peut trouver. ``acces_pc.WideFolder`` y retire ce qui est protégé."""
        return body

    def find(self, texte, chemin=".", **_):
        from .skill_select import fold
        want, hits, seen = fold(str(texte)), [], 0
        for p in self.walk(self.path(chemin)):
            if len(hits) >= 40 or seen >= 400:
                break
            if want in fold(p.name):
                hits.append(self.rel(p) + " (nom)")
                continue
            seen += 1
            if p.stat().st_size > 5 * 1024 * 1024 or p.suffix.lower() in IMAGES:
                continue
            try:
                body = self._found(extract(p.name, p.read_bytes())[1])
            except Exception:
                continue
            i = fold(body).find(want)
            if i >= 0:
                hits.append(f"{self.rel(p)} : …{' '.join(body[max(0, i - 60):i + 120].split())}…")
        return "\n".join(hits) or "Aucun fichier trouvé."

    # ----- code : lignes numérotées, recherche exacte, plan d'un fichier
    def lines(self, chemin, debut=1, nombre=150, **_):
        p = self.path(chemin)
        rows = self._source(p)[0].split("\n")
        first, count = max(1, self._int(debut, 1)), min(400, max(1, self._int(nombre, 150)))
        if first > len(rows):
            raise ToolError(f"Ce fichier n'a que {len(rows)} lignes.")
        out, size = [], 0
        for x in rows[first - 1:first - 1 + count]:
            x = x if len(x) <= 1500 else x[:1500] + " […ligne coupée]"
            if out and size + len(x) + 7 > PAGE:
                break
            out.append(x)
            size += len(x) + 7
        last = first + len(out) - 1
        return f"{self.rel(p)}, lignes {first} à {last} sur {len(rows)}\n" + numbered(out, first) + (f"\n[… suite : debut={last + 1}]" if last < len(rows) else "")

    @staticmethod
    def _int(value, default):
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    def _named(self, p, wanted):
        """Ce fichier porte-t-il un des noms demandés ? Par exemple « *.js » ou « a.py | b.py »."""
        names = [w.strip() for w in re.split(r"[|,;]", str(wanted or "").replace("\\", "/").lower()) if w.strip()]
        return not names or any(fnmatch.fnmatch(x, w) for w in names for x in (p.name.lower(), self.rel(p).lower()))

    def _sources(self, chemin, fichiers=""):
        """Fichiers texte du dossier, avec leur contenu. Les documents et les images passent par « chercher »."""
        top = self.path(chemin)
        for p in ([top] if top.is_file() else self.walk(top)):
            if not self._named(p, fichiers):
                continue
            if p.suffix.lower() in DOCUMENTS + IMAGES or p.stat().st_size > 5 * 1024 * 1024:
                continue
            try:
                raw = p.read_bytes()
                if b"\x00" not in raw[:4096]:
                    yield p, raw.decode("utf-8-sig")
            except (OSError, UnicodeDecodeError):
                continue

    def grep(self, texte, chemin=".", fichiers="", **_):
        want = str(texte)
        files = list(self._sources(chemin, fichiers))
        if fichiers and not files:
            return f"Aucun fichier de code ne porte le nom « {fichiers} » : appelle lister, ou laisse « fichiers » vide."
        # D'abord le texte exact, puis sans tenir compte des majuscules, puis chaque possibilité séparée par « | ».
        tries = [lambda x: want in x, lambda x: want.lower() in x.lower()]
        if "|" in want:
            words = [w.strip().lower() for w in want.split("|") if w.strip()]
            tries.append(lambda x: any(w in x.lower() for w in words))
        for match in tries:
            hits, total = [], 0
            for p, body in files:
                if not match(body):
                    continue
                for i, line in enumerate(body.splitlines(), 1):
                    if match(line):
                        total += 1
                        if len(hits) < 60:
                            hits.append(f"{self.rel(p)}:{i}: {line.strip()[:180]}")
            if hits:
                return "\n".join(hits) + (f"\n… et {total - len(hits)} autres lignes : précise « texte » ou « fichiers »." if total > len(hits) else "")
        return f"Aucune ligne trouvée dans {len(files)} fichiers. Cherche un texte écrit dans le code, pas le message d'une erreur."

    def outline(self, chemin=".", **_):
        top = self.path(chemin)
        if top.is_file():
            text = self._source(top)[0]
            rows = outline(top.name, text)
            head = f"{self.rel(top)} : {len(text.split(chr(10)))} lignes\n"
        else:
            rows, head = [], "Fichiers de code, avec leur première phrase :\n"
            for p, body in self._sources(chemin):
                if p.suffix.lower() in CODE:
                    first = next((x.strip(" \"'/*#!<>-") for x in body.split("\n")[:6] if len(x.strip(" \"'/*#!<>-")) > 8 and not x.startswith("#!")), "")
                    rows.append(f"{self.rel(p)} ({body.count(chr(10)) + 1} lignes) {first[:90]}")
        out, size = [], len(head)
        for x in rows:
            size += len(x) + 1
            if size > PAGE:
                return head + "\n".join(out) + f"\n… et {len(rows) - len(out)} de plus : donne un sous-dossier, ou utilise chercher_code."
            out.append(x)
        return head + ("\n".join(out) or "(rien à montrer)")

    def conventions(self):
        """Consignes du projet, comme le fait un développeur en arrivant : le premier fichier connu à la racine."""
        for name in CONVENTIONS:
            p = self.root / name
            try:
                if p.is_file() and not p.is_symlink() and p.stat().st_size < 200_000:
                    return name, p.read_text(encoding="utf-8-sig", errors="replace").strip()
            except OSError:
                continue
        return "", ""

    # ----- changements, tous annulables
    def _writable(self, p):
        if ".git" in {x.lower() for x in p.relative_to(self.root).parts}:
            raise ToolError("Le dossier .git appartient à Git : utilise une commande git.")
        return p

    def _keep(self, p, move=False):
        self.keep.mkdir(parents=True, exist_ok=True)
        target = self.keep / f"{len(self.ops):04d}-{p.name}"
        if move:
            shutil.move(str(p), str(target))
        elif p.is_file():
            shutil.copy2(p, target)
        return target.name

    def _note(self, op):
        self.ops.append(op)
        self.saved()

    def _parents(self, p):
        for d in reversed([d for d in p.parents if self.root in d.parents and not d.exists()]):
            d.mkdir()
            self._note({"op": "dossier", "path": self.rel(d)})

    def put(self, p, data, limit=MAX_WRITE * 5):
        self._writable(p)
        if len(data) > limit:
            raise ToolError("Fichier trop gros.")
        if p.is_dir():
            raise ToolError("Un dossier porte déjà ce nom.")
        self._parents(p)
        old = self._keep(p) if p.exists() else None
        # L'opération est notée avant l'écriture : une coupure au mauvais moment reste annulable.
        self._note({"op": "modifie" if old else "cree", "path": self.rel(p), "backup": old, "sha": hashlib.sha256(data).hexdigest()})
        tmp = p.with_name(p.name + ".atlas-tmp")
        tmp.write_bytes(data)
        os.replace(tmp, p)
        return f"{'Modifié' if old else 'Créé'} : {self.rel(p)} ({len(data)} octets)"

    def write(self, chemin, contenu, **_):
        p = self.path(chemin, new=True)
        if len(str(contenu)) > MAX_WRITE:
            raise ToolError("Contenu trop long.")
        text = str(contenu)
        if p.is_file() and p.suffix.lower() not in DOCUMENTS and not archives.archive_ext(p.name):
            try:                                     # un fichier de code garde ses fins de ligne
                style = source_of(p.read_bytes())[1]
                if p.suffix.lower() in (".html", ".htm"):
                    text = self._made(p, text).decode("utf-8")
                return self.put(p, source_bytes(text, style)) + self._warn(p, text)
            except UnicodeDecodeError:
                pass
        if p.suffix.lower() in (".bat", ".cmd"):
            return self.put(p, source_bytes(text, {"crlf": True}))
        return self.put(p, self._made(p, text)) + self._warn(p, text)

    @staticmethod
    def _warn(p, text):
        problem = syntax_problem(p.name, text)
        return f"\nATTENTION, ce fichier ne marchera pas tel quel : {problem}. Corrige-le maintenant." if problem else ""

    def _source(self, p):
        if not p.is_file():
            raise ToolError(f"Fichier introuvable : {self.rel(p)}")
        if why := too_big(p):
            raise ToolError(why)
        raw = p.read_bytes()
        if b"\x00" in raw[:4096]:
            raise ToolError("Ce n'est pas un fichier texte : utilise lire_fichier.")
        try:
            return source_of(raw)
        except UnicodeDecodeError as exc:
            raise ToolError("Ce n'est pas un fichier texte en UTF-8.") from exc

    def _made(self, p, content):
        try:
            return build(p.name, content)[1]
        except CannotCreate as exc:
            raise ToolError(f"{exc} {f'Crée plutôt {exc.nearest}.' if exc.nearest else ''}".strip()) from exc
        except ImportError as exc:
            raise ToolError(f"Module manquant ({exc.name}) : ouvre « Vérifier & réparer ».") from exc
        except ValueError as exc:
            raise ToolError(str(exc)) from exc

    def append(self, chemin, texte, **_):
        p = self.path(chemin, new=True)
        if p.suffix.lower() in DOCUMENTS or archives.archive_ext(p.name):
            raise ToolError("Ajoute dans un fichier .csv ou .txt, puis utilise convertir.")
        before, style = self._source(p) if p.exists() else ("", {})
        return self.put(p, source_bytes(before + ("\n" if before and not before.endswith("\n") else "") + str(texte) + "\n", style))

    def replace(self, chemin, ancien, nouveau="", **_):
        p = self.path(chemin)
        body, style = self._source(p)
        old, new = str(ancien).replace("\r\n", "\n"), str(nouveau).replace("\r\n", "\n")
        n = body.count(old)
        if n != 1:
            raise ToolError("Texte introuvable : relis le fichier." if not n else f"Ce texte apparaît {n} fois : donne un passage plus long.")
        return self._edited(p, body.replace(old, new), style, body[:body.index(old)].count("\n") + 1, new.count("\n") + 1, body if new.strip() else "")

    def replace_lines(self, chemin, debut, fin, contenu="", **_):
        """Remplace les lignes ``debut`` à ``fin`` comprises. ``fin`` = ``debut`` - 1 : insère avant ``debut``."""
        p = self.path(chemin)
        body, style = self._source(p)
        rows, first, last = body.split("\n"), self._int(debut, 0), self._int(fin, -1)
        if not (1 <= first <= len(rows) + 1 and first - 1 <= last <= len(rows)):
            raise ToolError(f"Lignes invalides : ce fichier va de 1 à {len(rows)}.")
        new = str(contenu).replace("\r\n", "\n")
        new = new[:-1] if new.endswith("\n") else new
        if re.match(r"\s*\d+\| ", new):
            raise ToolError("Donne le texte sans les numéros de ligne.")
        put = new.split("\n") if str(contenu) else []
        said = self._edited(p, "\n".join(rows[:first - 1] + put + rows[last:]), style, first, len(put), body if put else "")
        gone = rows[first - 1:last]
        return said + ("\nLignes retirées :\n" + numbered([x[:300] for x in gone[:12]], first) + (f"\n… et {len(gone) - 12} autres" if len(gone) > 12 else "") if gone else "")

    def _edited(self, p, text, style, first, count, before=""):
        """Écrit, puis montre l'endroit modifié : l'IA voit son erreur tout de suite."""
        said = self.put(p, source_bytes(text, style))
        rows, a = text.split("\n"), max(1, first - 3)
        b = min(len(rows), first + min(count, 40) + 2)
        return f"{said}\n" + numbered([x[:300] for x in rows[a - 1:b]], a) + self._warn(p, text) + (
            f"\nATTENTION, ce changement a retiré {', '.join(gone[:5])} du fichier. Si ce n'est pas voulu, remets tout de suite la ligne qui manque." if (gone := lost(before, text)) else "")

    def convert(self, source, destination, **_):
        p, q = self.path(source), self.path(destination, new=True)
        if archives.archive_ext(q.name):
            raise ToolError("Pour une archive, utilise compresser.")
        return self.put(q, self._made(q, self.text(p)[1]))

    def pack(self, source, destination, **_):
        """Archive d'un fichier ou d'un dossier entier, sans rien déplacer."""
        p, q = self.path(source), self.path(destination, new=True)
        ext = archives.archive_ext(q.name)
        if ext not in (".zip", ".7z") and ext not in archives.TAR_ENDS or not archives.can_create(ext):
            raise ToolError("Atlas crée ici des archives .zip, .tar.gz ou .7z : choisis .zip.")
        if not p.exists():
            raise ToolError("Fichier introuvable.")
        files, total = [], 0
        for f in ([p] if p.is_file() else self.walk(p)):
            if f == q:
                continue
            total += f.stat().st_size
            if total > archives.unpacked() or len(files) >= archives.MAX_ENTRIES:
                raise ToolError("Trop de fichiers pour une seule archive (200 Mo au plus) : fais-en plusieurs.")
            files.append((f.name if p.is_file() else f.relative_to(p).as_posix(), f.read_bytes()))
        if not files:
            raise ToolError("Ce dossier est vide.")
        try:
            data = archives.make_archive(ext, files)
        except ValueError as exc:
            raise ToolError(str(exc)) from exc
        return self.put(q, data, archives.unpacked() + 10_000_000) + f", {len(files)} fichier(s) dedans"

    def unpack(self, source, destination, **_):
        """Extrait une archive dans un sous-dossier. Rien n'est lancé, et aucun fichier existant n'est remplacé."""
        p, q = self.path(source), self.path(destination, new=True)
        if not p.is_file() or not archives.archive_ext(p.name):
            raise ToolError("Ce n'est pas une archive.")
        if why := too_big(p):
            raise ToolError(why)
        try:
            rows, cut = archives.read_archive(p.name, p.read_bytes())
        except archives.PasswordNeeded as exc:
            raise ToolError("Cette archive est protégée par un mot de passe : laisse-la de côté et dis-le dans le compte rendu.") from exc
        except ValueError as exc:
            raise ToolError(f"{self.rel(p)} : {exc}") from exc
        done, left = [], []
        for name, _, data in rows:
            target = self.path(str(q / archives.member_path(name, safe_name)), new=True)
            if data is None or target.exists():
                left.append(name)
                continue
            self.put(target, data, archives.unpacked())
            done.append(self.rel(target))
        return (f"{len(done)} fichier(s) extrait(s) :\n" + "\n".join(done[:60]) + ("\n…" if len(done) > 60 else "")
                + (f"\nLaissés de côté (déjà présents, trop gros ou illisibles) : {', '.join(left[:20])}" if left else "") + (f"\n{cut}" if cut else ""))

    def move(self, source, destination, **_):
        p, q = self._writable(self.path(source)), self._writable(self.path(destination, new=True))
        if p == self.root or not p.exists():
            raise ToolError("Fichier introuvable.")
        if q.is_dir() and p.is_file():
            q = q / p.name
        if q.exists():
            raise ToolError(f"{self.rel(q)} existe déjà : choisis un autre nom.")
        if p in q.parents:
            raise ToolError("Un dossier ne peut pas aller dans lui-même.")
        self._parents(q)
        op = {"op": "deplace", "path": self.rel(p), "to": self.rel(q)}
        self._note(op)
        shutil.move(str(p), str(q))
        return f"Déplacé : {op['path']} vers {op['to']}"

    def copy(self, source, destination, **_):
        p, q = self.path(source), self._writable(self.path(destination, new=True))
        if not p.is_file():
            raise ToolError("Fichier introuvable.")
        if q.is_dir():
            q = q / p.name
        if q.exists():
            raise ToolError(f"{self.rel(q)} existe déjà.")
        if why := too_big(p):
            raise ToolError(why)
        self._parents(q)
        self._note({"op": "cree", "path": self.rel(q), "backup": None, "sha": digest(p)})
        shutil.copy2(p, q)
        return f"Copié : {self.rel(q)}"

    def mkdir(self, chemin, **_):
        p = self._writable(self.path(chemin, new=True))
        if p.exists():
            return "Ce dossier existe déjà."
        self._parents(p / "x")
        return f"Dossier créé : {self.rel(p)}"

    def delete(self, chemin, **_):
        p = self._writable(self.path(chemin))
        if p == self.root or not p.exists():
            raise ToolError("Fichier introuvable.")
        rel, name = self.rel(p), f"{len(self.ops):04d}-{p.name}"
        self._note({"op": "supprime", "path": rel, "backup": name})
        self._keep_as(p, name)
        return f"Mis à la corbeille d'Atlas : {rel}"

    def _keep_as(self, p, name):
        self.keep.mkdir(parents=True, exist_ok=True)
        shutil.move(str(p), str(self.keep / name))

    # ----- commandes : ce qu'un programme change est noté après coup, donc annulable aussi
    def before_command(self):
        """Garde une copie des fichiers du dossier. Seuls ceux qui ont bougé depuis la dernière commande sont recopiés."""
        if self.store is None:
            self.store = self.keep / f"avant-{secrets.token_hex(4)}"
        self.store.mkdir(parents=True, exist_ok=True)
        base, total = {}, 0
        for n, p in enumerate(self.walk()):
            if n >= WATCH_FILES:
                break
            st, rel = p.stat(), self.rel(p)
            mark, old = (st.st_size, st.st_mtime_ns), self.base.get(rel)
            total += st.st_size
            if old and old[:2] == mark and (old[2] is None or (self.store / old[2]).is_file()):
                base[rel] = old
                continue
            name = None
            if st.st_size <= WATCH_ONE and total <= WATCH_TOTAL:
                name = secrets.token_hex(8)
                try:
                    shutil.copy2(p, self.store / name)
                except OSError:
                    name = None
            base[rel] = (*mark, name)
        kept = {x[2] for x in base.values()}
        for x in self.base.values():
            if x[2] and x[2] not in kept:
                (self.store / x[2]).unlink(missing_ok=True)
        self.base = base
        self.dirs = {self.rel(d) for d in self._folders()}

    def _folders(self):
        for folder, dirs, _ in os.walk(self.root):
            dirs[:] = sorted(d for d in dirs if d not in SKIP and not (Path(folder) / d).is_symlink())
            yield from (Path(folder) / d for d in dirs)

    def after_command(self):
        """Compare avec la copie, note chaque changement et dit ce qui a bougé."""
        now, ops, lost = {}, [], []
        for p in self.walk():
            st = p.stat()
            now[self.rel(p)] = (st.st_size, st.st_mtime_ns)
        ops += [{"op": "dossier", "path": d} for d in sorted({self.rel(d) for d in self._folders()} - self.dirs)]
        whole = len(self.base) < WATCH_FILES

        def take(name, rel):
            target = f"{len(self.ops) + len(ops):04d}-{Path(rel).name}"
            shutil.move(str(self.store / name), str(self.keep / target))
            return target
        for rel in sorted(now.keys() | self.base.keys()):
            old, new = self.base.get(rel), now.get(rel)
            if old is None:
                if whole:
                    ops.append({"op": "cree", "path": rel, "backup": None, "sha": digest(self.root / rel), "by": "commande"})
            elif new == old[:2]:
                continue
            elif old[2] is None:
                lost.append(rel)
            elif new is None:
                ops.append({"op": "supprime", "path": rel, "backup": take(old[2], rel), "by": "commande"})
            elif digest(self.root / rel) != digest(self.store / old[2]):
                sha = digest(self.root / rel)
                ops.append({"op": "modifie", "path": rel, "backup": take(old[2], rel), "sha": sha, "by": "commande"})
        self.ops.extend(ops)
        if ops:
            self.saved()
        words = {"cree": "créé", "modifie": "modifié", "supprime": "supprimé"}
        rows = [f"{words[o['op']]} : {o['path']}" for o in ops if o["op"] != "dossier"]
        out = "Fichiers changés par cette commande :\n" + "\n".join(rows[:30]) + (f"\n… et {len(rows) - 30} autres" if len(rows) > 30 else "") if rows else ""
        if lost or not whole:
            out += ("\n" if out else "") + "Dossier ou fichier trop gros pour garder une copie : ces changements ne pourront pas être annulés" + (" : " + ", ".join(lost[:10]) if lost else ".")
        return out

    def forget(self):
        """Fin du travail : les copies d'avant commande qui n'ont servi à rien."""
        if self.store is not None:
            shutil.rmtree(self.store, ignore_errors=True)
        self.base, self.store = {}, None

    # ----- avant / après
    def compare(self):
        """État de départ de chaque fichier changé : [{"path", "from", "state", "before", "after"}]. Rejoue ``ops`` sans rien toucher."""
        files, gone = {}, {}
        for op in self.ops:
            kind, path = op["op"], op["path"]
            if kind == "dossier":
                continue
            if kind == "cree":
                files[path] = gone.pop(path, None) or {"from": path, "backup": None, "new": True}
            elif kind == "modifie":
                row = files.setdefault(path, {"from": path, "backup": op["backup"], "new": False})
                if not row["new"] and not row["backup"]:
                    row["backup"] = op["backup"]
            elif kind == "deplace":
                moved = {k: v for k, v in files.items() if k == path or k.startswith(path + "/")}
                for k in moved:
                    files[op["to"] + k[len(path):]] = files.pop(k)
                if path not in moved and (self.root / op["to"]).is_file():
                    files[op["to"]] = {"from": path, "backup": None, "new": False}
                elif not moved:
                    files[op["to"] + "/"] = {"from": path + "/", "backup": None, "new": False}
            elif kind == "supprime":
                inside = [k for k in files if k == path or k.startswith(path + "/")]
                old = files.get(path)
                for k in inside:
                    files.pop(k)
                if not (old and old["new"]):
                    gone[path] = {"from": (old or {}).get("from", path), "backup": (old or {}).get("backup") or op["backup"], "new": False}
        out = []
        for path, row in [*files.items(), *((p, {**r, "gone": True}) for p, r in gone.items())]:
            now = self.root / path
            old = self.keep / row["backup"] if row["backup"] else (now if not row["new"] else None)
            before = old.read_bytes() if old and old.is_file() else None
            after = now.read_bytes() if not row.get("gone") and now.is_file() else None
            if before == after and row["from"] == path:
                continue
            state = "supprimé" if row.get("gone") else "nouveau" if row["new"] else "déplacé" if row["from"] != path else "modifié"
            out.append({"path": path, "from": row["from"], "state": state, "before": before, "after": after})
        return sorted(out, key=lambda r: r["path"])

    def diff(self, chemin="", **_):
        rows = [r for r in self.compare() if not chemin or r["path"] == self.rel(self.path(chemin))]
        text = "\n".join(f"{r['path']} : {r['state']}\n{unified(r)[0]}".rstrip() for r in rows)
        return text[:PAGE] + ("\n[… coupé : donne « chemin » pour voir un seul fichier]" if len(text) > PAGE else "") or "Aucun changement pour l'instant."

    def undo(self):
        """Annule les changements, du dernier au premier. Un fichier retouché depuis par la personne n'est jamais écrasé."""
        done, kept = 0, []
        while self.ops:
            op = self.ops[-1]
            p = self.root / op["path"]
            try:
                if op["op"] == "dossier":
                    if p.is_dir() and not any(p.iterdir()):
                        p.rmdir()
                elif op["op"] == "deplace":
                    q = self.root / op["to"]
                    if q.exists() and not p.exists():
                        p.parent.mkdir(parents=True, exist_ok=True)
                        shutil.move(str(q), str(p))
                    elif q.exists():
                        kept.append(op["to"])
                elif op["op"] == "supprime":
                    old = self.keep / op["backup"]
                    if old.exists() and not p.exists():
                        p.parent.mkdir(parents=True, exist_ok=True)
                        shutil.move(str(old), str(p))
                    elif old.exists():
                        kept.append(op["path"])
                elif p.is_file() and digest(p) != op["sha"] and not (op.get("backup") and (self.keep / op["backup"]).is_file() and digest(p) == digest(self.keep / op["backup"])):
                    kept.append(op["path"])
                elif op.get("backup"):
                    if (self.keep / op["backup"]).is_file():
                        p.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(self.keep / op["backup"], p)
                elif p.is_file():
                    self._keep_as(p, f"annule-{len(self.ops):04d}-{p.name}")
                done += 1
            except OSError as exc:
                kept.append(f"{op['path']} ({exc.strerror or 'occupé'})")
            self.ops.pop()
            self.saved()
        return {"undone": done, "kept": kept}


def unified(row, context=3, limit=400_000):
    """Lignes changées d'un fichier : (texte au format diff, lignes ajoutées, lignes retirées)."""
    import difflib
    sides = []
    for raw in (row["before"], row["after"]):
        if raw is None:
            sides.append([])
            continue
        if b"\x00" in raw[:4096] or len(raw) > limit * 5:
            return "(fichier qui n'est pas du texte, ou trop gros)", 0, 0
        sides.append(raw.decode("utf-8", "replace").replace("\r\n", "\n").split("\n"))
    lines = list(difflib.unified_diff(*sides, lineterm="", n=context))[2:]
    text = "\n".join(lines)
    return (text[:limit] + ("\n[… coupé]" if len(text) > limit else ""), sum(x.startswith("+") for x in lines), sum(x.startswith("-") for x in lines))


def folder_tools(f):
    return [
        Tool("lister", "dossier", "lire", "fichiers du dossier confié et de ses sous-dossiers.", f.list, {"chemin?": "", "motif?": "par exemple *.py"}),
        Tool("plan_du_code", "dossier", "lire", "d'un dossier : ses fichiers de code et leur rôle. D'un fichier : ses fonctions et leurs lignes. À lire en premier.", f.outline, {"chemin?": ""}),
        Tool("chercher_code", "dossier", "lire", "toutes les lignes qui contiennent un texte exact, avec fichier et numéro de ligne.", f.grep, {"texte": "", "chemin?": "", "fichiers?": "par exemple *.js"}),
        Tool("lire_lignes", "dossier", "lire", "lignes numérotées d'un fichier de code ou de texte.", f.lines, {"chemin": "", "debut?": "", "nombre?": ""}),
        Tool("lire_fichier", "dossier", "lire", "texte d'un fichier : PDF, Word, Excel, LibreOffice, image, code, ou contenu d'une archive…", f.read, {"chemin": "", "debut?": ""}),
        Tool("chercher", "dossier", "lire", "fichiers dont le nom ou le contenu contient un texte.", f.find, {"texte": "", "chemin?": ""}),
        Tool("ecrire_fichier", "ecriture", "ecrire", "crée ou remplace un fichier entier. Pour .xlsx et .ods, donne du CSV avec « ; ». Pour .pdf, .docx, .pptx, .odt, .rtf et .epub, donne du Markdown.", f.write,
             {"chemin": "", "contenu": ""}),
        Tool("ajouter_texte", "ecriture", "ecrire", "ajoute des lignes à la fin d'un .csv, .txt ou .md. Utile pour un long tableau, ligne par ligne.", f.append, {"chemin": "", "texte": ""}),
        Tool("remplacer_texte", "ecriture", "ecrire", "remplace un passage exact et unique d'un fichier texte.", f.replace, {"chemin": "", "ancien": "", "nouveau?": ""}),
        Tool("remplacer_lignes", "ecriture", "ecrire", "remplace les lignes debut à fin d'un fichier de code, après les avoir lues. fin = debut - 1 insère sans rien remplacer. Sans contenu, les lignes sont supprimées.",
             f.replace_lines, {"chemin": "", "debut": "", "fin": "", "contenu?": "sans les numéros de ligne"}),
        Tool("voir_changements", "ecriture", "lire", "avant et après de ce que tu as changé dans ce travail. À relire avant de finir.", f.diff, {"chemin?": ""}),
        Tool("convertir", "ecriture", "ecrire", "fabrique un fichier d'un autre format, par exemple tableau.csv vers tableau.xlsx, ou rapport.md vers rapport.pdf.", f.convert, {"source": "", "destination": ""}),
        Tool("compresser", "ecriture", "ecrire", "met un fichier ou un dossier dans une archive .zip, .tar.gz ou .7z.", f.pack, {"source": "", "destination": ""}),
        Tool("extraire", "ecriture", "ecrire", "extrait une archive dans un sous-dossier, sans remplacer de fichier.", f.unpack, {"source": "", "destination": ""}),
        Tool("deplacer", "ecriture", "ecrire", "déplace ou renomme.", f.move, {"source": "", "destination": ""}),
        Tool("copier", "ecriture", "ecrire", "copie un fichier.", f.copy, {"source": "", "destination": ""}),
        Tool("creer_dossier", "ecriture", "ecrire", "crée un sous-dossier.", f.mkdir, {"chemin": ""}),
        Tool("supprimer", "ecriture", "ecrire", "met à la corbeille d'Atlas. Seulement si le but le demande.", f.delete, {"chemin": ""}),
    ]


# ---------------------------------------------------------------------------- Internet, calcul, code, mémoire, connecteurs
class Web:
    """Lecture d'Internet. Une adresse inventée par le modèle pourrait emporter des données : seules celles déjà vues sont ouvertes."""

    def __init__(self, goal, seen=None):
        self.seen = seen if seen is not None else []
        self.learn(urls_in(goal))

    def learn(self, urls):
        for u in urls:
            u = u.rstrip(".,;)")
            if u not in self.seen:
                self.seen.append(u)
        del self.seen[:-300]

    def search(self, requete, **_):
        q = clean_query(str(requete))
        if not q:
            raise ToolError("Requête vide, ou qui contient une donnée personnelle.")
        try:
            rows = search(q)
        except WebError as exc:
            raise ToolError(str(exc)) from exc
        self.learn(r["url"] for r in rows)
        return "\n\n".join(f"{r['title']}\n{r['url']}\n{r['text'][:400]}" for r in rows) or "Aucun résultat."

    def read(self, adresse, **_):
        url = str(adresse).strip()
        if url not in self.seen:
            raise ToolError("Ouvre seulement une adresse donnée par la personne ou trouvée par chercher_web.")
        try:
            page = read_page(url, check=public_target, limit=PAGE)
        except WebError as exc:
            raise ToolError(str(exc)) from exc
        self.learn(urls_in(page["text"]))
        return f"{page['title']}\n{page['url']}\n\n{page['text']}"


def web_tools(web):
    return [Tool("chercher_web", "web", "lire", "cherche sur Internet. Aucune donnée personnelle dans la requête.", web.search, {"requete": ""}),
            Tool("lire_page", "web", "lire", "texte d'une page trouvée par chercher_web.", web.read, {"adresse": ""})]


def basic_tools(memory, run_code):
    def compute(calcul, **_):
        try:
            return str(calculate(str(calcul)))
        except (ValueError, SyntaxError, OverflowError, ZeroDivisionError) as exc:
            raise ToolError(f"Calcul impossible : {exc}") from exc

    def recall(question, **_):
        rows = memory.retrieve(str(question), limit=4)
        return "\n\n".join(f"{r['title']}\n{r['text'][:1200]}" for r in rows) or "Rien dans la mémoire locale."

    def code(programme, **_):
        r = run_code("python", str(programme))
        return ("Réussi" if r.get("ok") else f"Échec ({r.get('reason') or r.get('exit_code')})") + "\n" + str(r.get("log", ""))[-4000:]
    return [Tool("calculer", "", "lire", "calcul exact, par exemple (12.5+8)*1.2. Toujours l'utiliser pour les totaux.", compute, {"calcul": ""}),
            Tool("chercher_memoire", "memoire", "lire", "notes et documents de la mémoire d'Atlas.", recall, {"question": ""}),
            Tool("lancer_python", "code", "lire", "lance un programme Python isolé, sans Internet ni accès aux fichiers. Écris les données dans le programme et affiche le résultat.", code,
                 {"programme": ""})]


def connector_tools(connectors, errors, goal=""):
    """Outils MCP activés, ceux des connecteurs utiles au but d'abord. « Toujours autoriser » reste valable ; « Demander » demande à chaque fois."""
    out = []
    only = connectors.choose(goal, limit=4) if goal else []
    for name, t in connectors.tool_specs(errors, only=only or None, text=goal, limit=40).items():
        def run(_t=t, **arguments):
            r = connectors.call(_t["server"], _t["tool"], arguments)
            if r["error"]:
                raise ToolError(r["text"][:1000])
            return r["text"]
        shape = t["spec"]["function"]["parameters"]
        required = shape.get("required") or []
        args = {k + ("" if k in required else "?"): str((v or {}).get("description", ""))[:120] for k, v in list((shape.get("properties") or {}).items())[:12]}
        tool = Tool(name, "connecteurs", "lire" if t["policy"] == "auto" else "demander", t["spec"]["function"]["description"][:200], run, args, label=t["label"])
        tool.origin = (t["server"], t["tool"])
        tool.clean = lambda data, allowed={k.rstrip("?") for k in shape.get("properties") or {}}: {k: v for k, v in (data or {}).items() if k in allowed} if isinstance(data, dict) else {}
        out.append(tool)
    return out
