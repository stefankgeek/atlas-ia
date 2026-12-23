"""v0.9.3 : mode réflexion (think d'Ollama), réflexion séparée de la réponse."""
import io
import json
import threading
import unittest
from unittest.mock import patch

from atlas.ollama import Engine, OllamaError


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def stream(rows, reason="stop"):
    lines = [json.dumps({"message": m, "done": False}) for m in rows]
    lines.append(json.dumps({"message": {"content": ""}, "done": True, "done_reason": reason}))
    return FakeResp(("\n".join(lines) + "\n").encode())


def engine(tags=("qwen3:8b", "llama3:8b")):
    e = Engine.__new__(Engine)
    e.generation_lock = threading.Lock(); e.cancel_event = threading.Event(); e.partial = ""
    e.tags = lambda: list(tags)
    return e


class Reflexion(unittest.TestCase):
    def test_reflexion_separee(self):
        e = engine(); sent = []

        def fake(path, payload, timeout):
            sent.append(payload)
            return stream([{"thinking": "Je compte "}, {"thinking": "les lettres."}, {"content": "Il y a 3 r."}])
        with patch("atlas.ollama.request", side_effect=fake):
            out = e.chat("qwen3:8b", [{"role": "user", "content": "strawberry"}], think=True, num_ctx=8192, num_predict=2048)
        self.assertEqual(out, "Il y a 3 r.")
        self.assertEqual(e.last_thinking, "Je compte les lettres.")
        self.assertEqual(e.partial_thinking, "Je compte les lettres.")
        self.assertTrue(sent[0]["think"])
        self.assertEqual(sent[0]["options"]["num_predict"], 4096)   # place pour réfléchir

    def test_sans_reflexion_par_defaut(self):
        e = engine(); sent = []
        with patch("atlas.ollama.request", side_effect=lambda p, d, timeout: sent.append(d) or stream([{"content": "ok"}])):
            e.chat("qwen3:8b", [{"role": "user", "content": "x"}])
            e.chat("llama3:8b", [{"role": "user", "content": "x"}])
            e.chat("qwen3:8b", [{"role": "user", "content": "x"}], json_mode=True, think=True)
        self.assertFalse(sent[0]["think"])
        self.assertNotIn("think", sent[1])
        self.assertFalse(sent[2]["think"])   # jamais de réflexion pour le JSON interne
        self.assertEqual(e.last_thinking, "")

    def test_modele_incompatible(self):
        e = engine(); sent = []

        def fake(path, payload, timeout):
            sent.append(payload)
            if payload.get("think"):
                raise OllamaError('Ollama : erreur HTTP 400. {"error":"\\"llama3:8b\\" does not support thinking"}')
            return stream([{"content": "réponse directe"}])
        with patch("atlas.ollama.request", side_effect=fake):
            out = e.chat("llama3:8b", [{"role": "user", "content": "x"}], think=True)
        self.assertEqual(out, "réponse directe")
        self.assertNotIn("think", sent[1])
        self.assertIn("ne sait pas réfléchir", e.think_note)

    def test_suite_sans_nouvelle_reflexion(self):
        e = engine(); sent = []

        def fake(path, payload, timeout):
            sent.append(payload)
            return [stream([{"thinking": "plan"}, {"content": "début "}], "length"), stream([{"content": "fin"}])][len(sent) - 1]
        with patch("atlas.ollama.request", side_effect=fake):
            out = e.chat("qwen3:8b", [{"role": "user", "content": "x"}], think=True)
        self.assertEqual(out, "début fin")
        self.assertFalse(sent[1]["think"])
        self.assertEqual(e.last_thinking, "plan")


if __name__ == "__main__":
    unittest.main()
