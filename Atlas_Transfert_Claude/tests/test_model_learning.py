import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas import model_learning, setup_auto
from atlas.model_catalog import local_rows, select
from tests.test_morceaux import tiny


class ModelLearningTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.path = self.root / ("sha256-" + "a" * 64)
        self.hw = {"ram": 32, "ram_free": 24, "gpu": [], "gpu_other": []}
        self.modelfile = "FROM " + str(self.path)
        p = patch.object(model_learning, "free_disk", return_value=100)
        self.disk = p.start()
        self.addCleanup(p.stop)

    def check(self, **kw):
        args = dict(name="une-ia:sans-nom-qwen", modelfile=self.modelfile, capabilities=["completion"], second=False,
                    hw=self.hw, root=self.root, runtime=True)
        return model_learning.installed(**{**args, **kw})

    def test_vrai_fichier_dense_moe(self):
        for moe in (False, True):
            with self.subTest(moe=moe):
                tiny(self.path, moe=moe)
                r = self.check()
                self.assertEqual(r["state"], "compatible", r)
                self.assertTrue(r["modifiable"])
                self.assertIn("examen", r["detail"])

    def test_nom_ne_prouve_rien(self):
        tiny(self.path, arch="llama")
        r = self.check(name="atlas-dense:8b")
        self.assertEqual(r["state"], "unsupported", r)
        self.assertFalse(r["modifiable"])

    def test_conditions_et_inconnu(self):
        tiny(self.path)
        for kwargs in ({"runtime": False}, {"hw": {**self.hw, "ram_free": .1}}, {"hw": {}}):
            r = self.check(**kwargs)
            self.assertEqual(r["state"], "conditional", r)
        self.disk.return_value = .1
        self.assertIn("disque", self.check()["detail"])
        self.path.unlink()
        self.assertEqual(self.check()["state"], "unknown")
        self.assertIsNone(self.check()["modifiable"])

    def test_types_et_catalogue(self):
        self.assertEqual(self.check(capabilities=["vision"])["state"], "unsupported")
        self.assertEqual(self.check(second=True)["state"], "unsupported")
        self.assertEqual(self.check(name="atlas-dense:rev-abc")["state"], "unknown")
        for hw in (self.hw, {**self.hw, "ram_free": 3, "gpu": [], "gpu_other": [{"vram": 8, "free": 8}]}):
            rows = local_rows(hw, set(), 500)
            self.assertFalse(select(rows, "general")["vision"])
            self.assertTrue(all(r["learning"]["modifiable"] is None for r in rows))
        self.assertIsNone(select(local_rows({"ram_free": 1}, set(), 500), "general"))


class InstallerModelTests(unittest.TestCase):
    def test_installation_verifiee_sans_alias(self):
        names, actions = set(), []
        def request(path, data=None, **kw):
            actions.append((path, data))
            if path == "/api/pull":
                names.add(data["model"])
                return io.BytesIO(b'{"status":"success"}\n')
            if path == "/api/tags":
                return io.BytesIO(json.dumps({"models": [{"name": n} for n in names]}).encode())
            if path == "/api/show":
                return io.BytesIO(b'{"capabilities":["completion"]}')
            return io.BytesIO(b'{}')
        with patch("atlas.ollama.executable", return_value="ollama"), patch("atlas.ollama.request", side_effect=request), \
             patch("atlas.resources.hardware", return_value={"ram_free": 8}), patch("atlas.model_catalog.disk_free", return_value=500), \
             patch.object(setup_auto, "suggested_vision", return_value=(None, "")), patch.object(setup_auto, "record_installed"), \
             patch.object(setup_auto, "confirm", return_value=True):
            self.assertTrue(setup_auto.install_model(log=lambda _: None))
            self.assertEqual(len(names), 1)
            self.assertFalse(any(n.startswith("atlas-") for n in names))
            self.assertFalse(any(p == "/api/create" for p, _ in actions))
            actions.clear()
            self.assertTrue(setup_auto.install_model(log=lambda _: None))
            self.assertFalse(any(p == "/api/pull" for p, _ in actions))

    def test_pas_de_succes_si_absent(self):
        def request(path, data=None, **kw):
            return io.BytesIO(b'{"models":[]}' if path == "/api/tags" else b'{"status":"success"}\n')
        with patch("atlas.ollama.executable", return_value="ollama"), patch("atlas.ollama.request", side_effect=request), \
             patch("atlas.resources.hardware", return_value={"ram_free": 8}), patch("atlas.model_catalog.disk_free", return_value=500), \
             patch.object(setup_auto, "suggested_vision", return_value=(None, "")), patch.object(setup_auto, "record_installed") as record:
            self.assertFalse(setup_auto.install_model(ask=False, log=lambda _: None))
            record.assert_not_called()
