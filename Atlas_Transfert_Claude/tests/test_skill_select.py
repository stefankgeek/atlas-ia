import tempfile
import unittest
from pathlib import Path

from atlas.skills import Library
from atlas.skill_select import Selector, context_block, tokens, budget_for
from atlas.assistant import reply
from atlas.memory import Memory


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class SelectTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.lib = Library(self.root)
        self.sel = Selector(self.root, self.lib)

    def tearDown(self):
        self.tmp.cleanup()

    def test_french_synonyms(self):
        self.assertIn("security", tokens("sécurité", expand=True))
        self.assertIn("seo", tokens("référencement", expand=True))
        self.assertIn("game", tokens("jeux", expand=True))

    def test_builtin_agent_choice(self):
        cases = {"Vérifie la sécurité de mon formulaire": "security",
                 "Crée un jeu de plateforme": "game-engineer",
                 "Améliore le référencement Google de ma page de vente": "marketing",
                 "Conçois la base de données SQL de ma boutique": "database"}
        for text, agent in cases.items():
            a, _ = self.sel.select(text)
            self.assertEqual(a and a["name"], agent, text)

    def test_specialistes_autonomie_conditionnels(self):
        for query, name in [("Conçois une architecture neuronale", "atlas-architect"),
                            ("Prépare un benchmark indépendant", "atlas-evaluator"),
                            ("Optimise la consommation électrique", "atlas-energy-manager")]:
            a, _ = self.sel.select(query)
            self.assertEqual(a["name"], name)
        self.lib.set_enabled("builtin:agent:atlas-architect", False)
        a, _ = self.sel.select("Conçois une architecture neuronale")
        self.assertNotEqual(a and a["name"], "atlas-architect")
        self.assertIsNone(self.sel.select("Conçois une architecture neuronale", agent="none")[0])

    def test_nothing_for_unrelated(self):
        a, skills = self.sel.select("Écris un poème sur la mer")
        self.assertIsNone(a)
        self.assertEqual(skills, [])

    def test_only_enabled_and_forced_agent(self):
        write(self.root / "skills/godot-pro/SKILL.md", "---\nname: godot-pro\ndescription: Godot GDScript game scenes\n---\nUtilise les signaux.")
        self.lib.reload()
        self.assertIn("godot-pro", [s["name"] for s in self.sel.select("jeu godot")[1]])
        self.lib.set_enabled("user:skill:godot-pro", False)
        self.assertNotIn("godot-pro", [s["name"] for s in self.sel.select("jeu godot")[1]])
        a, _ = self.sel.select("bonjour", agent="builtin:agent:docs")
        self.assertEqual(a["name"], "docs")
        self.assertIsNone(self.sel.select("sécurité", agent="none")[0])

    def test_context_budget(self):
        a, skills = self.sel.select("sauvegarde git github backup")
        self.assertTrue(skills)
        self.assertEqual(context_block(a, skills, 2048), "")
        block = context_block(a, skills, 4096)
        self.assertLessEqual(len(block), budget_for(4096) + 600)
        self.assertIn("Skill «", block)

    def test_suggest_for_folder(self):
        proj = self.root / "monjeu"
        write(proj / "project.godot", "")
        write(proj / ".env", "CLE=x")
        r = self.sel.suggest_for_folder(proj)
        self.assertIn("Jeu Godot", r["detected"])
        names = [x["name"] for x in r["agents"]]
        self.assertIn("game-engineer", names)
        self.assertIn("cto", names)
        with self.assertRaises(ValueError):
            self.sel.suggest_for_folder(self.root / "absent")

    def test_config(self):
        self.assertEqual(self.sel.configure({"max_skills": 2})["max_skills"], 2)
        with self.assertRaises(ValueError):
            self.sel.configure({"max_skills": 9})
        with self.assertRaises(ValueError):
            self.sel.configure({"embed_model": "bad model;"})

    def test_embedding_rerank(self):
        class Emb:
            def embed(self, model, texts):
                return [[1.0, 0.0] if "restaurer" in t.lower() else [0.0, 1.0] for t in texts]
        sel = Selector(self.root, self.lib, Emb())
        sel.configure({"embed_model": "fake"})
        _, skills = sel.select("restaurer une sauvegarde git")
        self.assertEqual(skills[0]["name"], "sauvegarde-backups")


class ReplyTests(unittest.TestCase):
    def test_skills_reach_system_prompt(self):
        seen = {}

        class Engine:
            last_metrics = {}
            def tags(self):
                return ["m"]
            def chat(self, model, messages, **kw):
                seen["system"] = messages[0]["content"]
                return "ok"
        with tempfile.TemporaryDirectory() as d:
            mem = Memory(Path(d) / "a.sqlite3")
            cid = mem.new_chat()
            used = [{"id": "builtin:skill:x", "name": "x", "kind": "skill"}]
            _, meta = reply(Engine(), mem, cid, "Bonjour", "m", skills_context="### Skill « x »\nFais X.", skills_used=used)
        self.assertIn("Fais X.", seen["system"])
        self.assertEqual(meta["skills"][0]["name"], "x")
