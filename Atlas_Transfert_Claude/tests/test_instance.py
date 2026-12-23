"""Un seul Atlas à la fois sur les mêmes données (atlas/instance.py), avec de vrais processus."""
import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from atlas import instance

ROOT = Path(__file__).resolve().parent.parent


class InstanceTests(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.data = Path(self.td.name) / "données"
        self.procs = []

    def tearDown(self):
        for p in self.procs:
            if p.poll() is None:
                p.kill()
            p.communicate()
        self.td.cleanup()

    def launch(self):
        p = subprocess.Popen([sys.executable, "lancer.py", "--no-browser", "--no-ollama", "--data-dir", str(self.data)],
                             cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.procs.append(p)
        return p

    def wait_open(self, p):
        end = time.time() + 60
        while time.time() < end and p.poll() is None:
            if instance.running(self.data).get("url"):
                return
            time.sleep(0.1)
        self.fail("Atlas ne s'est pas ouvert")

    def test_verrou(self):
        first = instance.acquire(self.data)
        instance.announce(first, "http://127.0.0.1:1/")
        self.assertIsNone(instance.acquire(self.data))
        self.assertEqual(instance.running(self.data)["url"], "http://127.0.0.1:1/")   # lisible malgré le verrou
        first.close()
        again = instance.acquire(self.data)                                           # fichier resté sur le disque
        self.assertIsNotNone(again)
        again.close()

    def test_second_lancement_refuse_puis_reprise(self):
        first = self.launch()
        self.wait_open(first)
        self.assertEqual(self.launch().wait(60), instance.ALREADY_RUNNING)
        self.assertIsNone(first.poll())
        self.assertTrue(instance.close(self.data))            # « le fermer et continuer ici »
        first.wait(20)
        self.assertIsNotNone(first.poll())
        free = instance.acquire(self.data)
        self.assertIsNotNone(free)
        free.close()

    def test_ne_ferme_pas_un_autre_programme(self):
        other = subprocess.Popen([sys.executable, "-c", "import time;time.sleep(60)"])
        self.procs.append(other)
        held = instance.acquire(self.data)
        held.write(json.dumps({"pid": other.pid, "url": ""}))
        held.flush()
        self.assertFalse(instance.close(self.data))
        self.assertIsNone(other.poll())
        held.close()


if __name__ == "__main__":
    unittest.main()
