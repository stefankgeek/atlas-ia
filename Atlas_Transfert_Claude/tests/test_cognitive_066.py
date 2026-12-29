import random
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas.evolutive import cognitive, consolidation, curriculum, exercises, inventer, machines, technical
from atlas.evolutive.acee import ACEE
from atlas.evolutive.store import Store


class CognitiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name)/"evolutive"/"evolutive.sqlite3")
        self.acee = ACEE(self.store, None)

    def test_native_technical(self):
        for question, answer in [
            ("Durée du transfert de 900 Mo à 30 Mo/s", "30 secondes"),
            ("Stockage de 120 fichiers de 5 Mo", "600 Mo"),
            ("Énergie de 50 W pendant 10 secondes", "500 joules"),
            ("Tension de 220 ohms avec 20 mA", "4400 mV"),
        ]:
            r = self.acee.solve(question)
            self.assertIn(answer,r["text"])
            self.assertEqual(r["domain"],technical.DOMAIN)
        self.assertIsNone(technical.solve("Durée du transfert de 5 Mo à 0 Mo/s"))
        self.assertIsNone(technical.solve("Durée du transfert de 5 Mo à 2 Mo/s"))
        self.assertIsNone(technical.solve("Stockage de 120 fichiers de 5 Mo; import os"))
        for level in range(1,6):
            sealed, hashes, _ = exercises.sealed(technical.DOMAIN,level)
            for x in sealed:
                self.assertEqual(str(technical.solve(x["question"])[0]),x["answer"])
            self.assertFalse(hashes & {exercises.digest(x["question"]) for x in exercises.training(technical.DOMAIN,level,30,random.Random(1))})

    def test_revision_and_regression(self):
        domain = technical.DOMAIN
        self.acee.evaluate(domain)
        self.assertEqual(self.acee.competence(domain)["level"],2)
        self.store.execute("UPDATE events SET ts=? WHERE message='Examen autonome terminé'",(time.time()-consolidation.INTERVAL-2,))
        due = consolidation.due(self.store)
        self.assertEqual(due["level"],1)
        original = self.acee.competence(domain)
        self.assertEqual(self.acee.next_study()["level"],1)
        with patch.object(self.acee,"solve",return_value={"value":None,"confidence":0,"duration":0}):
            result = consolidation.review(self.acee, domain, 1)
        self.assertEqual(result["correct"],0)
        self.assertEqual(self.acee.competence(domain),original)
        self.assertEqual(len(consolidation.regressions(self.store,domain)),1)
        self.assertIsNone(consolidation.due(self.store))
        self.acee._set_competence(domain,"compétence autonome validée",5,"test")
        self.assertIsNone(self.acee.answer_for_chat("Stockage de 2 fichiers de 3 Mo"))
        result = consolidation.review(self.acee,domain,1)
        self.assertEqual(result["accuracy"],1)
        self.assertFalse(consolidation.regressions(self.store,domain))

    def test_cognitive_links_and_deleted(self):
        self.store.execute("INSERT INTO networks(name,domain,hash,version,spec,params,state,metrics,path,origin,created) VALUES(?,?,?,?,?,?,?,?,?,?,?)",("x","inv-stockage-1","x",1,"{}",1,"actif",'{"test_scellé":0.92}',"none","local",time.time()))
        row = next(r for r in cognitive.view(self.store)["matières"] if r["matière"] == "stockage")
        self.assertEqual(row["dnge"][0]["score"],.92)
        self.assertEqual(row["sources"],0)
        from atlas.evolutive import eteint
        eteint.mark(self.store,"réseau:inv-stockage-1","éteint")
        row = next(r for r in cognitive.view(self.store)["matières"] if r["matière"] == "stockage")
        self.assertEqual(row["dnge"],[])
        self.assertIn("stockage",curriculum.web_topics("Dimensionnement du stockage",""))

    def test_native_preference_with_validated_domain(self):
        from atlas.evolutive.controller import Evolutive
        evo = Evolutive(Path(self.tmp.name),autostart=False)
        evo.config.update(active=True,mode="évolution")
        acee=evo.acee()
        question="Stockage de 2 fichiers de 3 Mo"
        self.assertIsNone(evo.chat_answer(question,prefer_native=True))
        acee._set_competence(technical.DOMAIN,"compétence autonome validée",5,"test")
        self.assertIsNone(evo.chat_answer(question))
        reply=evo.chat_answer(question,prefer_native=True)
        self.assertIn("6 Mo",reply[0])
        self.assertIs(reply[1]["llm"],False)
        self.assertIsNone(evo.chat_answer("Une question ouverte ?",prefer_native=True))

    def test_chat_usage_excludes_private_and_counts_abstention(self):
        from atlas.memory import Memory
        memory=Memory(Path(self.tmp.name)/"atlas.sqlite3")
        with memory.connect() as c:
            c.execute("INSERT INTO chats(id,title,updated) VALUES(1,'ok',0),(2,'excluded',0)")
            for chat,meta in [(1,'{"llm":false}'),(1,'{"llm":false,"unknown":true}'),(1,'{"llm":true}'),(1,'{}'),(2,'{"llm":false}')]:
                c.execute("INSERT INTO messages(chat,role,content,metadata) VALUES(?,'assistant','privé',?)",(chat,meta))
        self.assertEqual(cognitive.chat_usage(memory,[2]),{"natif":1,"inconnu_natif":1,"llm":1,"non_classe":1})
        self.assertEqual(curriculum.topics("Stockage de 2 fichiers de 3 Mo"),["stockage"])

    def test_families_independent(self):
        for matter in ("transfert","stockage","tension"):
            task = inventer.build(matter,1)
            parts = [{bytes(x) for x,_ in task[k]} for k in ("train","valid","sealed")]
            self.assertTrue(all(parts))
            self.assertFalse(parts[0]&parts[1] or parts[0]&parts[2] or parts[1]&parts[2])

    def test_composed_skill_generated_and_native(self):
        from atlas.evolutive import recipes
        name="mixstockagextransfert"
        result=recipes.solve("PROC mixstockagextransfert : 24,5,10")
        self.assertEqual(result,(12000,"ms"))
        self.assertEqual(self.acee.solve("PROC mixstockagextransfert : 24,5,10")["value"],12000)
        self.assertIsNone(recipes.solve("PROC mixstockagextransfert : 24,5,0"))
        self.assertIsNone(recipes.solve("PROC mixstockagextransfert : 24,5,10; import os"))
        self.assertIsNone(recipes.solve("PROC mixunknown : 1,2,3"))
        for name in recipes.CHAINS:
            for i in range(10):
                question, answer=recipes.make(name,random.Random(i),1)
                self.assertEqual(recipes.solve(question)[0],answer)
            task=inventer.build(name,1)
            parts=[{bytes(x) for x,_ in task[k]} for k in ("train","valid","sealed")]
            self.assertTrue(all(parts))
            self.assertFalse(parts[0]&parts[1] or parts[0]&parts[2] or parts[1]&parts[2])
        for name in ("stockage","transfert"):
            inventer.register(self.store,name,1,"test")
        row=inventer.next_one(self.store,lambda _:1.0)
        self.assertEqual(row["matière"],"mixstockagextransfert")
        self.assertTrue(inventer.register(self.store,row["matière"],1,"test"))
        self.assertTrue(any(x["matière"]==row["matière"] for x in cognitive.view(self.store)["matières"]))

    def test_source_reference_and_same_source_not_confirmation(self):
        from atlas.memory import Memory
        from atlas.evolutive.cogmem import CognitiveMemory
        memory=Memory(self.store.path.parent.parent/"atlas.sqlite3")
        ident=memory.add_note("Dimensionnement du stockage","Dimensionnement du stockage","savoir-faire")
        evidence=curriculum.web_evidence(self.store)
        self.assertEqual(len(evidence["stockage"]),1)
        self.assertEqual(evidence["stockage"][0]["preuve"],"thème détecté")
        with memory.connect() as c:
            c.execute("UPDATE notes SET off=1")
        self.assertNotIn("stockage",curriculum.web_evidence(self.store))
        mem=CognitiveMemory(self.store)
        f=mem.add_fact("vaut","toto","2",.5,"source1")["id"]
        for _ in range(12):
            mem.add_fact("vaut","toto","2",.5,"source1")
        row=self.store.one("SELECT confidence,validations FROM facts WHERE id=?",(f,))
        self.assertEqual(row,{"confidence":.5,"validations":0})
        mem.add_fact("vaut","toto","2",.5,"source2")
        self.assertEqual(self.store.one("SELECT validations FROM facts WHERE id=?",(f,))["validations"],1)

    def test_amd_sensors_missing_and_measured(self):
        from atlas.evolutive.sensors import _amd,GIB
        root=Path(self.tmp.name)/"drm"
        dev=root/"card0"/"device"
        h=dev/"hwmon"/"hwmon0"; h.mkdir(parents=True)
        for file,value in [(dev/"vendor","0x1002"),(dev/"mem_info_vram_total",str(8*GIB)),(h/"temp1_input","63000"),(h/"power1_average","42000000")]:
            file.write_text(value)
        row=_amd(root)[0]
        self.assertEqual(row["vram_total_gib"],8)
        self.assertEqual(row["temperature_c"],63)
        self.assertEqual(row["power_w"],42)
        self.assertIsNone(row["utilization_pct"])

    def test_research_local_mutation_memory(self):
        from atlas.evolutive.anre import ANRE,MUTATIONS
        a=ANRE(self.store,None)
        op=MUTATIONS[0]
        for _ in range(10):
            a._bump(op,True,"stockage")
            a._bump(op,False,"tension")
        self.assertEqual(a.task_stats["stockage"][op],[10,10])
        self.assertEqual(a.task_stats["tension"][op],[0,10])
        self.store.set_meta("anre_mutations_par_tâche",a.task_stats)
        self.assertEqual(ANRE(self.store,None).task_stats,a.task_stats)

    def test_native_benchmark_separate_from_training(self):
        from atlas.evolutive import benchmark,recipes
        for level in range(1,6):
            _,sealed,_=exercises.sealed(recipes.DOMAIN,level)
            held=benchmark.hashes(level)
            self.assertFalse(sealed&held)
            train={exercises.digest(x["question"]) for x in exercises.training(recipes.DOMAIN,level,100,random.Random(1))}
            self.assertFalse(train&benchmark.all_hashes())
        result=benchmark.run(self.acee,"2026-12-29")
        self.assertEqual(result["correct"],result["total"])
        self.assertEqual(result["total"],50)
        self.assertEqual(self.store.get_meta("benchmark_natif"),result)

    def test_measured_machine_cost(self):
        for _ in range(3):
            machines.record(self.store,"chat",{"predict":32},"a",2)
            machines.record(self.store,"chat",{"predict":32},"b",20)
        machines.record(self.store,"chat",{"predict":32},"c",1)
        table = machines.measured_table(self.store)
        effort = machines.effort("chat",{"predict":32})
        self.assertEqual(machines.handicap(table,"a","chat",effort),0)
        self.assertGreater(machines.handicap(table,"b","chat",effort),0)
        self.assertNotIn("c",table)


if __name__ == "__main__":
    unittest.main()
