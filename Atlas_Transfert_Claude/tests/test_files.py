"""Tests v0.8.5 : lire, créer et modifier des fichiers depuis le chat."""
import base64
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from atlas import files as F
from atlas import miniatures
from atlas.assistant import reply
from atlas.memory import Memory
from atlas.miniatures import SIDE
from atlas.tailles import SIZES


def b64(raw):
    return base64.b64encode(raw).decode()


class Lecture(unittest.TestCase):
    def test_word_cree_puis_relu(self):
        name, raw = F.build("rapport.docx", "# Rapport\n\nTexte **important**.\n- point A\n\n| Nom | Valeur |\n|---|---|\n| x | 3 |")
        kind, text = F.extract(name, raw)
        self.assertEqual(kind, "Word")
        self.assertIn("# Rapport", text)
        self.assertIn("point A", text)
        self.assertIn("| x | 3 |", text)

    def test_excel_feuilles_nombres_formules(self):
        name, raw = F.build("budget.xlsx", "## Janvier\nposte;montant\nloyer;800\ncourses;250,5\ntotal;=SUM(B2:B3)\n## Février\n| a | b |\n|---|---|\n| 1 | 2 |")
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(raw))
        self.assertEqual(wb.sheetnames, ["Janvier", "Février"])
        self.assertEqual(wb["Janvier"]["B2"].value, 800)
        self.assertEqual(wb["Janvier"]["B3"].value, 250.5)
        self.assertEqual(wb["Janvier"]["B4"].value, "=SUM(B2:B3)")
        kind, text = F.extract(name, raw)
        self.assertIn("## Février", text)

    def test_powerpoint_diapositives(self):
        name, raw = F.build("cours.pptx", "## Introduction\n- Atlas\n## Plan\n- un\n- deux")
        kind, text = F.extract(name, raw)
        self.assertEqual(kind, "PowerPoint")
        self.assertIn("Diapositive 2", text)
        self.assertIn("deux", text)

    def test_image_zip_texte_et_binaire(self):
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (40, 20), "red").save(buf, "PNG")
        kind, text = F.extract("photo.png", buf.getvalue())
        self.assertIn("40 × 20", text)
        self.assertIn("montrée au modèle s'il sait voir", text)   # v0.9.4 : vision
        z = io.BytesIO()
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr("src/main.py", "print(1)")
        self.assertIn("src/main.py", F.extract("projet.zip", z.getvalue())[1])
        self.assertEqual(F.extract("été.txt", "café".encode("cp1252"))[1], "café")
        self.assertIn("inconnu", F.extract("x.bin", bytes(range(256)) * 4)[0].lower() + F.extract("x.bin", bytes(range(256)) * 4)[1].lower())

    def test_noms_et_executables(self):
        self.assertEqual(F.safe_name("../../Windows/system32/con.txt"), "fichier.txt")
        self.assertEqual(F.safe_name("C:\\a\\b<c>.py"), "b_c_.py")
        with self.assertRaises(ValueError):
            F.build("virus.exe", "MZ")


class Stockage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.files = F.Files(root / "data", work=root / "Documents" / "Atlas")

    def tearDown(self):
        self.tmp.cleanup()

    def test_joindre_puis_relire(self):
        meta = self.files.upload("notes.md", b64("# Titre\nContenu".encode()))
        got = self.files.get(meta["id"])
        self.assertIn("Contenu", got["text"])
        with self.assertRaises(ValueError):
            self.files.get("../../etc")

    def test_enregistrer_sans_ecraser(self):
        first = self.files.create("plan.docx", "# V1", save=True)
        second = self.files.create("plan.docx", "# V2", save=True)
        self.assertEqual(first["path"], second["path"])
        self.assertIn(".versions/", second["previous"])
        self.assertTrue((self.files.work / second["previous"]).is_file())
        self.assertEqual([f["name"] for f in self.files.listing()["files"]], ["plan.docx"])
        again = self.files.open_workspace("plan.docx")
        self.assertIn("V2", self.files.get(again["id"])["text"])

    def test_trop_gros(self):
        with patch.dict(SIZES.config, {"fichier": 1}), self.assertRaisesRegex(ValueError, "Taille des fichiers"):
            self.files.upload("gros.txt", b64(b"a" * (1024 * 1024 + 1)))


class Chat(unittest.TestCase):
    def test_fichier_joint_donne_au_modele_et_tronque_honnetement(self):
        class Engine:
            def __init__(self):
                self.messages = None

            def tags(self):
                return ["m"]

            def chat(self, model, messages, **kw):
                self.messages = messages
                return "```fichier:resume.docx\n# Résumé\n```"
        with tempfile.TemporaryDirectory() as d:
            mem = Memory(Path(d) / "a.sqlite3")
            cid = mem.new_chat()
            e = Engine()
            big = {"id": "0" * 16, "name": "long.txt", "kind": "TXT", "chars": 200000, "text": "x" * 200000}
            answer, meta = reply(e, mem, cid, "Résume ce fichier", "m", use_memory=False, num_ctx=8192, num_predict=2048, files=[big])
            user_msg = e.messages[-1]["content"]
            self.assertIn("FICHIERS JOINTS", user_msg)
            self.assertIn("suite tronquée", user_msg)
            self.assertIn("fichier:nom.ext", e.messages[0]["content"])
            self.assertTrue(any("long.txt" in w for w in meta["warnings"]))
            self.assertEqual(meta["files"][0]["name"], "long.txt")


def picture(fmt, size=(3000, 2000), mode="RGB", **options):
    from PIL import Image
    buf = io.BytesIO()
    Image.new(mode, size, (200, 30, 30, 0) if mode == "RGBA" else (200, 30, 30)).save(buf, fmt, **options)
    return buf.getvalue()


def shown(webp):
    from PIL import Image
    return Image.open(io.BytesIO(webp))


class Miniatures(unittest.TestCase):
    """v0.24.0 : aperçu des fichiers glissés dans le chat."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.files = F.Files(self.tmp.name)

    def test_image_reduite_et_gardee_a_cote_du_fichier(self):
        meta = self.files.upload("photo.jpg", b64(picture("JPEG")))
        self.assertTrue(meta["thumb"])
        image = shown(self.files.thumb(meta["id"]))
        self.assertEqual((image.format, max(image.size)), ("WEBP", SIDE))
        self.assertEqual(meta["excerpt"], "")

    def test_photo_de_telephone_dans_le_bon_sens(self):
        from PIL import Image
        exif = Image.Exif()
        exif[0x0112] = 6                 # tournée d'un quart de tour
        self.assertEqual(shown(F.thumbnail("p.jpg", picture("JPEG", (400, 200), exif=exif))).size, (200, 400))

    def test_transparence_conservee(self):
        self.assertEqual(shown(F.thumbnail("logo.png", picture("PNG", (50, 50), "RGBA"))).convert("RGBA").getpixel((5, 5))[3], 0)

    def test_premiere_page_du_pdf(self):
        try:
            import pypdfium2  # noqa: F401
        except ImportError:
            self.skipTest("pypdfium2 absent : l'icône PDF remplace la première page")
        from pypdf import PdfWriter
        w = PdfWriter()
        w.add_blank_page(300, 600)
        w.add_blank_page(600, 300)
        buf = io.BytesIO()
        w.write(buf)
        meta = self.files.upload("a.pdf", b64(buf.getvalue()))
        width, height = shown(self.files.thumb(meta["id"])).size
        self.assertAlmostEqual(height / width, 2, places=1)

    def test_apercu_enregistre_dans_le_document(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("content.xml", "<t>Bonjour</t>")
            z.writestr("Thumbnails/thumbnail.png", picture("PNG", (180, 256)))
        self.assertEqual(shown(F.thumbnail("a.odt", buf.getvalue())).size, (180, 256))
        # Une présentation créée par Atlas contient l'aperçu d'un modèle vide : la vraie diapositive est dessinée à la place.
        name, raw = F.build("cours.pptx", "## Plan\n- un")
        self.assertIsNone(miniatures._embedded_preview(".pptx", raw))
        self.assertGreater(shown(F.thumbnail(name, raw)).width, 1000)

    def test_sans_image_le_debut_du_contenu(self):
        with patch.object(F, "thumbnail", return_value=None):
            meta = self.files.upload("ventes.csv", b64(b"mois;ventes\njanvier;12\n"))
        self.assertFalse(meta["thumb"])
        self.assertTrue(meta["excerpt"].startswith("mois;ventes"))      # pas l'analyse ajoutée pour le modèle
        with patch.object(F, "thumbnail", return_value=None):
            self.assertIsNone(self.files.thumb(meta["id"]))
        # Joint avant qu'Atlas sache le dessiner : la miniature se fait à l'ouverture de la conversation, puis reste.
        self.assertTrue(self.files.thumb(meta["id"]))
        self.assertTrue((Path(self.tmp.name) / "fichiers" / meta["id"] / F.THUMB_NAME).is_file())

    def test_miniature_impossible_sans_bloquer(self):
        self.assertIsNone(F.thumbnail("abime.png", b"pas une image"))
        self.assertIsNone(F.thumbnail("abime.pdf", b"%PDF-1.4 rien"))
        for bad in ("../../etc", "", "0" * 16):
            self.assertIsNone(self.files.thumb(bad))

    def test_pdf_abime_explique(self):
        meta = self.files.upload("abime.pdf", b64(b"%PDF-1.4 rien"))
        self.assertIn("endommagé", meta["note"])

    def test_un_fichier_joint_ne_remplace_pas_la_miniature(self):
        self.assertNotEqual(F.safe_name(F.THUMB_NAME), F.THUMB_NAME)

    def test_la_conversation_garde_les_fichiers(self):
        memory = Memory(Path(self.tmp.name) / "m.sqlite3")
        chat = memory.new_chat()
        card = F.card(self.files.get(self.files.upload("note.txt", b64(b"Bonjour"))["id"]))
        memory.add_exchange(chat, "Lis\n\n\U0001f4ce note.txt", "Fait", {}, [card])
        memory.add_exchange(chat, "Merci", "De rien", {})
        rows = memory.messages(chat)
        self.assertEqual(rows[0]["metadata"]["files"][0]["excerpt"], "Bonjour")
        self.assertNotIn("text", card)
        self.assertEqual(rows[2]["metadata"], {})


class Fenetre(unittest.TestCase):
    def test_la_fenetre_laisse_passer_le_glisser_deposer(self):
        conf = Path(__file__).resolve().parents[2] / "bureau" / "src-tauri" / "tauri.conf.json"
        if not conf.is_file():
            self.skipTest("sources de la fenêtre absentes de la version installée")
        for window in json.loads(conf.read_text(encoding="utf-8"))["app"]["windows"]:
            self.assertIs(window.get("dragDropEnabled"), False)


if __name__ == "__main__":
    unittest.main()


class NouveauxDomainesACEE(unittest.TestCase):
    def test_nouveaux_domaines_resolus_seul_sur_jeux_scelles(self):
        from fractions import Fraction
        from atlas.evolutive import exercises
        from atlas.evolutive.acee import ACEE, normalize_answer
        from atlas.evolutive.acl import fmt_num
        from atlas.evolutive.store import Store
        with tempfile.TemporaryDirectory() as d:
            a = ACEE(Store(Path(d) / "s.sqlite3"))
            for dom in ("pourcentages", "équations", "tri", "comptage"):
                self.assertIn(dom, exercises.DOMAINS)
                for lvl in range(1, exercises.max_level(dom) + 1):
                    items, _, _ = exercises.sealed(dom, lvl)
                    for ex in items[:15]:
                        v = a.solve(ex["question"])["value"]
                        v = fmt_num(v) if isinstance(v, Fraction) else v
                        self.assertEqual(normalize_answer(v), normalize_answer(ex["answer"]), ex["question"])

    def test_phrases_libres(self):
        from atlas.evolutive.acee import ACEE
        from atlas.evolutive.store import Store
        with tempfile.TemporaryDirectory() as d:
            a = ACEE(Store(Path(d) / "s.sqlite3"))
            self.assertEqual(a.solve("Résous 2x + 3 = x - 4")["value"], -7)
            self.assertIn("x = -7", a.solve("Résous 2x + 3 = x - 4")["text"])
            self.assertEqual(a.solve("Combien font 15 % de 80 ?")["value"], 12)
            self.assertEqual(a.solve("Range par ordre décroissant : 3, 10, -2")["value"], "10, 3, -2")
            self.assertIsNone(a.solve("Résous x = x")["value"])
