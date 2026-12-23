import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch,Mock
from atlas.rig import allocate,validate_config,merge_registry
from atlas.model_catalog import local_rows,select,local_fit,Catalog
from atlas.gguf import command,rpc_endpoints
from atlas.rpc_worker import commands
from atlas.mobile import profile
from atlas.native import corpus_files,texts,corpus_digest
from atlas.brain_config import base_folder

class CatalogueTests(unittest.TestCase):
    def test_mobile_small_auto(self):
        hw={"ram_free":3.2,"gpu":[]}
        r=select(local_rows(hw,set(),40),"general")
        self.assertEqual(r["id"],"qwen3:0.6b")
    def test_separate_coder_and_general(self):
        hw={"ram_free":64,"gpu":[{"free":32}]}
        rows=local_rows(hw,{"qwen3:30b"},100)
        self.assertEqual(select(rows,"general")["id"],"qwen3:30b")
        self.assertTrue(select(rows,"general")["installed"])
        self.assertEqual(select(rows,"code")["id"],"qwen3-coder:30b")
    def test_multi_gpu_is_local(self):
        hw={"ram_free":6,"gpu":[{"free":16},{"free":16}]}
        self.assertTrue(local_fit(hw,19)["multi_gpu"])
        self.assertFalse(local_fit(hw,65)["fit"])
    def test_disk_no_fit(self):
        self.assertIsNone(select(local_rows({"ram_free":64,"gpu":[]},set(),0),"general"))
    def test_install_authorization_and_allowlist(self):
        with tempfile.TemporaryDirectory() as td:
            engine=Mock();cat=Catalog(td,engine)
            hw={"ram_free":64,"gpu":[]};rows=local_rows(hw,set(),100)
            cat.status=Mock(return_value={"download":{"active":False},"pipeline_download":{"active":False},
                            "models":rows,"recommended":{"general":select(rows,"general")}})
            with self.assertRaises(ValueError):cat.install({"id":"auto"})
            with self.assertRaises(ValueError):cat.install({"id":"qwen3:cloud","confirm":True})
            cat.install({"id":"auto","confirm":True})
            engine.pull.assert_called_once_with("qwen3:30b")

class RigTests(unittest.TestCase):
    def setUp(self):
        self.hw={"gpus":[{"index":0,"name":"GPU 0","free_gib":22},{"index":2,"name":"GPU 2","free_gib":10}],
                 "ram_free_gib":32,"cpu_threads":8}
    def test_host_not_double_counted(self):
        # La validation compare au nombre de threads de la machine : on fixe la machine décrite par self.hw (8 threads).
        with patch("atlas.limits.os.cpu_count",return_value=8):
            rows=allocate({"name":"Rig","ram_gib":16,"vram_gib":8,"cpu_threads":6,"cpu":True},self.hw)
        self.assertEqual(len(rows),3);self.assertLessEqual(sum(r["ram_gib"] for r in rows),16)
        self.assertEqual(sum(r["cpu_threads"] for r in rows),6)
        self.assertEqual(rows[1]["port"],9602);self.assertEqual(rows[-1]["port"],9664)
        self.assertEqual(rows[0]["vram_gib"],8)
    def test_reject_invalid(self):
        for x in [{"bind":"8.8.8.8"},{"gpus":[0,0]},{"gpus":[]},{"port":65500}]:
            with self.assertRaises(ValueError):validate_config(x)
    def test_registry_atomic_and_identity(self):
        r={"name":"rig","url":"https://127.0.0.1:9600","id":"a"*16,"token":"s"*40,"fingerprint":"f"*64}
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"nodes.json";health=lambda *a:{"manifest":{"arch":"qwen3"},"device":"cpu"}
            self.assertEqual(len(merge_registry(p,[r],health)),1);old=p.read_bytes()
            with self.assertRaises(ValueError):merge_registry(p,[{**r,"fingerprint":"b"*64}],health)
            self.assertEqual(old,p.read_bytes())
            with self.assertRaises(RuntimeError):merge_registry(p,[{**r,"id":"b"*16,"url":"https://127.0.0.1:9601"}],Mock(side_effect=RuntimeError("pin")))
            self.assertEqual(old,p.read_bytes())

class LocalTests(unittest.TestCase):
    def test_gguf_local_only(self):
        with tempfile.TemporaryDirectory() as td:
            a=Path(td)/"llama-server";a.touch();b=Path(td)/"tiny.gguf";b.write_bytes(b"GGUF")
            c=command(a,b,8091,1024,0,"none","");self.assertIn("127.0.0.1",c);self.assertNotIn("0.0.0.0",c)
            b.write_bytes(b"html")
            with self.assertRaises(ValueError):command(a,b,8091,1024,0,"none","")
    def test_rpc_loopback_only(self):
        self.assertEqual(rpc_endpoints("127.0.0.1:51001"),["127.0.0.1:51001"])
        for value in ("192.168.1.1:51001","0.0.0.0:51001","127.0.0.1:2","127.0.0.1:51001,127.0.0.1:51001"):
            with self.assertRaises(ValueError):rpc_endpoints(value)
        with tempfile.TemporaryDirectory() as td:
            a=Path(td)/"ggml-rpc-server";a.touch();b=Path(td)/"ssh";b.touch()
            rpc,tunnel=commands(a,b,"192.168.1.2","atlas",22,51001,50052,1)
            self.assertIn("127.0.0.1",rpc);self.assertIn("StrictHostKeyChecking=yes",tunnel)
            self.assertIn("127.0.0.1:51001:127.0.0.1:50052",tunnel)
            with self.assertRaises(ValueError):commands(a,b,"8.8.8.8","atlas",22,51001,50052,1)

    def test_mobile_profile(self):
        self.assertEqual(profile(2,8,.45),{"ctx":1024,"threads":4})
        with self.assertRaises(ValueError):profile(1,8,2)
    def test_native_corpus(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);(p/"a.txt").write_text("Bonjour\n",encoding="utf-8")
            (p/"b.jsonl").write_text(json.dumps({"text":"Mon corpus"}),encoding="utf-8")
            files=corpus_files(p);self.assertEqual(list(texts(files)),["Bonjour\n","Mon corpus"])
            self.assertEqual(len(corpus_digest(files)),64);self.assertEqual(base_folder(p,"native"),p/"bases"/"native")

if __name__=="__main__":unittest.main()
