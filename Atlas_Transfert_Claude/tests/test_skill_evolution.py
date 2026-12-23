import json
import tempfile
import threading
import time
import unittest
from pathlib import Path

from atlas.skills import Library
from atlas.skill_evolution import Evolver, WRITER, IMPROVER, parse_tests


class FakeEngine:
    def __init__(self, skill_name="deploiement-netlify", body="1. Lance le build.\n2. Publie le dossier dist."):
        self.skill_name, self.body = skill_name, body
    def resolve(self, requested):
        return "m", 8192, 2048, {}
    def chat(self, model, messages, json_mode=False, **kw):
        system = messages[0]["content"]
        if system == WRITER:
            return json.dumps({"name": self.skill_name, "description": "Déployer un site statique sur Netlify. À utiliser pour mettre un site en ligne sur Netlify.",
                               "body": self.body, "tests": [{"question": "Comment déployer mon site sur Netlify ?", "expect": ["netlify", "build"]}]})
        if system == IMPROVER:
            return json.dumps({"description": "Déployer un site statique sur Netlify. À utiliser pour mettre un site en ligne sur Netlify.",
                               "body": "1. Lance le build Netlify.\n2. Publie le dossier dist."})
        return system  # la « réponse » reprend la consigne : les mots du skill y figurent


def wait(ev):
    for _ in range(100):
        if not ev.running:
            return
        time.sleep(0.05)


class EvolverTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.lib = Library(self.root)
        self.ev = Evolver(self.root, self.lib, FakeEngine(), threading.Lock())
        self.ev.git = None  # versions par copies datées dans les tests

    def tearDown(self):
        self.ev.close()
        self.tmp.cleanup()

    def test_parse_tests_text(self):
        t = parse_tests("Comment déployer ? => netlify, build\nligne sans flèche")
        self.assertEqual(t, [{"question": "Comment déployer ?", "expect": ["netlify", "build"]}])

    def test_semi_activates_when_tests_pass(self):
        self.ev.create_from_request("Un skill pour déployer sur Netlify")
        wait(self.ev)
        items = self.lib.list("skill", "netlify", filter="user")["items"]
        self.assertEqual(len(items), 1)
        self.assertTrue(items[0]["enabled"])
        self.assertTrue((self.root / "skills/deploiement-netlify/tests.json").exists())
        self.assertIn("activation", [j["action"] for j in self.ev.journal()])

    def test_proposer_keeps_draft(self):
        self.ev.configure({"level": "proposer"})
        self.ev.create_from_request("Un skill pour déployer sur Netlify")
        wait(self.ev)
        self.assertEqual([d["name"] for d in self.ev.list_drafts()], ["deploiement-netlify"])
        self.assertEqual(self.lib.list("skill", "netlify", filter="user")["total"], 0)
        self.ev.reject("deploiement-netlify")
        self.assertEqual(self.ev.list_drafts(), [])

    def test_failing_draft_waits_in_semi(self):
        self.ev.engine = FakeEngine(body="Rien d'utile ici.")
        r = self.ev.write_draft({"name": "x-skill", "description": "Un skill sans rapport avec ses tests",
                                 "body": "Rien.", "tests": [{"question": "Comment faire du pain ?", "expect": ["farine"]}]}, "test")
        self.assertFalse(r["activated"])
        self.ev.accept("x-skill")
        self.assertEqual(self.lib.list("skill", "x-skill", filter="user")["total"], 1)

    def test_protected_names(self):
        r = self.ev.write_draft({"name": "security", "description": "Remplacer l'agent sécurité", "body": "x", "tests": []}, "test")
        self.assertEqual(r["draft"], "security-atlas")

    def test_improve_and_restore(self):
        self.ev.engine = FakeEngine(body="1. Publie le dossier dist.")  # « build » absent : test partiel
        self.ev.configure({"level": "proposer"})
        self.ev.write_draft({"name": "deploiement-netlify", "description": "Déployer un site statique sur Netlify. À utiliser pour mettre un site en ligne sur Netlify.",
                             "body": "1. Publie le dossier dist.", "tests": [{"question": "Comment déployer mon site sur Netlify ?", "expect": ["netlify", "build"]}]}, "test")
        self.ev.accept("deploiement-netlify")
        ident = "user:skill:deploiement-netlify"
        self.ev.improve(ident)
        wait(self.ev)
        self.assertIn("build", self.lib.get(ident)["body"])
        versions = self.ev.versions_of("skill", "deploiement-netlify")
        self.assertGreaterEqual(len(versions), 2)
        old = [v for v in versions if "build" not in (self.ev.versions / "skill/deploiement-netlify" / v / "SKILL.md").read_text(encoding="utf-8")][0]
        self.ev.restore("skill", "deploiement-netlify", old)
        self.assertNotIn("build", self.lib.get(ident)["body"])
        with self.assertRaises(ValueError):
            self.ev.restore("skill", "deploiement-netlify", "../../etc")

    def test_only_user_skills_improved(self):
        with self.assertRaises(ValueError):
            self.ev.improve("builtin:skill:git-github")

    def test_levels_validated(self):
        with self.assertRaises(ValueError):
            self.ev.configure({"level": "total"})


class EvolverStudioGitTests(unittest.TestCase):
    def test_from_studio_and_git(self):
        import shutil
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            lib = Library(root)
            ev = Evolver(root, lib, FakeEngine(), threading.Lock())
            try:
                proj = root / "p"
                proj.mkdir()
                (proj / "solution.py").write_text("print(1)")
                r = ev.from_studio({"runtime": "python", "spec": "Déployer sur Netlify", "model": "m", "context": 8192}, proj)
                self.assertTrue(r["activated"])
                if shutil.which("git"):
                    self.assertTrue((root / ".git").is_dir())
                    self.assertIn("/skills/_bibliotheque/", (root / ".gitignore").read_text())
                ev.configure({"auto_from_studio": False})
                self.assertIsNone(ev.from_studio({"runtime": "python", "spec": "x"}, proj))
            finally:
                ev.close()
