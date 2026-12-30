"""Tests v0.8.6 : réponses longues complètes (suites automatiques) et génération en flux."""
import io
import json
import unittest
from unittest.mock import patch

from atlas import suites
from atlas.ollama import Engine, OllamaError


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
        e.restarts, e.leads = set(), {}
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
        self.assertEqual(calls[1]["messages"][-1], {"role": "assistant", "content": suites.LEAD + "def f():\n    return "})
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


class LonguesReponses(unittest.TestCase):
    """v0.63.1 : ni réponse perdue quand le contexte est plein, ni arrêt au bout de quatre suites."""
    engine = Suites.engine
    ERROR = '{"error":"request (4096 tokens) exceeds the available context size (4096 tokens), try increasing it"}'

    def model(self, lines, ctx=4096, per=60, prompt=3876):
        """Faux Ollama : écrit un long programme, reprend d'après la fin relue, et refuse comme le vrai ce qui dépasse le contexte."""
        self.asked = []

        def fake(path, payload, timeout):
            rows = payload["messages"]
            self.asked.append(rows)
            size = prompt if len(self.asked) == 1 else (prompt if rows[0]["content"] == "consignes" else 0) + sum(len(m["content"]) for m in rows) // 3
            if size >= ctx:
                raise OllamaError("Ollama : erreur HTTP 400. " + self.ERROR)
            start = 0
            if len(self.asked) > 1:
                start = int(rows[-1]["content"].rstrip().splitlines()[-1].split("_")[1].split("(")[0]) + 1
            end = min(lines, start + per)
            body = "".join(f"def fonction_{i}(x): return x + {i}\n" for i in range(start, end))
            last = json.dumps({"message": {"content": ""}, "done": True, "done_reason": "length" if end < lines else "stop",
                               "prompt_eval_count": size, "eval_count": 220, "eval_duration": 10**9})
            return FakeResp((json.dumps({"message": {"content": body}}) + "\n" + last + "\n").encode())
        return patch("atlas.ollama.request", side_effect=fake)

    def test_contexte_plein_et_milliers_de_lignes(self):
        e = self.engine()
        with self.model(5000):
            out = e.chat("atlas-dense:14b", [{"role": "system", "content": "consignes"}, {"role": "user", "content": "écris le programme"}],
                         num_ctx=4096, num_predict=1024, endless=True)
        self.assertEqual(out.splitlines(), [f"def fonction_{i}(x): return x + {i}" for i in range(5000)])      # ni trou ni répétition
        self.assertFalse(e.last_metrics["truncated"])
        self.assertEqual(e.last_metrics["tokens"], 220 * len(self.asked))
        self.assertTrue(self.asked[-1][1]["content"].startswith("écris le programme"))
        self.assertIn("def fonction_0(x)", self.asked[-1][1]["content"])                                       # le début reste connu

    def test_demandes_internes_bornees(self):
        e = self.engine()
        with self.model(5000):
            e.chat("atlas-dense:14b", [{"role": "user", "content": "x"}], num_ctx=4096, num_predict=1024)
        self.assertEqual(len(self.asked), 1 + Engine.MAX_CONTINUATIONS)

    def test_suite_en_echec_garde_le_texte(self):
        for message, said in ((self.ERROR, "contexte de l'IA est plein"), ("moteur arrêté", "moteur arrêté")):
            e, n = self.engine(), []

            def fake(path, payload, timeout):
                n.append(1)
                if len(n) > 1:
                    raise OllamaError(message)
                return stream(["début utile"], "length")
            with patch("atlas.ollama.request", side_effect=fake):
                out = e.chat("llama3:8b", [{"role": "user", "content": "x"}], endless=True)
            self.assertTrue(out.startswith("début utile"))
            self.assertIn(said, out)

    def test_contexte_plein_des_le_depart(self):
        with patch("atlas.ollama.request", side_effect=OllamaError(self.ERROR)):
            with self.assertRaisesRegex(OllamaError, "Contexte maximal"):
                self.engine().chat("llama3:8b", [{"role": "user", "content": "x"}])

    def test_boucle_arretee(self):
        e, text = self.engine(), "".join(f"Une phrase assez longue numéro {i}.\n" for i in range(20))
        with patch("atlas.ollama.request", side_effect=lambda *a, **k: stream([text], "length")) as req:
            out = e.chat("llama3:8b", [{"role": "user", "content": "x"}], endless=True)
        self.assertEqual(req.call_count, 3)                    # reprise, puis ancienne méthode, puis arrêt
        self.assertEqual(out.count("numéro 7."), 1)
        self.assertIn("se répétait", out)

    def test_arret_garde_le_texte(self):
        import threading
        e, n = self.engine(), []
        e.cancel_event = threading.Event()

        def fake(path, payload, timeout):
            n.append(1)
            if len(n) == 3:
                e.cancel_event.set()
            return stream([f"Morceau {len(n)}. "], "length")
        with patch("atlas.ollama.request", side_effect=fake):
            out = e.chat("llama3:8b", [{"role": "user", "content": "x"}], endless=True)
        self.assertEqual(len(n), 3)
        self.assertTrue(out.startswith("Morceau 1. Morceau 2."))
        self.assertTrue(out.endswith(Engine.STOPPED))

    def test_recoller(self):
        self.assertEqual(suites.join("```python\na = 1\n", "```python\nb = 2\n```"), "```python\na = 1\nb = 2\n```")
        self.assertEqual(suites.join("x\n    return self.val", "    return self.valeur\n"), "x\n    return self.valeur\n")
        self.assertEqual(suites.join("def une_fonction(a, b):\n", "def une_fonction(a, b):\n    return a\n"), "def une_fonction(a, b):\n    return a\n")
        row = "    [0, 0, 0, 0, 0, 0, 0],\n"
        self.assertEqual(suites.join(row * 3, row * 2), row * 5)


class Reprise(unittest.TestCase):
    """v0.72.0 : la suite allonge le même message ; une fin en plein code est relancée ; les répétitions sont coupées proprement."""
    engine = Suites.engine
    USER = [{"role": "user", "content": "code"}]

    def ask(self, answers, model="atlas-dense:14b", **more):
        e, self.calls, self.told = self.engine(), [], []
        e.tell = self.told.append

        def fake(path, payload, timeout):
            self.calls.append(payload)
            text, reason = answers[min(len(self.calls), len(answers)) - 1]
            return stream([text], reason)
        with patch("atlas.ollama.request", side_effect=fake):
            out = e.chat(model, self.USER, **{"endless": True, **more})
        self.e = e
        return out

    def test_coupure_au_milieu_d_un_mot(self):
        out = self.ask([('```lua\nprint("Livraison réus', "length"), ('sie")\n```', "stop")])
        self.assertEqual(out, '```lua\nprint("Livraison réussie")\n```')
        self.assertTrue(any("la suite" in t for t in self.told))
        self.assertEqual(self.e.last_metrics["total_sec"], 0)
        self.assertEqual(self.e.last_metrics["tokens"], 10)

    def test_fin_en_plein_code_relancee(self):
        out = self.ask([("```lua\nlocal stock = {\n  eau =", "stop"), (" 5\n}\n```\nVoilà.", "stop")])
        self.assertEqual(out, "```lua\nlocal stock = {\n  eau = 5\n}\n```\nVoilà.")

    def test_ligne_coupee_reecrite(self):
        out = self.ask([("```lua\na = 1\nb =", "stop"), ("", "stop"), ("b = 2\n```", "stop")])
        self.assertEqual(out, "```lua\na = 1\nb = 2\n```")

    def test_ia_qui_ne_veut_pas_finir(self):
        out = self.ask([("```lua\na = {\nb =", "stop"), ("", "stop")])
        self.assertEqual(len(self.calls), 4)                    # borné
        self.assertTrue(out.startswith("```lua\na = {\nb =\n```\n\n[Réponse incomplète."))
        out = self.ask([("```lua\na = 1", "stop"), ("", "stop")])
        self.assertEqual(out, "```lua\na = 1\n```")             # le bloc était seulement mal refermé

    def test_demandes_internes_non_relancees(self):
        self.assertEqual(self.ask([("```lua\na =", "stop")], endless=False), "```lua\na =")

    def test_repetition_coupee_a_son_debut(self):
        first = "```lua\n" + "".join(f"local variable_{i} = {i * 7}\n" for i in range(50))
        more = "".join(f"local nouvelle_{i} = {i * 3}\n" for i in range(10)) + "".join(f"local variable_{i} = {i * 7}\n" for i in range(50))
        out = self.ask([(first, "length"), (more, "length")])
        self.assertIn("nouvelle_9", out)
        self.assertEqual(out.count("variable_7 "), 1)
        self.assertIn("\n```\n\n[Réponse incomplète. L'IA se répétait", out)

    def test_donnees_ressemblantes_gardees(self):
        rows = "".join(f'    "article_{i}": "article_{i}",\n' for i in range(300))
        self.assertEqual(suites.repeated("{\n", rows), -1)

    def test_ia_qui_recommence_son_message(self):
        text = "Voici le programme complet que tu as demandé, en trois fichiers.\n"
        out = self.ask([(text, "length"), (text + "bis", "length"), ("Fin.", "stop")], model="llama3:8b")
        self.assertEqual(out, text + "Fin.")
        self.assertEqual(self.calls[2]["messages"][-1]["role"], "user")
        self.assertIn("llama3:8b", self.e.restarts)

    def test_reflexion_vide_selon_l_ia(self):
        self.assertEqual(suites.lead("huihui_ai/qwen3-abliterated:14b"), suites.LEAD)
        self.assertEqual(suites.lead("hf.co/unsloth/Qwen3.8-27B-GGUF:UD-IQ3_S"), "")
        self.assertEqual(suites.checked(suites.LEAD, 4), "")
        self.assertEqual(suites.checked("", -4), suites.LEAD)
        self.assertEqual((suites.checked(suites.LEAD, 1), suites.checked("", 0)), (suites.LEAD, ""))

    def test_balise_de_reflexion_echappee(self):
        out = self.ask([("```py\na = 1\n", "length"), ("```\n</think>\n\n```py\na = 1", "length")])
        self.assertEqual(out, "```py\na = 1\n```")

    def test_reflexion_qui_prend_toute_la_place(self):
        e, calls = self.engine(), []

        def fake(path, payload, timeout):
            calls.append(payload)
            if len(calls) == 1:
                return FakeResp((json.dumps({"message": {"content": "", "thinking": "je pense"}, "done": True, "done_reason": "length"}) + "\n").encode())
            return stream(["La réponse."], "stop")
        with patch("atlas.ollama.request", side_effect=fake):
            out = e.chat("atlas-dense:14b", self.USER, think=True, endless=True)
        self.assertEqual(out, "La réponse.")
        self.assertFalse(calls[1]["think"])
        self.assertEqual(e.last_thinking, "je pense")
        self.assertIn("réflexion a pris toute la place", e.think_note)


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


if __name__ == "__main__":
    unittest.main()
