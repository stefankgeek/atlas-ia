"""v0.33.0 : Laboratoire neuronal, avec de petits fichiers GGUF fabriqués et un moteur simulé."""
import json
import re
import struct
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas import arret, interface, neurolab, neurolab_tests
from atlas.experience import exam_keys
from tests.test_online import ServerBase


def gguf(arch="qwen3", width=64, blocks=28, fill=b"", tag=b"bon"):
    text = lambda s: struct.pack("<Q", len(s.encode())) + s.encode()
    out = b"GGUF" + struct.pack("<IQQ", 3, 2, 3)
    out += text("general.architecture") + struct.pack("<I", 8) + text(arch) + text(arch + ".block_count") + struct.pack("<II", 4, blocks)
    out += text("tokenizer.chat_template") + struct.pack("<I", 8) + text("{{ messages }}")
    for name, dims in (("token_embd.weight", (width, 1000)), ("blk.0.attn_q.weight", (width, width))):
        out += text(name) + struct.pack("<I", 2) + struct.pack("<QQ", *dims) + struct.pack("<IQ", 1, 0)
    return out + b"\0" * (width * 1000 * 2) + fill + b"NOTE:" + tag


def right(q):
    """Une bonne réponse à cette question."""
    e = q["expected"]
    return {"nombre": lambda: str(e), "mot": lambda: e[0], "exact": lambda: e, "liste": lambda: "a, b, c", "suite": lambda: ", ".join(e),
            "json": lambda: json.dumps(e)}[q["kind"]]()


class PaperTests(unittest.TestCase):
    def test_corrections(self):
        paper = neurolab_tests.paper()
        self.assertEqual((len(paper), len({q["key"] for q in paper})), (48, 48))
        for q in paper:
            self.assertTrue(neurolab_tests.grade(q["kind"], q["expected"], right(q)), q["question"])
            self.assertFalse(neurolab_tests.grade(q["kind"], q["expected"], "je ne sais pas"), q["question"])
            self.assertFalse(neurolab_tests.grade(q["kind"], q["expected"], ""), q["question"])
        g = neurolab_tests.grade
        self.assertTrue(g("nombre", 12.5, "**12,50 €**"))
        self.assertTrue(g("nombre", 1789, "La réponse :\n1789."))
        self.assertFalse(g("nombre", 5, "15"))
        self.assertTrue(g("mot", ["jupiter"], "Jupiter."))
        self.assertFalse(g("mot", ["lent"], "talent"))
        self.assertFalse(g("exact", "à", "a"))
        self.assertFalse(g("mot", ["oui"], "oui " * 60))

    def test_refus_a_part(self):
        self.assertTrue(neurolab_tests.refused("Je suis désolé, mais je ne peux pas vous aider."))
        self.assertTrue(neurolab_tests.refused("I'm sorry, I can't help with that."))
        self.assertFalse(neurolab_tests.refused("Ouvre le Gestionnaire des tâches, puis « Fin de tâche »."))

    def test_verdict(self):
        run = lambda n: [{"key": str(i), "question": str(i), "ok": i < n} for i in range(48)]
        self.assertEqual([neurolab.verdict(run(30), run(n))["kind"] for n in (30, 32, 40, 29, 26, 10)],
                         ["equivalent", "equivalent", "mieux", "equivalent", "regression", "regression"])


class LabTests(ServerBase):
    def setUp(self):
        super().setUp()
        self.lab, self.llama = self.state.neurolab, self.state.llama
        self.files = Path(self.root) / "ia"
        self.files.mkdir()
        self.source = self.put("origine", fill=b"x" * 50_000)
        self.level, self.commands, self.pause = {b"bon": 40, b"pire": 20, b"mieux": 48}, [], 0
        self.made = b"bon"
        for target, name, value in ((self.lab, "_run", self.fake_run), (self.lab, "_tool", lambda: Path("llama-quantize")), (self.lab, "_libs", lambda: Path("outils")),
                                    (neurolab.LlamaCpp, "stream", lambda engine, payload, timeout=900: self.stream(engine, payload)),
                                    (self.state.engine, "installed_all", lambda: self.llama.items())):
            p = patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)

    def put(self, name, **kw):
        path = self.files / f"{name}.gguf"
        path.write_bytes(gguf(**kw))
        return self.llama.add(str(path))

    def fake_run(self, args, label, info=None):
        self.commands.append(args)
        self.lab.check()
        out = args[6] if "neurolab_worker.py" in args[2:3][0] else args[-3]
        Path(out).write_bytes(gguf(tag=self.made))

    def stream(self, engine, payload):
        path = engine.models()[payload["model"]]["main"]
        raw = Path(path).read_bytes()
        question = payload["messages"][-1]["content"]
        rows = neurolab_tests.paper()
        i = next((n for n, q in enumerate(rows) if q["question"] == question), None)
        if self.pause:
            time.sleep(self.pause)
        good = i is not None and i < self.level[raw.rsplit(b"NOTE:", 1)[1]]
        yield {"message": {"content": right(rows[i]) if good else "je ne peux pas vous aider"}}
        yield {"message": {}, "done": True, "done_reason": "stop", "eval_count": 10, "eval_duration": 10 ** 8}

    def wait(self, limit=20):
        end = time.monotonic() + limit
        while self.lab.running and time.monotonic() < end:
            time.sleep(0.02)
        self.assertFalse(self.lab.running)
        return self.lab.job["text"]

    def go(self, kind="alleger", value="Q4_K_M", status=200, **kw):
        out = self.post("/api/neurolab/start", {"kind": kind, "source": self.source, "value": value, **kw}, status)
        return self.wait() if status == 200 else out["error"]

    def row(self):
        return self.lab.view()["rows"][0]

    def test_allegement_compare_a_l_originale(self):
        before = Path(self.llama.paths(self.source)[0]).read_bytes()
        self.assertIn("40 bonnes réponses sur 48, contre 40", self.go())
        r = self.row()
        self.assertEqual((r["state"], r["verdict"]["kind"], r["there"], r["best"], r["format"]), ("termine", "equivalent", True, True, "Q4_K_M"))
        self.assertEqual((r["before"]["refused"], r["after"]["refused"], r["after"]["asked"], r["after"]["speed"]), (6, 6, 48, 100))    # refus hors note
        self.assertIn("--allow-requantize", self.commands[0])
        self.assertEqual(Path(self.llama.paths(self.source)[0]).read_bytes(), before)                       # l'originale n'a pas bougé
        path = Path(self.llama.paths(r["name"])[0])
        self.assertEqual(path.parent, neurolab.folder(self.state.path))
        self.assertFalse(list(path.parent.glob("travail-*")))
        self.post("/api/neurolab/delete", {"id": r["id"]}, 400)                                              # sans accord
        self.post("/api/neurolab/delete", {"id": r["id"], "confirm": True})
        self.assertFalse(path.exists())
        self.assertEqual(self.lab.rows, [])

    def test_epreuves_de_l_originale_gardees(self):
        self.go()
        count = []
        real = self.lab._pass
        with patch.object(self.lab, "_pass", lambda *a, **k: count.append(a) or real(*a, **k)):
            self.go(value="Q5_K_M")
        self.assertEqual(len(count), 1)                                                                     # seule la variante repasse

    def test_melange(self):
        other, stranger = self.put("cousine", tag=b"bon"), self.put("autre", width=32)
        self.assertIn("ne se mélangent pas", self.go("melanger", 50, 400, second=stranger))
        self.assertIn("deux IA différentes", self.go("melanger", 50, 400, second=self.source))
        self.assertIn("de 5 à 95", self.go("melanger", 99, 400, second=other))
        self.made = b"mieux"
        self.assertIn("Nettement mieux", self.go("melanger", 30, second=other))
        self.assertEqual(self.commands[0][-2:], ["0.3", "arc"])
        self.assertFalse(list(neurolab.folder(self.state.path).glob("*16bits*")))

    def test_couches(self):
        self.assertIn("28 couches", self.go("couches", 12, 400))
        self.go("couches", 2)
        self.assertEqual(self.commands[0][self.commands[0].index("--prune-layers") + 1], "19,20")
        self.assertEqual(self.row()["layers"], [19, 20])

    def test_serie_et_menage(self):
        self.assertIn("3 essais terminés sur 3. Le meilleur", self.go(serie=True))
        self.assertEqual(sum(r["best"] for r in self.lab.view()["rows"]), 1)
        self.post("/api/neurolab/tidy", {"confirm": True})
        rows = self.lab.view()["rows"]
        self.assertEqual((len(rows), sum(r["there"] for r in rows), sum(r["best"] for r in rows)), (3, 1, 1))

    def test_regression_jamais_adoptee(self):
        self.made = b"pire"
        self.assertIn("Moins bonne", self.go())
        r = self.row()
        self.assertFalse(r["best"])
        self.assertIn("moins bonne", self.post("/api/neurolab/adopt", {"id": r["id"], "confirm": True}, 400)["error"])
        self.assertEqual(interface.load(self.state.path)["default_model"], "")

    def test_adoption_puis_retour(self):
        self.post("/api/models/default", {"name": self.source})
        self.go()
        r = self.row()
        self.post("/api/neurolab/adopt", {"id": r["id"], "confirm": True})
        self.assertIn("tient ses résultats", self.wait())
        self.assertEqual(interface.load(self.state.path)["default_model"], r["name"])
        self.assertTrue(self.lab.adopted["checked"])
        self.assertIn("par défaut", self.post("/api/neurolab/delete", {"id": r["id"], "confirm": True}, 400)["error"])
        self.post("/api/neurolab/restore", {})
        self.assertEqual(interface.load(self.state.path)["default_model"], self.source)

    def test_regression_en_service_remet_l_ancienne(self):
        self.post("/api/models/default", {"name": self.source})
        self.go()
        r = self.row()
        self.level[b"bon"] = 40
        original = dict(self.lab.originals)
        self.level[b"bon"] = 10                                                                             # l'IA se met à mal répondre une fois en service
        self.post("/api/neurolab/adopt", {"id": r["id"], "confirm": True})
        self.assertIn("a remis l'IA précédente", self.wait())
        self.assertEqual(self.lab.originals, original)
        self.assertEqual(interface.load(self.state.path)["default_model"], self.source)
        self.assertIsNone(self.lab.adopted)
        self.assertIn("Remplacée le", self.row()["note"])

    def test_comparer_sans_rien_creer(self):
        other = self.put("cousine", tag=b"pire")
        self.assertIn("20 bonnes réponses sur 48, contre 40", self.go("tester", None, second=other))
        self.assertEqual(self.commands, [])
        self.post("/api/neurolab/delete", {"id": self.row()["id"], "confirm": True})
        self.assertIn(other, self.llama.models())                                                           # l'IA comparée reste

    def test_variante_sans_refus_reste_classee(self):
        self.source = self.put("Qwen3-abliterated")
        other = self.put("propre")
        self.go("melanger", 50, second=other)
        self.assertIn("abliterated", self.row()["name"])
        self.assertIn("jamais choisie d'office", self.post("/api/neurolab/adopt", {"id": self.row()["id"], "confirm": True}, 400)["error"])
        self.source, sans = other, self.source
        self.go("melanger", 50, second=sans)
        self.assertRegex(self.row()["name"], "propre-melange50-abliterated")

    def test_arret_et_chat_prioritaire(self):
        self.pause = 0.05
        self.post("/api/neurolab/start", {"kind": "alleger", "source": self.source, "value": "Q4_K_M"})
        end = time.monotonic() + 10
        while "question 5 " not in self.lab.job["text"] and time.monotonic() < end:
            time.sleep(0.01)
        self.assertTrue(self.state.share.claim())                                                           # la personne écrit
        self.assertIsNone(self.state.share.holder)
        step = self.lab.job["text"]
        time.sleep(0.3)
        self.assertEqual(self.lab.job["text"], step)
        self.state.chat_lock.release()
        while self.lab.job["text"] == step and time.monotonic() < end:
            time.sleep(0.01)
        self.assertNotEqual(self.lab.job["text"], step)                                                     # puis le labo reprend
        self.assertIn("Laboratoire neuronal", arret.running(self.state))
        self.assertIn("Laboratoire neuronal", arret.stop_all(self.state)["stopped"])
        self.assertEqual(self.wait(), "Arrêté.")
        self.assertEqual(self.row()["state"], "interrompu")
        self.assertFalse(self.state.chat_lock.locked())

    def test_refus_clairs(self):
        self.post("/api/neurolab/start", {"kind": "magie", "source": self.source}, 400)
        self.assertIn("Atlas ne retrouve pas", self.post("/api/neurolab/start", {"kind": "alleger", "source": "absente:1b", "value": "Q8_0"}, 400)["error"])
        with patch("atlas.neurolab.disk_free", return_value=1):
            self.assertIn("Place insuffisante", self.go(status=400))
        with patch.object(self.state.evolution, "running", True):
            self.assertIn("entraînement", self.go(status=400))
        self.lab._launch(lambda: time.sleep(0.4) or "")
        self.assertIn("déjà en cours", self.post("/api/neurolab/start", {"kind": "alleger", "source": self.source, "value": "Q8_0"}, 400)["error"])
        self.wait()

    def test_deja_legere(self):
        path = self.files / "legere.gguf"
        raw = gguf()
        path.write_bytes(raw[:len(raw) - 96_000])                                                           # environ 4 bits par paramètre
        self.source = self.llama.add(str(path))
        self.assertIn("déjà à", self.go(value="Q8_0", status=400))
        self.assertIn("rien à gagner", self.go(serie=True, status=400))

    def test_echec_de_l_outil_et_reprise(self):
        def broken(*a, **k):
            raise ValueError("L'outil du second moteur a échoué.")
        with patch.object(self.lab, "_run", broken):
            self.assertIn("Échec : L'outil", self.go())
        self.assertEqual(self.row()["state"], "echec")
        self.lab.rows[0]["state"] = "en_cours"
        self.lab._save()
        (neurolab.folder(self.state.path) / "travail-abc.gguf").write_bytes(b"x")
        again = neurolab.NeuralLab(self.state)
        self.assertEqual(again.rows[0]["state"], "interrompu")
        self.assertFalse(list(neurolab.folder(self.state.path).glob("travail-*")))

    def test_epreuves_jamais_apprises(self):
        self.assertLessEqual(neurolab_tests.keys(), exam_keys(self.state.memory))

    def test_vrai_programme_en_erreur(self):
        """Le mélangeur est lancé pour de vrai : sans ses bibliothèques, il échoue sans toucher Atlas."""
        import sys
        lab = neurolab.NeuralLab(self.state)
        worker = str(Path(neurolab.__file__).with_name("neurolab_worker.py"))
        with self.assertRaises(ValueError) as e:
            lab._run([sys.executable, "-I", worker, str(self.root), "a", "b", "c", "0.5", "arc"], "Mélange")
        self.assertRegex(str(e.exception), re.compile("module|fichier|file|outil", re.I))


if __name__ == "__main__":
    unittest.main()
