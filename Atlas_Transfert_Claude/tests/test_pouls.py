"""v0.86.0 : une fenêtre figée est remarquée une seule fois, et un silence normal ne l'est pas."""
import unittest

from atlas import pouls


class PulseTests(unittest.TestCase):
    def setUp(self):
        self.t, self.said = 0.0, []
        self.p = pouls.Pulse(lambda kind, text: self.said.append((kind, text)), lambda: self.t)

    def beat(self, seen=True, **more):
        self.p.beat({"id": "a", "seen": seen, **more})

    def wait(self, seconds):
        for _ in range(0, seconds, pouls.TICK):
            self.t += pouls.TICK
            self.p.look()

    def test_figee_puis_revenue(self):
        self.beat(drawn=True, quality="max", points=243000, gpu=1800)
        self.wait(10)
        self.assertEqual(self.said, [])
        self.wait(60)
        self.assertEqual(len(self.said), 1)
        self.assertEqual(self.said[0][0], "erreur")
        for part in ("« Maximale »", "243 000 points", "1800 ms"):
            self.assertIn(part, self.said[0][1])
        self.beat()
        self.assertIn("répond de nouveau, après 70 secondes", self.said[1][1])

    def test_cachee_ou_fermee(self):
        self.beat()
        self.beat(seen=False)
        self.wait(120)
        self.assertEqual(self.said, [])

    def test_veille_du_pc(self):
        self.beat()
        self.t += 3600
        self.p.look()
        self.wait(10)
        self.assertEqual(self.said, [])

    def test_valeurs_recues(self):
        self.beat(drawn=True, quality="<b>", points="x", gpu=float("nan"))
        self.wait(20)
        self.assertNotIn("<b>", self.said[0][1])
        for i in range(30):
            self.p.beat({"id": str(i), "seen": True})
        self.assertEqual(len(self.p.pages), pouls.PAGES)


if __name__ == "__main__":
    unittest.main()
