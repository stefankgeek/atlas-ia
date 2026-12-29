import json
import random
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas.evolutive import cooperation as c, tasks_data, expertise, native_router, cognitive
from atlas.evolutive.controller import Evolutive
from atlas.evolutive.store import Store
from atlas.memory import Memory
from atlas.parc import apprentissage as a, appareil

class CooperationTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.store=Store(self.root/"evo.sqlite3")

    def test_composition_and_language(self):
        for text in ("Convertis 0x2A en décimal puis ajoute 5","Convert 0x2a to decimal then add 5"):
            body,meta=c.answer(self.store,text,"strict")
            self.assertFalse(meta["unknown"])
            self.assertEqual(meta["chaîne_native"][-1]["valeur"],47)
            self.assertEqual(meta["experts_distincts"],0)
            self.assertFalse(meta["llm"])
        plan=[{"operation":"hex","arguments":["0xA"]},{"operation":"addition","arguments":["$1",3]},
              {"operation":"parite","arguments":["$2"]}]
        self.assertEqual(c.execute(plan)[-1]["valeur"],1)

    def test_invalid_no_consultation(self):
        bad=[[], [{"operation":"exec","arguments":[]}],
            [{"operation":"addition","arguments":["$2",1]}],
            [{"operation":"ohm","arguments":[1,True]}],
            [{"operation":"addition","arguments":[1,2]}, {"operation":"parite","arguments":["$3"]}]]
        with patch.object(expertise,"answer") as expert:
            for p in bad:
                with self.assertRaises(ValueError):
                    c.execute(p,self.store)
            expert.assert_not_called()
        self.assertTrue(c.answer(self.store,"Chaîne native : {}", "strict")[1]["unknown"])

    def test_cache_uses_distinct_verified_networks(self):
        self.store.set_meta("evo_state",{"active":True,"mode":"strict","expert_chat":True})
        # Fixtures, pas de calcul neuronal : exerce le chemin SQLite réel et
        # la revalidation exacte de deux publications distinctes.
        for domain,question in [("hexadécimal","convertis 0x2a en décimal"),("addition","42+5")]:
            path=self.root/domain
            path.mkdir()
            (path/"model.pt").write_bytes(b"fixture")
            nid=self.store.execute("INSERT INTO networks(name,domain,hash,version,spec,params,state,metrics,path,origin,created) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (domain,domain,"x",1,"{}",100,"actif",json.dumps({"test_scellé":.95}),str(path),"test",time.time()))
            _,key,digits,_=expertise.request(question)
            self.store.execute("INSERT INTO expert_publications(network,fingerprint,tested,correct,seconds,created) VALUES(?,?,?,?,?,?)",
                (nid,expertise.fingerprint({"path":str(path)}),1,1,0,time.time()))
            self.store.execute("INSERT INTO expert_answers(network,input,digits) VALUES(?,?,?)",(nid,key,digits))
        _,meta=c.answer(self.store,"Convertis 0x2a en décimal puis ajoute 5","strict")
        self.assertEqual(meta["experts_distincts"],2)
        self.assertEqual(self.store.rows("SELECT * FROM expert_usage"),[])
        self.store.execute("UPDATE expert_answers SET digits='999'")
        _,meta=c.answer(self.store,"Convertis 0x2a en décimal puis ajoute 5","strict")
        self.assertEqual(meta["experts_distincts"],0)
        self.assertEqual(meta["chaîne_native"][-1]["valeur"],47)

    def test_project_multifiles_real_process(self):
        spec={"etapes":[{"map":"x*2"},{"reduce":"sum"}],"validation":[[[],0],[[1],2],[[2,3],10]]}
        files,rep=c.project(spec)
        self.assertTrue(rep["validé"])
        for name,code in files.items():
            (self.root/name).write_text(code,encoding="utf-8")
        # -I exclut le dossier du script de sys.path ; bootstrap fixe,
        # uniquement pour tester ces fichiers générés, pas du code arbitraire.
        cmd=[sys.executable,"-I","-S","-c","import sys,runpy; sys.path.insert(0,'.'); runpy.run_path('main.py',run_name='__main__')"]
        proc=subprocess.run(cmd,cwd=self.root,input="[9,3]",text=True,capture_output=True,timeout=10)
        self.assertEqual(proc.returncode,0,proc.stderr)
        self.assertEqual(json.loads(proc.stdout),24)
        proc=subprocess.run([sys.executable,"-I","-S","-c","import sys,runpy;sys.path.insert(0,'.');runpy.run_path('test_traitement.py',run_name='__main__')"],cwd=self.root,capture_output=True,text=True,timeout=10)
        self.assertEqual(proc.returncode,0,proc.stderr)
        spec["validation"][0][1]=1
        self.assertIsNone(c.project(spec)[0])

    def test_inductive_project_and_external_exam(self):
        spec={"entrainement":[[[-4],17],[[-1],2],[[2],5],[[5],26]],
              "validation":[[[-7],50],[[8],65]]}
        files,rep=c.project(spec)
        self.assertTrue(rep["validé"])
        ns={}
        exec(compile(files["traitement.py"],"traitement.py","exec"),ns)
        self.assertEqual(ns["traiter"]([10]),101)
        rows=[{"etapes":[{"operation":"addition","arguments":[i,3]}],"attendu":i+3} for i in range(3)]
        rows[1]["attendu"]=0
        with patch.object(c.synthesis,"search",side_effect=AssertionError("aucun apprentissage")):
            r=c.answer(self.store,"Examen externe natif : "+json.dumps(rows),"strict")
        self.assertEqual(r[1]["examen_externe"]["correct"],2)
        self.assertTrue(r[1]["unknown"])
        self.assertIsNone(self.store.get_meta(c.KEY))
        self.assertTrue(c.answer(self.store,"Examen externe natif : "+json.dumps([rows[0]]*3),"strict")[1]["unknown"])

    def test_benchmark_and_router(self):
        memory=Memory(self.root/"atlas.sqlite3")
        evo=Evolutive(self.root,autostart=False)
        evo.config.update(active=True,mode="strict")
        chat=memory.new_chat()
        with patch.object(evo,"chat_answer",side_effect=AssertionError("ACEE ne doit pas intercepter")):
            r=native_router.answer(memory,evo,chat,"Convertis 0x2A en décimal puis ajoute 5",False)
        self.assertIn("47",r[0])
        b=c.benchmark(evo.store,"test")
        self.assertEqual(b["correct"],b["total"])
        self.assertGreater(b["total"],40)
        self.assertEqual(b["abstentions"],b["hors_domaine"])
        self.assertEqual(cognitive.view(evo.store)["coopération_native"],b)
        self.assertTrue(native_router.answer(memory,evo,chat,"Bilan autonomie native",False)[1]["unknown"])
        self.assertIsNone(c.benchmark(evo.store,"interrompu",stop=lambda:True))
        self.assertEqual(evo.store.get_meta(c.KEY),b)

    def test_new_neural_task_disjoint_and_exact(self):
        task=tasks_data.get("parité-hex-somme")
        keys=[{bytes(x) for x,_ in task[k]} for k in ("train","valid","sealed")]
        self.assertEqual(sum(map(len,keys)),4096)
        self.assertEqual(len(set.union(*keys)),4096)
        for part in ("train","valid","sealed"):
            for x,y in task[part]:
                left,right=bytes(x).decode().split("+")
                self.assertEqual(len(x),task["length"])
                self.assertEqual(y,[bin(int(left,16)+int(right,16)).count("1")%2])

    def test_acee_curriculum_and_metacognition(self):
        from atlas.evolutive import acee, exercises
        brain=acee.ACEE(self.store)
        for level in range(1,4):
            training=exercises.training(c.DOMAIN,level,30,random.Random(42))
            sealed,hashes,_=exercises.sealed(c.DOMAIN,level)
            self.assertFalse(hashes & {exercises.digest(r["question"]) for r in training})
            self.assertTrue(all(str(brain.solve(r["question"])["value"])==r["answer"] for r in sealed))
            report=brain.study(c.DOMAIN,n=20)
            self.assertEqual(report["correct"],20)
            result=brain.evaluate(c.DOMAIN)
            self.assertEqual(result["correct"],50)
        self.assertTrue(brain.answer_for_chat("Convertis 0x2a en décimal puis ajoute 5"))
        evidence=next(r for r in brain.metacognition()["domaines"] if r["domaine"]==c.DOMAIN)
        self.assertTrue(evidence["sait"])
        self.assertIsNotNone(evidence["calibration"])

    def test_real_encoder_transfer_when_torch_available(self):
        from atlas.evolutive import dnge
        if not dnge.torch_available():
            self.skipTest("PyTorch absent")
        import torch
        torch.set_num_threads(1)
        engine=dnge.DNGE(self.store,self.root)
        task=tasks_data.get("hexadécimal")
        spec=dnge.templates(task)[0]
        model,spec,m=engine.train(spec,task,steps=2)
        # Fixture de seuil pour tester l'amorce, pas une mesure de maîtrise.
        m["test_scellé"]=.95
        source=engine.save(model,spec,"hexadécimal",m,"test",state="actif")
        dest=tasks_data.get("parité-hex-somme")
        dspec=dnge.templates(dest)[0]
        transferred,nid=engine.transfer_encoder(dest["name"],dspec)
        self.assertEqual(nid,source)
        key="body.0.e.weight"
        self.assertTrue(torch.equal(model.state_dict()[key],transferred.state_dict()[key]))
        before=model.state_dict()[key].clone()
        engine.train(dspec,dest,steps=2,model=transferred)
        donor,_,_=engine.load(source)
        self.assertTrue(torch.equal(before,donor.state_dict()[key]))
        self.assertNotEqual(model.state_dict()["head.weight"].shape,transferred.state_dict()["head.weight"].shape)
        self.assertIsNone(engine.transfer_encoder("addition",dspec))
        from atlas.evolutive import eteint
        eteint.mark(self.store,"réseau:hexadécimal","éteint")
        self.assertIsNone(engine.transfer_encoder(dest["name"],dspec))

    def test_federated_validation_rollback(self):
        task={"length":1,"positions":1,"classes":2}
        p=a.plan(task,[2],1,"relu",.01,2,1)
        n=appareil.count(p)
        old=[0.0]*n
        x=[1.0]*n
        y=[3.0]*n
        rows=[([1],[1])]
        # Score stub for selection policy, no claim of actual training here.
        with patch.object(appareil,"score",side_effect=lambda p,w,rows:{0.0:.8,1.0:.9,2.0:.1,3.0:.2}[w[0]]):
            self.assertEqual(a.validated_merge(p,old,[(x,1),(y,1)],rows),(x,.9,"individuel"))
            self.assertEqual(a.validated_merge(p,old,[(y,1)],rows),(old,.8,"conservé"))
            self.assertEqual(a.validated_merge(p,old,[(x,1)],rows),(x,.9,"moyenne"))
        with self.assertRaises(ValueError):
            a.validated_merge(p,old,[([float("nan")]*n,1)],rows)


from tests.test_plus import Base

class ChatCooperation(Base):
    def test_strict_chat_and_ephemeral(self):
        evo=self.state.evolutive
        evo.config.update(active=True,mode="strict",expert_chat=True)
        evo._publish_state()
        try:
            with patch.object(self.state.engine,"chat",side_effect=AssertionError("LLM interdit")):
                r=self.ask("Convertis 0x2a en décimal puis ajoute 5",web_mode="off")
                self.assertEqual(r["metadata"]["chaîne_native"][-1]["valeur"],47)
                self.assertFalse(r["metadata"]["llm"])
                brief=self.post("/api/chats/new",{"brief":True})["id"]
                r=self.ask("Chaîne native : [{\"operation\":\"addition\",\"arguments\":[2,3]}]",chat=brief,web_mode="off")
                self.assertEqual(r["metadata"]["chaîne_native"][-1]["valeur"],5)
                r=self.ask("Chaîne native : [{\"operation\":\"exec\",\"arguments\":[]}]",web_mode="off")
                self.assertTrue(r["metadata"]["unknown"])
                self.assertFalse(self.local.seen)
        finally:
            evo.config["active"]=False
            evo._publish_state()

if __name__=="__main__":
    unittest.main()
