"""v0.47.0 : un dossier entier dans la mémoire locale."""
import base64
import json
import re
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from atlas.memory import Memory
from tests.test_online import ServerBase

STATIC = Path(__file__).parents[1] / "atlas" / "static"
APP, HTML = ((STATIC / n).read_text(encoding="utf-8") for n in ("app.js", "index.html"))


class MemoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.m = Memory(Path(tmp.name) / "a.db")

    def titles(self):
        return sorted(n["title"] for n in self.m.list_notes())

    def test_memes_noms_dans_deux_dossiers(self):
        self.assertEqual(self.m.import_document("Notices/Cuisine/lisez.txt", "Le four")[1], "ajoute")
        self.assertEqual(self.m.import_document("Notices\\Salon\\lisez.txt", "La télé")[1], "ajoute")
        self.assertEqual(self.titles(), ["Notices/Cuisine/lisez.txt", "Notices/Salon/lisez.txt"])

    def test_dossier_choisi_deux_fois(self):
        first = self.m.import_document("D/a.txt", " même texte \n")
        self.assertEqual(self.m.import_document("D/a.txt", "même texte"), (first[0], "connu"))
        self.assertEqual(len(self.titles()), 1)

    def test_fichier_modifie_rien_de_remplace(self):
        old, _ = self.m.import_document("D/a.txt", "version 1")
        new, result = self.m.import_document("D/a.txt", "version 2")
        self.assertEqual(result, "modifie")
        self.assertEqual(self.m.get_note(old)["text"], "version 1")
        self.assertEqual(self.m.get_note(new)["title"], "D/a.txt" + time.strftime(" (%d/%m/%Y)"))
        self.assertEqual(self.m.import_document("D/a.txt", "version 2"), (new, "connu"))

    def test_debut_identique_suite_differente(self):
        self.m.import_document("D/a.txt", "x" * 500 + "1")
        self.assertEqual(self.m.import_document("D/b.txt", "x" * 500 + "2")[1], "ajoute")

    def test_note_personnelle_jamais_confondue(self):
        self.m.add_note("Ma note", "texte")
        self.assertEqual(self.m.import_document("D/a.txt", "texte")[1], "ajoute")

    def test_chemin_tres_long(self):
        nid, _ = self.m.import_document("dossier/" * 60 + "facture finale.pdf", "texte")
        title = self.m.get_note(nid)["title"]
        self.assertTrue(title.endswith("/facture finale.pdf"))
        self.assertLessEqual(len(title), 180)


class ServedTests(ServerBase):
    def send(self, status=200, **more):
        return self.post("/api/notes/import", {"name": "a.txt", "data": base64.b64encode(b"Bonjour le monde").decode(), **more}, status)

    def test_import(self):
        self.assertEqual(self.send(path="Dossier/sous/a.txt")["result"], "ajoute")
        self.assertEqual(self.send(path="Dossier/sous/a.txt")["result"], "connu")
        self.assertNotIn("result", self.send())             # « Choisir des fichiers » : comme avant
        self.assertEqual(sorted(n["title"] for n in self.state.memory.list_notes()), ["Dossier/sous/a.txt", "a.txt"])

    def test_fichier_illisible(self):
        self.assertIn("vide", self.send(400, path="D/a.xyz", name="a.xyz", data="")["error"])


class PageTests(unittest.TestCase):
    def test_boutons(self):
        for key in set(re.findall(r'"(import-[a-z-]+)"', APP)):
            self.assertEqual(HTML.count(f'id="{key}"'), 1, key)
        self.assertRegex(HTML, r'<input[^>]*id="import-folder"[^>]*webkitdirectory')

    @unittest.skipUnless(shutil.which("node"), "Node.js absent")
    def test_tri_du_dossier(self):
        code = "const fileSize=n=>n+' o';" + APP[APP.index("const PARCEL="):APP.index("/** Un fichier prêt")] + APP[APP.index("const NOT_TEXT="):APP.index("const folderImport=")]
        files = [["D/b10.txt", 5], ["D/b2.txt", 5], ["D/sous/profond/c.PDF", 5], ["D/film.MP4", 5], ["D/vide.txt", 0], ["D/gros.pdf", 101 << 20], ["D/.git/config", 5],
                 ["D/node_modules/x/i.js", 5], ["D/~$lettre.docx", 5], ["D/Thumbs.db", 5], ["D/LISEZMOI", 5]]
        script = "const files=" + json.dumps([{"webkitRelativePath": p, "name": p.split("/")[-1], "size": s} for p, s in files]) + ";" + code + \
                 "const p=folderPlan(files);console.log(JSON.stringify({read:p.read.map(x=>x.path),skipped:p.skipped.map(x=>x[0]),hidden:p.hidden}))"
        r = subprocess.run(["node", "-e", script], capture_output=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
        self.assertEqual(json.loads(r.stdout), {"read": ["D/b2.txt", "D/b10.txt", "D/LISEZMOI", "D/sous/profond/c.PDF"],
                                                "skipped": ["D/film.MP4", "D/vide.txt", "D/gros.pdf"], "hidden": 4})

    def test_un_dossier_cache_choisi_expres_est_lu(self):
        self.assertIn("parts.slice(1).some", APP)


if __name__ == "__main__":
    unittest.main()
