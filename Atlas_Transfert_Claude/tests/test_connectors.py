"""v0.9.7 : connecteurs MCP (stdio), boucle d'outils et accord de l'utilisateur."""
import io
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas.mcp import Connectors, MCPError
from atlas.assistant import reply, run_tools
from atlas.memory import Memory
from atlas.ollama import Engine

FAUX = str(Path(__file__).parent / "fixtures" / "faux_mcp.py")


class Connecteurs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.c = Connectors(self.tmp.name, work=self.tmp.name)

    def tearDown(self):
        self.c.close(); self.tmp.cleanup()

    def test_ajout_test_appel_et_regles(self):
        s = self.c.add({"name": "Faux", "command": sys.executable, "args": f'-I "{FAUX}"'})
        self.assertEqual(s["args"], ["-I", FAUX])
        r = self.c.test(s["id"])
        self.assertEqual([t["name"] for t in r["tools"]], ["additionner", "crier"])
        specs = self.c.tool_specs()
        self.assertIn("faux__additionner", specs)
        self.assertEqual(specs["faux__additionner"]["policy"], "ask")
        self.assertEqual(self.c.call(s["id"], "additionner", {"a": 2, "b": 40})["text"], "42")
        self.c.update(s["id"], {"tool": "crier", "policy": "off"})
        self.assertNotIn("faux__crier", self.c.tool_specs())
        self.assertEqual(Connectors(self.tmp.name).cfg["servers"][0]["policies"]["crier"], "off")   # sauvegardé
        self.c.update(s["id"], {"enabled": False})
        self.assertEqual(self.c.tool_specs(), {})
        with self.assertRaises(ValueError):
            self.c.update(s["id"], {"tool": "x", "policy": "n'importe"})

    def test_programme_absent(self):
        s = self.c.add({"name": "Absent", "command": "programme-qui-n-existe-pas-atlas"})
        with self.assertRaises(MCPError):
            self.c.test(s["id"])
        errors = []
        self.assertEqual(self.c.tool_specs(errors), {})
        self.assertTrue(errors)
        self.assertTrue(self.c.status()["presets"])


class Boucle(unittest.TestCase):
    def test_outil_appele_puis_reponse(self):
        class Eng:
            def __init__(self): self.n = 0; self.sent = []
            def tags(self): return ["m"]
            def chat(self, model, messages, **kw):
                self.n += 1; self.sent.append((list(messages), kw))
                if self.n == 1:
                    self.last_tool_calls = [{"function": {"name": "faux__additionner", "arguments": {"a": 2, "b": 3}}},
                                            {"function": {"name": "faux__crier", "arguments": '{"texte": "ok"}'}}]
                    return ""
                self.last_tool_calls = []
                return "Le résultat est 5."
        tools = {"faux__additionner": {"server": "faux", "tool": "additionner", "label": "Faux · additionner", "policy": "auto", "spec": {"type": "function", "function": {"name": "faux__additionner"}}},
                 "faux__crier": {"server": "faux", "tool": "crier", "label": "Faux · crier", "policy": "ask", "spec": {"type": "function", "function": {"name": "faux__crier"}}}}
        asked = []
        eng = Eng()
        with tempfile.TemporaryDirectory() as d:
            m = Memory(Path(d) / "a.db"); c = m.new_chat()
            answer, meta = reply(eng, m, c, "2+3 ?", "m", use_memory=False, tools=tools,
                                 call_tool=lambda info, args: {"text": str(args["a"] + args["b"])},
                                 approve=lambda name, info, args: asked.append(name) or False)
        self.assertEqual(answer, "Le résultat est 5.")
        self.assertEqual(asked, ["faux__crier"])   # « Demander » : accord sollicité, ici refusé
        self.assertEqual([(t["name"], t.get("refused", False), t["result"]) for t in meta["tools"]],
                         [("faux__additionner", False, "5"), ("faux__crier", True, "L'utilisateur a refusé cet appel d'outil.")])
        second = eng.sent[1][0]
        self.assertEqual([x["role"] for x in second[-3:]], ["assistant", "tool", "tool"])
        self.assertEqual(second[-2]["content"], "5")
        self.assertIn("CONNECTEURS", second[0]["content"])
        self.assertEqual(len(eng.sent[0][1]["tools"]), 2)


class FakeResp(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): return False


class Ollama(unittest.TestCase):
    def test_appels_d_outils_lus_dans_le_flux(self):
        e = Engine.__new__(Engine); e.generation_lock = threading.Lock(); e.cancel_event = threading.Event(); e.tags = lambda: ["qwen3:8b"]
        sent = []
        lines = [json.dumps({"message": {"content": "", "tool_calls": [{"function": {"name": "x__y", "arguments": {"a": 1}}}]}, "done": False}),
                 json.dumps({"message": {"content": ""}, "done": True, "done_reason": "stop"})]
        with patch("atlas.ollama.request", side_effect=lambda p, d, timeout: sent.append(d) or FakeResp(("\n".join(lines) + "\n").encode())):
            out = e.chat("qwen3:8b", [{"role": "user", "content": "x"}], tools=[{"type": "function", "function": {"name": "x__y"}}])
        self.assertEqual(out, "")   # pas d'erreur « réponse vide » quand le modèle appelle un outil
        self.assertEqual(e.last_tool_calls[0]["function"]["name"], "x__y")
        self.assertEqual(len(sent), 1)   # pas de « suite » automatique
        self.assertIn("tools", sent[0])


    def test_modele_sans_outils(self):
        from atlas.ollama import OllamaError
        e = Engine.__new__(Engine); e.generation_lock = threading.Lock(); e.cancel_event = threading.Event(); e.tags = lambda: ["llama2:7b"]
        sent = []
        ok = json.dumps({"message": {"content": "réponse"}, "done": True, "done_reason": "stop"}) + "\n"

        def fake(p, d, timeout):
            sent.append(d)
            if d.get("tools"):
                raise OllamaError('Ollama : erreur HTTP 400. {"error":"llama2:7b does not support tools"}')
            return FakeResp(ok.encode())
        with patch("atlas.ollama.request", side_effect=fake):
            self.assertEqual(e.chat("llama2:7b", [{"role": "user", "content": "x"}], tools=[{"type": "function"}]), "réponse")
        self.assertNotIn("tools", sent[1])
        self.assertIn("connecteur", e.tools_note)


if __name__ == "__main__":
    unittest.main()
