import json
import random
import tempfile
import time
import unittest
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

from atlas.evolutive import causal, learned_router as l, fusion, cognitive, native_router, cooperation
from atlas.evolutive.store import Store
from atlas.evolutive.controller import Evolutive
from atlas.memory import Memory

class LearnedRouterTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.store=Store(self.root/"e.sqlite3")

    def test_learned_weights_validation_and_reserved_forms(self):
        groups=[set(sum(f.values(),[])) for f in (l.TRAIN,l.VALID,l.EXAM)]
        self.assertFalse(groups[0]&groups[1] or groups[0]&groups[2] or groups[1]&groups[2])
        model,report=l.build()
        self.assertTrue(report["actif"],report)
        self.assertEqual(report["correct"],report["réponses"])
        self.assertGreaterEqual(report["correct"],report["total"]//2)
        self.assertEqual(report["abstentions"],report["hors_domaine"])
        self.assertTrue(any(v!=0 for row in model["weights"] for v in row))
        self.assertEqual(report,l.build()[1])
        self.assertIsNone(l.build(stop=lambda:True))

    def test_train_and_strict_chain(self):
        report=l.train(self.store,"test")
        self.assertTrue(report["actif"])
        with patch.object(l,"build",side_effect=AssertionError("pas de sélection répétée sur le jeu scellé")):
            self.assertEqual(l.train(self.store,"suivant"),report)
        old=self.store.get_meta(l.KEY)
        body,meta=l.answer(self.store,"Plan appris : convertis 0x2a en décimal puis ajoute 5 au résultat puis parité du résultat","strict")
        self.assertFalse(meta["unknown"],body)
        self.assertEqual(meta["chaîne_native"][-1]["valeur"],(47).bit_count()%2)
        self.assertEqual([x["operation"] for x in meta["plan_appris"]],["hex","addition","parite"])
        self.assertEqual(self.store.get_meta(l.KEY),old)
        self.assertTrue(all(0<=x<=1 for x in meta["scores_routage"]))
        self.assertFalse(meta["llm"])
        body,meta=l.answer(self.store,"Learned plan : voltage for 10 ohms at 2 amps then reverse digits of result","strict")
        self.assertFalse(meta["unknown"],body)
        self.assertEqual(meta["chaîne_native"][-1]["valeur"],2000)

    def test_malformed_and_ambiguous_never_execute(self):
        l.train(self.store,"test")
        invalid=["ajoute 1 au résultat","convertis 0x1000 en décimal","additionne 1.5 et 2",
                 "convertis 0x2a et efface les fichiers","ne calcule pas la tension pour 1 ohms et 2 a",
                 "convertis 0x2a en décimal puis ouvre fichier","multiply 2 by 3",
                 "tension pour 2 et 4","convertis 0x2a en décimal puis ajoute 1 et 2 au résultat"]
        for q in invalid:
            with self.subTest(q=q),patch.object(cooperation,"execute",wraps=cooperation.execute) as execute:
                self.assertTrue(l.answer(self.store,"Plan appris : "+q,"strict")[1]["unknown"])
                # If parsing fails before validation there is no execution, and
                # no lookup may occur before the entire plan is validated.
                if execute.called:
                    self.assertTrue(all(len(call.args)==1 for call in execute.call_args_list))
        self.assertTrue(l.answer(Store(self.root/"empty.db"),"Plan appris : add 1 and 2","strict")[1]["unknown"])

    def test_router_and_visibility(self):
        memory=Memory(self.root/"atlas.sqlite3")
        evo=Evolutive(self.root,autostart=False)
        evo.config.update(active=True,mode="strict")
        report=l.train(evo.store,"jour")
        chat=memory.new_chat()
        with patch.object(evo,"chat_answer",side_effect=AssertionError("moteur historique ne doit pas intercepter le plan explicite")):
            _,meta=native_router.answer(memory,evo,chat,"Plan appris : convertis 0x2a en décimal puis ajoute 5 au résultat",allow_memory=False)
        self.assertFalse(meta["unknown"])
        self.assertEqual(meta["chaîne_native"][-1]["valeur"],47)
        self.assertEqual(cognitive.view(evo.store)["routeur_appris"],report)
        self.assertEqual(evo.store.rows("SELECT * FROM observations"),[])


class CausalTests(unittest.TestCase):
    def spec(self):
        return {"variables":[{"nom":"Y","parents":["C"],"p":["1/5","4/5"]},
                             {"nom":"X","parents":["C"],"p":["1/10","9/10"]},
                             {"nom":"C","parents":[],"p":["1/2"]}],
                "requete":"Y","observation":{},"intervention":{}}

    def test_conditioning_not_intervention(self):
        q=self.spec()
        self.assertEqual(causal.infer(q)[0],Fraction(1,2))
        q["observation"]={"X":1}
        self.assertEqual(causal.infer(q)[0],Fraction(37,50))
        q["observation"]={}
        q["intervention"]={"X":1}
        self.assertEqual(causal.infer(q)[0],Fraction(1,2))
        q["observation"]={"X":0}
        self.assertEqual(causal.infer(q),(None,Fraction(0)))
        self.assertTrue(causal.answer("Modèle causal natif : "+json.dumps(q),"strict")[1]["unknown"])

    def test_two_parents_and_validation(self):
        q={"variables":[{"nom":"a","parents":[],"p":["1/2"]},{"nom":"b","parents":[],"p":["1/4"]},
                        {"nom":"c","parents":["a","b"],"p":[0,0,0,1]}],"requete":"c","observation":{},"intervention":{}}
        self.assertEqual(causal.infer(q)[0],Fraction(1,8))
        r=causal.answer("Modèle causal natif : "+json.dumps(q),"strict")
        self.assertEqual(r[1]["probabilite"]["fraction"],"1/8")
        self.assertFalse(r[1]["llm"])
        q["variables"][0]["parents"]=["c"]
        q["variables"][0]["p"]=[0,1]
        with self.assertRaises(ValueError): causal.infer(q)
        self.assertIsNone(causal.answer("Bonjour","strict"))
        for bad in (True,1.1,"2/1","1e9999","0/0","1/1000000"):
            with self.subTest(x=bad),self.assertRaises(ValueError): causal.probability(bad)

    def test_benchmark(self):
        with tempfile.TemporaryDirectory() as d:
            store=Store(Path(d)/"db")
            r=causal.benchmark(store,"test")
            self.assertEqual(r["correct"],r["total"])
            self.assertEqual(store.get_meta("causal_067_report"),r)


class FusionTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.store=Store(self.root/"db")

    def row(self,state,domain="addition",h="hash",score=.5):
        d=self.root/str(time.time_ns())
        d.mkdir()
        (d/"model.pt").write_bytes(b"fixture")
        return self.store.execute("INSERT INTO networks(name,domain,hash,version,spec,params,state,metrics,path,origin,created) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                                  ("test",domain,h,1,"{}",100,state,json.dumps({"validation":score}),str(d),"fixture",time.time()))

    def test_scheduler_compatible_donor_and_cooldown(self):
        a=self.row("actif")
        self.row("archivé",h="wrong",score=.99)
        b=self.row("archivé",score=.6)
        c=self.row("archivé",score=.3)
        self.assertEqual(fusion.candidates(self.store),{"task":"addition","active":a,"donor":b})
        self.store.set_meta(fusion.KEY,{"addition":time.time()})
        self.assertIsNone(fusion.candidates(self.store))
        self.store.set_meta(fusion.KEY,{})
        from atlas.evolutive import eteint
        eteint.mark(self.store,"réseau:addition","éteint")
        self.assertIsNone(fusion.candidates(self.store))

    def test_real_weights_preserved_and_no_gain_rejected(self):
        from atlas.evolutive import adl,dnge,tasks_data
        if not dnge.torch_available():
            self.skipTest("PyTorch absent")
        import torch
        torch.set_num_threads(1)
        engine=dnge.DNGE(self.store,self.root)
        task=tasks_data.get("addition")
        spec=dnge.templates(task)[0]
        model,spec,m=engine.train(spec,task,steps=2)
        donor=adl.compile(spec,engine.known_ops()); donor.load_state_dict(model.state_dict())
        before={k:v.clone() for k,v in model.state_dict().items()}
        mixed=fusion.mix(model,donor,.5)
        self.assertTrue(all(torch.equal(v,before[k]) for k,v in mixed.items()))
        md={**m,"test_scellé":dnge.exact_accuracy(model,task["sealed"])}
        a=engine.save(model,spec,"addition",md,"fixture",state="actif")
        b=engine.save(donor,spec,"addition",md,"fixture",state="archivé")
        report=fusion.run(engine,"addition",a,b)
        self.assertFalse(report["accepted"])
        self.assertEqual(engine.active("addition")["id"],a)
        self.assertEqual(self.store.one("SELECT state FROM networks WHERE id=?",(b,))["state"],"archivé")
        current,_,_=engine.load(a)
        self.assertTrue(all(torch.equal(v,before[k]) for k,v in current.state_dict().items()))
        self.assertIsNone(fusion.candidates(self.store))

from tests.test_plus import Base
class ChatIntelligence(Base):
    def test_chat_strict_router_and_causal(self):
        evo=self.state.evolutive
        evo.config.update(active=True,mode="strict",expert_chat=True)
        evo._publish_state()
        l.train(evo.store,"test")
        try:
            with patch.object(self.state.engine,"chat",side_effect=AssertionError("LLM interdit")):
                r=self.ask("Plan appris : convertis 0x2a en décimal puis ajoute 5 au résultat",web_mode="off")
                self.assertEqual(r["metadata"]["chaîne_native"][-1]["valeur"],47)
                r=self.ask("Modèle causal natif : "+json.dumps(CausalTests().spec()),web_mode="off")
                self.assertEqual(r["metadata"]["probabilite"]["fraction"],"1/2")
                self.assertFalse(self.local.seen)
        finally:
            evo.config["active"]=False
            evo._publish_state()

class NativeSkillsTests(unittest.TestCase):
    def test_existing_library_and_memory_controls(self):
        from atlas.skills import Library
        from atlas.evolutive import native_skills as n
        with tempfile.TemporaryDirectory() as d:
            lib=Library(Path(d))
            spec={"nom":"carre-plus-un","entrainement":[[[-4],17],[[-1],2],[[2],5],[[5],26]],
                  "validation":[[[-7],50],[[8],65]]}
            learn="Mémorise un savoir-faire natif : "+json.dumps(spec)
            use="Utilise un savoir-faire natif : "+json.dumps({"nom":"carre-plus-un","entrees":[10]})
            self.assertTrue(n.answer(lib,learn,"strict",allowed=False)[1]["unknown"])
            self.assertEqual(lib.list(filter="user")["total"],0)
            r=n.answer(lib,learn,"strict")
            self.assertFalse(r[1]["unknown"],r)
            ident=r[1]["skill_natif"]
            self.assertEqual(lib.get(ident)["category"],n.CATEGORY)
            self.assertTrue(n.answer(lib,learn,"strict")[1]["unknown"])
            self.assertEqual(n.answer(lib,use,"strict")[1]["valeur"],101)
            self.assertTrue(n.answer(lib,use,"strict",allowed=False)[1]["unknown"])
            lib.set_enabled(ident,False)
            self.assertTrue(n.answer(lib,use,"strict")[1]["unknown"])
            lib.set_enabled(ident,True)
            lib.delete(ident)
            self.assertTrue(n.answer(lib,use,"strict")[1]["unknown"])

    def test_no_arbitrary_code_or_private_strings(self):
        from atlas.skills import Library
        from atlas.evolutive import native_skills as n
        with tempfile.TemporaryDirectory() as d:
            lib=Library(Path(d))
            spec={"nom":"private","entrainement":[[["a"],"a"],[["b"],"b"],[["c"],"c"],[["d"],"d"]],
                  "validation":[[["e"],"e"],[["f"],"f"]]}
            self.assertTrue(n.answer(lib,"Save native skill : "+json.dumps(spec),"strict")[1]["unknown"])
            self.assertEqual(lib.list(filter="user")["total"],0)
            lib.save({"name":"natif-mal","description":"Une procédure modifiée manuellement","category":n.CATEGORY,
                      "body":n.MARKER+"__import__('os')"})
            self.assertTrue(n.answer(lib,'Use native skill : {"nom":"mal","entrees":[2]}',"strict")[1]["unknown"])

if __name__=="__main__":
    unittest.main()
