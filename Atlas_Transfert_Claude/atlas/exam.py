"""Examen de l'IA locale (v0.16.0) : des questions jamais apprises, posées à chaque version pour mesurer les progrès.

Les questions viennent de trois endroits :
- huit questions de base, toujours les mêmes (``experience.BENCH``) ;
- un exercice confirmé sur quatre du mode Professeur, mis de côté au lieu de devenir une leçon ;
- les questions ajoutées par l'utilisateur.

Elles sont exclues de tout entraînement (``experience.exam_keys``). L'IA répond sans mémoire ni leçon, pour mesurer le modèle seul.
Nombres et code sont corrigés par Atlas ; une réponse rédigée est comparée à la réponse attendue par le modèle local lui-même,
ce qui reste une estimation. Deux versions ne sont comparées que sur les questions posées aux deux. Rien ne part en ligne.
"""
import json
import time
from math import comb

from .background import Job, Stopped, number
from .experience import BENCH, digest_question, normalized_answer, valid_pair
from .explorer import topic_text
from .sandbox import SandboxError, local_docker
from .teacher import ANSWERS, JUDGE, as_number, close, readable, run_code

DEFAULT = {"enabled": False, "size": 30, "every_hours": 1, "start_hour": 0, "end_hour": 0}
SHARE = 4                      # un exercice confirmé sur quatre est réservé
MAX_QUESTIONS = 1000
MAX_RUNS = 100
BASE_TOPIC = "Bases"


def clean(data):
    return {"enabled": data.get("enabled") is True, "size": number(data, "size", 5, 200, "Questions par examen", DEFAULT["size"]), "every_hours": 1,
            "start_hour": number(data, "start_hour", 0, 23, "Heure de début", 0), "end_hour": number(data, "end_hour", 0, 23, "Heure de fin", 0)}


def held_out(question):
    """Tirage stable, indépendant de la réponse de l'IA locale et du partage entraînement/validation."""
    return int(digest_question(question)[8:16], 16) % SHARE == 0


def compare(before, after):
    """Compare deux examens sur leurs questions communes. ``clear`` : écart peu probable par hasard (test des signes, 5 %)."""
    old = {r["key"]: r["ok"] for r in before if r["ok"] is not None}
    pairs = [(old[r["key"]], r["ok"], r["question"]) for r in after if r["ok"] is not None and r["key"] in old]
    gained, lost = [q for a, b, q in pairs if b and not a], [q for a, b, q in pairs if a and not b]
    n, k = len(gained) + len(lost), min(len(gained), len(lost))
    chance = min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n) if n else 1.0
    return {"common": len(pairs), "before": sum(a for a, _, _ in pairs), "after": sum(b for _, b, _ in pairs),
            "gained": gained[:20], "lost": lost[:20], "clear": chance < 0.05}


class Exam(Job):
    FILE, DEFAULT = "exam.json", DEFAULT
    clean = staticmethod(clean)

    def __init__(self, path, memory, share, evolution):
        super().__init__(path, share)
        self.memory, self.evolution = memory, evolution
        self.work = self.path.parent / "examen"
        with memory.connect() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS exam_questions(id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT NOT NULL UNIQUE, topic TEXT NOT NULL,
                kind TEXT NOT NULL, question TEXT NOT NULL, expected TEXT NOT NULL, origin TEXT NOT NULL, created REAL NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS exam_runs(id INTEGER PRIMARY KEY AUTOINCREMENT, created REAL NOT NULL, version TEXT NOT NULL,
                state TEXT NOT NULL, why TEXT NOT NULL, results TEXT NOT NULL)""")
            c.execute("UPDATE exam_runs SET state='interrompu' WHERE state='en_cours'")
        self.thread.start()

    # ------------------------------------------------------------------ questions
    def questions(self):
        with self.memory.connect() as c:
            return [{**dict(r), "expected": json.loads(r["expected"])} for r in c.execute("SELECT * FROM exam_questions ORDER BY id")]

    def _insert(self, topic, kind, question, expected, origin):
        with self.memory.connect() as c:
            if c.execute("SELECT COUNT(*) FROM exam_questions").fetchone()[0] >= MAX_QUESTIONS:
                return False
            return c.execute("INSERT OR IGNORE INTO exam_questions(key,topic,kind,question,expected,origin,created) VALUES(?,?,?,?,?,?,?)",
                             (digest_question(question), topic, kind, question, json.dumps(expected, ensure_ascii=False), origin, time.time())).rowcount > 0

    def _learned(self, key):
        with self.memory.connect() as c:
            return bool(c.execute("SELECT 1 FROM experience WHERE key=?", (key,)).fetchone()
                        or c.execute("SELECT 1 FROM lessons WHERE key=? OR key LIKE ?", (key, key + ":%")).fetchone())

    def reserve(self, topic, kind, question, expected):
        """Exercice confirmé par le Professeur. True s'il est gardé pour l'examen : il ne doit alors pas devenir une leçon."""
        return held_out(question) and not self._learned(digest_question(question)) and self._insert(topic, kind, question, expected, "professeur")

    def add(self, question, answer, topic=""):
        question, answer = valid_pair(question, answer)
        if self._learned(digest_question(question)):
            raise ValueError("Atlas a déjà appris cette question : elle ne peut plus servir à l'examen.")
        value = as_number(answer)
        kind, expected = ("calcul", {"answer": answer, "value": value}) if value is not None else ("savoir", {"answer": answer})
        if not self._insert(" ".join(str(topic).split())[:300] or "Mes questions", kind, question, expected, "toi"):
            raise ValueError("Cette question est déjà dans l'examen, ou l'examen est plein.")
        return self.status()

    def delete(self, ident):
        with self.memory.connect() as c:
            c.execute("DELETE FROM exam_questions WHERE id=?", (int(ident),))
        return self.status()

    def paper(self):
        """Questions du prochain examen : les bases, puis un tour par sujet dans l'ordre d'arrivée, pour rester comparable."""
        base = [{"key": digest_question(q), "topic": BASE_TOPIC, "kind": "base", "question": q, "expected": {"answer": a}} for q, a in BENCH]
        topics = {}
        for q in self.questions():
            topics.setdefault(q["topic"], []).append(q)
        rows, queues = [], list(topics.values())
        for i in range(max(map(len, queues), default=0)):
            rows += [q[i] for q in queues if i < len(q)]
        return (base + rows)[:self.config["size"]]

    # ------------------------------------------------------------------ état
    def version(self):
        active = self.evolution.active_info()
        if active:
            return active["name"] + (" (essai)" if active.get("trial") else "")
        return self.share.engine.resolve("auto")[0]

    def runs(self, limit=20):
        with self.memory.connect() as c:
            rows = c.execute("SELECT * FROM exam_runs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        out = [{**dict(r), "results": json.loads(r["results"])} for r in rows]
        for r in out:
            graded = [x["ok"] for x in r["results"] if x["ok"] is not None]
            r.update(asked=len(graded), good=sum(graded), skipped=len(r["results"]) - len(graded))
        return out

    def measures(self):
        """Résultat du dernier examen terminé, par sujet."""
        last = next((r for r in self.runs() if r["state"] == "termine"), None)
        out = {}
        for x in last["results"] if last else []:
            if x["ok"] is not None:
                t = out.setdefault(x["topic"], {"good": 0, "asked": 0})
                t["asked"] += 1
                t["good"] += bool(x["ok"])
        return out

    def objective_measures(self, objectives):
        """Résultat par texte d'objectif, pour la page Direction."""
        found = self.measures()
        return {o["text"]: found[topic_text(o["text"])] for o in objectives if topic_text(o["text"]) in found}

    def status(self):
        with self.lock:
            runs = self.runs()
            done = [r for r in runs if r["state"] == "termine"]
            before = next((r for r in done[1:] if r["version"] != done[0]["version"]), None) if done else None
            progress = {**compare(before["results"], done[0]["results"]), "from": before["version"], "to": done[0]["version"]} if before else None
            try:
                version = self.version()
            except Exception:
                version = ""
            questions = self.questions()
            return {"config": self.config, "running": self.running, "message": self.message, "version": version, "runs": runs, "progress": progress,
                    "measures": self.measures(), "paper": len(self.paper()), "total": len(questions),
                    "questions": [{k: q[k] for k in ("id", "topic", "kind", "question", "origin")} | {"answer": q["expected"].get("answer", "")}
                                  for q in reversed(questions)][:100]}

    # ------------------------------------------------------------------ passage
    def start(self):
        with self.lock:
            self.ready()
            if self.evolution.running:
                raise ValueError("Un entraînement est en cours : attends sa fin.")
            self.launch("Préparation de l'examen", self._session, self.version(), self.paper())
        return self.status()

    def begin(self):
        """Un examen par version : départ automatique quand le modèle actif n'a pas encore été examiné."""
        if self.evolution.running:
            return False
        with self.memory.connect() as c:
            if c.execute("SELECT 1 FROM exam_runs WHERE version=? AND state IN ('termine','echec')", (self.version(),)).fetchone():
                return False
        self.start()
        return True

    def _session(self, version, paper):
        results, state, why = [], "termine", ""
        with self.memory.connect() as c:
            run = c.execute("INSERT INTO exam_runs(created,version,state,why,results) VALUES(?,?,'en_cours','','[]')", (time.time(), version)).lastrowid
            c.execute("DELETE FROM exam_runs WHERE id NOT IN (SELECT id FROM exam_runs ORDER BY id DESC LIMIT ?)", (MAX_RUNS,))
        try:
            docker = True
            try:
                local_docker()
            except SandboxError:
                docker = False
            for i, q in enumerate(paper, 1):
                self.check()
                if self.version() != version:
                    raise ValueError("Le modèle a changé pendant l'examen. Relance-le.")
                self.message = f"Question {i} sur {len(paper)}"
                ok, answer, note = (None, "", "Docker absent : code non vérifié") if q["kind"] == "code" and not docker else self._grade(q)
                results.append({"key": q["key"], "topic": q["topic"], "question": q["question"], "expected": str(q["expected"].get("answer", ""))[:3000],
                                "ok": ok, "answer": answer, "note": note})
                self._save_run(run, "en_cours", "", results)
        except Stopped:
            state, why = "interrompu", "Examen arrêté : il ne compte pas."
        except Exception as exc:
            state, why = "echec", str(exc)[:300]
        self._save_run(run, state, why, results)

    def _save_run(self, run, state, why, results):
        with self.memory.connect() as c:
            c.execute("UPDATE exam_runs SET state=?,why=?,results=? WHERE id=?", (state, why, json.dumps(results, ensure_ascii=False), run))

    def _grade(self, q):
        """(réussi ou None, réponse, remarque)."""
        kind, expected = q["kind"], q["expected"]
        format_ = ANSWERS["savoir"] if kind == "base" else ANSWERS[kind]
        data = self.share.ask(self, "Tu es Atlas, une IA locale. " + format_, q["question"], 1500)
        if kind == "base":
            answer = str((data or {}).get("answer", ""))[:300]
            a, b = as_number(answer), as_number(expected["answer"])
            return close(a, b) or normalized_answer(answer) == normalized_answer(expected["answer"]), answer, ""
        answer = readable(kind, data)
        if not answer:
            return False, "", "Réponse illisible"
        if kind == "calcul":
            return close(as_number(data.get("answer")), expected["value"]), answer, ""
        if kind == "code":
            result = run_code(self.work, str(data.get("code")), expected["tests"], self.cancel)
            self.check()
            return bool(result["passed"]), answer, "Tests réussis" if result["passed"] else "Tests échoués"
        verdict = self.share.ask(self, JUDGE, f"Question : {q['question'][:1500]}\n\nRéponse A :\n<<<\n{expected['answer'][:3000]}\n>>>\n\n"
                                 f"Réponse B :\n<<<\n{answer[:3000]}\n>>>", 200)
        if not isinstance((verdict or {}).get("same"), bool):
            return None, answer, "Comparaison illisible"
        return verdict["same"], answer, " ".join(str(verdict.get("why") or "").split())[:300]
