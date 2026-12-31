"""v0.21.0 : manuel intégré. Aucun modèle, aucune connexion."""
import http.client
import json
import re
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas.manual import IMAGES, Manual, live, manual
from tests.test_online import ServerBase

STATIC = Path(__file__).parents[1] / "atlas" / "static"
HTML = (STATIC / "index.html").read_text(encoding="utf-8")
LIVE = {"ip", "interface", "dossier", "version", "materiel", "modele", "contexte", "enligne"}


class SheetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = Manual()

    def test_chaque_reglage_a_sa_fiche(self):
        fields = set(re.findall(r'<(?:input|select|textarea)\b[^>]*\bid="([^"]+)"', HTML)) - {"manual-question"}
        explained = {r for s in self.m.sheets.values() for r in s["reglages"]}
        self.assertEqual(fields - explained, set(), "réglages sans fiche dans atlas/manuel")
        self.assertEqual(explained - fields, set(), "fiches de réglages qui n'existent plus")

    def test_fiches_completes(self):
        for sid, s in self.m.sheets.items():
            with self.subTest(sid):
                self.assertRegex(sid, r"^[a-z0-9-]+$")
                self.assertTrue(s["titre"] and s["texte"] and s["comment"] and s["exemple"] and s["questions"])
                self.assertEqual([v for v in s["voir"] if v not in self.m.sheets], [])
                self.assertIn(s["valeur"], LIVE | {""})
                # La fenêtre de désinstallation n'est pas dans la page : sa photo vient de outils/test_desinstallation.py (Windows).
                self.assertEqual(bool(s["image"]), bool(s["montre"]) or s["id"] == "desinstaller", "lance outils/captures_manuel.py")
                for name in re.findall(r"#([\w-]+)", s["montre"]):
                    self.assertIn(f'id="{name}"', HTML)
                if " " in s["montre"]:             # élément ajouté après l'ouverture : il faut nommer sa fenêtre
                    self.assertIn(f'id="{s["fenetre"]}"', HTML)
                if s["ouvre"] not in ("", "-") and not s["ouvre"].startswith("evotab:"):
                    self.assertIn(f'id="{s["ouvre"]}"', HTML)
                # Ce bouton active les moteurs : le manuel ne doit jamais appuyer dessus.
                self.assertNotEqual(s["ouvre"], "ev8-toggle")
        self.assertEqual({p.stem for p in IMAGES.glob("*.webp")} - set(self.m.sheets), set(), "captures sans fiche")
        self.assertEqual([w["mot"] for w in self.m.words if w["fiche"] not in self.m.sheets], [])

    def test_chaque_question_prevue_trouve_sa_fiche(self):
        for sid, s in self.m.sheets.items():
            for q in [s["titre"], *s["questions"]]:
                with self.subTest(q):
                    self.assertIn(sid, [r["id"] for r in self.m.search(q)][:3])

    def test_questions_courantes(self):
        for q, sid in {"qu'elle est ton ip": "adresse-ip", "kel est lip de mon pc": "adresse-ip", "carte grafique pas utilisé": "carte-graphique",
                       "le micro marche pas": "micro-refuse", "atlas rame": "atlas-lent", "mon pc chauffe trop": "limites-guardian",
                       "comment metre a jour": "mises-a-jour", "installer sur mon telephone": "android", "sauvegarde": "sauvegarder",
                       "comment changer le ton": "caractere", "comment brancher mon nas": "bibliotheque-externe"}.items():
            with self.subTest(q):
                self.assertIn(sid, [r["id"] for r in self.m.search(q)][:2])

    def test_hors_sujet(self):
        for q in ("", "???", "bonjour", "recette de la tarte aux pommes", "qui est le président de la France", "météo demain à Paris", "asdfgh", "x" * 5000):
            with self.subTest(q[:30]):
                self.assertEqual(self.m.search(q), [])

    def test_lexique(self):
        self.assertEqual(self.m.word("c'est quoi la VRAM ?")["mot"], "VRAM")
        self.assertIsNone(self.m.word("mon pc a trop de VRAM"))


class ServerTests(ServerBase):
    def get(self, path):
        c = http.client.HTTPConnection("127.0.0.1", self.app.server_port, timeout=20)
        c.request("GET", path, headers={"X-Local-Token": self.state.token})
        r = c.getresponse()
        data = json.loads(r.read())
        c.close()
        self.assertEqual(r.status, 200, data)
        return data

    def test_reponses(self):
        self.assertEqual(len(self.get("/api/manual")["fiches"]), len(manual().sheets))
        with patch.object(self.state.engine, "chat", side_effect=AssertionError("aucun modèle ne doit tourner")):
            r = self.get("/api/manual/search?q=quelle%20est%20ton%20ip%20%3F")
        self.assertEqual(r["resultats"][0]["id"], "adresse-ip")
        self.assertEqual(self.srv.posts, [])

    def test_valeurs_du_pc(self):
        status = {"hardware": {"ram": 31.9, "cores": 16, "gpu": [], "gpu_other": [{"name": "Radeon"}]}, "auto": {"model": "qwen3:4b", "ctx": 8192}}
        with patch.object(self.state.engine, "status", return_value=status), patch("atlas.labo.reseau.own_address", return_value="192.168.1.20"):
            v = live(self.state, 8765)
        self.assertEqual(set(v), LIVE)
        self.assertEqual((v["ip"][1], v["interface"][1], v["contexte"][1]), ("192.168.1.20", "http://127.0.0.1:8765/", "8 192 tokens"))
        self.assertIn("Radeon", v["materiel"][1])
        with patch.object(self.state.engine, "status", return_value={"hardware": {}, "auto": {}}), patch("atlas.labo.reseau.own_address", return_value=""):
            self.assertTrue(all(json.dumps(x) and x[1] for x in live(self.state, 1).values()))      # PC sans IA ni réseau


class AideGithubTests(unittest.TestCase):
    def test_aide_a_jour(self):
        """docs/FONCTIONS.md et docs/MANUEL.md suivent le manuel. Ignoré dans une version installée : ces fichiers restent sur GitHub."""
        import importlib.util
        tool = Path(__file__).resolve().parents[2] / "outils" / "aide_github.py"
        if not tool.is_file():
            self.skipTest("aide GitHub absente de la version installée")
        spec = importlib.util.spec_from_file_location("aide_github", tool)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual(module.problems(), [])


if __name__ == "__main__":
    unittest.main()
