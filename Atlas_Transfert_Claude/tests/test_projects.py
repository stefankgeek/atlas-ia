"""Tests v0.8.8 : projets (conversations groupées, instructions, connaissances, mémoire, export)."""
import tempfile
import unittest
from pathlib import Path

from atlas.assistant import reply
from atlas.memory import Memory
from atlas.projects import Projects


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.mem = Memory(root / "atlas.sqlite3")
        self.old_chat = self.mem.new_chat()          # conversation antérieure à la migration
        self.pr = Projects(self.mem, root, work=root / "Documents" / "Atlas")

    def tearDown(self):
        self.tmp.cleanup()


class Organisation(Base):
    def test_migration_et_regroupement(self):
        self.assertIsNone(self.pr.project_of(self.old_chat))
        p = self.pr.create({"name": "Jeu vidéo", "description": "RPG", "settings": {"persona": "code", "web_mode": "off"}})
        c1 = self.pr.new_chat(p["id"])
        self.pr.move_chat(self.old_chat, p["id"])
        got = self.pr.get(p["id"])
        self.assertEqual({c["id"] for c in got["chats"]}, {c1, self.old_chat})
        self.assertEqual(got["settings"], {"persona": "code", "web_mode": "off"})
        self.pr.move_chat(self.old_chat, None)
        self.assertIsNone(self.pr.project_of(self.old_chat))
        self.assertEqual(self.pr.list()[0]["chat_count"], 1)
        self.assertTrue(got["folder"].endswith("Jeu vidéo"))

    def test_epingle_archive_et_validation(self):
        a = self.pr.create({"name": "A"})
        b = self.pr.create({"name": "B"})
        self.pr.update(a["id"], {"pinned": True})
        self.assertEqual(self.pr.list()[0]["name"], "A")
        self.pr.update(b["id"], {"archived": True})
        self.assertEqual([p["name"] for p in self.pr.list()], ["A"])
        self.assertEqual([p["name"] for p in self.pr.list(archived=True)], ["B"])
        with self.assertRaises(ValueError):
            self.pr.create({"name": "  "})
        with self.assertRaises(ValueError):
            self.pr.update(a["id"], {"settings": {"web_mode": "partout"}})

    def test_suppression_avec_sauvegarde(self):
        p = self.pr.create({"name": "Temporaire"})
        cid = self.pr.new_chat(p["id"])
        self.mem.add_exchange(cid, "bonjour", "salut", {})
        r = self.pr.delete(p["id"])
        self.assertTrue(Path(r["backup"]).is_file())
        self.assertIn(cid, [c["id"] for c in self.mem.list_chats()])   # conversation gardée, hors projet
        self.assertIsNone(self.pr.project_of(cid))

    def test_recherche(self):
        p = self.pr.create({"name": "Recherche"})
        cid = self.pr.new_chat(p["id"])
        self.mem.add_exchange(cid, "Parle-moi des dragons rouges", "Les dragons rouges crachent du feu.", {})
        hits = self.pr.search(p["id"], "dragons rouges")
        self.assertEqual(len(hits), 2)
        self.assertIn("dragons", hits[0]["excerpt"])


class Contexte(Base):
    def test_connaissances_pertinentes_et_instructions_dans_le_chat(self):
        p = self.pr.create({"name": "Recettes", "instructions": "Réponds toujours avec une liste d'ingrédients."})
        self.pr.add_file(p["id"], {"name": "tarte.md", "kind": "MD", "text": "La tarte aux pommes demande 4 pommes et une pâte brisée."})
        self.pr.add_file(p["id"], {"name": "moteur.md", "kind": "MD", "text": "Le moteur diesel " + "piston " * 3000})
        block, knowledge, _ = self.pr.context(p["id"], "Comment faire la tarte aux pommes ?", budget=2000)
        self.assertIn("liste d'ingrédients", block)
        self.assertEqual([k["name"] for k in knowledge], ["tarte.md"])

        class Engine:
            def tags(self):
                return ["m"]

            def chat(self, model, messages, **kw):
                self.messages = messages
                return "ok"
        e = Engine()
        cid = self.pr.new_chat(p["id"])
        reply(e, self.mem, cid, "Comment faire la tarte ?", "m", use_memory=False, skills_context=block, files=knowledge)
        self.assertIn("PROJET « Recettes »", e.messages[0]["content"])
        self.assertIn("4 pommes", e.messages[-1]["content"])

    def test_memoire_du_projet(self):
        p = self.pr.create({"name": "Mémoire"})
        cid = self.pr.new_chat(p["id"])
        for i in range(3):
            self.mem.add_exchange(cid, f"On choisit Python {i}", "D'accord.", {})
        self.assertTrue(self.pr.memory_due(p["id"]))

        class Engine:
            def chat(self, model, messages, **kw):
                assert "On choisit Python" in messages[1]["content"]
                return "Objectif : jeu. Décision : Python."
        got = self.pr.refresh_memory(p["id"], Engine(), "m")
        self.assertIn("Python", got["memory"])
        self.assertFalse(self.pr.memory_due(p["id"]))
        self.assertIn("Décision : Python", self.pr.context(p["id"], "x")[0])


class Echange(Base):
    def test_export_puis_import(self):
        p = self.pr.create({"name": "Export", "instructions": "Sois bref.", "settings": {"persona": "code"}})
        self.pr.add_file(p["id"], {"name": "notes.txt", "kind": "TXT", "text": "contenu important"})
        cid = self.pr.new_chat(p["id"])
        self.mem.add_exchange(cid, "question", "réponse", {"model": "m"})
        name, raw = self.pr.export(p["id"])
        self.assertTrue(name.endswith(".atlas-projet.zip"))
        q = self.pr.import_zip(raw)
        self.assertEqual(q["instructions"], "Sois bref.")
        self.assertEqual(q["settings"], {"persona": "code"})
        self.assertEqual([f["name"] for f in q["files"]], ["notes.txt"])
        self.assertEqual(len(q["chats"]), 1)
        self.assertEqual([m["content"] for m in self.mem.messages(q["chats"][0]["id"])], ["question", "réponse"])
        with self.assertRaises(ValueError):
            self.pr.import_zip(b"pas un zip")


if __name__ == "__main__":
    unittest.main()
