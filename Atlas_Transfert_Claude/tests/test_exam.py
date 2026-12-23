"""v0.16.0 : examen sur des questions jamais apprises, limites d'entraînement et essai d'une version refusée."""
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas import memory_training
from atlas.background import EngineShare
from atlas.evolution import Evolution
from atlas.exam import Exam, clean, compare, held_out
from atlas.experience import BENCH, decision, digest_question
from atlas.lessons import Lessons
from atlas.memory import Memory
from atlas.sandbox import SandboxError
from tests.test_memory_training import FakeEngine, fake_launch, prepare_fake, wait_for


class Local:
    """Modèle local : connaît ``answers`` par question et juge juste ce qui contient « oui »."""

    def __init__(self):
        self.cancel_event = threading.Event()
        self.answers, self.calls, self.gate = {}, [], None

    def resolve(self, name, *a):
        return "local", 8192, 1024, {}

    def chat(self, model, messages, **kw):
        self.calls.append(messages)
        if self.gate:
            self.gate.wait(5)
        user = messages[1]["content"]
        if messages[0]["content"].startswith("Tu compares deux"):
            return json.dumps({"same": "oui" in user.split("Réponse B")[1], "why": "raison"})
        return json.dumps(self.answers.get(user, {"answer": "0"}))


class FakeEvolution:
    running = None

    def __init__(self):
        self.active = None

    def active_info(self):
        return self.active


def question(kind_ok=True):
    """Question tirée (ou non) pour l'examen."""
    return next(q for q in (f"Combien font {i} fois 7 ?" for i in range(1000)) if held_out(q) == kind_ok)


class ExamTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.memory = Memory(self.root / "a.db")
        self.lessons = Lessons(self.memory)
        from atlas.experience import Experience
        self.experience = Experience(self.memory)
        self.local, self.evolution = Local(), FakeEvolution()
        self.e = Exam(self.root, self.memory, EngineShare(self.local, threading.Lock()), self.evolution)
        self.addCleanup(self.e.close)
        p = patch("atlas.exam.local_docker", side_effect=SandboxError("absent"))
        p.start()
        self.addCleanup(p.stop)

    def go(self):
        self.e.start()
        wait_for(lambda: not self.e.running)
        return self.e.runs()[0]

    def test_bases_et_corrections(self):
        for q, a in BENCH[:6]:
            self.local.answers[q] = {"answer": a + "."}
        self.e.add("Combien font 6 fois 7 ?", "42", "Calcul")
        self.e.add("La Terre tourne-t-elle autour du Soleil ?", "Elle tourne autour du Soleil")
        self.local.answers.update({"Combien font 6 fois 7 ?": {"answer": 42.0}, "La Terre tourne-t-elle autour du Soleil ?": {"answer": "oui"}})
        self.e._insert("Python", "code", "Écris f", {"answer": "x", "tests": "import unittest"}, "professeur")
        run = self.go()
        self.assertEqual((run["state"], run["good"], run["asked"], run["skipped"]), ("termine", 8, 10, 1))
        self.assertEqual(self.e.measures()["Calcul"], {"good": 1, "asked": 1})
        self.assertEqual(self.e.objective_measures([{"text": "Calcul"}, {"text": "Autre"}]), {"Calcul": {"good": 1, "asked": 1}})
        self.assertNotIn("Python", self.e.measures())

    def test_code_dans_le_bac_a_sable(self):
        self.e._insert("Python", "code", "Écris f", {"answer": "x", "tests": "TESTS"}, "professeur")
        self.local.answers["Écris f"] = {"code": "def f(): return 1"}
        seen = []

        def run(work, code, tests, cancel):
            seen.append((code, tests))
            return {"passed": True}
        with patch("atlas.exam.local_docker", lambda: "docker"), patch("atlas.exam.run_code", run):
            self.go()
        self.assertEqual(seen, [("def f(): return 1", "TESTS")])
        self.assertEqual(self.e.measures()["Python"], {"good": 1, "asked": 1})

    def test_jamais_dans_l_entrainement(self):
        kept, other = question(), question(False)
        self.assertTrue(self.e.reserve("Calcul", "calcul", kept, {"answer": "7", "value": 7}))
        self.assertFalse(self.e.reserve("Calcul", "calcul", other, {"answer": "7", "value": 7}))
        for q in (kept, other):
            self.experience.add(q, "sept")
        keys = {r["key"] for part in ("train", "valid") for r in memory_training.build(self.memory)[part]}
        self.assertNotIn(digest_question(kept), keys)
        self.assertIn(digest_question(other), keys)
        snap = self.experience.snapshot()
        self.assertEqual([r["question"] for r in snap["train"] + snap["valid"]], [other])

    def test_question_deja_apprise_refusee(self):
        self.experience.add("Quelle est ma ville ?", "Lyon")
        self.lessons.add("Quel est le plus grand océan ?", "Le Pacifique", source="chat", provider="x", model="y", trainable=False)
        for q in ("Quelle est ma ville ?", "Quel est le plus grand océan ?", BENCH[0][0]):
            with self.assertRaises(ValueError):
                self.e.add(q, "réponse")
        self.e.add("Question nouvelle ?", "Réponse")
        with self.assertRaises(ValueError):
            self.e.add("question  nouvelle ?", "Réponse")

    def test_automatique_une_fois_par_version(self):
        self.e.configure({"enabled": True, "size": 5})
        self.assertTrue(self.e.tick())
        wait_for(lambda: not self.e.running)
        self.e.last_run = 0
        self.assertFalse(self.e.tick())
        self.evolution.active = {"name": "atlas-moe:rev-1", "trial": True}
        for q, a in BENCH[:5]:
            self.local.answers[q] = {"answer": a}
        self.assertTrue(self.e.tick())
        wait_for(lambda: not self.e.running)
        status = self.e.status()
        p = status["progress"]
        self.assertEqual((p["from"], p["to"], p["common"], p["before"], p["after"]), ("local", "atlas-moe:rev-1 (essai)", 5, 0, 5))
        self.assertFalse(p["clear"])      # cinq questions ne suffisent pas

    def test_version_changee_et_arret(self):
        self.local.gate = threading.Event()
        self.e.start()
        wait_for(lambda: self.local.calls)
        self.evolution.active = {"name": "autre"}
        self.local.gate.set()
        wait_for(lambda: not self.e.running)
        self.assertEqual(self.e.runs()[0]["state"], "echec")
        self.local.gate = threading.Event()
        n = len(self.local.calls)
        self.e.start()
        wait_for(lambda: len(self.local.calls) > n)
        self.e.halt()
        self.local.gate.set()
        wait_for(lambda: not self.e.running)
        self.assertEqual(self.e.runs()[0]["state"], "interrompu")
        self.assertEqual(self.e.measures(), {})

    def test_comparaison(self):
        rows = lambda flags: [{"key": str(i), "ok": f, "question": str(i)} for i, f in enumerate(flags)]
        r = compare(rows([False] * 8 + [True, None]), rows([True] * 8 + [True, True]))
        self.assertEqual((r["common"], r["before"], r["after"], r["clear"]), (9, 1, 9, True))
        self.assertFalse(compare(rows([True, False]), rows([False, True]))["clear"])
        for bad in ({"size": 1}, {"start_hour": 30}):
            with self.assertRaises(ValueError):
                clean(bad)


class LimitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.memory = Memory(self.root / "a.db")
        self.py = self.root / "python"
        self.py.write_text("")
        for p in (patch("atlas.evolution.neural_python", return_value=self.py), patch("atlas.evolution.free_disk", return_value=100),
                  patch("atlas.evolution.power_on_ac", return_value=True)):
            p.start()
            self.addCleanup(p.stop)
        self.lock = threading.Lock()
        self.e = Evolution(self.root, self.memory, FakeEngine(), self.lock)
        self.addCleanup(lambda: self.e.close())

    def fill(self, n):
        for i in range(n):
            self.e.add_feedback(f"Question numéro {i} ?", f"Réponse {i}")

    def test_limites(self):
        self.fill(500)
        small = memory_training.build(self.memory, limit=100)
        self.assertEqual((len(small["train"]), len(small["valid"])), (100, 64))
        self.assertGreater(len(memory_training.build(self.memory, limit=2000)["train"]), 256)
        self.e.configure({"steps": 1000, "max_examples": 2000, "min_gain": 0.5})
        self.assertEqual(self.e.memory_preview()["excluded"]["cap"], 0)
        for bad in ({"steps": 1001}, {"max_examples": 5000}, {"min_gain": -1}, {"min_gain": "x"}, {"min_gain": float("nan")}):
            with self.assertRaises(ValueError):
                self.e.configure(bad)

    def test_seuil(self):
        tests = [True] * len(BENCH)
        base, better = ({"loss": x, "validation_count": 5, "regression": tests} for x in (1.0, 0.99))
        self.assertFalse(decision(base, better)["accepted"])
        self.assertTrue(decision(base, better, 0.5)["accepted"])
        self.assertFalse(decision(base, base, 0)["accepted"])
        self.assertFalse(decision(base, {**better, "regression": [False] + tests[1:]}, 0)["accepted"])

    def test_essai_d_une_version_refusee(self):
        self.fill(60)
        self.e.configure({"min_gain": 20, "auto_activate": True})
        prepare_fake(self.e.root, "mini")
        with patch("atlas.evolution.subprocess.Popen", side_effect=fake_launch()):
            rid = self.e.start_memory("cpu")["id"]
            wait_for(lambda: self.e.running is None)
        self.assertEqual(self.e._report(rid)["state"], "rejected", self.e._report(rid))
        self.assertIsNone(self.e.active_info())
        with self.assertRaises(ValueError):
            self.e.activate(rid)
        self.e.try_version(rid)
        self.assertEqual((self.e.active_info()["id"], self.e.active_info()["trial"]), (rid, True))
        self.assertIsNone(self.e.active_info(trial=False))
        again = Evolution(self.root, self.memory, FakeEngine(), threading.Lock())     # Atlas redémarré : l'essai est fini
        self.addCleanup(again.close)
        self.assertIsNone(again.active_info())
        self.e.try_version(None)
        self.assertIsNone(self.e.active_info())
        self.lock.acquire()
        with self.assertRaises(ValueError):
            self.e.try_version(rid)
        self.lock.release()
        self.assertIsNone(self.e.active_info())


if __name__ == "__main__":
    unittest.main()
