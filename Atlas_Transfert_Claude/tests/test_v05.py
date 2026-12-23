from contextlib import closing
import json
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from atlas.pipeline_plan import GIB,plan,adaptive_plan,stage_fits,distribute_experts,remove_experts
from atlas.pipeline import StageService
from atlas.managed import Managed,due,DEFAULT
from atlas.limits import validate,cap
from atlas.vault import Vault
from atlas.memory import Memory

M={"fingerprint":"f"*64,"revision":"a","arch":"qwen3_moe","layers":[GIB//2]*6,"embedding":GIB//4,"head":GIB//4,"hidden":1,"vocab":10,"head_key":"lm_head.weight","tensors":{},"int4_layers":[GIB//4]*6,"experts":[{"0":GIB//4,"1":GIB//4} for _ in range(6)]}
def info(name,free=20,**kwargs):return {"name":name,"free_gib":free,"device":"cpu","dtypes":["fp32","bf16","int4"],**kwargs}
class PlanningTests(unittest.TestCase):
    def test_limit_cap(self):
        self.assertEqual(cap(8,3),3);self.assertEqual(cap(8,0),8)
        self.assertEqual(validate({"device":"cuda:1","ram_gib":5})["ram_gib"],5)
        with self.assertRaises(ValueError):validate({"offload":True,"disk_gib":0})
        with self.assertRaises(ValueError):validate({"ram_gib":float("nan")})
    def test_int4_disk_and_training(self):
        d=info("disk",4,offload=True,disk_gib=10)
        self.assertTrue(stage_fits(M,d,0,6,"bf16",False))
        self.assertFalse(stage_fits(M,d,0,6,"bf16",True))
        self.assertLess(sum(p["weight_gib"] for p in plan(M,[info("a",10),info("b",10)],"int4")),sum(p["weight_gib"] for p in plan(M,[info("a",10),info("b",10)],"bf16")))
        with self.assertRaises(ValueError):plan(M,[info("a"),info("b")],"int4",True)
    def test_adaptive_join_leave(self):
        i,p=adaptive_plan(M,[info("a"),None,info("b")],"bf16",False)
        self.assertEqual(len(i),2)
        i,p=adaptive_plan(M,[info("a"),info("c"),info("b")],"bf16",False)
        self.assertEqual(len(i),3);self.assertEqual(p[-1]["end"],6)
    def test_experts(self):
        a=distribute_experts(M,[info("e",5,role="experts"),info("l")],"bf16")
        self.assertTrue(a[0]);pairs=[tuple(p) for p in a[0]]
        self.assertLess(sum(remove_experts(M,pairs)["layers"]),sum(M["layers"]))
        with self.assertRaises(ValueError):remove_experts(M,[pairs[0],pairs[0]])
    def test_scheduler(self):
        cfg={**DEFAULT,"auto_train":True};snap={"train":[0]*20,"valid":[0]*5,"digest":"foo"}
        self.assertTrue(due(cfg,{},snap,3600,1000000))
        self.assertFalse(due(cfg,{"digest":"foo"},snap,3600,1000000))
        self.assertFalse(due(cfg,{},snap,5,1000000))
        self.assertFalse(due(cfg,{},{"train":[],"valid":[],"digest":"a"},3600,1000000))

class Toy:
    def __init__(self,*args,**kwargs):pass

class ManagedTests(unittest.TestCase):
    def test_real_reconfigure(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);nodes=root/"nodes.json"
            records=[{"name":f"PC{i}","url":f"https://127.0.0.1:{9553+i}","id":f"{i:016x}","token":"a"*40,"fingerprint":"f"*64} for i in range(3)]
            services={n["id"]:StageService(".", "cpu",manifest=M,factory=Toy,probe=lambda:info("x")) for n in records}
            online={n["id"] for n in records}
            def rpc(n,a,p):
                if n["id"] not in online:raise OSError("déconnecté")
                return services[n["id"]].dispatch(a,p)
            nodes.write_text(json.dumps(records[:2]))
            m=Managed(SimpleNamespace(atlas_data=root,base="moe",dtype="bf16",nodes=nodes),root,client=rpc,manifest=M)
            try:
                m.ensure();self.assertEqual(len(m.shards),2)
                nodes.write_text(json.dumps(records));m.ensure();self.assertEqual(len(m.shards),3)
                online.remove(records[2]["id"]);m.ensure();self.assertEqual(len(m.shards),2)
                self.assertEqual(m.shards[-1]["end"],6)
            finally:m.close()

class VaultTests(unittest.TestCase):
    def test_archive_snapshot_offline(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);local=root/"local";nas=root/"nas";local.mkdir();nas.mkdir()
            mem=Memory(local/"atlas.sqlite3");mem.add_note("Titre","Une connaissance distincte.")
            v=Vault(local,mem)
            try:
                v.configure({"enabled":True,"directory":str(nas),"backup_database":True,"budget_gib":1,"max_sources":10000})
                v.trigger();v.worker.join(10)
                self.assertTrue(v.status()["result"]["ok"],v.status())
                cat=json.loads((nas/"AtlasVault/catalog.json").read_text())
                self.assertEqual(len(cat["notes"]),1);key=cat["notes"][0]["sha256"]
                self.assertTrue((nas/"AtlasVault/objects"/key[:2]/(key+".json")).is_file())
                # closing() : « with sqlite3.connect » ne ferme pas la connexion, et Windows refuse
                # ensuite de renommer un dossier contenant un fichier encore ouvert.
                with closing(sqlite3.connect(nas/"AtlasVault/latest.sqlite3")) as c:self.assertEqual(c.execute("select count(*) from notes").fetchone()[0],1)
                v.trigger();v.worker.join(10);self.assertEqual(v.status()["result"]["new_objects"],0)
                nas.rename(root/"disconnected");v.trigger();v.worker.join(10);self.assertFalse(v.status()["result"]["ok"])
                self.assertTrue(mem.retrieve("connaissance"))
            finally:v.close()

class BackendTests(unittest.TestCase):
    def test_local_openai_compatible(self):
        from http.server import BaseHTTPRequestHandler,HTTPServer
        import threading
        from atlas.local_backend import configure
        from atlas.brain import AtlasBrain
        class H(BaseHTTPRequestHandler):
            def log_message(self,*a):pass
            def output(self,obj):
                b=json.dumps(obj).encode();self.send_response(200);self.send_header("Content-Length",str(len(b)));self.end_headers();self.wfile.write(b)
            def do_GET(self):self.output({"data":[{"id":"test-model"}]})
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]));self.output({"choices":[{"message":{"content":"OK"},"finish_reason":"stop"}],"usage":{"completion_tokens":2}})
        with tempfile.TemporaryDirectory() as d,HTTPServer(("127.0.0.1",0),H) as srv:
            t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
            try:
                configure(d,{"port":srv.server_port});b=AtlasBrain(d)
                self.assertEqual(b.resolve("auto")[0],"atlas-ext:test-model")
                self.assertEqual(b.chat("atlas-ext:test-model",[{"role":"user","content":"test"}]),"OK")
            finally:srv.shutdown();t.join()

class AdditionalTests(unittest.TestCase):
    def test_restore_vault(self):
        from atlas.vault import restore_documents
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);nas=root/"nas";nas.mkdir();m=Memory(root/"original.sqlite3");m.add_note("Test","Donnée archivée riche.")
            v=Vault(root,m)
            try:
                v.configure({"enabled":True,"location_kind":"nas","directory":str(nas)})
                v.trigger();v.worker.join(10)
                p=root/"restored.sqlite3";self.assertEqual(restore_documents(nas/"AtlasVault",p),1)
                self.assertEqual(Memory(p).list_notes()[0]["title"],"Test")
                with self.assertRaises(ValueError):restore_documents(nas/"AtlasVault",p)
            finally:v.close()
    def test_parallel_requests(self):
        from atlas.pipeline import Pipeline
        import threading
        p=Pipeline(".",[],manifest=M)
        p.tokenizer=lambda:None
        barrier=threading.Barrier(2)
        def generate(messages,max_new,json_mode):
            barrier.wait(timeout=3)
            return {"answer":messages[0]["content"],"tokens":1}
        p.generate=generate
        r=p.generate_many([{"messages":[{"content":"a"}]},{"messages":[{"content":"b"}]}],2)
        self.assertEqual([x["answer"] for x in r["results"]],["a","b"])
        self.assertGreater(r["aggregate_tokens_per_sec"],0)
