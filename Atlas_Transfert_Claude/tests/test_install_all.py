"""v0.20.0 : bouton « Tout installer » — un seul accord, toutes les étapes à la suite.

Le scénario « PC Windows vierge » simule un PC où rien n'est installé : ni modules, ni PyTorch, ni Ollama,
ni modèle, ni Docker, sans veille ni intelligence évolutive. Les installations réelles sont remplacées par des faux."""
import io
import tempfile
import threading
from pathlib import Path
import time
import unittest
from unittest.mock import patch

from atlas import setup_auto


class FakeEngine:
    def __init__(self, pc):
        self.pc, self.hw, self.status_message = pc, {"ram": 32, "ram_free": 20, "gpu": []}, ""
        self.download = {"active": False, "text": "", "progress": 0}

    def refresh_hardware(self, force=False):
        return self.hw

    def ready(self):
        return self.pc["engine"]

    def start(self):
        self.pc["calls"].append("start")
        self.pc["engine"] = bool(self.pc["ollama"])

    def installed_ollama(self):
        return [{"name": n} for n in self.pc["models"]]

    def resume_download(self):
        return ""

    def vision_models(self):
        return []

    def pull(self, name):
        self.pc["calls"].append("vision"); self.pc["models"].append(name)
        self.download = {"active": False, "text": name + " disponible.", "progress": 100}


class FakeCatalog:
    def __init__(self, pc, engine):
        self.pc, self.engine = pc, engine

    def install(self, data):
        assert data["confirm"] is True and data["purpose"] == "general"
        self.pc["calls"].append("model")
        self.engine.download = {"active": True, "text": "pull", "progress": 0}

        def finish():
            for p in (30, 70, 100):
                time.sleep(0.05); self.engine.download = {"active": True, "text": "pull", "progress": p}
            self.pc["models"].append("qwen3:14b")
            self.engine.download = {"active": False, "text": "qwen3:14b disponible.", "progress": 100}
        threading.Thread(target=finish, daemon=True).start()
        return {"model": "qwen3:14b", "started": True}


class FakeLearner:
    def __init__(self, pc):
        self.pc, self.cfg = pc, {"topics": [], "enabled": False, "stored_sources": 0, "last_result": {}}

    def status(self):
        return dict(self.cfg)

    def configure(self, cfg):
        self.cfg.update(cfg)

    def trigger(self):
        self.pc["calls"].append("learning")


class FakeEvo:
    def __init__(self, pc):
        self.pc, self.mode = pc, "classique"

    def activate(self):
        self.pc["calls"].append("evolutive"); self.mode = "évolution"


class WindowsOs:
    """Le module os vu par setup_auto, comme sous Windows (le reste de Python garde le vrai)."""
    name = "nt"

    def __getattr__(self, attr):
        import os
        return getattr(os, attr)


def blank_pc():
    return {"libs": False, "torch": False, "ollama": False, "engine": False, "models": [], "docker": False, "calls": [], "extras": [],
            "wsl": False, "virt": {"hypervisor": False, "firmware": True}}


class ToutInstaller(unittest.TestCase):
    def setUp(self):
        self.pc = pc = blank_pc()
        self.engine = FakeEngine(pc)
        self.s = setup_auto.Setup(tempfile.mkdtemp(), self.engine, FakeLearner(pc), FakeEvo(pc), autostart=False)
        self.s.catalog = FakeCatalog(pc, self.engine)
        self.s.POLL = 0.01
        self.s.ENGINE_PAUSE = 0

        def install_libs(log):
            pc["calls"].append("libs"); pc["libs"] = True; return True

        def install_ollama(log, folder=None):
            pc["calls"].append("ollama"); pc["ollama"] = True; return True

        def install_docker(folder, log):
            if pc.get("docker_installed"):
                return True, False                                   # déjà là : rien à refaire
            pc["calls"].append("docker"); pc["docker_installed"] = True; return True, True    # Docker demande un redémarrage

        def install_wsl(log):
            pc["calls"].append("wsl"); pc["wsl"] = True; return True, True

        def start_docker(ready, log, **kw):
            pc["calls"].append("start_docker"); pc["docker"] = pc.get("docker_installed", False); return pc["docker"]

        def install_neural(profile, log):
            pc["calls"].append("neural"); pc["torch"] = True; return True

        def run(cmd, log, timeout=3600):
            tools = any("playwright" in str(c) for c in cmd)
            if tools:
                pc["extras"].append("tools")
            pc["calls"].append("tools" if tools else "voice" if any("faster-whisper" in str(c) for c in cmd) else "pip"); return True

        def web(key, folder, log):
            pc["calls"].append(key); pc["extras"].append(key); return True, False
        self.patches = [
            patch.object(setup_auto, "missing_libs", lambda *a: [] if pc["libs"] else ["docx"]),
            patch.object(setup_auto, "torch_status", lambda *a: {"version": "2", "cuda": False} if pc["torch"] else None),
            patch.object(setup_auto, "install_libs", install_libs),
            patch.object(setup_auto, "install_ollama", install_ollama),
            patch.object(setup_auto, "install_neural", install_neural),
            patch.object(setup_auto, "_run", run),
            patch("atlas.voice.available", lambda: False), patch("atlas.voice.possible", lambda: True), patch("atlas.voice.fetch_model", lambda *a: True),
            patch("atlas.plus.missing_tools", lambda: [] if "tools" in pc["extras"] else ["Navigateur d'Atlas"]),
            patch("atlas.archives._tool", lambda kind: "7z.exe" if "archives" in pc["extras"] else None),
            patch("atlas.archives.install_7zip", lambda data, log: pc["calls"].append("archives") or pc["extras"].append("archives") or True),
            patch("atlas.pcb.kicad.find", lambda: {"version": "10.0"} if "kicad" in pc["extras"] else None),
            patch("atlas.pcb.kicad.Router.ready", property(lambda r: "kicad" in pc["extras"])),
            patch("atlas.pcb.kicad.room", lambda: pc.get("free", 200)),
            patch("atlas.pcb.kicad.install", lambda data, log: pc["calls"].append("kicad") or pc["extras"].append("kicad")),
            patch("atlas.telephone.tailscale", lambda: "tailscale.exe" if "tailscale" in pc["extras"] else ""),
            patch("atlas.windows_setup.install_from_web", web),
            patch.object(setup_auto.Setup, "_rebooted", staticmethod(lambda since: pc.get("rebooted", True))),
            patch("atlas.windows_setup.install_docker", install_docker),
            patch("atlas.windows_setup.install_wsl", install_wsl),
            patch("atlas.windows_setup.start_docker", start_docker),
            patch("atlas.windows_setup.wsl_ready", lambda: pc["wsl"]),
            patch("atlas.windows_setup.docker_desktop", lambda: "Docker Desktop.exe" if pc.get("docker_installed") else None),
            patch("atlas.windows_setup.virtualization", lambda: pc["virt"]),
            patch("atlas.windows_setup.relaunch_after_reboot", lambda app, enable=True: pc["calls"].append("runonce") or True),
            patch.object(setup_auto.shutil, "which", lambda n: "winget" if n == "winget" else None),
            patch.object(setup_auto, "os", WindowsOs()),
            patch("atlas.ollama.executable", lambda: "ollama.exe" if pc["ollama"] else None),
            patch.object(setup_auto.Setup, "_models", lambda self_: (list(pc["models"]), pc["engine"])),
            patch.object(setup_auto.Setup, "_suggested_model", lambda self_: ("qwen3:14b", 9.3)),
            patch("atlas.model_catalog.disk_free", lambda p: pc.get("free", 200)),
            patch("atlas.sandbox.prepare_status", lambda *a: {"available": pc["docker"], "images": {},
                                                               "message": "Docker absent."}),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()

    def wait(self):
        self.s.worker.join(10)
        self.assertFalse(self.s.worker.is_alive())
        return self.s.status()["job"]

    def test_plan_pc_vierge(self):
        plan = self.s.plan()
        rows = {r["id"]: r for r in plan["steps"]}
        self.assertEqual(plan["todo"], ["libs", "ollama", "model", "vision", "neural", "learning", "evolutive", "voice", "tools", "archives",
                                        "kicad", "tailscale", "wsl", "docker", "images"])
        self.assertTrue(rows["docker"]["admin"] and rows["wsl"]["admin"] and rows["kicad"]["admin"] and rows["tailscale"]["admin"])
        self.assertEqual(rows["docker"]["fiche"], "docker-desktop")
        self.assertTrue(rows["ocr"]["optional"] and not rows["ocr"]["default"])
        self.assertIn("qwen3:14b", rows["model"]["label"])
        self.assertEqual(rows["model"]["size"], "environ 9,3 Go")

    def test_un_seul_accord_enchaine_tout(self):
        self.s.install_all()
        job = self.wait()
        # Ordre : l'IA d'abord (moteur puis modèle, téléchargement attendu), puis l'entraînement, WSL et Docker.
        self.assertEqual([c for c in self.pc["calls"] if c != "start"],
                         ["libs", "ollama", "model", "vision", "neural", "learning", "evolutive", "voice", "tools", "archives",
                          "kicad", "tailscale", "wsl", "docker", "runonce"])
        self.assertEqual(self.pc["models"], ["qwen3:14b", "qwen3-vl:4b-instruct"])
        self.assertEqual(job["steps"]["images"], "plus tard")   # Windows doit d'abord redémarrer
        self.assertTrue(job["ok"] and job["reboot"])
        log = "\n".join(job["log"])
        self.assertIn("Étape 3/15", log)
        self.assertIn("Téléchargement de l'IA : 70 %", log)
        self.assertIn("Redémarrer maintenant", log)
        self.assertEqual(setup_auto.read_json(self.s.data / setup_auto.PENDING, {})["ids"], ["docker", "images"])

        # Après le redémarrage : Atlas se rouvre, reprend seul, démarre Docker et télécharge les images.
        self.pc["calls"].clear()
        pulled = []
        with patch("atlas.sandbox.pull_image", lambda lang: pulled.append(lang) or {"ok": True}):
            self.assertTrue(self.s.resume())
            job = self.wait()
        self.assertTrue(job["resumed"] and job["ok"] and not job["reboot"])
        self.assertEqual(pulled, ["python", "javascript"])
        self.assertIn("start_docker", self.pc["calls"])
        self.assertFalse((self.s.data / setup_auto.PENDING).exists())
        self.assertFalse(self.s.resume())                       # rien à reprendre ensuite

    def test_rouvert_avant_le_redemarrage(self):
        """Docker attend Windows ; le reste de l'installation avance, et rien n'est oublié."""
        self.pc.update(rebooted=False, docker_installed=True, wsl=True)
        setup_auto.write_json(self.s.data / setup_auto.PENDING, {"ids": ["archives", "docker", "images"], "count": 0, "time": 1, "reboot": True})
        self.assertTrue(self.s.resume())
        self.assertEqual(self.wait()["steps"], {"archives": "faite"})
        self.assertEqual(setup_auto.read_json(self.s.data / setup_auto.PENDING, {})["ids"], ["docker", "images"])
        self.assertFalse(self.s.resume())
        self.pc["rebooted"] = True
        with patch("atlas.sandbox.pull_image", lambda lang: {"ok": True}):
            self.assertTrue(self.s.resume())
            self.assertEqual(self.wait()["steps"], {"docker": "faite", "images": "faite"})

    def test_kicad_sans_place(self):
        self.pc["free"] = 5
        self.s.install_all(["kicad"])
        job = self.wait()
        self.assertEqual(job["steps"], {"kicad": "ignorée"})
        self.assertIn("Go libres", "\n".join(job["log"]))

    def installer(self, **choices):
        with patch.object(setup_auto, "detect", lambda *a: {"notes": [], "torch": "cpu"}), patch.object(setup_auto, "seed_learning", lambda d: True):
            return setup_auto.installer(data_dir=self.s.data, log=lambda *_: None, **choices)

    def test_tout_des_l_installeur(self):
        report = self.installer(extras=list(setup_auto.EXTRAS))
        self.assertEqual(self.pc["calls"], ["libs", "voice", "tools", "archives", "kicad", "tailscale", "wsl", "docker", "runonce"])
        self.assertTrue(all(report["steps"][k] for k in ("voice", "tools", "archives", "kicad", "tailscale", "wsl", "docker")))
        pending = setup_auto.read_json(self.s.data / setup_auto.PENDING, {})
        self.assertEqual((pending["ids"], pending["reboot"]), (["docker", "images"], True))
        self.assertTrue((self.s.data / setup_auto.REBOOT).is_file())         # atlas.iss propose alors de redémarrer
        self.assertEqual(setup_auto.read_json(self.s.data / setup_auto.INSTALLED, {})["tailscale"]["methode"], "téléchargement direct")

    def test_la_reprise_n_oublie_pas_la_vision(self):
        with patch.object(setup_auto, "install_model", lambda **k: True):
            setup_auto.install_model.refused = False
            self.installer(model=True, ask=False, extras=["docker"])
        self.assertEqual(setup_auto.read_json(self.s.data / setup_auto.PENDING, {})["ids"], ["vision", "docker", "images"])

    def test_installeur_sans_virtualisation(self):
        self.pc["virt"] = {"hypervisor": False, "firmware": False}
        report = self.installer(extras=["docker", "outils"])
        self.assertNotIn("wsl", self.pc["calls"])
        self.assertFalse(report["steps"]["docker"])
        self.assertFalse((self.s.data / setup_auto.PENDING).exists())

    def test_modules_d_entrainement_absents(self):
        state = {"version": "2", "cuda": False, "missing": ["peft"]}
        with patch.object(setup_auto, "torch_status", lambda *a: state):
            check = {c["id"]: c for c in self.s.diagnose()}["neural"]
            self.assertEqual((check["status"], check["repair"]), ("attention", "neural"))
            self.assertIn("peft", check["detail"])
            self.assertFalse(setup_auto.neural_ready(state))

    def test_reprise_limitee(self):
        setup_auto.write_json(self.s.data / setup_auto.PENDING, {"ids": ["images"], "count": setup_auto.MAX_RESUMES})
        self.assertFalse(self.s.resume())
        self.assertFalse((self.s.data / setup_auto.PENDING).exists())

    def test_virtualisation_coupee(self):
        self.pc["virt"] = {"hypervisor": False, "firmware": False}
        plan = self.s.plan()
        rows = {r["id"]: r for r in plan["steps"]}
        self.assertNotIn("docker", plan["todo"]); self.assertNotIn("wsl", plan["todo"])
        self.assertTrue(rows["docker"]["blocked"] and "BIOS" in rows["docker"]["note"])
        checks = {c["id"]: c for c in self.s.last}
        self.assertEqual(checks["virtualisation"]["fiche"], "virtualisation")

    def test_echec_d_ollama_n_arrete_pas_le_reste(self):
        with patch.object(setup_auto, "install_ollama", lambda log, folder=None: False):
            self.s.install_all(["libs", "ollama", "model", "neural"])
            job = self.wait()
        self.assertEqual(job["steps"], {"libs": "faite", "ollama": "échec", "model": "ignorée", "neural": "faite"})
        self.assertFalse(job["ok"])
        self.assertIn("En échec : Ollama", job["log"][-1])

    def test_options_seulement_si_cochees(self):
        self.pc.update(libs=True, torch=True, ollama=True, engine=True, models=["qwen3:14b", "qwen3-vl:4b-instruct"], docker=True)
        self.s.learner.cfg.update(topics=["python"], enabled=True)
        self.s.evolutive.mode = "évolution"
        with patch("atlas.sandbox.prepare_status", lambda *a: {"available": True, "images": {"python": True}}):
            self.assertEqual(self.s.plan()["todo"], ["voice", "tools", "archives", "kicad", "tailscale"])
            self.pc["extras"] += ["tools", "archives", "kicad", "tailscale"]
            with patch("atlas.voice.possible", lambda: False):           # Python trop récent : expliqué, pas proposé
                rows = {r["id"]: r for r in self.s.plan()["steps"]}
                self.assertIn("Atlas-IA-Setup", rows["voice"]["impossible"])
                with self.assertRaises(ValueError):
                    self.s.install_all()
            self.s.install_all(["voice", "docker"])     # docker déjà prêt : ignoré
            job = self.wait()
        self.assertEqual(job["steps"], {"voice": "faite"})

    def test_simulation_ne_modifie_rien(self):
        self.s.install_all(simulation=True)
        job = self.wait()
        self.assertEqual([c for c in self.pc["calls"]], [])
        self.assertTrue(job["ok"] and job["simulation"])

    def test_pas_deux_installations_a_la_fois(self):
        gate = threading.Event()
        with patch.object(setup_auto, "install_libs", lambda log: gate.wait(5) or True):
            self.s.install_all(["libs"])
            with self.assertRaises(ValueError):
                self.s.install_all(["neural"])
            with self.assertRaises(ValueError):
                self.s.repair(["neural"])
            gate.set()
            self.wait()




class PremierDemarrage(ToutInstaller.__mro__[0]):
    """PC neuf sans Ollama : Atlas s'ouvre quand même, installe seul si l'installeur avait l'accord, sinon propose un clic."""

    def test_accord_donne_a_l_installation(self):
        self.s.choices = {"model": True, "model_refused": False}
        self.assertTrue(self.s.first_run(self.s.diagnose()))
        job = self.wait()
        self.assertEqual([c for c in self.pc["calls"] if c != "start"], ["libs", "ollama", "model"])
        self.assertTrue(job["ok"] and self.pc["engine"] and self.pc["models"])
        self.assertEqual(setup_auto.read_json(self.s.data / "setup.json", {})["first_run_tries"], 1)
        # Registre pour une désinstallation complète : seulement ce qu'Atlas a ajouté lui-même.
        self.assertEqual(setup_auto.read_json(self.s.data / setup_auto.INSTALLED, {}).get("modeles"), ["qwen3:14b"])
        self.assertFalse(self.s.first_run(self.s.diagnose()))      # IA présente : plus rien à faire

    def test_sans_accord_rien_ne_part(self):
        for choices in ({}, {"model": False}, {"model": True, "model_refused": True}, {"model": True, "first_run_tries": 2}):
            with self.subTest(choices):
                self.s.choices = dict(choices)
                self.assertFalse(self.s.first_run(self.s.diagnose()))
        self.assertEqual(self.pc["calls"], [])
        st = self.s.status()
        self.assertTrue(st["no_ai"])                                 # le bandeau propose « Tout installer »
        self.assertIn("Ollama", st["no_ai_reason"])

    def test_vision_avec_l_accord_de_l_installeur(self):
        self.s.choices = {"model": True, "vision": True}
        self.assertTrue(self.s.first_run(self.s.diagnose()))
        self.assertTrue(self.wait()["ok"])
        self.assertEqual([c for c in self.pc["calls"] if c != "start"], ["libs", "ollama", "model", "vision"])
        # Supprimée ensuite par la personne : Atlas ne la retélécharge pas.
        self.pc["models"].remove("qwen3-vl:4b-instruct")
        self.assertFalse(self.s.first_run(self.s.diagnose()))

    def test_vision_quand_l_installeur_a_deja_mis_l_ia(self):
        self.pc.update(libs=True, ollama=True, engine=True, models=["atlas-dense:14b"])
        self.s.choices = {"model": True}                             # Atlas déjà installé, accord d'avant la 0.25.0
        self.assertFalse(self.s.first_run(self.s.diagnose()))
        self.s.choices = {"model": True, "vision": True}
        self.assertTrue(self.s.first_run(self.s.diagnose()))
        self.assertTrue(self.wait()["ok"])
        self.assertEqual(self.pc["calls"], ["vision"])

    def test_vision_ignoree_sans_place_ni_memoire(self):
        self.pc["free"] = 14                                         # assez pour l'IA principale seule
        row = {r["id"]: r for r in self.s.plan()["steps"]}["vision"]
        self.assertTrue(row["needed"] and not row["default"])
        self.assertIn("place", row["note"])
        self.pc["free"] = 4
        self.s.choices = {"model": True, "vision": True}
        self.assertTrue(self.s.first_run(self.s.diagnose()))
        job = self.wait()
        self.assertEqual(job["steps"]["vision"], "ignorée")
        self.assertTrue(job["ok"])
        self.assertNotIn("vision", self.pc["calls"])
        self.pc["free"] = 200; self.engine.hw = {"ram": 6, "gpu": []}
        self.assertIn("mémoire", setup_auto.suggested_vision(self.engine.hw)[1])

    def test_accord_vision_dans_l_installeur(self):
        said = []
        with tempfile.TemporaryDirectory() as d, \
             patch.object(setup_auto, "detect", lambda *a: {"notes": [], "torch": "cpu"}), \
             patch("atlas.resources.hardware", lambda *a, **k: {"ram": 32, "gpu": []}), \
             patch.object(setup_auto, "confirm", lambda text: said.append(text) or False):
            self.pc["ollama"] = True
            run = lambda **k: setup_auto.installer(model=True, data_dir=d, log=lambda *_: None, **k)["vision"]
            self.assertFalse(run(ask=True))                          # refus : ni l'une ni l'autre
            self.assertIn("qwen3-vl:4b-instruct", said[0])
            with patch.object(setup_auto, "install_model", lambda **k: True):
                setup_auto.install_model.refused = False
                self.assertTrue(run(ask=True))
                self.assertFalse(run(ask=False))                     # réinstallation silencieuse : aucun accord nouveau
                Path(d, "setup.json").unlink()
                self.assertTrue(run(ask=False))                      # première installation silencieuse

    def test_ollama_installe_mais_arrete(self):
        self.pc.update(libs=True, ollama=True, engine=False, models=["qwen3:14b"])
        checks = {c["id"]: c for c in self.s.diagnose()}
        self.assertEqual(checks["ollama"]["repair"], "ollama")
        self.assertTrue(self.s.status()["no_ai"])
        self.s.install_all(["ollama"])
        job = self.wait()
        self.assertTrue(job["ok"] and self.pc["engine"])
        self.assertFalse(self.s.status()["no_ai"])

    def test_echec_d_installation_ne_bloque_pas(self):
        self.s.choices = {"model": True}
        with patch.object(setup_auto, "install_ollama", lambda log, folder=None: False):
            self.assertTrue(self.s.first_run(self.s.diagnose()))
            job = self.wait()
        self.assertFalse(job["ok"])
        self.assertEqual(job["steps"]["model"], "ignorée")
        self.assertTrue(self.s.status()["no_ai"])                    # Atlas reste ouvert et repropose

    def test_refus_dans_l_installeur_est_retenu(self):
        with tempfile.TemporaryDirectory() as d, \
             patch.object(setup_auto, "detect", lambda *a: {"notes": [], "torch": "cpu"}), \
             patch.object(setup_auto, "seed_learning", lambda d: True), \
             patch.object(setup_auto, "confirm", lambda text: False), \
             patch("atlas.ollama.executable", lambda: "ollama.exe"):
            report = setup_auto.installer(model=True, ask=True, data_dir=d, log=lambda *_: None)
        self.assertTrue(report["model_refused"])


class Journal(ToutInstaller):
    def test_moteur_arrete_juste_apres_son_installation(self):
        """Vu sur un vrai Windows neuf : Ollama démarre puis s'arrête aussitôt. Atlas le relance et dit pourquoi."""
        self.pc["ollama"] = True
        self.engine.path = Path(tempfile.mkdtemp())
        (self.engine.path / "ollama.log").write_text("début\nError: arrêt demandé\n", encoding="utf-8")
        starts = []

        def start():
            starts.append(1); self.pc["engine"] = len(starts) >= 3
        with patch.object(self.engine, "start", start):
            self.assertTrue(self.s._do("ollama"))
        self.assertEqual(len(starts), 3)
        text = "\n".join(self.s.job["log"])
        self.assertIn("Journal d'Ollama : Error: arrêt demandé", text)
        self.assertIn("Moteur prêt.", text)

    def test_moteur_qui_ne_demarre_jamais(self):
        self.pc["ollama"] = True
        with patch.object(self.engine, "start", lambda: self.pc["calls"].append("start")):
            self.assertFalse(self.s._do("ollama"))
        self.assertEqual(self.pc["calls"].count("start"), self.s.ENGINE_TRIES)

    def test_roue_de_winget_ignoree(self):
        self.s.job["log"] = []
        for line in ("   -", "   \\", "   |", "   /", "Successfully installed"):
            self.s._log(line)
        self.assertEqual(self.s.job["log"], ["Successfully installed"])

    def test_reverifie_avant_d_annoncer_la_fin(self):
        """Vu sur un vrai Windows : installation finie, mais « pas d'IA » encore affiché."""
        rows = {"libs": {"label": "Modules", "size": "petit"}}
        for run in (lambda: self.s._repair(["libs"]), lambda: self.s._install_all(["libs"], rows, False)):
            seen = []
            self.s.job.update(active=True, ok=None)
            with patch.object(self.s, "_do", return_value=True), patch.object(self.s, "_mark"), \
                    patch.object(self.s, "diagnose", side_effect=lambda: seen.append(self.s.job["active"])):
                run()
            self.assertEqual(seen, [True])
            self.assertFalse(self.s.job["active"])
            self.assertTrue(self.s.job["ok"])


class Registre(unittest.TestCase):
    def test_ce_qu_atlas_a_ajoute(self):
        with tempfile.TemporaryDirectory() as d:
            setup_auto.record_installed(d, "ollama", "winget")
            setup_auto.record_installed(d, "ollama", "téléchargement direct")       # la première installation fait foi
            setup_auto.record_installed(d, "modeles", item="qwen3:14b")
            setup_auto.record_installed(d, "modeles", item="qwen3:14b")
            setup_auto.record_installed(d, "images", item="python:3.12-slim")
            (Path(d) / "python_installe_par_atlas.txt").write_text("python.org\r\n", encoding="utf-8")
            setup_auto.adopt_python_marker(d)
            data = setup_auto.read_json(Path(d) / setup_auto.INSTALLED, {})
            self.assertEqual(data["ollama"]["methode"], "winget")
            self.assertEqual(data["modeles"], ["qwen3:14b"])
            self.assertEqual(data["images"], ["python:3.12-slim"])
            self.assertEqual(data["python"]["methode"], "python.org")
            self.assertFalse((Path(d) / "python_installe_par_atlas.txt").exists())

    def test_ollama_deja_present_pas_note(self):
        with tempfile.TemporaryDirectory() as d, patch("atlas.ollama.executable", lambda: "ollama.exe"):
            self.assertTrue(setup_auto.install_ollama(lambda *_: None, Path(d) / "telechargements"))
            self.assertFalse((Path(d) / setup_auto.INSTALLED).exists())


class Telechargements(unittest.TestCase):
    """Téléchargement direct sans winget : progression, signature exigée, installateur supprimé ensuite."""

    class Resp(io.BytesIO):
        headers = {"Content-Length": str(3 << 20)}

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def test_telechargement_et_signature(self):
        from atlas import windows_setup as win
        logs = []
        with tempfile.TemporaryDirectory() as d:
            opener = lambda req, timeout: self.Resp(b"x" * (3 << 20))
            path = win.download("ollama", d, logs.append, opener=opener)
            self.assertEqual(path.read_bytes(), b"x" * (3 << 20))
            self.assertIn("OllamaSetup.exe : 100 %", logs[-1])
            with patch.object(win, "download", lambda *a, **k: path), patch.object(win, "signed_by", lambda p, s: False), \
                 patch.object(win, "run_installer") as run:
                self.assertEqual(win.install_from_web("ollama", d, logs.append), (False, False))
            run.assert_not_called()                       # jamais lancé sans signature valide
            self.assertFalse(path.exists())

    def test_redemarrage_signale(self):
        from atlas import windows_setup as win
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.exe"; p.write_bytes(b"x")
            with patch.object(win, "download", lambda *a, **k: p), patch.object(win, "signed_by", lambda p_, s: True), \
                 patch.object(win, "run_installer", lambda *a, **k: 3010):
                self.assertEqual(win.install_from_web("docker", d, print), (True, True))

    def test_contrat_docker_laisse_a_la_personne(self):
        from atlas import windows_setup as win
        self.assertNotIn("--accept-license", win.INSTALLERS["docker"]["args"])
        self.assertTrue(all(i["url"].startswith("https://") for i in win.INSTALLERS.values()))

    def test_virtualisation_bloquee_seulement_si_certain(self):
        from atlas import windows_setup as win
        self.assertTrue(win.virtualization_blocked({"hypervisor": False, "firmware": False}))
        self.assertFalse(win.virtualization_blocked({"hypervisor": True, "firmware": False}))
        self.assertFalse(win.virtualization_blocked({"hypervisor": None, "firmware": None}))

    def test_fiches_des_etapes_existent(self):
        from atlas.manual import Manual
        sheets = Manual().sheets
        self.assertEqual([f for f in setup_auto.FICHES.values() if f not in sheets], [])
        self.assertEqual(set(setup_auto.FICHES), set(setup_auto.INSTALL_ORDER))

if __name__ == "__main__":
    unittest.main()
