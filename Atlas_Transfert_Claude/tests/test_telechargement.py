"""v0.44.0 : téléchargement tel quel ou compressé, dans le dossier choisi."""
import base64
import http.client
import io
import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from atlas import archives, telechargement as T
from atlas.files import Files
from tests.test_online import ServerBase

STATIC = Path(__file__).parents[1] / "atlas" / "static"
b64 = lambda raw: base64.b64encode(raw).decode()


def bundle(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, raw in files.items():
            z.writestr(name, raw)
    return b64(buf.getvalue())


class SaveTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home = self.root / "Téléchargements"
        p = patch.object(T, "downloads", return_value=self.home)
        p.start()
        self.addCleanup(p.stop)
        self.work = self.root / "Atlas"
        self.work.mkdir()
        self.d = T.Downloads(self.root / "data", Files(self.root / "data", self.work), SimpleNamespace(get=lambda i: i, folder=lambda i: self.root / f"projet{i}"))

    def one(self, **kw):
        r = self.d.save({"name": "note.txt", "data": b64("été".encode()), **kw})
        self.assertEqual(len(r["paths"]), 1)
        return Path(r["paths"][0])

    def test_normal_dans_telechargements_sans_rien_remplacer(self):
        first, second = self.one(folder=str(self.home)), self.one()       # le dossier par défaut est créé s'il manque
        self.assertEqual((first, second.name), (self.home / "note.txt", "note (2).txt"))
        self.assertEqual(second.read_bytes(), "été".encode())
        self.assertEqual(self.one(name="../../x/a.tar.gz").name, "a.tar.gz")
        self.assertEqual(self.one(name="a.tar.gz").name, "a (2).tar.gz")

    def test_zip_et_dossier_choisi(self):
        other = self.root / "autre"
        other.mkdir()
        p = self.one(format=".zip", folder=str(other))
        self.assertEqual(p, other / "note.zip")
        self.assertEqual(zipfile.ZipFile(p).read("note.txt"), "été".encode())

    @unittest.skipUnless(archives.can_create(".7z"), "aucun outil 7z sur ce PC")
    def test_vrai_7z(self):
        p = self.one(format=".7z", name="résumé été.txt")
        self.assertEqual((p.name, p.read_bytes()[:6]), ("résumé été.7z", b"7z\xbc\xaf\x27\x1c"))
        if os.name == "nt":                    # relu avec l'outil de Windows
            import subprocess
            out = self.root / "sortie"
            out.mkdir()
            subprocess.run([archives._tool("tar"), "-xf", str(p), "-C", str(out)], check=True, timeout=60)
            self.assertEqual([f.read_bytes() for f in out.iterdir()], ["été".encode()])

    def test_rar_seulement_avec_winrar(self):
        with patch.object(archives, "_tool", side_effect=lambda k: None):
            self.assertEqual(T.formats(), [".zip"])
            with self.assertRaisesRegex(ValueError, "WinRAR"):
                self.one(format=".rar")
        with patch.object(archives, "_tool", side_effect=lambda k: k), patch.object(archives, "make_archive", return_value=b"Rar!") as make:
            self.assertEqual(T.formats(), [".7z", ".zip", ".rar"])
            self.assertEqual(self.d.load()["format"], ".7z")               # format compressé par défaut
            self.assertEqual(self.one(format=".rar").name, "note.rar")
            self.assertEqual(make.call_args[0][0], ".rar")

    def test_une_archive_reste_telle_quelle(self):
        self.assertEqual(self.one(name="pack.zip", format=".zip").read_bytes(), "été".encode())

    def test_plusieurs_fichiers_dans_un_dossier_ou_une_archive(self):
        data = bundle({"a.txt": b"A", "src/b.py": b"B", "../../dehors.txt": b"C"})
        folder = Path(self.d.save({"name": "projet 1.2.zip", "data": data, "bundle": True})["paths"][0])
        self.assertEqual(folder, self.home / "projet 1.2")
        self.assertEqual(sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()), ["a.txt", "dehors.txt", "src/b.py"])
        self.assertFalse((self.root / "dehors.txt").exists())
        self.assertEqual(Path(self.d.save({"name": "projet 1.2.zip", "data": data, "bundle": True})["paths"][0]).name, "projet 1.2 (2)")
        self.assertEqual(Path(self.d.save({"name": "projet 1.2.zip", "data": data, "bundle": True, "format": ".zip"})["paths"][0]).name, "projet 1.2.zip")

    def test_mes_fichiers(self):
        for n in ("a.txt", "b.txt"):
            (self.work / n).write_text(n)
        r = self.d.save({"names": ["a.txt", "b.txt"], "format": ".zip"})
        self.assertEqual((r["names"], sorted(zipfile.ZipFile(r["paths"][0]).namelist())), (["Mes fichiers.zip"], ["a.txt", "b.txt"]))
        self.assertEqual(self.d.save({"names": ["a.txt", "b.txt"]})["names"], ["a.txt", "b.txt"])
        (self.root / "projet3").mkdir()
        (self.root / "projet3" / "c.txt").write_text("c")
        self.assertEqual(self.d.save({"names": ["c.txt"], "project": 3, "format": ".zip"})["names"], ["c.zip"])
        for names in ([], ["../data/telechargement.json"], ["absent.txt"]):
            with self.assertRaises(ValueError):
                self.d.save({"names": names})
        with patch.object(T, "MAX_ARCHIVE", 3), self.assertRaisesRegex(ValueError, "format normal"):
            self.d.save({"names": ["a.txt"], "format": ".zip"})

    def test_reglages(self):
        v = self.d.view()
        self.assertEqual((v["folder"], v["compress"], v["ask"]), (str(self.home), False, True))
        other = self.root / "autre"
        other.mkdir()
        self.assertEqual(self.d.configure({"folder": f'"{other}"', "ask": False, "compress": True, "format": ".zip"})["folder"], str(other))
        self.assertEqual(self.one(), other / "note.txt")
        for bad in ({"folder": "relatif"}, {"folder": str(self.root / "absent")}, {"format": ".exe"}):
            with self.assertRaises(ValueError):
                self.d.configure(bad)
        other.joinpath("note.txt").unlink()
        other.rmdir()                          # disque débranché : refus clair, rien n'est créé ailleurs
        with self.assertRaisesRegex(ValueError, "introuvable"):
            self.one()
        self.assertEqual(self.d.configure({"folder": ""})["folder"], str(self.home))
        self.assertFalse(self.d.load()["ask"])

    def test_disque_plein_ne_laisse_pas_de_morceau(self):
        def full(f):
            f.write(b"deb")
            raise OSError(28, "No space left on device")
        self.home.mkdir()
        with self.assertRaises(OSError):
            T._write(self.home, "gros.bin", full)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_ouvrir_seulement_un_dossier_utilise(self):
        with self.assertRaises(ValueError):
            self.d.reveal(str(self.root))
        self.one()
        with patch.object(T.os, "startfile", create=True) as start, patch.object(T.subprocess, "Popen") as run:
            self.d.reveal(str(self.home))
        self.assertEqual(start.call_count + run.call_count, 1)


class PageTests(ServerBase):
    def test_adresses_et_page(self):
        c = http.client.HTTPConnection("127.0.0.1", self.app.server_port)
        for path in ("/api/downloads", "/telecharger.js"):
            c.request("GET", path, headers={"X-Local-Token": self.state.token})
            r = c.getresponse()
            body = r.read()
            self.assertEqual(r.status, 200, path)
            if path.startswith("/api"):
                self.assertIn(".zip", json.loads(body)["formats"])
        folder = self.root / "ici"
        folder.mkdir()
        r = self.post("/api/downloads/save", {"name": "a.txt", "data": b64(b"x"), "folder": str(folder)})
        self.assertEqual((folder / "a.txt").read_bytes(), b"x")
        self.assertEqual(r["names"], ["a.txt"])
        self.assertEqual(self.post("/api/downloads/config", {"folder": str(folder)})["folder"], str(folder))
        self.assertIn("introuvable", self.post("/api/downloads/save", {"name": "a", "data": "", "folder": str(folder / "non")}, 400)["error"])

    def test_aucun_bouton_ne_contourne_le_choix(self):
        for name in ("app.js", "agent.js"):
            self.assertNotIn(".download=", (STATIC / name).read_text(encoding="utf-8"), name)


if __name__ == "__main__":
    unittest.main()
