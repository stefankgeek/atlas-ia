"""Cas réel : « tu as énormément simplifié le code », réponse en chinois et projet oublié. Faux moteur, aucun réseau."""
import tempfile
import unittest
from pathlib import Path

from atlas import assistant, reprise
from atlas.files import context_block
from atlas.memory import Memory
from atlas.uncensored import LEVELS

ASKED = "il y a une enorme difference entre ce qui existe dans Nova et ce que tu a proposé , je trouve que tu as simplifier enormement le code non ?"
CHINESE = "我理解你对代码简化感到惊讶。确实，我提出的代码比NOVA现有的代码要简单得多。不过，这种简化有它的优势。"
MODEL = "huihui_ai/qwen3-abliterated:14b-v2-q4_K_M"
NOVA = {"id": "a" * 16, "name": "NOVA.zip", "kind": "Archive", "chars": 60, "text": "function NOVA.registerItem(name, data)\n  NOVA.items[name] = data\nend"}


class Engine:
    last_thinking, last_tool_calls, think_note, tools_note = "", [], "", ""

    def __init__(self, *answers):
        self.answers, self.calls, self.last_metrics = list(answers), [], {}

    def tags(self):
        return [MODEL]

    def chat(self, model, messages, **options):
        self.calls.append([dict(m) for m in messages])
        return self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]


class Reponse(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.memory = Memory(Path(tmp.name) / "a.sqlite3")
        self.chat = self.memory.new_chat()

    def ask(self, text, *answers, **options):
        engine = Engine(*answers)
        out, meta = assistant.reply(engine, self.memory, self.chat, text, MODEL, **options)
        return out, meta, engine.calls

    def start(self, answer="Voici : NOVA.addItem()"):
        self.memory.add_exchange(self.chat, "améliore mon projet NOVA", answer, {}, [{k: NOVA[k] for k in ("id", "name", "kind")}])

    def test_le_cas_reel(self):
        self.start()
        out, meta, calls = self.ask(ASKED, CHINESE, "Oui, j'ai perdu weight et stack.", files=[NOVA])
        self.assertEqual(out, "Oui, j'ai perdu weight et stack.")
        self.assertEqual(len(calls), 2)
        self.assertIn("TROP SIMPLIFIÉ", calls[0][0]["content"])
        self.assertNotIn("L'ORIGINAL N'EST PAS", calls[0][0]["content"])
        self.assertIn("NOVA.registerItem", calls[0][-1]["content"])
        self.assertTrue(calls[0][-1]["content"].endswith(reprise.REMINDER))
        self.assertIn("LANGUE", calls[1][0]["content"])
        self.assertTrue(meta["misread"])

    def test_non_censure_recoit_les_memes_consignes(self):
        self.start()
        seen = {}
        for level in LEVELS:
            _, _, calls = self.ask(ASKED, CHINESE, "Oui.", files=[NOVA], level=level)
            self.assertEqual(len(calls), 2, level)
            seen[level] = [m["content"].replace(LEVELS[level], "<niveau>") for m in calls[0]]
            self.assertIn("<niveau>", seen[level][0], level)
        self.assertEqual(seen["normal"], seen["libre"])
        self.assertEqual(seen["normal"], seen["extreme"])

    def test_sans_original_il_le_demande(self):
        self.start()
        _, _, calls = self.ask(ASKED, "D'accord.")
        self.assertIn("L'ORIGINAL N'EST PAS DANS CETTE DISCUSSION", calls[0][0]["content"])

    def test_deux_echecs_sont_signales(self):
        out, meta, calls = self.ask(ASKED, CHINESE)
        self.assertEqual((out, len(calls)), (CHINESE, 2))
        self.assertIn("autre langue", " ".join(meta["warnings"]))

    def test_ancienne_reponse_en_chinois_plus_relue(self):
        self.start(CHINESE)
        _, _, calls = self.ask("continue le projet", "Suite.")
        self.assertFalse(any(reprise.FOREIGN.search(m["content"]) for m in calls[0]))

    def test_une_autre_langue_demandee_reste_possible(self):
        for text in ("traduis bonjour en chinois", "Écris-moi un poème en japonais", "que veut dire 你好 ?"):
            out, _, calls = self.ask(text, CHINESE)
            self.assertEqual((out, len(calls)), (CHINESE, 1), text)


class Fichiers(unittest.TestCase):
    HISTORY = [{"role": "user", "content": "améliore NOVA", "metadata": {"files": [{"id": "a" * 16, "name": "NOVA.zip", "kind": "Archive"}, {"id": "b" * 16, "name": "p.png", "kind": "Image"}]}},
               {"role": "assistant", "content": "Voici.", "metadata": {}}]

    def test_repris_quand_on_en_parle(self):
        for text in (ASKED, "et dans NOVA, comment sont gérés les objets ?", "corrige le code", "pourquoi ?", "non, ce n'est pas ce que je demande"):
            self.assertEqual(reprise.joined_before(text, self.HISTORY), ["a" * 16], text)

    def test_pas_repris_sinon(self):
        for text in ("quelle est la capitale de l'Italie ?", "donne-moi une recette de crêpes"):
            self.assertEqual(reprise.joined_before(text, self.HISTORY), [], text)
        self.assertEqual(reprise.joined_before(ASKED, [{"role": "user", "content": "a", "metadata": {}}]), [])

    def test_place_partagee(self):
        self.assertEqual(reprise.shares([100, 50000], 10000), [100, 9900])
        self.assertEqual(sum(reprise.shares([9000, 9000, 9000], 9000)), 9000)

    def test_passage_utile_d_un_gros_fichier(self):
        filler = "".join(f"function outil{i}(x)\n  return x + {i}\nend\n\n" for i in range(1500))
        text = filler + "function inventaire(joueur)\n  return joueur.poids_maximum\nend\n\n" + filler
        shown = reprise.passages(text, 8000, "poids maximum de l'inventaire du joueur")
        self.assertLessEqual(len(shown), 8000)
        self.assertIn("joueur.poids_maximum", shown)
        self.assertIn("PLAN DU FICHIER ENTIER", shown)
        self.assertIn("non montré", shown)
        block, notes = context_block([{"name": "a.lua", "kind": "Code", "chars": len(text), "text": text}], 8000, "inventaire")
        self.assertIn("tu n'as pas lu tout ce fichier", block)
        self.assertEqual(len(notes), 1)


class Regles(unittest.TestCase):
    def test_trop_simplifie(self):
        for text in (ASKED, "ton script est trop simple", "ta version est beaucoup moins complète que le projet", "tu as supprimé des fonctions du code"):
            self.assertTrue(reprise.too_simple(text), text)
        for text in ("explique simplement ce code", "simplifie ce script", "il fait très simple dehors", "j'ai perdu mon fichier"):
            self.assertFalse(reprise.too_simple(text), text)

    def test_langue(self):
        self.assertTrue(reprise.foreign(CHINESE))
        self.assertFalse(reprise.foreign("Le mot 你好 veut dire bonjour, on le prononce ni hao, et il sert à saluer une personne."))
        self.assertFalse(reprise.foreign("Voici :\n```python\nprint('你好你好你好你好你好')\n```"))
        self.assertFalse(reprise.wants_french("what is the weather like"))


if __name__ == "__main__":
    unittest.main()
