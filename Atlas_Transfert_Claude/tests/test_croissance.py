"""Tests v0.63.0 : les petits réseaux grandissent vraiment, s'inventent des exercices et se règlent seuls."""
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas import progres
from atlas.evolutive import inventer, machines, reglage, tasks_data
from atlas.evolutive.dnge import grown_name, neurons
from atlas.evolutive.store import Store

try:
    import torch
    torch.set_num_threads(2)
    TORCH = True
except ImportError:
    TORCH = False


class Base(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.dir = Path(self.t.name)
        self.s = Store(self.dir / "e.sqlite3")

    def tearDown(self):
        self.t.cleanup()


class LogicTests(Base):
    def test_exercices_inventes(self):
        for _ in range(inventer.OPEN):
            self.assertTrue(inventer.invent(self.s, lambda n: 0.1))
        self.assertIsNone(inventer.next_one(self.s, lambda n: 0.1))             # assez d'exercices pas encore maîtrisés : on les travaille d'abord
        self.assertTrue(inventer.next_one(self.s, lambda n: 1.0))
        self.assertIn(inventer.load(self.s)[0], tasks_data.names(self.s))
        for matter in inventer.MATTERS:
            for level in (1, 2, 4):
                task = inventer.build(matter, level)
                self.assertEqual(task["train"][:5], inventer.build(matter, level)["train"][:5])         # les mêmes sur toutes les machines
                seen = {bytes(x) if not isinstance(x, str) else x for x, *_ in task["train"]}
                self.assertFalse(seen & {bytes(x) if not isinstance(x, str) else x for x, *_ in task["sealed"]}, matter)      # l'examen ne sert jamais à apprendre

    def test_compte_des_neurones(self):
        layers = [{"op": "embed_octets", "dim": 8}, {"op": "aplatir"}, {"op": "dense", "dim": 32}, {"op": "résiduel", "corps": [{"op": "dense", "dim": 16}]}]
        self.assertEqual(neurons(layers), 48)
        name = "mlp"
        for step in ("+large", "+bloc", "+large", "+bloc"):
            name = grown_name({"nom": name}, step)
        self.assertLess(len(name), 25)

    def test_machines_attendent_assez_de_mesures(self):
        self.assertFalse(machines.ready(self.s))
        for i in range(machines.MIN_RUNS):
            machines.record(self.s, "reseau", {"plan": {"pas": 400}}, "pc-a" if i % 2 else "pc-b", 2 if i % 2 else 40)
        self.assertTrue(machines.ready(self.s))
        self.assertEqual(machines.handicap({}, "pc-a", "reseau", {}), 0)        # sans réseau, la règle simple décide

    def test_reglage_refait_si_le_materiel_change(self):
        self.assertTrue(reglage.due(self.s))
        with patch.object(reglage, "signature", return_value="ma carte"):       # la vraie signature demande PyTorch
            self.s.set_meta("réglage", {"ts": time.time(), "matériel": reglage.signature(), "threads": 2})
            self.assertFalse(reglage.due(self.s))
        with patch.object(reglage, "signature", return_value="une carte de plus"):
            self.assertTrue(reglage.due(self.s))

    def test_progres_mesures(self):
        spec = lambda n: json.dumps({"couches": [{"op": "dense", "dim": n}]})
        for i, (state, n, score) in enumerate((("archivé", 32, .4), ("rejeté", 512, .99), ("actif", 64, .9))):
            self.s.execute("INSERT INTO networks(name,domain,version,spec,hash,path,params,state,origin,metrics,created) VALUES(?,?,?,?,?,?,?,?,?,?,?)", (f"r{i}", "addition", i + 1, spec(n), str(i), "", n * 10, state, "mini-datacenter", json.dumps({"test_scellé": score, "machines": ["PC-salon", "ce PC"]}), 1000 + i))
        row = progres.networks(self.s)[0]
        self.assertEqual((row["avant"], row["après"], row["neurones_avant"], row["neurones"], row["étapes"], row["machine"]), (.4, .9, 32, 64, 2, "PC-salon, ce PC"))


@unittest.skipUnless(TORCH, "PyTorch absent")
class GrowthTests(Base):
    def setUp(self):
        super().setUp()
        from atlas.evolutive.dnge import DNGE
        self.dnge = DNGE(self.s, self.dir)

    def test_chaque_modele_peut_grandir(self):
        """La panne d'avant : la croissance ne trouvait aucune couche à élargir, sauf dans un seul modèle de départ."""
        from atlas.evolutive.dnge import templates
        task = tasks_data.get("addition")
        x = torch.randint(0, 256, (8, 8))
        for k, spec in enumerate(templates(task)):
            model, spec, _ = self.dnge.train(spec, task, steps=5)
            before = neurons(spec["couches"])
            for how in ("widen", "deepen") if self.dnge._top_dense(spec) else ("deepen",):          # un réseau récurrent gagne des blocs
                new, new_spec, detail = getattr(self.dnge, how)(model, spec)
                model.eval(), new.eval()
                self.assertGreater(neurons(new_spec["couches"]), before, (k, how))
                self.assertGreater(detail["neurones"], 0)
                self.assertLess(float((model(x) - new(x)).abs().max().detach()), 2e-2, (k, how))              # grandir ne fait rien oublier

    def test_croissance_notee(self):
        r = self.dnge.create_for("addition", steps=150)
        self.dnge.activate(r["id"], "test")
        g = self.dnge.grow("addition", "élargir", steps=60)
        last = json.loads(self.s.one("SELECT metrics FROM networks ORDER BY id DESC LIMIT 1")["metrics"])
        self.assertGreater(last["neurones_ajoutés"], 0)
        self.assertIn("avant", last)
        self.assertEqual(self.dnge.active("addition")["id"] != r["id"], g["accepted"])


if __name__ == "__main__":
    unittest.main()
