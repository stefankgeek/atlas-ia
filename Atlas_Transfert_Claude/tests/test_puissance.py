"""v0.68.0 : « Configuration ». Puissance reliée aux autres écrans, apprentissages, Extrême, horaire, « Tout arrêter » et « Reprendre »."""
import http.client
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from atlas import arret, limits, puissance
from atlas.background import EngineShare, Job, Stopped
from atlas.fluidite import Fluidity
from atlas.learner import Learner
from atlas.puissance import PROFILES, Power
from atlas.taches import Tasks
from tests.test_fluidite import Engine, Work, until
from tests.test_online import ServerBase


def at(hour):
    return time.mktime((2027, 1, 5, hour, 0, 0, 0, 0, -1))


class WebWork(Work):
    KIND = "web"


class PowerTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path, self.now = Path(folder.name), at(12)
        self.power = self.new()

    def new(self):
        return Power(self.path, clock=lambda: self.now)

    def test_sans_reglage_rien_ne_change(self):
        self.assertIsNone(self.power.values())
        self.assertEqual((self.power.threads(), self.power.gpu(), self.power.rest(10), self.power.paused, self.power.extreme), (0, 1.0, 0, False, False))
        self.assertTrue(self.power.idle_only("web") and self.power.idle_only("site"))

    def test_le_choix_deja_fait_pour_windows_fluide_est_repris(self):
        (self.path / "fluidite.json").write_text('{"background": "pleine"}', encoding="utf-8")
        self.assertFalse(self.new().idle_only("web"))

    def test_profil_puis_curseur_puis_redemarrage(self):
        self.power.configure({"profile": "silencieux"})
        self.assertEqual(self.power.values(), PROFILES["silencieux"])
        self.power.configure({"cpu": 60})
        self.assertEqual(self.power.config["profile"], "perso")
        self.assertEqual(self.new().values(), {"cpu": 60, "gpu": 40, "ram": 25})

    def test_valeurs_refusees(self):
        for bad in ({"cpu": 5}, {"cpu": 101}, {"gpu": "50"}, {"ram": True}, {"profile": "x"}, {"extreme": 1}, {"learning": {"x": {}}}, {"learning": {"web": {"intensity": 0}}},
                    {"schedule": {"start_hour": 24}}, {"schedule": {"profile": "auto"}}):
            with self.subTest(bad), self.assertRaises(ValueError):
                self.power.configure(bad)

    def test_un_fichier_abime_ne_bloque_pas_atlas(self):
        (self.path / "puissance.json").write_text('{"cpu": "beaucoup", "learning": 3, "paused": true}', encoding="utf-8")
        p = self.new()
        self.assertIsNone(p.values())
        self.assertTrue(p.paused)

    def test_horaire_de_nuit(self):
        self.power.configure({"profile": "silencieux", "schedule": {"on": True, "start_hour": 22, "end_hour": 7, "profile": "puissant"}})
        for hour, name in ((12, "silencieux"), (22, "puissant"), (3, "puissant"), (7, "silencieux")):
            self.now = at(hour)
            self.assertEqual(self.power.values(), PROFILES[name], hour)

    def test_repos_selon_la_part_choisie(self):
        self.power.configure({"gpu": 50, "learning": {"web": {"intensity": 50}}})
        self.assertEqual(self.power.rest(10), 10)                       # moitié du temps
        self.assertEqual(self.power.rest(10, "web"), 30)                # quart du temps
        self.assertEqual(self.power.rest(10, "web", card=False), 10)    # la carte n'a pas servi
        self.assertEqual(self.power.rest(1000, "web"), puissance.REST)
        self.power.configure({"extreme": True})
        self.assertEqual(self.power.rest(10, "web"), 0)
        self.assertEqual(self.power.rest(10), 10)                       # Extrême ne concerne que les deux apprentissages

    def test_extreme_n_attend_plus_la_personne(self):
        share = EngineShare(Engine(), threading.Lock())
        calm = Fluidity(self.path, share, lambda: 0, lambda: False)
        self.addCleanup(calm.close)
        calm.power = self.power
        job = WebWork(self.path, share)
        self.addCleanup(job.halt)
        self.assertTrue(calm.waits(job))
        self.power.configure({"extreme": True})
        self.assertFalse(calm.waits(job))
        self.power.configure({"extreme": False, "learning": {"web": {"idle": False}}})
        self.assertFalse(calm.waits(job))
        calm.configure({"background": "attendre"})                      # vaut pour toutes les tâches de fond
        self.assertTrue(calm.waits(job))

    def test_tout_arreter_coupe_extreme_et_reprendre_ne_le_rallume_pas(self):
        self.power.configure({"cpu": 40, "extreme": True})
        self.power.hold({"sites": [2]})
        self.power.hold({"sites": [], "parc": None})                    # second appui
        self.assertFalse(self.power.extreme)
        with self.assertRaises(ValueError):
            self.power.configure({"extreme": True})
        again = self.new()
        self.assertTrue(again.paused)
        self.assertEqual(again.release()["sites"], [2])
        self.assertEqual((again.paused, again.extreme, again.config["cpu"]), (False, False, 40))

    def test_la_pause_entre_deux_textes_s_interrompt(self):
        engine = Engine()
        engine.finish.set()
        share = EngineShare(engine, threading.Lock())
        share.power = SimpleNamespace(rest=lambda s, k: 60, paused=False)
        job = Work(self.path, share)
        job.begin()
        self.assertTrue(until(lambda: job.pacing))
        self.assertEqual(job.message, Job.PACING)
        self.assertTrue(share.lock.acquire(timeout=1), "le chat doit pouvoir répondre pendant le repos")
        share.lock.release()
        job.halt()
        self.assertTrue(until(lambda: not job.running))
        self.assertEqual(job.result, "arrêt")

    def test_une_tache_automatique_attend_reprendre(self):
        share = EngineShare(Engine(), threading.Lock())
        share.power = self.power
        job = Work(self.path, share)
        self.addCleanup(job.halt)
        self.power.hold({})
        job.last_run = 0
        self.assertFalse(job.tick())

    def test_rappel_sonne_et_travail_attend(self):
        done = []
        tasks = Tasks(self.path, SimpleNamespace(on_end=[]), clock=lambda: self.now)
        self.addCleanup(tasks.stop.set)
        tasks.launch = lambda t, late=False: done.append(t["id"]) or True
        tasks.rows = [{"id": i, "enabled": True, "next": self.now - 1, "remind": r, "catch_up": True, "kind": "once", "tries": 0} for i, r in (("rappel", True), ("travail", False))]
        tasks._advance = lambda t, now: t.update(next=None)
        tasks.halted = lambda: True
        tasks.tick()
        self.assertEqual(done, ["rappel"])
        tasks.halted = lambda: False
        tasks.tick()
        self.assertEqual(done, ["rappel", "travail"])


class LearnerTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.learner = Learner(Path(folder.name), None)
        self.addCleanup(self.learner.close)
        self.power = self.learner.power = Power(Path(folder.name))
        self.use = True
        self.learner.calm = SimpleNamespace(in_use=lambda: self.use)
        self.learner.config.update(topics=["python"], domains=["docs.python.org"], enabled=False, last_run=1000, interval_minutes=60)

    def test_attend_que_la_personne_parte(self):
        self.learner.config["enabled"] = True
        self.assertFalse(self.learner.due(10**6))
        self.use = False
        self.assertTrue(self.learner.due(10**6))

    def test_extreme_enchaine_sans_harceler(self):
        self.power.configure({"extreme": True})
        self.assertFalse(self.learner.due(1030))
        self.assertTrue(self.learner.due(1060))
        self.learner.empty = 6                                          # plus rien de nouveau : une recherche par heure
        self.assertFalse(self.learner.due(1000 + 3599))
        self.assertTrue(self.learner.due(1000 + 3600))
        self.learner.config["topics"] = []
        self.assertFalse(self.learner.due(10**6))

    def test_arret_general(self):
        self.learner.config["enabled"] = True
        self.use = False
        self.power.hold({})
        self.assertFalse(self.learner.due(10**6))
        with self.assertRaisesRegex(ValueError, "Reprendre"):
            self.learner.trigger()


class ScreenTests(ServerBase):
    """Le vrai serveur : mêmes valeurs partout, dans les deux sens."""

    def get(self, path):
        c = http.client.HTTPConnection("127.0.0.1", self.app.server_port, timeout=20)
        self.addCleanup(c.close)
        c.request("GET", path, headers={"X-Local-Token": self.state.token})
        r = c.getresponse()
        self.assertEqual(r.status, 200)
        return json.loads(r.read())

    def view(self):
        return self.get("/api/puissance")

    def spread(self):
        s = self.state
        return s.evolutive.config["limits"]["cpu_percent_max"], (s.parc.config["limits"].get("puissance") or 0), limits.read(s.path)["cpu_threads"]

    def test_les_onglets_suivent_et_retrouvent_leurs_valeurs(self):
        cores = self.view()["cores"]
        before = self.spread()
        self.post("/api/puissance", {"profile": "equilibre"})
        self.assertEqual(self.spread(), (50, 50, max(1, round(cores * .5))))
        self.assertEqual(self.state.engine.threads(), max(1, round(cores * .5)))
        self.post("/api/evo/limits", {"limits": {"cpu_percent_max": 70}})        # réglé dans Guardian
        v = self.view()["config"]
        self.assertEqual((v["profile"], v["cpu"], v["gpu"]), ("perso", 70, 70))
        self.assertEqual(self.spread()[1], 70)
        self.post("/api/parc/appareil", {"id": "pc", "limits": {"puissance": 30}})   # puis dans le mini-datacenter
        self.assertEqual((self.view()["config"]["cpu"], self.spread()[0]), (30, 30))
        self.post("/api/puissance", {"profile": "auto"})
        self.assertEqual(self.spread(), before)
        self.assertEqual(self.state.engine.threads(), 0)

    def test_un_reglage_sans_rapport_ne_change_rien(self):
        self.post("/api/puissance", {"profile": "equilibre"})
        self.post("/api/evo/limits", {"limits": {"gpu_temp_pause_c": 70}})
        self.assertEqual(self.view()["config"]["profile"], "equilibre")

    def test_l_horaire_garde_la_main(self):
        self.post("/api/puissance", {"schedule": {"on": True, "start_hour": 0, "end_hour": 0, "profile": "silencieux"}})
        v = self.view()
        self.assertEqual((v["source"], v["values"], v["config"]["profile"]), ("horaire", PROFILES["silencieux"], "auto"))
        self.assertIn("horaire", self.post("/api/evo/limits", {"limits": {"cpu_percent_max": 80}}, status=400)["error"])
        self.assertEqual(self.spread()[0], 25)
        self.post("/api/puissance", {"schedule": {"on": False}})
        self.assertEqual(self.spread()[0], 40)

    def test_tout_arreter_puis_reprendre(self):
        s = self.state
        with s.memory.connect() as c:
            c.execute("INSERT INTO sites(url,state,created,data) VALUES('https://a.fr/','en_attente',1,'{}')")
            c.execute("INSERT INTO sites(url,state,created,data) VALUES('https://b.fr/','pause',1,'{}')")
        self.post("/api/puissance", {"extreme": True, "cpu": 40})
        with mock.patch.object(s.evolutive, "hold", return_value=True) as hold, mock.patch.object(s.evolutive, "wake") as wake:
            r = self.post("/api/stop-all", {})
            self.assertIn("Intelligence évolutive", r["stopped"])
            hold.assert_called_once()
            self.assertTrue(self.get("/api/status")["paused"])
            self.assertFalse(s.sites.tick())
            self.assertFalse(s.topics.tick())
            self.assertFalse(s.sites.running)
            self.assertIn("error", self.post("/api/puissance", {"extreme": True}, status=400))
            with s.memory.connect() as c:                       # comme si la lecture en cours avait été mise en pause
                c.execute("UPDATE sites SET state='pause' WHERE url='https://a.fr/'")
            with mock.patch.object(s.sites, "tick"):
                self.assertTrue(self.post("/api/resume-all", {})["resumed"])
                wake.assert_called_once()
                with s.memory.connect() as c:
                    self.assertEqual([r[0] for r in c.execute("SELECT state FROM sites ORDER BY url")], ["en_attente", "pause"])
                    c.execute("DELETE FROM sites")
        v = self.view()["config"]
        self.assertEqual((v["paused"], v["extreme"], v["cpu"]), (False, False, 40))

    def test_ce_qui_travaille(self):
        self.state.explorer.running, self.state.explorer._message = True, "Lit une page"
        self.addCleanup(setattr, self.state.explorer, "running", False)
        self.assertEqual(self.view()["works"], [{"name": "Explorateur web", "detail": "Lit une page"}])


if __name__ == "__main__":
    unittest.main()
