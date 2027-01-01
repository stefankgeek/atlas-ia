"""Index du contenu de la mémoire (v0.74.0) : de quoi parle chaque texte, et quels mots vont ensemble.

Problème de départ : « complète le code au maximum » ramenait un dossier nommé « Complete », et « faire payer le joueur » ne trouvait pas ``removeMoney``.
Trois choses, toutes locales, tirées du texte et jamais du nom d'un fichier importé :
- une carte par texte : son genre (code, panne, annonce, guide) et ses termes importants, sans IA ;
- un lexique : les mots souvent écrits ensemble dans les fiches et les pages apprises, que la personne peut corriger ;
- des vecteurs de sens, calculés par un petit modèle sur le processeur. Ils relient une question en français à du code ou à de l'anglais.

v0.88.0 : « Tout reprendre en entier » indexe chaque texte du début à la fin, au lieu de quelques passages des plus longs. Les anciens vecteurs servent jusqu'à leur remplacement.

Tout est rangé à part, dans ``sens.sqlite3`` : ce fichier se recalcule, la mémoire n'est jamais modifiée. Un texte modifié est indexé de nouveau.
Fiches d'Atlas et pages apprises d'abord, documents en dernier. Le chat, « Configuration » et « Garder Windows fluide » passent avant.
"""
import collections
import contextlib
import hashlib
import json
import math
import re
import sqlite3
import threading
import time
from pathlib import Path

from .background import Job, Stopped
from .mesdonnees import INDEX_BACK
from .memory import ASKING, LIGHT, MINE, PENDING, STOP, subject
from .worker import secure_write

MODEL, MODEL_SIZE = "embeddinggemma", "622 Mo"
DIM = 512                               # le modèle permet de garder le début du vecteur : 512 octets par passage au lieu de 3 072
FEW, MANY = 3, 8                        # passages lus par document importé ; par fiche, page ou note, tant que la personne n'a pas demandé l'index complet
BATCH = 8
READ = 20000                            # caractères lus pour la carte d'un texte
SHEETS = (MINE, PENDING, "savoir-faire", "leçon en ligne", "experience projet")
PAGES = ("web automatique", "source web")
LOW, HIGH = 0.20, 0.36                  # sens : en dessous, hors sujet même avec des mots communs ; au-dessus, bon même sans mot commun
METHOD = f"1:{FEW}/{MANY}:{DIM}:int8"      # découpage, dimension et type des vecteurs : tout changement les fait recalculer
FAILURES = 5

CODE = re.compile(r"(?m)^\s*(?:import |from \w+ import|#include|local \w+|function\b|def \w+|class \w+|const |let |var |public |fx_version|<\?php|end\b|return\b|</?\w+[^>]*>\s*$|[}\])]+[;,]?\s*$|[\w.:]+\(.*\)\s*$|.*[;{]\s*$)")
KINDS = (("annonce", re.compile(r"\[(?:free|paid|release|standalone|esx|qb\w*)\]|\breleases\b|\b\d+(?:[.,]\d+)? ?(?:€|\$|eur|usd)\b|\bin stock\b|\bacheter maintenant\b", re.I)),
         ("panne", re.compile(r"\b(?:pannes?|crash\w*|erreurs?|errors?|d[ée]pannage|troubleshoot\w*|ne (?:marche|fonctionne) (?:pas|plus)|instabilit\w+|bugs?|probl[èe]mes?)\b", re.I)),
         ("guide", re.compile(r"\b(?:installation|install|tutoriel|tutorial|guide|[ée]tapes?|m[ée]thode|configur\w+|usage|exemple|example|how to|comment)\b", re.I)))
# Mots de mise en page des fiches et des sites : présents partout, ils ne relient rien.
COMMON = STOP | ASKING | LIGHT | set("""http https www com org net html site page web source sources theme notes note verifier appris fiche fiches titre auteur date lien liens passage extrait savoir contenu
panne pannes solution solutions methode mesurer true false null none return self this function local end then else class def new get set you your with are not can use using used all has have from into when more about
cookie cookies menu accueil login contact copyright javascript peut doit permet plusieurs ainsi egalement selon afin ete sous partie type niveau ligne""".split())


def terms(text, limit=60):
    """Mots utiles d'un texte, les plus écrits d'abord."""
    count = collections.Counter()
    for line in text[:READ].splitlines():
        count.update(w for w in subject(line) if w not in COMMON and 3 <= len(w) <= 24 and not w.isdigit())
    return [w for w, _ in count.most_common(limit)]


def genre(title, text, kind):
    """Ce que contient le texte. Le nom d'un fichier importé ne compte pas ; le titre d'une page ou d'une fiche, si."""
    lines = [x for x in text[:READ].splitlines() if x.strip()]
    if lines and sum(bool(CODE.match(x)) for x in lines) >= .35 * len(lines):
        return "code"
    head = "" if kind == "document" else title.partition(" : ")[2] or title
    for name, rule in KINDS:
        if rule.search(head) or len(rule.findall(text[:READ])) > max(2, len(text[:READ]) / 700):
            return name
    return "texte"


def spread(rows, count):
    """``count`` passages répartis du début à la fin."""
    return rows if len(rows) <= count else [rows[i * len(rows) // count] for i in range(count)]


class Sense(Job):
    FILE = "sens.json"
    ALWAYS_PATIENT = True

    def __init__(self, path, share, memory):
        self.memory, self.db = memory, Path(path) / "sens.sqlite3"
        self.on, self.paused, self.note, self.complete = False, False, "", False      # ``complete`` : chaque texte en entier
        self.light = lambda: False              # une reprise est en cours : seuls les textes nouveaux ou changés, aussitôt ; les anciens à la fin, pour ne pas les faire deux fois
        self.fixes = {}                         # corrections du lexique : {(a, b) triés: {"lie", "date", "origine"}}
        self.total = self.left = self.errors = 0
        self.speed, self.current, self.waiting = collections.deque(maxlen=20), "", False
        self.ready_model, self.asked_at, self.sure = None, 0.0, False
        self.table, self.stale, self.guard = None, True, threading.RLock()
        self.last_query, self.counted = ("", None), None
        self.back, self.reused = Path(path) / INDEX_BACK, 0      # index repris d'une sauvegarde ; textes repris sans calcul
        try:
            raw = json.loads((Path(path) / self.FILE).read_text(encoding="utf-8"))
            self.on, self.paused, self.note = raw.get("actif") is True, raw.get("pause") is True, str(raw.get("note", ""))[:300]
            self.complete = raw.get("complet") is True
            self.fixes = {tuple(sorted((str(x["a"]), str(x["b"])))): {"lie": x["lie"] is True, "date": float(x["date"]), "origine": str(x["origine"])} for x in raw.get("lexique", [])}
        except (OSError, ValueError, TypeError, AttributeError, KeyError):
            pass
        with self._db() as c:
            c.executescript("""
                CREATE TABLE IF NOT EXISTS textes(note INTEGER PRIMARY KEY, vu REAL NOT NULL, empreinte TEXT NOT NULL, genre TEXT NOT NULL, termes TEXT NOT NULL, modele TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS reglages(cle TEXT PRIMARY KEY, valeur TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS vecteurs(piece INTEGER PRIMARY KEY, note INTEGER NOT NULL, v BLOB NOT NULL);
                CREATE INDEX IF NOT EXISTS vecteurs_note ON vecteurs(note);
                CREATE INDEX IF NOT EXISTS textes_empreinte ON textes(empreinte);
                CREATE TABLE IF NOT EXISTS lexique(a TEXT NOT NULL, b TEXT NOT NULL, force REAL NOT NULL, PRIMARY KEY(a,b)) WITHOUT ROWID;
            """)
            if "complet" not in [r[1] for r in c.execute("PRAGMA table_info(textes)")]:
                c.execute("ALTER TABLE textes ADD COLUMN complet INTEGER NOT NULL DEFAULT 0")     # 1 : tous ses passages sont là ; -1 : à refaire du début
        self.helpers = lambda kind, model: {}          # v0.82.0 : autres PC qui calculent aussi des vecteurs, branchés par le mini-datacenter
        super().__init__(path, share)

    @contextlib.contextmanager
    def _db(self):
        """Base de l'index, avec la mémoire ouverte à côté, seulement lue. Un index abîmé est refait : il ne contient rien d'unique."""
        c = sqlite3.connect(self.db, timeout=20)
        try:
            c.row_factory = sqlite3.Row
            try:
                c.execute("SELECT count(*) FROM sqlite_master").fetchone()
            except sqlite3.DatabaseError:
                c.close()
                self.db.unlink(missing_ok=True)
                c = sqlite3.connect(self.db, timeout=20)
                c.row_factory = sqlite3.Row
            c.execute("ATTACH DATABASE ? AS mem", (str(self.memory.db),))
            with c:
                yield c
        finally:
            c.close()

    @staticmethod
    def clean(data):
        return {}

    def _save(self):
        with self.lock:
            secure_write(self.path, json.dumps({"actif": self.on, "pause": self.paused, "note": self.note, "complet": self.complete, "lexique": [{"a": a, "b": b, **v} for (a, b), v in self.fixes.items()]}, ensure_ascii=False).encode())

    # ----- modèle -----
    def model(self):
        """Nom du modèle de sens installé, ou "". Relu au plus toutes les 20 secondes."""
        if self.ready_model is None or time.monotonic() - self.asked_at > (20 if self.sure else 2):
            try:
                tags = self.share.engine.tags()
                self.ready_model, self.sure = MODEL if MODEL in tags or MODEL + ":latest" in tags else "", True
            except Exception:
                self.ready_model = self.ready_model or ""       # moteur pas prêt ou occupé : ce n'est pas « modèle absent »
            self.asked_at = time.monotonic()
        return self.ready_model

    def vectors(self, texts, timeout=120, ask=None):
        import numpy as np
        rows = np.asarray(ask(texts, self.check) if ask else self.share.engine.embed(MODEL, texts, timeout), dtype=np.float32)
        if rows.ndim != 2 or len(rows) != len(texts) or rows.shape[1] < DIM:
            raise ValueError("réponse incomplète")
        rows = rows[:, :DIM]
        size = np.linalg.norm(rows, axis=1, keepdims=True)
        if not np.isfinite(size).all() or (size == 0).any():
            raise ValueError("réponse illisible")
        return rows / size

    # ----- boutons -----
    def start(self, download=False):
        self._may_start()
        if not self.model() and download:
            engine = self.share.engine
            engine.ensure()
            engine.launch({"kind": "modele", "name": MODEL}, f"Téléchargement de {MODEL}…")
            self.waiting = True
            threading.Thread(target=self._after_download, daemon=True).start()
            return self.status()
        if not self.model() and download is not None:
            return {**self.status(), "need": MODEL, "size": MODEL_SIZE}
        return self._resume()                        # ``download=None`` : cartes et lexique seulement

    def _after_download(self):
        engine = self.share.engine
        while engine.download["active"]:
            if self.closing.wait(1):
                return
        self.waiting, self.ready_model = False, None
        if self.model():
            self._resume()
        else:
            self.note = "Le téléchargement ne s'est pas terminé. Appuie de nouveau sur « Créer l'index »."

    def blocked(self):
        """Ce qui empêche de démarrer : « arret » (Tout arrêter), « strict » (indépendance stricte), ou ""."""
        return "arret" if self.share.halted else "" if self.allowed() else "strict"

    def _may_start(self):
        if self.share.halted:
            raise ValueError("Tout est arrêté : appuie d'abord sur « Reprendre ».")
        if not self.allowed():
            raise ValueError("Mode indépendance stricte : l'index attend un autre mode.")

    def _resume(self):
        with self.lock:
            self.on, self.paused, self.note, self.errors = True, False, "", 0
            self._save()
            self._go()
        return self.status()

    def pause(self, value):
        if not value:
            self._may_start()
            return self._resume()
        with self.lock:
            self.paused, self.note = True, ""
            self._save()
        self.halt()
        return self.status()

    def partial(self):
        """(textes dont une partie manque à l'index, passages qui manquent, tous les passages)."""
        with self._db() as c:
            missing = c.execute("SELECT count(*),coalesce(sum(p.k-coalesce(v.k,0)),0) FROM textes t JOIN mem.notes n ON n.id=t.note AND n.off=0 JOIN (SELECT note,count(*) k FROM mem.pieces GROUP BY note) p ON p.note=t.note "
                                "LEFT JOIN (SELECT note,count(*) k FROM vecteurs GROUP BY note) v ON v.note=t.note WHERE t.modele<>'' AND p.k>coalesce(v.k,0)").fetchone()
            return missing[0], missing[1], c.execute("SELECT count(*) FROM mem.pieces p JOIN mem.notes n ON n.id=p.note AND n.off=0").fetchone()[0]

    def pace(self):
        """Secondes par texte mesurées depuis l'ouverture d'Atlas, ou 0."""
        return sum(self.speed) / len(self.speed) if len(self.speed) >= 10 else 0

    def whole(self, redo=False, before=0):
        """Indexe chaque texte du début à la fin, maintenant et à l'avenir. ``redo`` : recalcule aussi ce qui est déjà complet, sauf les textes changés depuis ``before``. Se met en pause et reprend comme l'index."""
        self._may_start()
        if not self.model():
            raise ValueError("Crée d'abord l'index avec la recherche par le sens : « Mémoire locale », « Créer l'index ».")
        with self._db() as c:
            if redo:
                c.execute("UPDATE textes SET complet=-1 WHERE complet<1 OR ?=0 OR vu<?", (before, before))
            else:
                c.execute("UPDATE textes SET complet=1 WHERE modele<>'' AND complet=0 AND (SELECT count(*) FROM mem.pieces p WHERE p.note=textes.note)<=(SELECT count(*) FROM vecteurs v WHERE v.note=textes.note)")
        self.complete = True
        if self.running:
            self.left, self.total = self._count()
        return self._resume()

    def give_up(self):
        """Nouveau calcul abandonné : les vecteurs déjà là servent, seuls les passages manquants restent à faire."""
        with self._db() as c:
            c.execute("UPDATE textes SET complet=0 WHERE complet<0")
        return self.whole() if self.complete else self._resume()

    def erase(self):
        """Efface l'index et ses vecteurs. La mémoire et les liens corrigés par la personne restent."""
        with self.lock:
            self.on = self.paused = self.complete = False
            self.note = "Index effacé. Tes textes sont toujours là."
            self._save()
        self.halt()
        if self.worker and self.worker.is_alive() and self.worker is not threading.current_thread():
            self.worker.join(timeout=30)
        with self._db() as c:
            for t in ("textes", "vecteurs", "lexique"):
                c.execute(f"DELETE FROM {t}")
        with contextlib.closing(sqlite3.connect(self.db)) as c:
            c.execute("VACUUM")
        self.stale = True
        return self.status()

    def _go(self):
        if not self.running and not self.closing.is_set():
            self.launch("Lecture des textes", self._work)

    def tick(self, now=None):
        """Suite après un redémarrage, et textes ajoutés ou modifiés depuis."""
        if not self.on or self.paused or self.running or self.share.halted or not self.allowed():
            return False
        self.model()
        if not self.sure or not self._todo(1):                  # au démarrage d'Atlas, l'index attend le moteur
            return False
        with self.lock:
            if self.running:
                return False
            self._go()
        return True

    MANY = 20                           # en dessous, l'index se met à jour sans rien faire attendre

    def busy(self, always=False):
        """Un gros index avance en ce moment : les autres travaux de fond attendent. En pause, bloqué ou en attente, il ne retient personne.
        ``always`` : même pour quelques textes."""
        return self.running and not self.resting and not self.paused and not self.share.halted and self.allowed() and self.left >= (1 if always else self.MANY)

    def _scheduler(self):
        """v0.75.1 : une fiche créée ou modifiée, d'où qu'elle vienne, part à l'index en quelques secondes."""
        seen, turn = None, 0
        while not self.closing.wait(3):
            turn += 1
            try:
                if not self.on or self.paused or self.running:
                    continue
                with self.memory.connect() as c:
                    now = tuple(c.execute("SELECT (SELECT max(id) FROM notes),(SELECT max(updated) FROM notes)").fetchone())
                if now != seen or turn % 7 == 0:            # sinon toutes les 20 secondes, pour une fiche rallumée
                    self.tick()
                    seen = now if not (self.share.halted or self.running) else None
            except Exception as exc:
                self.message = str(exc)[:300]

    # ----- indexation -----
    @property
    def TODO(self):
        return (" FROM mem.notes n LEFT JOIN textes t ON t.note=n.id WHERE n.off=0 AND (t.note IS NULL OR t.vu<>n.updated OR (?1<>'' AND t.modele<>?1)"
                + (" OR (?1<>'' AND t.complet<1)" if self.complete and not self.light() else "") + ")")

    def _todo(self, limit):
        order = f"CASE WHEN n.kind IN ({','.join('?' * len(SHEETS))}) THEN 0 WHEN n.kind IN ({','.join('?' * len(PAGES))}) THEN 1 WHEN n.kind<>'document' THEN 2 ELSE 3 END"
        with self._db() as c:
            return [r[0] for r in c.execute(f"SELECT n.id{self.TODO} ORDER BY {order},n.id LIMIT ?", (self.model(), *SHEETS, *PAGES, limit))]

    def _count(self):
        with self._db() as c:
            return c.execute("SELECT count(*)" + self.TODO, (self.model(),)).fetchone()[0], c.execute("SELECT count(*) FROM mem.notes WHERE off=0").fetchone()[0]

    def _calm(self):
        """Le chat, la souris et « Tout arrêter » passent avant."""
        while True:
            self.check()
            self.resting = self.share.calm is not None and self.share.calm.waits(self)
            if not (self.resting or self.share.halted or self.share.lock.locked()):
                return
            self.cancel.wait(.5)

    def _work(self):
        misses, model, end = 0, self.model(), time.monotonic() + 60
        try:
            while not self.sure and time.monotonic() < end:
                self.check()
                self.cancel.wait(1)
                model = self.model()
            with self._db() as c:
                for t in ("textes", "vecteurs"):
                    c.execute(f"DELETE FROM {t} WHERE note NOT IN (SELECT id FROM mem.notes)")
            self._same_model(model)
            self.reused, back = 0, bool(model) and self._open_back()
            self.left, self.total = self._count()
            while ids := self._todo(20):                # peu à la fois : une fiche créée pendant un long index passe avant les documents
                done = self._with_others(ids, model, back) if model and self.left > self.MANY else 0
                for ident in ids:
                    self._calm()
                    if not self.allowed():
                        return
                    if bool(self.model()) != bool(model):           # modèle ajouté ou retiré en route
                        model = self.model()
                        self._same_model(model)
                    begin = time.monotonic()
                    try:
                        done += self._read(ident, model, back)
                        misses = 0
                    except (Stopped, sqlite3.Error):
                        raise
                    except Exception as exc:
                        self.check()
                        misses, self.errors = misses + 1, self.errors + 1
                        if misses >= FAILURES:
                            raise ValueError(f"le modèle de sens ne répond pas ({str(exc)[:120]}). Appuie sur « Reprendre » pour réessayer.") from exc
                        continue
                    took = time.monotonic() - begin
                    self.speed.append(took)
                    self.left = max(0, self.left - 1)
                    self.share.pace(self, took)
                if not done:
                    break                                   # tout ce qui reste échoue : on ne tourne pas en rond
            self._relate()
            if model and not self._todo(1):
                self.back.unlink(missing_ok=True)
            self.note = "Index à jour." + (f" {self.reused} texte(s) en double ou déjà connus, repris sans recalcul." if self.reused else "") + (f" {self.errors} texte(s) en échec, à refaire plus tard." if self.errors else "")
        except Stopped:
            pass
        except Exception as exc:
            with self.lock:
                self.paused, self.note = True, "En pause : " + ("le disque est plein. Libère de la place, puis appuie sur « Reprendre »." if "is full" in str(exc) else str(exc)[:250])
        finally:
            self.current, self.stale = "", True
            self._save()

    def _with_others(self, first, model, back):
        """Mode « Intensif » : les autres PC prennent des textes par la fin, ce PC garde les ``first``. Rend combien ils en ont fait."""
        from .parc.echange import KINDS, NOTES, OWN
        groups = {}
        for kind, name in {**OWN, **NOTES}.items():
            for i in self.helpers(KINDS.get(name, ""), MODEL):
                groups.setdefault(i, []).append(kind)
        if not groups:
            return 0
        busy, done, taken = set(first), [0], threading.Lock()

        def far(i, kinds):
            misses = 0
            while not self.cancel.is_set() and not self.share.halted and self.allowed() and not over.is_set() and misses < 2:
                with taken, self._db() as c:
                    rows = [tuple(r) for r in c.execute(f"SELECT n.id,n.kind{self.TODO} AND n.kind IN ({','.join('?' * len(kinds))}) ORDER BY n.id DESC LIMIT ?", (model, *kinds, len(busy) + 1))]
                    ident, kind = next((x for x in rows if x[0] not in busy), (None, ""))
                    busy.add(ident)
                if ident is None:
                    return
                ask = self.helpers(KINDS[{**OWN, **NOTES}[kind]], MODEL).get(i)
                if not ask:
                    return
                try:
                    self._read(ident, model, back, ask)
                    done[0] += 1
                    self.left = max(0, self.left - 1)
                except Exception:
                    misses += 1                             # ce PC-ci reprendra ce texte
        over = threading.Event()
        team = [threading.Thread(target=far, args=g, daemon=True) for g in groups.items()]
        for t in team:
            t.start()
        try:
            for ident in first:                             # pendant ce temps, ce PC avance de son côté
                self._calm()
                try:
                    self._read(ident, model, back)
                    done[0] += 1
                    self.left = max(0, self.left - 1)
                except (Stopped, sqlite3.Error):
                    raise
                except Exception:
                    self.check()
                    break                                   # la boucle habituelle compte les échecs et décide de la pause
        finally:
            over.set()
            for t in team:
                t.join(60)
        return done[0]

    def _same_model(self, model):
        """Des vecteurs de deux modèles, ou de deux découpages, ne se comparent pas : au moindre changement, tout est recalculé."""
        if not model:
            return
        try:
            mark = next((str(x.get("digest", "")) for x in self.share.engine.model_items() if x.get("name") in (MODEL, MODEL + ":latest")), "")
        except Exception:
            mark = ""
        with self._db() as c:
            old = dict(c.execute("SELECT cle,valeur FROM reglages").fetchall())
            new = {"modele": MODEL, "empreinte": mark or old.get("empreinte", ""), "dimension": str(DIM), "type": "int8", "methode": METHOD}
            if old and (old.get("methode") != METHOD or old.get("empreinte") and old["empreinte"] != new["empreinte"]):
                c.execute("DELETE FROM vecteurs")
                c.execute("DELETE FROM textes")
            c.executemany("INSERT OR REPLACE INTO reglages(cle,valeur) VALUES(?,?)", new.items())

    # Un texte déjà connu, en double ici ou dans une sauvegarde reprise, garde ses vecteurs : rien n'est recalculé.
    def _open_back(self):
        """Prépare l'index repris d'une sauvegarde. Faux s'il n'y en a pas, ou s'il vient d'un autre modèle ou d'un autre découpage."""
        if not self.back.is_file():
            return False
        try:
            with self._db() as c:
                mine = dict(c.execute("SELECT cle,valeur FROM reglages").fetchall())
                fresh = not c.execute("SELECT 1 FROM lexique LIMIT 1").fetchone()
            with contextlib.closing(sqlite3.connect(self.back, timeout=20)) as b:
                old = dict(b.execute("SELECT cle,valeur FROM reglages").fetchall())
                words = b.execute("SELECT a,b,force FROM lexique").fetchall() if fresh else []
                with b:
                    b.execute("CREATE INDEX IF NOT EXISTS textes_empreinte ON textes(empreinte)")
            if words:
                with self._db() as c:
                    c.executemany("INSERT OR IGNORE INTO lexique(a,b,force) VALUES(?,?,?)", words)
            return bool(mine) and all(old.get(k) == mine.get(k) for k in ("modele", "empreinte", "methode"))
        except sqlite3.Error:
            return False                                    # sauvegarde abîmée : l'index se recalcule

    def _known(self, c, note, mark, count, back):
        """Vecteurs déjà calculés pour ce même texte, ou None."""
        doc = note["kind"] == "document"
        twin = c.execute("SELECT t.note FROM textes t JOIN mem.notes m ON m.id=t.note WHERE t.empreinte=? AND t.modele<>'' AND t.vu=m.updated AND t.note<>? AND (m.kind='document')=? AND (? OR m.title=?) LIMIT 1",
                         (mark, note["id"], doc, doc, note["title"])).fetchone()          # le titre d'une fiche entre dans ses vecteurs, pas le nom d'un document
        rows = [r[0] for r in c.execute("SELECT v FROM vecteurs WHERE note=? ORDER BY piece", (twin[0],))] if twin else []
        if len(rows) != count and back:
            try:
                with contextlib.closing(sqlite3.connect(self.back, timeout=20)) as b:
                    for (old,) in b.execute("SELECT note FROM textes WHERE empreinte=? AND modele<>'' LIMIT 5", (mark,)).fetchall():
                        rows = [r[0] for r in b.execute("SELECT v FROM vecteurs WHERE note=? ORDER BY piece", (old,))]
                        if len(rows) == count:
                            break
            except sqlite3.Error:
                rows = []
        return rows if len(rows) == count and all(len(v) == DIM for v in rows) else None

    def _read(self, ident, model, back=False, ask=None):
        with self._db() as c:
            n = c.execute("SELECT id,title,text,kind,updated FROM mem.notes WHERE id=? AND off=0", (ident,)).fetchone()
            pieces = [dict(r) for r in c.execute("SELECT id,text FROM mem.pieces WHERE note=? ORDER BY id", (ident,))] if n and model else []
        if not n:
            return True
        self.current = n["title"]
        chosen = pieces if self.complete else spread(pieces, FEW if n["kind"] == "document" else MANY)
        name = "none" if n["kind"] == "document" else n["title"]
        mark, rows = hashlib.sha256(n["text"].encode("utf-8", "replace")).hexdigest(), None
        have = {}
        if chosen:
            with self._db() as c:
                before = c.execute("SELECT empreinte,modele,complet FROM textes WHERE note=?", (ident,)).fetchone()
                fresh = before is not None and before["complet"] < 0         # la personne a demandé de tout recalculer
                rows = None if fresh else self._known(c, n, mark, len(chosen), back)
                if rows is None and self.complete and not fresh and before is not None and before["empreinte"] == mark and before["modele"] == model:
                    have = {r[0]: r[1] for r in c.execute("SELECT piece,v FROM vecteurs WHERE note=?", (ident,)) if len(r[1]) == DIM}       # seuls les passages manquants sont calculés
        self.reused += rows is not None
        if rows is None:
            todo = [p for p in chosen if p["id"] not in have]
            for i in range(0, len(todo), BATCH):
                if not ask:
                    self._calm()
                part = todo[i:i + BATCH]
                have.update(zip([p["id"] for p in part], [(v * 127).round().astype("int8").tobytes() for v in self.vectors([f"title: {name} | text: {p['text']}" for p in part], ask=ask)]))
            rows = [have[p["id"]] for p in chosen]
        with self._db() as c:
            c.execute("DELETE FROM vecteurs WHERE note=?", (ident,))
            c.executemany("INSERT OR REPLACE INTO vecteurs(piece,note,v) VALUES(?,?,?)", ((p["id"], ident, v) for p, v in zip(chosen, rows)))
            c.execute("INSERT OR REPLACE INTO textes(note,vu,empreinte,genre,termes,modele,complet) VALUES(?,?,?,?,?,?,?)",
                      (ident, n["updated"], mark, genre(n["title"], n["text"], n["kind"]), " ".join(terms(n["text"])), model, int(bool(model) and len(chosen) == len(pieces))))
        return True

    # ----- lexique -----
    def _relate(self):
        """Mots écrits dans les mêmes fiches et pages bien plus souvent que par hasard. Les documents importés, trop divers, n'y entrent pas."""
        with self._db() as c:
            rows = [r[0].split()[:25] for r in c.execute(f"SELECT t.termes FROM textes t JOIN mem.notes n ON n.id=t.note WHERE n.off=0 AND n.kind<>'document'")]
        total, seen = len(rows), collections.Counter(w for r in rows for w in r)
        good = {w for w, k in seen.items() if 3 <= k <= max(6, total * .4)}
        both = collections.Counter()
        for r in rows:
            words = sorted(set(r) & good)
            both.update((a, b) for i, a in enumerate(words) for b in words[i + 1:])
        near = collections.defaultdict(list)
        for (a, b), k in both.items():
            if k < 3:
                continue
            force = math.log(k * total / (seen[a] * seen[b])) / -math.log(k / total) if k < total else 0
            if force >= .35:
                near[a].append((force, b))
                near[b].append((force, a))
        with self._db() as c:
            c.execute("DELETE FROM lexique")
            c.executemany("INSERT INTO lexique(a,b,force) VALUES(?,?,?)", ((a, b, f) for a, rows in near.items() for f, b in sorted(rows, reverse=True)[:8]))

    def related(self, word, limit=12):
        """[{mot, a_toi}] : mots liés, ceux ajoutés par la personne d'abord, sans ceux qu'elle a retirés."""
        word = next(iter(subject(word)), "")
        if not word:
            return []
        fixed = {b if a == word else a: v["lie"] for (a, b), v in list(self.fixes.items()) if word in (a, b)}
        mine, cut = [w for w, on in fixed.items() if on], {w for w, on in fixed.items() if not on}
        with self._db() as c:
            auto = [r[0] for r in c.execute("SELECT b FROM lexique WHERE a=? ORDER BY force DESC LIMIT 20", (word,))]
        yours = {b if a == word else a for (a, b), v in list(self.fixes.items()) if word in (a, b) and v["origine"] == "personne"}
        return [{"mot": w, "a_toi": w in mine and w in yours} for w in dict.fromkeys(mine + [w for w in auto if w not in cut])][:limit]

    def link(self, a, b, on):
        """Relie ou sépare deux mots, à la demande de la personne."""
        pair = [next(iter(subject(x)), "") for x in (a, b)]
        if not all(pair) or pair[0] == pair[1]:
            raise ValueError("Écris deux mots différents, de trois lettres au moins.")
        with self.lock:
            if len(self.fixes) >= 4000 and tuple(sorted(pair)) not in self.fixes:
                raise ValueError("Le lexique est plein : 4 000 corrections.")
            self.fixes[tuple(sorted(pair))] = {"lie": bool(on), "date": time.time(), "origine": "personne"}       # un lien retiré garde sa marque
            self._save()
        return {"mot": pair[0], "liens": self.related(pair[0])}

    # ----- partage avec un autre PC (v0.75.0), appelé par parc/echange.py -----
    def receive(self, a, b, on, date, who):
        """Un lien corrigé à la main sur un autre PC. Jamais à la place d'une correction faite ici."""
        pair = tuple(sorted((a, b)))
        if (a, b) != pair or a == b or any(not isinstance(x, str) or len(x) > 60 or subject(x) != {x} for x in pair):
            return False
        with self.lock:
            old = self.fixes.get(pair)
            if old and old["origine"] == "personne" or not old and len(self.fixes) >= 4000:
                return False
            self.fixes[pair] = {"lie": on, "date": date, "origine": who}
            self._save()
        return True

    def unlink(self, a, b):
        with self.lock:
            if self.fixes.pop((a, b), None):
                self._save()

    def settings(self):
        """Réglages exacts des vecteurs, ou "" si l'index ne sert pas ici. Le découpage de la mémoire compte aussi."""
        if not self.usable:
            return ""
        with self._db() as c:
            r = dict(c.execute("SELECT cle,valeur FROM reglages").fetchall())
        return [r["modele"], r["empreinte"], r["methode"], "1400"] if r.get("empreinte") and r.get("methode") == METHOD else ""

    def prints(self, ids):
        """{empreinte: note}. Le titre compte, sauf pour un document : il entre dans le vecteur."""
        out, ids = {}, list(ids)
        with self._db() as c:
            for i in range(0, len(ids), 500):
                part = ids[i:i + 500]
                for r in c.execute(f"SELECT id,title,text,kind FROM mem.notes WHERE id IN ({','.join('?' * len(part))})", part):
                    head = "" if r["kind"] == "document" else r["title"]
                    out[hashlib.sha256(f"{r['kind'] == 'document'}|{head}|{r['text']}".encode("utf-8", "replace")).hexdigest()[:32]] = r["id"]
        return out

    def missing(self, ids, limit):
        """Parmi ces notes, celles dont les vecteurs restent à calculer."""
        with self._db() as c:
            return [r[0] for r in c.execute("SELECT n.id" + self.TODO + " ORDER BY n.id", (self.model(),)) if r[0] in ids][:limit]

    def export(self, wanted):
        """{empreinte: [vecteurs]} des notes demandées dont l'index est à jour."""
        import base64
        out = {}
        with self._db() as c:
            for key, ident in wanted.items():
                if c.execute("SELECT 1 FROM textes t JOIN mem.notes n ON n.id=t.note WHERE t.note=? AND t.vu=n.updated AND t.modele=?", (ident, MODEL)).fetchone():
                    out[key] = [base64.b64encode(r[0]).decode() for r in c.execute("SELECT v FROM vecteurs WHERE note=? ORDER BY piece", (ident,))]
        return out

    def adopt(self, given):
        """Range les vecteurs reçus pour des textes identiques d'ici. Ce sont des nombres : au pire, un texte est mal classé. Rend leur nombre."""
        import base64
        if not isinstance(given, dict) or not given:
            return 0
        n = 0
        with self._db() as c:
            todo = [r[0] for r in c.execute("SELECT n.id" + self.TODO, (self.model(),))]
        for key, ident in self._find(todo, given).items():
            try:
                rows = [base64.b64decode(v, validate=True) for v in given[key]]
            except (TypeError, ValueError):
                continue
            with self._db() as c:
                note = c.execute("SELECT id,title,text,kind,updated FROM mem.notes WHERE id=? AND off=0", (ident,)).fetchone()
                if not note:
                    continue
                every = [r[0] for r in c.execute("SELECT id FROM mem.pieces WHERE note=? ORDER BY id", (ident,))]
                pieces = every if len(rows) == len(every) else spread(every, FEW if note["kind"] == "document" else MANY)
                if self.complete and len(pieces) < len(every):
                    continue
                if len(pieces) != len(rows) or any(len(v) != DIM for v in rows):
                    continue
                c.execute("DELETE FROM vecteurs WHERE note=?", (ident,))
                c.executemany("INSERT OR REPLACE INTO vecteurs(piece,note,v) VALUES(?,?,?)", ((p, ident, v) for p, v in zip(pieces, rows)))
                c.execute("INSERT OR REPLACE INTO textes(note,vu,empreinte,genre,termes,modele,complet) VALUES(?,?,?,?,?,?,?)",
                          (ident, note["updated"], hashlib.sha256(note["text"].encode("utf-8", "replace")).hexdigest(), genre(note["title"], note["text"], note["kind"]), " ".join(terms(note["text"])), MODEL, int(len(pieces) == len(every))))
            n += 1
        self.stale = self.stale or bool(n)
        return n

    def _find(self, ids, wanted):
        """{empreinte: note} pour les seules empreintes demandées."""
        out = {}
        for i in range(0, len(ids), 500):
            out.update({k: v for k, v in self.prints(ids[i:i + 500]).items() if k in wanted})
            if len(out) >= len(wanted):
                break
        return out

    # ----- recherche -----
    def _matrix(self):
        import numpy as np
        with self.guard:
            if self.table is None or self.stale and not self.running or self.running and time.monotonic() - self.table[3] > 120:
                self.stale = False
                with self._db() as c:
                    rows = c.execute("SELECT piece,note,v FROM vecteurs").fetchall()
                rows = [r for r in rows if len(r[2]) == DIM]
                self.table = (np.array([r[0] for r in rows], dtype=np.int64), np.array([r[1] for r in rows], dtype=np.int64),
                              np.frombuffer(b"".join(r[2] for r in rows), dtype=np.int8).reshape(-1, DIM), time.monotonic())
            return self.table

    @property
    def usable(self):
        return self.on and self.allowed() and not self.share.halted and bool(self.model())

    def closest(self, text, limit=40, within=None):
        """[(proximité, passage)] les plus proches par le sens. Liste vide si l'index ne peut pas servir : la recherche par mots suffit alors."""
        if not text.strip() or not self.usable:
            return []
        try:
            import numpy as np
            pieces, notes, table, _ = self._matrix()
            if not len(pieces):
                return []
            if self.last_query[0] != text:
                self.last_query = (text, self.vectors(["task: search result | query: " + text[:1500]], 20)[0])       # au-delà de 20 s, les mots suffisent
            q = self.last_query[1]
            score = np.concatenate([table[i:i + 20000].astype(np.float32) @ q for i in range(0, len(table), 20000)]) / 127
            if within is not None:
                score = np.where(np.isin(notes, np.array(list(within), dtype=np.int64)), score, -1)
            best = np.argsort(-score)[:limit]
            near = {int(pieces[i]): float(score[i]) for i in best if score[i] > 0}
            if not near:
                return []
            with self._db() as c:                            # un texte supprimé, éteint ou modifié depuis ne sort jamais
                rows = c.execute(f"SELECT p.id AS piece,p.text,n.id,n.title,n.kind,t.genre FROM vecteurs v JOIN mem.pieces p ON p.id=v.piece AND p.note=v.note JOIN mem.notes n ON n.id=p.note AND n.off=0 "
                                 f"JOIN textes t ON t.note=n.id AND t.vu=n.updated WHERE v.piece IN ({','.join('?' * len(near))})", tuple(near)).fetchall()
            return sorted(((near[r["piece"]], {k: r[k] for k in ("text", "id", "title", "kind", "genre")}) for r in rows), key=lambda x: -x[0])
        except Exception:
            return []

    def genres(self, ids):
        if not ids:
            return {}
        with self._db() as c:
            return dict(c.execute(f"SELECT note,genre FROM textes WHERE note IN ({','.join('?' * len(ids))})", tuple(ids)).fetchall())

    # ----- écran -----
    def progress(self):
        """L'avancement seul, demandé sans cesse par le suivi du chat et la fenêtre noire : les textes sont recomptés au plus toutes les 30 secondes."""
        if self.on and not self.running and (self.counted is None or time.monotonic() - self.counted > 30):
            self.left, self.total = self._count()
            self.counted = time.monotonic()
        blocked = self.blocked()
        state = "telechargement" if self.waiting else "" if not self.on else ("travail" if self.running else "terminee") if not self.left or self.running and not blocked \
            else "bloquee" if blocked else "pause" if self.paused else "attente"
        why = "Téléchargement du modèle. L'index suivra tout seul." if self.waiting else "En pause." if self.paused else "« Tout arrêter » est actif : l'index attend « Reprendre »." if self.on and self.share.halted \
            else "Indépendance stricte : l'index attend un autre mode." if self.on and not self.allowed() else self.message if self.running and (self.resting or self.pacing) \
            else "Le chat répond : l'index attend." if self.running and self.share.lock.locked() else ""
        eta = round(sum(self.speed) / len(self.speed) * self.left) if self.running and len(self.speed) >= 10 else None
        return {"state": state, "blocked": blocked, "on": self.on, "running": self.running, "paused": self.paused, "waiting": self.waiting, "left": self.left, "total": self.total, "done": self.total - self.left,
                "errors": self.errors, "current": self.current, "message": (self.note if self.note and not self.running else why), "eta": eta,
                "download": round(self.share.engine.download.get("progress") or 0) if self.waiting else None}

    def status(self):
        if not self.running:
            self.left, self.total = self._count()
            self.counted = time.monotonic()
        with self._db() as c:
            words, known = c.execute("SELECT count(DISTINCT a) FROM lexique").fetchone()[0], c.execute("SELECT count(*) FROM vecteurs").fetchone()[0]
        return {**self.progress(), "model": self.model(), "suggested": MODEL, "size": MODEL_SIZE, "words": words, "vectors": known, "complete": self.complete}
