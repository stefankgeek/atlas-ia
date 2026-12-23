"""v0.29.0 : second moteur (llama.cpp). Faux llama-server et faux Hugging Face, rien n'est téléchargé sur Internet."""
import hashlib
import io
import json
import os
import struct
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from atlas import gguf_file, hub, installation, llamacpp, ollama, originals, resources, uncensored
from atlas.brain import AtlasBrain
from atlas.installation import PENDING
from tests.test_online import ServerBase

FAKE = Path(__file__).with_name("faux_llama.py")
REPO = "editeur/Grande-35B-GGUF"
NAME = "llama.cpp/" + REPO + ":UD-Q4_K_M"


def gguf(tensors=("blk.0.w",), fill=b"", **settings):
    text = lambda s: struct.pack("<Q", len(s.encode())) + s.encode()
    out = b"GGUF" + struct.pack("<IQQ", 3, len(tensors), len(settings) + 1)
    out += text("vocabulaire") + struct.pack("<IIQ", 9, 8, 20) + b"".join(text(str(i)) for i in range(20))
    for k, v in settings.items():
        out += text(k.replace("__", ".")) + struct.pack("<I", 8) + text(v)
    for t in tensors:
        out += text(t) + struct.pack("<IQIQ", 1, 32, 0, 0)
    return out + fill


CHAT = {"general__architecture": "qwen4exp", "tokenizer__chat_template": "{% if enable_thinking %}<think>{% endif %}{{ tools }}"}
FILES = {"UD-Q4_K_M/G-UD-Q4_K_M-00001-of-00002.gguf": gguf(fill=b"a" * 300_000, **CHAT),
         "UD-Q4_K_M/G-UD-Q4_K_M-00002-of-00002.gguf": gguf(("per_layer_token_embd.weight",), b"t" * 200_000),
         "UD-Q6_K/G-UD-Q6_K-00001-of-00002.gguf": gguf(fill=b"b" * 300_000, **CHAT),
         "UD-Q6_K/G-UD-Q6_K-00002-of-00002.gguf": gguf(("per_layer_token_embd.weight",), b"t" * 200_000),
         "UD-Q8_0/G-UD-Q8_0-00001-of-00002.gguf": b"seul", "mmproj-BF16.gguf": b"yeux bf16", "mmproj-F16.gguf": b"yeux f16"}


class Site(BaseHTTPRequestHandler):
    """Faux Hugging Face : reprise au milieu d'un fichier, et coupure à la demande."""
    files, cut, asked = {}, 0, []

    def log_message(self, *a):
        pass

    def do_GET(self):
        name = self.path.split("/resolve/")[1].split("/", 1)[1]
        data, begin = type(self).files[name], self.headers.get("Range")
        type(self).asked.append((name, begin))
        start = int(begin.split("=")[1].split("-")[0]) if begin else 0
        end = int(begin.split("-")[1] or len(data) - 1) if begin else len(data) - 1
        body = data[start:end + 1]
        self.send_response(206 if begin else 200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if type(self).cut and name.endswith("00001-of-00002.gguf"):
            type(self).cut -= 1
            body = body[:100_000]
        self.wfile.write(body)


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        Site.files, Site.cut, Site.asked = dict(FILES), 0, []
        site = ThreadingHTTPServer(("127.0.0.1", 0), Site)
        threading.Thread(target=site.serve_forever, daemon=True).start()
        self.addCleanup(site.server_close)
        self.addCleanup(site.shutdown)
        url = f"http://127.0.0.1:{site.server_port}"
        real = llamacpp.LlamaCpp.command

        def command(this, model, ctx):
            args, env = real(this, model, ctx)
            return [sys.executable, str(FAKE), *args[1:]], env
        for p in (patch.object(llamacpp, "HF", url), patch.object(hub, "HF", url), patch.object(hub.Hub, "info", lambda s, repo: self.info(repo)), patch.object(hub, "disk_free", lambda p: 200.0),
                  patch.object(llamacpp.LlamaCpp, "command", command), patch.object(llamacpp.LlamaCpp, "prepare", lambda s, stop=None: s.folder.mkdir(parents=True, exist_ok=True)),
                  patch.object(installation, "PAUSES", (0, 0, 0)), patch.dict(os.environ, {"no_proxy": "127.0.0.1", "NO_PROXY": "127.0.0.1"})):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(uncensored.EXTRA.clear)
        self.addCleanup(resources.EXTRA.clear)
        self.engine = AtlasBrain(self.path / "donnees")
        self.engine.refresh_hardware = lambda force=False: {"ram": 32, "ram_free": 20, "gpu": [], "gpu_other": [{"name": "RX", "vram": 16, "vendor": "amd"}]}
        self.hub = hub.Hub(self.path / "donnees", self.engine)
        self.originals = originals.Originals(self.path / "donnees", self.engine, self.hub)
        self.originals.configure(str(self.path / "ias"), False)
        self.llama = llamacpp.LlamaCpp(self.path / "donnees", self.engine)
        self.addCleanup(self.llama.stop)

    def info(self, repo):
        return {"id": REPO, "sha": "abcdef1234567890", "siblings": [{"rfilename": n, "size": len(d), "lfs": {"sha256": hashlib.sha256(d).hexdigest()}} for n, d in Site.files.items()]}

    def wait(self):
        end = time.monotonic() + 30
        while self.engine.download["active"] and time.monotonic() < end:
            time.sleep(0.02)
        return self.engine.download

    def install(self, name=NAME):
        self.hub.install(name, True)
        return self.wait()


class FileTests(unittest.TestCase):
    def test_entete(self):
        settings, rows = gguf_file.header(io.BytesIO(FILES["UD-Q4_K_M/G-UD-Q4_K_M-00001-of-00002.gguf"]))
        self.assertEqual((settings["general.architecture"], len(settings["vocabulaire"]), rows[0][0]), ("qwen4exp", 8, "blk.0.w"))
        for bad in (b"", b"GGUF", b"texte" * 10, FILES["UD-Q4_K_M/G-UD-Q4_K_M-00001-of-00002.gguf"][:200], b"GGUF" + b"\xff" * 60):
            with self.assertRaises(ValueError, msg=bad[:10]):
                gguf_file.header(io.BytesIO(bad))

    def test_table_laissee_sur_le_disque(self):
        self.assertTrue(gguf_file.only_tables(io.BytesIO(gguf(("per_layer_token_embd.weight",)))))
        self.assertFalse(gguf_file.only_tables(io.BytesIO(gguf(("per_layer_token_embd.weight", "blk.0.w")))))
        self.assertFalse(gguf_file.only_tables(io.BytesIO(b"abime")))

    def test_chemins_dangereux_refuses(self):
        for bad in ("../x.gguf", "/etc/x", "a//b", "C:\\x", "a/../../b", "a\\b", "x."):
            with self.assertRaises(ValueError, msg=bad):
                llamacpp.safe_path(bad)
        self.assertEqual(llamacpp.safe_path("a/b.gguf"), Path("a", "b.gguf"))

    def test_moteur_selon_le_pc(self):
        for system, machine, found in (("Windows", "AMD64", "win-vulkan"), ("Linux", "x86_64", "ubuntu"), ("Darwin", "arm64", "macos"), ("Windows", "ARM64", ""), ("Darwin", "x86_64", "")):
            with patch("platform.system", lambda: system), patch("platform.machine", lambda: machine):
                got = llamacpp.build()
            self.assertEqual(bool(got), bool(found))
            self.assertTrue(not got or got[0].startswith(found) and len(got[2]) == 64)


class CatalogTests(Base):
    def test_versions_choix_du_moteur_et_memoire(self):
        rows, eyes = hub.variants(self.info(REPO))
        self.hub._weigh(self.info(REPO), rows)
        rows = {r["quant"]: r for r in rows}
        self.assertTrue(eyes)
        self.assertEqual(rows["UD-Q4_K_M"]["name"], NAME)
        self.assertTrue(rows["UD-Q4_K_M"]["table"].endswith("00002-of-00002.gguf"))
        self.assertIn("manque une partie", rows["UD-Q8_0"]["blocked"])

    def test_travail_et_vision(self):
        job = self.hub.job(NAME)
        self.assertEqual([(f["file"].rsplit("/")[-1], f["eyes"], f["table"]) for f in job["files"]],
                         [("G-UD-Q4_K_M-00001-of-00002.gguf", False, False), ("G-UD-Q4_K_M-00002-of-00002.gguf", False, True), ("mmproj-F16.gguf", True, False)])
        with self.assertRaises(ValueError):
            self.hub.job("llama.cpp/" + REPO + ":Q3_K_M")

    def test_vision_la_plus_proche(self):
        info = {"siblings": [{"rfilename": f} for f in ("mmproj-F16.gguf", "a/mmproj-BF16.gguf", "b/mmproj-F16.gguf")]}
        self.assertEqual([hub.projector(info, f) for f in ("a/Q4/x.gguf", "c/x.gguf", "x.gguf")], ["a/mmproj-BF16.gguf", "mmproj-F16.gguf", "mmproj-F16.gguf"])

    def test_selection_qwen4(self):
        rows = [r for r in self.hub.rows() if r["llama"]]
        self.assertEqual({(r["blocked"], r["mem"] < r["gb"], r["state"]) for r in rows}, {(False, True, "attention")})
        self.assertTrue(any(uncensored.is_uncensored(r["id"]) for r in rows) and not all(uncensored.is_uncensored(r["id"]) for r in rows))


class InstallTests(Base):
    def test_installation_coupure_reprise_et_vraie_reponse(self):
        Site.cut = 1
        d = self.install()
        self.assertIn("Essai réussi (40,0 tokens par seconde)", d["text"])
        self.assertIn(("UD-Q4_K_M/G-UD-Q4_K_M-00001-of-00002.gguf", "bytes=100000-"), Site.asked)
        folder = self.path / "ias" / REPO
        self.assertEqual((folder / "UD-Q4_K_M/G-UD-Q4_K_M-00001-of-00002.gguf").read_bytes(), FILES["UD-Q4_K_M/G-UD-Q4_K_M-00001-of-00002.gguf"])
        self.assertFalse(list(folder.rglob("*.partiel")))
        self.assertEqual(self.engine.pending(), {})
        self.assertEqual(self.engine.capabilities(NAME), ["completion", "thinking", "tools", "vision"])
        item = self.llama.items()[0]
        self.assertGreater(item["disk"], item["size"] + 200_000)            # la table ne compte pas dans la mémoire
        self.assertTrue(self.hub.install(NAME, True)["installed"])

    def test_fichier_modifie_refuse(self):
        info = self.info(REPO)
        Site.files["mmproj-F16.gguf"] = b"yeux f15"
        with patch.object(hub.Hub, "info", lambda s, repo: info):
            d = self.install()
        self.assertIn("empreinte", d["text"])
        self.assertEqual(self.llama.items(), [])

    def test_morceau_commun_pas_retelecharge(self):
        self.install()
        Site.asked.clear()
        self.assertIn("Essai réussi", self.install("llama.cpp/" + REPO + ":UD-Q6_K")["text"])
        whole = [n for n, r in Site.asked if r != "bytes=0-65535"]
        self.assertEqual(whole, ["UD-Q6_K/G-UD-Q6_K-00001-of-00002.gguf"])
        self.llama.delete(NAME)
        self.assertEqual(len(self.llama.models()), 1)                       # l'autre garde ses fichiers, vision comprise

    def test_annulation_efface_les_morceaux(self):
        job = self.hub.job(NAME)
        self.engine.stop_download = threading.Event()
        self.engine.stop_download.set()
        folder = self.path / "ias" / REPO / "UD-Q4_K_M"
        folder.mkdir(parents=True)
        (folder / "G-UD-Q4_K_M-00001-of-00002.gguf.partiel").write_bytes(b"abc")
        with patch.object(threading.Event, "is_set", lambda s: True):
            self.engine.run_job(job)
        self.assertTrue(self.engine.download["cancelled"])
        self.assertEqual(list((self.path / "ias").iterdir()), [])

    def test_mise_a_jour_puis_retour_si_muette(self):
        self.install()
        self.assertIsNone(self.hub._newer(self.llama.items()[0]))
        first = "UD-Q4_K_M/G-UD-Q4_K_M-00001-of-00002.gguf"
        for fill, wanted in ((b"c" * 300_000, "est à jour"), (b"d" * 300_000, "a remis l'ancienne")):
            before = self.llama.paths(NAME)
            Site.files[first] = gguf(fill=fill, **CHAT)
            row = self.hub._newer(self.llama.items()[0])
            self.assertEqual(row["kind"], "version")
            with patch.object(hub.Hub, "updates", lambda s: {"rows": [row]}):
                good = wanted == "est à jour"
                with patch.object(self.engine, "probe", (lambda n: {"ok": True}) if good else (lambda n: {"ok": False, "detail": "Vide."})):
                    self.hub.update(NAME, True)
                    self.assertIn(wanted, self.wait()["text"])
            self.assertEqual(self.llama.paths(NAME) == before, not good)
            self.assertTrue(all(Path(p).is_file() for p in self.llama.paths(NAME)))
            self.assertEqual(self.llama.config()["old"], {})
            self.assertEqual(len(list((self.path / "ias").rglob("*00001-of-00002.gguf"))), 1)

    def test_suppression(self):
        self.install()
        self.llama.delete(NAME)
        self.assertEqual(list((self.path / "ias").iterdir()), [])
        self.assertFalse(self.llama.alive())


class AnswerTests(Base):
    def setUp(self):
        super().setUp()
        self.file = self.path / "autre disque" / "mon ia.gguf"
        self.file.parent.mkdir()
        self.file.write_bytes(gguf(**CHAT))
        self.name = self.llama.add(f'"{self.file}"')

    def test_ajout_sans_copie(self):
        self.assertEqual(self.name, "llama.cpp/sur-ce-pc/mon-ia")
        self.assertEqual(self.llama.paths(self.name), [str(self.file)])
        self.assertEqual(self.llama.add(str(self.file)), self.name)
        self.llama.delete(self.name)
        self.assertTrue(self.file.is_file())
        for bad in ("", "relatif.gguf", str(self.path / "absent.gguf"), str(self.path)):
            with self.assertRaises(ValueError, msg=bad):
                self.llama.add(bad)

    def test_disque_debranche(self):
        self.file.rename(self.file.with_suffix(".ailleurs"))
        self.assertEqual((self.llama.items(), self.llama.missing()), ([], [self.name]))
        self.file.with_suffix(".ailleurs").rename(self.file)
        with self.assertRaises(ValueError):
            self.llama.forget(self.name)
        self.file.unlink()
        self.llama.forget(self.name)
        self.assertEqual(self.llama.missing(), [])

    def test_morceau_manquant(self):
        part = self.path / "x-00001-of-00002.gguf"
        part.write_bytes(gguf(**CHAT))
        with self.assertRaisesRegex(ValueError, "00002-of-00002"):
            self.llama.add(str(part))

    def test_chat_reflexion_outils_et_json(self):
        ask = [{"role": "user", "content": "salut"}]
        self.assertEqual(self.engine.chat(self.name, ask), "Bonjour")
        self.assertEqual((self.engine.last_metrics["tokens"], self.engine.last_metrics["tokens_per_sec"]), (20, 40.0))
        self.engine.chat(self.name, ask, think=True)
        self.assertEqual(self.engine.last_thinking, "Je réfléchis.")
        self.engine.chat(self.name, ask, tools=[{"type": "function"}])
        self.assertEqual(self.engine.last_tool_calls, [{"function": {"name": "meteo", "arguments": {"ville": "Lyon"}}}])
        body = json.loads(self.engine.chat(self.name, [{"role": "user", "content": "montre", }], json_mode=True))
        self.assertEqual((body["response_format"], body["chat_template_kwargs"]), ({"type": "json_object"}, {"enable_thinking": False}))

    def test_traduction_des_messages(self):
        out = llamacpp.messages_for([{"role": "user", "content": "vois", "images": ["/9j/4AAQSkZJRg=="]},
                                     {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "a", "arguments": {"x": 1}}}, {"function": {"name": "b", "arguments": {}}}]},
                                     {"role": "tool", "content": "1"}, {"role": "tool", "content": "2"}])
        self.assertTrue(out[0]["content"][1]["image_url"]["url"].startswith("data:image/jpeg;base64,"))
        self.assertEqual([c["id"] for c in out[1]["tool_calls"]], [out[2]["tool_call_id"], out[3]["tool_call_id"]])

    def test_une_seule_ia_en_memoire(self):
        self.engine.chat(self.name, [{"role": "user", "content": "salut"}])
        proc = self.llama.proc
        self.engine.chat(self.name, [{"role": "user", "content": "encore"}])
        self.assertIs(self.llama.proc, proc)                                # pas de rechargement inutile
        self.engine.make_room("qwen3:8b")
        self.assertIsNotNone(proc.poll())
        self.engine.chat(self.name, [{"role": "user", "content": "salut"}])
        proc = self.llama.proc
        self.engine.unload()
        self.assertIsNotNone(proc.poll())

    def test_ia_inconnue_du_moteur(self):
        bad = self.path / "casse.gguf"
        bad.write_bytes(gguf(**CHAT))
        test = self.engine.probe(self.llama.add(str(bad)))
        self.assertFalse(test["ok"])
        self.assertIn("ne connaît pas encore ce type d'IA", test["detail"])
        mute = self.path / "muet.gguf"
        mute.write_bytes(gguf(**CHAT))
        self.assertEqual(self.engine.probe(self.llama.add(str(mute)))["detail"], "Sa réponse est vide.")


class PrepareTests(unittest.TestCase):
    def test_programme_verifie(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = io.BytesIO()
            exe = "llama-server.exe" if llamacpp.WINDOWS else "llama-server"
            with zipfile.ZipFile(raw, "w") as z:
                z.writestr("llama/" + exe, "programme")
                z.writestr("../../dehors.txt", "non")
            data = raw.getvalue()
            engine = llamacpp.LlamaCpp(Path(tmp) / "d")
            for sha, good in (("0" * 64, False), (hashlib.sha256(data).hexdigest(), True)):
                with patch.object(llamacpp, "build", lambda: ("x.zip", len(data), sha)), patch("urllib.request.urlopen", lambda *a, **k: io.BytesIO(data)):
                    if good:
                        engine.prepare()
                    else:
                        self.assertRaisesRegex(ValueError, "modifié", engine.prepare)
                self.assertEqual(bool(engine.binary()), good)
            self.assertFalse((Path(tmp) / "dehors.txt").exists())
            self.assertEqual([p.name for p in (Path(tmp) / "d" / "moteur-llama").iterdir()], [llamacpp.LLAMA])


class RouteTests(ServerBase):
    def test_ajouter_lister_supprimer(self):
        file = self.root / "ia.gguf"
        file.write_bytes(gguf(**CHAT))
        r = self.post("/api/llama/add", {"path": str(file)})
        rows = self.state.installed.status()
        self.assertEqual([(m["name"], m["second"], m["mine"]) for m in rows["models"]], [(r["name"], True, False)])
        self.assertEqual(self.post("/api/models/delete", {"name": r["name"], "confirm": True})["freed_gb"], 0)
        self.assertTrue(file.is_file())
        self.post("/api/llama/add", {"path": "nul"}, 400)


if __name__ == "__main__":
    unittest.main()
