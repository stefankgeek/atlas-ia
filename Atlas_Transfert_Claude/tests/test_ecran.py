"""v0.77.0 : voir l'écran, souris, clavier et jeux. Une fausse fenêtre et une fausse IA qui voit ; le vrai Bloc-notes sur Windows."""
import base64
import io
import os
import tempfile
import time
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw

from atlas import ecran, pc
from atlas.agent_outils import ToolError
from atlas.pc import Apps, Desk, available
from tests.test_pc import Fake, FakeRun


class Screen(Fake):
    """Fenêtre de 500 x 250, placée en (100, 50), avec un rectangle rouge de (300, 100) à (400, 150)."""

    def __init__(self):
        super().__init__()
        self.img = Image.new("RGB", (500, 250), "white")
        ImageDraw.Draw(self.img).rectangle((300, 100, 400, 150), fill="red")
        self.point, self.field = {"mine": True, "name": "", "secret": False}, {"name": "", "secret": False}

    def shot(self, handle):
        return self.img.copy(), 100, 50

    def at(self, x, y, handle):
        return dict(self.point)

    def focused(self):
        return self.field

    def __getattr__(self, name):
        if name in ("tap", "drag", "wheel", "typing", "press", "turn"):
            return lambda *a: self.done.append((name, *a))
        raise AttributeError(name)


class SightTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.apps, self.fake, self.asked = Apps(self.tmp.name), Screen(), []
        self.apps.add(r"C:\Apps\tableur.exe", "Tableur")
        self.apps.switch(True)
        self.apps.choose("eyes", True)
        self.answers, self.plays = {}, []
        self.desk = Desk(FakeRun(), self.apps, backend=lambda: self.fake, escape=lambda: False, pause=lambda s: None, look=self.look)
        self.addCleanup(self.desk.close)
        self.desk.choose("1")

    def look(self, system, user, images, words):
        """Vise le rouge dans l'image reçue, comme une vraie IA : la justesse des coordonnées est donc vraiment contrôlée."""
        img = Image.open(io.BytesIO(base64.b64decode(images[0]))).convert("RGB")
        kind = {ecran.SEE: "see", ecran.AIM: "aim", ecran.CHECK: "check", ecran.PLAY: "play"}[system]
        self.asked.append(kind)
        if kind == "play":
            return self.plays.pop(0) if self.plays else {"vu": "fin", "fini": True}
        if kind in self.answers:
            a = self.answers[kind]
            return a.pop(0) if isinstance(a, list) else a
        if kind == "see":
            return {"description": "Un carré rouge", "textes": ["Rouge"], "elements": []}
        red = [(x, y) for x in range(0, img.width, 4) for y in range(0, img.height, 4) if img.getpixel((x, y)) == (255, 0, 0)]
        if kind == "aim":
            return {"trouve": True, "x": sum(p[0] for p in red) / len(red), "y": sum(p[1] for p in red) / len(red)}
        return {"sous": "Rouge", "ok": img.getpixel((img.width // 2, img.height // 2)) == (255, 0, 0)}

    def click(self, target="le carré rouge", **k):
        why = self.desk.ask_tap({"cible": target})
        return why, lambda: self.desk.tap(target, **k)

    def test_coupe_par_defaut(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertFalse(Apps(t).eyes or Apps(t).all)
        names = {t.name for t in self.desk.tools()}
        self.assertTrue({"pc_voir", "pc_cliquer_image"} <= names)
        self.assertFalse({"pc_jouer", "pc_tenir"} & names, "sans logiciel marqué « Jeu »")
        self.apps.choose("eyes", False)
        self.assertNotIn("pc_voir", {t.name for t in self.desk.tools()})
        with self.assertRaises(ToolError):
            self.desk.see()

    def test_vise_au_bon_endroit(self):
        why, go = self.click()
        self.assertEqual(why, "")
        go()
        name, x, y, how = self.fake.done[-1]
        self.assertEqual((name, how), ("tap", "gauche"))
        self.assertLess(abs(x - 450) + abs(y - 175), 8, "centre du carré, dans l'écran entier")
        self.assertEqual(self.asked, ["aim", "check"], "le point contrôlé pour l'accord sert au clic")

    def test_se_corrige_ou_renonce(self):
        self.answers["aim"] = [{"trouve": True, "x": 20, "y": 20}, {"trouve": True, "x": 700, "y": 250}]
        self.click()[1]()
        self.assertEqual(self.fake.done[-1][0], "tap")
        for bad in ({"trouve": True, "x": 20, "y": 20}, {"trouve": False}, {"trouve": True, "x": 500, "y": 900}, {"trouve": True, "x": "a"}, {}):
            self.answers["aim"] = bad
            with self.assertRaises(ToolError):
                self.click()
        self.assertEqual(sum(d[0] == "tap" for d in self.fake.done), 1)

    def test_demande_avant_ce_qui_engage(self):
        self.assertIn("Tableur", self.click("bouton Payer")[0])
        self.answers["check"] = {"sous": "Supprimer tout", "ok": True}
        self.assertIn("Supprimer", self.click("le bouton rouge")[0], "ce que l'IA lit sous la croix")
        self.answers["check"] = {"sous": "bouton", "ok": True}
        self.fake.point["name"] = "Envoyer"
        self.assertIn("Envoyer", self.click("le bouton rouge")[0], "ce que Windows dit du bouton")
        self.fake.point["name"] = ""
        self.answers["check"] = {"sous": "", "ok": True}
        self.assertTrue(self.click("le bouton rouge")[0], "rien de lisible : on demande")
        self.desk.aimed = None
        self.answers["check"] = {"sous": "Payer", "ok": True}
        with self.assertRaises(ToolError):
            self.desk.tap("le bouton rouge")
        self.assertFalse(any(d[0] == "tap" for d in self.fake.done))

    def test_ecran_change_pendant_l_accord(self):
        _, go = self.click("bouton Payer")
        ImageDraw.Draw(self.fake.img).rectangle((290, 90, 410, 160), fill="black")
        with self.assertRaises(ToolError):
            go()
        self.assertEqual(self.fake.done, [])

    def test_autre_fenetre_devant(self):
        _, go = self.click()
        self.fake.point["mine"] = False
        with self.assertRaises(ToolError):
            go()
        with self.assertRaises(ToolError):
            self.click()
        with self.assertRaises(ToolError):
            self.desk.wheel("bas")
        self.assertEqual(self.fake.done, [])

    def test_champ_secret_et_entree(self):
        self.desk.typing("Bonjour")
        self.assertEqual(self.fake.done, [("typing", "Bonjour")])
        for field in ({"name": "", "secret": True}, {"name": "Mot de passe", "secret": False}):
            self.fake.field = field
            with self.assertRaises(ToolError):
                self.desk.typing("x")
        self.fake.field = {"name": "", "secret": False}
        with self.assertRaises(ToolError):
            self.desk.typing("salut\n")
        self.assertEqual(len(self.fake.done), 1)

    def test_glisser_vers_la_corbeille(self):
        self.assertTrue(self.desk.ask_drag({"depuis": "photo", "vers": "Corbeille"}))
        self.assertEqual(self.desk.ask_drag({"depuis": "photo", "vers": "album"}), "")

    def test_image_vide(self):
        self.fake.img = Image.new("RGB", (500, 250))
        with self.assertRaises(ToolError):
            self.desk.see()

    # --------------------------------------------------------------- jeux
    def test_jeu(self):
        for f in (lambda: self.desk.hold("z"), lambda: self.desk.play("avance")):
            with self.assertRaises(ToolError):
                f()
        self.apps.game("tableur", True)
        self.assertTrue(Apps(self.tmp.name).games())
        self.desk.choose("1")
        self.assertIn("pc_jouer", {t.name for t in self.desk.tools()})
        self.desk.hold("z + espace", 0.2)
        self.assertEqual(self.fake.done, [("press", ["z", "espace"], True), ("press", ["z", "espace"], False)])
        for bad in ("alt", "entree", "win", "ctrl+alt", "€"):
            with self.assertRaises(ToolError):
                self.desk.hold(bad)
        self.fake.done.clear()
        self.plays = [{"vu": "un mur", "touches": ["q"], "secondes": 0.1, "souris": [5000, 0]}, {"vu": "un coffre", "clic": [700, 250], "element": "coffre"}, {"vu": "gagné", "fini": True}]
        self.assertIn("3 image", self.desk.play("ouvre le coffre"))
        self.assertEqual([d[0] for d in self.fake.done], ["turn", "press", "press", "tap"])
        self.assertEqual(self.fake.done[0][1], 800)
        self.assertLess(abs(self.fake.done[-1][1] - 450) + abs(self.fake.done[-1][2] - 175), 4)

    def test_jeu_s_arrete_devant_un_achat(self):
        self.apps.game("tableur", True)
        self.desk.choose("1")
        self.plays = [{"clic": [700, 250], "element": "Acheter 100 pièces"}]
        self.assertIn("accord", self.desk.play("joue"))
        self.fake.point["name"] = "Payer"
        self.plays = [{"clic": [700, 250], "element": "coffre"}]
        self.assertIn("Payer", self.desk.play("joue"))
        self.assertEqual(self.fake.done, [])

    def test_touche_relachee_meme_apres_un_arret(self):
        self.apps.game("tableur", True)
        self.desk.choose("1")

        class Stop(FakeRun):
            n = 0

            def check(self):
                self.n += 1
                if self.n > 3:
                    raise RuntimeError("arrêt")
        self.desk.run = Stop()
        with self.assertRaises(RuntimeError):
            self.desk.hold("z", 5)
        self.assertEqual(self.fake.done[-1], ("press", ["z"], False))

    # --------------------------------------------------------------- tous mes logiciels
    def test_tous_mes_logiciels(self):
        self.apps.choose("all", True)
        self.fake.open += [{"id": 5, "title": "Fichiers", "exe": r"C:\Windows\explorer.exe"}, {"id": 6, "title": "Projet", "exe": r"C:\x\Code.exe"}, {"id": 7, "title": "?", "exe": ""}, {"id": 8, "title": "Coffre", "exe": r"C:\x\KeePassXC.exe"}]
        text = self.desk.list_windows()
        self.assertIn("Journal intime", text)
        for no in ("Fichiers", "Projet", "[7]", "Coffre", "secrets"):
            self.assertNotIn(no, text)
        menu = [{"exe": r"C:\x\Paint.exe", "name": "Paint"}, {"exe": r"C:\Windows\explorer.exe", "name": "Explorateur"}]
        with patch.object(pc, "installed", return_value=menu):
            self.assertEqual(self.apps.startable("paint")["exe"], r"C:\x\Paint.exe")
            for no in ("Explorateur", r"C:\pièges\virus.exe", "cmd", ""):
                self.assertIsNone(self.apps.startable(no), no)
        self.apps.choose("all", False)
        self.assertNotIn("Journal", self.desk.list_windows())


@unittest.skipUnless(available() and os.environ.get("ATLAS_TEST_PC"), "Demande Windows et une session ouverte")
class WindowsTests(unittest.TestCase):
    def test_bloc_notes_a_l_image(self):
        """Vraie image, vraie souris, vraies touches. L'IA est remplacée par « le milieu de l'image »."""
        def look(system, user, images, words):
            img = Image.open(io.BytesIO(base64.b64decode(images[0]))).convert("RGB")
            if system == ecran.AIM:
                used = [x for x in range(0, 1000, 5) if img.getpixel((x, 5)) != (128, 128, 128)], [y for y in range(0, 1000, 5) if img.getpixel((5, y)) != (128, 128, 128)]
                return {"trouve": True, "x": max(used[0]) / 2, "y": max(used[1]) / 2}
            return {"sous": "zone de texte", "ok": True}
        with tempfile.TemporaryDirectory() as t:
            apps = Apps(t)
            apps.add("notepad.exe", "Bloc-notes")
            apps.switch(True)
            apps.choose("eyes", True)
            apps.game("notepad", True)
            d = Desk(FakeRun(), apps, look=look)
            try:
                d.launch("Bloc-notes")
                time.sleep(1)
                img, _, _ = d._shot()
                print("image", img.size)
                self.assertGreater(img.width, 200)
                self.assertEqual(d.ask_tap({"cible": "la zone de texte"}), "")
                d.tap("la zone de texte")
                d.typing("Bonjour {Atlas}")
                d.hold("espace", 0.05)
                d.hold("7", 0.05)
                d.wheel("bas", 2)
                time.sleep(1)
                text = d.read()
                print(text)
                self.assertIn("Bonjour {Atlas} ", text)
            finally:
                d.close()
                os.system("taskkill /f /im notepad.exe >nul 2>&1")


if __name__ == "__main__":
    unittest.main()
