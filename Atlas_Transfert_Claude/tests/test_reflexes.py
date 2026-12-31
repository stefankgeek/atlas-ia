"""v0.36.0 : les réseaux créés par Atlas à partir de son usage."""
import random
import tempfile
import unittest
from unittest.mock import patch

import test_plus
from atlas.reflexes import ESSAI, Net, Reflexes, surely_better, train, score

TOPICS = {"cuisine": "recette four gâteau farine beurre cuisson plat sauce", "voyage": "avion hôtel valise train billet plage musée carte", "jardin": "plante arrosage terre graine tomate rosier haie pelouse"}


def phrase(r, topic):
    return " ".join(r.sample(TOPICS[topic].split(), 3) + r.sample("demain petit grand maison question aider comment chose".split(), 2))


class ReflexTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.notes = []
        self.r = Reflexes(self.tmp.name, notify=lambda *a, **k: self.notes.append(a))
        self.rand = random.Random(4)

    def tearDown(self):
        self.tmp.cleanup()

    def feed(self, n, usual=lambda t: "cuisine", noise=0.0):
        for _ in range(n):
            t = self.rand.choice(list(TOPICS))
            truth = self.rand.choice(list(TOPICS)) if self.rand.random() < noise else t
            self.r.add("sujet", self.r.features(phrase(self.rand, t)), truth, usual(truth))

    def test_cycle_complet(self):
        r = self.r
        self.feed(40)
        self.assertIsNone(r.due())
        self.feed(60)
        self.assertEqual(r.due(), "sujet")
        self.assertTrue(r.improve("sujet"), r.status())
        x = r.features("recette de gâteau avec farine et beurre")
        self.assertIsNone(r.predict("sujet", x))                    # à l'essai : il ne décide rien
        with self.assertRaises(ValueError):
            r.adopt("sujet")
        self.assertIsNone(r.due())
        self.feed(ESSAI)
        self.assertTrue(self.notes)
        self.assertIsNone(r.predict("sujet", x))                    # prêt, mais sans accord
        r.adopt("sujet")
        self.assertEqual(r.predict("sujet", x), "cuisine")
        again = Reflexes(self.tmp.name)                             # relu depuis le disque
        self.assertEqual(again.predict("sujet", x), "cuisine")
        r.revert("sujet")
        self.assertIsNone(r.predict("sujet", x))

    def test_methode_habituelle_deja_bonne(self):
        self.feed(120, usual=lambda t: t)
        self.assertFalse(self.r.improve("sujet"))
        self.assertEqual(self.r.status()["tasks"][0]["history"][0]["event"], "refusé")

    def test_hasard_refuse(self):
        self.feed(160, usual=lambda t: "cuisine", noise=1.0)
        self.assertFalse(self.r.improve("sujet"))

    def test_retire_s_il_devient_mauvais(self):
        self.feed(100)
        self.r.improve("sujet")
        self.feed(ESSAI)
        self.r.adopt("sujet")
        for _ in range(40):                                        # l'usage a changé : les mots ne veulent plus dire la même chose
            self.r.add("sujet", self.r.features(phrase(self.rand, "voyage")), "jardin", "jardin")
        self.assertEqual(self.r.state["tasks"]["sujet"]["active"], 0)

    def test_agrandir_ne_change_rien(self):
        rows = [{"x": self.r.features(phrase(self.rand, t)), "y": t} for t in list(TOPICS) * 20]
        net = train(Net(sorted(TOPICS), 8), rows, epochs=8)
        big = net.widen(8)
        self.assertGreater(big.size, net.size)
        for r in rows:
            for a, b in zip(net.forward(r["x"])[0], big.forward(r["x"])[0]):
                self.assertAlmostEqual(a, b, places=12)
        self.assertGreater(score(train(big, rows, epochs=8), rows), 0.95)

    def test_aucune_phrase_gardee(self):
        self.r.add("sujet", self.r.features("Mon mot secret est abracadabra"), "voyage", "cuisine")
        for f in self.r.dir.iterdir():
            self.assertNotIn("abracadabra", f.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as other:
            self.assertNotEqual(Reflexes(other).features("Mon mot secret est abracadabra"), self.r.features("Mon mot secret est abracadabra"))

    def test_recolte_coupee_et_oubli(self):
        self.feed(5)
        self.r.configure({"learn": False})
        self.feed(5)
        self.assertEqual(len(self.r.data["sujet"]), 5)
        self.r.forget("sujet")
        self.assertFalse(list(self.r.dir.glob("sujet*")))

    def test_travail_approuve(self):
        run = {"id": "a", "goal": "Ranger les factures", "rights": ["dossier"], "steps": [{"tool": t, "state": "faite"} for t in ("lister", "lire_fichier", "deplacer")]}
        self.r.learn_run(run)
        self.assertEqual([(x["y"], x["u"]) for x in self.r.data["outil"]], [("lister", ""), ("lire_fichier", ""), ("deplacer", "")])
        self.r.learn_run({**run, "id": "b"})
        self.assertEqual(self.r.data["outil"][-1]["u"], "deplacer")

    def test_hasard(self):
        self.assertTrue(surely_better(8, 1))
        self.assertFalse(surely_better(3, 2))
        self.assertFalse(surely_better(0, 0))


class GrowTests(test_plus.Base):
    def test_annonce_dans_le_journal(self):
        """v0.81.0 : le mot « evolution » n'existe pas dans le journal ; aucun réflexe ne pouvait s'entraîner dans Atlas."""
        r = self.state.plus.reflexes
        with patch.object(r, "due", return_value="sujet"), patch.object(r, "improve") as improve:
            self.assertEqual(self.state.plus.grow(), "sujet")
        improve.assert_called_once_with("sujet")


if __name__ == "__main__":
    unittest.main()
