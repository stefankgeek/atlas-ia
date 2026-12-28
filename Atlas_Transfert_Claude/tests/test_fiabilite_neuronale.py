"""Non-régression : interruptions, concurrence des moteurs et résultats des appareils."""
import concurrent.futures
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from atlas.evolutive import anre, dnge, eteint, reglage
from atlas.evolutive.store import Store
from atlas.evolutive.worker import Worker
from atlas.parc import Parc, apprentissage
from atlas.parc.taches import LEASE, Queue


class EvolutionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = Store(self.root / "e.sqlite3")
        self.dnge = dnge.DNGE(self.store, self.root)

    def fake_save(self, value):
        m = Mock()
        m.state_dict.return_value = value
        return m

    def test_sauvegardes_concurrentes_ne_secrasent_pas(self):
        spec = {"nom": "test", "adl": 1}
        barrier = threading.Barrier(2)

        def save(value, path):
            barrier.wait(timeout=5)
            path.write_text(str(value), encoding="utf-8")

        def do(n):
            return self.dnge.save(self.fake_save(n), spec, "test", {"paramètres": 3}, "test")

        with patch.dict(sys.modules, {"torch": types.SimpleNamespace(save=save)}):
            with concurrent.futures.ThreadPoolExecutor(2) as pool:
                ids = list(pool.map(do, [1, 2]))
        rows = self.store.rows("SELECT * FROM networks ORDER BY version")
        self.assertEqual(len(set(ids)), 2)
        self.assertEqual([r["version"] for r in rows], [1, 2])
        self.assertEqual({(Path(r["path"]) / "model.pt").read_text() for r in rows}, {"1", "2"})

    def candidates(self):
        def save(value, path):
            path.write_text(str(value), encoding="utf-8")

        with patch.dict(sys.modules, {"torch": types.SimpleNamespace(save=save)}):
            return [self.dnge.save(self.fake_save(n), {"nom": "test", "adl": 1}, "test", {"paramètres": 3}, "test") for n in range(3)]

    def test_candidat_vieilli_ne_remplace_pas_reseau_actif(self):
        a, b, c = self.candidates()
        self.assertEqual(self.dnge.activate(a, "test", expected_active=None)["state"], "actif")
        self.assertEqual(self.dnge.activate(b, "test", expected_active=a)["state"], "actif")
        self.assertEqual(self.dnge.activate(c, "test", expected_active=a)["state"], "candidat")
        self.assertEqual(self.dnge.active("test")["id"], b)
        self.assertEqual(self.dnge.activate(a, "restauration manuelle")["state"], "actif")
        self.assertEqual(len(self.store.rows("SELECT id FROM networks WHERE state='actif'")), 1)

    def test_candidat_respecte_arret_exercice_et_reseau(self):
        a, b, _ = self.candidates()
        self.dnge.activate(a, "test")
        for key in ("réseau:test", "exercice:test"):
            eteint.mark(self.store, key, "éteint")
            self.assertEqual(self.dnge.activate(b, "test", expected_active=a)["state"], "candidat")
            self.assertEqual(self.dnge.active("test")["id"], a)
            eteint.mark(self.store, key)

    def test_echec_activation_ne_desactive_pas_reseau_existant(self):
        a, b, _ = self.candidates()
        self.dnge.activate(a, "test")
        row = self.store.one("SELECT path FROM networks WHERE id=?", (b,))
        (Path(row["path"]) / "model.pt").unlink()
        with self.assertRaises(ValueError):
            self.dnge.activate(b, "test", expected_active=a)
        self.assertEqual(self.dnge.active("test")["id"], a)

    def test_confirmation_interrompue_reste_a_faire(self):
        a = anre.ANRE(self.store, Mock())
        task = {"titre": "exercice", "sealed": []}
        for h, status in (("cand", "évaluée"), ("ref", "référence")):
            a.archive({"couches": []}, h, None, 1, 1, "test",
                      {"tâche": "test", "validation": 0.6, "paramètres": 10}, status)
        a.dnge.train.side_effect = InterruptedError("pause")
        with patch.object(anre.tasks_data, "get", return_value=task):
            with self.assertRaises(InterruptedError):
                a.confirm("test")
            self.assertEqual(self.store.get_meta("anre_confirmées", []), [])
            a.dnge.train.side_effect = None
            a.dnge.train.return_value = (None, {}, {})
            with patch.object(anre, "exact_accuracy", side_effect=[.8, .8, .8, .6, .6, .6]):
                self.assertEqual(a.confirm("test")["verdict"], "amélioration confirmée")
            self.assertEqual(self.store.get_meta("anre_confirmées"), ["cand"])
            with self.assertRaises(ValueError):
                a.confirm("test", seeds=1)

    def test_worker_ne_marque_pas_confirmation_interrompue(self):
        w = Worker.__new__(Worker)
        w.store = self.store
        w.anre = Mock()
        w.anre.confirm.side_effect = InterruptedError
        w.rest("anre_carnet", "test", {"générations": 3})
        with self.assertRaises(InterruptedError):
            w.confirm({"task": "test"})
        self.assertEqual(w.rest("anre_carnet", "test")["générations"], 3)
        self.assertEqual(w.rest("anre_carnet", "test")["repos"], 0)

    def test_reglage_perime_ou_hors_limite_revient_au_cpu(self):
        torch = Mock()
        torch.cuda.is_available.return_value = False
        for row in ({"matériel": "ancien", "threads": 2, "appareil": "cuda"},
                    {"matériel": "actuel", "threads": 8, "appareil": "cpu"},
                    {"matériel": "actuel", "threads": 1, "appareil": "cuda"}):
            self.store.set_meta("réglage", row)
            self.dnge.device = "cuda"
            with patch.dict(sys.modules, {"torch": torch}), patch.object(reglage, "signature", return_value="actuel"), patch.object(reglage, "limit", return_value=2):
                reglage.use(self.store, self.dnge)
            self.assertEqual(self.dnge.device, "cpu")
            torch.set_num_threads.assert_called_with(2)

    def test_reglage_interrompu_restaure_les_threads(self):
        model = Mock(device="cpu")
        model.train.side_effect = [None, InterruptedError]
        torch = Mock()
        torch.cuda.is_available.return_value = False
        torch.get_num_threads.return_value = 2
        with patch.dict(sys.modules, {"torch": torch}), patch.object(reglage, "limit", return_value=2):
            with self.assertRaises(InterruptedError):
                reglage.tune(self.store, model)
        self.assertEqual(model.device, "cpu")
        torch.set_num_threads.assert_called_with(2)
        self.assertIsNone(self.store.get_meta("réglage"))


class DistributedTests(unittest.TestCase):
    def setUp(self):
        self.now = 1.0
        self.q = Queue(lambda: self.now)

    def test_expiration_verifiee_a_la_reception(self):
        for method in (self.q.beat, self.q.finish):
            t = self.q.add("reseau", {})
            self.assertEqual(self.q.take("a")["id"], t)
            self.now += LEASE + 1
            self.assertFalse(method("a", t))
            self.assertEqual(self.q.take("b")["id"], t)
            self.assertTrue(self.q.finish("b", t, {"ok": True}))
            self.q.collect(t)

    def test_mesure_tardive_ou_en_erreur_non_enregistree(self):
        p = types.SimpleNamespace(queue=self.q, lock=threading.RLock(), device=Mock(), save=Mock(),
                                  config={"bench": {}}, child=Mock())
        for data in ({"expired": True}, {"error": "échec"}, {"stopped": "pause"}):
            t = self.q.add("mesure", {}, only="a")
            self.q.take("a")
            if data.get("expired"):
                self.now += LEASE + 1
            ret = Parc.result(p, "a", {"id": t, "result": {"sha": 100}, **data})
            self.assertEqual(ret["ok"], not data.get("expired", False))
            p.save.assert_not_called()
            self.q.cancel([t])
            self.q.collect(t)

    def test_mesure_valide_enregistree_une_seule_fois(self):
        device = {}
        p = types.SimpleNamespace(queue=self.q, lock=threading.RLock(), device=lambda i: device,
                                  save=Mock(), config={"bench": {}}, child=Mock())
        t = self.q.add("mesure", {}, only="a")
        self.q.take("a")
        data = {"id": t, "result": {"sha": 100, "memoire": float("inf"), "reseau_pc": {"pc": 5, "invalid": -1}}}
        self.assertTrue(Parc.result(p, "a", data)["ok"])
        self.assertEqual(device["bench"]["sha"], 100)
        self.assertEqual(device["bench"]["reseau_pc"], {"pc": 5})
        self.assertNotIn("memoire", device["bench"])
        self.assertFalse(Parc.result(p, "a", data)["ok"])
        p.save.assert_called_once()

    def test_resultats_distants_valides_seulement(self):
        l = apprentissage.Learning.__new__(apprentissage.Learning)
        l.check = lambda: None
        l.parc = types.SimpleNamespace(queue=Mock())
        l.parc.queue.gather.return_value = [
            {"state": "fait", "result": {"poids": [0.2]}, "device": "a", "seconds": 1.0},
            {"state": "fait", "result": {"poids": [float("nan")]}, "device": "b", "seconds": 1.0},
            {"state": "echec", "result": {"poids": [0.2]}, "device": "c", "seconds": 1.0},
            {"state": "fait", "result": "invalide", "device": "d", "seconds": 1.0},
        ]
        jobs = [{"plan": {"dim": 1, "couches": [1], "f": "relu", "lot": 1}, "pas": 1, "exemples": [1]}] * 4
        work = {}
        with patch.object(apprentissage.appareil, "count", return_value=1):
            weights = [w for w, _ in l._send(jobs, work, "test", 0, 1)]
        self.assertEqual(weights, [[0.2], None, None, None])
        self.assertEqual(list(work), ["a"])

    def test_poids_non_finis_ou_hors_float32(self):
        for w in (float("nan"), float("inf"), -float("inf"), True, "1", 1e100, 10**400):
            self.assertFalse(apprentissage.valid_weights([w], 1))
        self.assertTrue(apprentissage.valid_weights([-1, 0.5], 2))
        self.assertFalse(apprentissage.valid_weights([1], 2))

    def test_toutes_les_taches_eteintes(self):
        learning = apprentissage.Learning.__new__(apprentissage.Learning)
        learning.running, learning.last_run = False, 0
        learning._names = lambda: []
        learning.launch = Mock()
        learning.due()
        learning.launch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
