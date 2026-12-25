"""Outils du mode agent (v0.36.0) : ce qu'Atlas peut faire tout seul, avec un niveau de prudence écrit dans le code.

Trois niveaux, qu'aucune IA ne peut changer :
- ``lire`` : sans effet, fait directement ;
- ``ecrire`` : change le dossier confié ; l'état d'avant est toujours gardé, donc annulable ;
- ``demander`` : sort du dossier (envoyer, acheter, supprimer en ligne…) : accord demandé à chaque fois, jamais mémorisé.

Un outil fait partie d'un groupe. Une tâche n'a que les groupes que la personne lui a donnés.
"""
import hashlib
import os
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from . import archives
from .assistant import calculate, clean_query
from .files import WINDOWS_RESERVED, CannotCreate, build, extract, safe_name
from .web import WebError, public_target, read_page, search, urls_in

GROUPS = {"dossier": "Lire le dossier", "ecriture": "Modifier le dossier", "web": "Chercher et lire sur Internet", "code": "Lancer un programme dans le bac à sable",
          "memoire": "Lire ma mémoire locale", "connecteurs": "Utiliser mes connecteurs", "google": "Lire Gmail, Agenda et Drive",
          "google_ecrire": "Préparer des changements dans Google", "navigateur": "Utiliser le navigateur d'Atlas", "pc": "Utiliser mes logiciels"}
MAX_READ = 25 * 1024 * 1024
MAX_WRITE = 2_000_000
PAGE = 6000
MAX_LIST = 200
RESERVED = re.compile(r"\s*(" + "|".join(map(re.escape, sorted(WINDOWS_RESERVED | {"conin$", "conout$"}))) + r"|(?:com|lpt)[¹²³])\s*(?:[.:]|$)", re.I)

# Mots d'un bouton qui engage la personne : Atlas s'arrête et demande, même sur un site ou un logiciel autorisé.
SENSITIVE = re.compile(r"\b(achet|pay|command|valid|confirm|envoy|envoi|publi|post|suppr|effac|desinstall|desabonn|resili|sign|souscri|inscri|reserv|transf|vir(?:er|ement)|"
                       r"accept|autoris|approuv|poursuiv|termin|enregistr|formater|reinitialis|"
                       r"buy|purchase|checkout|order|submit|send|publish|delete|remove|uninstall|erase|confirm|subscribe|book|transfer|agree|allow|approve|continue|save|share|partag|ok|oui|yes)", re.I)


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
            raise ValueError("Ce dossier contient les fichiers d'Atlas : il ne peut pas être confié à l'agent.")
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
                             and d not in (".git", "node_modules", "__pycache__"))
            for name in sorted(files):
                p = Path(folder) / name
                if not p.is_symlink():
                    yield p

    # ----- lecture
    def list(self, chemin=".", **_):
        top = self.path(chemin)
        if not top.is_dir():
            raise ToolError("Ce n'est pas un dossier.")
        rows, total = [], 0
        for p in self.walk(top):
            total += 1
            if len(rows) < MAX_LIST:
                rows.append(f"{self.rel(p)} ({max(1, p.stat().st_size // 1024)} Ko)")
        empty = [self.rel(d) + "/ (dossier vide)" for d in sorted(top.iterdir()) if d.is_dir() and not d.is_symlink() and not any(d.iterdir())][:20]
        return "\n".join(rows + empty) + (f"\n… et {total - len(rows)} autres fichiers" if total > len(rows) else "") or "(dossier vide)"

    def text(self, p):
        if not p.is_file():
            raise ToolError(f"Fichier introuvable : {self.rel(p)}")
        if p.stat().st_size > MAX_READ:
            raise ToolError("Fichier de plus de 25 Mo : trop gros à lire.")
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
            if p.stat().st_size > 5 * 1024 * 1024 or p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff"):
                continue
            try:
                body = extract(p.name, p.read_bytes())[1]
            except Exception:
                continue
            i = fold(body).find(want)
            if i >= 0:
                hits.append(f"{self.rel(p)} : …{' '.join(body[max(0, i - 60):i + 120].split())}…")
        return "\n".join(hits) or "Aucun fichier trouvé."

    # ----- changements, tous annulables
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
        return self.put(p, self._made(p, str(contenu)))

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
        if p.suffix.lower() in (".docx", ".xlsx", ".pptx", ".pdf", ".odt", ".ods", ".odp", ".rtf", ".epub") or archives.archive_ext(p.name):
            raise ToolError("Ajoute dans un fichier .csv ou .txt, puis utilise convertir.")
        before = self._plain(p) if p.exists() else ""
        return self.put(p, (before + ("\n" if before and not before.endswith("\n") else "") + str(texte) + "\n").encode("utf-8"))

    def _plain(self, p):
        try:
            return p.read_bytes().decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ToolError("Ce n'est pas un fichier texte en UTF-8.") from exc

    def replace(self, chemin, ancien, nouveau="", **_):
        p = self.path(chemin)
        if not p.is_file():
            raise ToolError("Fichier introuvable.")
        body = self._plain(p)
        n = body.count(str(ancien))
        if n != 1:
            raise ToolError("Texte introuvable : relis le fichier." if not n else f"Ce texte apparaît {n} fois : donne un passage plus long.")
        return self.put(p, body.replace(str(ancien), str(nouveau)).encode("utf-8"))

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
            if total > archives.MAX_TOTAL or len(files) >= archives.MAX_ENTRIES:
                raise ToolError("Trop de fichiers pour une seule archive (200 Mo au plus) : fais-en plusieurs.")
            files.append((f.name if p.is_file() else f.relative_to(p).as_posix(), f.read_bytes()))
        if not files:
            raise ToolError("Ce dossier est vide.")
        try:
            data = archives.make_archive(ext, files)
        except ValueError as exc:
            raise ToolError(str(exc)) from exc
        return self.put(q, data, archives.MAX_TOTAL + 10_000_000) + f", {len(files)} fichier(s) dedans"

    def unpack(self, source, destination, **_):
        """Extrait une archive dans un sous-dossier. Rien n'est lancé, et aucun fichier existant n'est remplacé."""
        p, q = self.path(source), self.path(destination, new=True)
        if not p.is_file() or not archives.archive_ext(p.name):
            raise ToolError("Ce n'est pas une archive.")
        if p.stat().st_size > MAX_READ:
            raise ToolError("Archive de plus de 25 Mo.")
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
            self.put(target, data, archives.MAX_MEMBER)
            done.append(self.rel(target))
        return (f"{len(done)} fichier(s) extrait(s) :\n" + "\n".join(done[:60]) + ("\n…" if len(done) > 60 else "")
                + (f"\nLaissés de côté (déjà présents, trop gros ou illisibles) : {', '.join(left[:20])}" if left else "") + (f"\n{cut}" if cut else ""))

    def move(self, source, destination, **_):
        p, q = self.path(source), self.path(destination, new=True)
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
        p, q = self.path(source), self.path(destination, new=True)
        if not p.is_file():
            raise ToolError("Fichier introuvable.")
        if q.is_dir():
            q = q / p.name
        if q.exists():
            raise ToolError(f"{self.rel(q)} existe déjà.")
        if p.stat().st_size > MAX_READ:
            raise ToolError("Fichier de plus de 25 Mo.")
        self._parents(q)
        self._note({"op": "cree", "path": self.rel(q), "backup": None, "sha": digest(p)})
        shutil.copy2(p, q)
        return f"Copié : {self.rel(q)}"

    def mkdir(self, chemin, **_):
        p = self.path(chemin, new=True)
        if p.exists():
            return "Ce dossier existe déjà."
        self._parents(p / "x")
        return f"Dossier créé : {self.rel(p)}"

    def delete(self, chemin, **_):
        p = self.path(chemin)
        if p == self.root or not p.exists():
            raise ToolError("Fichier introuvable.")
        rel, name = self.rel(p), f"{len(self.ops):04d}-{p.name}"
        self._note({"op": "supprime", "path": rel, "backup": name})
        self._keep_as(p, name)
        return f"Mis à la corbeille d'Atlas : {rel}"

    def _keep_as(self, p, name):
        self.keep.mkdir(parents=True, exist_ok=True)
        shutil.move(str(p), str(self.keep / name))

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


def folder_tools(f):
    return [
        Tool("lister", "dossier", "lire", "fichiers du dossier confié et de ses sous-dossiers.", f.list, {"chemin?": ""}),
        Tool("lire_fichier", "dossier", "lire", "texte d'un fichier : PDF, Word, Excel, LibreOffice, image, code, ou contenu d'une archive…", f.read, {"chemin": "", "debut?": ""}),
        Tool("chercher", "dossier", "lire", "fichiers dont le nom ou le contenu contient un texte.", f.find, {"texte": "", "chemin?": ""}),
        Tool("ecrire_fichier", "ecriture", "ecrire", "crée ou remplace un fichier entier. Pour .xlsx et .ods, donne du CSV avec « ; ». Pour .pdf, .docx, .pptx, .odt, .rtf et .epub, donne du Markdown.", f.write,
             {"chemin": "", "contenu": ""}),
        Tool("ajouter_texte", "ecriture", "ecrire", "ajoute des lignes à la fin d'un .csv, .txt ou .md. Utile pour un long tableau, ligne par ligne.", f.append, {"chemin": "", "texte": ""}),
        Tool("remplacer_texte", "ecriture", "ecrire", "remplace un passage exact et unique d'un fichier texte.", f.replace, {"chemin": "", "ancien": "", "nouveau?": ""}),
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


def connector_tools(connectors, errors):
    """Outils MCP activés. « Toujours autoriser » reste valable ; « Demander » demande à chaque fois."""
    out = []
    for name, t in connectors.tool_specs(errors).items():
        def run(_t=t, **arguments):
            r = connectors.call(_t["server"], _t["tool"], arguments)
            if r["error"]:
                raise ToolError(r["text"][:1000])
            return r["text"]
        shape = t["spec"]["function"]["parameters"]
        required = shape.get("required") or []
        args = {k + ("" if k in required else "?"): str((v or {}).get("description", ""))[:120] for k, v in list((shape.get("properties") or {}).items())[:12]}
        tool = Tool(name, "connecteurs", "lire" if t["policy"] == "auto" else "demander", t["spec"]["function"]["description"][:200], run, args, label=t["label"])
        tool.clean = lambda data, allowed={k.rstrip("?") for k in shape.get("properties") or {}}: {k: v for k, v in (data or {}).items() if k in allowed} if isinstance(data, dict) else {}
        out.append(tool)
    return out
