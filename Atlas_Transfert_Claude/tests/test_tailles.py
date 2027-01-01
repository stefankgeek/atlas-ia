"""v0.88.0 : tailles choisies par la personne, et gros fichiers envoyés en morceaux."""
import base64
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas import tailles
from atlas.dossiers import Folders
from atlas.files import Files
from atlas.tailles import DEFAULT, MO, SIZES, Deposits, Sizes
from tests.test_online import ServerBase

b64 = lambda raw: base64.b64encode(raw).decode()


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)


class Reglage(Base):
    def test_garde_remet_et_refuse(self):
        s = Sizes()
        s.load(self.root)
        self.assertEqual(s.config, DEFAULT)
        s.configure({"fichier": 5, "memoire": 0})
        again = Sizes()
        again.load(self.root)
        self.assertEqual((again.config["fichier"], again.config["memoire"], again.config["dossier"]), (5, 0, DEFAULT["dossier"]))
        with self.assertRaisesRegex(ValueError, "Taille des fichiers"):
            again.check(6 * MO, "fichier", "a.txt")
        again.check(6 * MO, "memoire")
        self.assertIsNone(again.bytes("memoire"))
        for bad in ({"fichier": -1}, {"fichier": 1.5}, {"fichier": True}, {"fichier": "5"}, {"nombre": 10 ** 9}, {"fichier": float("nan")}):
            with self.subTest(bad), self.assertRaises(ValueError):
                again.configure(bad)
        self.assertEqual(again.configure({"reset": True})["config"], DEFAULT)
        (self.root / tailles.FILE).write_text("{abc", encoding="utf-8")
        again.load(self.root)
        self.assertEqual(again.config, DEFAULT)

    def test_sans_limite_le_pc_est_protege(self):
        s = Sizes()
        s.load(self.root)
        s.configure({"fichier": 0})
        with patch.object(tailles, "available_ram", return_value=100 * MO), self.assertRaisesRegex(ValueError, "mémoire vive"):
            s.check(80 * MO)
        with patch.object(tailles.shutil, "disk_usage", return_value=type("D", (), {"free": 500 * MO})()), self.assertRaisesRegex(ValueError, "disque"):
            s.check(80 * MO)


class Morceaux(Base):
    def test_arrive_entier_puis_efface(self):
        d = Deposits(self.root)
        raw = bytes(range(256)) * 20
        job = d.step({"step": "start", "name": "a.bin", "size": len(raw), "use": "fichier"})["id"]
        with self.assertRaises(ValueError):
            d.take(job)
        d.step({"step": "add", "id": job, "at": 0, "data": b64(raw[:3000])})
        for at, piece in ((0, raw[:10]), (3000, b""), (3000, raw[3000:] + b"x")):
            with self.subTest(at=at, size=len(piece)), self.assertRaises(ValueError):
                d.step({"step": "add", "id": job, "at": at, "data": b64(piece)})
        d.step({"step": "add", "id": job, "at": 3000, "data": b64(raw[3000:])})
        got, done = d.read({"depot": job}, "fichier")
        self.assertEqual(got, raw)
        done()
        self.assertEqual(list(d.dir.iterdir()), [])
        for bad in ("../../x", "", job):
            with self.subTest(bad), self.assertRaises(ValueError):
                d.take(bad)

    def test_trop_gros_annule_et_oublie(self):
        d = Deposits(self.root)
        with patch.dict(SIZES.config, {"memoire": 1}), self.assertRaisesRegex(ValueError, "Taille des fichiers"):
            d.start("a.pdf", 2 * MO, "memoire")
        job = d.start("a", 5, "fichier")["id"]
        d.step({"step": "cancel", "id": job})
        self.assertFalse((d.dir / job).exists())
        (d.dir / "vieux").write_bytes(b"x")
        d.start("b", 5, "fichier")
        self.assertFalse((d.dir / "vieux").exists())

    def test_gros_fichier_d_un_dossier(self):
        d, files = Deposits(self.root), Files(self.root, self.root / "travail")
        folders = Folders(files, d)
        raw = b"bonjour " * 400
        part = d.start("gros.txt", len(raw), "dossier")["id"]
        d.add(part, 0, b64(raw))
        job = folders.step({"step": "start", "name": "D"})["id"]
        folders.step({"step": "add", "id": job, "files": [{"path": "D/gros.txt", "depot": part}]})
        meta = folders.step({"step": "finish", "id": job})
        self.assertIn("bonjour", files.get(meta["id"])["members"][0]["text"])
        self.assertEqual(list(d.dir.iterdir()), [])


class Served(ServerBase):
    def setUp(self):
        super().setUp()
        self.addCleanup(SIZES.load, self.state.path if hasattr(self.state, "path") else self.root / "rien")

    def send(self, raw, use):
        job = self.post("/api/files/part", {"step": "start", "name": "a.txt", "size": len(raw), "use": use})["id"]
        for at in range(0, len(raw), 7000):
            self.post("/api/files/part", {"step": "add", "id": job, "at": at, "data": b64(raw[at:at + 7000])})
        return job

    def test_adresses(self):
        self.assertEqual(self.post("/api/tailles", {"fichier": 1})["config"]["fichier"], 1)
        self.assertIn("Taille des fichiers", self.post("/api/files/part", {"step": "start", "name": "a", "size": 2 * MO, "use": "fichier"}, 400)["error"])
        self.assertEqual(self.post("/api/tailles", {"reset": True})["config"], DEFAULT)
        text = ("Un long texte. " * 1500 + "Fin du texte.").encode()
        meta = self.post("/api/files/upload", {"name": "a.txt", "depot": self.send(text, "fichier")})
        self.assertTrue(self.state.files.get(meta["id"])["text"].endswith("Fin du texte."))
        note = self.post("/api/notes/import", {"name": "a.txt", "depot": self.send(text, "memoire")})["id"]
        self.assertTrue(self.state.memory.get_note(note)["text"].endswith("Fin du texte."))
        self.assertEqual(list(self.state.deposits.dir.iterdir()), [])

    def test_reprendre_ne_lance_rien_sans_accord(self):
        r = self.state.reprise.preview(True)
        self.assertEqual([x["id"] for x in r["parties"]], ["documents", "sites", "web", "index", "doublons"])
        self.assertEqual((r["parties"][0]["documents"], r["parties"][1]["pages"], r["parties"][3]["pret"], r["etat"]["etat"]), (0, 0, False, ""))
        self.assertFalse(self.state.sense.running or self.state.pc_learner.running)

    def test_reprendre_par_les_adresses(self):
        self.assertIn("Coche", self.post("/api/reprendre", {"tout": True, "parties": []}, 400)["error"])
        self.assertEqual(self.post("/api/reprendre", {"tout": True, "parties": ["web", "doublons", "inconnu"]})["etat"], "en_cours")
        self.assertEqual(self.post("/api/reprendre/pause", {})["etat"], "pause")
        self.assertEqual(self.post("/api/reprendre/suite", {})["etat"], "en_cours")
        end = time.time() + 30
        while self.state.reprise.active and time.time() < end:
            time.sleep(.1)
        self.assertEqual(self.state.reprise.view()["etat"], "terminee")
        self.assertEqual(self.post("/api/reprendre/rallumer", {})["rallumes"], 0)


if __name__ == "__main__":
    unittest.main()
