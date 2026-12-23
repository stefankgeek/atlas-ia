import json
import struct
import tempfile
import threading
import unittest
from pathlib import Path
from atlas.pipeline_plan import checkpoint,plan,GIB,public_manifest
from atlas.pipeline import StageService,StageServer,Pipeline,rpc,private_ip
from atlas.worker import setup,server_context
from atlas.pipeline_bridge import Handler,bridge_request,bridge_status

M={"fingerprint":"f"*64,"revision":"abc","arch":"qwen3_moe","layers":[GIB//2]*6,
   "embedding":GIB//4,"head":GIB//4,"hidden":1,"vocab":10,"head_key":"lm_head.weight","tensors":{}}
def node(name,free):return {"name":name,"free_gib":free,"device":"cpu","dtypes":["fp32","bf16"]}
class PlanTests(unittest.TestCase):
    def test_partition(self):
        p=plan(M,[node("Petit",5),node("Grand",10)])
        self.assertEqual(p[0]["start"],0);self.assertEqual(p[-1]["end"],6)
        self.assertEqual(p[0]["end"],p[1]["start"])
        self.assertLess(p[0]["end"]-p[0]["start"],p[1]["end"]-p[1]["start"])
        self.assertTrue(all(x["weight_gib"]<=x["budget_gib"] for x in p))
    def test_impossible(self):
        with self.assertRaises(ValueError):plan(M,[node("a",2),node("b",2)])
    def test_train_reserve(self):
        self.assertTrue(plan(M,[node("a",6),node("b",7)]))
        with self.assertRaises(ValueError):plan(M,[node("a",6),node("b",7)],training=True)
    def test_private(self):
        self.assertTrue(private_ip("100.64.1.2"));self.assertFalse(private_ip("8.8.8.8"))
        self.assertFalse(private_ip("example.com"))
    def test_checkpoint_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);cfg={"model_type":"qwen3","num_hidden_layers":2,"hidden_size":1,"vocab_size":1,"tie_word_embeddings":True}
            (p/"config.json").write_text(json.dumps(cfg));(p/"atlas_prepared.json").write_text('{"revision":"abc"}')
            header={k:{"dtype":"F32","shape":[1],"data_offsets":[i*4,i*4+4]} for i,k in enumerate(["model.embed_tokens.weight","model.norm.weight","model.layers.0.x","model.layers.1.x"])}
            h=json.dumps(header).encode();blob=struct.pack("<Q",len(h))+h+b"\0"*16
            f=p/"model.safetensors";f.write_bytes(blob);one=checkpoint(p)
            self.assertEqual(one["layers"],[1,1]);self.assertEqual(one["head"],2)
            f.write_bytes(blob[:-1]+b"x");self.assertNotEqual(one["fingerprint"],checkpoint(p)["fingerprint"])
            f.write_bytes(blob[:-1])
            with self.assertRaises(ValueError):checkpoint(p)

class ToyStage:
    """Réseau scalaire réel en deux parties; gradients analytiques, sans Torch."""
    def __init__(self,base,m,a,b,device,dtype,training):
        self.first=a==0;self.last=b==len(m["layers"]);self.w=2. if self.first else 3.
    def forward(self,data):
        self.x=float(data["ids"][0] if self.first else data["activation"])
        y=self.x*self.w
        if not self.last:return {"activation":y}
        if data["mode"]=="infer":return {"token":y}
        e=y-data["labels"][0]
        self.grad=e*self.x
        return {"loss":e*e/2,"gradient":e*self.w}
    def backward(self,data):
        self.grad=data["gradient"]*self.x
        return {"gradient":data["gradient"]*self.w}
    def step(self):self.w-=.1*self.grad

class TLSTests(unittest.TestCase):
    def setUp(self):
        try:import cryptography
        except ImportError:self.skipTest("cryptography absent")
        self.tmp=tempfile.TemporaryDirectory();self.servers=[];self.nodes=[];self.services=[]
        for i in range(2):
            ident,crt,key=setup(Path(self.tmp.name)/str(i))
            svc=StageService("", "cpu",manifest=M,factory=ToyStage,probe=lambda:node("pc",20))
            srv=StageServer(("127.0.0.1",0),svc,ident,server_context(crt,key))
            t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
            self.servers.append((srv,t));self.services.append(svc)
            self.nodes.append({**ident,"host":"127.0.0.1","port":srv.server_port})
    def tearDown(self):
        if hasattr(self,"servers"):
            for s,t in self.servers:s.shutdown();s.server_close();t.join()
            self.tmp.cleanup()
    def test_actual_tls_train(self):
        p=Pipeline(".",self.nodes,training=True,manifest=M)
        with p:
            self.assertEqual(p.pass_once([1])["token"],6)
            self.assertEqual(p.pass_once([1],"train",[4])["loss"],2)
            self.assertAlmostEqual(self.services[0].stage.w,1.4)
            self.assertAlmostEqual(self.services[1].stage.w,2.6)
            self.assertAlmostEqual(p.pass_once([1])["token"],3.64)
        self.assertTrue(all(s.session is None for s in self.services))
    def test_bad_fingerprint_and_secret(self):
        with self.assertRaisesRegex(RuntimeError,"Empreinte"):rpc({**self.nodes[0],"fingerprint":"0"*64},"health")
        with self.assertRaisesRegex(RuntimeError,"Non autorisé"):rpc({**self.nodes[0],"token":"a"*45},"health")
    def test_session_lock(self):
        with Pipeline(".",self.nodes,manifest=M) as p:
            with self.assertRaisesRegex(RuntimeError,"Session"):rpc(self.nodes[0],"release",{"session":"0"*48})
            with self.assertRaisesRegex(ValueError,"réservé"):Pipeline(".",self.nodes,manifest=M).planning()
    def test_cleanup_after_forward_failure(self):
        p=Pipeline(".",self.nodes,manifest=M)
        with self.assertRaises(Exception):
            with p:p.pass_once([])
        self.assertTrue(all(s.session is None for s in self.services))
    def test_manifest_mismatch(self):
        with self.assertRaisesRegex(ValueError,"différent"):Pipeline(".",self.nodes,manifest={**M,"fingerprint":"z"*64}).planning()

if __name__=="__main__":unittest.main()

class BridgeTests(unittest.TestCase):
    def test_reads_whole_request_before_answering(self):
        """Répondre avant d'avoir lu le corps fait couper la connexion : sous Windows, la réponse peut être perdue."""
        import socket
        from http.server import ThreadingHTTPServer
        with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
            server.token="x"*40
            t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
            try:
                with socket.create_connection(("127.0.0.1",server.server_port)) as c:
                    c.sendall(f"POST /ping HTTP/1.1\r\nHost: 127.0.0.1:{server.server_port}\r\nAuthorization: Bearer {server.token}\r\nContent-Length: 2\r\n\r\n".encode())
                    c.settimeout(.3)
                    with self.assertRaises(TimeoutError):c.recv(100)
                    c.settimeout(5);c.sendall(b"{}")
                    self.assertIn(b"200",c.recv(100))
            finally:server.shutdown();t.join()
    def test_integration_brain(self):
        from http.server import ThreadingHTTPServer
        from types import SimpleNamespace
        from atlas.brain import AtlasBrain
        class Toy:
            shards=[{},{}]
            def generate(self,messages,max_new,json_mode):return {"answer":"réponse répartie","tokens":3,"tokens_per_sec":2.5}
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
                server.token="x"*40;server.pipe=Toy();server.name="atlas-shared:moe";server.failed=False;server.lock=threading.Lock()
                (root/"pipeline_bridge.json").write_text(json.dumps({"port":server.server_port,"token":server.token}))
                t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
                try:
                    self.assertEqual(bridge_status(root)["name"],"atlas-shared:moe")
                    brain=AtlasBrain(root)
                    self.assertIn("atlas-shared:moe",brain.tags())
                    self.assertEqual(brain.resolve("auto")[0],"atlas-shared:moe")
                    self.assertEqual(brain.chat("atlas-shared:moe",[{"role":"user","content":"Bonjour"}]),"réponse répartie")
                    self.assertEqual(brain.last_metrics["tokens_per_sec"],2.5)
                finally:server.shutdown();t.join()
