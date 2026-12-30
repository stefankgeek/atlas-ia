"""Contrat HTTP Strata simulé sur une vraie connexion loopback ; aucun poids réels."""
import json
import os
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from atlas import local_backend
from atlas.brain import AtlasBrain
from atlas.ollama import OllamaError

MODEL = "atlas-ext:strata"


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
        brain = AtlasBrain(self.root)
        self.assertEqual(brain.chat(MODEL, [{"role": "user", "content": "Bonjour"}], num_predict=500), "Réponse Strata")
        self.assertEqual(brain.last_metrics["tokens"], 4)
        sent = self.calls[-1][2]
        self.assertEqual((sent["max_tokens"], sent["reasoning_effort"], sent["model"]), (100, "medium", "strata"))
        brain.chat(MODEL, [{"role": "user", "content": "x"}], num_predict=10, json_mode=True)
        self.assertEqual(self.calls[-1][2]["reasoning_effort"], "none")
        self.assertEqual(self.calls[-1][2]["messages"][0]["role"], "system")

    def test_cle_ne_persiste_pas_et_generique_intact(self):
        with patch.dict(os.environ, {"ATLAS_STRATA_API_KEY": "test-key-not-real"}):
            self.set_config(profile="strata")
            self.assertTrue(local_backend.status(self.root)["ok"])
            self.assertEqual(self.calls[-1][1], "Bearer test-key-not-real")
            self.assertNotIn("test-key-not-real", (self.root / "local_backend.json").read_text())
            self.set_config(profile="generic")
            AtlasBrain(self.root).chat(MODEL, [{"role": "user", "content": "x"}])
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
        with self.assertRaises(OllamaError):
            AtlasBrain(self.root).chat(MODEL, [])

    def test_validation_et_absence_modele(self):
        self.set_config(profile="strata")
        for bad in ({"profile": "remote"}, {"effort": "unlimited"}, {"vision": "peut-être"}, {"port": 80}, {"port": 11435}, {"ctx": 10}, {"predict": 0}):
            with self.assertRaises(ValueError):
                local_backend.configure(self.root, bad)
        with self.assertRaises(OllamaError):
            AtlasBrain(self.root).chat("atlas-ext:inexistant", [])
        self.assertNotIn("/v1/chat/completions", [x[0] for x in self.calls])
        with patch("atlas.local_backend.request", side_effect=OSError("indisponible")):
            self.assertFalse(local_backend.status(self.root)["ok"])
            self.assertEqual(local_backend.models(self.root), [])

    def test_moteur_atlas_sur_le_profil_strata(self):
        self.set_config(profile="strata")
        brain = AtlasBrain(self.root)
        self.assertEqual(brain.resolve("atlas-ext:strata")[0], "atlas-ext:strata")
        self.assertEqual(brain.chat("atlas-ext:strata", [{"role": "user", "content": "Test"}]), "Réponse Strata")


def piece(finish=None, **delta):
    return {"choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}


class Flux(unittest.TestCase):
    """Réponse progressive, images et outils : un faux moteur qui parle comme Strata et llama.cpp."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.row, self.asked, self.answers, self.gate = {"id": "strata"}, [], [], threading.Event()
        self.gate.set()
        case = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                raw = json.dumps({"data": [case.row], "models": [{"name": "autre", "capabilities": ["multimodal"]}]}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_POST(self):
                case.asked.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                answer = case.answers.pop(0)
                if isinstance(answer, tuple):
                    raw = json.dumps({"error": {"message": answer[1]}}).encode()
                    self.send_response(answer[0])
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                    return
                self.send_response(200)
                self.end_headers()
                try:
                    for i, row in enumerate(answer):
                        if i == 1:
                            case.gate.wait(10)
                        self.wfile.write(row if isinstance(row, bytes) else b"data: " + json.dumps(row).encode() + b"\n\n")
                        self.wfile.flush()
                except OSError:
                    pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.addCleanup(self.gate.set)
        self.configure()
        self.brain = AtlasBrain(self.tmp.name)

    def configure(self, **more):
        local_backend.configure(self.tmp.name, {"port": self.server.server_port, "profile": "strata", "ctx": 8192, **more})

    def ask(self, text="Bonjour", **more):
        return self.brain.chat(MODEL, [{"role": "user", "content": text}], **more)

    def start(self, answer):
        """Question posée à côté : attend le premier mot, que le moteur soit libre ou non d'envoyer la suite."""
        self.gate.clear()
        self.answers, out = [answer], []
        run = threading.Thread(target=lambda: out.append(self.ask()), daemon=True)
        run.start()
        end = time.monotonic() + 8
        while self.brain.partial != "Bon" and time.monotonic() < end:
            time.sleep(0.01)
        self.assertEqual(self.brain.partial, "Bon")
        return run, out

    def test_affichage_progressif_et_mesures(self):
        run, out = self.start([piece(content="Bon"), b": ping\n\n", piece(content="jour"), piece("stop"),
                               {"choices": [], "usage": {"prompt_tokens": 7, "completion_tokens": 2}, "timings": {"predicted_ms": 100}}, b"data: [DONE]\n\n"])
        self.assertEqual(out, [])
        self.gate.set()
        run.join(8)
        self.assertEqual(out, ["Bonjour"])
        self.assertEqual((self.brain.last_metrics["tokens"], self.brain.last_metrics["prompt_tokens"], self.brain.last_metrics["tokens_per_sec"]), (2, 7, 20.0))

    def test_arreter_garde_le_debut(self):
        run, out = self.start([piece(content="Bon"), b": ping\n\n", piece(content="jour"), piece("stop")])
        self.brain.cancel_event.set()
        self.gate.set()
        run.join(8)
        self.assertTrue(out[0].startswith("Bon"))
        self.assertIn(self.brain.STOPPED, out[0])

    def test_suite_et_reflexion(self):
        self.answers = [[piece(reasoning_content="Je compte."), piece(content="Un, deux,"), piece("length")], [piece(content=" trois."), piece("stop")]]
        self.configure(effort="none")
        self.assertEqual(self.ask(think=True), "Un, deux, trois.")
        self.assertEqual(self.brain.last_thinking, "Je compte.")
        self.assertEqual([a["reasoning_effort"] for a in self.asked], ["low", "none"])

    def test_images(self):
        picture = "iVBORw0KGgoAAAANSUhEUg=="
        self.assertNotIn("vision", self.brain.capabilities(MODEL))
        self.row["architecture"] = {"input_modalities": ["text", "image"]}
        self.assertIn("vision", self.brain.capabilities(MODEL))
        self.assertIn("1 qui voit", local_backend.status(self.tmp.name)["message"])
        self.answers = [[piece(content="Un chat"), piece("stop")]]
        self.brain.chat(MODEL, [{"role": "user", "content": "Que vois-tu ?", "images": [picture]}])
        parts = self.asked[0]["messages"][0]["content"]
        self.assertEqual([p["type"] for p in parts], ["text", "image_url"])
        self.assertEqual(parts[1]["image_url"]["url"], "data:image/png;base64," + picture)
        self.configure(vision="no")
        self.assertNotIn("vision", self.brain.capabilities(MODEL))
        self.row = {"id": "strata"}
        self.configure(vision="yes")
        self.assertIn("vision", self.brain.capabilities(MODEL))

    def test_llama_cpp_annonce_les_images(self):
        self.assertNotIn("vision", self.brain.capabilities(MODEL))
        self.row = {"id": "autre"}
        self.assertIn("vision", self.brain.capabilities("atlas-ext:autre"))

    def test_outils(self):
        tools = [{"type": "function", "function": {"name": "meteo", "parameters": {"type": "object"}}}]
        call = lambda **f: piece(tool_calls=[{"index": 0, "id": "a", "function": f}])
        self.answers = [[call(name="meteo", arguments=""), call(arguments='{"ville":'), call(arguments='"Lyon"}'), piece("tool_calls")]]
        self.assertEqual(self.ask(tools=tools), "")
        self.assertEqual(self.brain.last_tool_calls, [{"function": {"name": "meteo", "arguments": {"ville": "Lyon"}}}])
        self.assertEqual(self.asked[0]["tools"], tools)
        self.answers = [[piece(content="Il pleut."), piece("stop")]]
        self.brain.chat(MODEL, [{"role": "user", "content": "Météo ?"}, {"role": "assistant", "content": "", "tool_calls": self.brain.last_tool_calls},
                                {"role": "tool", "content": "pluie"}])
        sent = self.asked[1]["messages"]
        self.assertEqual(sent[1]["tool_calls"][0]["id"], sent[2]["tool_call_id"])

    def test_outils_refuses_puis_reponse_sans_eux(self):
        self.answers = [(400, '"auto" tool choice requires --enable-auto-tool-choice'), [piece(content="Sans outil"), piece("stop")]]
        self.assertEqual(self.ask(tools=[{"type": "function", "function": {"name": "x"}}]), "Sans outil")
        self.assertNotIn("tools", self.asked[1])
        self.assertTrue(self.brain.tools_note)

    def test_moteur_ancien_sans_stream_options(self):
        self.answers = [(400, "unknown field stream_options"), [piece(content="OK"), piece("stop")]]
        self.assertEqual(self.ask(), "OK")
        self.assertNotIn("stream_options", self.asked[1])

    def test_pannes_dites_clairement(self):
        for answer, words in (([piece(content="Bon")], "avant la fin"), ([b"data: {casse\n\n"], "illisible"), ((500, "carte pleine"), "carte pleine"),
                              ([{"error": {"message": "mémoire"}}], "mémoire")):
            with self.subTest(words=words), self.assertRaises(OllamaError) as caught:
                self.answers = [answer]
                self.ask()
            self.assertIn(words, str(caught.exception))
        self.assertFalse(self.brain.generation_lock.locked())

    def test_une_seule_grande_ia_a_la_fois(self):
        self.answers = [[piece(content="OK"), piece("stop")]]
        with patch.object(self.brain, "release_ollama") as release, patch.object(self.brain.neural, "stop") as stop:
            self.ask()
        release.assert_called_once()
        stop.assert_called_once()

    def test_les_reglages_d_ollama_ne_touchent_pas_l_autre_moteur(self):
        """Mémoire pleine chez l'autre moteur : son message est rendu tel quel, et « Tout arrêter » ne ferme pas Ollama."""
        ask = {"model": MODEL, "messages": [], "options": {"num_ctx": 32768}}
        with patch.object(self.brain, "_stream", side_effect=OllamaError("out of memory")) as sent, patch.object(self.brain, "release_ollama") as freed, \
                patch.object(self.brain, "card_space", return_value={"free": 0.1, "holders": [], "ram": []}):
            with self.assertRaisesRegex(OllamaError, "^out of memory$"):
                self.brain._generate(ask)
        self.assertEqual(sent.call_count, 1)
        self.assertEqual(sent.call_args[0][0], ask)
        freed.assert_not_called()
        self.brain.loading = True
        with patch.object(self.brain, "restart") as restarted:
            self.assertFalse(self.brain.abort_load())
        restarted.assert_not_called()
        # Une IA d'Ollama sans place, après les essais d'Atlas : le message nomme encore l'autre moteur.
        with patch("atlas.ollama.Engine.chat", side_effect=OllamaError("La mémoire est pleine : x n'a pas été chargée.")), patch.object(self.brain, "installed_ollama", return_value=[]), \
                patch("atlas.brain.local_backend.models", return_value=[{"name": MODEL}]), self.assertRaisesRegex(OllamaError, "autre moteur local"):
            self.brain.chat("gemma3:4b", [])

    def test_memoire_prise_par_l_autre_moteur(self):
        full = OllamaError("HTTP 500 llama-server reported out-of-memory during startup")
        with patch("atlas.brain.Engine.chat", side_effect=full):
            with self.assertRaisesRegex(OllamaError, "ton autre moteur local"):
                self.brain.chat("qwen3:8b", [])
            local_backend.configure(self.tmp.name, {"port": 0})
            with self.assertRaises(OllamaError) as caught:
                self.brain.chat("qwen3:8b", [])
        self.assertIs(caught.exception, full)

    def test_une_autre_ia_qui_voit_passe_avant(self):
        with patch("atlas.brain.Engine.vision_models", return_value=[MODEL, "gemma"]):
            self.assertEqual(self.brain.vision_models(), ["gemma", MODEL])


if __name__ == "__main__":
    unittest.main()
