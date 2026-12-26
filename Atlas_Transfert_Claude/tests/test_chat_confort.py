"""v0.9.0 : confort du chat (Arrêter, réponse en direct, Modifier / Régénérer, recherche, Markdown et formules)."""
import http.client
import io
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas.memory import Memory
from atlas.ollama import Engine
from atlas.server import AppServer, Handler, State


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def stream(chunks, reason="stop"):
    lines = [json.dumps({"message": {"content": c}, "done": False}) for c in chunks]
    lines.append(json.dumps({"message": {"content": ""}, "done": True, "done_reason": reason}))
    return FakeResp(("\n".join(lines) + "\n").encode())


def engine():
    e = Engine.__new__(Engine)
    e.generation_lock = threading.Lock()
    e.cancel_event = threading.Event()
    e.partial = ""
    e.tags = lambda: ["llama3:8b"]
    return e


class Arreter(unittest.TestCase):
    def test_flux_arrete_garde_le_debut(self):
        e = engine()

        class Cut(FakeResp):
            def __iter__(self):
                for i, line in enumerate(self.getvalue().splitlines(True)):
                    if i == 2:
                        e.cancel_event.set()   # clic sur « Arrêter » pendant le flux
                    yield line
        data = stream(["Bonjour ", "le ", "monde", " entier"]).getvalue()
        with patch("atlas.ollama.request", side_effect=lambda *a, **k: Cut(data)):
            out = e.chat("llama3:8b", [{"role": "user", "content": "x"}])
        self.assertTrue(out.startswith("Bonjour le"))
        self.assertNotIn("entier", out)
        self.assertIn(Engine.STOPPED, out)
        self.assertTrue(e.last_metrics["cancelled"])

    def test_deja_arrete_avant_generation(self):
        e = engine(); e.cancel_event.set()
        with patch("atlas.ollama.request") as req:
            self.assertEqual(e.chat("llama3:8b", [{"role": "user", "content": "x"}]), Engine.STOPPED)
            from atlas.ollama import OllamaError
            with self.assertRaises(OllamaError):   # plan de recherche JSON : erreur, pas de texte inventé
                e.chat("llama3:8b", [{"role": "user", "content": "x"}], json_mode=True)
        req.assert_not_called()

    def test_texte_partiel_suit_les_suites(self):
        e = engine(); seen = []

        def fake(path, payload, timeout):
            seen.append(e.partial)
            return [stream(["abc"], "length"), stream(["def"])][len(seen) - 1]
        with patch("atlas.ollama.request", side_effect=fake):
            out = e.chat("llama3:8b", [{"role": "user", "content": "x"}])
        self.assertEqual(out, "abcdef")
        self.assertEqual(e.partial, "abcdef")
        self.assertEqual(seen, ["", "abc"])

    def test_json_ne_touche_pas_au_partiel(self):
        e = engine(); e.partial = "réponse visible"
        with patch("atlas.ollama.request", side_effect=lambda *a, **k: stream(['{"search":false}'])):
            e.chat("llama3:8b", [{"role": "user", "content": "x"}], json_mode=True)
        self.assertEqual(e.partial, "réponse visible")


class Historique(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.m = Memory(Path(self.tmp.name) / "a.db")
        self.c = self.m.new_chat()
        self.m.add_exchange(self.c, "Première question sur les chats", "Réponse un", {})
        self.m.add_exchange(self.c, "Deuxième question 100% précise", "Réponse deux_trois", {})

    def tearDown(self):
        self.tmp.cleanup()

    def test_tronquer_depuis_une_question(self):
        msgs = self.m.messages(self.c)
        self.assertEqual(self.m.truncate(self.c, msgs[2]["id"]), 2)
        self.assertEqual([x["content"] for x in self.m.messages(self.c)], ["Première question sur les chats", "Réponse un"])

    def test_tronquer_refuse_reponse_ou_autre_chat(self):
        msgs = self.m.messages(self.c)
        with self.assertRaises(ValueError):
            self.m.truncate(self.c, msgs[1]["id"])
        other = self.m.new_chat()
        with self.assertRaises(ValueError):
            self.m.truncate(other, msgs[0]["id"])
        self.assertEqual(len(self.m.messages(self.c)), 4)

    def test_recherche(self):
        r = self.m.search_messages("deux_trois")
        self.assertEqual(len(r), 1)
        self.assertEqual((r[0]["chat"], r[0]["role"]), (self.c, "assistant"))
        self.assertIn("deux_trois", r[0]["snippet"])
        self.assertEqual(self.m.search_messages("100%")[0]["role"], "user")   # % n'est pas un joker
        self.assertEqual(self.m.search_messages("inexistant"), [])
        self.assertEqual(self.m.search_messages("a"), [])   # au moins 2 caractères
        self.assertTrue(self.m.search_messages("PREMIÈRE") or self.m.search_messages("première"))


class HTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        with patch("atlas.ollama.hardware", return_value={"ram": 16, "gpu": [], "recommended": "qwen2.5:7b"}):
            cls.state = State(Path(cls.tmp.name))
        cls.srv = AppServer(("127.0.0.1", 0), Handler); cls.srv.state = cls.state
        cls.thread = threading.Thread(target=cls.srv.serve_forever, daemon=True); cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.srv.server_close(); cls.thread.join(); cls.state.close(); cls.tmp.cleanup()

    def call(self, path, body=None, token=True):
        conn = http.client.HTTPConnection("127.0.0.1", self.srv.server_port, timeout=5)
        h = {"X-Local-Token": self.state.token} if token else {}
        if body is not None:
            h.update({"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{self.srv.server_port}"})
        conn.request("GET" if body is None else "POST", path, body=json.dumps(body) if body is not None else None, headers=h)
        r = conn.getresponse(); out = (r.status, r.read(), r.getheader("Content-Type")); conn.close()
        return out

    def test_katex_servi_localement(self):
        st, body, kind = self.call("/vendor/katex/katex.min.js", token=False)
        self.assertEqual(st, 200); self.assertIn("javascript", kind)
        st, _, kind = self.call("/vendor/katex/fonts/KaTeX_Main-Regular.woff2", token=False)
        self.assertEqual((st, kind), (200, "font/woff2"))
        for name in ("esp32emu.min.js", "esp32emu.wasm", "esp32.rom"):                       # v0.52.0 : l'ESP32 imité
            self.assertEqual(self.call("/vendor/esp32emu/" + name, token=False)[0], 200, name)
        self.assertEqual(self.call("/vendor/katex/LICENSE.txt", token=False)[0], 404)   # extension non servie
        self.assertEqual(self.call("/vendor/../server.py", token=False)[0], 404)
        self.assertEqual(self.call("/vendor/%2e%2e/%2e%2e/server.py", token=False)[0], 404)
        page = self.call("/", token=False)[1]
        self.assertIn(b"/vendor/katex/katex.min.js", page)
        self.assertNotIn(b"cdn.", page)

    def test_api_historique(self):
        m = self.state.memory; c = m.new_chat()
        m.add_exchange(c, "Quelle est la capitale du Pérou ?", "Lima", {})
        st, body, _ = self.call("/api/chats/search?q=P%C3%A9rou")
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(body)[0]["chat"], c)
        first = m.messages(c)[0]["id"]
        st, body, _ = self.call("/api/chats/truncate", {"chat": c, "message": first})
        self.assertEqual((st, json.loads(body)["deleted"]), (200, 2))
        self.assertEqual(m.messages(c), [])

    def test_arret_et_partiel(self):
        st, body, _ = self.call("/api/chat/stop", {})
        self.assertEqual((st, json.loads(body)["stopping"]), (200, False))
        self.assertFalse(self.state.engine.cancel_event.is_set())   # rien à arrêter : rien n'est posé
        self.state.engine.partial = "secret d'une ancienne réponse"
        st, body, _ = self.call("/api/chat/partial")
        self.assertEqual(json.loads(body)["text"], "")   # pas de génération en cours
        with self.state.chat_lock:
            st, body, _ = self.call("/api/chat/stop", {})
            self.assertTrue(json.loads(body)["stopping"])
            self.assertTrue(self.state.engine.cancel_event.is_set())
            self.assertEqual(json.loads(self.call("/api/chat/partial")[1])["text"], "secret d'une ancienne réponse")
            st, body, _ = self.call("/api/chats/truncate", {"chat": 1, "message": 1})
            self.assertEqual(st, 400)   # pas de modification pendant une réponse
        self.state.engine.cancel_event.clear()
        self.assertEqual(self.call("/api/chat/partial", token=False)[0], 403)


if __name__ == "__main__":
    unittest.main()
