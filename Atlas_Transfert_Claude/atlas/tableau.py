"""« Tableau de notes » (v0.70.0) : Atlas et d'autres IA répondent aux mêmes 40 questions, à chaque version.

- Atlas répond comme dans la discussion : même adresse du serveur, même choix d'IA, mêmes skills, calculs et contrôles. La conversation est
  éphémère, sans mémoire, sans Internet et sans connecteur, pour que la note dépende de la version et non des notes de la personne.
- Une IA installée répond seule, sans rien d'Atlas : l'écart montre ce qu'Atlas apporte, ou enlève.
- Une IA en ligne gratuite reçoit seulement ces questions, qui n'ont rien de personnel.
- Une autre IA (ChatGPT, Claude…) : la personne lui colle le questionnaire, puis colle sa réponse ici.

Les questions et la correction sont dans ``tableau_questions.py`` : aucune IA ne note, et rien n'est appris. Le chat reste prioritaire.
"""
import http.client
import json
import statistics
import time

from . import __version__
from .background import Job, Stopped, number
from .exam import compare
from .ollama import OllamaError
from .online import AUTO, Refused
from .tableau_questions import DOMAINS, QUESTIONS, SERIES, fingerprint, grade, parse, prompt, questionnaire
from .teacher import Quiet
from .uncensored import is_uncensored

ATLAS = "atlas"
DEFAULT = {"enabled": False, "every_hours": 1, "start_hour": 0, "end_hour": 0}
MAX_RUNS = 200
PREDICT = 1500                 # tokens laissés à une IA seule pour réfléchir par écrit puis répondre
RESUME = 7 * 86400             # une série arrêtée reprend où elle en était pendant une semaine
MIN_PASTED = 20                # en dessous, la réponse collée est sûrement incomplète
PATIENCE = (5, 15, 30, 60)     # secondes avant de redemander à une IA en ligne qui refuse
EMPTY = "Réponse vide du modèle"        # erreur du moteur local : l'IA n'a rien écrit, la question compte et la série continue
STRICT = "Mode indépendance stricte : seul Atlas peut répondre."


def clean(data):
    return {"enabled": data.get("enabled") is True, "every_hours": 1, "start_hour": number(data, "start_hour", 0, 23, "Heure de début", 0),
            "end_hour": number(data, "end_hour", 0, 23, "Heure de fin", 0)}


def order(version):
    """Clé de tri d'un numéro de version : 0.9 vient avant 0.10."""
    return tuple(int(x) if x.isdigit() else 0 for x in version.split("-")[0].split("."))


class Scoreboard(Job):
    FILE, DEFAULT = "tableau.json", DEFAULT
    clean = staticmethod(clean)

    def __init__(self, path, state):
        super().__init__(path, state.share)
        self.state, self.memory, self.online = state, state.memory, state.online
        self.port, self.cut, self.asking = 0, False, 0
        with self.memory.connect() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS board_runs(id INTEGER PRIMARY KEY AUTOINCREMENT, created REAL NOT NULL, series TEXT NOT NULL,
                who TEXT NOT NULL, label TEXT NOT NULL, kind TEXT NOT NULL, version TEXT NOT NULL, state TEXT NOT NULL, why TEXT NOT NULL, results TEXT NOT NULL)""")
            c.execute("UPDATE board_runs SET state='interrompu',why='Atlas a été fermé.' WHERE state='en_cours'")
        self.thread.start()

    # ------------------------------------------------------------------ participants
    def strict(self):
        return self.state.evolutive.mode == "strict"

    def choices(self):
        """IA qui peuvent passer la série : Atlas, puis celles installées, puis celles en ligne déjà autorisées."""
        rows = [{"who": ATLAS, "label": "Atlas " + __version__, "kind": ATLAS}]
        if self.strict():
            return rows
        try:
            rows += [{"who": n, "label": n, "kind": "locale"} for n in self.share.engine.tags() if not is_uncensored(n)]
        except (OllamaError, OSError):
            pass
        return rows + [{"who": m["name"], "label": m["label"] + (" · " + m["provider"] if m["provider"] else ""), "kind": "en ligne"}
                       for m in self.online.choices() if m["name"] != AUTO]

    # ------------------------------------------------------------------ résultats enregistrés
    def runs(self):
        """Séries passées avec les questions d'aujourd'hui, de la plus récente à la plus ancienne."""
        with self.memory.connect() as c:
            rows = c.execute("SELECT * FROM board_runs WHERE series=? ORDER BY id DESC", (fingerprint(),)).fetchall()
        return [{**dict(r), "results": json.loads(r["results"])} for r in rows]

    @staticmethod
    def summary(r):
        domains = {d: {"good": 0, "asked": 0} for d in DOMAINS}
        for x in r["results"]:
            d = domains[QUESTIONS[x["n"]][0]]
            d["asked"] += 1
            d["good"] += x["verdict"] == "juste"
        count = lambda v: sum(x["verdict"] == v for x in r["results"])
        times = [x["seconds"] for x in r["results"] if x.get("seconds")]
        return {**{k: r[k] for k in ("id", "created", "who", "label", "kind", "version", "state", "why")}, "asked": len(r["results"]), "total": len(QUESTIONS),
                "good": count("juste"), "wrong": count("faux"), "unsure": count("sans"), "domains": domains,
                "seconds": round(statistics.median(times), 1) if times else None, "models": sorted({x["model"] for x in r["results"] if x.get("model")})}

    @staticmethod
    def versus(before, after):
        rows = lambda r: [{"key": x["n"], "ok": x["verdict"] == "juste", "question": QUESTIONS[x["n"]][1]} for x in r["results"]]
        return compare(rows(before), rows(after))

    def view(self, runs):
        """Classement (le dernier passage de chacun), versions d'Atlas de la plus ancienne à la plus récente, et séries à finir."""
        done = [r for r in runs if r["state"] == "termine"]
        versions = {}
        for r in done:
            if r["who"] == ATLAS:
                versions.setdefault(r["version"], r)
        steps = [versions[v] for v in sorted(versions, key=order)]
        atlas, board = steps[-1] if steps else None, [steps[-1]] if steps else []
        seen = {ATLAS}
        for r in done:
            if r["who"] not in seen:
                seen.add(r["who"])
                board.append(r)
        ranking = [{**self.summary(r), "versus": self.versus(atlas, r) if atlas and r is not atlas else None} for r in board]
        history = [{**self.summary(r), "versus": self.versus(steps[i - 1], r) if i else None} for i, r in enumerate(steps)]
        started = {}
        for r in runs:
            started.setdefault(r["who"], r)
        return {"board": sorted(ranking, key=lambda r: (-r["good"], r["wrong"])), "history": history,
                "unfinished": [self.summary(r) for r in started.values() if r["state"] in ("interrompu", "echec")]}

    def status(self):
        with self.lock:
            view = self.view(self.runs())
            return {"config": self.config, "running": self.running, "message": self.message, "version": __version__, "series": SERIES, "count": len(QUESTIONS),
                    "domains": DOMAINS, "choices": self.choices(), "questionnaire": questionnaire(), **view}

    def detail(self, ident):
        """Réponse par réponse, avec la bonne."""
        run = next((r for r in self.runs() if r["id"] == int(ident)), None)
        if not run:
            raise ValueError("Résultat introuvable.")
        return {**self.summary(run), "answers": [{**x, "domain": QUESTIONS[x["n"]][0], "question": QUESTIONS[x["n"]][1], "expected": QUESTIONS[x["n"]][3]} for x in run["results"]]}

    def delete(self, ident):
        with self.memory.connect() as c:
            c.execute("DELETE FROM board_runs WHERE id=? AND state<>'en_cours'", (int(ident),))
        return self.status()

    def _new(self, who, label, kind, version, state, results):
        with self.memory.connect() as c:
            ident = c.execute("INSERT INTO board_runs(created,series,who,label,kind,version,state,why,results) VALUES(?,?,?,?,?,?,?,'',?)",
                              (time.time(), fingerprint(), who, label, kind, version, state, json.dumps(results, ensure_ascii=False))).lastrowid
            c.execute("DELETE FROM board_runs WHERE id NOT IN (SELECT id FROM board_runs ORDER BY id DESC LIMIT ?)", (MAX_RUNS,))
        return ident

    def _store(self, ident, state, why, results):
        with self.memory.connect() as c:
            c.execute("UPDATE board_runs SET state=?,why=?,results=? WHERE id=?", (state, why, json.dumps(results, ensure_ascii=False), ident))

    # ------------------------------------------------------------------ réponses collées
    def paste(self, name, text):
        name = " ".join(str(name).split())[:60]
        if not name:
            raise ValueError("Écris le nom de l'IA, par exemple « ChatGPT ».")
        if name.casefold().split()[0] == ATLAS:
            raise ValueError("Ce nom est réservé à Atlas, qui répond lui-même.")
        answers = parse(str(text)[:60000])
        if len(answers) < MIN_PASTED:
            raise ValueError(f"{len(answers)} réponse(s) reconnue(s) sur {len(QUESTIONS)}. Chaque ligne doit ressembler à « Q1 = 1776 ». Colle toute la réponse de l'IA.")
        results = []
        for n in range(len(QUESTIONS)):
            verdict, answer = grade(n, "Réponse : " + answers[n]) if answers.get(n) else ("sans", "")
            results.append({"n": n, "verdict": verdict, "answer": answer, "text": "", "seconds": 0, "model": ""})
        self._new("collé:" + name.casefold(), name, "collée", "", "termine", results)
        return self.status()

    # ------------------------------------------------------------------ passage
    def start(self, whos=(ATLAS,)):
        with self.lock:
            self.ready()
            if self.state.evolution.running:
                raise ValueError("Un entraînement est en cours : attends sa fin.")
            known = {c["who"]: c for c in self.choices()}
            chosen = [known[w] for w in dict.fromkeys(map(str, whos)) if w in known]
            if not chosen:
                raise ValueError(STRICT if self.strict() and whos else "Choisis au moins une IA disponible.")
            if not self.port:
                raise ValueError("Atlas finit de démarrer : réessaie dans un instant.")
            self.launch("Préparation des questions", self._session, chosen)
        return self.status()

    def begin(self):
        """Une série par version d'Atlas, seulement si la personne l'a demandé."""
        if self.state.evolution.running or not self.port or any(
                r["who"] == ATLAS and r["version"] == __version__ and r["state"] in ("termine", "echec") for r in self.runs()):
            return False
        self.start()
        return True

    def _session(self, chosen):
        for i, one in enumerate(chosen):
            if not self._series(one, f" ({i + 1} sur {len(chosen)})" if len(chosen) > 1 else ""):
                return

    def _series(self, one, rank):
        """Une IA passe toute la série. False si la personne a arrêté."""
        version = __version__ if one["kind"] == ATLAS else ""
        last = next((r for r in self.runs() if r["who"] == one["who"]), None)
        if last and last["state"] in ("interrompu", "echec") and last["version"] == version and time.time() - last["created"] < RESUME:
            ident, results = last["id"], last["results"]
        else:
            ident, results = self._new(one["who"], one["label"], one["kind"], version, "en_cours", []), []
        state, why, done = "termine", "", {x["n"] for x in results}
        try:
            for n, (_, question, _, _) in enumerate(QUESTIONS):
                if n in done:
                    continue
                self.check()
                self.message = f"{one['label']}{rank} : question {n + 1} sur {len(QUESTIONS)}"
                text, seconds, model = {ATLAS: self._atlas, "locale": self._local, "en ligne": self._online}[one["kind"]](one["who"], question)
                self.check()                   # une réponse coupée par l'arrêt ne compte pas
                verdict, answer = grade(n, text)
                results.append({"n": n, "verdict": verdict, "answer": answer, "text": text[-1500:], "seconds": round(seconds, 1), "model": model})
                self._store(ident, "en_cours", "", results)
        except Stopped:
            state, why = "interrompu", "Arrêté."
        except Exception as exc:
            state, why = "echec", str(exc)[:300] or type(exc).__name__
        self._store(ident, state, why, results)
        return state != "interrompu"

    def _wait(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.check()
            time.sleep(0.1)

    def _atlas(self, who, question):
        """La question passe par /api/chat, comme si la personne l'écrivait. Reposée si la personne a eu besoin du moteur."""
        text = question if self.strict() else prompt(question)      # les moteurs sans IA reconnaissent la question seule, pas la consigne
        while True:
            self.check()
            self.resting = self.share.calm is not None and self.share.calm.waits(self)
            if self.resting or self.share.wanted.is_set() or self.share.lock.locked():
                time.sleep(0.2)
                continue
            self.asking -= 1
            chat = -10 ** 15 + self.asking         # à part : la conversation éphémère de la personne n'est pas remplacée
            self.memory.brief[chat] = []
            self.cut, begin = False, time.monotonic()
            try:
                code, data = self._post({"chat": chat, "message": text, "model": "auto", "web_mode": "off", "connectors": False, "use_memory": False, "pcb": False, "create": False, "tableau": True})
            finally:
                self.memory.brief.pop(chat, None)
            seconds = time.monotonic() - begin
            while self.share.holder is self:       # v0.71.0 : la réponse part juste avant que le moteur soit rendu, et ``cut`` n'est connu qu'ensuite
                self.check()
                time.sleep(0.01)
            self.check()
            if self.cut or code == 409 or str(data.get("error", "")).startswith("Conversation "):      # effacée si la personne en ouvre une éphémère
                continue
            if code != 200 and str(data.get("error", "")).startswith(EMPTY):
                return "", seconds, ""
            if code != 200:
                raise ValueError(str(data.get("error") or "Atlas n'a pas répondu."))
            self.share.pace(self, seconds)
            meta = data.get("metadata") or {}
            answer = str(data.get("answer") or "")
            if meta.get("unknown") and not meta.get("llm"):
                answer += "\nRéponse : je ne sais pas"      # un moteur sans IA qui s'abstient le dit autrement
            return answer, seconds, str(meta.get("model") or "sans IA")

    def _post(self, body):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=3600)
        try:
            here = f"127.0.0.1:{self.port}"
            conn.request("POST", "/api/chat", json.dumps(body), {"Host": here, "Origin": "http://" + here, "Content-Type": "application/json", "X-Local-Token": self.state.token})
            answer = conn.getresponse()
            return answer.status, json.loads(answer.read())
        finally:
            conn.close()

    def _local(self, who, question):
        begin = time.monotonic()
        try:
            text = self.share.ask(self, "", prompt(question), PREDICT, model=who, raw=True)
        except OllamaError as exc:
            if not str(exc).startswith(EMPTY):
                raise
            text = ""
        return str(text or ""), time.monotonic() - begin, who

    def _online(self, who, question):
        for pause in (*PATIENCE, None):
            self.check()
            begin = time.monotonic()
            try:
                with self.online.allow("tableau"):
                    text = self.online.chat(Quiet(self.cancel), who, [{"role": "user", "content": prompt(question)}], num_predict=PREDICT)
                return text, time.monotonic() - begin, ""
            except Refused:
                if pause is None:
                    raise
                self._wait(pause)
            except OllamaError:
                self.check()                   # arrêt demandé pendant la réponse
                raise
