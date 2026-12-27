"""v0.62.0 : le même logo animé au démarrage du PC et sur le téléphone, aux couleurs du thème choisi."""
import re
import threading
import tempfile
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from atlas import interface, telephone

STATIC = Path(telephone.__file__).parent / "static"
BUREAU = Path(__file__).parents[2] / "bureau"
PHONE = (STATIC / "telephone.html").read_text(encoding="utf-8")


def logo(html):
    """Le dessin du logo, sans ses retours à la ligne ni la barre de son adresse."""
    found = re.search(r'<div id="logo".*?</div>', html, re.S)
    return re.sub(r">\s+<", "><", found[0]).replace("/favicon.svg", "favicon.svg")


class LogoTests(unittest.TestCase):
    def setUp(self):
        if not BUREAU.is_dir():
            self.skipTest("Sources de la fenêtre absentes de cette installation.")
        self.page = (BUREAU / "ui/index.html").read_text(encoding="utf-8")

    def test_le_meme_logo_partout(self):
        self.assertEqual(logo(self.page), logo(PHONE))

    def test_la_fenetre_de_demarrage_embarque_ses_feuilles(self):
        build = (BUREAU / "src-tauri/build.rs").read_text(encoding="utf-8")
        for name in re.findall(r'(?:href|src)="([\w.-]+)"', self.page):
            self.assertIn(f'"{name}"', build)
            self.assertTrue((STATIC / name).is_file(), name)

    def test_chaque_theme_est_reconnu_au_demarrage(self):
        """Le programme ne donne que le nom du thème : ce nom doit être celui de ses couleurs, ou « clair » et « sombre »."""
        for theme, (mode, palette) in interface.ATTRIBUTES.items():
            self.assertRegex(theme, r"^[a-z]+$")
            if palette:
                self.assertEqual(theme, palette)
            else:
                self.assertIn(f'{theme}: "{mode}"', self.page)


class PhoneTests(unittest.TestCase):
    def test_la_page_du_telephone_prend_le_theme_du_pc(self):
        with tempfile.TemporaryDirectory() as folder:
            phone = telephone.Phone(folder, None)
            server = ThreadingHTTPServer(("127.0.0.1", 0), telephone.make_handler(phone, "pc.essai.ts.net"))
            threading.Thread(target=server.serve_forever, daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)

            def get(path):
                r = urllib.request.Request(f"http://127.0.0.1:{server.server_port}{path}", headers={"Host": f"pc.essai.ts.net:{telephone.OUTSIDE}"})
                with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=10) as answer:
                    return answer.read().decode()
            self.assertIn('<html lang="fr">', get("/"))
            interface.save(folder, {"theme": "carbone", "expert": True})
            self.assertIn('<html lang="fr" data-theme="dark" data-palette="carbone">', get("/"))
            for path in re.findall(r'(?:href|src)="(/[\w.-]+)"', PHONE):
                self.assertTrue(get(path), path)


if __name__ == "__main__":
    unittest.main()
