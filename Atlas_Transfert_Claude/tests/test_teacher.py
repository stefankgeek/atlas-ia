"""v0.15.0 : mode Professeur. Modèle local, IA en ligne et bac à sable simulés : rien ne sort."""
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from atlas.background import EngineShare
from atlas.direction import Direction
from atlas.experience import Experience
from atlas.lessons import Lessons
from atlas.memory import Memory
from atlas.online import Online, Refused
from atlas.sandbox import SandboxError
from atlas.teacher import Teacher, as_number, clean, close, family, readable
from tests.test_online import ServerBase
from tests.test_online import ServerBase

MODELS = [{"name": "en-ligne:groq/a", "provider": "groq", "label": "Qwen3.8 27B"}, {"name": "en-ligne:ovh/b", "provider": "ovh", "label": "Qwen3.5 397B"},
          {"name": "en-ligne:cloudflare/c", "provider": "cloudflare", "label": "GPT-OSS 120B"}, {"name": "en-ligne:ovh/d", "provider": "ovh", "label": "DeepSeek V4.1 Flash"}]


class Local:
    """Modèle local : écrit l'exercice voulu, répond ``mine``, juge avec ``same``."""

    def __init__(self):
        self.cancel_event = threading.Event()
        self.calls, self.exercises, self.mine, self.same = [], [], {}, []

    def resolve(self, name, *a):
        return "local", 8192, 1024, {}

    def chat(self, model, messages, **kw):
        system = messages[0]["content"]
        self.calls.append(messages)
        if system.startswith("Tu écris des exercices"):
            return json.dumps({"exercises": self.exercises})
        if system.startswith("Tu compares deux"):
            return json.dumps({"same": self.same.pop(0), "why": "raison"})
        return json.dumps(self.mine)


class TeacherTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.memory = Memory(self.root / "a.db")
        self.direction = Direction(self.memory)
        self.direction.save({"mission": "SECRETMISSION", "objectives": [{"text": "Progresser en Python"}], "rules": [{"text": "SECRETREGLE"}]})
        self.online = Online(self.root, self.memory, self.root / ".env")
        self.online.config["enabled"] = True
        self.lessons, self.experience = Lessons(self.memory), Experience(self.memory)
        self.local, self.sent, self.replies = Local(), [], {}
        for p in (patch.object(self.online, "models", lambda: MODELS), patch.object(self.online, "rank", lambda kind: MODELS),
                  patch.object(self.online, "chat", self.reply), patch("atlas.teacher.local_docker", lambda: "docker")):
            p.start()
            self.addCleanup(p.stop)
        self.lock = threading.Lock()
        self.t = Teacher(self.root, self.memory, EngineShare(self.local, self.lock), self.direction, self.online, self.lessons, self.experience)

    def tearDown(self):
        self.t.close()
        self.tmp.cleanup()

    def reply(self, engine, model, messages, **kw):
        self.assertIsNotNone(self.online.local.scope)               # appel fait avec une autorisation ouverte
        self.sent.append((model, messages))
        value = self.replies.get(model, [Refused("quota")])
        value = value.pop(0) if len(value) > 1 else value[0]
        if isinstance(value, Exception):
            raise value
        return json.dumps(value)

    def go(self, kind, question="Combien font 6 fois 7 dans ce problème ?", **start):
        self.local.exercises = [{"kind": kind, "question": question}]
        self.t.start(**start)
        end = time.time() + 10
        while self.t.running and time.time() < end:
            time.sleep(0.01)
        self.assertFalse(self.t.running)
        return self.t.items()[0]

    def test_professeur_autonome_local_sans_connexion(self):
        self.online.config["enabled"] = False
        self.t.configure({"local_only":True,"subjects":["Loi d'Ohm"],"per_session":1})
        self.assertEqual(self.t.topics(),["électronique"])
        self.assertFalse(self.t.obstacle())
        self.local.mine = {"answer":-999}
        self.t.start()
        end=time.time()+5
        while self.t.running and time.time()<end:
            time.sleep(.01)
        self.assertFalse(self.t.running)
        item=self.t.items()[0]
        self.assertEqual((item["state"],item["known"]),("apprise",0))
        self.assertIn("indépendamment",item["proof"])
        self.assertEqual(self.sent,[])
        result=self.lessons.list()["items"][0]
        self.assertEqual((result["verified"],result["trainable"]),(1,1))
        with self.assertRaises(ValueError):
            self.t.start("Histoire de l'art")
        self.assertFalse(self.t.running)

    def test_local_ne_melange_pas_examen_acee_et_entrainement(self):
        from atlas.teacher import local_questions
        from atlas.evolutive import exercises
        for domain in ("arithmétique","pourcentages","équations","comptage","comparaison","suites"):
            _,sealed,_=exercises.sealed(domain,min(3,exercises.max_level(domain)))
            self.assertFalse({exercises.digest(x["question"]) for x in local_questions(domain,10)} & sealed)
        self.t.configure({"local_only":True,"per_session":1,"subjects":["calcul"]})
        self.t.exam=Mock(**{"reserve.return_value":True})
        self.local.mine={"answer":0}
        self.assertTrue(self.t.begin())
        end=time.time()+5
        while self.t.running and time.time()<end:
            time.sleep(.01)
        self.assertEqual(self.t.items()[0]["state"],"examen")
        self.assertEqual(self.lessons.list()["total"],0)
        self.assertFalse(self.sent)

    def test_calcul_confirme_devient_une_lecon(self):
        self.local.mine = {"answer": 40}
        self.replies = {MODELS[0]["name"]: [{"answer": 42, "expression": "6*7", "explanation": "Produit"}],
                        MODELS[2]["name"]: [{"answer": "42", "expression": "6*7", "explanation": "Multiplier"}]}
        item = self.go("calcul")
        self.assertEqual((item["state"], item["known"]), ("apprise", 0))
        self.assertIn("calcul refait", item["proof"])
        self.assertEqual([m for m, _ in self.sent], [MODELS[0]["name"], MODELS[2]["name"]])     # deux familles différentes
        lesson = self.lessons.list()["items"][0]
        self.assertEqual((lesson["provider"], lesson["verified"], lesson["trainable"], lesson["source"]), ("Cloudflare", 1, 1, "professeur"))
        self.assertNotIn("SECRET", json.dumps(self.sent, ensure_ascii=False) + json.dumps(self.local.calls, ensure_ascii=False))

    def test_question_gardee_pour_l_examen(self):
        self.t.exam = Mock(**{"reserve.return_value": True})
        self.local.mine = {"answer": 42}
        self.replies = {m["name"]: [{"answer": 42, "expression": "6*7"}] for m in MODELS}
        item = self.go("calcul")
        self.assertEqual((item["state"], item["known"], self.lessons.list()["total"]), ("examen", 1, 0))
        self.assertEqual(self.t.exam.reserve.call_args[0][3]["value"], 42)

    def test_deja_su(self):
        self.local.mine = {"answer": "42,0"}
        self.replies = {m["name"]: [{"answer": 42, "expression": "6*7"}] for m in MODELS}
        self.assertEqual(self.go("calcul")["state"], "deja_su")
        self.assertEqual(self.lessons.list()["total"], 0)
        self.assertEqual(self.t.progress(), [{"topic": "Progresser en Python", "asked": 1, "known": 1}])

    def test_desaccord_et_choix(self):
        self.replies = {MODELS[0]["name"]: [{"answer": 41}], MODELS[2]["name"]: [{"answer": 42}]}
        item = self.go("calcul")
        self.assertEqual(item["state"], "a_trancher")
        self.assertEqual(self.lessons.list()["total"], 0)
        with self.assertRaises(ValueError):
            self.t.decide(item["id"], 5)
        self.t.decide(item["id"], 1)
        self.assertEqual(self.lessons.list()["items"][0]["verified"], 0)
        with self.assertRaises(ValueError):
            self.t.decide(item["id"], 0)
        item = self.go("calcul", "Quel est le double de vingt et un ?")
        self.t.decide(item["id"], "moi", "42")
        self.assertEqual(self.experience.rows()[0]["answer"], "42")
        item = self.go("calcul", "Quel est le triple de quatorze ?")
        self.t.decide(item["id"], "aucune")
        self.assertEqual(self.t.items()[0]["state"], "ecartee")

    def test_connaissance(self):
        self.replies = {m["name"]: [{"answer": "Une liste est modifiable."}] for m in MODELS}
        self.local.mine, self.local.same = {"answer": "Je ne sais pas"}, [True, False]
        item = self.go("savoir", "Quelle différence entre liste et tuple ?")
        self.assertEqual((item["state"], item["proof"]), ("apprise", "Deux IA d'accord"))
        self.assertEqual(self.lessons.list()["items"][0]["verified"], 0)   # accord n'est pas preuve
        self.local.same = [False]
        self.assertEqual(self.go("savoir", "Quand utiliser un ensemble en Python ?")["state"], "a_trancher")

    def test_une_seule_ia(self):
        self.replies = {MODELS[0]["name"]: [{"answer": "Oui"}]}
        item = self.go("savoir", "Une chaîne Python est-elle modifiable ?")
        self.assertEqual(item["state"], "a_trancher")
        self.assertIn("Une seule IA", item["why"])

    def test_code_teste_par_une_autre_ia(self):
        self.local.mine = {"code": "def f():\n    return 0"}
        self.replies = {MODELS[0]["name"]: [{"code": "def f():\n    return 1", "explanation": "ok"}],
                        MODELS[2]["name"]: [{"tests": "import unittest\nfrom solution import f"}]}
        seen = []

        def run(runtime, folder, **kw):
            seen.append(((folder / "solution.py").read_text(), (folder / "test_solution.py").read_text()))
            return {"passed": "return 1" in seen[-1][0], "exit_code": 0, "log": "", "reason": ""}
        with patch("atlas.teacher.run_tests", run):
            item = self.go("code", "Écris une fonction f qui renvoie 1.")
        self.assertEqual((item["state"], item["proof"]), ("apprise", "Tests de GPT-OSS 120B réussis"))
        self.assertEqual(len(seen), 2)
        self.assertEqual(self.lessons.list()["items"][0]["verified"], 1)
        self.assertEqual(list((self.root / "professeur").iterdir()), [])

    def test_code_refuse_puis_corrige(self):
        self.replies = {MODELS[0]["name"]: [{"code": "def f():\n    return 2"}, {"code": "def f():\n    return 1"}],
                        MODELS[2]["name"]: [{"tests": "import unittest"}]}
        fake = lambda r, folder, **kw: {"passed": "return 1" in (folder / "solution.py").read_text(), "exit_code": 1, "log": "KO", "reason": ""}
        with patch("atlas.teacher.run_tests", fake):
            self.assertEqual(self.go("code", "Écris une fonction f qui renvoie 1.")["state"], "apprise")
            self.replies[MODELS[0]["name"]] = [{"code": "def f():\n    return 2"}]
            item = self.go("code", "Écris une fonction f qui renvoie un entier égal à 1.")
        self.assertEqual(item["state"], "a_trancher")
        self.assertIn("KO", item["log"])

    def test_sans_docker_pas_de_code(self):
        with patch("atlas.teacher.local_docker", side_effect=SandboxError("absent")):
            item = self.go("code", "Écris une fonction f qui renvoie 1.")
        self.assertEqual((item["state"], self.sent), ("echec", []))

    def test_conditions_et_limites(self):
        self.replies = {m["name"]: [{"answer": 42, "expression": "6*7"}] for m in MODELS}
        self.t.configure({"per_day": 1})
        self.go("calcul")
        with self.assertRaises(ValueError):
            self.t.start()
        self.online.config["enabled"] = False
        self.assertIn("Autorise", self.t.obstacle())
        self.t.configure({"enabled": True, "per_day": 5})
        self.assertFalse(self.t.tick())
        self.online.config["enabled"] = True
        self.t.allowed = lambda: False
        self.assertFalse(self.t.tick())
        self.t.allowed = lambda: True
        self.assertTrue(self.t.tick())

    def test_fermeture_attend_la_seance(self):
        entered, chat = threading.Event(), self.local.chat

        def slow(*args, **kw):
            entered.set()
            time.sleep(0.3)
            return chat(*args, **kw)
        self.local.chat = slow
        self.t.start()
        self.assertTrue(entered.wait(5))
        self.t.close()
        self.assertFalse(self.t.worker.is_alive())

    def test_question_privee_ou_deja_posee_ecartee(self):
        self.replies = {m["name"]: [{"answer": 42, "expression": "6*7"}] for m in MODELS}
        self.go("calcul")
        count = len(self.sent)
        for question in ("Combien font 6 fois 7 dans ce problème ?", "Écris à jean.dupont@exemple.fr combien font 6 fois 7 ?"):
            self.assertEqual(self.go("calcul", question)["state"], "echec")
        self.assertEqual(len(self.sent), count)

    def test_outils(self):
        self.assertEqual(family("Qwen3.8 27B"), family("Qwen3.5 397B"))
        self.assertTrue(close(as_number("1 234,5"), 1234.5))
        self.assertIsNone(as_number("beaucoup"))
        self.assertFalse(close(None, None))
        self.assertEqual(readable("code", {"code": ""}), "")
        for bad in ({"per_day": 0}, {"subjects": ["moi@exemple.fr"]}, {"subjects": 3}):
            with self.assertRaises(ValueError):
                clean(bad)
        self.experience.add("Comment trier une liste en Python ?", "Avec sorted().")
        self.assertEqual(self.t.gaps(), ["Comment trier une liste en Python ?"])


class RouteTests(ServerBase):
    def test_routes(self):
        teacher = self.state.teacher
        self.assertEqual(teacher.configure({"subjects": "Python\n\nPython"})["config"]["subjects"], ["Python"])
        self.state.evolutive.mode = "strict"
        self.assertFalse(teacher.allowed())
        code, data = self.request("GET", "/api/teacher")
        self.assertEqual((code, data["topics"], data["running"]), (200, ["Python"], False))
        self.assertEqual(self.request("POST", "/api/teacher/start", {})[0], 400)
        self.assertEqual(self.request("POST", "/api/teacher/clear", {})[0], 200)


class RouteTests(ServerBase):
    def test_routes(self):
        config = self.post("/api/teacher/config", {"subjects": "Python\n\nPython"})["config"]
        self.assertEqual((config["subjects"], config["enabled"]), (["Python"], False))
        self.assertEqual(self.post("/api/teacher/clear", {})["items"], [])
        self.post("/api/teacher/decide", {"id": 1, "choice": 0}, 400)
        with patch.object(type(self.state.evolutive), "mode", "strict"):
            self.assertIn("stricte", self.post("/api/teacher/start", {}, 400)["error"])
        self.assertEqual(self.srv.posts, [])


if __name__ == "__main__":
    unittest.main()
