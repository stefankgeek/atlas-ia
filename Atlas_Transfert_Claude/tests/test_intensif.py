"""v0.82.0 : mode « Intensif » du mini-datacenter. Vrais programmes séparés et vraies liaisons chiffrées sur 127.0.0.1."""
import json
import subprocess
import tempfile
import threading
import time
import types
import unittest
from collections import OrderedDict
from pathlib import Path
from unittest.mock import patch

from atlas.evolutive import tasks_data
from atlas.parc import apprentissage, appareil, clean_ia, clean_limits
from atlas.parc.taches import Queue
from tests.test_parc import ParcTests as Base, until

TASK = tasks_data.get("addition")


def job(steps=400, layers=(32,)):
    return {"plan": apprentissage.plan(TASK, layers, 4, "relu", 0.003, steps, 1), "exemples": TASK["train"][:300], "pas": steps}


class RhythmTests(unittest.TestCase):
    def test_choix_par_machine(self):
        self.assertEqual(appareil.merge({}, {})["rythme"], "malin")
        self.assertEqual(appareil.merge({}, {"rythme": "fond"})["rythme"], "fond")
        self.assertEqual(appareil.merge({"rythme": "fond"}, {"rythme": "malin"})["rythme"], "malin", "le plus prudent gagne")
        old = appareil.merge({"libre": True}, {"rythme": "fond"})
        self.assertEqual((old["rythme"], old["libre"]), ("absent", True))
        self.assertEqual(clean_limits({"rythme": "fond"}), {"rythme": "fond", "libre": False})
        self.assertEqual(clean_limits({"libre": True}), {"libre": True, "rythme": "absent"})
        with self.assertRaises(ValueError):
            clean_limits({"rythme": "turbo"})

    def test_la_souris_n_arrete_que_si_on_l_a_choisi(self):
        with patch.object(appareil, "idle_seconds", return_value=0):
            for rhythm, stopped in (("malin", False), ("fond", False), ("absent", True)):
                self.assertEqual(bool(appareil.paused({}, appareil.merge({}, {"rythme": rhythm}))), stopped, rhythm)
        for rhythm in appareil.RHYTHMS[:2]:
            L = appareil.merge({}, {"rythme": rhythm})
            self.assertIn("chaud", appareil.paused({"temp": 99}, L))
            self.assertIn("mémoire", appareil.paused({"ram": 16, "ram_free": 0.4}, L))
            self.assertIn("batterie", appareil.paused({"battery": {"present": True, "percent": 9, "plugged": False}}, L))

    def test_l_allure_baisse_puis_remonte(self):
        p = appareil.Pace()
        for _ in range(5):
            self.assertEqual(p.rest(0.2, 10, others=20), 0, "une vidéo ne gêne pas")
        for _ in range(10):
            pause = p.rest(0.2, 10, others=80)
        self.assertEqual(p.part, p.LOW)
        self.assertAlmostEqual(pause, 1.8)
        for _ in range(50):
            p.rest(0.2, 10)
        self.assertEqual(p.part, 1)
        self.assertGreater(p.rest(0.6, 10), 0, "trois fois plus lent : un autre programme prend la carte graphique")
        self.assertGreater(p.rest(0.2, 10, game=True), 0)
        self.assertEqual(p.rest(0.2, 10, others=99, game=True, rhythm="fond"), 0)
        self.assertAlmostEqual(p.rest(0.2, 10, rhythm="fond", cap=0.5), 0.2)


class WorkshopTests(unittest.TestCase):
    def setUp(self):
        self.w = appareil.Workshop()
        self.addCleanup(self.w.stop)

    def run_job(self, data, check=lambda *a: None):
        return self.w.run(data, 1, "", check, lambda d: 0, lambda p: None)

    def test_meme_resultat_et_programme_garde(self):
        data = job(30)
        self.assertEqual(self.run_job(data)["poids"], appareil.reseau(data)["poids"])
        pid = self.w.proc.pid
        with self.assertRaises(ValueError):
            self.run_job({**data, "plan": {**data["plan"], "f": "inconnue"}})
        self.run_job(data)
        self.assertEqual(self.w.proc.pid, pid, "un réseau raté ne coûte pas un redémarrage")
        self.w.used -= 100
        self.w.tidy()
        self.assertFalse(self.w.alive(), "sans travail, il rend sa mémoire")

    def test_arret_immediat(self):
        def check(done=None):
            raise appareil.Stop()
        with self.assertRaises(appareil.Stop):
            self.run_job(job(20000, (256, 256)), check)
        self.assertFalse(self.w.alive())

    def test_carte_graphique_meme_apprentissage(self):
        try:
            import torch
        except ImportError:
            self.skipTest("PyTorch absent")
        data, points = job(600, (64,)), []
        weights, loss, done = appareil._train_torch(torch, data["plan"], TASK["train"], 600, appareil.start_weights(data["plan"]), lambda part: None, lambda n, read: points.append(n), "cpu")
        same = appareil.train(data["plan"], TASK["train"], 600)
        self.assertEqual((len(weights), done), (appareil.count(data["plan"]), same[2]))
        self.assertAlmostEqual(loss, same[1], delta=0.15)
        self.assertAlmostEqual(appareil.score(data["plan"], weights, TASK["valid"]), appareil.score(data["plan"], same[0], TASK["valid"]), delta=0.2)
        self.assertTrue(points)


class PhoneTests(unittest.TestCase):
    def test_coeurs_du_telephone(self):
        code = """const m=require(process.argv[1]),h={most:8,best:0,slow:0,at:0};for(const v of [10,10,5,5,5])m.watchHeat(v,0,h);const hot=h.most;m.watchHeat(5,4e5,h);
          console.log(JSON.stringify([m.slotsFor(0,8,true,true),m.slotsFor(50,8,true,true),m.slotsFor(100,16,true,true),m.slotsFor(100,8,false,true),m.slotsFor(100,8,true,false),m.slotsFor(0,2,true,true),hot,h.most]))"""
        try:
            out = subprocess.run(["node", "-e", code, str(Path(appareil.__file__).parents[1] / "static/telephone-calcul.js")], capture_output=True, text=True, timeout=30)
        except FileNotFoundError:
            self.skipTest("Node absent")
        self.assertEqual(json.loads(out.stdout), [6, 4, 8, 1, 1, 1, 7, 8], out.stderr)


class IntensiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.here = {"tel": "petit", "salon": "moyen", "carte": "grand"}
        self.parc = types.SimpleNamespace(file=Path(self.tmp.name) / "parc.json", state=types.SimpleNamespace(evolutive=types.SimpleNamespace(store=None)), config={"mode": "intensif"}, closing=threading.Event(), say=lambda t: None,
                                          name=lambda i: i, helpers=lambda: list(self.here), force=lambda i: self.here.get(i, "petit"), queue=Queue(), mates=lambda: [], lock=threading.RLock())
        self.learning = apprentissage.Learning(self.parc)
        self.done = {}

    def device(self, i, delay):
        """Un faux appareil qui rend un réseau au hasard, plus ou moins vite."""
        def go():
            while i in self.here:
                t = self.parc.queue.wait_task(i, 0.2, lambda t: t["fits"](i))
                if t:
                    time.sleep(delay)
                    self.done.setdefault(i, []).append(t["data"])
                    self.parc.queue.finish(i, t["id"], {"poids": appareil.start_weights(t["data"]["plan"])})
        threading.Thread(target=go, daemon=True).start()

    def test_personne_n_attend_personne(self):
        for i, delay in (("tel", 0.6), ("salon", 0.05), ("carte", 0.05)):
            self.device(i, delay)
        with patch.object(apprentissage, "TURN", 4), patch.dict(apprentissage.FORCES, {k: (v[0], v[1], 1e6) for k, v in apprentissage.FORCES.items()}):
            best = self.learning.intensive("addition", TASK, 1)
        self.assertGreater(len(self.done["salon"]), len(self.done["tel"]), "le plus rapide n'attend pas le plus lent")
        size = lambda i: max(appareil.count(d["plan"]) for d in self.done[i])
        self.assertLess(size("tel"), size("carte"))
        self.assertLessEqual(size("carte"), apprentissage.HUGE)
        self.assertTrue(all(d["carte"] for d in self.done["carte"]) and not any(d["carte"] for d in self.done["tel"] + self.done["salon"]))
        self.assertEqual(set(best["travail"]), set(self.here))
        self.assertFalse(self.parc.queue.rows, "rien ne reste dans la file")
        self.assertGreater(self.learning.completed, 5)

    def test_reprise_acceptee_et_sans_appareil(self):
        row = {"plan": job()["plan"], "validation": 0.2}
        row["poids"] = appareil.start_weights(row["plan"])
        saved = {"id": "x", "name": "addition", "how": "intensif", "seed": 1, "alone": True, "cycles": 1, "multiplier": 1, "at": time.time(), "etat": {"k": 90, "rounds": [], "rows": [row], "best": row, "donor": None}}
        self.assertEqual(apprentissage.clean_state(saved)["etat"]["k"], 90)
        self.here.clear()
        real = time.monotonic
        with patch.object(apprentissage.time, "monotonic", lambda: real() * 60), self.assertRaises(ValueError):
            self.learning.intensive("addition", TASK, 1)

    def test_les_experiences_s_enchainent(self):
        with patch.object(self.learning, "launch") as launch:
            self.learning.last_run = time.time() - 5
            self.assertTrue(self.learning.due())
            self.assertEqual(launch.call_args.args[1], "intensif")
            first = launch.call_args.args[0]
            self.learning.due()
            self.assertNotEqual(launch.call_args.args[0], first, "les exercices tournent")
            self.learning.outcome = "stopped"
            self.assertFalse(self.learning.due(), "arrêtée par la personne : elle attend")
            self.learning.outcome = "finished"
            self.learning.stop()
            self.assertFalse(self.learning.due(), "arrêtée entre deux expériences : elle attend aussi")
            self.learning.halted = 0
            self.assertTrue(self.learning.due())
            self.here.clear()
            self.assertFalse(self.learning.due(force=True))


class LinkedTests(Base):
    """Un vrai appareil relié, puis le partage de la relecture et de l'index."""
    def test_vrai_appareil_en_intensif(self):
        self.parc.switch(True)
        self.parc.start()
        c = self.join("Un")
        self.assertTrue(until(lambda: self.parc.device(c["id"])["bench"].get("sha"), 60))
        self.parc.config["mode"] = "intensif"
        self.state.evolutive.store = None
        self.assertTrue(until(lambda: self.parc.learning.running and self.parc.learning.completed >= 1, 100), self.parc.learning.view())
        self.assertEqual(self.parc.learning.run["how"], "intensif")
        self.parc.halt()
        self.assertTrue(until(lambda: not self.parc.learning.running))
        time.sleep(4)
        self.assertFalse(self.parc.learning.running, "« Arrêt d'urgence » n'est pas suivi d'un nouveau départ")

    def linked_pc(self, gives):
        i = "a" * 16
        self.parc.config.update(on=True, mode="intensif")
        self.parc.config["devices"].append({"id": i, "name": "Salon", "hash": "", "limits": {}, "info": {"engine": True}, "bench": {"sha": 1}, "partage": {"donne": gives, "recoit": [], "partout": []}})
        self.parc.live[i] = {"seen": time.monotonic() + 1e6, "ia_pc": {"nom": "grande", "gb": 20.0, "sens": ["m1"]}}
        self.state.engine.model_items = lambda: [{"name": "embeddinggemma:latest", "digest": "m1"}]
        return i

    def test_rien_ne_part_sans_accord(self):
        i = self.linked_pc(["fiches"])
        self.assertEqual(list(self.parc.judges("fiches")), [i])
        self.assertEqual(self.parc.judges("skills"), {})
        self.assertEqual(self.parc.judges("documents"), {})
        self.assertEqual(list(self.parc.senses("fiches", "embeddinggemma")), [i])
        self.assertEqual(self.parc.senses("fiches", "autre"), {}, "autre modèle : vecteurs incomparables")
        self.parc.config["mode"] = "auto"
        self.assertEqual(self.parc.judges("fiches"), {})

    def answer(self, i, result):
        def go():
            t = self.parc.queue.wait_task(i, 10, self.parc.fits(i))
            self.parc.queue.finish(i, t["id"], result)
        threading.Thread(target=go, daemon=True).start()

    def test_relire_et_indexer_chez_l_autre(self):
        i = self.linked_pc(["fiches"])
        self.answer(i, {"texte": '{"avis":"bonne"}', "ia": "grande"})
        data, who = self.parc.judges("fiches")[i]("consigne", "texte", 100, lambda: None)
        self.assertEqual((data, who), ({"avis": "bonne"}, "grande, sur Salon"))
        self.assertFalse(self.parc.fits(i)({"kind": "reseau", "only": ""}), "il reste libre pour la fiche suivante")
        self.answer(i, {"vecteurs": [[1.0, 2.0]]})
        self.assertEqual(self.parc.senses("fiches", "embeddinggemma")[i](["a"], lambda: None), [[1.0, 2.0]])
        self.answer(i, {"vecteurs": [["x"]]})
        with self.assertRaises(ValueError):
            self.parc.senses("fiches", "embeddinggemma")[i](["a"], lambda: None)

    def test_informations_recues_nettoyees(self):
        self.assertNotIn("sens", clean_ia({"nom": "a", "gb": 1, "sens": "abc"}))
        self.assertEqual(clean_ia({"nom": "a", "gb": 1, "sens": [1, "b"]})["sens"], ["1", "b"])


for name in [n for n in dir(Base) if n.startswith("test_")]:       # seuls les essais écrits ici, pas ceux dont on reprend la mise en place
    if name not in vars(LinkedTests):
        setattr(LinkedTests, name, None)
del Base


class FarReviewTests(unittest.TestCase):
    def test_deux_pc_vident_la_file_une_seule_fois(self):
        from atlas.relecture import Reviewer
        r = Reviewer.__new__(Reviewer)
        r.todo, r.away, r.crew, r.paused, r.done, r.errors, r.note, r.now, r.saved = OrderedDict((str(k), False) for k in range(20)), set(), {}, False, 0, 0, "", "", time.monotonic()
        r.lock, r.cancel, r.closing, r.share = threading.RLock(), threading.Event(), threading.Event(), types.SimpleNamespace(halted=False)
        r.allowed, r.check, r._save, seen = lambda: True, lambda: None, lambda reviews=False: None, []
        r.judges = lambda kind: {"salon": lambda *a: None} if kind == "skills" else {}

        def one(ident, redo, ask=None):
            time.sleep(0.02)
            seen.append((ident, ask is not None))
            return {"id": ident}, True, ""
        r._one = one
        r._work()
        self.assertEqual(sorted(int(i) for i, _ in seen), list(range(20)), "chaque fiche une seule fois")
        self.assertEqual({far for _, far in seen}, {True, False})
        self.assertEqual((r.done, r.todo, r.away), (20, {}, set()))


if __name__ == "__main__":
    unittest.main()
