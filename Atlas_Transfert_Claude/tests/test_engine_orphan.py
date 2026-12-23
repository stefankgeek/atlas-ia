"""v0.8.10-0.8.11 : reprise d'un moteur Ollama orphelin sur 11435 et mémoire GPU AMD/Intel."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from atlas import ollama
from atlas.resources import model_profile


class Orphan(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_port_occupe_par_ollama_orphelin_relance(self):
        eng = ollama.Engine(self.path)
        busy = iter([True, False])  # occupé au démarrage, libre après l'arrêt
        child = mock.Mock(pid=4321); child.poll.return_value = None
        with mock.patch.object(ollama, "port_busy", side_effect=lambda: next(busy, False)), \
             mock.patch.object(ollama, "listening_pids", return_value=[999]), \
             mock.patch.object(ollama, "_image_name", return_value="ollama.exe"), \
             mock.patch.object(ollama, "_kill") as kill, \
             mock.patch.object(ollama, "executable", return_value="ollama"), \
             mock.patch.object(ollama.subprocess, "Popen", return_value=child), \
             mock.patch.object(ollama, "bind_to_parent"), mock.patch.object(ollama.atexit, "register"):
            eng.start()
        kill.assert_called_once_with(999)
        self.assertTrue(eng.ready())
        self.assertEqual((self.path / ollama.PIDFILE).read_text(), "4321")

    def test_programme_inconnu_jamais_arrete(self):
        eng = ollama.Engine(self.path)
        with mock.patch.object(ollama, "port_busy", return_value=True), \
             mock.patch.object(ollama, "listening_pids", return_value=[999]), \
             mock.patch.object(ollama, "_image_name", return_value="autre.exe"), \
             mock.patch.object(ollama, "_kill") as kill, \
             mock.patch.object(ollama.subprocess, "Popen") as popen:
            eng.start()
        kill.assert_not_called(); popen.assert_not_called()
        self.assertFalse(eng.ready())
        self.assertIn("11435", eng.status_message)

    def test_netstat_windows(self):
        out = ("  TCP    127.0.0.1:11435        0.0.0.0:0              LISTENING       7788\n"
               "  TCP    127.0.0.1:11434        0.0.0.0:0              LISTENING       1111\n"
               "  TCP    127.0.0.1:50000        127.0.0.1:11435        ESTABLISHED     2222\n")
        with mock.patch.object(ollama.os, "name", "nt"), \
             mock.patch.object(ollama.subprocess, "run", return_value=mock.Mock(stdout=out.encode())):
            self.assertEqual(ollama.listening_pids(), [7788])

    def test_netstat_windows_francais_cp850(self):
        # Windows en français : « ÉCOUTE » encodé en cp850 (octet 0x90), qui plantait le décodage UTF-8 en v0.8.10.
        out = ("  TCP    127.0.0.1:11435        0.0.0.0:0              ÉCOUTE          7788\r\n"
               "  TCP    127.0.0.1:50000        127.0.0.1:11435        ÉTABLIE         2222\r\n").encode("cp850")
        with mock.patch.object(ollama.os, "name", "nt"), \
             mock.patch.object(ollama.subprocess, "run", return_value=mock.Mock(stdout=out)):
            self.assertEqual(ollama.listening_pids(), [7788])

    def test_nettoyage_en_echec_ne_casse_pas_le_demarrage(self):
        eng = ollama.Engine(self.path)
        with mock.patch.object(ollama, "port_busy", return_value=True), \
             mock.patch.object(ollama, "reclaim_orphan", side_effect=AttributeError("x")):
            eng.start()
        self.assertFalse(eng.ready())
        self.assertIn("11435", eng.status_message)


class AmdBudget(unittest.TestCase):
    def test_carte_amd_compte_pour_le_modele(self):
        hw = {"ram": 32, "ram_free": 10, "gpu": []}
        self.assertFalse(model_profile(hw, 9.3)["fit"])
        hw["gpu_other"] = [{"name": "AMD Radeon", "vram": 16, "vendor": "amd"}]
        self.assertTrue(model_profile(hw, 9.3)["fit"])


if __name__ == "__main__":
    unittest.main()
