"""v0.32.0 : rangement des IA, copie rapide, protection du PC et machines disponibles."""
import hashlib
import json
import os
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas import cluster, protection, stockage
from tests.test_online import ServerBase


class MoveTests(ServerBase):
    def setUp(self):
        super().setUp()
        self.old = Path(self.root) / "ollama" / "models"
        (self.old / "blobs").mkdir(parents=True)
        fiche = self.old / "manifests-v2" / "registry.ollama.ai" / "library" / "qwen3"
        fiche.mkdir(parents=True)
        self.raw = os.urandom(3_000_000)
        self.blob = "sha256-" + hashlib.sha256(self.raw).hexdigest()
        (self.old / "blobs" / self.blob).write_bytes(self.raw)
        (self.old / "blobs" / (self.blob + "-partial")).write_bytes(b"inutile")
        (fiche / "8b").write_text(json.dumps({"layers": []}))
        p = patch.dict(os.environ, {"OLLAMA_MODELS": str(self.old)})
        p.start()
        self.addCleanup(p.stop)
        self.storage = self.state.storage
        self.names, self.starts, self.engine_patches = {"qwen3:8b"}, 0, []
        for name, value in {"ready": lambda: True, "installed_ollama": lambda: [{"name": n} for n in self.names], "restart": self._restart}.items():
            q = patch.object(self.state.engine, name, value)
            q.start()
            self.engine_patches.append(q)

    def tearDown(self):
        for q in self.engine_patches:
            q.stop()
        super().tearDown()

    def _restart(self):
        self.starts += 1

    def wait(self):
        end = time.monotonic() + 20
        while self.storage.job["active"] and time.monotonic() < end:
            time.sleep(0.05)
        return self.storage.job["text"]

    def target(self):
        return Path(self.root) / "autre" / stockage.SUB

    def move(self):
        self.post("/api/storage/move", {"folder": str(self.target().parent), "confirm": True})
        return self.wait()

    def test_deplacement_puis_ancienne_copie_effacee(self):
        self.post("/api/storage/move", {"folder": str(self.target().parent)}, 400)            # sans accord
        self.assertIn("maintenant dans", self.move())
        self.assertEqual((self.target() / "blobs" / self.blob).read_bytes(), self.raw)
        self.assertFalse((self.target() / "blobs" / (self.blob + "-partial")).exists())
        self.assertEqual((os.environ["OLLAMA_MODELS"], self.starts), (str(self.target()), 1))
        autre = self.old / "blobs" / ("sha256-" + "a" * 64)
        autre.write_bytes(b"IA d'un autre programme")
        self.post("/api/storage/erase-old", {}, 400)
        r = self.post("/api/storage/erase-old", {"confirm": True})
        self.assertEqual((r["kept"], autre.is_file(), (self.old / "blobs" / self.blob).exists()), (1, True, False))
        self.assertTrue((self.target() / "blobs" / self.blob).is_file())
        os.environ.pop("OLLAMA_MODELS")
        self.assertEqual(stockage.apply(self.state.path), str(self.target()))                  # retrouvé au prochain démarrage
        self.assertEqual(os.environ["OLLAMA_MODELS"], str(self.target()))

    def test_ia_perdue_ramene_l_ancien_dossier(self):
        with patch.object(self.storage, "_after", return_value=set()):
            self.assertIn("gardé l'ancien dossier", self.move())
        self.assertEqual(os.environ["OLLAMA_MODELS"], str(self.old))
        self.assertEqual(stockage.read(self.state.path, stockage.FILE), {})
        self.assertFalse(self.state.chat_lock.locked())

    def test_autre_disque_verifie_l_empreinte(self):
        with patch("os.link", side_effect=OSError("autre disque")):
            (self.old / "blobs" / self.blob).write_bytes(b"x" * len(self.raw))                 # poids abîmé
            self.assertIn("abîmé", self.move())
            self.assertEqual(os.environ["OLLAMA_MODELS"], str(self.old))
            self.assertFalse(list(self.target().rglob("*.part")))
            (self.old / "blobs" / self.blob).write_bytes(self.raw)
            self.assertIn("maintenant dans", self.move())
        self.assertEqual((self.target() / "blobs" / self.blob).read_bytes(), self.raw)

    def test_annulation(self):
        with patch("os.link", side_effect=OSError), patch.object(stockage, "CHUNK", 1000):
            self.storage.stop.set()
            real = self.storage.stop.clear
            with patch.object(self.storage.stop, "clear", lambda: None):
                self.assertIn("Rien n'a changé", self.move())
            real()
        self.assertEqual(os.environ["OLLAMA_MODELS"], str(self.old))

    def test_refus(self):
        self.post("/api/storage/move", {"folder": "relatif", "confirm": True}, 400)
        self.post("/api/storage/move", {"folder": str(self.old / "dedans"), "confirm": True}, 400)
        with patch.object(stockage, "disk_free", return_value=0.5), patch.object(stockage, "same_disk", return_value=False):
            self.assertIn("Place insuffisante", self.post("/api/storage/move", {"folder": str(self.target().parent), "confirm": True}, 400)["error"])
        self.state.engine.download["active"] = True
        self.post("/api/storage/move", {"folder": str(self.target().parent), "confirm": True}, 400)
        self.state.engine.download["active"] = False

    def test_disque_debranche_n_ouvre_pas_un_dossier_vide(self):
        stockage.write(self.state.path, stockage.FILE, {"models": str(Path(self.root) / "absent")})
        self.assertIn("Rebranche", stockage.missing(self.state.path))
        with patch("atlas.ollama.subprocess.Popen") as run, patch("atlas.ollama.port_busy", return_value=False):
            self.state.engine.start()
        run.assert_not_called()
        self.assertIn("Rebranche", self.state.engine.status_message)

    def test_vue(self):
        view = self.storage.view()
        self.assertEqual([p["id"] for p in view["places"]], ["models", "originals", "training", "vault", "work", "data"])
        self.assertTrue(view["places"][0]["there"])
        self.assertIsNone(view["old"])

    def test_copie_rapide_marche_disque_debranche(self):
        llama, nas = self.state.engine.llama, Path(self.root) / "nas"
        nas.mkdir()
        (nas / "ia.gguf").write_bytes(self.raw)
        name = "llama.cpp/sur-ce-pc/ia"
        llama._save(models={name: {"digest": "d", "mine": False, "folder": str(nas), "caps": [], "files": [{"path": str(nas / "ia.gguf"), "file": "ia.gguf", "size": len(self.raw)}]}})
        with patch.object(stockage, "kind", return_value="réseau"):
            self.assertEqual(self.storage.fast_view()[0]["copied"], False)
        self.post("/api/storage/fast", {"name": name, "on": True})
        self.wait()
        (nas / "ia.gguf").rename(nas / "parti.gguf")
        fast = Path(llama.models()[name]["files"][0]["path"])
        self.assertEqual(fast.read_bytes(), self.raw)
        self.post("/api/storage/fast", {"name": name, "on": False})
        self.assertFalse(fast.exists())
        self.assertEqual(llama.missing(), [name])
        self.assertTrue((nas / "parti.gguf").is_file())


class ProtectionTests(ServerBase):
    def setUp(self):
        super().setUp()
        self.p = self.state.protection
        self.p.stop.set()
        self.now = {"gpu_c": 70, "cpu_c": None, "ram_gb": 12.0}
        self.p.sensors = type("S", (), {"read": lambda _: dict(self.now)})()

    def test_coupe_apres_trois_lectures(self):
        with patch("atlas.arret.running", return_value={"Studio autonome": lambda: None}), patch("atlas.arret.stop_all", return_value={"stopped": ["Studio autonome"]}) as stop:
            self.assertFalse(self.p.check())
            self.now["gpu_c"] = 96
            self.assertEqual([self.p.check() for _ in range(3)], [False, False, True])
            stop.assert_called_once()
            self.assertIn("96 °C", self.p.alert["text"])
            self.now["gpu_c"] = 70
            self.assertFalse(self.p.check())
            self.post("/api/protection", {"enabled": False})
            self.now["gpu_c"] = 99
            self.assertEqual([self.p.check() for _ in range(4)], [False] * 4)

    def test_au_repos_ne_lit_rien(self):
        with patch.object(self.p.sensors, "read", side_effect=AssertionError, create=True):
            self.assertFalse(self.p.check())

    def test_limites(self):
        self.post("/api/protection", {"gpu_c": 20}, 400)
        self.post("/api/protection", {"ram_gb": "beaucoup"}, 400)
        self.assertEqual(self.post("/api/protection", {"gpu_c": 80})["config"]["gpu_c"], 80)
        c = protection.DEFAULT
        self.assertIn("mémoire vive", self.p.problem(c, {"ram_gb": 0.4}))
        self.assertEqual(self.p.problem(c, {"gpu_c": None, "cpu_c": None, "ram_gb": None}), "")


class ClusterTests(unittest.TestCase):
    def test_les_machines_disponibles_et_les_plus_fortes_d_abord(self):
        fast = {"online": True, "connected": True, "models": ["a"], "metrics": {"tokens_per_sec": 40}, "hardware": {"ram": 32}}
        slow = {**fast, "metrics": {}, "hardware": {"ram": 8}}
        self.assertGreater(cluster.capacity(fast), cluster.capacity(slow))
        for off in ({"online": False}, {**fast, "busy": True}, {**fast, "models": []}, {**fast, "connected": False}):
            self.assertEqual(cluster.capacity(off), 0)
        c = cluster.Cluster.__new__(cluster.Cluster)
        c.lock = threading.Lock()
        c.nodes = [{"key": k, "name": k, "url": k} for k in ("lente", "rapide", "occupee")]
        health = {"lente": slow, "rapide": fast, "occupee": {**fast, "busy": True}}
        asked = []

        def call(node, path, payload=None, timeout=None):
            if path == "/health":
                return health[node["key"]]
            asked.append((node["key"], payload["role"]))
            return {"answer": "ok", "model": "a"}
        with patch.object(cluster, "call", call):
            r = c.consult("question")
        self.assertEqual(dict(asked), {"rapide": "review", "lente": "design"})
        self.assertEqual([x["ok"] for x in r], [True, True, False])


if __name__ == "__main__":
    unittest.main()
