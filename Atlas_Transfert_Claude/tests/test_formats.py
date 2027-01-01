"""v0.88.0 : tous les formats sont acceptés, connus ou non, et Atlas dit ce qu'il n'a pas pu lire."""
import io
import os
import plistlib
import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from atlas import archives, formats
from atlas import files as F


def zipped(**files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, raw in files.items():
            z.writestr(name.replace("__", "."), raw)
    return buf.getvalue()


class Formats(unittest.TestCase):
    def test_format_invente(self):
        kind, text, note = F.extract_all("plan.orion", b"\x01\x02\x00ORN1\x00\xff" + "Réacteur numéro 42".encode() + b"\x00\x01\x02" * 9)
        self.assertEqual(kind, "Inconnu")
        self.assertIn("Réacteur numéro 42", text)
        self.assertIn("pas tout le reste", note)
        self.assertEqual(F.extract_all("plan.orion", "Un texte simple, été".encode())[1:], ("Un texte simple, été", ""))

    def test_rien_de_lisible_et_vide(self):
        _, text, note = F.extract_all("x.orion", os.urandom(5000))
        self.assertIn("chiffré", note)
        self.assertIn("ne devine pas", text.lower())
        self.assertIn("vide", F.extract_all("x.orion", b"")[2])

    def test_mauvaise_extension(self):
        raw = F.build("a.docx", "# Titre\nContenu du rapport")[1]
        for name in ("a.orion", "a.pdf", "a"):
            with self.subTest(name):
                self.assertIn("Contenu du rapport", F.extract_all(name, raw)[1])
        self.assertIn("en réalité", F.extract_all("a.pdf", raw)[2])
        self.assertIn("pas un vrai fichier", F.extract_all("a.docx", b"Juste du texte")[2])

    def test_email(self):
        mail = ("From: a@exemple.fr\r\nTo: b@exemple.fr\r\nSubject: =?utf-8?q?Facture_d=C3=A9cembre?=\r\nDate: Mon, 1 Jan 2024 10:00:00 +0000\r\nMIME-Version: 1.0\r\n"
                "Content-Type: text/plain; charset=utf-8\r\n\r\nTotal : 42 euros.\r\n").encode()
        text = F.extract("a.eml", mail)[1]
        self.assertIn("Facture décembre", text)
        self.assertIn("42 euros", text)
        self.assertEqual(F.extract("envoi.py", b"x = '''\n" + mail + b"'''")[1][:3], "x =", "du code qui cite un e-mail reste du code")

    def test_base_sqlite_et_plist(self):
        with tempfile.TemporaryDirectory() as d:
            c = sqlite3.connect(Path(d) / "b.db")
            c.execute("CREATE TABLE clients(nom TEXT, age INT)")
            c.executemany("INSERT INTO clients VALUES(?,?)", [(f"Client {i}", i) for i in range(6000)])
            c.commit()
            c.close()
            raw = (Path(d) / "b.db").read_bytes()
        text = F.extract("b.db", raw)[1]
        self.assertIn("clients", text)
        self.assertIn("Client 5999", text)
        self.assertIn("valeur", F.extract("a.plist", plistlib.dumps({"cle": "valeur"}, fmt=plistlib.FMT_BINARY))[1])

    def test_rien_n_est_coupe(self):
        text = "ligne de texte\n" * 60_000 + "DERNIERE"
        self.assertTrue(F.extract("a.txt", text.encode())[1].endswith("DERNIERE"))
        rows = "\n".join(f"{i};x" for i in range(7000))
        self.assertIn("6999", F.extract("a.xlsx", F.build("a.xlsx", rows)[1])[1])

    def test_archives_dans_une_archive(self):
        deep = zipped(a__txt="au fond")
        for _ in range(archives.DEPTH):
            deep = zipped(i__zip=deep)
        self.assertNotIn("au fond", F.extract("a.zip", zipped(i__zip=deep))[1], "profondeur limitée")
        self.assertIn("au fond", F.extract("a.zip", zipped(i__zip=zipped(a__txt="au fond")))[1])

    def test_son(self):
        with patch.object(formats, "read_sound", return_value=("Bonjour à tous", "")):
            self.assertIn("Bonjour à tous", F.extract("a.mp3", b"ID3\x04" + bytes(200))[1])


if __name__ == "__main__":
    unittest.main()
