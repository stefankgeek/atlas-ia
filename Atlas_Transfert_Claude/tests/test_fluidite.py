"""v0.57.0 : les tâches de fond laissent Windows fluide, le moteur garde moins de mémoire et passe après les autres programmes."""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from atlas import fluidite, ollama
from atlas.background import EngineShare, Job, Stopped


class Engine:
    """Moteur imité : écrit jusqu'à ce qu'on le laisse finir ou qu'on le coupe."""

    def __init__(self):
        self.cancel_event, self.finish, self.calls, self.cuts = threading.Event(), threading.Event(), 0, 0

    def resolve(self, model):
        return "essai", 8192, None, None

    def chat(self, *a, **k):
        self.calls += 1
        while not self.finish.is_set():
            if self.cancel_event.wait(0.01):
                self.cuts += 1
                raise RuntimeError("coupé")
        return '{"ok": true}'


class Work(Job):
    FILE, DEFAULT = "essai.json", {"enabled": True, "every_hours": 1, "start_hour": 0, "end_hour": 0}
    clean = staticmethod(lambda d: {k: d[k] for k in Work.DEFAULT})
    result = None

    def begin(self):
        self.go()

    def go(self):
        self.launch("Lecture", self.work)

    def work(self):
        try:
            self.result = self.share.ask(self, "", "")
        except Stopped:
            self.result = "arrêt"


class Reading(Work):
    ALWAYS_PATIENT = True


def until(test, seconds=6):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if test():
            return True
        time.sleep(0.01)
    return False


class FluidityTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path, self.idle, self.full = Path(folder.name), 0, False
        self.engine = Engine()
        self.share = EngineShare(self.engine, threading.Lock())
        self.calm = fluidite.Fluidity(self.path, self.share, lambda: self.idle, lambda: self.full, every=0.02)
        self.addCleanup(self.calm.close)

    def job(self, kind=Work):
        job = kind(self.path, self.share)
        self.addCleanup(job.halt)
        return job

    def test_depart_automatique_attend_puis_reprend(self):
        job = self.job()
        self.assertTrue(job.tick())
        self.assertTrue(until(lambda: job.message == Job.RESTING))
        self.assertEqual(self.engine.calls, 0)
        self.assertTrue(self.share.lock.acquire(blocking=False), "le chat doit rester libre")
        self.share.lock.release()
        self.idle = 999
        self.engine.finish.set()
        self.assertTrue(until(lambda: not job.running))
        self.assertEqual(job.result, {"ok": True})

    def test_retour_de_la_personne_coupe_et_refait(self):
        self.idle, job = 999, self.job(Reading)
        job.go()
        self.assertTrue(until(lambda: self.share.holder is job))
        self.idle = 0
        self.assertTrue(until(lambda: self.engine.cuts == 1 and job.message == Job.RESTING))
        self.assertFalse(self.engine.cancel_event.is_set(), "la coupure ne doit pas viser la réponse suivante")
        self.idle = 999
        self.engine.finish.set()
        self.assertTrue(until(lambda: not job.running))
        self.assertEqual(job.result, {"ok": True})

    def test_lancement_a_la_main_et_pleine_vitesse_n_attendent_pas(self):
        self.engine.finish.set()
        job = self.job()
        job.go()
        self.assertTrue(until(lambda: not job.running))
        self.assertEqual(job.result, {"ok": True})
        self.calm.configure({"background": "pleine"})
        long = self.job(Reading)
        long.go()
        self.assertTrue(until(lambda: not long.running))
        self.assertEqual(long.result, {"ok": True})

    def test_arret_pendant_l_attente(self):
        job = self.job(Reading)
        job.go()
        self.assertTrue(until(lambda: job.resting))
        job.halt()
        self.assertTrue(until(lambda: not job.running))
        self.assertEqual(job.result, "arrêt")

    def test_une_reponse_du_chat_n_est_jamais_coupee(self):
        self.share.rest(self.job(Reading))
        self.assertFalse(self.engine.cancel_event.is_set())

    def test_plein_ecran_et_mesure_absente(self):
        self.idle = 999
        self.assertFalse(self.calm.must_wait())
        self.full = True
        self.assertTrue(self.calm.must_wait())
        self.idle = None
        self.assertFalse(self.calm.must_wait())
        self.assertFalse(self.calm.view()["available"])

    def test_reglage(self):
        self.assertEqual(fluidite.load(self.path)["background"], "attendre")
        self.calm.configure({"background": "pleine"})
        self.assertEqual(json.loads((self.path / fluidite.FILE).read_text(encoding="utf-8")), {"background": "pleine"})
        with self.assertRaises(ValueError):
            self.calm.configure({"background": "vite"})


class EngineTest(unittest.TestCase):
    def test_memoire_gardee_par_le_moteur(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("LLAMA_ARG_CACHE_RAM", None)
            self.assertEqual(ollama.environment()["LLAMA_ARG_CACHE_RAM"], "1024")
            os.environ["LLAMA_ARG_CACHE_RAM"] = "4096"
            self.assertEqual(ollama.environment()["LLAMA_ARG_CACHE_RAM"], "4096")

    @unittest.skipUnless(os.name == "nt", "Windows seulement")
    def test_windows_mesure_et_priorite(self):
        self.assertGreaterEqual(fluidite.idle_seconds(), 0)
        self.assertIsInstance(fluidite.full_screen(), bool)
        show = "import ctypes;k=ctypes.windll.kernel32;k.GetCurrentProcess.restype=ctypes.c_void_p;k.GetPriorityClass.argtypes=[ctypes.c_void_p];print(k.GetPriorityClass(k.GetCurrentProcess()),flush=True)"
        # Comme Ollama : un enfant demandé au-dessus de la normale (0x8000).
        parent = f"import subprocess,sys;input();print(subprocess.run([sys.executable,'-c',{show!r}],creationflags=0x8000,capture_output=True,text=True).stdout)"
        proc = subprocess.Popen([sys.executable, "-c", parent], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.assertTrue(ollama.bind_to_parent(proc))
        self.assertEqual(int(proc.communicate("\n", timeout=60)[0]), 0x4000)


if __name__ == "__main__":
    unittest.main()
