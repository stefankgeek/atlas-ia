"""v0.71.0 : ce qu'Atlas joint à une question, et consignes courtes pour une toute petite IA. Aucun vrai modèle."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas import comprehension, savoir
from atlas.assistant import SYSTEM, reply
from atlas.memory import Memory
from atlas.ollama import Engine
from atlas.skill_select import Selector
from atlas.skills import Library
from atlas.tableau_questions import QUESTIONS, prompt
from tests.test_online import ServerBase

SIMPLE = ("Combien font 48 × 37 ?", "Une voiture roule 3 heures et 30 minutes à 84 km/h. Quelle distance parcourt-elle, en kilomètres ?",
          "Accorde le participe passé de « cueillir » dans cette phrase : « Les fleurs que j'ai … sentent bon. »", "En Python, on écrit a = [1, 2], puis b = a, puis b.append(3). Que vaut len(a) ?",
          "Quelle est la capitale du Pérou ? Réponds seulement le nom, en une ligne.")


class NoiseTests(unittest.TestCase):
    """La façon de répondre (« termine par une ligne », « écris ») et les nombres ne sont pas un sujet."""
    def test_aucune_fiche_sans_rapport(self):
        for q in SIMPLE:
            for text in (q, prompt(q)):
                with self.subTest(text):
                    self.assertEqual([s["id"] for s in savoir.find(text)], [])
        for domain, q, *_ in QUESTIONS:
            if domain != "Électronique":
                with self.subTest(q):
                    self.assertEqual([s["id"] for s in savoir.find(prompt(q))], [])

    def test_les_bonnes_fiches_restent(self):
        for q, want in (("quelle résistance pour une LED rouge en 5 V", "conc-led-resistance"), ("ma PS5 fait un bip toutes les 30 secondes", "ps5-bip")):
            with self.subTest(q):
                self.assertIn(want, [s["id"] for s in savoir.find(prompt(q))])

    def test_aucun_skill_par_hasard(self):
        with tempfile.TemporaryDirectory() as d:
            select = Selector(d, Library(d)).select
            for q in SIMPLE:
                for text in (q, prompt(q)):
                    with self.subTest(text):
                        self.assertEqual(select(text), (None, []))
            self.assertEqual(select("Vérifie la sécurité de mon formulaire de connexion")[0]["name"], "security")
            self.assertEqual(select("Crée un jeu de serpent en javascript")[0]["name"], "game-engineer")


class TinyTests(unittest.TestCase):
    def test_taille(self):
        rows = [{"name": "a", "size": 8e8, "details": {"parameter_size": "999.89M"}}, {"name": "b", "size": 1.4e9, "details": {"parameter_size": "2.0B"}},
                {"name": "c", "size": 1.3e9, "details": {"parameter_size": "1.2B"}}, {"name": "d", "size": 5e8}, {"name": "e", "size": 5e9}, {"name": "f", "size": 0}]
        with tempfile.TemporaryDirectory() as d, patch.object(Engine, "model_items", return_value=rows):
            engine = Engine(Path(d))
            self.assertEqual([n for n in "abcdefz" if engine.tiny(n)], ["a", "c", "d"])

    def system(self, text, **kw):
        seen = {}

        class Fake:
            last_metrics = {}
            def tags(self):
                return ["m"]
            def chat(self, model, messages, **_):
                seen.update(system=messages[0]["content"], user=messages[-1]["content"])
                return "ok"
        with tempfile.TemporaryDirectory() as d:
            memory = Memory(Path(d) / "a.sqlite3")
            reply(Fake(), memory, memory.new_chat(), text, "m", **kw)
        return seen["system"], seen["user"]

    def test_consignes_courtes(self):
        self.assertEqual(self.system("Combien font 48 × 37 ?", tiny=True), (comprehension.SHORT, "Combien font 48 × 37 ?"))
        self.assertIn("Nous sommes le 20", self.system("Quelle est la date aujourd'hui ?", tiny=True)[0])
        self.assertIn("```fichier:", self.system("Fais-moi un PDF de cette recette", tiny=True)[0])
        self.assertIn("Tu réponds en vers.", self.system("Bonjour", tiny=True, skills_context="Tu réponds en vers.")[0])     # ce que la personne a choisi reste
        user = self.system("Que vaut R1 ?", tiny=True, knowledge=("FICHES : R1 vaut 10 ohms.", {}))[1]
        self.assertTrue(user.rstrip().endswith("Que vaut R1 ?"))                    # la question revient après les documents

    def test_les_autres_gardent_tout(self):
        system = self.system("Combien font 48 × 37 ?")[0]
        self.assertTrue(system.startswith(SYSTEM))
        self.assertIn(comprehension.METHOD, system)


class ServerTests(ServerBase):
    def test_pas_de_skill_choisi_seul(self):
        seen = []
        ask = lambda **kw: self.post("/api/chat", {"chat": self.state.memory.new_chat(), "message": "Vérifie la sécurité de mon formulaire de connexion", "model": "m", **kw})
        def chat(model, messages, **_):
            seen.append(messages[0]["content"])
            return "ok"
        rows = [{"name": "m", "size": 8e8, "details": {"parameter_size": "999.89M"}}]
        with patch.object(self.state.engine, "chat", chat), patch.object(self.state.engine, "model_items", lambda: rows):
            ask()
            ask(agent="builtin:agent:security")
        self.assertNotIn("RÔLE ACTIF", seen[0])
        self.assertIn("RÔLE ACTIF", seen[1])


if __name__ == "__main__":
    unittest.main()
