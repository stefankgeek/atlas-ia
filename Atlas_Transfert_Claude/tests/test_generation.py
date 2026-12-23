"""Tests v0.8.6 : réponses longues complètes (suites automatiques) et génération en flux."""
import io
import json
import unittest
from unittest.mock import patch

from atlas.ollama import Engine


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def stream(chunks, reason):
    lines = [json.dumps({"message": {"content": c}, "done": False}) for c in chunks]
    lines.append(json.dumps({"message": {"content": ""}, "done": True, "done_reason": reason, "eval_count": 5, "eval_duration": 10**9}))
    return FakeResp(("\n".join(lines) + "\n").encode())


class Suites(unittest.TestCase):
    def engine(self):
        e = Engine.__new__(Engine)
        import threading
        e.generation_lock = threading.Lock()
        e.tags = lambda: ["atlas-dense:14b", "llama3:8b"]
        return e

    def test_reponse_coupee_puis_completee(self):
        calls = []

        def fake(path, payload, timeout):
            calls.append(payload)
            return [stream(["def f():\n", "    return "], "length"), stream(["42\n"], "stop")][len(calls) - 1]
        e = self.engine()
        with patch("atlas.ollama.request", side_effect=fake):
            out = e.chat("atlas-dense:14b", [{"role": "user", "content": "code"}], num_predict=10)
        self.assertEqual(out, "def f():\n    return 42\n")
        self.assertTrue(calls[0]["stream"])
        self.assertFalse(calls[0]["think"])   # alias Atlas = Qwen3 : pas de réflexion cachée
        self.assertEqual(calls[1]["messages"][-2]["role"], "assistant")
        self.assertEqual(e.last_metrics["continuations"], 1)
        self.assertFalse(e.last_metrics["truncated"])

    def test_limite_des_suites_signalee(self):
        e = self.engine()
        with patch("atlas.ollama.request", side_effect=lambda *a, **k: stream(["x"], "length")):
            out = e.chat("llama3:8b", [{"role": "user", "content": "long"}])
        self.assertTrue(out.startswith("x" * (Engine.MAX_CONTINUATIONS + 1)))
        self.assertIn("continue", out)
        self.assertTrue(e.last_metrics["truncated"])

    def test_json_sans_suite(self):
        e = self.engine()
        with patch("atlas.ollama.request", side_effect=lambda *a, **k: stream(['{"a":1}'], "length")) as req:
            out = e.chat("llama3:8b", [{"role": "user", "content": "j"}], json_mode=True)
        self.assertEqual(out, '{"a":1}')
        self.assertEqual(req.call_count, 1)


if __name__ == "__main__":
    unittest.main()


class Execution(unittest.TestCase):
    def test_alias_et_refus(self):
        from atlas import sandbox
        self.assertEqual(sandbox.runtime_for("py"), "python")
        self.assertEqual(sandbox.runtime_for("C++"), "cpp")
        with self.assertRaisesRegex(sandbox.SandboxError, "non disponible"):
            sandbox.runtime_for("cobol")
        self.assertEqual(set(sandbox.RUN), set(sandbox.RUNTIMES))

    def test_commande_isolee_avec_programme(self):
        from atlas import sandbox
        args = sandbox.command("docker", "python", "/tmp/p", "n", cmd=sandbox.RUN["python"][1])
        for flag in ("--network=none", "--read-only", "--cap-drop=ALL", "--user=65534:65534"):
            self.assertIn(flag, args)
        self.assertEqual(args[-4:], ["-I", "-B", "-u", "main.py"])

    def test_programme_ecrit_puis_execute(self):
        from atlas import sandbox
        seen = {}

        def fake(runtime, project, **kw):
            from pathlib import Path
            seen["files"] = sorted(p.name for p in Path(project).iterdir())
            seen["cmd"] = kw["cmd"]
            return {"passed": True, "exit_code": 0, "log": "42\n", "reason": "", "seconds": 0.1, "image": "python:3.12-slim"}
        with patch("atlas.sandbox.run_tests", side_effect=fake):
            r = sandbox.run_snippet("python", "print(42)")
        self.assertTrue(r["ok"])
        self.assertEqual(seen["files"], ["main.py"])
        self.assertEqual(r["log"], "42\n")
        with self.assertRaises(sandbox.SandboxError):
            sandbox.run_snippet("python", "   ")
