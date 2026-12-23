"""v0.9.2 : mémoire personnelle et styles de réponse."""
import json
import tempfile
import unittest
from pathlib import Path

from atlas.memory import Memory
from atlas.personal import PersonalMemory, STYLES


class FakeEngine:
    def __init__(self, answer):
        self.answer, self.calls = answer, []

    def chat(self, model, messages, **kw):
        self.calls.append((messages, kw)); return self.answer


class Personal(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.m = Memory(Path(self.tmp.name) / "a.db"); self.p = PersonalMemory(self.m)

    def tearDown(self):
        self.tmp.cleanup()

    def test_ajout_doublon_et_secrets(self):
        a = self.p.add("L'utilisateur code en Python.")
        self.assertEqual(self.p.add("l'utilisateur  code en python"), a)   # doublon reconnu
        self.assertEqual(len(self.p.list()), 1)
        for secret in ("Mon mot de passe est azerty", "Clé sk-abcdefghijklmnop", "Carte 4970 1012 3456 7890"):
            with self.assertRaises(ValueError):
                self.p.add(secret)
        self.p.update(a, "L'utilisateur code en Rust.")
        self.assertEqual(self.p.list()[0]["text"], "L'utilisateur code en Rust.")
        self.assertEqual(self.p.delete(everything=True), 1)

    def test_commande_retiens(self):
        self.assertEqual(self.p.remember_command("Retiens que je travaille sous Windows 11."), "L'utilisateur travaille sous Windows 11")
        self.assertEqual(self.p.remember_command("Atlas, souviens-toi que mon chien s'appelle Rex"), "Son chien s'appelle Rex")
        self.assertIsNone(self.p.remember_command("Que retiens-tu de ce texte ?"))
        self.assertIsNone(self.p.remember_command("Retiens que mon mot de passe est 1234"))
        self.assertEqual(len(self.p.list()), 2)

    def test_contexte_et_styles(self):
        self.assertEqual(self.p.context(), "")
        self.p.add("L'utilisateur s'appelle Camille.")
        self.assertIn("Camille", self.p.context())
        self.p.configure({"style": "concis"})
        self.assertIn("concis", self.p.context())
        self.p.configure({"enabled": False})
        self.assertNotIn("Camille", self.p.context())   # désactivée : plus de souvenirs, le style reste
        self.assertIn("concis", self.p.context())
        self.p.configure({"style": "perso", "custom_style": "Tutoie-moi."})
        self.assertIn("Tutoie-moi.", self.p.context())
        with self.assertRaises(ValueError):
            self.p.configure({"style": "inconnu"})
        self.assertEqual(set(STYLES), {"normal", "concis", "detaille", "pedagogue", "formel"})

    def test_apprentissage(self):
        c = self.m.new_chat()
        for i in range(4):
            self.m.add_exchange(c, f"question {i}", "réponse", {})
        self.assertTrue(self.p.learn_due())
        eng = FakeEngine(json.dumps({"souvenirs": ["L'utilisateur prépare un jeu Godot.", "Mot de passe : 1234", "L'utilisateur prépare un jeu Godot."]}))
        added = self.p.learn(eng, "llama3:8b")
        self.assertEqual(added, ["L'utilisateur prépare un jeu Godot."])
        self.assertTrue(eng.calls[0][1]["json_mode"])
        self.assertFalse(self.p.learn_due())   # remis à zéro après la relecture
        self.assertEqual(self.p.learn(FakeEngine("pas du json"), "m"), [])
        self.p.configure({"auto": False})
        for i in range(5):
            self.m.add_exchange(c, "q", "r", {})
        self.assertFalse(self.p.learn_due())


if __name__ == "__main__":
    unittest.main()
