"""Tests de la charge en direct (atlas/load.py)."""
import os
import unittest
from unittest.mock import patch

from atlas import load


class LoadTests(unittest.TestCase):
    def test_cpu(self):
        self.assertEqual(load.cpu_percent((100, 200), (175, 300)), 25.0)
        self.assertIsNone(load.cpu_percent(None, (1, 2)))
        self.assertIsNone(load.cpu_percent((1, 2), (1, 2)))

    def test_moteur_le_plus_charge(self):
        base = "_luid_0x00000000_0x0000C2E5_phys_0_eng_"
        rows = [("pid_1" + base + "0_engtype_3D", 10.0), ("pid_2" + base + "0_engtype_3D", 5.0),
                ("pid_2" + base + "4_engtype_Compute 0", 80.0),
                ("pid_3_luid_0x00000000_0x0000AAAA_phys_0_eng_0_engtype_3D", 3.0), ("illisible", 99.0)]
        self.assertEqual(load.group_engines(rows), {(0, 0xC2E5): 80.0, (0, 0xAAAA): 3.0})

    def test_memoire_video(self):
        rows = [("luid_0x00000000_0x0000C2E5_phys_0", 4 * load.GIB)]
        used = load.group_memory(rows)[(0, 0xC2E5)]
        c = load.card("RX", 120.0, used, 16 * load.GIB)
        self.assertEqual((c["percent"], c["vram_used"], c["vram_total"], c["vram_percent"]), (100.0, 4.0, 16.0, 25.0))

    def test_valeur_absente_non_inventee(self):
        c = load.card("RX", None, None, 16 * load.GIB)
        self.assertIsNone(c["percent"])
        self.assertIsNone(c["vram_percent"])

    def test_panne_gpu_garde_le_reste(self):
        m = load.LoadMonitor()
        with patch.object(load, "WindowsGpu", side_effect=OSError), patch.object(load, "LinuxGpu", side_effect=OSError):
            r = m.read()
        self.assertEqual(r["gpus"], [])
        self.assertGreater(r["ram"]["total"], 0)

    def test_carte_principale_et_mesure_partagee(self):
        class Fake:
            reads = 0

            def prime(self):
                pass

            def read(self):
                Fake.reads += 1
                return [load.card("intégrée", 1, 0, load.GIB), load.card("dédiée", 50, load.GIB, 16 * load.GIB)]
        m = load.LoadMonitor()
        m.gpu = Fake()
        first = m.read()
        self.assertEqual(first["gpus"][0]["name"], "dédiée")
        self.assertIs(m.read(), first)
        self.assertEqual(Fake.reads, 1)

    @unittest.skipUnless(os.name == "nt", "compteurs Windows")
    def test_compteurs_windows_reels(self):
        m = load.LoadMonitor()
        r = m.read()
        self.assertFalse(m.gpu_failed)
        self.assertIsNotNone(r["cpu"]["percent"])
        for g in r["gpus"]:
            self.assertTrue(g["name"])


if __name__ == "__main__":
    unittest.main()
