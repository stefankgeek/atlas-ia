import io
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch,MagicMock

from atlas.brain_config import BRAINS,training_profile,recommended_brain,recommend_training,prepared_base,base_folder
from atlas.experience import Experience,split_for,decision,BENCH,MIN_TRAIN,MIN_VALID
from atlas.neural_runtime import encode_example
from atlas.brain import AtlasBrain
from atlas.evolution import Evolution
from atlas.memory import Memory

def wait_for(predicate,timeout=10):
    until=time.monotonic()+timeout
    while time.monotonic()<until:
        if predicate():return
        time.sleep(.025)
    raise AssertionError("Délai dépassé")


def prepare_fake(root,key="mini"):
    p=base_folder(root,key);p.mkdir(parents=True,exist_ok=True)
    (p/"config.json").write_text(json.dumps({"model_type":BRAINS[key]["arch"]}))
    (p/"tokenizer_config.json").write_text("{}")
    (p/"model.safetensors").write_bytes(b"mock")
    (p/"atlas_prepared.json").write_text(json.dumps({"repo":BRAINS[key]["repo"],"revision":"a"*40}))
    return p


class ProfileTests(unittest.TestCase):
    def test_inference_profile(self):
        low={"ram":8,"ram_free":5,"gpu":[]}
        high={"ram":64,"ram_free":48,"gpu":[{"vram":32,"free":30}]}
        self.assertNotEqual(recommended_brain(low),"moe")
        self.assertEqual(recommended_brain(high),"moe")
        self.assertTrue(BRAINS["moe"]["moe"])
        self.assertFalse(BRAINS["light"]["moe"])
    def test_training_profile(self):
        self.assertIsNone(recommend_training({"ram":32,"gpu":[]}))
        hw={"ram":96,"ram_free":50,"gpu":[{"index":2,"vram":48,"free":46}]}
        self.assertEqual(recommend_training(hw),"moe")
        p=training_profile(hw,"moe",100)
        self.assertTrue(p["eligible"]);self.assertEqual(p["gpu_index"],2)
        self.assertFalse(training_profile(hw,"moe",1)["eligible"])
    def test_checkpoint_verification(self):
        with tempfile.TemporaryDirectory() as d:
            p=prepare_fake(d,"moe")
            self.assertTrue(prepared_base(d,"moe"))
            (p/"config.json").write_text('{"model_type":"qwen3"}')
            self.assertFalse(prepared_base(d,"moe"))


class ExperienceTests(unittest.TestCase):
    def test_dedup_and_memory(self):
        with tempfile.TemporaryDirectory() as d:
            m=Memory(Path(d)/"db");e=Experience(m)
            first=e.add("Fonction addition personnalisée","La bonne réponse est 42.")
            second=e.add(" fonction ADDITION personnalisée ","La réponse corrigée est 43.")
            self.assertEqual(first["key"],second["key"])
            self.assertEqual(first["split"],second["split"])
            self.assertEqual(e.stats()["total"],1)
            self.assertIn("43",m.retrieve("addition personnalisée")[0]["text"])
            self.assertEqual(len(m.list_notes()),1)
            e.delete(first["key"])
            self.assertEqual(e.stats()["total"],0);self.assertEqual(m.list_notes(),[])
    def test_fixed_split_and_restricted_bench(self):
        with tempfile.TemporaryDirectory() as d:
            e=Experience(Memory(Path(d)/"db"))
            with self.assertRaises(ValueError):e.add(*BENCH[0])
            for i in range(60):e.add("Question vérifiée numéro "+str(i),"Réponse "+str(i))
            snap=e.snapshot()
            self.assertEqual(len(snap["train"])+len(snap["valid"]),60)
            self.assertTrue(e.stats()["ready"])
            self.assertFalse({x["key"] for x in snap["train"]}&{x["key"] for x in snap["valid"]})
            self.assertEqual(snap["digest"],e.snapshot()["digest"])
    def test_gate(self):
        b={"loss":1.0,"regression":[True]*8,"validation_count":8}
        c={**b,"loss":.9}
        self.assertTrue(decision(b,c)["accepted"])
        self.assertFalse(decision(b,{**c,"regression":[False]+[True]*7})["accepted"])
        self.assertFalse(decision(b,{**c,"loss":.999})["accepted"])
        self.assertFalse(decision(b,{**c,"validation_count":4})["accepted"])
    def test_training_label_mask(self):
        class Tokenizer:
            eos_token_id=99
            def apply_chat_template(self,*a,**kw):return "prompt"
            def encode(self,text,**kw):return [1,2,3] if text=="prompt" else [5,6]
        ids,labels=encode_example(Tokenizer(),{"question":"Q","answer":"A"},20)
        self.assertEqual(ids,[1,2,3,5,6,99])
        self.assertEqual(labels,[-100,-100,-100,5,6,99])
        self.assertIsNone(encode_example(Tokenizer(),{"question":"Q","answer":"A"},5))


class AliasTests(unittest.TestCase):
    def test_install_true_moe(self):
        with tempfile.TemporaryDirectory() as d:
            with patch("atlas.ollama.hardware",return_value={"ram":64,"ram_free":50,"gpu":[]}):
                e=AtlasBrain(d)
            calls=[]
            def request(path,payload=None,timeout=None):
                calls.append((path,payload))
                if path=="/api/create":return io.BytesIO(b'{"status":"success"}')
                if path=="/api/show":return io.BytesIO(b'{"model_info":{"general.architecture":"qwen3moe"}}')
                if path=="/api/chat":return io.BytesIO(b'{"message":{"content":"bonjour"}}')
                raise AssertionError(path)
            def installed():return [{"name":"qwen3:30b"}]+([{"name":"atlas-moe:30b"}] if any(p=="/api/create" for p,_ in calls) else [])
            with patch("atlas.brain.request",side_effect=request),patch("atlas.ollama.request",side_effect=request),patch.object(e,"installed_ollama",side_effect=installed):
                e.run_job({"kind":"atlas","key":"moe","name":"atlas-moe:30b"})
            self.assertEqual(calls[0][1]["from"],"qwen3:30b")
            self.assertEqual(calls[0][1]["model"],"atlas-moe:30b")
            self.assertIn("MoE véritable",e.download["text"])
    def test_wrong_architecture_detected(self):
        with tempfile.TemporaryDirectory() as d:
            with patch("atlas.ollama.hardware",return_value={"ram":64,"ram_free":50,"gpu":[]}):
                e=AtlasBrain(d)
            with patch("atlas.brain.request",return_value=io.BytesIO(b'{"model_info":{"general.architecture":"qwen3"}}')):
                self.assertFalse(e.verify_alias("atlas-moe:30b","moe"))


class FakeEngine:
    def __init__(self):
        self.download={"active":False};self.last_activity=time.monotonic();self.unloaded=0
    def refresh_hardware(self,force=False):
        return {"ram":64,"ram_free":48,"gpu":[{"index":0,"vram":24,"free":23}]}
    def unload(self):self.unloaded+=1


class EvolutionTests(unittest.TestCase):
    def run_cycle(self,loss):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);m=Memory(root/"db");engine=FakeEngine();e=Evolution(root,m,engine,threading.Lock())
            try:
                prepare_fake(e.root,"mini");fake_py=root/"python";fake_py.write_text("")
                i=0
                while not e.experience.stats()["ready"]:
                    e.add_feedback("Question approuvée "+str(i),"Réponse "+str(i));i+=1
                e.configure({"base":"mini","enabled":False,"auto_activate":True,"steps":10})
                def launch(args,**kw):
                    spec=json.loads(Path(args[-1]).read_text())
                    folder=Path(spec["job"]);adapter=folder/"adapter";adapter.mkdir()
                    (adapter/"adapter_model.safetensors").write_bytes(b"simulated")
                    (adapter/"adapter_config.json").write_text("{}")
                    report={"base":spec["base"],"base_revision":spec["base_revision"],"parent":spec["parent"],"digest":spec["digest"],
                            "baseline":{"loss":1.0,"regression":[True]*8,"validation_count":5},
                            "candidate":{"loss":loss,"regression":[True]*8,"validation_count":5}}
                    (folder/"neural_report.json").write_text(json.dumps(report))
                    proc=MagicMock();proc.poll.return_value=0;proc.returncode=0;return proc
                with patch("atlas.evolution.neural_python",return_value=fake_py),patch("atlas.evolution.free_disk",return_value=100),patch("atlas.evolution.power_on_ac",return_value=True),patch("atlas.evolution.subprocess.Popen",side_effect=launch):
                    rid=e.start();wait_for(lambda:e.running is None)
                    r=e._report(rid)
                    if loss<.98:
                        self.assertEqual(r["state"],"accepted",r)
                        self.assertEqual(e.active_info()["id"],rid)
                        self.assertIn("atlas-dense:rev-",e.active_info()["name"])
                        e.activate(None);self.assertIsNone(e.active_info())
                    else:
                        self.assertEqual(r["state"],"rejected",r)
                        self.assertIsNone(e.active_info())
                        with self.assertRaises(ValueError):e.activate(rid)
                    with self.assertRaises(ValueError):e.start()
                    self.assertFalse((e._folder(rid)/"training_spec.json").exists())
            finally:e.close()
    def test_candidate_accepted_and_rollback(self):self.run_cycle(.9)
    def test_candidate_rejected(self):self.run_cycle(1.02)
    def test_hardware_and_data_gate(self):
        with tempfile.TemporaryDirectory() as d:
            m=Memory(Path(d)/"db");e=Evolution(d,m,FakeEngine(),threading.Lock())
            try:
                with self.assertRaises(ValueError):e.start()
                self.assertIsNone(e.running)
            finally:e.close()

if __name__=="__main__":unittest.main()
