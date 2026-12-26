"""v0.9.5 : dictée locale (faster-whisper optionnel) et options du diagnostic."""
import base64
import http.client
import json
import sys
import os
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas import voice, setup_auto
from atlas.server import AppServer, Handler, State


class Voix(unittest.TestCase):
    def test_choix_du_modele(self):
        self.assertEqual(voice.model_name(16), "small")
        self.assertEqual(voice.model_name(4), "base")
        with patch.dict("os.environ", {"ATLAS_WHISPER": "medium"}):
            self.assertEqual(voice.model_name(4), "medium")

    def test_absent_ou_vide(self):
        with patch("atlas.voice.available", return_value=False):
            with self.assertRaises(RuntimeError):
                voice.transcribe(b"x" * 2000)
        with self.assertRaises(ValueError):
            voice.transcribe(b"")

    def test_transcription_avec_faux_whisper(self):
        seen = {}

        class Seg:
            def __init__(self, t): self.text = t

        class Model:
            def __init__(self, name, device, compute_type):
                seen["init"] = (name, device, compute_type)

            def transcribe(self, path, **kw):
                seen["path"] = path; seen["kw"] = kw
                self.check = Path(path).read_bytes()
                return [Seg(" Bonjour "), Seg("Atlas.")], types.SimpleNamespace(language="fr")
        fake = types.ModuleType("faster_whisper"); fake.WhisperModel = Model
        voice._model = None
        with patch.dict(sys.modules, {"faster_whisper": fake}), patch("atlas.voice.available", return_value=True):
            r = voice.transcribe(b"audio" * 300, ".webm", 16)
        voice._model = None
        self.assertEqual(r["text"], "Bonjour Atlas.")
        self.assertEqual(seen["init"], ("small", "cpu", "int8"))
        self.assertTrue(seen["kw"]["vad_filter"])
        self.assertFalse(Path(seen["path"]).exists())   # l'audio n'est pas gardé


class Diagnostic(unittest.TestCase):
    @patch("atlas.ollama.executable", return_value="/usr/bin/ollama")
    @patch("atlas.setup_auto.torch_status", return_value={"version": "2", "cuda": False})
    @patch("atlas.setup_auto.missing_libs", return_value=[])
    @patch("atlas.setup_auto.detect", return_value={"torch": "cpu", "notes": [], "nvidia": False, "cards": []})
    def test_options_voix_et_ocr(self, *_):
        with tempfile.TemporaryDirectory() as d:
            s = setup_auto.Setup(Path(d), None, None, None, autostart=False)
            with patch("importlib.util.find_spec", return_value=None):
                checks = {c["id"]: c for c in s.diagnose()}
        # v0.40.0 : la dictée n'existe pas pour Python 3.15 ; Atlas l'explique au lieu de proposer une installation vouée à l'échec.
        self.assertEqual((checks["voice"]["status"], checks["voice"]["repair"], checks["voice"]["impossible"]),
                         ("info", "voice", False) if sys.version_info < (3, 15) else ("info", None, True))
        # v0.34.0 : Windows lit lui-même le texte des images ; ailleurs, RapidOCR s'arrête à Python 3.12.
        self.assertEqual((checks["ocr"]["status"], checks["ocr"]["repair"]),
                         ("ok", None) if os.name == "nt" else ("info", "ocr" if sys.version_info < (3, 13) else None))
        self.assertIn("voice", setup_auto.Setup.REPAIRS)
        with tempfile.TemporaryDirectory() as d, patch("importlib.util.find_spec", return_value=True), patch("atlas.voice.broken", return_value=True):
            c = {c["id"]: c for c in setup_auto.Setup(Path(d), None, None, None, autostart=False).diagnose()}["voice"]
        self.assertEqual((c["status"], c["repair"]), ("attention", "voice"))   # bibliothèque audio trop récente

    def test_bibliotheque_audio_trop_recente(self):
        for v, bad in (("18.1.1", False), ("19.0.0", True)):
            with patch("importlib.metadata.version", return_value=v):
                self.assertIs(voice.broken(), bad)


class HTTP(unittest.TestCase):
    def test_api(self):
        with tempfile.TemporaryDirectory() as d:
            with patch("atlas.ollama.hardware", return_value={"ram": 16, "gpu": [], "recommended": "qwen2.5:7b"}):
                st = State(Path(d))
            srv = AppServer(("127.0.0.1", 0), Handler); srv.state = st
            th = threading.Thread(target=srv.serve_forever, daemon=True); th.start()
            try:
                def call(path, body=None):
                    c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=5)
                    h = {"X-Local-Token": st.token}
                    if body is not None:
                        h.update({"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{srv.server_port}"})
                    c.request("GET" if body is None else "POST", path, json.dumps(body) if body is not None else None, h)
                    r = c.getresponse(); out = (r.status, json.loads(r.read())); c.close(); return out
                self.assertEqual(call("/api/voice")[1]["model"], "small")
                with patch("atlas.voice.available", return_value=False):
                    code, body = call("/api/voice/transcribe", {"data": base64.b64encode(b"x" * 2000).decode()})
                self.assertEqual(code, 400); self.assertIn("Vérifier", body["error"])
                self.assertEqual(call("/api/voice/transcribe", {"data": "pas du base64!"})[0], 400)
                page = st.token and http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=5)
                page.request("GET", "/"); html = page.getresponse().read().decode(); page.close()
                self.assertIn('id="mic"', html)
            finally:
                srv.shutdown(); srv.server_close(); th.join(); st.close()


if __name__ == "__main__":
    unittest.main()
