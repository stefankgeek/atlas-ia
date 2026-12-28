import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from atlas import strata_updates as updates
from atlas.local_backend import configure


class MaintenanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.folder = self.root / "Strata de test"
        self.folder.mkdir()
        self.data = self.root / "atlas"
        self.data.mkdir()
        for name in ("update.sh", "setup.sh", "UPDATE.bat", "START-HERE.bat"):
            (self.folder / name).write_text("exit 0\n")
        self.m = updates.Maintenance(self.data)

    def test_refus_sans_confirmation_et_port_occupe(self):
        with patch("atlas.strata_updates.subprocess.Popen") as popen:
            with self.assertRaises(ValueError):
                self.m.start(str(self.folder))
            with patch("atlas.strata_updates._occupied", return_value=True) as occupied:
                configure(self.data, {"profile": "strata", "port": 8765})
                with self.assertRaises(ValueError):
                    self.m.start(str(self.folder), True)
                occupied.assert_called_once_with(8765)
            popen.assert_not_called()

    def test_processus_suivi_et_pas_de_double_lancement(self):
        proc = Mock(pid=99999999)
        proc.poll.return_value = None
        with patch("atlas.strata_updates._occupied", return_value=False), patch("atlas.strata_updates.subprocess.Popen", return_value=proc) as popen, patch.dict(os.environ, {"ATLAS_STRATA_API_KEY": "test-key-not-real"}):
            self.assertTrue(self.m.start(str(self.folder), True)["running"])
            self.assertEqual(popen.call_args.kwargs["cwd"], self.folder.resolve())
            self.assertNotIn("ATLAS_STRATA_API_KEY", popen.call_args.kwargs["env"])
            with self.assertRaises(ValueError):
                self.m.start(str(self.folder), True)
            self.assertEqual(popen.call_count, 1)
            proc.poll.return_value = 0
            status = self.m.view()
            self.assertFalse(status["running"])
            self.assertEqual(status["exit_code"], 0)
            self.assertIn("ZIP", status["message"])
            self.assertEqual(updates.Maintenance(self.data).view()["exit_code"], 0)

    def test_echec_non_valide(self):
        proc = Mock(pid=99999999)
        proc.poll.return_value = 5
        with patch("atlas.strata_updates._occupied", return_value=False), patch("atlas.strata_updates.subprocess.Popen", return_value=proc):
            result = self.m.start(str(self.folder), True)
        self.assertEqual(result["exit_code"], 5)
        self.assertIn("échoué", result["message"])

    def test_chemin_inexistant_ou_redirige(self):
        with self.assertRaises(ValueError):
            updates.installation("relative")
        with self.assertRaises(ValueError):
            updates.installation(self.root)
        (self.folder / ("UPDATE.bat" if os.name == "nt" else "update.sh")).unlink()
        with self.assertRaises(ValueError):
            updates.installation(self.folder)

    @unittest.skipUnless(shutil.which("git"), "Git absent")
    def test_verification_origine_git(self):
        subprocess.run(["git", "init", "-q", str(self.folder)], check=True)
        subprocess.run(["git", "-C", str(self.folder), "remote", "add", "origin", "https://example.com/strata"], check=True)
        with self.assertRaises(ValueError):
            updates.installation(self.folder)
        subprocess.run(["git", "-C", str(self.folder), "remote", "set-url", "origin", "https://github.com/T-Crypt/strata.git"], check=True)
        self.assertTrue(updates.installation(self.folder)[1])

    @unittest.skipIf(os.name == "nt", "Console Windows testée par Popen simulé")
    def test_vrai_script_local_harmless(self):
        (self.folder / "update.sh").write_text("printf 'test local\\n'\nexit 0\n")
        with patch("atlas.strata_updates._occupied", return_value=False):
            self.m.start(str(self.folder), True)
        for _ in range(100):
            if not self.m.view()["running"]:
                break
            time.sleep(.02)
        self.assertEqual(self.m.view()["exit_code"], 0)
        self.assertIn("test local", (self.data / "strata-update.log").read_text())


if __name__ == "__main__":
    unittest.main()
