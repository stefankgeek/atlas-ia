"""Tests v0.63.0 : ce que l'IA reçoit pour comprendre une demande, et la page « Ses progrès »."""
import json
import tempfile
import unittest
from pathlib import Path

from atlas import comprehension as c
from atlas import hub, progres, resources
from atlas.assistant import reply
from atlas.memory import Memory
from atlas.skill_select import Selector
from atlas.skills import Library

CARD = {"ram": 32, "ram_free": 24, "gpu": [], "gpu_other": [{"vram": 16.0}]}


class Eng:
    """Garde ce que l'IA reçoit."""
    hw, last_thinking, think_note = {}, "", ""

    def tags(self):
        return ["qwen3:14b"]

    def chat(self, model, messages, think=False, **kw):
        self.messages, self.think = messages, think
        return "ok"


class RulesTests(unittest.TestCase):
    def test_questions_sur_atlas(self):
        for text in ("comment je te donne les autorisation", "comment donner a atlas l acces a un repertoire du pc ?", "explique moi a quoi serve les onglet et option de atlas", "es tu une IA local ?"):
            self.assertTrue(c.about_atlas(text), text)
        for text in ("fais clignoter 2 led comme un passage a niveau", "quelle est la capitale de l'Italie ?", "montre-moi les montagnes de l'Atlas geographique"):
            self.assertFalse(c.about_atlas(text), text)
        block, sheets = c.atlas_context("comment donner a atlas l acces a un repertoire du pc ?")
        self.assertTrue(sheets)
        self.assertLessEqual(len(block), 6900)
        self.assertIn("une IA locale", block)

    def test_reponse_a_cote(self):
        for text in ("non ce n est pas ce que je demande", "tu n'as rien compris", "c'est faux", "hors sujet"):
            self.assertTrue(c.missed(text), text)
        for text in ("non merci", "bonjour", "non, c'est bon", "Pourquoi le ciel est bleu ?"):
            self.assertFalse(c.missed(text), text)

    def test_reflexion_seulement_si_utile(self):
        self.assertTrue(c.hard("pourquoi mon code ne marche pas avec ce capteur ?"))
        self.assertTrue(c.hard("le deuxième", after_miss=True))
        self.assertFalse(c.hard("bonjour"))
        self.assertFalse(c.hard("quelle heure est-il"))

    def test_relit_le_code_en_entier(self):
        code = "```cpp\n" + "digitalWrite(2, HIGH);\n" * 250 + "FIN_DU_CODE\n```"
        start, kept = c.recall([{"role": "user", "content": "un clignotant"}, {"role": "assistant", "content": code}], 24000)
        self.assertEqual((start, kept[-1]["content"]), ("", code))
        long = [{"role": "user" if i % 2 == 0 else "assistant", "content": f"message {i} " + "mot " * 400} for i in range(40)]
        start, kept = c.recall(long, 9000)
        self.assertIn("message 0", start)                       # le but de départ n'est jamais perdu
        self.assertLessEqual(len(start) + sum(len(k["content"]) for k in kept), 9200)
        self.assertEqual(kept[0]["role"], "user")

    def test_carnet_sans_texte(self):
        with tempfile.TemporaryDirectory() as d:
            c.Journal(d).add(réponses=1, à_côté=True)
            again = c.Journal(d)
            again.add(réponses=1)
            self.assertEqual((again.view()[0]["réponses"], again.view()[0]["à_côté"]), (2, 1))
            row = next(iter(json.loads((Path(d) / "comprehension.json").read_text(encoding="utf-8")).values()))
            self.assertTrue(all(isinstance(v, int) for v in row.values()))


class ReplyTests(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.m = Memory(Path(self.t.name) / "a.sqlite3")
        self.chat, self.e = self.m.new_chat(), Eng()

    def tearDown(self):
        self.t.cleanup()

    def ask(self, text, **kw):
        return reply(self.e, self.m, self.chat, text, "qwen3:14b", **kw)

    def test_consigne_et_reflexion(self):
        self.ask("Pourquoi mon programme plante-t-il au démarrage ?", auto_think=True)
        self.assertTrue(self.e.think)
        self.assertIn("MÉTHODE DE RÉPONSE", self.e.messages[0]["content"])
        self.ask("bonjour", auto_think=True)
        self.assertFalse(self.e.think)
        self.ask("Pourquoi mon programme plante-t-il au démarrage ?")
        self.assertFalse(self.e.think)                          # case décochée : jamais d'office

    def test_apres_une_reponse_a_cote(self):
        self.m.add_exchange(self.chat, "quelle resistance pour une led rouge en 5v ?", "Une LED rouge a une tension de 2 V.", {})
        self.ask("non ce n est pas ce que je demande", auto_think=True)
        text = "\n".join(m["content"] for m in self.e.messages)
        self.assertIn("N'ALLAIT PAS", text)
        self.assertIn("quelle resistance pour une led", text)
        self.assertTrue(self.e.think)

    def test_skills_sans_rapport_ecartes(self):
        folder = Path(self.t.name)
        for name, about in (("creer-skill-orion", "Crée un skill complet, puissant et modulable avec le framework ORION, en utilisant les données fournies comme base."),
                            ("donne-informations-fastmp", "donne des informations sur FastMP en utilisant les documents fournis, quand l'utilisateur demande des détails sur FastMP")):
            (folder / "skills" / name).mkdir(parents=True)
            (folder / "skills" / name / "SKILL.md").write_text(f'---\nname: "{name}"\ndescription: "{about}"\n---\n\ncorps', encoding="utf-8")
        (folder / "skills_state.json").write_text(json.dumps({"enabled": {"user:skill:creer-skill-orion": True, "user:skill:donne-informations-fastmp": True}, "starter_applied": []}))
        selector = Selector(folder, Library(folder))
        for text in ("comment je te donne les autorisation", "comment donner a atlas l acces a un repertoire du pc ?"):
            self.assertEqual(selector.select(text)[1], [], text)
        self.assertEqual([s["name"] for s in selector.select("donne moi des informations sur FastMP")[1]], ["donne-informations-fastmp"])


class HardwareTests(unittest.TestCase):
    """Rien ne dépend d'un modèle de carte : seules les tailles comptent."""
    def test_contexte_selon_la_place(self):
        self.assertEqual(resources.model_profile(CARD, 9.3)["ctx"], 16384)
        self.assertEqual(resources.model_profile({**CARD, "kv8": True}, 9.3)["ctx"], 32768)
        self.assertEqual(resources.context_for(8, 9.3), 0)
        for free in (7.4, 20.6):        # v0.63.1 : la mémoire vive du moment ne fait plus retomber à 4096
            self.assertEqual(resources.model_profile({**CARD, "ram_free": free}, 12.0)["ctx"], 8192)

    def test_bits(self):
        self.assertIsNone(hub.better_bits(CARD, 9.3, "Q4_K_M"))                  # 5 bits raccourciraient la discussion relue
        self.assertEqual(hub.better_bits({**CARD, "gpu_other": [{"vram": 24.0}]}, 9.3, "Q4_K_M")[:2], (4, 5))
        self.assertEqual(hub.better_bits({**CARD, "gpu_other": [{"vram": 48.0}]}, 9.3, "Q4_K_M")[:2], (4, 8))
        self.assertIsNone(hub.better_bits({"ram": 32, "gpu": []}, 9.3, "Q4_K_M"))
        row = lambda q, m: {"quant": q, "mem": m, "blocked": ""}
        rows = [row("Q2_K", 11), row("Q3_K_M", 13), row("Q4_K_M", 18.6), row("Q5_K_M", 22)]
        self.assertEqual(hub.choose_variant(rows, CARD, "performance")["quant"], "Q3_K_M")
        self.assertEqual(hub.choose_variant(rows, CARD, "performance", moe=True)["quant"], "Q4_K_M")
        self.assertEqual(hub.choose_variant([row("Q6_K", 5), row("Q8_0", 6.5)], CARD, "performance")["quant"], "Q8_0")
        self.assertEqual(hub.choose_variant([row("Q6_K", 9), row("Q8_0", 12)], CARD, "performance")["quant"], "Q6_K")

    def test_paliers(self):
        training = {"eligible": True, "base": "atlas-dense:14b", "reasons": [], "estimated_minutes": 90}
        rows = {r["nom"]: r for r in progres.levels(CARD, 1, ("atlas-dense:14b", 9.3, "Q4_K_M"), training)["lignes"]}
        self.assertTrue(rows["Entraîner atlas-dense:14b"]["actif"])
        self.assertIn("90 minutes", rows["Entraîner atlas-dense:14b"]["détail"])
        self.assertIn("16 384", rows["Longueur de discussion relue"]["détail"])
        self.assertFalse(rows["Entraîner sur une machine NVIDIA reliée"]["actif"])
        self.assertTrue(progres.levels({}, 0)["lignes"])


if __name__ == "__main__":
    unittest.main()
