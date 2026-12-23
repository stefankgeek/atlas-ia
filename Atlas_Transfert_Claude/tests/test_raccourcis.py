"""Tests v0.9.8 : réparation des anciens raccourcis Windows d'Atlas."""
import os
import unittest
from pathlib import Path
from unittest.mock import patch
from atlas import raccourcis

APP = Path("/opt/Atlas IA")


class RaccourcisTests(unittest.TestCase):
    def r(self, target, arguments="", icon="", path="C:/Bureau/Atlas IA.lnk"):
        return {"path": path, "target": str(target), "arguments": arguments, "icon": icon}

    def test_ancien_raccourci_bat_vers_exe(self):
        icone = f"{APP / 'Atlas-IA.exe'},0"
        res = raccourcis.corrections([self.r(APP / "DEMARRER.bat", icon=r"%SystemRoot%\system32\shell32.dll,0")], APP)
        self.assertEqual(res, [{"path": "C:/Bureau/Atlas IA.lnk", "target": str(APP / "Atlas-IA.exe"), "workdir": str(APP), "icon": icone}])

    def test_mode_console_garde_sa_cible(self):
        res = raccourcis.corrections([self.r(APP / "DEMARRER.bat", arguments="/console")], APP)
        self.assertEqual(res[0]["target"], str(APP / "DEMARRER.bat"))
        self.assertTrue(res[0]["icon"].endswith("Atlas-IA.exe,0"))

    def test_raccourci_correct_ou_etranger_inchange(self):
        ok = self.r(APP / "Atlas-IA.exe", icon=f"{APP / 'Atlas-IA.exe'},0")
        autres = [self.r("C:/Discord/Update.exe"), self.r(APP / "METTRE_A_JOUR.bat"), self.r("/autre/Atlas IA/DEMARRER.bat"), {"path": "x.lnk"}]
        self.assertEqual(raccourcis.corrections([ok] + autres, APP), [])

    def test_exe_sans_icone_corrige(self):
        res = raccourcis.corrections([self.r(APP / "Atlas-IA.exe")], APP)
        self.assertEqual(len(res), 1)

    def test_rien_hors_windows(self):
        with patch.object(raccourcis.os, "name", "posix"), patch.object(raccourcis, "_powershell") as ps:
            self.assertEqual(raccourcis.reparer(APP), 0)
            ps.assert_not_called()

    @unittest.skipUnless(os.name == "nt", "PowerShell sous Windows uniquement")
    def test_accents_lus_correctement(self):
        # [char]0x00E9 = é : le script reste en ASCII, seule la sortie est vérifiée.
        self.assertEqual(raccourcis._powershell("Write-Output ('D' + [char]0x00E9 + 'marrer')", timeout=60).stdout.strip(), "Démarrer")


if __name__ == "__main__":
    unittest.main()
