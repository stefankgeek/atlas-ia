"""v0.34.0 : vrais PDF, LibreOffice, RTF et EPUB, archives, mots de passe, formats refusés.

Les trois .rar de tests/fixtures viennent du projet rarfile de Marko Kreen (licence ISC) : seul WinRAR sait en créer.
"""
import base64
import bz2
import gzip
import io
import os
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from atlas import archives as A
from atlas import documents as D
from atlas import files as F
from atlas.memory import decode_file
from tests.test_online import ServerBase

FIXTURES = Path(__file__).parent / "fixtures"
TEXT = """# Rapport d'été

Bonjour **gras**, *italique* et `code_x`. Total : 12 €, « cœur ».

- un
  - sous-point
1. premier

| Poste | Montant |
|---|---:|
| Loyer | 800 |

```python
if a < b: print("é")
```
"""


def b64(raw):
    return base64.b64encode(raw).decode()


def text_of(name, raw, password=None):
    return F.extract(name, raw, password)[1]


class Creation(unittest.TestCase):
    def test_un_pdf_est_un_vrai_pdf(self):
        name, raw = F.build("rapport.pdf", TEXT)
        self.assertTrue(raw.startswith(b"%PDF-") and raw.rstrip().endswith(b"%%EOF"))
        text = text_of(name, raw)
        for part in ("Rapport d'été", "Bonjour gras, italique et code_x.", "12 €", "cœur", "sous-point", "Loyer", 'if a < b: print("é")', "1 / 1"):
            self.assertIn(part, text)
        self.assertNotIn("**", text)
        self.assertIsNotNone(F.thumbnail(name, raw))

    def test_pdf_longs_vides_et_bizarres(self):
        table = "| a | b |\n|---|---|\n" + "| x | " + "mot " * 1500 + "|\n" + "| 1 | 2 |\n" * 200
        import pypdf
        for content in ("", "\n\n", "a" * 5000, "<b>&amp;</i> ]]> <font", "**pas fermé *du tout `", table, "```\n" + "ligne\n" * 400, "\x00\x07\ud800 ok",
                        "| " + " | ".join("colonne" for _ in range(25)) + " |", "日本 😀 \U0001F600\ufe0f ✅ العربية", "# " + "Titre " * 200):
            with self.subTest(content[:20]):
                self.assertGreaterEqual(len(pypdf.PdfReader(io.BytesIO(F.build("x.pdf", content)[1])).pages), 1)

    def test_un_graphique_devient_un_tableau(self):
        chart = '```chart\n{"type":"bar","title":"Ventes","labels":["Jan"],"series":[{"name":"2026","data":[3]}]}\n```'
        text = text_of("g.pdf", F.build("g.pdf", chart)[1])
        self.assertIn("Ventes", text)
        self.assertNotIn("series", text)
        self.assertEqual(D.blocks("```chart\npas du json\n```"), [("code", "pas du json")])

    def test_libreoffice_rtf_et_epub(self):
        for ext in ("odt", "rtf", "epub", "odp"):
            with self.subTest(ext):
                name, raw = F.build("r." + ext, TEXT)
                self.assertNotEqual(raw, TEXT.encode())
                text = text_of(name, raw)
                for part in ("Rapport d'été", "Bonjour gras, italique et code_x.", "12 €", "sous-point", "800", 'if a < b: print("é")'):
                    self.assertIn(part, text)
        for ext, mime in (("odt", "application/vnd.oasis.opendocument.text"), ("epub", "application/epub+zip")):
            first = zipfile.ZipFile(io.BytesIO(F.build("r." + ext, TEXT)[1])).infolist()[0]
            self.assertEqual((first.filename, first.compress_type), ("mimetype", zipfile.ZIP_STORED))
        self.assertIn("😀", text_of("e.rtf", F.build("e.rtf", "😀 {a\\b}")[1]))

    def test_classeur_libreoffice(self):
        raw = F.build("b.ods", "## Jan\nposte;montant\nloyer;800\ntotal;=SUM(B2:B2,Fév!A1)\n## Jan\na\n")[1]
        xml = zipfile.ZipFile(io.BytesIO(raw)).read("content.xml").decode()
        self.assertIn('office:value="800"', xml)
        self.assertIn('table:formula="of:=SUM([.B2:.B2];[$Fév.A1])"', xml)
        self.assertIn("## Jan (2)", text_of("b.ods", raw))
        self.assertEqual(D.odf_formula('=IF(A1>2,"a,B1",LOG10(C3))'), 'of:=IF([.A1]>2;"a,B1";LOG10([.C3]))')

    def test_jamais_de_faux_fichier(self):
        for name, nearest in (("a.doc", "a.docx"), ("a.xls", "a.xlsx"), ("a.ppt", "a.pptx"), ("a.mobi", "a.epub"), ("a.png", ""), ("a.mp3", ""), ("a.jar", "")):
            with self.subTest(name), self.assertRaises(F.CannotCreate) as caught:
                F.build(name, "texte")
            self.assertEqual(caught.exception.nearest, nearest)
        with self.assertRaises(F.CannotCreate) as caught:
            F.build("dessin.png", "<svg xmlns='http://www.w3.org/2000/svg'/>")
        self.assertEqual(caught.exception.nearest, "dessin.svg")
        for name in ("a.csv", "a.svg", "a.py", "a.html", "sans_extension"):
            self.assertEqual(F.build(name, "é")[1], "é".encode())


class Lecture(unittest.TestCase):
    def test_rtf_accents_polices_et_parties_cachees(self):
        raw = (rb"{\rtf1\ansi\ansicpg1252\uc1{\fonttbl{\f0 Arial;}{\f1\fcharset204 Arial Cyr;}}{\*\generator Truc;}{\info{\author Moi}}"
               rb"\'e9t\'e9 \u8364?\par {\f1 \'cf\'f0} fin\par a\cell b\cell\row}")
        self.assertEqual(D.read_rtf(raw), "été €\nПр fin\na | b")
        self.assertEqual(D.read_rtf(b"{\\rtf1 }}}} {{{ \\"), "")

    def test_epub_dans_l_ordre(self):
        text = text_of("l.epub", F.build("l.epub", "# Un\nalpha\n# Deux\nbeta")[1])
        self.assertLess(text.index("alpha"), text.index("beta"))

    def test_ancien_word_demande_libreoffice(self):
        with patch.object(D, "libreoffice", return_value=None):
            self.assertRegex(F.extract_all("a.doc", F.OLE + bytes(600))[2], "LibreOffice.*docx")
        self.assertIn("salut", text_of("a.doc", b"{\\rtf1 salut}"))         # un .doc est parfois un RTF renommé

    @unittest.skipUnless(D.libreoffice(), "LibreOffice absent")
    def test_ancien_excel_et_ancien_word(self):
        import subprocess
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            for source, target in (("a.docx", "doc"), ("a.xlsx", "xls")):
                (Path(d) / source).write_bytes(F.build(source, "Bonjour;été\nx;3")[1])
                subprocess.run([D.libreoffice(), f"-env:UserInstallation={(Path(d) / 'p').as_uri()}", "--headless", "--convert-to", target, "--outdir", d,
                                str(Path(d) / source)], capture_output=True, timeout=120)
                self.assertIn("Bonjour;été", text_of("a." + target, (Path(d) / ("a." + target)).read_bytes()))

    def test_classeur_abime_et_office_protege(self):
        self.assertTrue(F.extract_all("a.xls", F.OLE + bytes(3000))[2])       # abîmé : lu comme on peut, et c'est dit
        with self.assertRaisesRegex(ValueError, "mot de passe"):
            F.extract("a.docx", F.OLE + "EncryptedPackage".encode("utf-16-le"))

    def scan(self):
        from PIL import Image, ImageDraw, ImageFont
        img = Image.new("RGB", (1240, 1754), "white")
        ImageDraw.Draw(img).text((120, 200), "Facture numero 4217", fill="black", font=ImageFont.load_default(70))
        buf = io.BytesIO()
        img.save(buf, "PDF", resolution=150)
        return buf.getvalue()

    def test_pdf_scanne(self):
        with patch.object(F, "ocr_ready", return_value=True), patch.object(F, "ocr_many", side_effect=lambda pages: ["Facture"] * len(pages)):
            self.assertIn("page scannée, texte lu sur ce PC, erreurs possibles)\nFacture", text_of("s.pdf", self.scan()))
        with patch.object(F, "ocr_ready", return_value=False):
            self.assertIn("probablement scanné", text_of("s.pdf", self.scan()))

    @unittest.skipUnless(os.name == "nt", "reconnaissance de texte de Windows")
    def test_windows_lit_un_scan(self):
        text = text_of("s.pdf", self.scan())
        self.assertIn("4217", text)

    def test_pdf_protege(self):
        import pypdf
        w = pypdf.PdfWriter(clone_from=io.BytesIO(F.build("a.pdf", "secret été")[1]))
        w.encrypt("abc", algorithm="AES-256")
        buf = io.BytesIO()
        w.write(buf)
        with self.assertRaisesRegex(A.PasswordNeeded, "protégé"):
            F.extract("a.pdf", buf.getvalue())
        with self.assertRaisesRegex(A.PasswordNeeded, "incorrect"):
            F.extract("a.pdf", buf.getvalue(), "non")
        self.assertIn("secret été", text_of("a.pdf", buf.getvalue(), "abc"))
        self.assertIsNotNone(F.thumbnail("a.pdf", buf.getvalue(), "abc"))


class Archives(unittest.TestCase):
    BODY = "=== docs/note été.md ===\nSalut\n=== r.pdf ===\n# Titre\n=== ../../C:/x.txt ===\nz\n=== r.pdf ===\nautre\n=== image.png ===\nfaux"

    def test_creer_puis_relire(self):
        for ext in ("zip", "tar", "tar.gz", "tgz", "tar.xz", "7z"):
            if not A.can_create("." + ext):
                continue
            with self.subTest(ext):
                name, raw = F.build("projet." + ext, self.BODY)
                files, cut = A.read_archive(name, raw)
                self.assertEqual({n for n, _, _ in files}, {"docs/note été.md", "r.pdf", "r (2).pdf", "C_/x.txt", "FICHIERS_NON_CREES.txt"})
                self.assertTrue(dict((n, d) for n, _, d in files)["r.pdf"].startswith(b"%PDF-"))
                kind, text = F.extract(name, raw)
                self.assertTrue(kind.startswith("Archive"))
                self.assertIn("=== docs/note été.md ===\nSalut", text)
                self.assertIn("Titre", text)                    # le PDF rangé dedans est lu aussi

    def test_7z_sous_windows(self):
        if os.name == "nt":
            self.assertTrue(A.can_create(".7z"), "tar.exe de Windows introuvable")

    def test_un_seul_fichier_compresse(self):
        for ext, module in ((".gz", gzip), (".bz2", bz2)):
            name, raw = F.build("notes.csv" + ext, "a;b\n1;2")
            self.assertEqual(module.decompress(raw), b"a;b\n1;2")
            self.assertIn("a;b", text_of(name, raw))

    def test_rar(self):
        if not A._tool("tar"):
            self.skipTest("aucun outil pour lire les RAR")
        only_tar = lambda kind, real=A._tool: real(kind) if kind == "tar" else None
        with patch.object(A, "_tool", side_effect=only_tar):        # comme sur un PC sans 7-Zip ni WinRAR
            for name in ("rar3-subdirs.rar", "rar5-subdirs.rar"):
                with self.subTest(name):
                    kind, text = F.extract(name, (FIXTURES / name).read_bytes())
                    self.assertEqual(kind, "Archive RAR")
                    self.assertIn("=== sub/dir1/file1.txt ===\nfile1", text)
                    if os.name == "nt":             # limite de tar.exe : le fichier sauté doit être signalé, jamais passé sous silence
                        self.assertTrue("sub/üȵĩöḋè/file.txt" in text or "Il manque peut-être des fichiers" in text, text)
                    else:
                        self.assertIn("sub/üȵĩöḋè/file.txt", text)
            with self.assertRaises(ValueError):
                F.extract("a.rar", (FIXTURES / "rar5-hpsw.rar").read_bytes())

    def test_rar_noms_hors_alphabet(self):
        if os.name == "nt" or not A._tool("tar"):       # sous Windows, voir test_rar
            self.skipTest("bsdtar absent")
        only_tar = lambda kind, real=A._tool: real(kind) if kind == "tar" else None
        with patch.object(A, "_tool", side_effect=only_tar), patch.dict(os.environ, {"LC_ALL": "C"}):
            files, _ = A.read_archive("a.rar", (FIXTURES / "rar5-subdirs.rar").read_bytes())
            self.assertIn("sub/üȵĩöḋè/file.txt", [n for n, _, _ in files])
            files, cut = A.read_archive("a.rar", (FIXTURES / "rar3-subdirs.rar").read_bytes())
            self.assertIn("sub/dir1/file1.txt", [n for n, _, _ in files])
            self.assertIn("Il manque peut-être", cut)

    @unittest.skipIf(os.name == "nt", "outils simulés par des scripts sh ; sous Windows, voir test_rar")
    def test_rar_fichier_saute_sans_code_d_erreur(self):
        """Windows 10 (bsdtar 3.5.2) : « tar -c @archive » saute un fichier, le dit sur stderr, et rend 0."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "partiel.tar").write_bytes(A.make_archive(".tar", [("a.txt", b"un")]))
            tar, seven = d / "tar", d / "7z"
            tar.write_text(f"#!/bin/sh\necho \"tar.exe: (null): Can't record entry in tar file without pathname\" >&2\n"
                           f"if [ \"$1\" = -c ]; then cat '{d}/partiel.tar'; exit 0; fi\nprintf un > sortie/a.txt\nexit $CODE\n")
            seven.write_text("#!/bin/sh\nprintf un > sortie/a.txt\nprintf deux > sortie/b.txt\n")
            tar.chmod(0o755)
            seven.chmod(0o755)
            tools = {"tar": str(tar), "7z": str(seven)}
            with patch.object(A, "_tool", side_effect=tools.get):
                files, cut = A.read_archive("a.rar", b"x")
                self.assertEqual(([n for n, _, _ in files], cut), (["a.txt", "b.txt"], ""))     # 7-Zip prend le relais
                del tools["7z"]
                for code in ("0", "1"):
                    with self.subTest(code), patch.dict(os.environ, {"CODE": code}):
                        files, cut = A.read_archive("a.rar", b"x")
                        self.assertEqual([n for n, _, _ in files], ["a.txt"])
                        self.assertIn("Il manque peut-être", cut)

    def test_rar_protege(self):
        if not A._tool("7z"):
            self.skipTest("7-Zip absent")
        raw = (FIXTURES / "rar5-hpsw.rar").read_bytes()
        with self.assertRaises(A.PasswordNeeded):
            F.extract("a.rar", raw)
        with self.assertRaises(A.PasswordNeeded):
            F.extract("a.rar", raw, "faux")
        if os.name == "nt":                       # le 7-Zip de Debian est livré sans le décodeur RAR
            self.assertIn("stest1.txt", text_of("a.rar", raw, "password"))

    def test_creer_un_rar_demande_winrar(self):
        with patch.object(A, "_tool", return_value=None), self.assertRaises(F.CannotCreate) as caught:
            F.build("a.rar", "=== a.txt ===\nx")
        self.assertEqual(caught.exception.nearest, "a.zip")

    def test_zip_et_7z_proteges(self):
        if not A._tool("7z"):
            self.skipTest("7-Zip absent")
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "s.txt").write_text("secret 42")
            for name, options in (("a.zip", ["-tzip"]), ("aes.zip", ["-tzip", "-mem=AES256"]), ("s.7z", ["-mhe=on"])):
                with self.subTest(name):
                    subprocess.run([A._tool("7z"), "a", *options, "-pabc", name, "s.txt"], cwd=d, capture_output=True, check=True)
                    raw = (Path(d) / name).read_bytes()
                    with self.assertRaisesRegex(A.PasswordNeeded, "protégée"):
                        F.extract(name, raw)
                    with self.assertRaisesRegex(A.PasswordNeeded, "incorrect"):
                        F.extract(name, raw, "non")
                    self.assertIn("secret 42", text_of(name, raw, "abc"))

    def test_bombes_et_archives_abimees(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for i in range(6):
                z.writestr(f"{i}.txt", b"0" * 3_000_000)
        with patch.object(A, "unpacked", return_value=7_000_000):
            files, cut = A.read_archive("b.zip", buf.getvalue())
        self.assertEqual(len(files), 3)
        self.assertIn("suite n'est pas lue", cut)
        with patch.object(A, "unpacked", return_value=1000), self.assertRaisesRegex(ValueError, "décompressé"):
            F.extract("b.txt.gz", gzip.compress(b"0" * 5000))
        for name in ("a.zip", "a.tar.gz", "a.gz", "a.xz"):
            with self.subTest(name):                                            # v0.88.0 : pas une archive, mais ses textes sont donnés, et c'est dit
                _, text, note = F.extract_all(name, b"\x37\x7a\xbc\xaf pas une archive" * 9)
                self.assertIn("pas une archive", text)
                self.assertRegex(note, "pas tout le reste|pas un vrai fichier")
        with self.assertRaisesRegex(ValueError, "plusieurs morceaux"):
            F.extract("film.part1.rar", b"Rar!")

    def test_liens_et_archives_imbriquees(self):
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w") as t:
            link = tarfile.TarInfo("lien")
            link.type, link.linkname = tarfile.SYMTYPE, "/etc/passwd"
            t.addfile(link)
            inner = F.build("i.zip", "=== a.txt ===\ncache")[1]
            info = tarfile.TarInfo("i.zip")
            info.size = len(inner)
            t.addfile(info, io.BytesIO(inner))
        files, _ = A.read_archive("a.tar", buf.getvalue())
        self.assertEqual([n for n, _, _ in files], ["i.zip"])
        self.assertIn("cache", text_of("a.tar", buf.getvalue()))               # v0.88.0 : une archive dans une archive est lue


class Memoire(unittest.TestCase):
    def test_memes_documents_que_le_chat(self):
        for name in ("a.docx", "a.odt", "a.pdf", "a.epub", "a.rtf"):
            with self.subTest(name):
                self.assertIn("Loyer", decode_file({"name": name, "data": b64(F.build(name, TEXT)[1])})[1])

    def test_image_sans_texte_refusee(self):
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (40, 40), "red").save(buf, "PNG")
        with patch.object(F, "ocr", return_value=""), self.assertRaisesRegex(ValueError, "Aucun texte"):
            decode_file({"name": "a.png", "data": b64(buf.getvalue())})
        with patch.object(F, "ocr", return_value="Prix : 12"):
            self.assertEqual(decode_file({"name": "a.png", "data": b64(buf.getvalue())})[1], "Prix : 12")


class Routes(ServerBase):
    def test_format_proche_mot_de_passe_et_zip(self):
        answer = self.post("/api/files/create", {"name": "a.doc", "content": "x"}, 400)
        self.assertEqual(answer["nearest"], "a.docx")
        made = self.post("/api/files/archive", {"name": "tout.zip", "files": [{"name": "a.pdf", "content": "un"}, {"name": "b.doc", "content": "x"}]})
        self.assertEqual(len(made["refused"]), 1)
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(made["data"]))) as z:
            self.assertEqual(z.namelist(), ["a.pdf", "FICHIERS_NON_CREES.txt"])
        import pypdf
        w = pypdf.PdfWriter(clone_from=io.BytesIO(F.build("a.pdf", "secret")[1]))
        w.encrypt("abc", algorithm="AES-256")
        buf = io.BytesIO()
        w.write(buf)
        locked = {"name": "a.pdf", "data": b64(buf.getvalue())}
        for path in ("/api/files/upload", "/api/notes/import"):
            self.assertTrue(self.post(path, locked, 400)["password"])
            self.post(path, {**locked, "password": "abc"})


if __name__ == "__main__":
    unittest.main()
