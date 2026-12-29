"""Entraînements modulaires et budget : vraie file et calcul CPU, plus orchestration isolée."""
import re
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from atlas.background import Stopped
from atlas.evolutive import eteint, inventer, tasks_data, usine
from atlas.evolutive.store import Store
from atlas.parc import Parc, appareil, apprentissage
from atlas.parc.taches import Queue


class ModularTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.store = Store(root / "test.sqlite3")
        p = SimpleNamespace(file=root / "parc.json", state=SimpleNamespace(evolutive=SimpleNamespace(store=self.store)),
                            config={"learn_on_connect": True}, closing=threading.Event(), say=Mock(), name=lambda i: i,
                            helpers=Mock(return_value=["cpu"]), queue=Queue(), view=Mock(return_value={}),
                            lock=threading.RLock(), save=Mock())
        self.learning = apprentissage.Learning(p)
        p.learning = self.learning
        self.parc = p
        self.task = {"titre": "Petit exercice", "length": 1, "positions": 1, "classes": 2,
                     "train": [([1], [1]), ([2], [0])], "valid": [([3], [1])], "sealed": [([4], [0])]}
        self.plan = apprentissage.plan(self.task, [2], 1, "relu", .01, 2, 1)

    def test_budget_et_reglages_persistes(self):
        self.assertEqual(apprentissage.budget(1000, 10), (1000, 10))
        for args in [(0, 1), (1001, 1), (1, 0), (1, 11), (True, 1), (2.5, 1), ("50", 1)]:
            with self.assertRaises(ValueError):
                apprentissage.budget(*args)
        Parc.post(self.parc, "apprendre-reglages", {"cycles": 50, "multiplier": 2, "on_connect": False})
        self.assertEqual(self.learning.settings(), {"cycles": 50, "multiplier": 2, "on_connect": False})
        self.parc.save.assert_called_once()
        with self.assertRaises(ValueError):
            Parc.post(self.parc, "apprendre-reglages", {"cycles": 1001, "multiplier": 1})
        self.assertEqual(self.learning.settings()["cycles"], 50)

    def test_catalogue_et_selection_modulaire(self):
        name = "inv-energie-1"
        self.assertIn(name, self.learning.catalogue())
        self.assertEqual(inventer.known(self.store), [])
        task = self.learning._task(name)
        self.assertEqual(task["name"], name)
        self.assertEqual(len(inventer.known(self.store)), 1)
        self.learning._task(name)
        self.assertEqual(len(inventer.known(self.store)), 1)
        eteint.mark(self.store, "exercice:" + name, "effacé")
        self.assertNotIn(name, self.learning.catalogue())
        with self.assertRaises(ValueError):
            self.learning._task(name)

    def test_inscriptions_concurrentes(self):
        with ThreadPoolExecutor(4) as pool:
            outcomes = list(pool.map(lambda m: inventer.register(self.store, m, 1, "test"),
                                     ["series", "energie", "series", "proportions"]))
        self.assertEqual(sum(outcomes), 3)
        self.assertEqual(len(inventer.known(self.store)), 3)

    def test_nouvelles_familles_separees_et_exactes(self):
        for matter in ("series", "energie", "proportions", "decalages"):
            task = inventer.build(matter, 1)
            rows = [{bytes(x) for x, _ in task[k]} for k in ("train", "valid", "sealed")]
            self.assertTrue(all(rows))
            self.assertFalse(rows[0] & rows[1] or rows[0] & rows[2] or rows[1] & rows[2])
            for x, y in task["sealed"][:40]:
                q = bytes(x).decode().strip()
                vals = list(map(int, re.findall(r"\d+", q)))
                if matter == "series":
                    expected = sum(vals)
                elif matter == "energie":
                    expected = vals[0] * vals[1]
                elif matter == "proportions":
                    expected = vals[1] * vals[2] // vals[0]
                else:
                    expected = vals[0] << vals[1] if "<<" in q else vals[0] >> vals[1]
                self.assertEqual(int("".join(map(str, y))), expected)

    def test_connexion_autorisee_et_pas_de_redemarrage_en_boucle(self):
        l = self.learning
        l.due = Mock(return_value=True)
        self.assertFalse(l.connected(["a"], False, False))
        self.assertFalse(l.connected(["a", "b"], True, True))
        self.assertFalse(l.connected(["a", "b"], True, True))
        self.assertTrue(l.connected(["a", "b"], True, False))
        l.due.assert_called_once_with(force=True)
        # Un deuxième appareil participe au travail en cours, ne relance pas le concours.
        l.running = True
        self.assertFalse(l.connected(["a", "b", "c"], True, True))
        l.running = False
        self.assertFalse(l.connected(["a", "b", "c"], True, False))
        l.connected([], True, False)
        self.assertFalse(l.connected(["a"], True, False))
        l.last_connect = time.monotonic() - 61
        self.assertTrue(l.connected(["a"], True, False))
        self.assertEqual(l.due.call_count, 2)

    def test_connexion_force_budget_et_choix_existants(self):
        l = self.learning
        l.last_run = time.time()
        l.launch = Mock()
        self.parc.config.update(learn_cycles=100, learn_multiplier=2)
        self.assertFalse(l.due())
        self.assertTrue(l.due(force=True))
        self.assertEqual(l.launch.call_args.kwargs["cycles"], 100)
        self.assertEqual(l.launch.call_args.kwargs["multiplier"], 2)
        self.assertTrue(l.launch.call_args.kwargs["alone"])

    def test_concours_cycles_et_poursuite_des_poids(self):
        l = self.learning
        l.cycles, l.multiplier = 3, 2
        seen = []
        def send(jobs, *args):
            seen.append(jobs)
            self.assertTrue(all(j["pas"] <= 1500 and j["exemples"] is self.task["train"] for j in jobs))
            return [([float(len(seen))], {"device": "cpu"}) for j in jobs]
        l._send = send
        l.checkpoint = Mock()
        with patch.object(appareil, "score", return_value=.5), patch.object(appareil, "count", return_value=1):
            result = l.race("test", self.task, [{"plan": self.plan, "poids": None}], ((2, 1), (3, 1)))
        self.assertEqual((l.completed, l.units), (8, 8))
        self.assertEqual(result["poids"], [8.])
        self.assertEqual([j[0]["pas"] for j in seen], [2, 2, 3, 3, 3, 3, 3, 3])
        self.assertEqual([j[0].get("poids") for j in seen], [None]+[[float(i)] for i in range(1,8)])
        self.assertEqual(len({j[0]["plan"]["graine"] for j in seen}), 8)

    def test_budget_maximal_sans_grossir_la_tache(self):
        l = self.learning
        l.cycles, l.multiplier = 1000, 10
        l.check = Mock(side_effect=Stopped)
        l._send = Mock()
        with self.assertRaises(Stopped):
            l.race("test", self.task, [{"plan": self.plan, "poids": None}], ((400, 4), (700, 2), (1500, 1)))
        self.assertEqual(l.units, 10020)
        l._send.assert_not_called()

    def test_commun_redistribue_et_duree(self):
        l = self.learning
        l.cycles, l.multiplier = 2, 2
        self.parc.helpers.side_effect = [["a"]]+[["a","b"]]*39
        self.task["train"] += [([5], [1]), ([6], [0])]
        seen = []
        def send(jobs, *args):
            seen.append(len(jobs))
            self.assertTrue(all(j["pas"] == 300 for j in jobs))
            return [([.2], {"device":"cpu"}) for j in jobs]
        l._send, l.checkpoint = send, Mock()
        with patch.object(appareil, "start_weights", return_value=[.1]), patch.object(appareil, "score", return_value=1), patch.object(appareil, "count", return_value=1):
            l.together("test", self.task, 1)
        self.assertEqual((l.completed, l.units), (40, 40))
        self.assertEqual(seen, [2]+[3]*39)

    def test_perfectionnement_reprend_le_checkpoint(self):
        l = self.learning
        weights = appareil.start_weights(self.plan)
        l.checkpoint("test", {"plan": self.plan, "poids": weights, "validation": .2})
        l.race = Mock(return_value={"ok": True})
        self.assertEqual(l.continue_training("test", self.task, 42), {"ok": True})
        row = l.race.call_args.args[2][0]
        self.assertEqual(row["poids"], weights)
        self.assertEqual(row["plan"]["graine"], 42)
        with self.assertRaises(ValueError):
            l.continue_training("test", {**self.task, "positions": 2}, 12)

    def test_arret_annule_uniquement_le_lot(self):
        l = self.learning
        l.running = True
        other = self.parc.queue.add("texte", {}, "Autre travail")
        errors = []
        def wait():
            try:
                l._send([{"plan": self.plan, "exemples": self.task["train"], "pas": 2}], {}, "test", 0, 1)
            except Stopped:
                errors.append("stopped")
        t = threading.Thread(target=wait, daemon=True)
        t.start()
        deadline = time.monotonic() + 2
        while len(self.parc.queue.rows) < 2 and time.monotonic() < deadline:
            time.sleep(.005)
        Parc.post(self.parc, "apprendre-arreter", {})
        t.join(2)
        self.assertEqual(errors, ["stopped"])
        self.assertEqual(list(self.parc.queue.rows), [other])

    def test_module_recharge_dans_un_autre_processus(self):
        name = "inv-decalages-1"
        task = self.learning._task(name)
        # Simule uniquement le registre neuf du processus d'intégration, sans PyTorch.
        with patch.dict(tasks_data.INVENTED, clear=True), patch.dict(tasks_data._cache, clear=True), patch.object(usine, "DNGE", side_effect=RuntimeError("DNGE atteint")):
            with self.assertRaisesRegex(RuntimeError, "DNGE atteint"):
                usine.add(self.store, self.learning.folder, name, {}, [])
            self.assertIn(name, tasks_data.INVENTED)
        eteint.mark(self.store, "réseau:" + name, "éteint")
        self.assertEqual(usine.add(self.store, self.learning.folder, name, {}, [])[1], False)

    def test_arret_ne_fait_pas_un_faux_succes(self):
        l = self.learning
        l.running, l.progress = True, .3
        l.contest = Mock(side_effect=Stopped)
        l.integrate = Mock()
        l._work("test", self.task, "concours", 1)
        self.assertEqual((l.outcome, l.progress, l.running), ("stopped", .3, False))
        l.integrate.assert_not_called()

    def test_seul_examen_final_et_vrai_calcul_cpu(self):
        l = self.learning
        l.cycles, l.multiplier = 2, 2
        l.integrate = Mock(return_value=("Gardé pour le test", False))
        l.running = True
        calls = []
        def worker():
            while l.running:
                task = self.parc.queue.take("cpu")
                if not task:
                    time.sleep(.005)
                    continue
                j = task["data"]
                calls.append(j["exemples"])
                w, _, _ = appareil.train(j["plan"], j["exemples"], j["pas"], j.get("poids"))
                self.parc.queue.finish("cpu", task["id"], {"poids": w})
        l.contest = lambda name, task, seed: l.race(name, task, [{"plan": self.plan, "poids": None}], ((2, 1),))
        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        with patch.object(appareil, "score", wraps=appareil.score) as score:
            l._work("test", self.task, "concours", 1)
        thread.join(2)
        self.assertEqual(l.outcome, "finished", l.error)
        self.assertEqual(len(calls), 4)
        self.assertTrue(all(rows == self.task["train"] for rows in calls))
        self.assertEqual(sum(c.args[2] == self.task["sealed"] for c in score.call_args_list), 1)
        self.assertEqual(l.report["completed"], 4)
        self.assertTrue(l.resume("test"))
        l.integrate.assert_called_once()

if __name__ == "__main__":
    unittest.main()
