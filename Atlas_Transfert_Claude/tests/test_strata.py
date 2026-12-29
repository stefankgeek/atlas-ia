"""Contrat HTTP Strata simulé sur une vraie connexion loopback ; aucun poids réels."""
import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

from atlas import local_backend


class StrataContract(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.calls = []
        calls = self.calls

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def output(self, data, status=200):
                raw = json.dumps(data).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                calls.append((self.path, self.headers.get("Authorization"), None))
                if self.path != "/v1/models":
                    self.output({}, 404)
                else:
                    self.output({"data": [{"id": "strata"}, {"id": "../invalide?"}, None]})

            def do_POST(self):
                data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                calls.append((self.path, self.headers.get("Authorization"), data))
                self.output({"choices": [{"message": {"content": "Réponse Strata"}, "finish_reason": "stop"}],
                             "usage": {"completion_tokens": 4}})

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.close_server)

    def close_server(self):
        self.server.shutdown()
        self.thread.join(3)
        self.server.server_close()

    def set_config(self, **kw):
        return local_backend.configure(self.root, {"port": self.server.server_port, **kw})

    def test_strata_opt_in_et_test_sans_generation(self):
        self.assertFalse(local_backend.status(self.root)["ok"])
        self.assertEqual(self.calls, [])
        self.set_config(profile="strata", effort="medium", ctx=8192, predict=100)
        status = local_backend.status(self.root)
        self.assertTrue(status["ok"])
        self.assertEqual(status["models"], ["atlas-ext:strata"])
        self.assertEqual([x[0] for x in self.calls], ["/v1/models"])
        self.assertTrue(local_backend.models(self.root)[0]["atlas_strata"])
        answer, metrics = local_backend.chat(self.root, "atlas-ext:strata", [{"role": "user", "content": "Bonjour"}], 500, False)
        self.assertEqual(answer, "Réponse Strata")
        self.assertEqual(metrics["tokens"], 4)
        self.assertEqual(self.calls[-1][2]["max_tokens"], 100)
        self.assertEqual(self.calls[-1][2]["reasoning_effort"], "medium")
        self.assertEqual(self.calls[-1][2]["model"], "strata")
        local_backend.chat(self.root, "atlas-ext:strata", [], 10, True)
        self.assertEqual(self.calls[-1][2]["reasoning_effort"], "none")
        self.assertEqual(self.calls[-1][2]["messages"][0]["role"], "system")

    def test_cle_ne_persiste_pas_et_generique_intact(self):
        with patch.dict(os.environ, {"ATLAS_STRATA_API_KEY": "test-key-not-real"}):
            self.set_config(profile="strata")
            self.assertTrue(local_backend.status(self.root)["ok"])
            self.assertEqual(self.calls[-1][1], "Bearer test-key-not-real")
            self.assertNotIn("test-key-not-real", (self.root / "local_backend.json").read_text())
            self.set_config(profile="generic")
            local_backend.chat(self.root, "atlas-ext:strata", [], 10, False)
            self.assertIsNone(self.calls[-1][1])
            self.assertNotIn("reasoning_effort", self.calls[-1][2])
            self.assertNotIn("atlas_strata", local_backend.models(self.root)[0])

    def test_ancienne_config_et_desactivation(self):
        (self.root / "local_backend.json").write_text(json.dumps({"port": self.server.server_port, "ctx": 16384, "predict": 512}))
        self.assertTrue(local_backend.status(self.root)["ok"])
        cfg = self.set_config(profile="strata", effort="high")
        self.assertEqual((cfg["ctx"], cfg["predict"]), (16384, 512))
        local_backend.configure(self.root, {"port": 0})
        self.assertFalse(local_backend.status(self.root)["ok"])
        self.assertEqual(local_backend.models(self.root), [])
        with self.assertRaises(ValueError):
            local_backend.chat(self.root, "atlas-ext:strata", [], 10, False)

    def test_validation_et_absence_modele(self):
        self.set_config(profile="strata")
        for bad in ({"profile": "remote"}, {"effort": "unlimited"}, {"port": 80}, {"port": 11435}, {"ctx": 10}, {"predict": 0}):
            with self.assertRaises(ValueError):
                local_backend.configure(self.root, bad)
        with self.assertRaises(ValueError):
            local_backend.chat(self.root, "atlas-ext:inexistant", [], 10, False)
        self.assertNotIn("/v1/chat/completions", [x[0] for x in self.calls])
        with patch("atlas.local_backend.request", side_effect=OSError("indisponible")):
            self.assertFalse(local_backend.status(self.root)["ok"])
            self.assertEqual(local_backend.models(self.root), [])

    def test_moteur_atlas_sur_le_profil_strata(self):
        from atlas.brain import AtlasBrain
        self.set_config(profile="strata")
        brain = AtlasBrain(self.root)
        self.assertEqual(brain.resolve("atlas-ext:strata")[0], "atlas-ext:strata")
        self.assertEqual(brain.chat("atlas-ext:strata", [{"role": "user", "content": "Test"}]), "Réponse Strata")


if __name__ == "__main__":
    unittest.main()
