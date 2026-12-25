"""v0.38.0 : une vraie image pour chaque fichier de la discussion, joint ou créé par Atlas."""
import base64
import http.client
import io
import unittest
import zipfile
from unittest.mock import patch

from PIL import Image

from atlas import documents
from atlas import files as F
from atlas import miniatures as M
from tests.test_online import ServerBase

try:
    import pypdfium2  # noqa: F401
    import reportlab  # noqa: F401
    READY = True
except ImportError:
    READY = False

TEXT = "# Rapport\n\nVoici le **résumé** <b>brut</b> & ses signes.\n\n- un\n- deux\n\n| Poste | Prix |\n|---|---|\n| Tuiles | 1200 |"
CREATED = {"a.pdf": TEXT, "a.docx": TEXT, "a.odt": TEXT, "a.rtf": TEXT, "a.epub": TEXT, "a.md": TEXT, "a.txt": "Bonjour\nà tous", "a.html": "<h1>Titre</h1><p>Texte</p>",
           "b.xlsx": "Mois;Ventes\nJanvier;1200\nTotal;=B2", "b.ods": "Mois;Ventes\nJanvier;1200", "b.csv": "Mois;Ventes\nJanvier;1200",
           "c.pptx": "## Plan\n- une idée\n- deux idées", "c.odp": "## Plan\n- une idée\n- *deux* idées", "d.py": "import os\n# note\nprint('x', 3)",
           "e.json": '{"a": 1}', "f.zip": "=== src/a.py ===\nprint(1)\n=== b.docx ===\n# Titre", "g.csv.gz": "a;b\n1;2", "h.tar.gz": "=== a.txt ===\nBonjour"}
BOARD = """(kicad_pcb (version 20240108) (gr_rect (start 0 0) (end 40 30) (stroke (width 0.1)) (fill none) (layer "Edge.Cuts"))
 (segment (start 5 5) (end 30 5) (width 0.5) (layer "F.Cu") (net 1)) (segment (start 5 25) (end 30 25) (width 0.5) (layer "B.Cu") (net 1))
 (via (at 30 5) (size 0.8) (drill 0.4) (layers "F.Cu" "B.Cu"))
 (footprint "R" (layer "F.Cu") (at 20 15 90) (fp_line (start -2 0) (end 2 0) (stroke (width 0.2)) (layer "F.SilkS"))
  (pad "1" thru_hole circle (at -5 0 90) (size 2 2) (drill 1) (layers "*.Cu")) (pad "2" smd rect (at 5 0 90) (size 3 1) (layers "F.Cu"))))"""
SHEET = """(kicad_sch (version 20250114) (lib_symbols (symbol "Device:R"
  (symbol "R_0_1" (rectangle (start -1 -2.5) (end 1 2.5) (stroke (width 0.25)) (fill (type background))))
  (symbol "R_1_1" (pin passive line (at 0 3.8 270) (length 1.3) (name "~") (number "1")))))
 (wire (pts (xy 50 46.2) (xy 50 40))) (junction (at 50 40) (diameter 0)) (label "ENTREE" (at 50 38 0))
 (symbol (lib_id "Device:R") (at 50 50 0) (mirror y) (unit 1) (property "Reference" "R1" (at 54 49 0)) (property "Value" "10k" (at 54 51 0))))"""
GERBER = """%FSLAX46Y46*%
%MOMM*%
%ADD10C,0.500000*%
%ADD11R,2.000000X1.000000*%
%LPD*%
D10*
X0Y0D02*
X10000000Y0D01*
G75*
G02*
X12000000Y-2000000I0J-2000000D01*
G01*
D11*
X5000000Y-5000000D03*
G36*
X0Y-8000000D02*
X4000000Y-8000000D01*
X4000000Y-9000000D01*
X0Y-8000000D01*
G37*
M02*
"""


def colors(data):
    """{couleur approchée} d'une miniature."""
    img = Image.open(io.BytesIO(data)).convert("RGB")
    return {tuple(v // 32 for v in c) for n, c in img.getcolors(1 << 24) if n > 20}


def photo(color=(200, 30, 30), size=(300, 200)):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, "PNG")
    return buf.getvalue()


@unittest.skipUnless(READY, "pypdfium2 ou reportlab absent")
class Formats(unittest.TestCase):
    def show(self, name, raw):
        data = M.thumbnail(name, raw)
        self.assertIsNotNone(data, name)
        low, high = Image.open(io.BytesIO(data)).convert("L").getextrema()
        self.assertGreater(high - low, 60, name + " : page vide")
        return data

    def test_chaque_format_cree_par_atlas(self):
        for name, content in CREATED.items():
            with self.subTest(name):
                self.show(*F.build(name, content))

    def test_word_couleurs_image_et_tableau(self):
        import docx
        from docx.shared import Cm, RGBColor
        d = docx.Document()
        run = d.add_paragraph().add_run("ROUGE " * 60)
        run.bold, run.font.color.rgb = True, RGBColor(224, 0, 0)
        d.add_picture(io.BytesIO(photo((0, 0, 224))), width=Cm(6))
        d.add_table(2, 2).cell(0, 0).text = "case"
        buf = io.BytesIO()
        d.save(buf)
        seen = colors(self.show("a.docx", buf.getvalue()))
        self.assertIn((0, 0, 7), seen)
        self.assertTrue(any(r > 5 and g < 3 and b < 3 for r, g, b in seen), "texte rouge absent")

    def test_powerpoint_fond_image_et_objet_exotique(self):
        import pptx
        from pptx.dml.color import RGBColor
        from pptx.util import Inches
        prs = pptx.Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[5])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = RGBColor(0, 0, 96)
        slide.shapes.title.text = "Titre clair"
        slide.shapes.add_picture(io.BytesIO(photo()), Inches(1), Inches(3), Inches(3))
        slide.shapes.add_table(2, 2, Inches(5), Inches(3), Inches(3), Inches(1))
        buf = io.BytesIO()
        prs.save(buf)
        seen = colors(self.show("a.pptx", buf.getvalue()))
        self.assertIn((0, 0, 3), seen)
        self.assertIn((6, 0, 0), seen)
        self.assertIn((7, 7, 7), seen)                  # texte blanc sur fond foncé
        self.assertIsNone(M.thumbnail("vide.pptx", F.build("vide.pptx", "")[1][:200]))

    def test_excel_fond_des_cases_et_formule_jamais_calculee(self):
        import openpyxl
        from openpyxl.styles import PatternFill
        wb = openpyxl.Workbook()
        wb.active.append(["Total", "=1+1"])
        wb.active["A1"].fill = PatternFill("solid", fgColor="FF00C000")
        buf = io.BytesIO()
        wb.save(buf)
        with patch.object(M, "_grid", wraps=M._grid) as grid:
            self.assertIn((0, 6, 0), colors(self.show("a.xlsx", buf.getvalue())))
        self.assertEqual(grid.call_args.args[1][0][1][0], "=1+1")

    def test_archive_montre_ses_images(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("photos/rouge.png", photo())
            z.writestr("abime.pdf", b"%PDF rien")
            for n in range(60):
                z.writestr(f"dossier/{n}.txt", "x")
        self.assertIn((6, 0, 0), colors(self.show("a.zip", buf.getvalue())))

    def test_circuits(self):
        board = colors(self.show("carte.kicad_pcb", BOARD.encode()))
        self.assertTrue({(6, 1, 1), (2, 3, 6)} <= board, "pistes dessus et dessous")
        self.assertIn((7, 7, 6), colors(self.show("schema.kicad_sch", SHEET.encode())))
        for name in ("carte-F_Cu.gtl", "carte.gbr"):
            self.assertIn((6, 5, 2), colors(self.show(name, GERBER.encode())))
        self.show("carte.drl", b"M48\nMETRIC\nT1C0.800\n%\nG90\nT1\nX1.0Y1.0\nX5.0Y3.0\nM30\n")
        self.assertIsNone(M.thumbnail("abime.kicad_pcb", b"(kicad_pcb (segment"))

    def test_une_page_trop_longue_ou_insecable_ne_bloque_pas(self):
        self.show("a.md", ("mot" * 5000 + "\n\n" + "# " + "titre " * 400 + "\n\n" + "| a |\n|---|\n| " + "long " * 4000 + "|").encode())
        self.show("a.py", b"x" * 100_000)

    def test_epub_couverture(self):
        raw = F.build("livre.epub", TEXT)[1]
        buf = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(raw)) as old, zipfile.ZipFile(buf, "w") as new:
            for n in old.namelist():
                new.writestr(n, old.read(n).replace(b"<manifest>", b'<manifest><item id="c" href="c.png" media-type="image/png" properties="cover-image"/>'))
            new.writestr("EPUB/c.png", photo())
        self.assertEqual(colors(M.thumbnail("livre.epub", buf.getvalue())), {(6, 0, 0)})


class Dessins(unittest.TestCase):
    def test_svg_garde_tel_quel(self):
        data = M.thumbnail("logo.svg", b"<?xml version='1.0'?><svg viewBox='0 0 9 9'><script>alert(1)</script></svg>")
        self.assertIn(b'<svg xmlns="http://www.w3.org/2000/svg" viewBox', data)
        self.assertTrue(M.data_url(data).startswith("data:image/svg+xml;base64,"))       # une image : son script ne peut pas s'exécuter
        self.assertIsNone(M.thumbnail("faux.svg", b"rien"))

    def test_page_web_seulement_si_elle_montre_quelque_chose(self):
        self.assertTrue(M.web_page("a.html", b"<h1>Bonjour</h1>"))
        self.assertIsNone(M.web_page("jeu.html", b"<style>b{}</style><body><canvas></canvas><script>jeu()</script>"))
        self.assertIsNone(M.web_page("a.txt", b"<h1>x</h1>"))

    def test_html_vers_markdown(self):
        self.assertEqual(M.html_markdown("<head><title>x</title></head><h2>A</h2><p>b\n c</p><ul><li>d</li></ul><table><tr><td>1</td><td>2</td></tr></table>"),
                         "## A\n\nb c\n\n- d\n\n| 1 | 2 |")

    def test_ancien_word_converti_une_seule_fois(self):
        import tempfile
        new = F.build("lettre.docx", "Bonjour")
        with tempfile.TemporaryDirectory() as d, patch.object(documents, "convert_old", return_value=new) as convert:
            meta = F.Files(d).upload("lettre.doc", base64.b64encode(F.OLE + b"x").decode())
            self.assertEqual((meta["kind"], meta["thumb"], convert.call_count), ("Word", READY, 1))


@unittest.skipUnless(READY, "pypdfium2 ou reportlab absent")
class Serveur(ServerBase):
    def test_miniature_d_un_fichier_joint_ou_cree(self):
        meta = self.post("/api/files/upload", {"name": "a.csv", "data": base64.b64encode(b"a;b\n1;2").decode()})
        for ask in ({"id": meta["id"]}, {"name": "note.docx", "content": "# Bonjour"}):
            self.assertTrue(self.post("/api/files/preview", ask)["image"].startswith("data:image/webp;base64,"))
        self.assertEqual(self.post("/api/files/preview", {"name": "vieux.doc", "content": "x"}), {})
        self.post("/api/files/preview", {"id": "0" * 16}, 400)
        self.post("/api/files/preview", {"id": "../../x"}, 400)

    def test_page_html_immobile(self):
        page = self.post("/api/files/preview", {"name": "a.html", "content": "<h1>Bonjour</h1><script>x()</script>"})["page"]
        c = http.client.HTTPConnection("127.0.0.1", self.app.server_port, timeout=20)
        c.request("GET", page)
        r = c.getresponse()
        self.assertIn("Bonjour", r.read().decode())
        policy = r.getheader("Content-Security-Policy")
        c.close()
        self.assertNotIn("script-src", policy)
        self.assertNotIn("https:", policy)
        self.assertIn("default-src 'none'", policy)


if __name__ == "__main__":
    unittest.main()
