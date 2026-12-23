"""v0.27.0 : installation fiable d'une IA. Un faux moteur répond à la place d'Ollama, rien n'est téléchargé."""
import io
import json
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch

from atlas import engine_report, installation, ollama
from atlas.installation import PENDING, Meter, explain, read, write
from atlas.ollama import Engine, OllamaError
from tests.test_online import ServerBase

NAME = "qwen3:8b"


def lines(*rows):
    return io.BytesIO(b"".join(json.dumps(r).encode() + b"\n" for r in rows))


class Fake:
    """Réponses d'Ollama. ``pulls`` : une réponse, ou une erreur, par tentative de téléchargement."""

    def __init__(self, *pulls, answer="bonjour", caps=("completion",)):
        self.pulls, self.answer, self.caps, self.models, self.calls = list(pulls), answer, list(caps), [], []

    def __call__(self, path, data=None, timeout=10, method=None):
        self.calls.append(path)
        if path == "/api/pull":
            out = self.pulls.pop(0)
            if isinstance(out, Exception):
                raise out
            if b'"success"' in out.getvalue():
                self.models = [{"name": data["model"], "digest": "abc", "size": 10}]
            return out
        if path == "/api/show":
            return lines({"capabilities": self.caps, "details": {}})
        if path == "/api/tags":
            return lines({"models": self.models})
        if isinstance(self.answer, Exception):
            raise self.answer
        if path == "/api/embed":
            return lines({"embeddings": [[0.1]]})
        assert path == "/api/chat", path
        return lines({"message": {"content": self.answer}, "eval_count": 20, "eval_duration": 10 ** 9})


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.engine = Engine(self.path)
        self.engine.stop_download = threading.Event()
        for p in (patch.object(self.engine, "ensure"), patch.object(installation, "PAUSES", (0, 0))):
            p.start()
            self.addCleanup(p.stop)

    def run_job(self, fake):
        write(self.path, PENDING, {"kind": "modele", "name": NAME})
        with patch.object(ollama, "request", fake), patch.object(self.engine, "model_items", lambda: fake.models):
            self.engine.run_job({"kind": "modele", "name": NAME})
            self.tests = self.engine.tests()
        return self.engine.download


GOOD = [{"status": "pulling", "digest": "a", "total": 100, "completed": 40}, {"status": "pulling", "digest": "a", "total": 100, "completed": 100},
        {"status": "verifying sha256 digest"}, {"status": "success"}]


class MeterTests(unittest.TestCase):
    def test_debit_et_temps_restant(self):
        now = [0.0]
        m = Meter(lambda: now[0])
        m.add("a", 0, 1000)
        m.add("b", 50, 50)
        now[0] = 2.0
        m.add("a", 200, 1000)
        v = m.view()
        self.assertEqual((v["done"], v["total"], v["progress"]), (250, 1050, 23))
        self.assertEqual(v["speed"], 125)
        self.assertEqual(v["eta"], 6)

    def test_sans_mesure(self):
        self.assertEqual(Meter().view(), {"done": 0, "total": 0, "speed": 0, "eta": None, "progress": 0})


class ExplainTests(unittest.TestCase):
    def test_messages(self):
        for raw, words, again in (("write: no space left on device", "place", False), ("model requires more system memory", "mémoire", False),
                                  ("dial tcp: lookup registry: no such host", "Internet", True), ("pull model manifest: file does not exist", "introuvable", False),
                                  ("sharded GGUF", "plusieurs fichiers", False), ("requires a newer version of Ollama", "récente", False)):
            text, retry = explain(OllamaError(raw))
            self.assertIn(words, text)
            self.assertIn(raw, text)            # le message d'origine reste lisible
            self.assertEqual(retry, again)
            self.assertEqual(explain(OllamaError(text)), (text, again))      # jamais expliqué deux fois


class JobTests(Base):
    def test_installee_seulement_apres_une_reponse(self):
        d = self.run_job(Fake(lines(*GOOD)))
        self.assertFalse(d["active"])
        self.assertIn("Essai réussi (20,0 tokens par seconde)", d["text"])
        self.assertTrue(self.tests[NAME]["ok"])
        self.assertEqual(self.engine.pending(), {})

    def test_ia_muette_ou_trop_lourde(self):
        for answer, words in (("", "réponse est vide"), (OllamaError("model requires more system memory"), "mémoire libre")):
            d = self.run_job(Fake(lines(*GOOD), answer=answer))
            self.assertTrue(d["text"].startswith("Échec :"), d["text"])
            self.assertIn(words, d["text"])
            self.assertFalse(self.tests[NAME]["ok"])
            self.assertFalse(d.get("can_resume"))       # le fichier est bien là : rien à reprendre

    def test_ia_de_recherche(self):
        fake = Fake(lines(*GOOD), caps=("embedding",))
        self.assertIn("Essai réussi", self.run_job(fake)["text"])
        self.assertNotIn("/api/chat", fake.calls)

    def test_coupure_puis_reprise(self):
        fake = Fake(OllamaError("connection reset"), lines(GOOD[0]), lines(*GOOD))     # erreur, flux coupé, puis réussite
        self.assertIn("Essai réussi", self.run_job(fake)["text"])
        self.assertEqual(fake.calls.count("/api/pull"), 3)

    def test_coupure_durable(self):
        d = self.run_job(Fake(*[OllamaError("no such host")] * 3))
        self.assertTrue(d["text"].startswith("Échec : La connexion a coupé"), d["text"])
        self.assertTrue(d["can_resume"])
        self.assertEqual(self.engine.pending()["name"], NAME)

    def test_erreur_definitive_sans_nouvel_essai(self):
        fake = Fake(lines({"error": "no space left on device"}))
        self.assertIn("place", self.run_job(fake)["text"])
        self.assertEqual(fake.calls.count("/api/pull"), 1)

    def test_annuler(self):
        self.engine.stop_download.set()
        d = self.run_job(Fake(lines(*GOOD)))
        self.assertTrue(d["cancelled"])
        self.assertEqual(self.engine.pending(), {})
        with self.assertRaises(ValueError):
            self.engine.cancel_download()               # plus rien à annuler

    def test_annuler_pendant_l_attente(self):
        with patch.object(installation, "PAUSES", (30,)):
            threading.Timer(0.2, self.engine.stop_download.set).start()
            start = time.monotonic()
            self.assertTrue(self.run_job(Fake(OllamaError("no such host")))["cancelled"])
        self.assertLess(time.monotonic() - start, 10)

    def test_fermeture_garde_la_reprise(self):
        self.engine.closing = True
        self.run_job(Fake(OllamaError("connection reset"), OllamaError("connection reset")))
        self.assertEqual(self.engine.pending()["name"], NAME)

    def test_essai_perime_apres_une_mise_a_jour(self):
        fake = Fake(lines(*GOOD))
        self.run_job(fake)
        with patch.object(self.engine, "model_items", lambda: [{"name": NAME, "digest": "nouveau"}]):
            self.assertEqual(self.engine.tests(), {})

    def test_reprise_au_demarrage(self):
        write(self.path, PENDING, {"kind": "modele", "name": NAME})
        with patch.object(self.engine, "start"), patch.object(self.engine, "run_job") as job:
            self.engine.start_and_resume()
            self.assertEqual(self.engine.download["name"], NAME)
            with self.assertRaisesRegex(OllamaError, "déjà en cours"):
                self.engine.launch({"name": "autre"}, "")
        job.assert_called_once()
        self.assertEqual(self.engine.resume_download(), "")      # déjà reparti

    def test_ollama_garde_les_morceaux(self):
        with patch.dict("os.environ", {}, clear=False):
            self.assertNotIn("OLLAMA_NOPRUNE", ollama.environment(self.path))
            write(self.path, PENDING, {"name": NAME})
            self.assertEqual(ollama.environment(self.path)["OLLAMA_NOPRUNE"], "1")

    def test_fichier_de_reprise_illisible(self):
        (self.path / PENDING).write_text("{abc", encoding="utf-8")
        self.assertEqual(read(self.path, PENDING), {})
        self.assertEqual(self.engine.resume_download(), "")


class EnsureTests(unittest.TestCase):
    def test_moteur_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            engine = Engine(tmp)
            engine.status_message = "Ollama n'est pas installé."
            with patch.object(engine, "start"), self.assertRaisesRegex(OllamaError, "pas installé.*Réparer automatiquement"):
                engine.ensure(wait=1)


class ReportTests(Base):
    def test_moteur_arrete(self):
        write(self.path, PENDING, {"name": NAME})
        with patch.object(engine_report, "online", return_value=(False, "coupé")), patch.object(ollama, "listening_pids", return_value=[]), \
                patch("atlas.model_catalog.ollama_folder", return_value=self.path / "ia"), \
                patch.dict("os.environ", {"HTTPS_PROXY": "http://moi:secret@proxy:8080"}):
            r = engine_report.report(self.engine)
        rows = {x["label"]: x for x in r["rows"]}
        self.assertFalse(r["ok"])
        self.assertEqual(rows["Moteur d'Atlas"]["status"], "erreur")
        self.assertEqual(rows["Internet"]["status"], "attention")
        self.assertIn(NAME, rows["Téléchargement"]["detail"])
        self.assertNotIn("secret", json.dumps(r))

    def test_erreurs_du_dernier_demarrage(self):
        (self.path / "ollama.log").write_text("time=1 level=ERROR source=a.go:1 msg=vieille\nlevel=INFO msg=\"server config\"\ntime=2 level=ERROR source=b.go:2 msg=récente\n", encoding="utf-8")
        self.assertEqual(engine_report.log_errors(self.path), ["msg=récente"])


class RoutesTests(ServerBase):
    def get(self, path):
        url = f"http://127.0.0.1:{self.app.server_port}{path}"
        with urllib.request.urlopen(urllib.request.Request(url, headers={"X-Local-Token": self.state.token}), timeout=20) as r:
            return json.load(r)

    def test_routes(self):
        with patch.object(engine_report, "online", return_value=(True, "")):
            self.assertTrue(self.get("/api/engine/report")["rows"])
        self.assertEqual(self.post("/api/engine/resume", {}), {"name": ""})
        engine = self.state.engine
        with patch.object(engine, "ensure"), patch.object(engine, "installed_ollama", return_value=[{"name": NAME}]), \
                patch.object(engine, "probe", return_value={"ok": True, "detail": ""}) as probe:
            self.assertTrue(self.post("/api/models/test", {"name": NAME})["ok"])
        probe.assert_called_once_with(NAME)
        self.assertTrue(self.state.chat_lock.acquire(blocking=False))        # la place est rendue après l'essai
        self.state.chat_lock.release()


if __name__ == "__main__":
    unittest.main()
