"""v0.28.0 : catalogue ouvert, mises à jour des IA et fichiers d'origine. Faux Hugging Face et faux Ollama, rien n'est téléchargé."""
import hashlib
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas import hub, installation, ollama, originals, resources, uncensored
from atlas.brain import AtlasBrain
from atlas.installation import PENDING, write
from tests.test_online import ServerBase

CARD = {"ram": 31.9, "ram_free": 20, "gpu": [], "gpu_other": [{"name": "AMD Radeon RX 6800 XT", "vram": 16.0, "vendor": "amd"}]}
SMALL = {"ram": 8, "ram_free": 5, "gpu": [], "gpu_other": []}
REPO = "unsloth/Test-9B-GGUF"


def layer(kind, content, size=0):
    return {"mediaType": "application/vnd.ollama.image." + kind, "digest": "sha256:" + hashlib.sha256(content).hexdigest(), "size": size or len(content)}


OLD = {"config": {}, "layers": [layer("model", b"poids 1", 5 * 10 ** 9), layer("template", b"a")]}
NEW = {"config": {}, "layers": [layer("model", b"poids 2", 6 * 10 ** 9), layer("template", b"a")]}
INFO = {"id": REPO, "gated": False, "tags": [], "cardData": {"license": "apache-2.0"}, "siblings": [
    {"rfilename": "Test-9B-Q4_K_M.gguf", "size": 5_700_000_000, "lfs": {"sha256": hashlib.sha256(b"poids 1").hexdigest()}},
    {"rfilename": "Test-9B-UD-Q6_K.gguf", "size": 7_500_000_000}, {"rfilename": "Test-9B-UD-IQ2_M.gguf", "size": 3_600_000_000},
    {"rfilename": "Test-9B-A-Q5_K_M.gguf", "size": 6_600_000_000}, {"rfilename": "Test-9B-B-Q5_K_M.gguf", "size": 6_700_000_000},
    {"rfilename": "BF16/Test-9B-BF16-00001-of-00002.gguf", "size": 10_000_000_000}, {"rfilename": "BF16/Test-9B-BF16-00002-of-00002.gguf", "size": 8_000_000_000},
    {"rfilename": "mmproj-F16.gguf", "size": 900_000_000}, {"rfilename": "MTP/mtp-Test.gguf", "size": 1}, {"rfilename": "README.md", "size": 5}]}


class Engine:
    def __init__(self, *names, hw=CARD):
        self.names, self.hw, self.download, self.jobs = list(names), hw, {"active": False}, []

    def installed_ollama(self):
        return [{"name": n, "digest": "d-" + n} for n in self.names]

    llama = originals = None

    def installed_all(self):
        return self.installed_ollama()

    def refresh_hardware(self, force=False):
        return self.hw

    def ensure(self):
        pass

    def launch(self, job, text):
        self.jobs.append(job)


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.pages = {}
        for p in (patch.object(hub, "fetch", self.fetch), patch.object(hub, "disk_free", lambda p: 200.0), patch.object(originals, "disk_free", lambda p: 200.0),
                  patch.object(hub, "ollama_folder", lambda: self.path / "ollama"), patch.object(originals, "ollama_folder", lambda: self.path / "ollama")):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(uncensored.EXTRA.clear)
        self.addCleanup(resources.EXTRA.clear)

    def fetch(self, url, accept="", **_):
        for part, value in self.pages.items():
            if part in url:
                return value
        raise ValueError("Introuvable : " + url)

    def make(self, *names, hw=CARD):
        return hub.Hub(self.path / "donnees", Engine(*names, hw=hw))

    def manifest(self, name, data, v2=True):
        host, owner, model, tag = hub.split(name)
        p = self.path / "ollama" / ("manifests-v2" if v2 else "manifests") / (host or ("ollama.com" if v2 else "registry.ollama.ai")) / owner / model / tag
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data), encoding="utf-8")


class NamesTests(Base):
    def test_noms(self):
        self.assertEqual(hub.split("qwen3:8b"), ("", "library", "qwen3", "8b"))
        self.assertEqual(hub.split("huihui_ai/qwen3.5-abliterated:9b"), ("", "huihui_ai", "qwen3.5-abliterated", "9b"))
        self.assertEqual(hub.split("hf.co/unsloth/X-GGUF:Q4_K_M"), ("hf.co", "unsloth", "X-GGUF", "Q4_K_M"))
        for bad in ("", "../x", "a/b/c/d", "hf.co/x", "x y", "http://x", "evil.com:80/a/b", "a/../b"):
            with self.assertRaises(ValueError, msg=bad):
                hub.split(bad)

    def test_liens_colles(self):
        for text, kind, value in (("https://huggingface.co/unsloth/", "hf", "unsloth"), ("https://huggingface.co/unsloth/X-GGUF/tree/main?a=b", "hf", "unsloth/X-GGUF"),
                                  ("hf.co/unsloth/X", "hf", "unsloth/X"), ("https://ollama.com/library/qwen3:8b", "ollama", "qwen3:8b"),
                                  ("huihui_ai/qwen3.5-abliterated:9b", "ollama", "huihui_ai/qwen3.5-abliterated:9b")):
            s = hub.parse_source(text)
            self.assertEqual((s["kind"], s["value"]), (kind, value))
        for bad in ("https://evil.com/x", "evil.com/x", "", "../..", "file:///etc/passwd"):
            with self.assertRaises(ValueError, msg=bad):
                hub.parse_source(bad)


class SelectionTests(Base):
    def test_selection_livree_valide(self):
        data = json.loads(hub.BUNDLED.read_text(encoding="utf-8"))
        self.assertTrue(hub.Hub._valid(data))
        for m in data["models"]:
            if m.get("uncensored"):
                self.assertTrue(uncensored.is_uncensored(m["id"]), m["id"])

    def test_nouvelle_selection_sans_mise_a_jour_d_atlas(self):
        h = self.make()
        data = json.loads(hub.BUNDLED.read_text(encoding="utf-8"))
        data["version"] += 1
        data["models"].append({"id": "hf.co/unsloth/Neuve-GGUF:Q4_K_M", "label": "Neuve", "gb": 5, "rank": 50, "replaces": ["qwen3:8b"]})
        self.pages["raw.githubusercontent.com"] = data
        h.refresh_selection()
        self.assertEqual(h.best("equilibre")["label"], "Neuve")
        for broken in ({**data, "version": 99, "models": [{"id": "../x"}]}, {"version": 99}, []):
            self.pages["raw.githubusercontent.com"] = broken
            h.refresh_selection()
            self.assertEqual(h.best("equilibre")["label"], "Neuve")

    def test_modes(self):
        h = self.make()
        sizes = [h.best(m)["gb"] for m in ("eco", "equilibre", "performance")]
        self.assertEqual(sizes, sorted(sizes))
        self.assertLess(sizes[0], sizes[2])
        self.assertLessEqual(sizes[2], 14)                                  # tient sur une carte de 16 Go
        self.assertIsNotNone(self.make(hw=SMALL).best("performance"))
        for m in hub.MODES:
            self.assertFalse(h.best(m)["uncensored"] or h.best(m)["blocked"])
        h.set_mode("eco")
        self.assertEqual(h.mode, "eco")
        with self.assertRaises(ValueError):
            h.set_mode("turbo")

    def test_couleurs(self):
        self.assertEqual(hub.fit(CARD, 9)[0], "ok")
        self.assertEqual(hub.fit(CARD, 17.5)[0], "attention")
        self.assertEqual(hub.fit(CARD, 140)[0], "erreur")
        self.assertEqual(hub.fit(SMALL, 2)[0], "ok")


class RepoTests(Base):
    def test_versions(self):
        self.pages["/api/models/" + REPO] = INFO
        r = self.make().repo(REPO)
        rows = {v["file"]: v for v in r["variants"]}
        self.assertEqual(rows["Test-9B-Q4_K_M.gguf"]["name"], f"hf.co/{REPO}:Q4_K_M")
        self.assertEqual(rows["Test-9B-Q4_K_M.gguf"]["gb"], 6.6)                                         # avec la partie qui voit les images
        self.assertEqual(rows["Test-9B-A-Q5_K_M.gguf"]["name"], f"hf.co/{REPO}:Test-9B-A-Q5_K_M.gguf")    # « Q5_K_M » désignerait deux fichiers
        big = rows["BF16/Test-9B-BF16.gguf"]
        self.assertEqual((len(big["files"]), big["gb"], big["name"], big["state"]), (2, 18.9, f"llama.cpp/{REPO}:BF16", "attention"))
        self.assertTrue(rows["Test-9B-UD-IQ2_M.gguf"]["weak"])
        self.assertEqual([v["file"] for v in r["variants"] if v["best"]], ["Test-9B-UD-Q6_K.gguf"])
        self.assertEqual(len(rows), 6)
        self.assertTrue(r["vision"])
        self.assertEqual(r["license"], "apache-2.0")

    def test_recherche_et_sources(self):
        row = {"id": REPO, "gated": False, "downloads": 5, "lastModified": "2026-12-01T00:00:00Z", "gguf": {"total": 9e9}, "tags": []}
        self.pages["/api/models?"] = [row, {**row, "id": "x/Ferme", "gated": "manual"}]
        h = self.make()
        self.assertEqual([r["id"] for r in h.search("test")["rows"]], [REPO])        # une seule fois, sans les dépôts fermés
        with self.assertRaises(ValueError):
            h.search("", "*")
        s = h.add_source("https://huggingface.co/MonEditeur", free=True)
        with self.assertRaisesRegex(ValueError, "déjà"):
            h.add_source("monediteur")
        self.assertTrue(h.search("test", s["id"])["rows"][0]["uncensored"])
        h.show_source("unsloth", False)
        self.assertFalse(next(x for x in h.sources() if x["id"] == "unsloth")["on"])
        h.remove_source(s["id"])
        self.assertNotIn(s["id"], [x["id"] for x in h.sources()])
        with self.assertRaises(ValueError):
            h.remove_source("unsloth")


class InstallTests(Base):
    def test_installer(self):
        self.pages["/manifests/"] = OLD
        h = self.make()
        with self.assertRaises(ValueError):
            h.install(f"hf.co/{REPO}:Q4_K_M")                               # sans accord
        self.assertEqual(h.install(f"hf.co/{REPO}:Q4_K_M", True)["gb"], 5.0)
        self.assertEqual(h.engine.jobs, [{"kind": "modele", "name": f"hf.co/{REPO}:Q4_K_M"}])
        name = "hf.co/moi/Anodine-GGUF:Q4_K_M"
        self.assertFalse(uncensored.is_uncensored(name))
        h.install(name, True, free=True)
        self.assertTrue(uncensored.is_uncensored(name))                     # jamais choisie d'office ensuite
        # Un moteur inconnu, ajouté plus tard à la sélection, ne casse rien : l'IA est montrée, pas installable.
        future = {**h.selection(), "version": 99, "models": [{"id": "hf.co/moi/Futur-GGUF:Q4_K_M", "label": "Futur", "gb": 1, "rank": 1, "engine": "futur"}]}
        write(h.path, hub.CACHE, future)
        self.assertTrue(h.rows()[0]["blocked"])
        with self.assertRaisesRegex(ValueError, "plus récente d'Atlas"):
            h.install("hf.co/moi/Futur-GGUF:Q4_K_M", True)

    def test_trop_grande_ou_disque_plein(self):
        self.pages["/manifests/"] = {"layers": [layer("model", b"x", 200 * 10 ** 9)]}
        with self.assertRaisesRegex(ValueError, "Trop grande"):
            self.make().install("qwen3:235b", True)
        self.pages["/manifests/"] = OLD
        with patch.object(hub, "disk_free", lambda p: 3.0), self.assertRaisesRegex(ValueError, "place"):
            self.make().install("qwen3:8b", True)

    def test_ia_sans_refus_preferee(self):
        h = self.make()
        free = "huihui_ai/qwen3.5-abliterated:9b"
        h.use_free(free)
        got = uncensored.choose(CARD, {free}, preferred=h.config()["libre"])
        self.assertEqual(got["model"]["name"], free)
        self.assertIsNone(uncensored.choose(CARD, set(), preferred=free)["model"])          # supprimée : retour au choix habituel
        with self.assertRaises(ValueError):
            h.use_free("qwen3:8b")

    def test_choix_automatique(self):
        self.make()
        items = [{"name": "qwen3:14b", "size": 9.3e9}, {"name": "hf.co/unsloth/Qwen3.8-27B-GGUF:UD-IQ3_S", "size": 12.7e9}, {"name": "qwen3:4b", "size": 2.5e9}]
        self.assertIn("Qwen3.8", resources.select_installed(items, CARD)[0])
        self.assertEqual(resources.select_installed(items, CARD, 6)[0], "qwen3:4b")
        self.assertIn("Qwen3.8", resources.select_installed(items[:2], CARD, 6)[0])          # rien d'assez petit : choix habituel


class UpdateTests(Base):
    def test_comparer(self):
        self.assertEqual(hub.compare(OLD, OLD), "")
        self.assertEqual(hub.compare(OLD, NEW), "version")
        self.assertEqual(hub.compare(OLD, {"layers": [OLD["layers"][0], layer("template", b"b")]}), "reglages")
        self.assertEqual(hub.compare(OLD, {"manifests": [{}]}), "")
        self.assertEqual(hub.compare({**OLD, "manifests": [{}]}, OLD), "")

    def test_fiche_locale(self):
        self.manifest("qwen3:8b", OLD, v2=False)
        self.assertEqual(hub.local_manifest("qwen3:8b"), OLD)
        self.manifest("qwen3:8b", NEW)
        self.assertEqual(hub.local_manifest("qwen3:8b"), NEW)                # la fiche récente passe avant
        self.assertIsNone(hub.local_manifest("absente:1b"))
        child = json.dumps(OLD).encode()
        blob = self.path / "ollama/blobs" / ("sha256-" + hashlib.sha256(child).hexdigest())
        blob.parent.mkdir(parents=True)
        blob.write_bytes(child)
        self.manifest("liste:1b", {"manifests": [{"digest": "sha256:" + hashlib.sha256(child).hexdigest(), "runner": "ggml"}]})
        self.assertEqual(hub.compare(hub.local_manifest("liste:1b"), OLD), "")

    def test_controle(self):
        h = self.make("qwen3:8b", "atlas-dense:8b", "perso:1b")
        self.manifest("qwen3:8b", OLD)
        self.manifest("perso:1b", OLD)
        self.pages["library/qwen3/manifests/8b"] = NEW
        h.check()
        u = h.updates()
        self.assertEqual([(r["name"], r["kind"], r["gb"]) for r in u["rows"]], [("qwen3:8b", "version", 6.0)])
        self.assertEqual([f["name"] for f in u["failed"]], ["perso:1b"])       # introuvable en ligne : dit, sans bloquer le reste
        self.assertEqual([p["label"] for p in u["proposals"]], ["Qwen3.5 9B"])
        with self.assertRaises(ValueError):
            h.update("qwen3:8b")
        h.update("qwen3:8b", True)
        self.assertEqual(h.engine.jobs, [{"kind": "maj", "name": "qwen3:8b"}])
        h.ignore(u["rows"][0]["key"])
        h.ignore(u["proposals"][0]["key"])
        self.assertEqual((h.updates()["rows"], h.updates()["proposals"]), ([], []))
        with self.assertRaises(ValueError):
            h.ignore("autre")

    def test_ia_deja_mise_a_jour_a_la_main(self):
        h = self.make("qwen3:8b")
        self.manifest("qwen3:8b", OLD)
        self.pages["library/qwen3/manifests/8b"] = NEW
        h.check()
        h.engine.installed_ollama = lambda: [{"name": "qwen3:8b", "digest": "autre"}]
        self.assertEqual(h.updates()["rows"], [])

    def test_ancienne_version_remise_si_la_nouvelle_est_muette(self):
        for ok in (True, False):
            engine, calls = AtlasBrain(self.path / "moteur"), []
            engine.stop_download = __import__("threading").Event()
            write(engine.path, PENDING, {"kind": "maj", "name": "qwen3:8b"})

            def request(path, data=None, timeout=10, method=None):
                calls.append((path, (data or {}).get("source") or (data or {}).get("model", "")))
                return __import__("io").BytesIO(json.dumps({"models": []}).encode())
            with patch.object(ollama, "request", request), patch.object(engine, "ensure"), patch.object(engine, "fetch"), \
                    patch.object(engine, "probe", return_value={"ok": ok, "detail": "muette"}):
                engine.run_job({"kind": "maj", "name": "qwen3:8b"})
            backup = installation.Installer.backup_name("qwen3:8b")
            expected = [("/api/tags", ""), ("/api/copy", "qwen3:8b")] + ([] if ok else [("/api/copy", backup)]) + [("/api/delete", backup)]
            self.assertEqual(calls, expected)
            self.assertEqual("remis l'ancienne" in engine.download["text"], not ok)
            self.assertEqual(engine.pending(), {})

    def test_copie_de_secours_jamais_montree(self):
        engine = AtlasBrain(self.path / "moteur")
        body = {"models": [{"name": installation.Installer.backup_name("a")}, {"name": "qwen3:8b"}]}
        with patch.object(engine, "ready", return_value=True), patch.object(ollama, "request", lambda *a, **k: __import__("io").BytesIO(json.dumps(body).encode())):
            self.assertEqual([m["name"] for m in engine.installed_ollama()], ["qwen3:8b"])


class OriginalsTests(Base):
    NAME = f"hf.co/{REPO}:Q4_K_M"

    def setUp(self):
        super().setUp()
        self.pages["/api/models/" + REPO] = INFO
        self.hub = self.make(self.NAME, "qwen3:8b")
        self.o = originals.Originals(self.path / "donnees", self.hub.engine, self.hub)
        self.manifest(self.NAME, OLD)
        self.manifest("qwen3:8b", OLD)
        self.blob = self.path / "ollama/blobs" / OLD["layers"][0]["digest"].replace(":", "-")
        self.blob.parent.mkdir(parents=True, exist_ok=True)
        self.blob.write_bytes(b"poids 1")
        self.o.configure(str(self.path / "rangement"), False)

    def test_vrai_nom_sans_place_en_plus(self):
        self.o.store(self.NAME)
        f = self.o.files(self.NAME)[0]
        self.assertEqual(Path(f["path"]), self.path / "rangement/unsloth/Test-9B-GGUF/Test-9B-Q4_K_M.gguf")
        self.assertTrue(f["linked"] and os.path.samefile(f["path"], self.blob))
        self.o.store("qwen3:8b")
        self.assertEqual(Path(self.o.files("qwen3:8b")[0]["path"]).name, "qwen3-8b.gguf")

    def test_autre_disque(self):
        with patch.object(originals.os, "link", side_effect=OSError("autre disque")):
            self.o.store(self.NAME)
            f = self.o.files(self.NAME)[0]
            self.assertFalse(f["linked"])
            self.assertEqual(Path(f["path"]).read_bytes(), b"poids 1")
            self.blob.write_bytes(b"abime !")
            Path(f["path"]).unlink()
            with self.assertRaisesRegex(ValueError, "abîmé"):
                self.o.store(self.NAME)
            self.assertEqual(list(Path(f["path"]).parent.iterdir()), [])         # aucun morceau laissé
            with patch.object(originals, "disk_free", lambda p: 0.1), self.assertRaisesRegex(ValueError, "place"):
                self.o.store(self.NAME)

    def test_suppression(self):
        self.o.store(self.NAME)
        path = Path(self.o.files(self.NAME)[0]["path"])
        self.o.forget(self.NAME)
        self.assertTrue(path.is_file())                                         # gardé sans demande explicite
        self.o.store(self.NAME)
        self.o.forget(self.NAME, delete=True)
        self.assertFalse(path.exists())
        self.assertTrue(self.blob.is_file())

    def test_rangement_automatique(self):
        with patch.object(self.o, "keep") as keep:
            self.o.after_install(self.NAME)
            keep.assert_not_called()
            self.o.configure(str(self.path / "rangement"), True)
            self.o.after_install(self.NAME)
            keep.assert_called_once_with(self.NAME)

    def test_dossier_refuse(self):
        for bad in ("", "relatif", str(self.path / "ollama" / "x")):
            with self.assertRaises(ValueError):
                self.o.configure(bad, False)


class RoutesTests(ServerBase):
    def test_routes(self):
        import urllib.request

        def get(path):
            url = f"http://127.0.0.1:{self.app.server_port}{path}"
            with urllib.request.urlopen(urllib.request.Request(url, headers={"X-Local-Token": self.state.token}), timeout=20) as r:
                return json.load(r)
        self.addCleanup(uncensored.EXTRA.clear)
        self.addCleanup(resources.EXTRA.clear)
        with patch.object(self.state.engine, "refresh_hardware", return_value=CARD), patch.object(hub, "fetch", side_effect=ValueError("hors ligne")):
            view = get("/api/hub")
            self.assertEqual([m["id"] for m in view["modes"]], list(hub.MODES))
            self.assertEqual(self.post("/api/hub/mode", {"mode": "eco"})["mode"], "eco")
            self.assertIn("hors ligne", self.post("/api/hub/install", {"name": "qwen3:8b", "confirm": True}, 400)["error"])
            self.post("/api/hub/check", {})
            end = time.monotonic() + 10
            while get("/api/hub/updates")["checking"] and time.monotonic() < end:
                time.sleep(0.05)
            shown = {s["id"]: s["on"] for s in self.post("/api/hub/source", {"action": "show", "id": "qwen", "on": False})["sources"]}
            self.assertEqual((shown["qwen"], shown["google"]), (False, True))
            self.assertIn("folder", get("/api/originals"))


if __name__ == "__main__":
    unittest.main()
