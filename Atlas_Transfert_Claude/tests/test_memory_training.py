"""Tests v0.10.0 : entraîner avec la mémoire locale (jeu de données, machines, nœud d'entraînement)."""
import base64
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from atlas.brain_config import BRAINS, cpu_training_profile
from atlas.evolution import CLUSTER_REQUEST, Evolution
from atlas.experience import BENCH, MIN_TRAIN, MIN_VALID
from atlas.memory import Memory
from atlas.memory_training import build, clean_selection, passages, preview
from atlas.personal import PersonalMemory
from atlas.train_node import TrainingNode, validate_job

from atlas.brain_config import base_folder


def wait_for(predicate, timeout=10):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        if predicate():
            return
        time.sleep(.025)
    raise AssertionError("Délai dépassé")


def prepare_fake(root, key="mini"):
    p = base_folder(root, key)
    p.mkdir(parents=True, exist_ok=True)
    (p / "config.json").write_text(json.dumps({"model_type": BRAINS[key]["arch"]}))
    (p / "tokenizer_config.json").write_text("{}")
    (p / "model.safetensors").write_bytes(b"mock")
    (p / "atlas_prepared.json").write_text(json.dumps({"repo": BRAINS[key]["repo"], "revision": "a" * 40}))


def fill(m, facts=20, notes=12):
    pm = PersonalMemory(m)
    for i in range(facts):
        pm.add(f"L'utilisateur possède le projet numéro {i} appelé Orion{i}")
    for i in range(notes):
        m.add_note(f"Recette {i}", f"Pour la recette {i}, mélanger {i} œufs et de la farine. " * 3)
    return pm


class FakeEngine:
    def __init__(self, hw=None):
        self.download = {"active": False}
        self.last_activity = time.monotonic()
        self.hw = hw or {"ram": 32, "ram_free": 24, "cores": 8, "gpu": [], "gpu_other": []}

    def refresh_hardware(self, force=False):
        return self.hw

    def unload(self):
        pass


class DatasetTests(unittest.TestCase):
    def test_build_sources_secrets_and_exclusions(self):
        with tempfile.TemporaryDirectory() as d:
            m = Memory(Path(d) / "db")
            fill(m)
            m.add_note("Accès", "Mon mot de passe est hunter2")
            nid = m.add_note("Privé", "Texte que je ne veux pas apprendre au modèle.")
            with m.connect() as c:
                c.execute("INSERT INTO notes(title,text,kind,updated) VALUES('Web : page','Extrait web','web automatique',1)")
            data = build(m)
            questions = [r["question"] for r in data["train"] + data["valid"]]
            self.assertTrue(data["ready"], data["excluded"])
            self.assertGreaterEqual(len(data["valid"]), MIN_VALID)
            self.assertEqual(data["counts"]["web"], 0)          # décoché par défaut
            self.assertGreaterEqual(data["excluded"]["secret"], 1)
            self.assertFalse(any("hunter2" in r["answer"] for r in data["train"] + data["valid"]))
            self.assertIn("Que sais-tu de moi ?", questions)
            self.assertTrue(any("Privé" in q for q in questions))
            excluded = build(m, {"exclude_notes": [nid], "sources": {"web": True}})
            self.assertFalse(any("Privé" in r["question"] for r in excluded["train"] + excluded["valid"]))
            self.assertEqual(excluded["counts"]["web"], 1)
            self.assertNotEqual(excluded["digest"], data["digest"])
            self.assertEqual(build(m)["digest"], data["digest"])  # stable

    def test_not_ready_and_preview_hides_text(self):
        with tempfile.TemporaryDirectory() as d:
            m = Memory(Path(d) / "db")
            m.add_note("Seule note", "Un petit texte.")
            p = preview(m)
            self.assertFalse(p["ready"])
            self.assertTrue(p["reasons"])
            self.assertNotIn("Un petit texte", json.dumps(p, ensure_ascii=False))

    def test_bench_and_selection_cleaning(self):
        sel = clean_selection({"sources": {"web": True, "inconnu": True}, "exclude_notes": ["3", "x", 2]})
        self.assertTrue(sel["sources"]["web"])
        self.assertNotIn("inconnu", sel["sources"])
        self.assertEqual(sel["exclude_notes"], [2, 3])
        with tempfile.TemporaryDirectory() as d:
            m = Memory(Path(d) / "db")
            fill(m)
            data = build(m)
            bench = {q for q, _ in BENCH}
            self.assertFalse(bench & {r["question"] for r in data["train"] + data["valid"]})

    def test_passages_cut_long_text(self):
        parts = passages("Phrase. " * 600)
        self.assertGreater(len(parts), 2)
        self.assertTrue(all(len(p) <= 1400 for p in parts))


class CpuProfileTests(unittest.TestCase):
    def test_cpu_profiles(self):
        hw = {"ram": 32, "ram_free": 24, "cores": 8}
        self.assertTrue(cpu_training_profile(hw, "mini")["eligible"])
        self.assertTrue(cpu_training_profile(hw, "light")["eligible"])
        self.assertFalse(cpu_training_profile({"ram": 16, "ram_free": 12, "cores": 8}, "light")["eligible"])
        self.assertFalse(cpu_training_profile(hw, "large")["eligible"])
        self.assertGreater(cpu_training_profile(hw, "light")["estimated_minutes"], cpu_training_profile(hw, "mini")["estimated_minutes"])


def fake_launch(loss=0.9):
    def launch(args, **kw):
        spec = json.loads(Path(args[-1]).read_text())
        folder = Path(spec["job"])
        (folder / "adapter").mkdir(exist_ok=True)
        (folder / "adapter" / "adapter_model.safetensors").write_bytes(b"simulated")
        (folder / "adapter" / "adapter_config.json").write_text(json.dumps({"peft_type": "LORA"}))
        report = {"base": spec["base"], "base_revision": spec["base_revision"], "parent": spec["parent"], "digest": spec["digest"],
                  "device": spec.get("device"), "baseline": {"loss": 1.0, "regression": [True] * 8, "validation_count": 5},
                  "candidate": {"loss": loss, "regression": [True] * 8, "validation_count": 5}}
        (folder / "neural_report.json").write_text(json.dumps(report))
        launch.specs.append(spec)
        proc = MagicMock()
        proc.poll.return_value = 0
        proc.returncode = 0
        proc.wait.return_value = 0
        return proc
    launch.specs = []
    return launch


class EvolutionMemoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.m = Memory(root / "atlas.sqlite3")
        fill(self.m)
        self.py = root / "python"
        self.py.write_text("")
        self.e = Evolution(root, self.m, FakeEngine(), threading.Lock())
        self.patches = [patch("atlas.evolution.neural_python", return_value=self.py),
                        patch("atlas.evolution.free_disk", return_value=100),
                        patch("atlas.evolution.power_on_ac", return_value=True)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.e.close()
        self.tmp.cleanup()

    def test_cpu_fallback_trains_and_activates(self):
        prepare_fake(self.e.root, "mini")
        targets = {t["id"]: t for t in self.e.memory_targets(include_remote=False)}
        self.assertFalse(targets["gpu"]["eligible"])
        self.assertTrue(targets["cpu"]["eligible"], targets["cpu"])
        launch = fake_launch()
        with patch("atlas.evolution.subprocess.Popen", side_effect=launch):
            r = self.e.start_memory("auto")
            wait_for(lambda: self.e.running is None)
        report = self.e._report(r["id"])
        self.assertEqual(report["state"], "accepted", report)
        self.assertEqual(report["source"], "memory")
        self.assertEqual(launch.specs[0]["device"], "cpu")
        self.assertEqual(launch.specs[0]["max_length"], 512)
        self.assertEqual(self.e.active_info()["id"], r["id"])
        with self.assertRaises(ValueError):   # mémoire inchangée : pas de cycle identique
            self.e.start_memory("auto")
        self.assertFalse((self.e._folder(r["id"]) / "training_spec.json").exists())

    def test_nothing_available_explains(self):
        with self.assertRaises(ValueError) as ctx:
            self.e.start_memory("auto")
        self.assertIn("Aucune machine", str(ctx.exception))

    def test_cluster_request_written(self):
        with patch("atlas.managed.read_status", return_value={"ready": True, "training": False}):
            r = self.e.start_memory("cluster")
        self.assertIsNone(r["id"])
        req = json.loads((self.e.data / CLUSTER_REQUEST).read_text())
        self.assertIn("selection", req)

    def test_remote_node_training(self):
        prepare_fake(self.e.root, "mini")
        node = {"key": "k" * 32, "name": "PC-Linux"}
        self.e.cluster = MagicMock()
        self.e.cluster.training_nodes.return_value = [{"key": "a" * 32, "name": "PC-Linux", "online": True, "state": "idle",
                                                       "prepared": {"mini": "a" * 40}, "devices": {"mini": {"device": "gpu", "label": "RX 6800 XT"}}}]
        self.e.cluster.get.return_value = node
        calls = []
        adapter = {"adapter_model.safetensors": base64.b64encode(b"lora").decode(),
                   "adapter_config.json": base64.b64encode(json.dumps({"peft_type": "LORA"}).encode()).decode()}
        state = {}

        def call(n, path, payload=None, timeout=None):
            calls.append(path)
            if path == "/train":
                state["job"] = payload["job"]
                state["payload"] = payload
                return {"ok": True}
            if path == "/train/status":
                return {"job": state["job"], "state": "done", "progress": "Étape 10/10"}
            if path == "/train/result":
                p = state["payload"]
                return {"job": p["job"], "adapter": adapter,
                        "report": {"base": p["base"], "base_revision": p["base_revision"], "parent": None, "digest": p["digest"],
                                   "baseline": {"loss": 1.0, "regression": [True] * 8, "validation_count": 5}, "candidate": {"loss": 0.8, "regression": [True] * 8, "validation_count": 5},
                                   "decision": {"accepted": True, "forged": True}}}
            return {"ok": True}
        with patch("atlas.cluster.call", side_effect=call), patch.object(self.e.cancel_event, "wait", return_value=False):
            r = self.e.start_memory("remote:" + "a" * 32)
            wait_for(lambda: self.e.running is None)
        report = self.e._report(r["id"])
        self.assertEqual(report["state"], "accepted", report)
        self.assertNotIn("forged", report["evaluation"]["decision"])   # décision recalculée localement
        self.assertEqual((self.e._folder(r["id"]) / "adapter" / "adapter_model.safetensors").read_bytes(), b"lora")
        self.assertEqual(calls[0], "/train")
        self.assertIn("/train/cleanup", calls)
        self.assertNotIn("key", state["payload"]["train"][0])   # seulement question/réponse


class TrainingNodeTests(unittest.TestCase):
    def rows(self, n, prefix):
        return [{"question": f"{prefix} question {i}", "answer": f"Réponse {i}"} for i in range(n)]

    def job(self, **kw):
        data = {"job": "b" * 32, "base": "mini", "base_revision": "a" * 40, "steps": 10, "digest": "c" * 64,
                "train": self.rows(MIN_TRAIN, "T"), "valid": self.rows(MIN_VALID, "V")}
        data.update(kw)
        return data

    def test_validation(self):
        self.assertEqual(validate_job(self.job())["base"], "mini")
        for bad in ({"job": "../x"}, {"base": "inconnu"}, {"steps": 5000}, {"train": self.rows(3, "T")},
                    {"train": [{"question": "", "answer": ""}] * MIN_TRAIN}):
            with self.assertRaises(ValueError):
                validate_job(self.job(**bad))

    def test_node_lifecycle(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            prepare_fake(root, "mini")
            py = root / "python"
            py.write_text("")
            node = TrainingNode(root, python=lambda: py, project=root, env=lambda: {},
                                hardware=lambda: {"ram": 32, "ram_free": 24, "cores": 8, "gpu": [], "gpu_other": []})
            with patch("atlas.train_node.free_disk", return_value=100):
                self.assertIn("mini", node.status()["prepared"])
                with self.assertRaises(ValueError):
                    node.start(self.job(base_revision="z" * 40))   # checkpoint différent
                launch = fake_launch()
                with patch("atlas.train_node.subprocess.Popen", side_effect=launch):
                    node.start(self.job())
                    wait_for(lambda: node.state["state"] == "done")
            self.assertEqual(launch.specs[0]["device"], "cpu")
            self.assertFalse((root / "remote_jobs" / ("b" * 32) / "training_spec.json").exists())
            res = node.result({"job": "b" * 32})
            self.assertEqual(base64.b64decode(res["adapter"]["adapter_model.safetensors"]), b"simulated")
            node.cleanup({"job": "b" * 32})
            self.assertFalse((root / "remote_jobs" / ("b" * 32)).exists())
            self.assertEqual(node.state["state"], "idle")


class ManagedRequestTests(unittest.TestCase):
    def test_memory_request_is_consumed(self):
        from atlas.managed import Managed
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            m = Memory(root / "atlas.sqlite3")
            fill(m)
            (root / CLUSTER_REQUEST).write_text(json.dumps({"selection": {}, "steps": 12}))
            fake = MagicMock()
            fake.root = root
            snap, steps = Managed.memory_request(fake)
            self.assertTrue(snap["ready"])
            self.assertEqual(steps, 12)
            self.assertFalse((root / CLUSTER_REQUEST).exists())
            self.assertIsNone(Managed.memory_request(fake))


class WorkerTrainingGateTests(unittest.TestCase):
    def test_paths_allowed_by_client(self):
        from atlas.cluster import PATHS, call
        self.assertIn("/train/result", PATHS)
        with self.assertRaises(ValueError):
            call({"host": "127.0.0.1", "port": 1}, "/autre")

    def test_bases_known(self):
        self.assertIn("mini", BRAINS)


if __name__ == "__main__":
    unittest.main()
