"""Journaux (v0.86.0) : relire ce qu'Atlas a fait, appris et raté. Quatre journaux, une seule page.

- « erreurs » est tenu ici, dans ``journaux/erreurs.json`` : une ligne par problème, avec son nombre de fois, sa première et sa dernière date.
- « evolution », « activite » et « discussions » relisent surtout ce qu'Atlas garde déjà ailleurs (mémoire, examens, travaux, discussions).

Ne sont jamais écrits : le texte d'une discussion, le contenu d'un fichier, les valeurs d'un programme en panne. Clés, mots de passe et nom du compte Windows sont masqués.
Le nettoyage n'enlève que des lignes de journal : ni discussion, ni fiche, ni réseau.
"""
import hashlib
import json
import platform
import re
import sys
import threading
import time
import traceback
from pathlib import Path

from .activity import clean
from .worker import secure_write

NAMES = {"erreurs": "Erreurs et bugs", "evolution": "Évolution", "activite": "Activité", "discussions": "Discussions"}
DAYS = (30, 90, 365)
DAY, KEEP, MOST = 86400, 500, 5000      # lignes d'erreurs et d'événements gardées ; lignes relues au plus par source
KINDS = {"interne": "Bug d'Atlas", "ecran": "Bug de l'écran", "fige": "Fenêtre figée", "travail": "Travail raté", "refus": "Demande refusée"}
FIXABLE = ("interne", "ecran")           # les seules qu'une correction du programme peut régler
WHY = {"Timeout": "Une réponse a trop tardé.", "ConnectionRefused": "Un programme dont Atlas a besoin ne répondait pas.", "Connection": "La connexion a été coupée.", "URLError": "La connexion a échoué.",
       "MemoryError": "La mémoire du PC était pleine.", "PermissionError": "Windows a refusé l'accès à un fichier ou un dossier.", "FileNotFoundError": "Un fichier attendu n'existe plus.",
       "OperationalError": "La base de données d'Atlas était occupée ou illisible.", "DatabaseError": "La base de données d'Atlas est peut-être abîmée.", "JSONDecodeError": "Une réponse ou un fichier était mal écrit.",
       "ImportError": "Un composant d'Atlas manque.", "ModuleNotFoundError": "Un composant d'Atlas manque.", "OSError": "Windows a signalé un problème de fichier, de disque ou de réseau."}
NOTES = {"document": ("document", "documents"), "savoir-faire": ("fiche de savoir-faire", "fiches de savoir-faire"), "web automatique": ("page web retenue", "pages web retenues"), "leçon": ("leçon", "leçons")}
ACTS = {"fini": "terminé", "arrêté": "arrêté", "raté": "raté", "coupé": "coupé", "réparé": "réparé", "connecté": "connecté", "déconnecté": "déconnecté"}
SAID = re.compile(r"^([^:{}()]{2,60}?) ?: ?(\w*(?:Error|Exception|Expired|Needed|Exit)\(.*)$")
USER = re.compile(r"([A-Za-z]:[\\/]+Users[\\/]+|/home/|/Users/)[^\\/\s\"':;,)]+", re.I)
SECRET = re.compile(r"(?i)\b(mots? de passe|password|passwd|secret|token|api[_ -]?key|clé(?: api)?)\b(\s*[:=]\s*|\s+)(?=\S*\d)\S+")


def tidy(text):
    """Une ligne sans clé, sans mot de passe et sans nom de compte."""
    text = str(text).replace(str(Path.home()), "~") if len(str(Path.home())) > 3 else str(text)
    return clean(SECRET.sub(lambda m: m[1] + m[2] + "[masqué]", USER.sub(r"\1…", text)))


def explain(name, text=""):
    """Une cause en mots simples, d'après le type d'erreur. Vide s'il n'est pas connu."""
    return next((v for k, v in WHY.items() if k in name), "Atlas a rencontré un cas qu'il ne sait pas traiter." if name.endswith("Error") else "")


def place(exc):
    """Où le programme s'est arrêté : fichiers et lignes d'Atlas, jamais les valeurs."""
    return " > ".join(f"{Path(f.filename).name}:{f.lineno}" for f in traceback.extract_tb(exc.__traceback__)[-4:])


def lasted(seconds):
    if seconds < 60:
        return f"{round(seconds)} s"
    return f"{round(seconds / 60)} min" if seconds < 3600 else f"{int(seconds // 3600)} h {int(seconds % 3600 // 60):02d}"


def count(n, one, many=None):
    return f"{n} {one if n < 2 else many or one + 's'}"


def midnight(now):
    return time.mktime(time.localtime(now)[:3] + (0, 0, 0, 0, 0, -1))


class Ear:
    """Se place devant ``sys.stderr`` : tout est écrit comme avant, et « Partie : Erreur(…) » entre aussi dans le journal."""

    def __init__(self, stream, heard):
        self.stream, self.heard, self.rest = stream, heard, threading.local()

    def write(self, text):
        n = self.stream.write(text) if self.stream else len(text)
        lines = (getattr(self.rest, "text", "") + text).split("\n")
        self.rest.text = lines.pop()[-2000:]
        for line in lines:
            found = SAID.match(line.strip())
            if found and found[1].strip() != "Erreur interne":      # déjà noté, avec l'endroit
                self.heard(found[1].strip(), found[2])
        return n

    def flush(self):
        if self.stream:
            self.stream.flush()

    def __getattr__(self, name):
        return getattr(self.stream, name)


class Journaux:
    def __init__(self, state, clock=time.time):
        from . import __version__
        self.state, self.clock, self.version = state, clock, __version__
        self.dir, self.lock = Path(state.path) / "journaux", threading.RLock()
        data = self._load("reglages.json", {})
        self.days = data.get("days") if data.get("days") in DAYS else 90
        self.hidden = {k: float(v) for k, v in (data.get("hidden") or {}).items() if k in NAMES}
        self.errors = {k: e for k, e in self._load("erreurs.json", {}).items() if isinstance(e, dict) and {"kind", "title", "first", "last", "count"} <= e.keys()}
        self.events = [e for e in self._load("versions.json", []) if isinstance(e, dict) and {"at", "version"} <= e.keys()]
        self.cleaned = 0
        if not self.events or self.events[-1]["version"] != self.version:
            self.events.append({"at": self.clock(), "version": self.version, "from": self.events[-1]["version"] if self.events else ""})
            self._save("versions.json", self.events[-KEEP:])

    # ------------------------------------------------------------------ fichiers
    def _load(self, name, empty):
        try:
            data = json.loads((self.dir / name).read_text(encoding="utf-8"))
            return data if isinstance(data, type(empty)) else empty
        except (OSError, ValueError):
            return empty

    def _save(self, name, data):
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            secure_write(self.dir / name, json.dumps(data, ensure_ascii=False).encode())
        except OSError:
            pass                                    # disque plein : un journal ne doit jamais gêner Atlas

    def _settings(self):
        self._save("reglages.json", {"days": self.days, "hidden": self.hidden})

    # ------------------------------------------------------------------ noter une erreur
    def add(self, kind, title, why="", detail=""):
        """La même erreur (aux nombres près) reste une seule ligne. Une erreur réglée qui revient se rouvre."""
        title, why, detail, now = tidy(title), tidy(why), tidy(detail), self.clock()
        if kind not in KINDS or not title:
            return None
        key = hashlib.sha256((kind + re.sub(r"\d+", "#", title)).encode()).hexdigest()[:16]
        with self.lock:
            e = self.errors.get(key)
            if not e:
                e = self.errors[key] = {"kind": kind, "first": now, "count": 0, "fixed": 0, "back": False}
            if e["fixed"]:
                e.update(fixed=0, back=True)
            e.update(title=title, why=why, detail=detail, last=now, count=e["count"] + 1, version=self.version)
            if len(self.errors) > KEEP:             # d'abord les réglées, puis les plus anciennes
                for k in sorted(self.errors, key=lambda k: (not self.errors[k]["fixed"], self.errors[k]["last"]))[:len(self.errors) - KEEP]:
                    del self.errors[k]
            self._save("erreurs.json", self.errors)
        return key

    def crash(self, exc, where=""):
        name = type(exc).__name__
        return self.add("interne", f"{where or 'Atlas'} : {name}", explain(name), f"{exc} ({place(exc)})" if exc.__traceback__ else str(exc))

    def heard(self, where, error):
        name = error.split("(")[0]
        self.add("interne", f"{where} : {name}", explain(name), error)

    def said(self, text):
        """Une ligne rouge d'« Activité en direct »."""
        if text.startswith("Erreur interne"):
            return                                  # notée avec l'endroit, par ``crash``
        if text.startswith("Demande refusée : "):
            self.add("refus", text[18:], "Atlas a refusé cette demande et t'a dit pourquoi.")
        elif "ne répond plus depuis" in text:       # une fenêtre figée, remarquée par ``pouls.py``
            title, _, state = text.partition(". ")
            self.add("fige", title, state)
        elif not (text.startswith("Échec") and self.state.conscience.on):    # un téléchargement raté est aussi un travail raté
            self.add("travail", text)

    def failed(self, name, why):
        self.add("travail", name + " n'a pas abouti", why or "Il n'a pas donné de raison.")

    def screen(self, d):
        """Une erreur des scripts de l'écran."""
        return self.add("ecran", str(d.get("text", ""))[:300] or "Erreur sans message", "Une partie de l'écran n'a pas fonctionné.", re.sub(r"^https?://[^/]+/", "", str(d.get("where", "")))[:120])

    def listen(self):
        """Seulement dans le vrai programme : pannes des tâches de fond et messages d'erreur écrits dans la console."""
        sys.stderr = Ear(sys.stderr, self.heard)
        before = threading.excepthook

        def hook(a):
            if a.exc_value is not None:
                self.crash(a.exc_value, "Tâche de fond")
            before(a)
        threading.excepthook = hook

    # ------------------------------------------------------------------ nettoyage
    def sweep(self, force=False):
        """Une fois par jour : enlève les lignes plus vieilles que la durée choisie. Rien d'autre n'est touché."""
        now = self.clock()
        if not force and now - self.cleaned < DAY:
            return
        self.cleaned, old = now, now - self.days * DAY
        with self.lock:
            kept = {k: e for k, e in self.errors.items() if e["last"] >= old}
            if len(kept) != len(self.errors):
                self.errors = kept
                self._save("erreurs.json", self.errors)
            events = [e for e in self.events[:-1] if e["at"] >= old] + self.events[-1:]      # la version en place reste connue
            if len(events) != len(self.events):
                self.events = events
                self._save("versions.json", self.events)
        self.state.conscience.trim(old)
        self.state.plus.journal.trim(old)

    def configure(self, d):
        if d.get("days") not in DAYS:
            raise ValueError("Durée inconnue.")
        self.days = d["days"]
        self._settings()
        self.sweep(True)

    def clear(self, name):
        if name not in NAMES:
            raise ValueError("Journal inconnu.")
        now = self.clock()
        with self.lock:
            if name == "erreurs":
                self.errors = {}
                self._save("erreurs.json", {})
            elif name == "activite":
                self.state.conscience.trim(now + 1)
                self.state.plus.journal.clear()
            else:                                   # lu dans la mémoire et les discussions, qui restent entières
                self.hidden[name] = now
                self._settings()

    def fix(self, key, on):
        with self.lock:
            e = self.errors.get(str(key))
            if not e:
                raise ValueError("Cette erreur n'est plus dans le journal.")
            e.update(fixed=self.clock() if on else 0, back=False)
            self._save("erreurs.json", self.errors)

    # ------------------------------------------------------------------ les quatre journaux
    def _erreurs(self, since):
        now, rows = self.clock(), []
        with self.lock:
            items = [(k, dict(e)) for k, e in self.errors.items()]
        for k, e in items:
            status = "reglee" if e["fixed"] else "ancienne" if now - e["last"] >= DAY else "revenue" if e["back"] or now - e["first"] >= DAY else "nouvelle"
            rows.append({"id": k, "at": e["last"], "first": e["first"], "count": e["count"], "kind": e["kind"], "label": KINDS[e["kind"]], "title": e["title"], "text": e["why"], "detail": e["detail"], "version": e.get("version", ""), "fixable": e["kind"] in FIXABLE and not e["fixed"],
                         "status": status, "bad": not e["fixed"] and e["kind"] != "refus"})
        return rows

    def _evolution(self, since):
        s, rows = self.state, []

        def add(at, label, title, text=""):
            rows.append({"at": at, "label": label, "title": tidy(title), "text": tidy(text)})

        def versions():
            for e in self.events:
                add(e["at"], "Version", f"Atlas {e['version']}", f"Avant : {e['from']}." if e.get("from") else "Première version notée par ce journal.")

        def memory():
            with s.memory.connect() as c:
                for r in c.execute("SELECT kind, COUNT(*) AS n, MAX(updated) AS at FROM notes WHERE updated>=? AND off<2 GROUP BY date(updated,'unixepoch','localtime'), kind", (since,)).fetchall():
                    one, many = NOTES.get(r["kind"], (f"note ({r['kind']})" if r["kind"] != "note" else "note", f"notes ({r['kind']})" if r["kind"] != "note" else "notes"))
                    rows.append({"at": r["at"], "label": "Mémoire", "title": count(r["n"], one, many), "text": "Ajouts et modifications de ce jour-là.", "learned": r["n"]})
                for r in c.execute("SELECT question, created FROM mistakes WHERE created>=?", (since,)).fetchall():
                    add(r["created"], "Correction", "Correction retenue", r["question"][:160])

        def skills():
            for r in s.evolver.journal(MOST):
                add(r["time"], "Skill", f"{r['name'] or 'Skills'} : {r['action']}", r.get("detail", ""))

        def exams():
            for r in s.exam.runs(100):
                done = r["state"] == "termine"
                add(r["created"], "Examen", f"Examen : {r['good']} bonnes réponses sur {r['asked']}" if done else "Examen non terminé", f"Version {r['version']}." if done else r["why"])

        def training():
            states = {"accepted": "meilleure, gardée", "rejected": "pas meilleure, écartée", "cancelled": "arrêté", "interrupted": "interrompu", "error": "échoué", "running": "en cours", "queued": "en attente"}
            for r in s.evolution.revisions():
                add(r["created"], "Entraînement", "Entraînement de l'IA : " + states.get(r["state"], r["state"]), r.get("message", ""))

        def networks():
            groups = {}
            for r in s.evolutive.store.rows("SELECT ts, engine, title, verdict FROM experiments WHERE ts>=? ORDER BY ts DESC LIMIT ?", (since, MOST)):
                if r["title"].startswith("Réflexe"):
                    add(r["ts"], "Réseau", r["title"])
                else:
                    groups.setdefault((time.strftime("%F", time.localtime(r["ts"])), r["engine"]), []).append(r)
            for (_, engine), rs in groups.items():
                add(rs[0]["ts"], "Réseau", f"{engine.upper()} : {count(len(rs), 'essai')}", rs[0]["title"])
        broken = self._each((versions, memory, skills, exams, training, networks))
        return rows + broken

    def _activite(self, since):
        s, rows = self.state, []

        def works():
            with s.conscience.lock:
                done = list(s.conscience.done)
            for e in done:
                long, state = e["end"] - e["start"], e["state"]
                text = ". ".join(x for x in (f"Durée : {lasted(long)}" if long >= 1 else "", str(e["why"] or "").rstrip(".")) if x)
                rows.append({"at": e["end"], "label": "Appareil" if state in ("connecté", "déconnecté") else "Travail", "title": f"{e['name']} : {ACTS.get(state, state)}", "text": tidy(text + "." if text else ""), "bad": state == "raté",
                             "state": state})

        def actions():
            last = None
            for r in s.plus.journal.view(limit=MOST)["rows"]:           # de la plus récente à la plus ancienne
                same = (r["who"], r["id"], r["action"], r["state"])
                if last and last["same"] == same:
                    last["more"] += 1
                    continue
                last = {"at": r["at"], "label": "Action", "title": f"{str(r['action']).replace('_', ' ')} : {r['state']}", "text": tidy(r["what"]), "same": same, "more": 0, "bad": False}
                rows.append(last)
            for r in rows:
                if r.pop("same", None) and r.pop("more"):
                    r["text"] += " (et d'autres juste avant)"
        broken = self._each((works, actions))
        for r in rows:
            r.pop("more", None)
        return rows + broken

    def _discussions(self, since):
        with self.state.memory.connect() as c:
            found = c.execute("SELECT m.id, m.chat, m.metadata, c.title, c.updated FROM messages m JOIN chats c ON c.id=m.chat WHERE m.role='assistant' AND c.updated>=? ORDER BY m.id DESC LIMIT ?", (since, MOST)).fetchall()
        rows = []
        for r in found:
            try:
                m = json.loads(r["metadata"])
            except ValueError:
                m = {}
            sites = list(dict.fromkeys(x["url"] for x in m.get("sources") or [] if str(x.get("url", "")).startswith("http")))
            facts = ["IA : " + m["model"] if m.get("model") else "Sans IA : réponse d'Atlas"]
            if m.get("memory"):
                facts.append(count(len(m["memory"]), "souvenir relu", "souvenirs relus") + " : " + ", ".join(f"« {x['title'][:60]} »" for x in m["memory"][:3]) + ("…" if len(m["memory"]) > 3 else ""))
            if m.get("query"):
                facts.append("Recherche sur Internet : « " + str(m["query"])[:160] + " »")
            if m.get("tools"):
                facts.append("Outils : " + ", ".join(dict.fromkeys(str(t.get("label") or t.get("name") or "outil") if isinstance(t, dict) else str(t) for t in m["tools"][:8])))
            if m.get("skills"):
                facts.append("Skills : " + ", ".join(x["name"] for x in m["skills"][:5]))
            if m.get("files"):
                facts.append("Fichiers lus : " + ", ".join(x["name"] for x in m["files"][:5]))
            if (m.get("metrics") or {}).get("cancelled"):
                facts.append("Arrêtée par toi")
            if m.get("erreur") and m["erreur"].get("etat") != "oubliée":
                facts.append("Tu as corrigé Atlas")
            if m.get("warnings"):
                facts.append(count(len(m["warnings"]), "avertissement"))
            rows.append({"at": m.get("at") or r["updated"], "about": not m.get("at"), "label": "Internet" if sites else "Réponse", "title": r["title"], "facts": [clean(f) for f in facts], "text": "", "sites": sites[:12], "chat": r["chat"], "message": r["id"]})
        return rows

    def _each(self, parts):
        """Une source illisible ne vide pas la page : elle est dite."""
        out = []
        for part in parts:
            try:
                part()
            except Exception as exc:
                print("Journaux :", repr(exc), file=sys.stderr)
                out.append({"at": self.clock(), "label": "À vérifier", "title": "Une partie de ce journal est illisible", "text": explain(type(exc).__name__), "bad": True})
        return out

    def rows(self, name, q="", days=0):
        if name not in NAMES:
            raise ValueError("Journal inconnu.")
        now = self.clock()
        start = now - self.days * DAY
        if days:
            start = max(start, midnight(now) - (min(int(days), 365) - 1) * DAY)
        start = max(start, self.hidden.get(name, 0))
        rows, words = getattr(self, "_" + name)(start), str(q).lower().split()
        rows = [r for r in rows if r["at"] >= start and (not words or all(w in json.dumps([v for v in r.values() if isinstance(v, (str, list))], ensure_ascii=False).lower() for w in words))]
        return sorted(rows, key=lambda r: r["at"], reverse=True)

    # ------------------------------------------------------------------ résumé du jour
    def fresh(self):
        """Erreurs à regarder : d'aujourd'hui ou d'hier à la même heure, ni réglées, ni simples refus."""
        return [r for r in self._erreurs(0) if r["bad"] and r["status"] in ("nouvelle", "revenue")]

    def today(self):
        start, s = midnight(self.clock()), self.state
        works = [r for r in self._activite(start) if r["at"] >= start]
        evo = [r for r in self._evolution(start) if r["at"] >= start]
        learned = [r["title"] for r in evo if r.get("learned")]
        others = [r["title"] for r in evo if not r.get("learned")]
        replies = len([r for r in self._discussions(start) if r["at"] >= start])
        ended, failed = [r for r in works if r.get("state") == "fini"], [r for r in works if r.get("state") == "raté"]
        look = []
        for r in sorted(self.fresh(), key=lambda r: -r["at"])[:3]:
            look.append({"text": f"{r['label']} : {r['title']}", "open": "erreurs"})
        if s.agent.waiting:
            look.append({"text": "Un travail confié attend ta réponse.", "open": "agent"})
        return {"learned": ", ".join(learned) or "Rien de nouveau en mémoire.", "created": " · ".join(others[:4]) + (f" · et {len(others) - 4} de plus" if len(others) > 4 else ""),
                "done": f"{count(len(ended), 'travail terminé', 'travaux terminés')}, {count(replies, 'réponse')} dans tes discussions.", "failed": ", ".join(dict.fromkeys(r["title"].split(" : ")[0] for r in failed)) or "Aucun travail raté.", "look": look}

    def view(self, name="erreurs", q="", days=0, limit=100):
        self.sweep()
        rows = self.rows(name, q, days)
        return {"name": name, "names": NAMES, "rows": rows[:max(1, min(int(limit), MOST))], "total": len(rows), "days": self.days, "choices": DAYS, "today": self.today(), "fresh": len(self.fresh()), "noting": self.state.conscience.on}

    # ------------------------------------------------------------------ à copier, à enregistrer
    def _line(self, r):
        at = time.strftime("%d/%m/%Y %H:%M", time.localtime(r["at"]))
        out = [f"{at}  [{r['label']}] {r['title']}"] + [str(x) for x in [r.get("text"), *r.get("facts", []), *r.get("sites", [])] if x]
        if "count" in r:
            out += [f"Vu {r['count']} fois, la première le {time.strftime('%d/%m/%Y %H:%M', time.localtime(r['first']))}. Version {r['version']}."] + ([f"Détail : {r['detail']}"] if r["detail"] else [])
        return "\n    ".join(out)

    def bug(self, key):
        """L'erreur, si c'est un bug qu'une correction du programme peut régler."""
        with self.lock:
            e = self.errors.get(str(key))
        if not e:
            raise ValueError("Cette erreur n'est plus dans le journal.")
        if e["kind"] not in FIXABLE:
            raise ValueError("Cette erreur ne vient pas du programme d'Atlas : le corriger n'y changerait rien.")
        return e

    def report(self, key):
        r = next((r for r in self._erreurs(0) if r["id"] == key), None)
        if not r:
            raise ValueError("Cette erreur n'est plus dans le journal.")
        return {"text": f"Rapport d'erreur Atlas {self.version}, {platform.system()} {platform.release()}\n{self._line(r)}"}

    def export(self, name, q="", days=0):
        rows = self.rows(name, q, days)
        return {"name": f"Atlas-journal-{name}-{time.strftime('%Y-%m-%d', time.localtime(self.clock()))}.txt", "text": f"Atlas {self.version}, journal « {NAMES[name]} », {count(len(rows), 'ligne')}\n\n" + "\n".join(map(self._line, rows)) + "\n"}
