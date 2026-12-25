"""v0.34.0 : contrôle du PC. Les règles sont testées avec de fausses fenêtres ; le vrai Bloc-notes l'est sur Windows (voir WindowsTests)."""
import os
import tempfile
import threading
import time
import unittest

from atlas.agent_outils import ToolError
from atlas.pc import Apps, Desk, available, forbidden


class Fake:
    def __init__(self):
        self.done, self.open, self.front_ok = [], [{"id": 1, "title": "Budget", "exe": r"C:\Apps\tableur.exe"}, {"id": 2, "title": "secrets", "exe": r"C:\Windows\System32\cmd.exe"}, {"id": 3, "title": "Journal intime", "exe": r"C:\Apps\autre.exe"}], True
        self.rows = [("Button", "Enregistrer"), ("Button", "Somme"), ("Edit", "Cellule"), ("Edit", "Mot de passe"), ("Button", "Grisé"), ("Button", "")]

    def windows(self):
        return list(self.open)

    def launch(self, exe):
        self.done.append(("launch", exe))
        self.open.append({"id": 9, "title": "Nouveau", "exe": exe})

    def items(self, handle):
        return [{"kind": k, "name": n, "value": "", "secret": False, "enabled": n != "Grisé", "key": i} for i, (k, n) in enumerate(self.rows)]

    def front(self, handle):
        return self.front_ok

    def click(self, x):
        self.done.append(("click", x["name"]))

    def write(self, x, text):
        self.done.append(("write", x["name"], text))

    def key(self, code):
        self.done.append(("key", code))

    def close(self):
        pass


class FakeRun:
    def check(self):
        pass


class RuleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.apps, self.fake = Apps(self.tmp.name), Fake()
        self.apps.add(r"C:\Apps\tableur.exe", "Tableur")
        self.apps.switch(True)
        self.desk = Desk(FakeRun(), self.apps, backend=lambda: self.fake, escape=lambda: False, pause=lambda s: None)

    def tearDown(self):
        self.desk.close()
        self.tmp.cleanup()

    def test_logiciels_interdits(self):
        for bad in ("cmd.exe", r"C:\Windows\System32\WindowsPowerShell\v1.0\PowerShell.exe", "regedit.exe", "KeePassXC.exe", "Atlas-IA.exe", "python3.13.exe", "chrome.exe", "SystemSettings.exe", "wt.exe"):
            self.assertTrue(forbidden(bad), bad)
            with self.assertRaises(ValueError):
                self.apps.add(bad)
        self.assertFalse(forbidden("notepad.exe"))
        with self.assertRaises(ValueError):
            self.apps.add("a|b")

    def test_coupe_par_defaut(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertFalse(Apps(t).on)
            with self.assertRaises(ToolError):
                Desk(FakeRun(), Apps(t), backend=Fake).list_windows()
        self.assertTrue(Apps(self.tmp.name).on)

    def test_seulement_les_fenetres_autorisees(self):
        text = self.desk.list_windows()
        self.assertIn("Budget", text)
        self.assertNotIn("Journal", text)
        self.assertNotIn("secrets", text)
        for bad in ("2", "3"):
            with self.assertRaises(ToolError):
                self.desk.choose(bad)
        with self.assertRaises(ToolError):
            self.desk.launch("autre.exe")
        with self.assertRaises(ToolError):
            self.desk.read()

    def test_actions(self):
        d = self.desk
        self.assertIn("[1] Button « Enregistrer »", d.choose("1"))
        self.assertIn("Enregistrer", d.ask_click({"numero": 1}))
        self.assertEqual(d.ask_click({"numero": 2}), "")
        self.assertTrue(d.ask_click({"numero": 6}))
        d.click(2)
        d.write(3, "42")
        with self.assertRaises(ToolError):
            d.write(4, "secret")
        with self.assertRaises(ToolError):
            d.click(5)
        self.assertTrue(d.ask_key({"touche": "Entrée"}))
        self.assertEqual(d.ask_key({"touche": "Tab"}), "")
        for bad in ("alt+f4", "win+r", "ctrl+alt+suppr"):
            with self.assertRaises(ToolError):
                d.key(bad)
        d.key("ctrl+c")
        self.assertEqual(self.fake.done, [("click", "Somme"), ("write", "Cellule", "42"), ("key", "{Ctrl}c")])

    def test_fenetre_changee_entre_lecture_et_clic(self):
        self.desk.choose("1")
        self.fake.rows[1] = ("Button", "Tout supprimer")
        with self.assertRaises(ToolError):
            self.desk.click(2)
        self.fake.rows[1] = ("Button", "Somme")
        self.fake.front_ok = False
        with self.assertRaises(ToolError):
            self.desk.click(2)
        self.fake.open[0] = {"id": 1, "title": "x", "exe": "cmd.exe"}       # même numéro, autre programme
        with self.assertRaises(ToolError):
            self.desk.click(2)
        self.assertEqual(self.fake.done, [])

    def test_autorisation_retiree_en_route(self):
        self.desk.choose("1")
        self.apps.switch(False)
        with self.assertRaises(ToolError):
            self.desk.click(2)

    def test_echap(self):
        stopped = threading.Event()
        d = Desk(FakeRun(), self.apps, stop_all=stopped.set, backend=lambda: self.fake, escape=lambda: True)
        d.list_windows()
        self.assertTrue(stopped.wait(3))
        d.close()


@unittest.skipUnless(available() and os.environ.get("ATLAS_TEST_PC"), "Demande Windows et une session ouverte")
class WindowsTests(unittest.TestCase):
    def test_bloc_notes(self):
        with tempfile.TemporaryDirectory() as t:
            apps = Apps(t)
            apps.add("notepad.exe", "Bloc-notes")
            apps.switch(True)
            d = Desk(FakeRun(), apps)
            try:
                text = d.launch("Bloc-notes")
                print(text)
                n = next(n for n, x in d.items.items() if x["kind"] in ("Document", "Edit"))
                d.write(n, "Bonjour d'Atlas")
                time.sleep(1)
                self.assertIn("Bonjour d'Atlas", d.read())
            finally:
                d.close()
                os.system("taskkill /f /im notepad.exe >nul 2>&1")


if __name__ == "__main__":
    unittest.main()
