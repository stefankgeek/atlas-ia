import base64
import hashlib
import io
import importlib.util
import json
import tempfile
import threading
import time
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from atlas.resources import model_profile,select_installed,generation_metrics,recommend
from atlas.sandbox import command,prepare_status,SandboxError,run_tests,RUNTIMES
from atlas.studio import Studio,parse_files,safe_path
from atlas.learner import Learner,validate
from atlas.memory import Memory
from atlas.web import host_allowed,fetch,WebError
from atlas.cluster import Cluster,validate_node,call
from atlas.worker import setup,WorkerServer,server_context


def wait_for(predicate,timeout=8):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        if predicate():return
        time.sleep(.025)
    raise AssertionError("Délai du test dépassé")


class ResourcesTests(unittest.TestCase):
    def test_auto_profile(self):
        items=[{"name":"qwen2.5:3b","size":1900000000},{"name":"qwen3:30b","size":19000000000}]
        low={"ram":8,"ram_free":6,"gpu":[]}
        high={"ram":64,"ram_free":48,"gpu":[{"vram":32,"free":30}]}
        self.assertEqual(select_installed(items,low)[0],"qwen2.5:3b")
        self.assertEqual(select_installed(items,high)[0],"qwen3:30b")
        self.assertGreater(model_profile(high,19)["ctx"],model_profile(low,1.9)["ctx"])
        self.assertEqual(recommend(high),"qwen3:30b")
    def test_metrics_actual(self):
        m=generation_metrics({"eval_count":50,"eval_duration":2000000000,"prompt_eval_count":80,
                            "prompt_eval_duration":400000000,"total_duration":3000000000,"load_duration":600000000},"model")
        self.assertEqual(m["tokens_per_sec"],25)
        self.assertEqual(m["prompt_tokens_per_sec"],200)
        self.assertEqual(m["total_sec"],3)
        self.assertIsNone(generation_metrics({},"model")["tokens_per_sec"])


class SandboxTests(unittest.TestCase):
    def test_command_is_restricted(self):
        cmd=command("docker","python","project","atlas-test-123")
        for value in ("--network=none","--read-only","--cap-drop=ALL","--user=65534:65534",
                      "--pull=never","--pids-limit=64","--security-opt=no-new-privileges:true"):
            self.assertIn(value,cmd)
        self.assertTrue(any("target=/workspace,readonly" in x for x in cmd))
        self.assertNotIn("--privileged",cmd)
    @patch("atlas.sandbox.local_docker",side_effect=SandboxError("absent"))
    def test_no_host_execution_fallback(self,m):
        self.assertFalse(prepare_status("python")["available"])
        with self.assertRaises(SandboxError):run_tests("python",".")
    @patch("atlas.sandbox.capture")
    @patch("atlas.sandbox.docker_exe",return_value="docker")
    def test_remote_docker_refused(self,exe,capture):
        from atlas.sandbox import local_docker
        capture.return_value="tcp://192.168.1.1:2375"
        with self.assertRaises(SandboxError):local_docker()
    def test_runtime_contracts(self):
        self.assertGreaterEqual(len(RUNTIMES),9)
        for k,r in RUNTIMES.items():
            self.assertNotEqual(r["source"],r["test"])
            self.assertTrue(r["command"])


class FakeEngine:
    def __init__(self):self.calls=[];self.last_metrics={"tokens_per_sec":20}
    def resolve(self,requested,ctx=0,pred=0):return "fake-local",8192,2048,{"fit":True,"ctx":8192}
    def refresh_hardware(self):return {"ram":16,"ram_free":10,"cores":8}
    def status(self):return {"connected":True,"models":["fake-local"],"hardware":{"ram":16,"gpu":[]},"metrics":self.last_metrics}
    def chat(self,model,messages,**kwargs):
        self.calls.append(messages)
        if kwargs.get("json_mode"):
            prompt=messages[-1]["content"]
            if "Écris UNIQUEMENT" in prompt:
                return json.dumps({"files":{"test_solution.py":"import unittest\nfrom solution import add\nclass Test(unittest.TestCase):\n def test_add(self): self.assertEqual(add(2,2),4)\n"}})
            correct="AssertionError" in prompt
            return json.dumps({"files":{"solution.py":"def add(a,b): return a+b" if correct else "def add(a,b): return 0"}})
        return "Conseil indépendant"


class StudioTests(unittest.TestCase):
    def test_validate_paths(self):
        for name in ("../secret.txt","C:/secret.txt","/etc/passwd","a\\b","CON.txt",".hidden","a/../b","test_solution.py/../../a"):
            with self.assertRaises(ValueError,msg=name):safe_path(name)
        self.assertEqual(safe_path("lib/util.py"),"lib/util.py")
        with self.assertRaises(ValueError):parse_files(json.dumps({"files":{"solution.py":"x","test_solution.py":"x"}}),"solution.py",("test_solution.py",))
    @patch("atlas.studio.prepare_status",return_value={"available":True,"images":{"python":True}})
    @patch("atlas.studio.run_tests")
    def test_generate_repair_and_export(self,runner,prep):
        testdata=[]
        def execute(runtime,root,**kw):
            testdata.append((Path(root)/"test_solution.py").read_text())
            code=(Path(root)/"solution.py").read_text()
            success="a+b" in code
            return {"passed":success,"exit_code":0 if success else 1,"log":"OK" if success else "AssertionError: 0 != 4",
                    "reason":"","seconds":.01,"image":"fake"}
        runner.side_effect=execute
        with tempfile.TemporaryDirectory() as d:
            engine=FakeEngine();cluster=Cluster(d);mem=Memory(Path(d)/"db");mem.add_note("Fonction add","La fonction add additionne deux nombres.");studio=Studio(d,engine,cluster,threading.Lock(),mem)
            jid=studio.start({"spec":"Créer une fonction add","runtime":"python","attempts":3})
            wait_for(lambda:studio.active is None)
            r=studio.get(jid)
            self.assertEqual(r["state"],"passed",r)
            self.assertEqual(len(r["attempts"]),2)
            self.assertTrue(r["knowledge"])
            self.assertIn("La fonction add",engine.calls[0][-1]["content"])
            self.assertEqual(testdata[0],testdata[1])
            self.assertEqual(studio.file(jid,"solution.py"),"def add(a,b): return a+b")
            with zipfile.ZipFile(io.BytesIO(base64.b64decode(studio.export(jid)))) as z:
                self.assertIn("projet/solution.py",z.namelist());self.assertIsNone(z.testzip())
                self.assertEqual(json.loads(z.read("rapport_atlas.json"))["state"],"passed")
    @patch("atlas.studio.prepare_status",return_value={"available":True,"images":{"python":True}})
    @patch("atlas.studio.run_tests")
    def test_reprise_copie_garde_tests_et_original(self,runner,prep):
        snapshots=[]
        def execute(runtime,root,**kw):
            snapshots.append((Path(root,"test_solution.py").read_text(),Path(root,"solution.py").read_text()))
            ok="a+b" in snapshots[-1][1]
            return {"passed":ok,"exit_code":0 if ok else 1,"log":"OK" if ok else "AssertionError","reason":"","seconds":.01}
        runner.side_effect=execute
        with tempfile.TemporaryDirectory() as d:
            engine=FakeEngine();studio=Studio(d,engine,Cluster(d),threading.Lock())
            first=studio.start({"spec":"Créer une fonction add","runtime":"python","attempts":1})
            wait_for(lambda:studio.active is None)
            self.assertEqual(studio.get(first)["state"],"failed")
            old=studio.get(first)
            j=studio.retry(first,attempts=2)
            wait_for(lambda:studio.active is None)
            r=studio.get(j)
            self.assertEqual(r["state"],"passed",r)
            self.assertEqual(r["resumed_from"],first)
            self.assertEqual(snapshots[0],snapshots[1])
            self.assertEqual(snapshots[0][0],snapshots[2][0])
            self.assertEqual(studio.get(first),old)
            self.assertEqual(studio.file(first,"solution.py"),"def add(a,b): return 0")

    @patch("atlas.studio.prepare_status",return_value={"available":True,"images":{"python":True}})
    @patch("atlas.studio.run_tests",return_value={"passed":True,"exit_code":0,"log":"OK","reason":"","seconds":.1})
    def test_user_source_and_tests(self,runner,prep):
        with tempfile.TemporaryDirectory() as d:
            engine=FakeEngine();studio=Studio(d,engine,Cluster(d),threading.Lock())
            jid=studio.start({"spec":"Corriger add","runtime":"python","source_override":"def add(x,y): return x+y","test_override":"tests fixes"})
            wait_for(lambda:studio.active is None)
            self.assertEqual(studio.get(jid)["state"],"passed")
            self.assertEqual(engine.calls,[])
            self.assertTrue(studio.get(jid)["user_tests"])
    @patch("atlas.studio.prepare_status",return_value={"available":False,"images":{},"message":"Docker absent"})
    def test_no_docker_no_generation(self,prep):
        with tempfile.TemporaryDirectory() as d:
            e=FakeEngine();studio=Studio(d,e,Cluster(d),threading.Lock())
            with self.assertRaises(SandboxError):studio.start({"spec":"test","runtime":"python"})
            self.assertEqual(e.calls,[])


class LearningTests(unittest.TestCase):
    def test_domain_allowlist(self):
        self.assertTrue(host_allowed("https://docs.python.org/3/library",["docs.python.org"]))
        self.assertFalse(host_allowed("https://docs.python.org.evil.test/",["docs.python.org"]))
        self.assertFalse(host_allowed("http://docs.python.org/",["docs.python.org"]))
        with self.assertRaises(WebError):fetch("https://example.net",allowed_hosts=["docs.python.org"])
        with self.assertRaises(ValueError):validate({"topics":["user@example.com"],"domains":["docs.python.org"],"enabled":True})
    @patch("atlas.learner.search")
    @patch("atlas.learner.read_page")
    def test_automatic_cycle_dedup_and_memory(self,read,search):
        search.return_value=[{"url":"https://docs.python.org/page"},{"url":"https://evil.test/page"}]
        read.return_value={"url":"https://docs.python.org/page","title":"Python","text":"Les fonctions Python utilisent des paramètres et renvoient des résultats."}
        with tempfile.TemporaryDirectory() as d:
            mem=Memory(Path(d)/"db");l=Learner(d,mem)
            try:
                l.configure({"topics":["Python"],"domains":["docs.python.org"],"interval_minutes":15,"pages_per_cycle":2,"enabled":True})
                l.trigger();wait_for(lambda:not l.status()["running"])
                self.assertEqual(l.status()["last_result"]["added"],1)
                self.assertEqual(mem.learned_stats(),1)
                self.assertEqual(read.call_count,1)
                self.assertTrue(mem.retrieve("Python fonctions"))
                l.trigger();wait_for(lambda:not l.status()["running"])
                self.assertEqual(l.status()["last_result"]["duplicate"],1)
                self.assertEqual(mem.learned_stats(),1)
                read.return_value={**read.return_value,"text":"Python nouvelle documentation"}
                l.trigger();wait_for(lambda:not l.status()["running"])
                self.assertEqual(l.status()["last_result"]["updated"],1)
                self.assertEqual(mem.learned_stats(),1)
            finally:l.close()
    def test_persistence(self):
        with tempfile.TemporaryDirectory() as d:
            mem=Memory(Path(d)/"db")
            l=Learner(d,mem);l.configure({"topics":["Python"],"domains":["docs.python.org"],"enabled":True});l.close()
            l2=Learner(d,mem)
            try:self.assertTrue(l2.status()["enabled"])
            finally:l2.close()


@unittest.skipUnless(importlib.util.find_spec("cryptography"),"cryptography non installée")
class TLSTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.identity,crt,key=setup(Path(self.tmp.name)/"worker")
        self.engine=FakeEngine()
        self.srv=WorkerServer(("127.0.0.1",0),self.engine,self.identity,server_context(crt,key))
        self.thread=threading.Thread(target=self.srv.serve_forever,daemon=True);self.thread.start()
        self.data={"url":f"https://127.0.0.1:{self.srv.server_port}","name":"PC test",**self.identity}
        self.data["name"]="PC test"
    def test_une_seule_identite_meme_demandee_ensemble(self):
        """v0.63.2 : la porte du mini-datacenter et la sonnette la demandent au même instant au premier démarrage."""
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(6) as pool:
            made=list(pool.map(lambda _:setup(Path(self.tmp.name)/"neuf"),range(6)))
        self.assertEqual(len({x[0]["fingerprint"] for x in made}),1)
        server_context(*made[0][1:])                  # la clé va bien avec le certificat

    def tearDown(self):
        self.srv.shutdown();self.srv.server_close();self.thread.join();self.tmp.cleanup()
    def test_real_https_auth_and_inference(self):
        cluster=Cluster(Path(self.tmp.name)/"master")
        result=cluster.add(self.data)
        self.assertEqual(result["id"],self.identity["id"])
        self.assertNotIn("token",cluster.list()[0])
        self.assertTrue(cluster.health()[0]["online"])
        reply=cluster.consult("Propose un test")[0]
        self.assertTrue(reply["ok"])
        self.assertEqual(reply["answer"],"Conseil indépendant")
        self.assertEqual(len(self.engine.calls),1)
        self.assertEqual(Cluster(Path(self.tmp.name)/"master").list()[0]["id"],self.identity["id"])
    def test_training_opt_in_over_https(self):
        # v0.10.0 : sans --allow-training, le nœud refuse ; avec, le maître voit son état et peut lancer un cycle.
        node=validate_node(self.data)
        with self.assertRaises(RuntimeError):call(node,"/train/status")
        with self.assertRaises(RuntimeError):call(node,"/train",{"job":"x"})
        class FakeTrainer:
            def __init__(self):self.started=None
            def busy(self):return False
            def status(self):return {"enabled":True,"state":"idle","prepared":{"mini":"a"*40}}
            def start(self,data):self.started=data;return {"state":"running"}
            def cancel(self):return {"ok":True}
            def result(self,data):return {"job":data["job"]}
            def cleanup(self,data):return {"ok":True}
        self.srv.trainer=FakeTrainer()
        cluster=Cluster(Path(self.tmp.name)/"master");cluster.add(self.data)
        st=cluster.training_nodes()[0]
        self.assertTrue(st["online"]);self.assertEqual(st["prepared"],{"mini":"a"*40})
        self.assertEqual(call(node,"/train",{"job":"b"*32})["state"],"running")
        self.assertEqual(self.srv.trainer.started["job"],"b"*32)
        self.assertTrue(call(node,"/health")["training"])
    def test_bad_secret_and_fingerprint(self):
        node=validate_node(self.data)
        with self.assertRaises(RuntimeError):call({**node,"token":"a"*42},"/health")
        with self.assertRaises(RuntimeError):call({**node,"fingerprint":"0"*64},"/health")
        self.assertFalse(self.engine.calls)

if __name__=="__main__":unittest.main()
