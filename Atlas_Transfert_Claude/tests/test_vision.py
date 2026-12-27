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
from atlas.resources import CATALOG, recommend, select_installed
from atlas.assistant import reply
from atlas.memory import Memory
from atlas import vision
from tests.test_online import ServerBase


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

    def test_consigne_courte_pour_un_modele_qui_voit(self):
        from atlas.files import FILE_GUIDE

        class Eng:
            def tags(self):
                return ["v"]

            def chat(self, model, messages, **kw):
                self.system = messages[0]["content"]; return "ok"
        m = Memory(Path(self.tmp.name) / "b.db"); c = m.new_chat(); eng = Eng()
        for question, images, guide, rule in (("Que vois-tu ?", ["QUJD"], False, True), ("Fais un tableau Excel des prix", ["QUJD"], True, True),
                                              ("Bonjour", [], False, False), ("Crée un fichier Word", [], True, False)):
            reply(eng, m, c, question, "v", use_memory=False, images=images)
            self.assertEqual((FILE_GUIDE in eng.system, vision.RULE in eng.system), (guide, rule), question)

    def test_jamais_choisi_pour_le_texte_s_il_y_a_mieux(self):
        hw = {"ram": 64, "ram_free": 60}
        small, eyes = {"name": "qwen3:0.6b", "size": 5e8}, {"name": vision.LARGE, "size": 6.2e9}
        self.assertEqual(select_installed([small, eyes], hw)[0], "qwen3:0.6b")
        self.assertEqual(select_installed([eyes], hw)[0], vision.LARGE)

    def test_liste_lente_apres_un_telechargement(self):
        seen = {}
        engine = Engine.__new__(Engine)
        with patch.object(Engine, "ready", lambda s: True), \
             patch("atlas.ollama.request", lambda path, data=None, timeout=10, method=None: seen.update({path: timeout}) or FakeResp(b'{"models": []}')):
            engine.model_items()
        self.assertGreaterEqual(seen["/api/tags"], 15)

    def test_catalogue(self):
        vis = [k for k, v in CATALOG.items() if v.get("vision")]
        self.assertGreaterEqual(len(vis), 2)
        self.assertNotIn(recommend({"ram": 64, "ram_free": 60, "gpu": [{"vram": 24}]}), vis)


class ChoiceTests(unittest.TestCase):
    """v0.25.0 : modèle de vision proposé selon le PC."""

    def test_taille_selon_la_machine(self):
        amd = lambda v: [{"name": "Radeon", "vram": v, "vendor": "amd"}]
        for name, hw, cpu, expected in (
                ("RX 6800 XT 16 Go", {"ram": 32, "gpu_other": amd(16)}, False, vision.MEDIUM),      # pas de 8B sous Vulkan
                ("AMD 24 Go", {"ram": 64, "gpu_other": amd(24)}, False, vision.MEDIUM),
                ("NVIDIA 12 Go", {"ram": 32, "gpu": [{"vram": 12, "free": 1}]}, False, vision.LARGE),
                ("NVIDIA 12 Go, processeur imposé", {"ram": 32, "gpu": [{"vram": 12, "free": 1}]}, True, vision.MEDIUM),
                ("NVIDIA 6 Go, 8 Go de RAM", {"ram": 8, "gpu": [{"vram": 6, "free": 6}]}, False, vision.SMALL),
                ("8 Go sans carte", {"ram": 8}, False, vision.SMALL),
                ("non détecté", {}, False, vision.SMALL)):
            with self.subTest(name):
                offer = vision.recommend(hw, cpu)
                self.assertEqual(offer["name"], expected)
                self.assertTrue(CATALOG[expected]["vision"])

    def test_le_conseille_passe_avant_le_plus_leger(self):
        hw = {"ram": 32, "gpu_other": [{"vram": 16, "vendor": "amd"}]}
        self.assertEqual(vision.pick([vision.SMALL, vision.MEDIUM, vision.LARGE], hw), vision.MEDIUM)
        self.assertEqual(vision.pick(["gemma3:4b", vision.LARGE], hw), "gemma3:4b")


class ChatTests(ServerBase):
    """Parcours complet par l'interface, avec un moteur simulé."""

    def setUp(self):
        super().setUp()
        self.addCleanup(self.state.engine.close)
        self.names = ["qwen3:14b"]
        hw = {"ram": 32, "ram_free": 20, "gpu": [], "gpu_other": [{"name": "Radeon", "vram": 16, "vendor": "amd"}], "cores": 8}
        e = self.state.engine
        self.calls = []

        def chat(model, messages, **kw):
            self.calls.append((model, messages))
            e.last_metrics = {}
            return "Un rectangle rouge."
        for p in (patch.object(e, "model_items", lambda: [{"name": n, "size": 3e9} for n in self.names]),
                  patch.object(e, "refresh_hardware", lambda force=False: hw), patch.object(e, "chat", chat),
                  patch.object(e, "capabilities", lambda m: ["vision"] if "vl" in m else ["completion"]),
                  patch.object(e, "ready", lambda: True), patch.object(e, "close", lambda: None)):
            p.start()
            self.addCleanup(p.stop)

    def join(self, text=""):
        with patch("atlas.files.ocr", return_value=text):
            return self.state.files.upload("photo.png", base64.b64encode(png(60, 40)).decode())["id"]

    def look(self, status=200, **kw):
        return super().ask("Que vois-tu ?", status, **{"model": "auto", "skills_mode": "off", **kw})

    def test_sans_modele_de_vision_atlas_propose_au_lieu_de_deviner(self):
        fid = self.join()
        r = self.look(files=[fid])
        self.assertEqual(self.calls, [])                    # le modèle qui ne voit pas n'est pas interrogé
        self.assertEqual(r["metadata"]["vision_offer"], {"name": vision.MEDIUM, "gb": 3.3, "size": "3,3 Go"})
        self.assertEqual([f["id"] for f in r["metadata"]["files"]], [fid])      # pour reprendre avec la même image
        self.assertIn("3,3 Go", r["answer"])

    def test_texte_lu_dans_l_image(self):
        r = self.look(files=[self.join("TOTAL 42 EUROS")])
        sent = self.calls[-1][1][-1]
        self.assertNotIn("images", sent)
        self.assertIn(vision.NOT_SHOWN.strip(), sent["content"])
        self.assertIn("TOTAL 42 EUROS", sent["content"])
        self.assertEqual(r["metadata"]["vision_offer"]["name"], vision.MEDIUM)

    def test_modele_de_vision_puis_retour_au_modele_habituel(self):
        fid = self.join()
        self.look(files=[fid])
        self.names.append(vision.MEDIUM)
        r = self.look(files=[fid])
        model, messages = self.calls[-1]
        self.assertEqual((model, len(messages[-1]["images"])), (vision.MEDIUM, 1))
        self.assertNotIn("vision_offer", r["metadata"])
        self.assertFalse([m for m in messages if "Je ne peux pas encore voir" in m["content"]])
        self.look()
        self.assertEqual(self.calls[-1][0], "qwen3:14b")
        self.assertNotIn("images", self.calls[-1][1][-1])

    def test_rien_de_l_image_n_est_retenu_sans_clic(self):
        self.names.append(vision.MEDIUM)
        project = self.post("/api/projects/create", {"name": "Factures"})["id"]
        seen = []
        with patch.object(self.state.evolutive, "observe", lambda c, q, a: seen.append((q, a))):
            r = self.look(files=[self.join()])
        self.assertTrue(r["metadata"]["image"])
        self.assertEqual(seen, [("Que vois-tu ?", "")])
        self.look()                                                        # question sans image : retenue comme avant
        with self.state.memory.connect() as c:
            c.execute("UPDATE messages SET content='Je suis client EDF' WHERE role='user' AND id=(SELECT min(id) FROM messages)")
            c.execute("UPDATE messages SET content='Facture 85 euros' WHERE role='assistant' AND id=(SELECT min(id) FROM messages WHERE role='assistant')")
            c.execute("UPDATE chats SET project=?", (project,))
            last = c.execute("SELECT max(id) FROM messages").fetchone()[0]
        told = []
        with patch.object(self.state.engine, "chat", lambda m, messages, **k: told.append(messages[-1]["content"]) or '{"souvenirs": []}'):
            self.state.personal.learn(self.state.engine, "qwen3:14b")
            self.state.projects.refresh_memory(project, self.state.engine, "qwen3:14b")
        self.assertEqual(len(told), 2)
        for text in told:
            self.assertIn("Je suis client EDF", text)
            self.assertIn("Un rectangle rouge.", text)
            self.assertNotIn("85 euros", text)
        self.assertEqual(self.state.personal.settings()["learned_msg"], last)
        self.assertTrue(vision.about_image("assistant", '{"vision": {"model": "x"}}'))      # conversation d'avant la 0.26.0
        self.assertFalse(vision.about_image("user", '{"image": true}'))

    def test_texte_retenu_puis_reutilise_sans_image(self):
        nid = self.post("/api/notes/add", {"title": "Facture EDF", "text": "Vu sur une image : 85 euros, à payer le 10 janvier.", "kind": "image"})["id"]
        ask = lambda: self.ask("Quand dois-je payer EDF ?", model="auto", skills_mode="off")
        r = ask()
        self.assertEqual([x["title"] for x in r["metadata"]["memory"]], ["Facture EDF"])
        self.assertIn("10 janvier", json.dumps(self.calls[-1][1], ensure_ascii=False))
        self.post("/api/notes/delete", {"id": nid})
        self.assertEqual(ask()["metadata"]["memory"], [])

    def test_installation_seulement_avec_accord(self):
        with patch.object(self.state.engine, "pull") as pull, patch("atlas.model_catalog.disk_free", return_value=100):
            self.post("/api/vision/install", {}, 400)
            pull.assert_not_called()
            self.post("/api/vision/install", {"confirm": True})
            pull.assert_called_once_with(vision.MEDIUM)
        with patch.object(self.state.engine, "pull") as pull, patch("atlas.model_catalog.disk_free", return_value=3):
            self.assertIn("Place insuffisante", self.post("/api/vision/install", {"confirm": True}, 400)["error"])
            pull.assert_not_called()


if __name__ == "__main__":
    unittest.main()
