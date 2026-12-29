"""Tests v0.63.0 : entraîner l'IA morceau par morceau, puis la remettre dans Ollama après un examen sur ce PC."""
import http.server
import json
import math
import random
import struct
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from atlas import greffe, gguf_file, morceaux
from atlas.evolution import Evolution
from atlas.experience import BENCH, decision
from atlas.temoins import CULTURE, WITNESS, right
from atlas.memory import Memory
from atlas.train_node import TrainingNode, slices, validate_job
from tests.test_memory_training import FakeEngine, fill, wait_for

try:
    import torch, tokenizers, safetensors  # noqa: E401,F401
    NEURAL = True
except ImportError:
    NEURAL = False

SPECIAL = ["<|im_start|>", "<|im_end|>", "<think>", "</think>"]


def byte_words():
    """Les 256 octets, écrits comme dans les vocabulaires GPT-2 et Qwen."""
    kept = [*range(33, 127), *range(161, 173), *range(174, 256)]
    table, extra = {b: chr(b) for b in kept}, 0
    for b in range(256):
        if b not in table:
            table[b] = chr(256 + extra)
            extra += 1
    return [table[b] for b in range(256)]


def tiny(path, moe=False, arch=None, layers=3):
    """Un vrai fichier GGUF, minuscule : 256 octets de vocabulaire, 32 de large."""
    arch, width, hidden, heads, size, rng = arch or ("qwen3moe" if moe else "qwen3"), 32, 64, 4, 8, random.Random(3)
    words = byte_words() + SPECIAL
    text = lambda t: struct.pack("<Q", len(t.encode())) + t.encode()
    number = lambda k, v: text(k) + struct.pack("<II", 4, v)
    real = lambda k, v: text(k) + struct.pack("<If", 6, v)
    word = lambda k, v: text(k) + struct.pack("<I", 8) + text(v)
    rows = lambda k, v: text(k) + struct.pack("<IIQ", 9, 8, len(v)) + b"".join(map(text, v))
    keys = [word("general.architecture", arch), number(arch + ".block_count", layers), number(arch + ".embedding_length", width), number(arch + ".attention.head_count", heads), number(arch + ".attention.head_count_kv", 2),
            number(arch + ".attention.key_length", size), real(arch + ".attention.layer_norm_rms_epsilon", 1e-6), real(arch + ".rope.freq_base", 1e6), word("tokenizer.ggml.pre", "qwen2"), rows("tokenizer.ggml.tokens", words),
            rows("tokenizer.ggml.merges", ["a b"][:0]), text("tokenizer.ggml.token_type") + struct.pack("<IIQ", 9, 5, len(words)) + struct.pack(f"<{len(words)}i", *([1] * 256 + [3] * len(SPECIAL)))]
    if moe:
        keys.append(number(arch + ".expert_used_count", 2))
    tensors = [("token_embd.weight", (width, len(words))), ("output.weight", (width, len(words))), ("output_norm.weight", (width,))]
    for i in range(layers):
        b = f"blk.{i}."
        tensors += [(b + "attn_norm.weight", (width,)), (b + "ffn_norm.weight", (width,)), (b + "attn_q_norm.weight", (size,)), (b + "attn_k_norm.weight", (size,)), (b + "attn_q.weight", (width, heads * size)),
                    (b + "attn_k.weight", (width, 2 * size)), (b + "attn_v.weight", (width, 2 * size)), (b + "attn_output.weight", (heads * size, width))]
        tensors += [(b + "ffn_gate_inp.weight", (width, 4)), (b + "ffn_gate_exps.weight", (width, hidden, 4)), (b + "ffn_up_exps.weight", (width, hidden, 4)), (b + "ffn_down_exps.weight", (hidden, width, 4))] if moe else [
            (b + "ffn_gate.weight", (width, hidden)), (b + "ffn_up.weight", (width, hidden)), (b + "ffn_down.weight", (hidden, width))]
    head, data = b"", b""
    for name, dims in tensors:
        n = math.prod(dims)
        head += text(name) + struct.pack("<I", len(dims)) + struct.pack(f"<{len(dims)}Q", *dims) + struct.pack("<IQ", 0, len(data))
        data += struct.pack(f"<{n}f", *([1.0] * n if len(dims) == 1 else [rng.gauss(0, .2) for _ in range(n)]))
        data += b"\0" * (-len(data) % 32)
    begin = b"GGUF" + struct.pack("<IQQ", 3, len(tensors), len(keys)) + b"".join(keys) + head
    Path(path).write_bytes(begin + b"\0" * (-len(begin) % 32) + data)
    return Path(path)


class FileTests(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.dir = Path(self.t.name)

    def tearDown(self):
        self.t.cleanup()

    def test_mesures_du_fichier(self):
        f = tiny(self.dir / "a.gguf")
        self.assertEqual(morceaux.why_not(f), "")
        shape = morceaux.shape_of(f)
        self.assertEqual((shape["couches"], shape["tete"]), (3, 32 * 260))
        self.assertLess(morceaux.need_gb(shape, 1, 2), morceaux.need_gb(shape, 3, 4))
        settings, tensors, end, align = gguf_file.layout(f)
        self.assertEqual(len(settings["tokenizer.ggml.tokens"]), 260)
        self.assertEqual(sum(t[3] for t in tensors.values()), f.stat().st_size - min(t[2] for t in tensors.values()))
        self.assertEqual((align, f.read_bytes()[end + 8:end + 25]), (32, b"token_embd.weight"))

    def test_refus_clairs(self):
        self.assertIn("famille Qwen", morceaux.why_not(tiny(self.dir / "b.gguf", arch="llama")))
        (self.dir / "c.gguf").write_bytes(b"GGUF")
        self.assertIn("illisible", morceaux.why_not(self.dir / "c.gguf"))
        self.assertIn("illisible", morceaux.why_not(self.dir / "absent.gguf"))


@unittest.skipUnless(NEURAL, "PyTorch absent")
class NeuralTests(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.dir = Path(self.t.name)

    def tearDown(self):
        self.t.cleanup()

    def spec(self, file, **more):
        rows = [{"question": f"Couleur {i % 4} ?", "answer": ["bleu", "rouge", "vert", "noir"][i % 4]} for i in range(28)]
        return {"gguf": str(file), "job": str(self.dir), "train": rows[:20], "valid": rows[20:], "system": "Atlas", "steps": 25, "max_length": 200, "base": "x", "base_revision": "r", "digest": "d", "device": "cpu", "hours": 1, "lr": 5e-3, "seed": 1, **more}

    def predict(self, file, adapter=None):
        f = morceaux.File(torch, file)
        cos, sin = morceaux.angles(torch, f, 64, "cpu")
        lora = morceaux.load_adapter(torch, adapter, "cpu") if adapter else {}
        with torch.no_grad():
            h = f.rows("token_embd.weight", list(range(40, 80)))
            for i in range(f.layers):
                layer = morceaux.Layer(f, i, torch.float32, "cpu")
                layer.lora = lora.get(i, {})
                h = layer(h, cos, sin)
        f.close()
        return h

    def test_apprend_puis_se_greffe(self):
        for moe in (False, True):
            with self.subTest(moe=moe):
                file = tiny(self.dir / f"ia{moe}.gguf", moe=moe)
                before = file.read_bytes()
                with patch.object(morceaux, "say"):
                    morceaux.train(self.spec(file))
                report = json.loads((self.dir / "neural_report.json").read_text(encoding="utf-8"))
                self.assertLess(report["candidate"]["loss"], report["baseline"]["loss"])
                self.assertEqual(report["mesures"]["couches"], 3)
                out = self.dir / "neuf.gguf"
                with patch("builtins.print") as said:
                    morceaux.graft({"gguf": str(file), "adapter": str(self.dir / "adapter"), "out": str(out)})
                import hashlib
                self.assertEqual(json.loads(said.call_args[0][0])["digest"], hashlib.sha256(out.read_bytes()).hexdigest())
                with_adapter, grafted = self.predict(file, self.dir / "adapter"), self.predict(out)
                self.assertLess(float((with_adapter - grafted).abs().max()), .02)
                self.assertGreater(float((self.predict(file) - grafted).abs().max()), .02)
                self.assertEqual(file.read_bytes(), before)             # l'IA d'origine n'est jamais touchée
                # une deuxième séance repart de la première
                with patch.object(morceaux, "say"):
                    morceaux.train(self.spec(file, parent_adapter=str(self.dir / "adapter"), steps=10))
                again = json.loads((self.dir / "neural_report.json").read_text(encoding="utf-8"))
                self.assertAlmostEqual(again["baseline"]["loss"], report["candidate"]["loss"], delta=.05)

    def test_format_court_qui_plante(self):
        """Un processeur qui arrête net le programme sur le format court fait garder le format long, sans arrêter Atlas."""
        with patch.object(morceaux, "SPEED", "import os; print('court', flush=True); os.abort()"):
            self.assertIs(morceaux.best_type(torch, "cpu"), torch.float32)
        with patch.object(morceaux, "SPEED", "print('court')"):
            self.assertIs(morceaux.best_type(torch, "cpu"), torch.bfloat16)
        with patch.object(morceaux.subprocess, "run", side_effect=morceaux.subprocess.TimeoutExpired("python", 120)):
            self.assertIs(morceaux.best_type(torch, "cpu"), torch.float32)
        self.assertIn(morceaux.best_type(torch, "cpu"), (torch.float32, torch.bfloat16))

    def test_compressions(self):
        rng = random.Random(5)
        raw = lambda n: bytes(rng.randrange(256) for _ in range(n))
        scale = struct.pack("<e", .5)
        block = scale + raw(32)
        got = morceaux.decode(torch, torch.frombuffer(bytearray(block), dtype=torch.uint8), morceaux.Q8_0, (32,)).tolist()
        self.assertEqual(got, [x * .5 for x in struct.unpack("<32b", block[2:])])
        q = scale + struct.pack("<e", .25) + raw(12) + raw(128)         # Q4_K, recalculé nombre par nombre
        got = morceaux.decode(torch, torch.frombuffer(bytearray(q), dtype=torch.uint8), morceaux.Q4_K, (256,)).tolist()
        s, want = q[4:16], []
        for k in range(8):
            a, m = (s[k] & 63, s[4 + k] & 63) if k < 4 else ((s[4 + k] & 15) | ((s[k - 4] >> 2) & 48), (s[4 + k] >> 4) | ((s[k] >> 2) & 48))
            part = q[16 + (k // 2) * 32:16 + (k // 2) * 32 + 32]
            want += [((b >> 4 if k % 2 else b & 15) * a * .5) - m * .25 for b in part]
        self.assertEqual(got, want)


class FakeOllama(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def answer(self, data):
        body = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.answer({"models": [{"name": n} for n in self.server.models]})

    def do_DELETE(self):
        self.server.models.discard(json.loads(self.rfile.read(int(self.headers["Content-Length"])))["model"])
        self.answer({})

    def do_POST(self):
        s = self.server
        if self.path.startswith("/api/blobs/"):
            s.blobs[self.path.rsplit(":", 1)[1]] = self.rfile.read(int(self.headers["Content-Length"]))
            return self.answer({})
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/show":
            return self.answer({"modelfile": f"# x\nFROM {s.file}\nTEMPLATE x\n", "template": "T", "system": "S", "parameters": 'stop    "<|im_end|>"\nstop    "<|im_start|>"\ntemperature    0.6'})
        if self.path == "/api/create":
            s.created.append(data)
            s.models.add(data["model"])
            return self.answer({"status": "success"})
        question = data["messages"][-1]["content"]
        s.answer(self, data["model"], question)


class CycleTests(unittest.TestCase):
    """Un cycle entier, avec un faux Ollama : seul le calcul neuronal est remplacé."""
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.dir = Path(self.t.name)
        self.ollama = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeOllama)
        s = self.ollama
        blob = self.dir / ("sha256-" + "a" * 64)
        tiny(blob)
        s.file, s.models, s.blobs, s.created = blob, {"atlas-dense:14b"}, {}, []
        s.better, s.worse, s.forgets = True, False, ""
        bench, culture = dict(BENCH), {q: w[0] for q, w in CULTURE}

        def answer(handler, model, question):
            learned = ":rev-" in model
            text = "oublié" if learned and question == s.forgets else bench.get(question) or culture.get(question)
            if text is None:
                text = self.wanted.get(question, "") if learned and s.better else "je ne sais pas"
            elif learned and s.worse:
                text = "faux"
            handler.answer({"message": {"content": text}})
        s.answer = answer
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.patches = [patch("atlas.ollama.BASE", f"http://127.0.0.1:{s.server_port}"), patch("atlas.evolution.power_on_ac", return_value=True), patch("atlas.evolution.free_disk", return_value=500)]
        self.python = self.dir / "python"
        self.python.write_text("")
        self.patches.append(patch("atlas.evolution.neural_python", return_value=self.python))
        [p.start() for p in self.patches]
        self.m = Memory(self.dir / "m.sqlite3")
        fill(self.m)
        self.engine = FakeEngine()
        self.engine.resolve = lambda *a: ("atlas-dense:14b", 8192, 2048, {})
        self.e = Evolution(self.dir / "data", self.m, self.engine, threading.RLock())
        self.wanted = {}

    def tearDown(self):
        self.e.close()
        [p.stop() for p in self.patches]
        self.ollama.shutdown()
        self.ollama.server_close()
        self.t.cleanup()

    def fake_neural(self, folder, command, spec, log, hours):
        if command == "graft":
            Path(spec["out"]).write_bytes(b"neuf")
            return json.dumps({"digest": "b" * 64}) + "\n"
        self.spec = spec
        self.wanted = {x["question"]: x["answer"] for x in spec["valid"]}
        (folder / "adapter").mkdir()
        (folder / "adapter" / "adapter_model.safetensors").write_bytes(b"x")
        (folder / "adapter" / "adapter_config.json").write_text("{}")
        self.report(folder, spec)
        return ""

    def report(self, folder, spec, after=1.0):
        n, blank = len(spec["valid"]), [False] * len(BENCH)
        (folder / "neural_report.json").write_text(json.dumps({"baseline": {"loss": 2.0, "validation_count": n, "regression": blank}, "candidate": {"loss": after, "validation_count": n, "regression": blank},
                                                               "base": spec["base"], "base_revision": spec["base_revision"], "parent": spec["parent"], "digest": spec["digest"], "mesures": {"secondes": 600}}))

    def cycle(self):
        with patch.object(self.e, "_neural", side_effect=self.fake_neural):
            rid = self.e.start_memory("morceaux")["id"]
            wait_for(lambda: not self.e.running)
        return self.e._report(rid)

    def test_version_acceptee_et_servie_par_ollama(self):
        r = self.cycle()
        self.assertEqual(r["state"], "accepted", r["message"])
        self.assertEqual(r["evaluation"]["decision"]["candidate_tests"], len(BENCH))
        self.assertGreater(r["evaluation"]["candidate"]["proche"], r["evaluation"]["baseline"]["proche"])
        made = self.ollama.created[0]
        self.assertEqual((made["model"], made["template"], made["parameters"]), (r["name"], "T", {"stop": ["<|im_end|>", "<|im_start|>"], "temperature": .6}))
        self.assertEqual(self.ollama.blobs["b" * 64], b"neuf")
        active = self.e.active_info()
        self.assertEqual((active["name"], active["served"], active["base"]), (r["name"], "ollama", "atlas-dense:14b"))
        self.assertFalse((self.e._folder(r["id"]) / "ia.gguf").exists())
        self.assertIn("10 min la dernière fois", next(o for o in self.e.memory_targets() if o["id"] == "morceaux")["label"])
        self.assertNotIn("origin", json.dumps(self.e.memory_status()["targets"]))
        self.e.activate(None)
        self.assertIsNone(self.e.active_info())
        self.assertIn("atlas-dense:14b", self.ollama.models)

    def test_version_moins_bonne_refusee_et_retiree(self):
        self.ollama.worse = True
        r = self.cycle()
        self.assertEqual(r["state"], "rejected")
        self.assertIsNone(self.e.active_info())
        self.assertEqual(self.ollama.models, {"atlas-dense:14b"})

    def test_connaissance_generale_oubliee_refusee(self):
        self.ollama.forgets = CULTURE[0][0]
        r = self.cycle()
        self.assertEqual(r["state"], "rejected")
        self.assertIn("oublié une connaissance", " ".join(r["evaluation"]["decision"]["reasons"]))
        self.assertEqual(self.ollama.models, {"atlas-dense:14b"})

    def test_questions_temoins(self):
        asked = {q for q, _ in WITNESS}
        self.assertFalse(asked & {q for q, _ in CULTURE} | asked & set(dict(BENCH)))
        self.assertTrue(right("La formule est **H₂O**.", ("h2o",)) and right("C'est Lisbonne.", ("lisbonne",)))
        self.assertFalse(right("La capitale du Portugal est Lyon.", ("lisbonne",)))

    def test_reponses_moins_proches_refusees(self):
        row = {"loss": 1.0, "regression": [True] * len(BENCH), "validation_count": 9}
        self.assertTrue(decision({**row, "loss": 2.0, "proche": .4}, {**row, "proche": .5})["accepted"])
        self.assertFalse(decision({**row, "loss": 2.0, "proche": .4}, {**row, "proche": .2})["accepted"])

    def test_ancienne_version_refaite_a_la_demande(self):
        r = self.cycle()
        self.ollama.models.discard(r["name"])
        with patch.object(self.e, "_neural", side_effect=self.fake_neural):
            self.e.activate(r["id"])
        self.assertIn(r["name"], self.ollama.models)

    def test_jamais_supprimer_l_ia_d_origine(self):
        with self.assertRaises(ValueError):
            greffe.remove("atlas-dense:14b")

    def test_memoire_insuffisante_dite_clairement(self):
        self.engine.hw = {**self.engine.hw, "ram_free": .5}
        option = self.e._slice_option()
        self.assertFalse(option["eligible"])
        self.assertIn("mémoire libre", option["reasons"][0])

    def test_machine_reliee_avec_la_meme_ia(self):
        """Une machine NVIDIA entraîne ; sa note ne suffit pas, ce PC repasse l'examen."""
        import base64
        sent, node = [], {"key": "a" * 32, "name": "PC-NVIDIA"}
        self.e.cluster = MagicMock()
        self.e.cluster.training_nodes.return_value = [{**node, "online": True, "state": "idle", "prepared": {}, "devices": {}, "slices": {"a" * 64: {"name": "qwen3:14b", "label": "GeForce"}}}]
        self.e.cluster.get.return_value = node

        def call(n, path, data=None, timeout=0):
            if path == "/train":
                sent.append(validate_job(data))
                self.wanted = {x["question"]: x["answer"] for x in data["valid"]}
                return {}
            if path == "/train/status":
                return {"job": sent[0]["job"], "state": "done"}
            if path == "/train/result":
                blank = [True] * len(BENCH)
                file = base64.b64encode(json.dumps({"peft_type": "LORA"}).encode()).decode()
                n = len(sent[0]["valid"])
                return {"adapter": {"adapter_model.safetensors": file, "adapter_config.json": file}, "report": {"baseline": {"loss": 2.0, "validation_count": n, "regression": blank}, "candidate": {"loss": 1.0, "validation_count": n, "regression": blank},
                                                                                                               "base": "gguf", "base_revision": "a" * 64, "digest": sent[0]["digest"]}}
            return {}
        self.ollama.worse = True                        # la machine annonce une réussite, l'examen d'ici dit le contraire
        with patch("atlas.cluster.call", side_effect=call), patch.object(self.e.cancel_event, "wait", return_value=False), patch.object(self.e, "_neural", side_effect=self.fake_neural):
            option = next(o for o in self.e.memory_targets() if o["id"].startswith("remote:"))
            self.assertTrue(option["eligible"], option)
            self.assertIn("GeForce", option["label"])
            rid = self.e.start_memory(option["id"])["id"]
            wait_for(lambda: not self.e.running)
        self.assertEqual((sent[0]["base"], sent[0]["base_revision"]), ("gguf", "a" * 64))
        r = self.e._report(rid)
        self.assertEqual(r["state"], "rejected", r["message"])
        self.assertEqual(r["evaluation"]["trained_on"], "PC-NVIDIA")

    def test_noeud_propose_ses_ia(self):
        self.assertEqual(slices({"ram_free": 20, "gpu": [{"name": "GeForce", "free": 11}]})["a" * 64]["label"], "GeForce")
        self.assertEqual(slices({"ram_free": .5}), {})
        node = TrainingNode(self.dir / "noeud", python=lambda: self.python, hardware=lambda: {"ram_free": 20, "gpu": []})
        self.assertEqual(node.status()["slices"], {"a" * 64: {"name": "atlas-dense:14b", "label": "processeur, lent"}})
        with self.assertRaises(ValueError):
            validate_job({"job": "a" * 32, "base": "gguf", "base_revision": "../x", "steps": 20})


if __name__ == "__main__":
    unittest.main()
