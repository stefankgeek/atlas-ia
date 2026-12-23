"""v0.31.0 : choix de l'IA selon la demande et « Travail à plusieurs ». Aucun modèle réel."""
import json
import unittest
from unittest.mock import patch

from atlas import interface
from atlas.collaboration import Team, program
from atlas.routeur import DOMAINS, LABELS, Router, detect
from tests.test_online import ServerBase

FREE = "huihui_ai/qwen3-abliterated:4b-v2-q4_K_M"
ROWS = [{"name": "qwen3:8b", "size": 5.2e9}, {"name": "qwen2.5-coder:7b", "size": 4.7e9}, {"name": "gemma3:12b-it", "size": 8.1e9},
        {"name": "qwen3-vl:4b-instruct", "size": 3.3e9}, {"name": "nomic-embed-text:latest", "size": 3e8}, {"name": FREE, "size": 2.5e9}]
HW = {"ram": 32, "ram_free": 24, "gpu": [], "gpu_other": [{"name": "RX", "vram": 16}], "cores": 8, "recommended": "qwen3:8b"}


class DetectTests(unittest.TestCase):
    def test_sujets(self):
        for text, domain in {
            "Écris un croquis Arduino qui fait clignoter une LED": "arduino", "Quelle largeur de piste pour mon PCB sous KiCad ?": "pcb",
            "Quelle résistance pour une LED de 20 mA en 12 volts ?": "electronique", "Écris une fonction Python qui trie une liste": "programmation",
            "Traduis en anglais : bonjour": "traduction", "Résous l'équation x² - 4 = 0": "maths", "Explique la photosynthèse": "sciences",
            "Quelles sont les dernières nouvelles sur Mars ?": "internet", "Vérifie ce code et trouve le bug": "verification",
            "Fais un planning pour organiser mon déménagement": "planification", "```\ndef f(x):\n  return x\n```\nqu'en penses-tu ?": "programmation",
            "Bonjour, comment vas-tu ?": "general", "Raconte une histoire de dragon": "general", "Quel est le meilleur film ?": "general",
            "J'ai mangé du python frit": "programmation"}.items():       # limite connue : les mots-clés ne comprennent pas la phrase
            with self.subTest(text):
                self.assertEqual(detect(text), domain)
        self.assertEqual(detect("De quoi ça parle ?", files=True), "documents")

    def test_mots_simples(self):
        self.assertEqual(detect("La Javanaise est une chanson"), "general")      # « java » n'est pas un morceau de mot
        self.assertTrue(set(DOMAINS) < set(LABELS))

    def test_programme_essayable(self):
        self.assertEqual(program("Voici :\n```python\nprint(sum(range(10)))\nprint('fini')\n```")[0], "python")
        for code in ("```python\nage = input('Ton âge ? ')\nprint(age, 'ans')\n```", "```html\n<h1>Bonjour tout le monde à tous</h1>\n```",
                     "```python\nprint('un programme complet')\n```\n```python\nprint('un second programme')\n```", "Aucun code."):
            self.assertIsNone(program(code))


class FakeEngine:
    def __init__(self, answers):
        import threading
        self.answers, self.calls, self.cancel_event, self.last_metrics, self.hidden = list(answers), [], threading.Event(), {}, []

    def resolve(self, name, ctx=0, predict=0):
        return name, 8192, predict, {}

    def chat(self, model, messages, **kw):
        self.calls.append((model, messages, kw))
        self.hidden.append(self.partial_hidden)
        return self.answers.pop(0)


class FakeRouter:
    def __init__(self, reviewer="relecteur"):
        self.name = reviewer

    def reviewer(self, author, domain):
        return self.name


BAD = "```python\nprint(1/0)\nprint('le programme est fini')\n```"
GOOD = "```python\nprint(1/1)\nprint('le programme est fini')\n```"
OK = json.dumps({"correct": True, "problemes": []})


class TeamTests(unittest.TestCase):
    def run_code(self, lang, code):
        return {"ok": "1/0" not in code, "log": "ZeroDivisionError" if "1/0" in code else "1.0"}

    def test_reponse_juste_gardee(self):
        t = Team(FakeEngine([OK]), FakeRouter())
        self.assertEqual(t.finish("Capitale ?", "Paris.", "auteur", "general"), "Paris.")
        r = t.report("general", "auteur")
        self.assertEqual((r["corrected"], r["alone"], [s["role"] for s in r["steps"]]), (False, False, ["Relecture"]))
        self.assertEqual(t.engine.hidden, [True])                  # l'avis en JSON ne s'affiche pas comme une réponse
        self.assertFalse(t.engine.partial_hidden)

    def test_programme_en_echec_corrige_puis_essaye(self):
        e = FakeEngine([OK, GOOD])
        t = Team(e, FakeRouter(), run=self.run_code)
        self.assertEqual(t.finish("Un programme", BAD, "auteur", "programmation"), GOOD)
        self.assertIn("ZeroDivisionError", e.calls[-1][1][-1]["content"])
        r = t.report("programmation", "auteur")
        self.assertEqual((r["corrected"], r["first"]), (True, BAD))
        self.assertEqual([s.get("ok") for s in r["steps"] if s["role"] == "Essai du programme"], [False, True])

    def test_correction_qui_casse_le_programme_refusee(self):
        t = Team(FakeEngine([json.dumps({"correct": False, "problemes": ["fausse remarque"]}), BAD]), FakeRouter(), run=self.run_code)
        self.assertEqual(t.finish("Un programme", GOOD, "auteur", "programmation"), GOOD)
        self.assertIn("cassait", " ".join(t.notes))

    def test_pannes_et_arret_gardent_la_reponse(self):
        self.assertEqual(Team(FakeEngine(["pas du json"]), FakeRouter()).finish("q", "réponse", "a", "general"), "réponse")
        self.assertEqual(Team(FakeEngine([]), FakeRouter()).finish("q", "réponse", "a", "general"), "réponse")

        def broken(lang, code):
            raise OSError("Docker absent")
        t = Team(FakeEngine([OK]), FakeRouter("auteur"), run=broken)
        self.assertEqual(t.finish("q", GOOD, "auteur", "programmation"), GOOD)
        self.assertIn("Docker absent", t.notes[0])
        self.assertTrue(t.report("programmation", "auteur")["alone"])
        stopped = Team(FakeEngine([OK]), FakeRouter())
        stopped.engine.cancel_event.set()
        self.assertEqual(stopped.finish("q", "réponse", "a", "general"), "réponse")
        self.assertEqual(stopped.engine.calls, [])

    def test_delai_du_bac_a_sable_n_accuse_pas_le_programme(self):
        t = Team(FakeEngine([OK]), FakeRouter(), run=lambda lang, code: {"ok": False, "log": "", "reason": "délai dépassé"})
        self.assertEqual(t.finish("q", GOOD, "auteur", "programmation"), GOOD)


class RouterTests(ServerBase):
    def setUp(self):
        super().setUp()
        e = self.state.engine
        self.loaded = []
        for name, value in {"model_items": lambda: ROWS, "installed_ollama": lambda: ROWS, "refresh_hardware": lambda force=False: HW, "loaded_names": lambda: self.loaded,
                            "ensure": lambda *a, **k: None, "capabilities": lambda m: ["completion"] + (["vision"] if "vl" in m else [])}.items():
            p = patch.object(e, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.router = self.state.router

    def test_specialiste_choisi_et_discussion_inchangee(self):
        self.assertEqual(self.router.route("Écris une fonction Python qui trie")["model"], "qwen2.5-coder:7b")
        self.assertEqual(self.router.route("Bonjour, ça va ?")["model"], "auto")
        self.assertEqual(self.router.route("et en plus rapide ?", previous={"domain": "programmation"})["model"], "qwen2.5-coder:7b")
        names = {n for _, n in self.router.ranking("traduction")}
        self.assertFalse(names & {FREE, "nomic-embed-text:latest", "qwen3-vl:4b-instruct"})

    def test_ia_trop_grosse_ecartee(self):
        with patch.dict(HW, {"ram_free": 6, "gpu_other": []}):
            self.assertNotIn("qwen2.5-coder:7b", [n for _, n in self.router.ranking("programmation")])

    def test_ordre_des_choix(self):
        interface.save(self.state.path, {"default_model": "gemma3:12b-it"})
        self.assertEqual(self.router.route("Écris une fonction Python qui trie")["model"], "auto")      # l'IA par défaut passe avant l'estimation
        self.assertEqual(self.state.engine.resolve("auto")[0], "gemma3:12b-it")
        self.post("/api/router", {"domain": "programmation", "model": "qwen3:8b"})
        self.assertEqual(self.router.route("Écris une fonction Python qui trie")["model"], "qwen3:8b")
        self.post("/api/router", {"enabled": False})
        self.assertEqual(self.router.route("Écris une fonction Python qui trie")["model"], "auto")

    def test_choix_refuses(self):
        self.post("/api/router", {"domain": "programmation", "model": FREE}, 400)
        self.post("/api/router", {"domain": "programmation", "model": "absente"}, 400)
        self.post("/api/router", {"domain": "inconnu", "model": "qwen3:8b"}, 400)
        self.post("/api/router", {"domain": "images", "model": "qwen3:8b"}, 400)
        view = self.post("/api/router", {"domain": "images", "model": "qwen3-vl:4b-instruct"})
        self.assertEqual(self.router.eyes(["qwen3-vl:4b-instruct"]), "qwen3-vl:4b-instruct")
        self.assertIsNone(self.router.eyes(["autre"]))
        self.assertEqual(len(view["domains"]), len(LABELS))

    def test_relecteur_different_et_assez_fort(self):
        self.assertNotEqual(self.router.reviewer("qwen2.5-coder:7b", "programmation"), "qwen2.5-coder:7b")
        with patch.object(self.state.engine, "model_items", lambda: [ROWS[0], {"name": "qwen3:0.6b", "size": 5e8}]):
            self.assertEqual(self.router.reviewer("qwen3:8b", "general"), "qwen3:8b")

    def test_chat_complet(self):
        used = []

        def chat(model, messages, **kw):
            used.append(model)
            system = messages[0]["content"]
            if "Tu prépares" in system:
                return "1. Trier"
            if "Tu relis" in system:
                return json.dumps({"correct": False, "problemes": ["Il manque l'exemple."]})
            if "Tu corriges" in system:
                return "Réponse corrigée avec son exemple complet, et bien plus longue."
            self.assertIn("1. Trier", system)
            return "Première réponse."
        with patch.object(self.state.engine, "chat", side_effect=chat):
            r = self.ask("Écris une fonction Python qui trie", model="auto", team=True, web_mode="off")
        self.assertTrue(r["answer"].startswith("Réponse corrigée"))
        m = r["metadata"]
        self.assertEqual((m["model"], m["routing"]["domain"], m["team"]["corrected"], m["team"]["first"]), ("qwen2.5-coder:7b", "programmation", True, "Première réponse."))
        self.assertEqual(used[1], "qwen2.5-coder:7b")
        self.assertNotEqual(used[2], "qwen2.5-coder:7b")
        self.assertEqual(self.state.memory.messages(self.chat)[-1]["content"], r["answer"])

    def test_choix_a_la_main_respecte(self):
        with patch.object(self.state.engine, "chat", return_value="Voilà."):
            r = self.ask("Écris une fonction Python qui trie", model="qwen3:8b", web_mode="off")
        self.assertEqual(r["metadata"]["model"], "qwen3:8b")
        self.assertNotIn("routing", r["metadata"])


if __name__ == "__main__":
    unittest.main()
