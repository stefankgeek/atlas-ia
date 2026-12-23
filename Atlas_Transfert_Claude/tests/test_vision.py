"""v0.9.4 : vision (images montrées aux modèles qui voient) et OCR optionnel."""
import base64
import io
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas.files import Files, image_for_model
from atlas.ollama import Engine
from atlas.resources import CATALOG, recommend
from atlas.assistant import reply
from atlas.memory import Memory


def png(w=3000, h=1000):
    from PIL import Image
    buf = io.BytesIO(); Image.new("RGB", (w, h), (200, 30, 30)).save(buf, "PNG"); return buf.getvalue()


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class Vision(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_image_reduite_pour_le_modele(self):
        from PIL import Image
        img = Image.open(io.BytesIO(base64.b64decode(image_for_model(png()))))
        self.assertEqual((img.format, max(img.size)), ("JPEG", 1568))

    def test_fichier_image(self):
        f = Files(self.tmp.name, work=Path(self.tmp.name) / "w")
        meta = f.upload("photo.png", base64.b64encode(png(400, 300)).decode())
        self.assertEqual(meta["kind"], "Image")
        self.assertTrue(f.image(meta["id"]))
        doc = f.upload("note.txt", base64.b64encode(b"bonjour").decode())
        self.assertIsNone(f.image(doc["id"]))

    def test_capacites_et_choix(self):
        e = Engine.__new__(Engine)
        e.model_items = lambda: [{"name": "llama3:8b", "size": 4e9}, {"name": "qwen2.5vl:7b", "size": 6e9}, {"name": "gemma3:4b", "size": 3e9}]
        caps = {"llama3:8b": ["completion"], "qwen2.5vl:7b": ["completion", "vision"], "gemma3:4b": ["completion", "vision"]}

        def fake(path, payload, timeout):
            return FakeResp(json.dumps({"capabilities": caps[payload["model"]]}).encode())
        with patch("atlas.ollama.request", side_effect=fake) as req:
            self.assertEqual(e.vision_models(), ["gemma3:4b", "qwen2.5vl:7b"])   # le plus léger d'abord
            e.capabilities("gemma3:4b")
            self.assertEqual(req.call_count, 3)   # en cache
        with patch("atlas.ollama.request", side_effect=OSError("arrêté")):
            self.assertEqual(Engine.__new__(Engine).capabilities("x"), [])

    def test_images_dans_le_message(self):
        class Eng:
            def tags(self):
                return ["qwen2.5vl:7b"]

            def chat(self, model, messages, **kw):
                self.sent = messages; return "Une image rouge."
        m = Memory(Path(self.tmp.name) / "a.db"); c = m.new_chat(); eng = Eng()
        reply(eng, m, c, "Que vois-tu ?", "qwen2.5vl:7b", use_memory=False, images=["QUJD"])
        self.assertEqual(eng.sent[-1]["images"], ["QUJD"])
        reply(eng, m, c, "Et là ?", "qwen2.5vl:7b", use_memory=False)
        self.assertNotIn("images", eng.sent[-1])

    def test_catalogue(self):
        vis = [k for k, v in CATALOG.items() if v.get("vision")]
        self.assertGreaterEqual(len(vis), 2)
        self.assertNotIn(recommend({"ram": 64, "ram_free": 60, "gpu": [{"vram": 24}]}), vis)


if __name__ == "__main__":
    unittest.main()
