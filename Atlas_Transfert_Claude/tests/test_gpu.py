"""Tests v0.9.9 : choix de la carte graphique, réglages AMD (Vulkan / ROCm) et PyTorch ROCm."""
import json
import tempfile
import unittest
from pathlib import Path

from atlas import gpu, setup_auto
from atlas.brain_config import training_profile

# Extrait réel du format slog d'Ollama (lignes « inference compute »), carte AMD vue par Vulkan.
LOG = '''time=2026-12-20T10:00:00 level=INFO source=routes.go:1 msg="server config" env=map[]
time=2026-12-20T10:00:01 level=INFO source=types.go:32 msg="inference compute" id=0 filter_id=0 library=CUDA compute=8.6 name=CUDA0 description="NVIDIA GeForce RTX 3060" type=discrete total="12.0 GiB" available="11.1 GiB"
time=2026-12-21T09:00:00 level=INFO source=routes.go:1 msg="server config" env=map[]
time=2026-12-21T09:00:00 level=INFO source=routes.go:2 msg="Listening on 127.0.0.1:11435 (version 0.14.0)"
time=2026-12-21T09:00:02 level=INFO source=types.go:32 msg="inference compute" id=00000000-0300-0000-0000-000000000000 filter_id=1 library=Vulkan compute=0.0 name=Vulkan1 description="AMD Radeon RX 6800 XT" libdirs=ollama,vulkan driver=0.0 pci_id=0000:03:00.0 type=discrete total="16.0 GiB" available="15.2 GiB"
'''

RX6800 = {"name": "AMD Radeon RX 6800 XT", "vram": 16.0, "vendor": "amd"}
RX9070 = {"name": "AMD Radeon RX 9070 XT", "vram": 16.0, "vendor": "amd"}


def hw_with(card, system):
    return {"gpu": [], "ram": 32, "ram_free": 24, "cores": 16,
            "gpu_other": [{**card, "support": gpu.amd_support(card["name"], system)}]}


class Compatibilite(unittest.TestCase):
    def test_generations(self):
        self.assertEqual(gpu.amd_generation("AMD Radeon RX 6800 XT"), "rdna2")
        self.assertEqual(gpu.amd_generation("AMD Radeon RX 7900 XTX"), "rdna3")
        self.assertEqual(gpu.amd_generation("AMD Radeon RX 9070"), "rdna4")
        self.assertEqual(gpu.amd_generation("AMD Radeon PRO W7800"), "rdna3")
        self.assertEqual(gpu.amd_generation("AMD Radeon(TM) Graphics"), "")

    def test_rx6800xt_windows_vulkan_sans_entrainement(self):
        s = gpu.amd_support("AMD Radeon RX 6800 XT", "windows")
        self.assertEqual(s["ollama"], "vulkan")
        self.assertEqual(s["torch"], "")
        self.assertIn("Linux", s["training"])

    def test_rx6800xt_linux_rocm(self):
        s = gpu.amd_support("AMD Radeon RX 6800 XT", "linux")
        self.assertEqual((s["ollama"], s["torch"], s["override"]), ("rocm", "linux", ""))

    def test_rx6700_linux_contournement(self):
        s = gpu.amd_support("Navi 22 [Radeon RX 6700/6700 XT]", "linux")
        self.assertEqual((s["torch"], s["override"]), ("linux_override", "10.3.0"))

    def test_rx7000_9000_windows(self):
        self.assertEqual(gpu.amd_support("AMD Radeon RX 7800 XT", "windows")["ollama"], "rocm")
        self.assertEqual(gpu.amd_support("AMD Radeon RX 9070 XT", "windows")["ollama"], "vulkan")
        for name in ("AMD Radeon RX 7800 XT", "AMD Radeon RX 9070 XT"):
            self.assertEqual(gpu.amd_support(name, "windows")["torch"], "windows")

    def test_profil_pytorch(self):
        self.assertEqual(gpu.torch_profile(hw_with(RX6800, "windows"), "windows"), "cpu")
        self.assertEqual(gpu.torch_profile(hw_with(RX6800, "linux"), "linux"), "rocm")
        self.assertEqual(gpu.torch_profile(hw_with(RX9070, "windows"), "windows"), "rocm-win")
        self.assertEqual(gpu.torch_profile({"gpu": [{"index": 0, "vram": 12}]}, "windows"), "cuda")


class Entrainement(unittest.TestCase):
    def test_rx6800xt_windows_explique(self):
        hw = hw_with(RX6800, "windows")
        p = training_profile(hw, "mini", total=True)
        self.assertFalse(p["eligible"])
        self.assertIn("RX 7000 et 9000", p["reasons"][0])

    def test_future_carte_amd_eligible_lora16(self):
        hw = hw_with(RX9070, "windows")
        mini = training_profile(hw, "mini", total=True)
        light = training_profile(hw, "light", total=True)
        medium = training_profile(hw, "medium", total=True)
        self.assertTrue(mini["eligible"])
        self.assertEqual(mini["backend"], "rocm")
        self.assertTrue(light["eligible"])
        self.assertFalse(medium["eligible"])          # 8B en 16 bits : 24 Go prudents
        self.assertIn("16 bits", medium["reasons"][0])


class Installation(unittest.TestCase):
    def test_commandes_rocm(self):
        win = setup_auto.torch_command("py", "rocm-win")
        self.assertEqual(len(win), 2)
        self.assertTrue(all(u.startswith("https://repo.radeon.com/rocm/windows/") for u in win[0][-4:]))
        self.assertTrue(any("torch-2.9.1" in u and "cp312" in u for u in win[1]))
        linux = setup_auto.torch_command("py", "rocm")
        self.assertIn(gpu.ROCM_LINUX_INDEX, linux[0])

    def test_detect_signale_amd(self):
        prof = setup_auto.detect({**hw_with(RX6800, "windows"), "cards": []})
        self.assertTrue(any("RX 6800 XT" in n and "Vulkan" in n for n in prof["notes"]))


class Moteur(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_journal_dernier_demarrage(self):
        rows = gpu.parse_devices(LOG)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["key"], "Vulkan:1")
        self.assertEqual(rows[0]["description"], "AMD Radeon RX 6800 XT")
        self.assertEqual(rows[0]["total"], "16.0 GiB")
        (self.path / "ollama.log").write_text(LOG, encoding="utf-8")
        self.assertEqual(gpu.read_log_devices(self.path)[0]["library"], "Vulkan")

    def test_variables_par_choix(self):
        self.assertEqual(gpu.ollama_env({"device": "auto", "amd_backend": "auto"}), {"OLLAMA_VULKAN": "1"})
        cpu = gpu.ollama_env({"device": "cpu"})
        self.assertEqual((cpu["OLLAMA_VULKAN"], cpu["GGML_VK_VISIBLE_DEVICES"], cpu["CUDA_VISIBLE_DEVICES"]), ("0", "-1", "-1"))
        vk = gpu.ollama_env({"device": "Vulkan:1"})
        self.assertEqual((vk["GGML_VK_VISIBLE_DEVICES"], vk["OLLAMA_VULKAN"], vk["HIP_VISIBLE_DEVICES"]), ("1", "1", "-1"))
        rocm = gpu.ollama_env({"device": "ROCm:0"})
        self.assertEqual((rocm["HIP_VISIBLE_DEVICES"], rocm["OLLAMA_VULKAN"]), ("0", "0"))
        self.assertEqual(gpu.ollama_env({"device": "auto", "amd_backend": "vulkan"})["HIP_VISIBLE_DEVICES"], "-1")
        saver = gpu.ollama_env({"device": "auto", "memory_saver": True})
        self.assertEqual((saver["OLLAMA_FLASH_ATTENTION"], saver["OLLAMA_KV_CACHE_TYPE"]), ("1", "q8_0"))

    def test_choix_explicite_remplace_ancien_reglage_systeme(self):
        env = gpu.apply({"HIP_VISIBLE_DEVICES": "0", "PATH": "x"}, {"device": "Vulkan:1"})
        self.assertEqual(env["HIP_VISIBLE_DEVICES"], "-1")
        self.assertEqual(env["PATH"], "x")
        self.assertEqual(gpu.apply({"HIP_VISIBLE_DEVICES": "0"}, gpu.DEFAULT)["HIP_VISIBLE_DEVICES"], "0")

    def test_environnement_ollama_garde_port_et_cloud(self):
        from atlas.ollama import environment
        gpu.configure(self.path, {"device": "cpu"})
        env = environment(self.path)
        self.assertEqual(env["OLLAMA_HOST"], "127.0.0.1:11435")
        self.assertEqual(env["OLLAMA_NO_CLOUD"], "1")
        self.assertEqual(env["OLLAMA_VULKAN"], "0")

    def test_configuration_validee(self):
        with self.assertRaises(ValueError):
            gpu.configure(self.path, {"device": "Vulkan:1; calc.exe"})
        with self.assertRaises(ValueError):
            gpu.configure(self.path, {"amd_backend": "cuda"})
        cfg = gpu.configure(self.path, {"device": "Vulkan:1", "amd_backend": "vulkan", "memory_saver": True})
        self.assertEqual(gpu.load(self.path)["device"], "Vulkan:1")
        self.assertTrue(cfg["memory_saver"])
        (self.path / gpu.CONFIG).write_text(json.dumps({"device": "n'importe", "amd_backend": 3}), encoding="utf-8")
        self.assertEqual((gpu.load(self.path)["device"], gpu.load(self.path)["amd_backend"]), ("auto", "auto"))

    def test_memoire_des_cartes_vues(self):
        cfg = gpu.remember(dict(gpu.DEFAULT, known=[]), gpu.parse_devices(LOG))
        cfg = gpu.remember(cfg, [])          # carte masquée par le choix : reste proposée
        self.assertEqual([d["key"] for d in cfg["known"]], ["Vulkan:1"])

    def test_etat_du_materiel_reel(self):
        """La vraie lecture du matériel, sans remplaçant : l'état du moteur en dépend à chaque ouverture d'Atlas."""
        from atlas.ollama import Engine
        self.assertFalse(Engine(self.path).refresh_hardware(force=True)["kv8"])
        gpu.save(self.path, {**gpu.load(self.path), "memory_saver": True})
        self.assertTrue(Engine(self.path).refresh_hardware(force=True)["kv8"])

    def test_moteur_arrete_statut_et_choix(self):
        from atlas.ollama import Engine
        eng = Engine(self.path)
        st = eng.gpu_status()
        self.assertFalse(st["running"])
        self.assertEqual(st["config"]["device"], "auto")
        st = eng.configure_gpu({"device": "cpu"})      # moteur arrêté : enregistré, pas de démarrage
        self.assertEqual(st["config"]["device"], "cpu")
        self.assertIsNone(eng.child)

    def test_repartition_gpu_cpu(self):
        rows = gpu.placement({"models": [{"name": "a", "size": 10_000_000_000, "size_vram": 10_000_000_000},
                                         {"name": "b", "size": 20_000_000_000, "size_vram": 8_000_000_000},
                                         {"name": "c", "size": 5_000_000_000, "size_vram": 0}]})
        self.assertEqual([r["text"][:9] for r in rows], ["100 % GPU", "40 % GPU ", "100 % pro"])


if __name__ == "__main__":
    unittest.main()
