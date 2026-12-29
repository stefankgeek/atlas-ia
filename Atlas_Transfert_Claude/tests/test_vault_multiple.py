import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from atlas.memory import Memory
from atlas.vault import Vault
from atlas.evolutive.dnge import torch_available


class VaultFixture(unittest.TestCase):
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

class MultipleVaultTests(VaultFixture):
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


class RecoveryTests(VaultFixture):
    def test_deux_destinations_travaillent_reellement_en_parallele(self):
        import threading
        first, second, release = threading.Event(), threading.Event(), threading.Event()
        real = self.v._one
        def delayed(i,*args,**kw):
            if i == 0:
                first.set()
                if not release.wait(5):
                    raise RuntimeError("Échec du parallélisme")
            result = real(i,*args,**kw)
            if i == 1:
                second.set()
            return result
        with patch.object(self.v,"_one",side_effect=delayed):
            self.v.trigger()
            try:
                self.assertTrue(first.wait(5))
                self.assertTrue(second.wait(5))
                self.assertTrue((self.b/"AtlasVault/catalog.json").is_file())
                self.assertTrue(self.v.status()["running"])
            finally:
                release.set()
                self.v.worker.join(10)
        self.assertTrue(self.v.status()["result"]["ok"])

    def test_reprise_ciblee_et_reparation_objet(self):
        self.a.rename(self.root/"offline")
        r = self.run_sync()
        self.assertFalse(r["result"]["ok"])
        b = self.b / "AtlasVault/catalog.json"
        old = b.read_bytes()
        (self.root/"offline").rename(self.a)
        self.v.trigger([0]);self.v.worker.join(10)
        self.assertTrue(self.v.status()["result"]["ok"])
        self.assertEqual(b.read_bytes(),old)
        cat=json.loads(b.read_bytes())
        key=cat["notes"][0]["sha256"]
        obj=self.b/"AtlasVault/objects"/key[:2]/(key+".json")
        obj.write_text("corrompu")
        self.v.trigger([1]);self.v.worker.join(10)
        self.assertTrue(self.v.status()["result"]["ok"])
        import hashlib
        self.assertEqual(hashlib.sha256(obj.read_bytes()).hexdigest(),key)

    def test_historique_restaure_une_vraie_ancienne_base(self):
        from atlas.vault import restore_snapshot, restore_documents
        self.v.configure({**self.cfg,"history_count":2})
        self.assertTrue(self.run_sync()["result"]["ok"])
        archive=self.a/"AtlasVault"
        old=next((archive/"history").iterdir())
        self.memory.add_note("Acquis ultérieur","Suite")
        self.assertTrue(self.run_sync()["result"]["ok"])
        docs=self.root/"docs.sqlite3"
        self.assertEqual(restore_documents(old,docs),1)
        full=self.root/"full.sqlite3"
        restore_snapshot(old,full)
        with closing(sqlite3.connect(full)) as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM notes").fetchone()[0],1)
        with self.assertRaises(ValueError):
            restore_snapshot(old,full)
        (old/"latest.sqlite3").write_bytes(b"corrompu")
        failed=self.root/"failed.sqlite3"
        with self.assertRaises(ValueError):
            restore_snapshot(old,failed)
        self.assertFalse(failed.exists())
        self.memory.add_note("Troisième","Suite nouvelle")
        self.assertTrue(self.run_sync()["result"]["ok"])
        self.assertEqual(len(list((archive/"history").iterdir())),2)

    @unittest.skipUnless(torch_available(),"PyTorch absent")
    def test_recharge_un_vrai_reseau_sur_nouveau_dossier(self):
        from atlas import mesdonnees
        from atlas.evolutive.dnge import DNGE, templates
        from atlas.evolutive.store import Store
        from atlas.evolutive import tasks_data
        import torch
        torch.set_num_threads(1)
        evo=self.data/"evolutive"
        store=Store(evo/"evolutive.sqlite3")
        dnge=DNGE(store,evo)
        task=tasks_data.get("addition")
        result=dnge.create_for("addition",candidates=templates(task)[:1],steps=2)
        original,_,_=dnge.load(result["id"])
        places=mesdonnees.Places(data=self.data,home=self.root/"home",local=self.root/"local",app=self.root/"app")
        with patch("atlas.mesdonnees.Places",return_value=places):
            self.v.configure({**self.cfg,"backup_intelligence":True})
            self.assertTrue(self.run_sync()["result"]["ok"])
        dest=mesdonnees.Places(data=self.root/"nouveau-pc",home=self.root/"home2",local=self.root/"local2",app=self.root/"app2")
        mesdonnees.plan_restore(dest,str(self.a/"AtlasVault"))
        self.assertTrue(mesdonnees.resume(dest,lambda _:None)["ok"])
        fresh=Store(dest.data/"evolutive/evolutive.sqlite3")
        restored,_,_=DNGE(fresh,dest.data/"evolutive").load(result["id"])
        self.assertEqual(list(original.state_dict()),list(restored.state_dict()))
        self.assertTrue(all(torch.equal(v,restored.state_dict()[k]) for k,v in original.state_dict().items()))

    def test_chemins_portables_windows_et_linux(self):
        from atlas.vault_pack import _relocated_network
        # Le chemin Windows enregistré dans SQLite peut employer un alias 8.3
        # tandis que la racine du manifeste a été résolue en chemin long.
        long = r"D:\Users\Agent de test\data"
        alias = r"D:\Users\AGENTD~1\data\evolutive\reseaux\addition\v0001-abc"
        relative = "addition/v0001-abc"
        manifest = {"source_data": long, "network_paths": {"1": relative}}
        self.assertEqual(_relocated_network(manifest, 1, alias).as_posix(), relative)
        self.assertEqual(_relocated_network({"source_data": long}, 1, long + r"\evolutive\reseaux\addition\v0001-abc").as_posix(), relative)
        self.assertEqual(_relocated_network({"source_data": "/home/atlas/data"}, 1, "/home/atlas/data/evolutive/reseaux/" + relative).as_posix(), relative)
        for unsafe in ("../externe", "D:/externe", "addition/../externe", "/externe", r"addition\externe", ""):
            with self.assertRaises(ValueError):
                _relocated_network({"source_data": long, "network_paths": {"1": unsafe}}, 1, alias)
        with self.assertRaises(ValueError):
            _relocated_network(manifest, 2, alias)

    def test_portable_transfert_acquis_et_voix_vers_un_nouveau_pc(self):
        from atlas import mesdonnees
        from atlas.evolutive.store import Store
        from atlas.vault_pack import read
        places=mesdonnees.Places(data=self.data,home=self.root/"home",local=self.root/"local",app=self.root/"app")
        evo=self.data/"evolutive"
        store=Store(evo/"evolutive.sqlite3")
        folder=evo/"reseaux"/"addition"/"v0001-abc"
        folder.mkdir(parents=True)
        for name,content in [("model.pt",b"poids-test"),("spec.adl.json",b"{}"),("metrics.json",b"{}")]:
            (folder/name).write_bytes(content)
        store.execute("INSERT INTO networks(name,domain,hash,version,spec,params,state,metrics,path,origin,created) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                      ("test","addition","abc",1,"{}",7,"actif","{}",str(folder),"test",1))
        store.set_meta("acquis",42)
        voice=self.data/"voix";voice.mkdir();(voice/"ma-voix.wav").write_bytes(b"voix-test")
        (self.data/"skills").mkdir();(self.data/"skills"/"methode.md").write_text("Mon savoir-faire")
        (self.data/"coffre.bin").write_bytes(b"secret")
        (self.data/".env").write_text("SECRET=ne-pas-copier")
        with patch("atlas.mesdonnees.Places",return_value=places):
            self.v.configure({**self.cfg,"backup_intelligence":True})
            r=self.run_sync()
        self.assertTrue(r["result"]["ok"],r)
        first=self.a/"AtlasVault";second=self.b/"AtlasVault"
        data,_=read(first)
        self.assertEqual(data,read(second)[0])
        self.assertIn("donnees/evolutive/evolutive.sqlite3",data["files"])
        self.assertEqual(data["network_paths"],{"1":"addition/v0001-abc"})
        self.assertNotIn("donnees/coffre.bin",data["files"])
        self.assertNotIn("donnees/.env",data["files"])
        dest=mesdonnees.Places(data=self.root/"nouveau-pc",home=self.root/"home2",local=self.root/"local2",app=self.root/"app2")
        self.assertTrue(mesdonnees.plan_restore(dest,str(second))["restart"])
        r=mesdonnees.resume(dest,lambda _:None)
        self.assertTrue(r["ok"],r)
        fresh=Store(dest.data/"evolutive/evolutive.sqlite3")
        self.assertEqual(fresh.get_meta("acquis"),42)
        path=Path(fresh.one("SELECT path FROM networks")["path"])
        self.assertEqual(path.parent.parent,dest.data/"evolutive/reseaux")
        self.assertEqual((path/"model.pt").read_bytes(),b"poids-test")
        self.assertEqual((dest.data/"voix/ma-voix.wav").read_bytes(),b"voix-test")
        self.assertEqual((dest.data/"skills/methode.md").read_text(),"Mon savoir-faire")
        self.assertEqual(Memory(dest.data/"atlas.sqlite3").list_notes()[0]["title"],"Sujet")
        # Corrompre une destination ne touche ni l'autre ni les données restaurées.
        key=data["files"]["donnees/voix/ma-voix.wav"]
        (first/"recovery_objects"/key[:2]/key).write_bytes("altération".encode())
        with self.assertRaises(ValueError):
            read(first)
        self.assertEqual(read(second)[0],data)
