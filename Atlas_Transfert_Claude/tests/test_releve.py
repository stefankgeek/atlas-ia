"""v0.71.0 : un réseau de PC qui continue quand une machine s'éteint. Vraie liaison chiffrée sur 127.0.0.1, vrais petits entraînements."""
import json
import threading
import time
import unittest
from unittest.mock import patch

from atlas.evolutive import tasks_data
from atlas.parc import Join, Parc, appareil, apprentissage
from atlas.parc.taches import Queue
from tests.test_echange import ExchangeCase, make_atlas
from tests.test_parc import until

TASK = "parité"


def job(steps=600, layers=(8,), seed=1):
    task = tasks_data.get(TASK)
    return {"plan": apprentissage.plan(task, list(layers), 8, "relu", 0.003, steps, seed), "exemples": task["train"][:300], "pas": steps}


def fake(sizes=(8,), k=1, validation=0.5, name=TASK, how="concours"):
    """Une expérience gardée après sa première manche."""
    rows = []
    for n in sizes:
        p = job(layers=(n,))["plan"]
        rows.append({"plan": p, "poids": [round(w, 6) for w in appareil.start_weights(p)], "validation": validation})
    return {"id": "e1", "name": name, "how": how, "seed": 5, "alone": False, "cycles": 1, "multiplier": 1, "at": time.time(),
            "etat": {"k": k, "rounds": [[20, 2], [20, 1], [20, 1]], "rows": rows, "best": rows[0], "donor": None, "work": {}, "table": []}}


class PointTests(unittest.TestCase):
    """Un appareil coupé en plein entraînement : le suivant repart du dernier point reçu."""

    def setUp(self):
        self.now = 100.0
        self.queue = Queue(lambda: self.now)
        self.tid = self.queue.add("reseau", job())

    def test_la_suite_repart_du_point(self):
        first = self.queue.take("a")
        weights = [0.5] * appareil.count(first["data"]["plan"])
        self.assertTrue(self.queue.save("a", self.tid, {"pas": 450, "poids": weights}))
        self.assertFalse(self.queue.save("a", self.tid, {"pas": 400, "poids": weights}), "jamais en arrière")
        self.assertFalse(self.queue.save("b", self.tid, {"pas": 500, "poids": weights}), "seul celui qui a la tâche")
        self.assertEqual(self.queue.lost("a", back=True), 0.75)
        second = self.queue.take("b")
        self.assertEqual((second["data"]["pas"], second["data"]["poids"]), (150, weights))
        self.assertNotEqual(second["data"]["plan"]["graine"], first["data"]["plan"]["graine"])
        self.assertIn("Reprise à 75%", self.queue.view()["rows"][0]["reason"])
        self.queue.beat("b", self.tid, 0.5)
        self.assertEqual(self.queue.view()["rows"][0]["progress"], 0.875)
        self.assertFalse(self.queue.finish("a", self.tid, {"poids": []}), "le résultat tardif du premier est refusé")
        self.assertTrue(self.queue.finish("b", self.tid, {"poids": weights}))
        self.assertEqual([p["pas"] for p in self.queue.collect(self.tid)["parts"]], [450])

    def test_un_reseau_qui_diverge_repart_du_debut(self):
        self.queue.take("a")
        self.queue.save("a", self.tid, {"pas": 450, "poids": [1.0]})
        self.queue.finish("a", self.tid, error="Ce réseau diverge.")
        self.assertEqual(self.queue.take("b")["data"]["pas"], 600)

    def test_points_reguliers_et_suite_identique_en_qualite(self):
        points, data = [], job(400)
        with patch.object(appareil.Keeper, "PAUSE", 0), patch.object(appareil.time, "monotonic", side_effect=iter(range(0, 10 ** 6, 100))):
            whole = appareil.reseau(data, keep=appareil.Keeper(points.append))
        self.assertTrue(points and all(0 < p["pas"] < 400 and len(p["poids"]) == len(whole["poids"]) for p in points))
        middle = next(p for p in points if p["pas"] >= 200)
        rest = appareil.reseau({**data, "pas": 400 - middle["pas"], "poids": middle["poids"]})
        rows = tasks_data.get(TASK)["valid"]
        self.assertGreater(appareil.score(data["plan"], rest["poids"], rows), appareil.score(data["plan"], whole["poids"], rows) - 0.12)

    def test_sans_numpy_aussi(self):
        points = []
        with patch.object(appareil, "numpy", return_value=None), patch.object(appareil.Keeper, "PAUSE", -1):
            appareil.reseau({**job(4), "exemples": job()["exemples"][:4]}, keep=appareil.Keeper(points.append))
        self.assertTrue(points)


class SavedTests(ExchangeCase):
    """Le PC principal s'éteint, puis revient."""

    def restart(self, parc):
        again = Parc(parc.state)
        again.exchange._torch = ("", time.monotonic())
        self.addCleanup(again.close)
        return again

    def test_l_experience_reprend_apres_un_arret(self):
        state = fake((8, 12))
        self.main.learning.run = {k: v for k, v in state.items() if k not in ("etat", "at")}
        self.main.learning.remember(1, **{k: v for k, v in state["etat"].items() if k != "k"})
        again = self.restart(self.main)
        self.assertEqual(again.learning.saved["etat"]["k"], 1)
        self.assertFalse(again.learning.due(force=True), "l'expérience gardée passe avant une nouvelle")
        self.assertFalse(again.learning.recover(), "un PC est relié : il a peut-être continué")
        again.learning.born -= 100
        with patch.object(again.learning, "integrate", return_value=("Gardé.", False)):
            again.config["on"] = True
            again.child.start()
            self.assertTrue(again.learning.recover())
            self.assertTrue(until(lambda: not again.learning.running, 90), again.learning.message)
        self.assertEqual((again.learning.outcome, again.learning.completed, again.learning.units), ("finished", 3, 3), again.learning.error)
        self.assertFalse((again.learning.folder / "encours.json").exists())
        self.assertIsNone(self.restart(self.main).learning.saved)

    def test_une_experience_abimee_ou_etrangere_est_ignoree(self):
        good = fake()
        apprentissage.clean_state(good)
        for change in ({"how": "autre"}, {"cycles": 0}, {"etat": {**good["etat"], "k": 9}}, {"etat": {**good["etat"], "rows": []}}, {"etat": {**good["etat"], "best": {**good["etat"]["best"], "poids": [float("nan")]}}},
                       {"etat": {**good["etat"], "rounds": [[10 ** 9, 1]]}}, {"etat": None}):
            with self.assertRaises(ValueError, msg=str(change)[:60]):
                apprentissage.clean_state({**good, **change})
        self.assertFalse(self.main.learning.resume_from({**good, "name": "inconnu"}))


class RelayTests(ExchangeCase):
    """Un PC relié continue à la place de celui qui s'est éteint."""

    def setUp(self):
        super().setUp()
        self.main.learning.saved = fake((8, 12, 16))
        self.visit(1)
        self.home = Join.home(self.other)

    def gone(self, seconds=100):
        (self.home / "vu").touch()
        appareil.os.utime(self.home / "vu", (time.time() - seconds,) * 2)

    def test_la_copie_suit_l_experience(self):
        kept = self.other.relay.data["etat"]
        self.assertEqual((kept["id"], len(kept["etat"]["rows"])), ("e1", 2))
        with patch.object(self.main.relay, "answer", side_effect=self.main.relay.answer) as asked:
            self.visit(1)
            asked.assert_not_called()
            self.main.learning.saved = None
            self.visit(1)
        self.assertIsNone(self.other.relay.data["etat"], "expérience finie : plus rien à reprendre")

    def test_quand_prendre_la_releve(self):
        r = self.other.relay
        with patch.object(self.other.learning, "resume_from", return_value=True) as start:
            r.tick()
            self.assertFalse(r.on, "jamais joint")
            self.gone(20)
            r.tick()
            self.assertFalse(r.on, "une coupure courte n'est pas une panne")
            self.gone()
            (self.home / "arret").touch()
            r.tick()
            self.assertFalse(r.on, "arrêté exprès : personne ne continue")
            (self.home / "arret").unlink()
            Join.adjust(self.other, releve=False)
            r.tick()
            self.assertFalse(r.on, "case décochée")
            Join.adjust(self.other, releve=True, fin=time.time() + 3600)
            r.tick()
            self.assertFalse(r.on, "prêt pour quelques heures")
            Join.adjust(self.other, fin=0)
            self.other.post("savoir", {"id": "chez", "niveau": 0})
            r.tick()
            self.assertFalse(r.on, "rien n'est partagé")
            self.other.post("savoir", {"id": "chez", "niveau": 1})
            with patch.object(appareil, "paused", return_value="batterie trop basse"):
                r.tick()
                self.assertTrue(r.on)
                start.assert_not_called()
                self.assertIn("batterie trop basse", Join.status(self.other)["relay"]["text"])
            r.checked = -60
            r.tick()
            start.assert_called_once()

    def test_continue_puis_rend_le_travail(self):
        Join.adjust(self.other, {"puissance": 30})
        self.gone()
        self.other.child.start()
        with patch.object(self.other.learning, "integrate", return_value=("PyTorch absent.", False)), patch.object(appareil, "paused", return_value=""):
            self.other.relay.tick()
            self.assertTrue(self.other.learning.relayed)
            self.assertEqual(self.other.relay.limits()["puissance"], 30, "la puissance du prêt, jamais plus")
            self.assertTrue(until(lambda: not self.other.learning.running, 90), self.other.learning.message)
        self.assertEqual(self.other.learning.outcome, "finished", self.other.learning.error)
        self.assertEqual(self.other.relay.data["rendu"]["etat"]["etat"]["k"], 3)
        (self.home / "vu").touch()
        self.other.relay.tick()
        self.assertFalse(self.other.relay.on)
        self.visit(1)
        saved = self.main.learning.saved
        self.assertEqual(saved["etat"]["k"], 3)
        self.assertGreater(saved["etat"]["work"][self.id]["exemples"], 0)
        with patch.object(self.main.learning, "integrate", return_value=("Intégré.", True)) as exam:
            self.assertTrue(self.main.learning.recover(), "le travail rendu n'attend pas")
            self.assertTrue(until(lambda: not self.main.learning.running, 30))
        exam.assert_called_once()
        self.assertEqual(self.main.learning.report["work"][0]["name"], "salon")
        self.visit(1)
        self.assertEqual((self.other.relay.data["etat"], self.other.relay.data["rendu"]), (None, None))

    def test_retour_en_plein_travail(self):
        self.gone()
        with patch.object(appareil, "paused", return_value=""):
            self.other.relay.tick()
        self.assertTrue(self.other.learning.running)
        (self.home / "vu").touch()
        self.other.relay.tick()
        self.assertTrue(until(lambda: not self.other.learning.running, 20))
        self.assertIsNone(self.other.relay.data["rendu"], "aucune manche finie : rien à rendre")
        self.assertEqual(self.main.learning.saved["etat"]["k"], 1)

    def test_reseau_deja_integre_la_bas(self):
        self.other.relay._keep(rendu={"id": "e1", "integre": True})
        self.visit(1)
        self.assertIsNone(self.main.learning.saved, "il arrive par l'échange : ne pas le refaire")

    def test_un_travail_rendu_douteux_est_refuse(self):
        mine = self.main.learning.saved
        ahead = fake((8,), k=2)
        for bad in ({"id": "autre", "etat": ahead}, {"id": "e1", "etat": {**ahead, "name": "tri"}}, {"id": "e1", "etat": fake((8,), k=1)}, {"id": "e1", "etat": "x"}, {"id": "e1"}):
            self.main.relay._adopt("salon", self.id, bad)
            self.assertIs(self.main.learning.saved, mine)
        self.main.relay._adopt("salon", self.id, {"id": "e1", "etat": ahead, "travail": {"exemples": float("inf")}})
        self.assertEqual(self.main.learning.saved["etat"]["k"], 2)
        self.assertEqual(self.main.learning.saved["etat"]["work"][self.id]["exemples"], 0)

    def test_un_arret_voulu_previent_les_pc_relies(self):
        c = Join.config(self.other)
        link = appareil.Link(c["hosts"], c["port"], c["fingerprint"], c["id"], c["token"])
        link.call("/battement", {})
        self.main.queue.cancel()                # la mesure demandée à la liaison
        got = []
        t = threading.Thread(target=lambda: got.append(link.call("/tache", {}, 40)))
        t.start()
        time.sleep(0.5)
        begin = time.monotonic()
        self.main.switch(False)
        t.join(10)
        self.assertTrue(got and got[0]["arret"])
        self.assertLess(time.monotonic() - begin, 8)
        self.assertFalse(self.main.leaving)


class FlapTests(ExchangeCase):
    def test_un_point_absurde_est_ignore(self):
        self.main.queue.cancel()
        tid = self.main.queue.add("reseau", job())
        n = appareil.count(self.main.queue.take(self.id)["data"]["plan"])
        for bad in ("x", {"pas": 100}, {"pas": 100, "poids": [0.1]}, {"pas": 100, "poids": [float("nan")] * n}, {"pas": True, "poids": [0.1] * n}, {"pas": 600, "poids": [0.1] * n}, {"id": "autre", "pas": 100, "poids": [0.1] * n}):
            self.main.beat(self.id, {"task": tid, "progress": 0.1, "reprise": bad})
            self.assertIsNone(self.main.queue.rows[tid]["saved"], str(bad)[:40])
        self.main.beat(self.id, {"task": tid, "progress": 0.2, "reprise": {"id": tid, "pas": 100, "poids": [0.1] * n}})
        self.assertEqual(self.main.queue.rows[tid]["saved"]["pas"], 100)

    def test_un_appareil_revenu_ne_bloque_pas_l_experience(self):
        """Il a perdu cette tâche et ne peut plus la prendre : ce PC la fait, même si l'appareil est de nouveau là."""
        done, learning = [], self.main.learning
        with patch.object(self.main, "helpers", return_value=["a"]), patch.object(self.main.child, "run", side_effect=lambda t, *a, **k: done.append(t["id"]) or {}):
            learning.running = learning.alone = True
            tid = self.main.queue.add("reseau", job())
            self.main.child.start()
            time.sleep(1.2)
            self.assertFalse(done)
            self.main.queue.take("a")
            self.main.queue.lost("a", back=True)
            self.assertTrue(until(lambda: done == [tid], 5))
            learning.running = False


if __name__ == "__main__":
    unittest.main()
