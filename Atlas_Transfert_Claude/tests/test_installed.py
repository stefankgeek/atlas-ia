"""v0.22.0 : page « Mes IA installées ». Un faux moteur local répond à la place d'Ollama, rien n'est téléchargé ni effacé."""
import io
import json
import unittest
from unittest.mock import patch

from atlas import installed
from atlas.ollama import OllamaError
from atlas.uncensored import FAMILY
from tests.test_online import ServerBase

FREE = FAMILY + "4b-v2-q4_K_M"


class FakeEngine:
    """Reproduit les réponses utiles d'Ollama : /api/show, /api/ps, /api/generate (déchargement) et /api/delete."""

    def __init__(self):
        self.models = {"qwen3:8b": ("a", 5.2), "atlas-dense:8b": ("a", 5.2), "qwen2.5-coder:7b": ("b", 4.7),
                       "nomic-embed-text:latest": ("c", 0.3), FREE: ("d", 2.5)}
        self.loaded = ["atlas-dense:8b"]
        self.calls, self.refuse, self.old = [], "", False

    def items(self):
        return [{"name": n, "size": gb * 1e9, "digest": n} for n, (_, gb) in self.models.items()]

    def request(self, path, data=None, timeout=10, method=None):
        name = (data or {}).get("model", "")
        if path == "/api/show":
            blob = self.models[name][0] * 64
            text = "# FROM autre\n\nFROM C:\\Users\\moi e\\.ollama\\models\\blobs\\sha256-" + blob + "\r\nTEMPLATE x"
            out = {"modelfile": "" if self.old else text, "capabilities": ["embedding"] if "embed" in name else ["completion"]}
        elif path == "/api/ps":
            out = {"models": [{"name": n, "size": 10, "size_vram": 10} for n in self.loaded]}
        else:
            self.calls.append((path, method, name))
            if path == "/api/generate":
                assert data["keep_alive"] == 0
                self.loaded.remove(name)
            elif name == self.refuse:
                raise OllamaError("fichier occupé")
            else:
                del self.models[name]
            out = {}
        return io.BytesIO(json.dumps(out).encode())


class InstalledTests(ServerBase):
    def setUp(self):
        super().setUp()
        self.fake = FakeEngine()
        e = self.state.engine
        for p in (patch.object(installed, "request", self.fake.request), patch.object(e, "installed_ollama", self.fake.items),
                  patch.object(e, "ready", lambda: True), patch.object(e, "close", lambda: None), patch.object(installed, "disk_free", return_value=100),
                  patch.object(e, "refresh_hardware", lambda force=False: {"ram": 32, "ram_free": 24, "gpu": [], "gpu_other": []})):
            p.start()
            self.addCleanup(p.stop)

    def rows(self):
        return {r["name"]: r for r in self.state.installed.status()["models"]}

    def remove(self, name, status=200, **kw):
        return self.post("/api/models/delete", {"name": name, "confirm": True, **kw}, status)

    def test_liste(self):
        s = self.state.installed.status()
        rows = self.rows()
        self.assertEqual(s["total_gb"], 12.7)                        # 5,2 Go partagés comptés une seule fois
        self.assertEqual((rows["qwen3:8b"]["shares"], rows["qwen2.5-coder:7b"]["shares"]), (["atlas-dense:8b"], []))
        self.assertEqual((rows["atlas-dense:8b"]["loaded"], rows["qwen3:8b"]["loaded"]), ("100 % GPU", ""))
        self.assertTrue(rows[FREE]["uncensored"])
        self.assertFalse(rows["nomic-embed-text:latest"]["chat"])
        self.assertTrue(s["available"])
        self.assertFalse({r["id"] for r in s["available"]} & set(rows))

    def test_partage_sans_fiche_detaillee(self):
        self.fake.old = True
        self.assertEqual(self.rows()["qwen3:8b"]["shares"], ["atlas-dense:8b"])

    def test_reglages_concernes(self):
        p = self.state.projects.create({"name": "Mon jeu"})
        self.state.projects.update(p["id"], {"settings": {"model": "qwen3:8b"}})
        self.state.skill_select.config["embed_model"] = "nomic-embed-text"
        rows = self.rows()
        self.assertEqual(rows["qwen3:8b"]["uses"], ["projet « Mon jeu »"])
        self.assertEqual(len(rows["nomic-embed-text:latest"]["uses"]), 1)

    def test_supprimer(self):
        r = self.remove("qwen2.5-coder:7b")
        self.assertEqual(r, {"deleted": ["qwen2.5-coder:7b"], "freed_gb": 4.7})
        self.assertEqual(self.fake.calls, [("/api/delete", "DELETE", "qwen2.5-coder:7b")])
        self.assertFalse(self.state.chat_lock.locked())

    def test_fichier_partage(self):
        self.assertEqual(self.remove("atlas-dense:8b")["freed_gb"], 0)      # qwen3:8b garde le fichier
        self.assertEqual([c[0] for c in self.fake.calls], ["/api/generate", "/api/delete"])      # déchargée avant
        self.assertEqual(self.remove("qwen3:8b")["freed_gb"], 5.2)

    def test_supprimer_les_deux(self):
        r = self.remove("qwen3:8b", also=["atlas-dense:8b"])
        self.assertEqual((len(r["deleted"]), r["freed_gb"]), (2, 5.2))
        self.assertNotIn("qwen3:8b", self.fake.models)

    def test_refus(self):
        self.remove("qwen3:8b", 400, confirm=False)
        self.remove("absent:1b", 400)
        self.remove("en-ligne:auto", 400)
        self.remove("qwen3:8b", 400, also=["qwen2.5-coder:7b"])             # jamais une autre IA en douce
        self.state.engine.download["active"] = True
        self.assertIn("téléchargement", self.remove("qwen3:8b", 400)["error"])
        self.state.engine.download["active"] = False
        with self.state.chat_lock:
            self.assertIn("travaille", self.remove("qwen3:8b", 400)["error"])
        with patch.object(self.state.evolution, "running", "cycle"):
            self.assertIn("Entraînement", self.remove("qwen3:8b", 400)["error"])
        self.assertEqual(self.fake.calls, [])
        self.assertEqual(len(self.fake.models), 5)

    def test_echec_du_moteur(self):
        self.fake.refuse = "atlas-dense:8b"
        r = self.remove("qwen3:8b", 400, also=["atlas-dense:8b"])
        self.assertIn("qwen3:8b : supprimé", r["error"])                    # ce qui est déjà parti est dit
        self.assertIn("fichier occupé", r["error"])
        self.assertFalse(self.state.chat_lock.locked() or self.state.engine.lock.locked())


if __name__ == "__main__":
    unittest.main()
