import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from atlas.memory import Memory
from atlas.vault import Vault


class MultipleVaultTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.data = self.root / "data"
        self.a, self.b = self.root / "disk", self.root / "nas"
        for p in (self.data, self.a, self.b):
            p.mkdir()
        self.memory = Memory(self.data / "atlas.sqlite3")
        self.memory.add_note("Sujet", "Connaissance à sauvegarder")
        self.v = Vault(self.data, self.memory)
        self.addCleanup(self.v.close)
        self.cfg = self.v.configure({"enabled": True, "directory": str(self.a), "location_kind": "local", "budget_gib": 1,
                                    "extra_destinations": [{"directory": str(self.b), "location_kind": "nas", "budget_gib": 1}],
                                    "backup_database": True})["config"]

    def run_sync(self):
        self.v.trigger()
        self.v.worker.join(10)
        state = self.v.status()
        self.assertFalse(state["running"], state)
        return state

    def test_meme_snapshot_progression_et_reprise(self):
        history = []
        update = self.v._update
        def watch(i, **changes):
            history.append((i, changes))
            update(i, **changes)
        with patch.object(self.v, "_update", side_effect=watch):
            r = self.run_sync()
        self.assertTrue(r["result"]["ok"], r)
        self.assertEqual(r["result"]["succeeded"], 2)
        for j in r["destinations"]:
            self.assertEqual(j["state"], "terminé")
            self.assertEqual(j["progress"], 100)
            self.assertEqual(j["done_bytes"], j["total_bytes"])
        self.assertEqual((self.a / "AtlasVault/catalog.json").read_bytes(), (self.b / "AtlasVault/catalog.json").read_bytes())
        self.assertEqual((self.a / "AtlasVault/latest.sqlite3").read_bytes(), (self.b / "AtlasVault/latest.sqlite3").read_bytes())
        self.assertTrue(any(0 < c.get("progress", 0) < 100 for _, c in history if c.get("progress") is not None))
        self.assertEqual(self.run_sync()["result"]["new_objects"], 0)

    def test_destination_hors_ligne_independante(self):
        self.a.rename(self.root / "offline")
        r = self.run_sync()
        self.assertFalse(r["result"]["ok"])
        self.assertEqual(r["result"]["succeeded"], 1)
        self.assertEqual([j["state"] for j in r["destinations"]], ["échec", "terminé"])
        self.assertTrue((self.b / "AtlasVault/catalog.json").is_file())
        with closing(sqlite3.connect(self.b / "AtlasVault/latest.sqlite3")) as c:
            self.assertEqual(c.execute("select count(*) from notes").fetchone()[0], 1)

    def test_annulation_preserve_catalogue(self):
        self.assertTrue(self.run_sync()["result"]["ok"])
        path = self.a / "AtlasVault/catalog.json"
        previous = path.read_bytes()
        self.memory.add_note("Suite", "Autre connaissance")
        update = self.v._update
        def cancel(i, **changes):
            update(i, **changes)
            if changes.get("done_bytes", 0) > 0:
                self.v.interrupt()
        with patch.object(self.v, "_update", side_effect=cancel):
            r = self.run_sync()
        self.assertFalse(r["result"]["ok"])
        self.assertEqual(path.read_bytes(), previous)
        self.assertFalse(list(self.a.rglob(".atlas-*")))

    def test_configuration_et_anciennes_destinations(self):
        with self.assertRaises(ValueError):
            self.v.configure({**self.cfg, "extra_destinations": [{"directory": str(self.a)}]})
        child = self.a / "child"
        child.mkdir()
        with self.assertRaises(ValueError):
            self.v.configure({**self.cfg, "extra_destinations": [{"directory": str(child)}]})
        with self.assertRaises(ValueError):
            self.v.configure({**self.cfg, "extra_destinations": [{"directory": str(self.b), "budget_gib": float("nan")}]})
        old = {k: v for k, v in self.cfg.items() if k != "extra_destinations"}
        self.v.close()
        (self.data / "vault.json").write_text(json.dumps(old))
        self.v = Vault(self.data, self.memory)
        self.addCleanup(self.v.close)
        self.assertEqual(self.v.status()["config"]["extra_destinations"], [])
        self.assertTrue(self.run_sync()["result"]["ok"])
