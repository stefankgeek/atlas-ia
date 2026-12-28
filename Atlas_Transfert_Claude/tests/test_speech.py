"""v0.22.0 : belles voix. Aucun téléchargement réel : un petit serveur local et de faux moteurs."""
import base64
import hashlib
import http.client
import io
import json
import tarfile
import tempfile
import threading
import unittest
import wave
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from atlas import speech, speech_worker
from atlas.speech import ENGINES, Speech
from tests.test_online import ServerBase


def sound(seconds=1.0):
    out = io.BytesIO()
    with wave.open(out, "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(8000); f.writeframes(b"\1\0" * int(8000 * seconds))
    return out.getvalue()


class Fake:
    """Moteur factice : retient ce qu'on lui demande et refuse de lire si « panne » est posé."""
    made, broken = [], False

    def __init__(self, folder, log):
        self.folder, self.said, self.on = Path(folder), [], True
        Fake.made.append(self)

    def say(self, text, voice):
        if Fake.broken:
            raise RuntimeError("panne")
        self.said.append((text, voice["label"]))
        return sound()

    def alive(self):
        return self.on

    def stop(self):
        self.on = False


class Files(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"poids de la voix")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), Files)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close); self.addCleanup(srv.shutdown)
        raw = b"poids de la voix"
        file = {"url": f"http://127.0.0.1:{srv.server_port}/m", "sha256": hashlib.sha256(raw).hexdigest(), "size": len(raw),
                "folder": "modele", "name": "modele.gguf"}
        fakes = {k: {**e, "files": [dict(file)], "pip": [], "disk": 0} for k, e in ENGINES.items()}
        Fake.made, Fake.broken = [], False
        for p in (patch.dict(speech.ENGINES, fakes), patch.dict(speech.CLASSES, {k: Fake for k in speech.CLASSES})):
            p.start(); self.addCleanup(p.stop)
        self.s = self.open()

    def open(self, load=None):
        s = Speech(self.tmp.name, load)
        self.addCleanup(s.close)
        return s

    def install(self, engine):
        self.s.install(engine, True)
        self.s.worker.join(20)
        return self.s.status()

    def folders(self):
        return sorted(d.name for d in (Path(self.tmp.name) / "voix").iterdir() if d.is_dir())


class ReplaceTests(Base):
    def test_accord_obligatoire(self):
        with self.assertRaises(ValueError):
            self.s.install("kokoro")
        with self.assertRaises(ValueError):
            self.s.install("autre", True)

    def test_la_nouvelle_voix_remplace_l_ancienne(self):
        self.assertEqual(self.install("kokoro")["engine"], "kokoro")
        self.s.say("Bonjour")
        reader = self.s.running
        st = self.install("qwen")
        self.assertEqual((st["engine"], self.folders()), ("qwen", ["qwen"]))
        self.assertIn("Kokoro a été désinstallée", st["job"]["text"])
        self.assertFalse(reader.alive())                       # l'ancienne ne tourne plus : ses fichiers sont libérés
        self.assertEqual(self.open().config["engine"], "qwen")   # gardé au prochain démarrage

    def test_un_echec_garde_l_ancienne(self):
        self.install("kokoro")
        with patch.dict(speech.ENGINES["qwen"]["files"][0], {"sha256": "0" * 64}):
            st = self.install("qwen")
        self.assertEqual((st["engine"], self.folders()), ("kokoro", ["kokoro"]))
        self.assertIn("Kokoro est toujours là", st["job"]["error"])
        Fake.broken = True                                     # bien téléchargée, mais muette sur ce PC
        st = self.install("qwen")
        self.assertEqual((st["engine"], self.folders()), ("kokoro", ["kokoro"]))
        Fake.broken = False
        self.assertTrue(self.s.say("Toujours là"))

    def test_annuler(self):
        self.install("kokoro")
        with patch.object(self.s, "_pip", side_effect=lambda *a: None), patch.object(self.s.cancel_event, "clear"):
            self.s.cancel()
            st = self.install("qwen")
        self.assertEqual((st["engine"], st["job"]["error"], self.folders()), ("kokoro", "", ["kokoro"]))
        self.assertIn("annulée", st["job"]["text"])

    def test_restes_supprimes_au_demarrage(self):
        self.install("kokoro")
        for name in ("qwen", "en-cours-qwen"):
            (Path(self.tmp.name) / "voix" / name).mkdir()
        self.open()
        self.assertEqual(self.folders(), ["kokoro"])

    def test_desinstaller(self):
        self.install("kokoro")
        self.assertEqual((self.s.remove()["engine"], self.folders()), ("", []))
        with self.assertRaises(ValueError):
            self.s.say("Bonjour")


class ReadTests(Base):
    def test_lecture_et_choix(self):
        self.install("kokoro")
        self.s.configure({"voice": "nicola"})
        self.s.say("Un\n  deux"); self.s.say("Trois", "siwis")
        self.assertEqual(self.s.running.said, [("Un deux", "Nicola"), ("Trois", "Siwis")])
        for bad in ("", "  ", "x" * 701):
            with self.assertRaises(ValueError):
                self.s.say(bad)
        with self.assertRaises(ValueError):
            self.s.configure({"voice": "moi"})

    def test_memoire_rendue(self):
        self.install("kokoro"); self.s.say("Bonjour")
        with patch.object(speech, "IDLE", 0):
            self.s._idle()
        self.assertIsNone(self.s.running)
        self.assertTrue(self.s.say("Encore"))

    def test_carte_pleine(self):
        self.install("qwen")
        used = {"v": 15.0}
        self.s.load = lambda: {"gpus": [{"vram_used": used["v"], "vram_total": 16.0}]}
        with self.assertRaisesRegex(RuntimeError, "mémoire libre"):
            self.s.say("Bonjour")
        used["v"] = 4.0
        self.assertTrue(self.s.say("Bonjour"))

    def test_reference_fidele_conserve_audio_et_mots(self):
        self.install("qwen")
        raw=sound(8)
        text="Salut, j'parle avec mon accent, hein !"
        with self.assertRaises(ValueError):
            self.s.record(raw,True,True,"")
        r=self.s.record(raw,True,True,text)
        self.assertTrue(r["fidelity"])
        self.assertEqual(self.s.original(),raw)
        self.assertEqual(self.s.voices("qwen")["moi"]["text"],text)
        self.s.reference(True,"Une transcription corrigée par moi")
        self.assertEqual(self.s.original(),raw)
        self.assertEqual(self.s.voices("qwen")["moi"]["text"],"Une transcription corrigée par moi")
        self.assertEqual(self.s.reference(False,None)["fidelity"],False)
        self.assertEqual(self.s.voices("qwen")["moi"]["text"],speech.READ_ME)
        self.s.forget()
        with self.assertRaises(ValueError):
            self.s.original()

    def test_ma_voix(self):
        self.install("qwen")
        with self.assertRaises(ValueError):
            self.s.record(sound(8))                            # sans accord
        for bad in (sound(1), sound(40), b"pas un son"):
            with self.assertRaises(ValueError):
                self.s.record(bad, True)
        self.assertTrue(self.s.record(sound(8), True)["personal"])
        self.s.configure({"voice": "moi"})
        self.install("kokoro")
        self.assertTrue(self.s.clip.is_file())                 # un remplacement ne supprime jamais l'enregistrement
        self.assertNotIn("moi", self.s.voices("kokoro"))
        self.assertFalse(self.s.forget()["personal"])


class ArchiveTests(unittest.TestCase):
    def test_rien_hors_du_dossier(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); (d / "out").mkdir()
            with zipfile.ZipFile(d / "a.zip", "w") as z:
                z.writestr("../../mal.txt", "x"); z.writestr("bin/llama-server.exe", "y")
            speech.unpack(d / "a.zip", d / "out", "a.zip")
            with tarfile.open(d / "b.tar.bz2", "w:bz2") as t:
                for name in ("../mal2.txt", "k/model.onnx"):
                    info = tarfile.TarInfo(name); info.size = 1; t.addfile(info, io.BytesIO(b"z"))
            speech.unpack(d / "b.tar.bz2", d / "out", "b.tar.bz2", ("model.onnx",))
            self.assertEqual(sorted(p.name for p in (d / "out").iterdir()), ["llama-server.exe", "mal.txt", "model.onnx"])
            self.assertEqual(sorted(p.name for p in d.iterdir()), ["a.zip", "b.tar.bz2", "out"])


class PhonemeTests(unittest.TestCase):
    def test_ponctuation_gardee(self):
        said = []
        out = speech_worker.phonemes("Bonjour ! Ça coûte 25,5 euros (environ)... Oui ?", lambda t: said.append(t) or "a^ɪ (en)t^ʃ-")
        self.assertEqual(said, ["Bonjour", "Ça coûte 25,5 euros", "environ", "Oui"])
        self.assertEqual(out, "I ʧ! I ʧ, I ʧ… I ʧ?")
        speech_worker.phonemes("Je suis Atlas.", lambda t: said.append(t) or "a")
        self.assertEqual(said[-1], "Je suis Atlasse")            # le « s » final s'entend

    def test_moteurs_verifiables(self):
        for e in ENGINES.values():
            for f in e["files"]:
                self.assertTrue(f["url"].startswith("https://"))
                self.assertRegex(f["sha256"], r"^[0-9a-f]{64}$")
                self.assertNotRegex(f["url"], r"/main/|/latest/|@")   # version figée


class HTTPTests(ServerBase):
    def call(self, path, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.app.server_port, timeout=20)
        h = {"X-Local-Token": self.state.token}
        if body is not None:
            h.update({"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{self.app.server_port}"})
        c.request("GET" if body is None else "POST", path, None if body is None else json.dumps(body), h)
        r = c.getresponse(); out = r.status, r.getheader("Content-Type"), r.read(); c.close()
        return out

    def test_api(self):
        code, _, raw = self.call("/api/speech")
        st = json.loads(raw)
        self.assertEqual((code, st["engine"], [e["id"] for e in st["engines"]]), (200, "", ["kokoro", "qwen"]))
        self.assertTrue(all(v["sample"] for e in st["engines"] for v in e["voices"]))
        code, kind, raw = self.call(st["engines"][0]["voices"][0]["sample"])
        self.assertEqual((code, kind), (200, "audio/mpeg")); self.assertGreater(len(raw), 5000)
        self.assertEqual(self.call("/voix/../app.js")[0], 404)
        self.assertEqual(self.call("/api/speech/say", {"text": "Bonjour"})[0], 400)
        self.assertEqual(self.call("/api/speech/install", {"engine": "kokoro"})[0], 400)       # accord manquant
        self.assertEqual(self.call("/api/speech/record", {"data": base64.b64encode(sound(8)).decode()})[0], 400)
        with patch.object(self.state.speech, "say", return_value=sound()):
            self.assertEqual(self.call("/api/speech/say", {"text": "Bonjour"})[:2], (200, "audio/wav"))


if __name__ == "__main__":
    unittest.main()
