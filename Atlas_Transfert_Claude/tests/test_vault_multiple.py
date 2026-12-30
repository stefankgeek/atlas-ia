import json
import os
import sqlite3
import tempfile
import time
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


class CleanupTests(VaultFixture):
    """La sauvegarde portable ne garde que les copies utiles aux versions conservées."""
    def setUp(self):
        super().setUp()
        from atlas import mesdonnees
        places = mesdonnees.Places(data=self.data, home=self.root/"home", local=self.root/"local", app=self.root/"app")
        p = patch("atlas.mesdonnees.Places", return_value=places)
        p.start()
        self.addCleanup(p.stop)
        self.archive = self.a / "AtlasVault"

    def portable(self, history):
        self.cfg = self.v.configure({**self.cfg, "extra_destinations": [], "backup_intelligence": True, "history_count": history})["config"]

    def age(self, *files):
        for p in files or [p for p in self.archive.rglob("*") if p.is_file()]:
            os.utime(p, (time.time() - 7200,) * 2)

    def bases(self):
        return [p for p in (self.archive / "recovery_objects").rglob("*") if p.is_file() and p.read_bytes()[:16] == b"SQLite format 3\x00"]

    def passes(self, n):
        for i in range(n):
            self.memory.add_note(f"Acquis {time.time_ns()}", "Suite")
            r = self.run_sync()
            self.assertTrue(r["result"]["ok"], r)
            self.age()
        return r

    def skills(self, n=20):
        folder = self.data / "skills"
        folder.mkdir()
        for i in range(n):
            (folder / f"methode-{i}.md").write_text(f"Savoir-faire {i}")
        self.age(*folder.iterdir())
        return folder

    def test_le_passage_suivant_ne_relit_que_les_nouveautes(self):
        from atlas import vault_pack
        from atlas.vault_pack import read
        folder = self.skills()
        self.portable(0)
        self.passes(1)
        (folder / "methode-3.md").write_text("Savoir-faire modifié")
        self.age(folder / "methode-3.md")
        with patch.object(vault_pack, "_copy_stable", side_effect=vault_pack._copy_stable) as staged, \
             patch.object(self.v, "_copy", side_effect=self.v._copy) as sent:
            self.assertTrue(self.run_sync()["result"]["ok"])
        self.assertEqual([c.args[0].name for c in staged.call_args_list if c.args[0].suffix == ".md"], ["methode-3.md"])
        self.assertLess(sent.call_count, 10)
        self.age()
        self.run_sync()
        # L'âge vient d'être modifié : ce passage a tout relu. Le suivant ne relit que ce qu'il écrit.
        with patch.object(self.v, "_hash", side_effect=self.v._hash) as hashed:
            self.assertTrue(self.run_sync()["result"]["ok"])
        self.assertLess(hashed.call_count, 10)
        data, root = read(self.archive)
        key = data["files"]["donnees/skills/methode-3.md"]
        self.assertEqual((root / "recovery_objects" / key[:2] / key).read_text(), "Savoir-faire modifié")

    def test_une_alteration_silencieuse_est_reparee_a_la_relecture(self):
        from atlas import vault_index
        self.skills()
        self.portable(0)
        self.passes(1)
        self.assertTrue(self.run_sync()["result"]["ok"])
        victim = next(p for p in (self.archive / "recovery_objects").rglob("*") if p.is_file() and p.read_bytes().startswith(b"Savoir"))
        good, info = victim.read_bytes(), victim.stat()
        victim.write_bytes(b"X" * len(good))
        os.utime(victim, ns=(info.st_atime_ns, info.st_mtime_ns))
        with patch.object(vault_index, "RECHECK_DAYS", 0), patch("atlas.vault.fresh", return_value=False):
            self.assertTrue(self.run_sync()["result"]["ok"])
        self.assertEqual(victim.read_bytes(), good)

    def test_index_illisible_tout_est_relu(self):
        from atlas import mesdonnees
        self.skills()
        self.portable(0)
        self.passes(1)
        index = self.data / "vault_index.json"
        self.assertTrue(index.is_file())
        self.assertIn(index.name, mesdonnees.TECHNICAL)
        index.write_text('{"sources": 3}')
        self.assertTrue(self.run_sync()["result"]["ok"])

    def test_fichier_modifie_pendant_l_envoi_refuse_puis_repris(self):
        from atlas.vault_pack import read
        folder = self.skills()
        self.portable(0)
        self.passes(1)
        import shutil
        shutil.rmtree(self.archive / "recovery_objects")
        real = self.v._one
        def changed(*args, **kw):
            (folder / "methode-5.md").write_text("Changé pendant l'envoi")
            return real(*args, **kw)
        with patch.object(self.v, "_one", side_effect=changed):
            self.assertFalse(self.run_sync()["result"]["ok"])
        self.assertTrue(self.run_sync()["result"]["ok"])
        read(self.archive)

    def test_chemin_long_sauvegarde_puis_repris(self):
        """Windows : la préparation rallongeait les chemins au-delà de 260 caractères."""
        from atlas import mesdonnees
        from atlas.vault_pack import read
        base = self.data / "skills"
        folder = base
        while len(str(folder)) < 225:
            folder = folder / ("d" * min(40, 239 - len(str(folder))))
        file = folder / "SKILL.md"
        self.assertLess(len(str(file)), 260)
        folder.mkdir(parents=True)
        file.write_text("Chemin long")
        self.portable(0)
        r = self.run_sync()
        self.assertTrue(r["result"]["ok"], r)
        rel = "donnees/" + file.relative_to(self.data).as_posix()
        self.assertIn(rel, read(self.archive)[0]["files"])
        dest = mesdonnees.Places(data=self.root/"new", home=self.root/"h2", local=self.root/"l2", app=self.root/"a2")
        mesdonnees.plan_restore(dest, str(self.archive))
        r = mesdonnees.resume(dest, lambda _: None)
        self.assertTrue(r["ok"], r)
        self.assertEqual((dest.data / file.relative_to(self.data)).read_text(), "Chemin long")

    def test_echec_garde_le_travail_l_erreur_et_espace_les_essais(self):
        from atlas import vault_pack
        said = []
        self.v.say = lambda kind, text: said.append((kind, text))
        folder = self.skills()
        self.portable(0)
        real = vault_pack._copy_stable
        def broken(source, *args):
            if source.name == "methode-9.md":
                raise OSError("disque fâché")
            return real(source, *args)
        with patch.object(vault_pack, "_copy_stable", side_effect=broken):
            self.assertFalse(self.run_sync()["result"]["ok"])
            self.assertFalse(self.run_sync()["result"]["ok"])
        self.assertEqual(self.v.failures, 2)
        self.assertIn("disque fâché", said[-1][1])
        with patch.object(self.v, "run"):
            self.assertIn("disque fâché", self.v.trigger()["destinations"][0]["last_error"])
            self.v.worker.join()
        self.v.running = False
        with patch.object(vault_pack, "_copy_stable", side_effect=real) as staged:
            r = self.run_sync()
        self.assertTrue(r["result"]["ok"], r)
        self.assertIsNone(r["destinations"][0]["last_error"])
        self.assertLess(sum(c.args[0].suffix == ".md" for c in staged.call_args_list), 20)
        self.assertEqual(self.v.failures, 0)

    def test_fichier_retire_ou_modifie_pendant_la_preparation(self):
        from atlas import vault_pack
        folder = self.skills()
        self.portable(0)
        real, tries = vault_pack._copy_once, []
        def moving(source, *args):
            if source.name == "methode-1.md":
                source.unlink()
            elif source.name == "methode-2.md" and not tries:
                tries.append(1)
                raise vault_pack._Changed("a changé")
            return real(source, *args)
        with patch.object(vault_pack, "_copy_once", side_effect=moving):
            r = self.run_sync()
        self.assertTrue(r["result"]["ok"], r)
        files = vault_pack.read(self.archive)[0]["files"]
        self.assertNotIn("donnees/skills/methode-1.md", files)
        self.assertIn("donnees/skills/methode-2.md", files)

    def test_intervalle_compte_depuis_la_fin(self):
        self.portable(0)
        self.run_sync()
        self.assertGreaterEqual(self.v.full_done, self.v.last_full)

    def test_les_anciennes_bases_sont_retirees(self):
        from atlas.vault_pack import read
        self.portable(0)
        r = self.passes(5)
        self.assertLessEqual(len(self.bases()), 2)
        self.assertGreater(r["result"]["freed_bytes"], 0)
        real = sum(p.stat().st_size for p in self.archive.rglob("*") if p.is_file())
        self.assertAlmostEqual(r["result"]["used_gib"], real / 1024**3, places=3)
        self.run_sync()
        self.assertEqual(len(self.bases()), 1)
        read(self.archive)

    def test_chaque_version_historique_reste_restaurable(self):
        from atlas.vault_pack import read
        self.portable(2)
        self.passes(5)
        self.run_sync()
        versions = list((self.archive / "history").iterdir())
        self.assertEqual(len(versions), 2)
        for v in versions:
            read(v)
        self.assertEqual(len(self.bases()), 2)

    def test_copie_recente_ou_catalogue_illisible_rien_n_est_retire(self):
        self.portable(1)
        self.passes(2)
        recent = self.archive / "recovery_objects/ab" / ("ab" * 32)
        recent.parent.mkdir(exist_ok=True)
        recent.write_bytes(b"autre PC")
        self.v._prune_recovery(self.archive)
        self.assertTrue(recent.is_file())
        self.age(recent)
        catalog = self.archive / "catalog.json"
        good = catalog.read_bytes()
        catalog.write_bytes(b"{")
        self.v._prune_recovery(self.archive)
        self.assertTrue(recent.is_file())
        catalog.write_bytes(good)
        self.v._prune_recovery(self.archive)
        self.assertFalse(recent.exists())

    def test_quota_atteint_par_d_anciennes_copies_se_libere(self):
        self.portable(0)
        self.passes(1)
        old = self.archive / "recovery_objects/cd" / ("cd" * 32)
        old.parent.mkdir(exist_ok=True)
        with old.open("wb") as f:
            f.truncate(2 * 1024**3)       # au-delà du quota de 1 Gio
        self.age(old)
        self.memory.add_note("Après le quota", "Suite")
        r = self.run_sync()
        self.assertTrue(r["result"]["ok"], r)
        self.assertFalse(old.exists())

    def test_copies_interrompues_retirees_mais_pas_les_fichiers_etrangers(self):
        self.portable(0)
        self.passes(1)
        partial, foreign = self.archive / ".snapshot-abc", self.archive / "recovery_objects/notes.txt"
        partial.write_bytes(b"x")
        foreign.write_bytes(b"x")
        self.age(partial, foreign)
        self.assertTrue(self.run_sync()["result"]["ok"])
        self.assertFalse(partial.exists())
        self.assertTrue(foreign.exists())

    def test_dossiers_de_travail_locaux_abandonnes(self):
        lost, fresh, other = self.data / "tmpnjzi1jlf", self.data / "sauvegarde-en-cours-x", self.data / "tmpabcdefgh"
        for p in (lost, fresh, other):
            p.mkdir()
            (p / "atlas.sqlite3").write_bytes(b"x")
        (other / "personnel.txt").write_bytes(b"x")
        self.age(lost, other)
        self.v._clean_local()
        self.assertEqual([lost.exists(), fresh.exists(), other.exists()], [False, True, True])

    def test_delai_apres_apprentissage(self):
        self.portable(0)
        self.assertEqual(self.v._learning_delay(), 900)
        self.v.configure({**self.cfg, "interval_minutes": 5})
        self.assertEqual(self.v._learning_delay(), 300)
        self.v.configure({**self.cfg, "backup_intelligence": False, "backup_database": False})
        self.assertEqual(self.v._learning_delay(), 60)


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

    def networks(self, *folders):
        from atlas.evolutive.store import Store
        store = Store(self.data/"evolutive/evolutive.sqlite3")
        for i, folder in enumerate(folders):
            folder.mkdir(parents=True)
            for name in ("model.pt", "spec.adl.json", "metrics.json"):
                (folder/name).write_text(f"{name} {i}")
            store.execute("INSERT INTO networks(name,domain,hash,version,spec,params,state,metrics,path,origin,created) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                          (f"r{i}","addition",f"h{i}",i+1,"{}",7,"actif","{}",str(folder),"test",1))
        return store

    def test_reseaux_du_moteur_de_fond_sauvegardes_et_repris(self):
        from atlas import mesdonnees
        from atlas.evolutive.store import Store
        evo = self.data/"evolutive"
        self.networks(evo/"reseaux/addition/v0001-abc", evo/"evolutive/reseaux/addition/v0002-def")
        places = mesdonnees.Places(data=self.data,home=self.root/"home",local=self.root/"local",app=self.root/"app")
        with patch("atlas.mesdonnees.Places",return_value=places):
            self.v.configure({**self.cfg,"backup_intelligence":True})
            r = self.run_sync()
        self.assertTrue(r["result"]["ok"],r)
        dest = mesdonnees.Places(data=self.root/"nouveau-pc",home=self.root/"home2",local=self.root/"local2",app=self.root/"app2")
        mesdonnees.plan_restore(dest,str(self.a/"AtlasVault"))
        r = mesdonnees.resume(dest,lambda _:None)
        self.assertTrue(r["ok"],r)
        rows = Store(dest.data/"evolutive/evolutive.sqlite3").rows("SELECT path FROM networks ORDER BY id")
        self.assertEqual([Path(x["path"]) for x in rows], [dest.data/"evolutive/reseaux/addition/v0001-abc", dest.data/"evolutive/evolutive/reseaux/addition/v0002-def"])
        self.assertEqual([(Path(x["path"])/"model.pt").read_text() for x in rows], ["model.pt 0","model.pt 1"])

    def test_reseau_actif_hors_des_donnees_refuse_avant_toute_copie(self):
        from atlas import vault_pack
        self.networks(self.root/"ailleurs/v0001-abc")
        (self.data/"skills").mkdir();(self.data/"skills/a.md").write_text("a")
        self.v.configure({**self.cfg,"backup_intelligence":True})
        with patch.object(vault_pack, "_copy_stable", side_effect=vault_pack._copy_stable) as staged:
            r = self.run_sync()
        self.assertFalse(r["result"]["ok"])
        self.assertIn("n° 1 pointe hors", r["destinations"][0]["error"])
        self.assertEqual(staged.call_count, 1)

    def test_index_de_reseau_detourne_refuse(self):
        from atlas.vault_pack import _network_folder
        for unsafe in ("../x", "reseaux/a", "evolutive/reseaux/../../x", "evolutive/reseaux/D:/x", "evolutive/reseaux/", 3):
            with self.assertRaises(ValueError):
                _network_folder({"network_folders": {"1": unsafe}}, 1, "")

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
