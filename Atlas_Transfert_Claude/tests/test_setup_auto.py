"""Tests v0.8.4 : préparation automatique, autodiagnostic, veille web et messages du modèle Atlas."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas import setup_auto
from atlas.brain_config import training_profile
from atlas.learner import Learner, validate, domain_of, find


class FakeMemory:
    def __init__(self):
        self.sources = []

    def learned_stats(self):
        return len(self.sources)

    def learn_source(self, data):
        self.sources.append(data)
        return "added"


class Materiel(unittest.TestCase):
    def test_sans_nvidia_torch_cpu_et_conseil_amd(self):
        prof = setup_auto.detect({"gpu": [], "ram": 32, "ram_free": 20, "cores": 8,
                                  "cards": [{"name": "AMD Radeon RX 6800", "vendor": "amd", "driver": "1"}]})
        self.assertFalse(prof["nvidia"])
        self.assertEqual(prof["torch"], "cpu")
        self.assertTrue(any("AMD" in n for n in prof["notes"]))
        self.assertTrue(any("CPU" in n for n in prof["notes"]))

    def test_avec_nvidia_torch_cuda(self):
        prof = setup_auto.detect({"gpu": [{"index": 0, "name": "RTX", "vram": 12, "free": 11}], "cards": []})
        self.assertEqual(prof["torch"], "cuda")
        self.assertEqual(prof["notes"], [])

    def test_commande_pytorch_index_officiel(self):
        cpu = setup_auto.torch_command("py", "cpu")
        cuda = setup_auto.torch_command("py", "cuda")
        self.assertIn("https://download.pytorch.org/whl/cpu", cpu[0])
        self.assertIn("https://download.pytorch.org/whl/cu128", cuda[0])

    def test_entrainement_sans_nvidia_explique(self):
        p = training_profile({"gpu": [], "ram": 32, "ram_free": 20}, "mini", total=True)
        self.assertFalse(p["eligible"])
        self.assertIn("Aucune carte compatible", p["reasons"][0])

    def test_modules_fichiers_declares(self):
        req = (setup_auto.APP / "requirements.txt").read_text(encoding="utf-8")
        for name in ("python-docx", "openpyxl", "python-pptx", "Pillow"):
            self.assertIn(name, req)


class Installeur(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_veille_de_depart_sans_ecraser_un_choix(self):
        self.assertTrue(setup_auto.seed_learning(self.data))
        cfg = json.loads((self.data / "learning.json").read_text(encoding="utf-8"))
        self.assertTrue(cfg["enabled"])
        validate(cfg)   # la veille de départ respecte la validation
        cfg["topics"] = ["mon thème"]
        (self.data / "learning.json").write_text(json.dumps(cfg), encoding="utf-8")
        self.assertFalse(setup_auto.seed_learning(self.data))
        self.assertEqual(json.loads((self.data / "learning.json").read_text(encoding="utf-8"))["topics"], ["mon thème"])

    def test_activation_evolutive(self):
        (self.data / "evolutive").mkdir()
        (self.data / "evolutive" / "config.json").write_text(json.dumps({"mode": "classique", "observe_chat": False}),
                                                             encoding="utf-8")
        setup_auto.enable_evolutive(self.data)
        cfg = json.loads((self.data / "evolutive" / "config.json").read_text(encoding="utf-8"))
        self.assertTrue(cfg["active"])
        self.assertEqual(cfg["mode"], "évolution")
        self.assertFalse(cfg["observe_chat"])   # la confidentialité du chat n'est pas changée

    @patch("atlas.setup_auto.install_model", return_value=True)
    @patch("atlas.setup_auto.install_ollama", return_value=True)
    @patch("atlas.setup_auto.install_neural", return_value=True)
    @patch("atlas.setup_auto.torch_status", return_value=None)
    @patch("atlas.setup_auto.missing_libs", return_value=[])
    @patch("atlas.setup_auto.detect", return_value={"torch": "cpu", "notes": [], "nvidia": False, "cards": []})
    def test_etapes_choisies(self, _d, _m, _t, neural, ollama, model):
        rep = setup_auto.installer(neural=True, evolutive=True, model=True, ask=False, data_dir=self.data, log=lambda _: None)
        neural.assert_called_once_with("cpu", unittest.mock.ANY)
        model.assert_called_once()
        self.assertTrue(rep["steps"]["evolutive"])
        saved = json.loads((self.data / "setup.json").read_text(encoding="utf-8"))
        self.assertTrue(saved["neural"])

    @patch("atlas.setup_auto.install_neural")
    @patch("atlas.setup_auto.missing_libs", return_value=[])
    @patch("atlas.setup_auto.detect", return_value={"torch": "cpu", "notes": [], "nvidia": False, "cards": []})
    def test_rien_sans_choix(self, _d, _m, neural):
        rep = setup_auto.installer(data_dir=self.data, log=lambda _: None)
        neural.assert_not_called()
        self.assertNotIn("model", rep["steps"])


class FakeEvolutive:
    def __init__(self):
        self.mode = "classique"

    def activate(self, mode=None):
        self.mode = "évolution"


class Diagnostic(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)
        self.learner = Learner(self.data, FakeMemory())

    def tearDown(self):
        self.learner.close()
        self.tmp.cleanup()

    @patch("atlas.ollama.executable", return_value=None)
    @patch("atlas.setup_auto.torch_status", return_value=None)
    @patch("atlas.setup_auto.missing_libs", return_value=["docx"])
    @patch("atlas.setup_auto.detect", return_value={"torch": "cpu", "notes": ["Pas de GPU NVIDIA"], "nvidia": False, "cards": []})
    def test_diagnostic_signale_et_propose(self, *_):
        s = setup_auto.Setup(self.data, None, self.learner, FakeEvolutive(), autostart=False)
        checks = {c["id"]: c for c in s.diagnose()}
        self.assertEqual(checks["libs"]["status"], "erreur")
        self.assertEqual(checks["neural"]["repair"], "neural")
        self.assertIn("200 Mo", checks["neural"]["detail"])
        self.assertEqual(checks["ollama"]["repair"], "ollama")
        self.assertEqual(checks["learning"]["repair"], "learning")
        self.assertEqual(checks["evolutive"]["repair"], "evolutive")

    @patch("atlas.setup_auto.Setup.diagnose", return_value=[])
    def test_reparations_veille_et_evolutive(self, _):
        evo = FakeEvolutive()
        s = setup_auto.Setup(self.data, None, self.learner, evo, autostart=False)
        with patch.object(self.learner, "trigger") as trig:
            s.repair(["learning", "evolutive"])
            for _ in range(100):
                if not s.status()["job"]["active"]:
                    break
                time.sleep(0.05)
        self.assertTrue(s.status()["job"]["ok"])
        self.assertTrue(self.learner.status()["enabled"])
        self.assertEqual(evo.mode, "évolution")
        trig.assert_called_once()

    def test_reparation_inconnue_refusee(self):
        s = setup_auto.Setup(self.data, None, self.learner, None, autostart=False)
        with self.assertRaises(ValueError):
            s.repair(["rm -rf"])

    @patch("atlas.setup_auto.install_neural")
    @patch("atlas.setup_auto.Setup.diagnose", return_value=[{"id": "neural", "status": "erreur", "repair": "neural"}])
    def test_demarrage_respecte_le_refus_neuronal(self, _d, neural):
        (self.data / "setup.json").write_text(json.dumps({"neural": False, "auto_repair": True}), encoding="utf-8")
        s = setup_auto.Setup(self.data, None, self.learner, None, autostart=False)
        s._startup()
        neural.assert_not_called()


class VeilleWeb(unittest.TestCase):
    def test_adresses_completes_acceptees(self):
        self.assertEqual(domain_of("https://docs.python.org/3/library/"), "docs.python.org")
        self.assertEqual(domain_of("www.example.org/page?x=1"), "www.example.org")
        cfg = validate({"topics": "Python\nRust", "domains": ["https://doc.rust-lang.org/std/", "docs.python.org"],
                        "interval_minutes": 15, "pages_per_cycle": 20, "enabled": True})
        self.assertEqual(cfg["domains"], ["doc.rust-lang.org", "docs.python.org"])
        self.assertEqual(cfg["pages_per_cycle"], 20)

    def test_plafonds_releves_et_messages_precis(self):
        cfg = validate({"topics": [f"thème {i}" for i in range(100)], "domains": [f"site{i}.org" for i in range(200)],
                        "pages_per_cycle": 100})
        self.assertEqual((len(cfg["topics"]), len(cfg["domains"])), (100, 200))
        with self.assertRaisesRegex(ValueError, "101 thèmes"):
            validate({"topics": [f"t{i}" for i in range(101)], "domains": []})
        with self.assertRaisesRegex(ValueError, "501 domaines"):
            validate({"topics": ["x"], "domains": [f"d{i}.org" for i in range(501)]})
        with self.assertRaisesRegex(ValueError, "pas un nom de domaine"):
            validate({"topics": ["x"], "domains": ["pas un domaine"]})
        with self.assertRaisesRegex(ValueError, "au moins un domaine"):
            validate({"topics": ["x"], "domains": [], "enabled": True})

    @patch("atlas.learner.read_page", side_effect=lambda url, allowed_hosts, limit: {"url": url, "title": "t", "text": "x"})
    @patch("atlas.learner.search", side_effect=lambda q, max_results=5: [{"url": "https://" + q.split()[0][5:] + "/p", "title": "t"}])
    def test_rotation_varie_themes_et_domaines(self, _s, _r):
        from atlas.memory import LOCAL_SOURCES
        self.assertGreaterEqual(LOCAL_SOURCES, 5000)
        with tempfile.TemporaryDirectory() as d:
            lr = Learner(d, FakeMemory())
            try:
                lr.configure({"topics": [f"thème {i}" for i in range(5)], "domains": [f"site{i}.org" for i in range(200)],
                              "pages_per_cycle": 10})
                lr.trigger()
                for _ in range(100):
                    if not lr.status()["running"]:
                        break
                    time.sleep(0.05)
                self.assertEqual(lr.status()["last_result"]["read"], 10)
                topics = {src["url"] for src in lr.memory.sources}
                self.assertEqual(len(topics), 10)
                self.assertEqual(lr.cursor, 10)
            finally:
                lr.close()

    @patch("atlas.learner.search")
    def test_recherche_de_secours_filtree(self, search):
        search.side_effect = [[], [{"url": "https://autre.com/a", "title": "x"},
                                   {"url": "https://docs.python.org/3/x", "title": "ok"}]]
        rows = find("asyncio", "docs.python.org")
        self.assertEqual([r["url"] for r in rows], ["https://docs.python.org/3/x"])

    @patch("atlas.learner.fetch", side_effect=OSError("hors ligne"))   # pas de réseau réel dans les tests
    @patch("atlas.learner.search", return_value=[])
    def test_essai_et_historique_persistant(self, *_):
        with tempfile.TemporaryDirectory() as d:
            mem = FakeMemory()
            lr = Learner(d, mem)
            try:
                r = lr.test({"topics": ["asyncio"], "domains": ["docs.python.org"]})
                self.assertFalse(r["rows"][0]["ok"])
                self.assertFalse(lr.status()["enabled"])   # l'essai n'enregistre rien
                lr.configure({"topics": ["asyncio"], "domains": ["docs.python.org"], "enabled": False})
                lr.trigger()
                for _ in range(100):
                    if not lr.status()["running"]:
                        break
                    time.sleep(0.05)
                st = lr.status()
                self.assertTrue(st["last_result"]["errors"])
                self.assertEqual(len(st["history"]), 1)
            finally:
                lr.close()
            again = Learner(d, mem)
            try:
                self.assertEqual(len(again.status()["history"]), 1)
                self.assertTrue(again.status()["last_result"]["errors"])
            finally:
                again.close()


class MoteurNonDemarre(unittest.TestCase):
    def test_ollama_installe_mais_moteur_arrete_propose_reparation(self):
        class Eng:
            hw = {"ram": 32, "ram_free": 20, "gpu": []}
            status_message = "Le port 11435 est occupé."

            def refresh_hardware(self, force=False):
                return self.hw

            def ready(self):
                return False
        s = setup_auto.Setup(tempfile.mkdtemp(), Eng(), None, None, autostart=False)
        with patch.object(setup_auto.Setup, "_models", return_value=([], False)), \
             patch("atlas.ollama.executable", return_value="ollama"), \
             patch("atlas.setup_auto.torch_status", return_value=None), \
             patch("atlas.setup_auto.missing_libs", return_value=[]):
            checks = {c["id"]: c for c in s.diagnose()}
        self.assertEqual(checks["ollama"]["status"], "attention")
        self.assertEqual(checks["ollama"]["repair"], "ollama")
        self.assertIn("11435", checks["ollama"]["detail"])


class Sortie(unittest.TestCase):
    def test_signes_de_winget_vers_un_fichier(self):
        """Python 3.12 écrit un fichier en cp1252 sous Windows : la barre de progression de winget arrêtait tout."""
        code = "from atlas.setup_auto import printable; printable(); print('\u2588\u2592 40 %')"
        done = subprocess.run([sys.executable, "-X", "utf8=0", "-c", code], cwd=Path(__file__).resolve().parents[1], capture_output=True,
                              env={**os.environ, "PYTHONIOENCODING": "cp1252"}, timeout=60)
        self.assertEqual((done.returncode, done.stdout.strip()), (0, b"?? 40 %"))


if __name__ == "__main__":
    unittest.main()


class SecoursRecherche(unittest.TestCase):
    @patch("atlas.learner.fetch")
    @patch("atlas.learner.search", side_effect=ValueError("duckduckgo timed out"))
    def test_exploration_sitemap_si_moteurs_muets(self, _s, fetch):
        robots = b"User-agent: *\nDisallow: /private/\nSitemap: https://docs.python.org/sitemap.xml\n"
        sitemap = (b"<urlset><url><loc>https://docs.python.org/3/library/asyncio.html</loc></url>"
                   b"<url><loc>https://docs.python.org/private/asyncio.html</loc></url>"
                   b"<url><loc>https://docs.python.org/3/library/os.html</loc></url>"
                   b"<url><loc>https://evil.example/asyncio</loc></url></urlset>")
        fetch.side_effect = lambda url, **kw: (url, "text/plain", robots if url.endswith("robots.txt") else sitemap)
        rows = find("asyncio", "docs.python.org", max_results=2)
        urls = [r["url"] for r in rows]
        self.assertEqual(urls[0], "https://docs.python.org/3/library/asyncio.html")
        self.assertNotIn("https://docs.python.org/private/asyncio.html", urls)   # robots.txt respecté
        self.assertTrue(all("docs.python.org" in u for u in urls))

    @patch("atlas.learner.fetch", side_effect=OSError("injoignable"))
    @patch("atlas.learner.search", side_effect=ValueError("timed out"))
    def test_message_clair_si_tout_echoue(self, *_):
        with self.assertRaisesRegex(ValueError, "recherche impossible.*injoignable"):
            find("x", "docs.python.org")

    def test_moteurs_de_secours(self):
        from atlas import web
        calls = []

        class D:
            def __init__(self, timeout):
                pass

            def text(self, q, max_results, region, backend):
                calls.append(backend)
                if backend.startswith("duckduckgo"):
                    raise RuntimeError("operation timed out")
                return [{"href": "https://a.org/x", "title": "x", "body": "y"}]
        import sys, types
        with patch.dict(sys.modules, {"ddgs": types.SimpleNamespace(DDGS=D)}):
            rows = web.search("python")
        self.assertEqual(rows[0]["url"], "https://a.org/x")
        self.assertEqual(len(calls), 2)


class ModeleAtlasVu(unittest.TestCase):
    def test_modeles_listes_directement(self):
        class Eng:
            hw = {"ram": 32, "ram_free": 20, "gpu": []}
            status_message = ""

            def refresh_hardware(self):
                return self.hw

            def ready(self):
                return True
        s = setup_auto.Setup(tempfile.mkdtemp(), Eng(), None, None, autostart=False)
        with patch.object(setup_auto.Setup, "_models", return_value=(["atlas-dense:14b", "qwen3:14b"], True)), \
             patch("atlas.ollama.executable", return_value="ollama"), \
             patch("atlas.setup_auto.torch_status", return_value={"version": "2", "cuda": False}), \
             patch("atlas.setup_auto.missing_libs", return_value=[]):
            checks = {c["id"]: c for c in s.diagnose()}
        self.assertEqual(checks["model"]["status"], "ok")
        with patch.object(setup_auto.Setup, "_models", return_value=([], False)), \
             patch("atlas.ollama.executable", return_value="ollama"), \
             patch("atlas.setup_auto.torch_status", return_value=None), \
             patch("atlas.setup_auto.missing_libs", return_value=[]):
            checks = {c["id"]: c for c in s.diagnose()}
        self.assertIn("ne répond pas encore", checks["model"]["detail"])
        self.assertIsNone(checks["model"]["repair"])
