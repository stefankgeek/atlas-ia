import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas.evolutive import autonomy_exam, document_synthesis, document_compare, document_question, curriculum, structured_program, usine, synthesis, program_graph, partition, distillation, dnge, adl, tasks_data
from atlas.evolutive.store import Store
from atlas.memory import Memory
from atlas.parc import apprentissage as a, appareil


def graph():
    return {"noeuds":[{"nom":"positifs","source":"entree","etapes":[{"filter":"x>0"}]},
                     {"nom":"total","source":"positifs","etapes":[{"reduce":"sum"}]},
                     {"nom":"nombre","source":"positifs","etapes":[{"reduce":"count"}]}],
            "sortie":["total","nombre"],
            "validation":[[[],{"total":0,"nombre":0}], [[-2,4,0],{"total":4,"nombre":1}],
                          [[3,5],{"total":8,"nombre":2}]]}


class AutonomyTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.store=Store(self.root/"evo.sqlite3")

    def test_synthesis_separate_sources_and_missing_aspect(self):
        memory=Memory(self.root/"atlas.sqlite3")
        id1=memory.add_note("Batterie sécurité","La batterie lithium nécessite une protection thermique pour la sécurité.")
        memory.add_note("Batterie capacité","La batterie lithium possède une capacité mesurée en ampères-heures.")
        memory.add_note("Durée","La batterie plomb a une durée variable.")
        text="Synthèse native : batterie lithium ; sécurité ; capacité ; durée"
        body,meta=document_synthesis.answer(memory,text,"strict")
        self.assertIn("2/3",body)
        self.assertTrue(meta["unknown"])
        self.assertEqual(len(meta["memory"]),2)
        self.assertIn("Aucun extrait",body)
        memory.delete_note(id1)
        self.assertEqual(document_synthesis.answer(memory,text,"strict")[1]["synthèse_native"]["couverts"],1)
        with patch.object(memory,"relevant",side_effect=AssertionError("mémoire privée")):
            self.assertTrue(document_synthesis.answer(memory,text,"strict",False)[1]["unknown"])
        self.assertIsNotNone(document_synthesis.parse("Explain batterie lithium; aspects: sécurité; capacité"))

    def test_document_comparison_reloads_sources_and_context(self):
        memory=Memory(self.root/"atlas.sqlite3")
        memory.add_note("Vitesse SSD","Un disque SSD offre une vitesse de transfert élevée.")
        memory.add_note("Vitesse HDD","Un disque HDD a une vitesse de transfert variable.")
        memory.add_note("Capacité SSD","Un disque SSD a une capacité de stockage donnée.")
        hdd=memory.add_note("Capacité HDD","Un disque HDD a une capacité de stockage donnée.")
        chat=memory.new_chat()
        body,meta=document_compare.answer(memory,chat,"Compare disque SSD et disque HDD sur vitesse de transfert","strict")
        self.assertFalse(meta["unknown"])
        self.assertEqual(meta["comparaison_native"]["documents"],[1,1])
        memory.add_exchange(chat,"compare",body,meta)
        memory.delete_note(hdd)
        _,nextmeta=document_compare.answer(memory,chat,"Et sur capacité de stockage ?","strict")
        self.assertTrue(nextmeta["unknown"])
        self.assertEqual(nextmeta["comparaison_native"]["documents"],[1,0])
        self.assertEqual(nextmeta["comparaison_native"]["aspect"],"capacité de stockage")
        self.assertIsNone(document_compare.answer(memory,memory.new_chat(),"Et sur capacité de stockage ?","strict"))
        self.assertIsNotNone(document_compare.parse("Compare disk SSD with disk HDD regarding speed"))
        with patch.object(memory,"relevant",side_effect=AssertionError("mémoire privée")):
            self.assertTrue(document_compare.answer(memory,chat,"Compare disque SSD et disque HDD sur vitesse","strict",False)[1]["unknown"])
            self.assertIsNone(document_compare.answer(memory,chat,"Et sur capacité de stockage ?","strict",False))

    def test_piecewise_induction_and_unseen_exam(self):
        f=lambda x:x*x if x<0 else x+3
        spec={"entrainement":[[[x],f(x)] for x in (-9,-7,-4,-1,1,3,5,9)],
              "validation":[[[x],f(x)] for x in (-8,-2,2,8)]}
        source,report=synthesis.synthesize(spec)
        self.assertTrue(report["validé"])
        self.assertIn(" if ",source)
        self.assertGreater(report["tentatives_conditionnelles"],0)
        self.assertLessEqual(report["tentatives_conditionnelles"],16000)
        with patch.object(self.store,"set_meta",side_effect=AssertionError("pas d'apprentissage persistant")):
            self.assertEqual(autonomy_exam.solve(self.store,"fonction",{"exemples":spec,"entree":[-6]}),36)
        with self.assertRaises(ValueError):
            autonomy_exam.solve(self.store,"fonction",{"exemples":spec,"entree":[-8]})
        spec["validation"][0][1]=100
        self.assertIsNone(synthesis.synthesize(spec)[0])

    def test_multilingual_document_question_and_grounding(self):
        memory=Memory(self.root/"atlas.sqlite3")
        memory.learn_source({"url":"https://example.org/a","title":"Circuit","text":"A capacitor stores electrical energy. A resistor limits current."})
        memory.add_note("ES","Un condensador almacena energía eléctrica.")
        memory.add_note("DE","Ein Kondensator speichert elektrische Energie.")
        for query,lang in (("What is a capacitor?","en"),("¿Qué es un condensador?","es"),("Was ist ein Kondensator?","de")):
            body,meta=document_question.answer(memory,query,"strict")
            self.assertFalse(meta["unknown"],query)
            self.assertEqual(meta["question_native"]["langue"],lang)
            self.assertFalse(meta["llm"])
        body,meta=document_question.answer(memory,"Question documentée : capacitor electrical energy","strict")
        self.assertIn("A capacitor stores electrical energy.",body)
        self.assertEqual(meta["question_native"]["hôtes_web"],1)
        self.assertTrue(document_question.answer(memory,"Question documentée : capacitor voltage rating","strict")[1]["unknown"])
        with patch.object(memory,"relevant",side_effect=AssertionError("mémoire privée")):
            self.assertTrue(document_question.answer(memory,"What is a capacitor?","strict",False)[1]["unknown"])

    def test_curriculum_rejects_modified_web_body(self):
        root=self.root/"data"
        root.mkdir()
        (root/"evolutive").mkdir()
        mem=Memory(root/"atlas.sqlite3")
        store=Store(root/"evolutive"/"evo.sqlite3")
        mem.learn_source({"url":"https://example.org/a","title":"Cours","text":"La loi d'Ohm décrit une résistance électrique."})
        self.assertIn("electronique",curriculum.web_demands(store))
        with mem.connect() as c:
            c.execute("UPDATE notes SET text=text || ' corrompu' WHERE kind='web automatique'")
        self.assertEqual(curriculum.web_demands(store),{})

    def test_new_native_program_operators(self):
        payload={"etapes":[{"group-count":"type"},{"map":"x['nombre']"},{"sort":"desc"},{"take":2}],
                 "validation":[[[{"type":"a"},{"type":"b"},{"type":"a"}],[2,1]],[[],[]],[[{"type":"Z"}],[1]]]}
        code,report=structured_program.validate(payload)
        self.assertTrue(report["validé"])
        self.assertIn("sorted",code)
        g={"noeuds":[{"nom":"groupes","source":"entree","etapes":[{"group-count":"type"}]},
                     {"nom":"tailles","source":"groupes","etapes":[{"map":"x['nombre']"},{"sort":"desc"}]}],
           "sortie":["tailles"],"validation":[[r,{"tailles":v}] for r,v in payload["validation"]]}
        self.assertTrue(program_graph.validate(g)[1]["validé"])
        with self.assertRaises(ValueError):
            structured_program.interpret(structured_program.plan([{"group-count":"type"}]),[{"type":3}])
        for bad in ({"take":True},{"sort":"arbitrary"},{"group-count":None}):
            with self.assertRaises(ValueError):
                structured_program.plan([bad])

    def test_distributed_alternative_selected_by_validation(self):
        t={"length":1,"positions":1,"classes":2}
        p=a.plan(t,[4],2,"relu",.01,2,1)
        q=a.plan(t,[5],2,"relu",.01,2,1)
        r=a.plan(t,[6],2,"relu",.01,2,1)
        row=lambda plan,score:{"plan":plan,"validation":score,"poids":appareil.start_weights(plan)}
        self.assertEqual(a.alternative_network(row(p,.9),[row(p,1),row(q,.8),row(r,.7)]),row(q,.8))
        self.assertIsNone(a.alternative_network(row(p,.9),[row(p,1),row(q,.7)]))

    def test_distributed_alternative_archived_cpu(self):
        if not dnge.torch_available():
            self.skipTest("PyTorch absent")
        import torch
        torch.set_num_threads(1)
        engine=dnge.DNGE(self.store,self.root)
        # Corpus synthétique distinct : zéro donne toujours la classe 0.
        task={"length":1,"positions":1,"classes":2,
              "valid":[([1],[0]),([2],[0])],"sealed":[([3],[0]),([4],[0])]}
        p=a.plan(task,[4],2,"relu",.01,2,1)
        q=a.plan(task,[6],2,"relu",.01,2,1)
        model,spec=a.to_torch(p,[0.0]*appareil.count(p),engine.known_ops())
        active=engine.save(model,spec,"test-distribue",{"paramètres":adl.count_params(model)},"test",state="actif")
        best={"plan":p,"donneur":{"plan":q,"poids":[0.0]*appareil.count(q),"validation":.8}}
        self.assertIsNone(usine.archive_donor(engine,task,"test-distribue",best,active,[]))
        best["donneur"]["validation"]=1.
        with patch.object(usine,"exact_accuracy",side_effect=[1.,.7]):
            self.assertIsNone(usine.archive_donor(engine,task,"test-distribue",best,active,[]))
        nid=usine.archive_donor(engine,task,"test-distribue",best,active,[])
        self.assertIsNotNone(nid)
        row=self.store.one("SELECT state,metrics FROM networks WHERE id=?",(nid,))
        self.assertEqual(row["state"],"archivé")
        self.assertEqual(json.loads(row["metrics"])["test_scellé"],1.)
        self.assertEqual(engine.active("test-distribue")["id"],active)
        self.assertIsNone(usine.archive_donor(engine,task,"test-distribue",best,active,[]))

    def test_exam_coverage_not_confused_with_correct_rejections(self):
        rows=[{"moteur":"chaîne","entree":[{"operation":"addition","arguments":[i,1]}],"attendu":i+1} for i in range(3)]
        rows.append({"moteur":"langage","entree":"inconnu","attendu":None})
        report=autonomy_exam.evaluate(self.store,rows)
        self.assertEqual(report["moteurs_couverts"],2)
        self.assertEqual(report["réponses_correctes"],3)
        self.assertEqual(report["rejets_corrects"],0)
        self.assertTrue(report["modèle_stable"])
        result=autonomy_exam.solve(self.store,"document",{"question":"What is a capacitor?","extraits":["A capacitor stores energy.","A resistor limits current."]})
        self.assertEqual(result,{"langue":"en","sujet":"capacitor","extraits":["A capacitor stores energy."]})

    def test_graph_independent_branches_and_code(self):
        spec=graph()
        code,report=program_graph.validate(spec)
        self.assertTrue(report["validé"])
        ns={}
        exec(compile(code,"<test>","exec"),ns)
        self.assertEqual(ns["traiter"]([7,-1,1]),{"total":8,"nombre":2})
        spec["validation"][1][1]["total"]=5
        self.assertIsNone(program_graph.validate(spec)[0])
        for bad in ({"nom":"bad","source":"bad","etapes":[{"map":"x"}]},
                    {"nom":"bad","source":"entree","etapes":[{"map":"__import__('os')"}]}):
            spec=graph()
            spec["noeuds"][0]=bad
            with self.assertRaises((ValueError,SyntaxError)):
                program_graph.validate(spec)

    def test_external_exam_counts_unavailable_not_success_and_no_training(self):
        rows=[{"moteur":"chaîne","entree":[{"operation":"addition","arguments":[2,4]}],"attendu":6},
              {"moteur":"langage","entree":"inconnu", "attendu":None},
              {"moteur":"causal","entree":{"variables":[{"nom":"A","parents":[],"p":["1/3"]}],"requete":"A","observation":{},"intervention":{}},"attendu":"1/3"},
              {"moteur":"programme","entree":{k:v for k,v in graph().items() if k!="validation"}|{"entree":[5,-2]},"attendu":{"total":5,"nombre":1}}]
        with patch.object(self.store,"set_meta",side_effect=AssertionError("aucun apprentissage")):
            report=autonomy_exam.evaluate(self.store,rows)
        self.assertEqual(report["correct"],3)
        self.assertEqual(report["moteurs"]["langage"]["indisponibles"],1)
        self.assertEqual(report["moteurs"]["langage"]["abstentions"],0)
        self.assertTrue(autonomy_exam.answer(self.store,"Examen d’autonomie natif : "+json.dumps(rows),"strict")[1]["unknown"])
        with self.assertRaises(ValueError):
            autonomy_exam.evaluate(self.store,[rows[0]]*4)

    def test_robust_federation_preserves_previous(self):
        p=a.plan({"length":1,"positions":1,"classes":2},[2],1,"relu",.01,2,1)
        n=appareil.count(p)
        original=[0.0]*n
        x=[1.0]*n
        y=[2.0]*n
        z=[100.0]*n
        # Policy test: the locally scored median beats the weighted average.
        with patch.object(appareil,"score",side_effect=lambda p,w,rows:{0.:.6,1.:.7,2.:.9,100.:.1}.get(w[0],.2)):
            self.assertEqual(a.validated_merge(p,original,[(x,1),(y,1),(z,500)],[([1],[1])]),(y,.9,"médiane"))
        # No regression even when every candidate is weak.
        with patch.object(appareil,"score",side_effect=lambda p,w,rows:.8 if w==original else .3):
            self.assertEqual(a.validated_merge(p,original,[(x,1),(y,1),(z,500)],[([1],[1])]),(original,.8,"conservé"))

    def test_daily_multiengine_measures_model_availability(self):
        from atlas.evolutive import learned_router
        self.assertEqual(autonomy_exam.daily(self.store,"test")["correct"],6)
        learned_router.train(self.store,"test")
        report=autonomy_exam.daily(self.store,"test")
        self.assertEqual(report["correct"],8)
        self.assertEqual(report["moteurs"]["langage"]["abstentions"],1)
        self.assertEqual(report["provenance"],"contrôle interne synthétique, non indépendant")

    def test_federated_small_step_recovery(self):
        p=a.plan({"length":1,"positions":1,"classes":2},[2],1,"relu",.01,2,1)
        n=appareil.count(p)
        original=[0.0]*n
        proposals=[([2.0]*n,1),([6.0]*n,1)]
        with patch.object(appareil,"score",side_effect=lambda p,w,rows:{0.:.6,1.:.9,2.:.4,3.:.5,4.:.3,6.:.2}.get(w[0],0.)):
            self.assertEqual(a.validated_merge(p,original,proposals,[([1],[1])]),([1.0]*n,.9,"pas fédéré 0.25"))
        self.assertEqual(original,[0.0]*n)

    def test_federated_real_cpu_validation(self):
        p=a.plan({"length":1,"positions":1,"classes":2},[4],2,"relu",.01,2,1)
        previous=appareil.start_weights(p)
        n=appareil.count(p)
        rows=[([1],[0]),([2],[1]),([3],[0]),([4],[1])]
        proposals=[([w+.02 for w in previous],2),([w-.02 for w in previous],2),([100.0]*n,100)]
        result,score,method=a.validated_merge(p,previous,proposals,rows)
        self.assertTrue(a.valid_weights(result,n))
        self.assertEqual(score,appareil.score(p,result,rows))
        self.assertGreaterEqual(score,appareil.score(p,previous,rows))

    def test_distillation_policy(self):
        self.assertTrue(distillation.improves(.5,.6,.7))
        for scores in ((.5,.7,.7),(.7,.5,.6),(.2,.3,float("nan")),(.2,.3,1.1)):
            self.assertFalse(distillation.improves(*scores))

    def test_distillation_real_cpu(self):
        if not dnge.torch_available():
            self.skipTest("PyTorch absent")
        import torch
        torch.set_num_threads(1)
        engine=dnge.DNGE(self.store,self.root)
        task=tasks_data.get("hexadécimal")
        model,spec,m=engine.train(dnge.templates(task)[0],task,steps=2)
        donor,ds,dm=engine.train(dnge.templates(task)[1],task,steps=2)
        active=engine.save(model,spec,"hexadécimal",m,"test",state="actif")
        archived=engine.save(donor,ds,"hexadécimal",dm,"test",state="archivé")
        self.assertEqual(distillation.candidates(self.store),{"task":"hexadécimal","active":active,"donor":archived})
        original=[{k:v.clone() for k,v in net.state_dict().items()} for net in (model,donor)]
        baseline,student=distillation.train_pair(engine,model,donor,spec,task,steps=2)
        for net,weights in zip((model,donor),original):
            self.assertTrue(all(torch.equal(v,net.state_dict()[k]) for k,v in weights.items()))
        self.assertEqual(adl.count_params(student),adl.count_params(model))
        self.assertTrue(any(not torch.equal(v,baseline.state_dict()[k]) for k,v in student.state_dict().items()))
        with patch.object(distillation,"train_pair",return_value=(baseline,student)), patch.object(distillation,"exact_accuracy",side_effect=[.5,.6,.7,.5,.4]):
            result=distillation.run(engine,"hexadécimal",active,archived)
        self.assertFalse(result["accepted"])
        self.assertEqual(engine.active("hexadécimal")["id"],active)
        self.assertIsNone(distillation.candidates(self.store))
        self.store.set_meta(distillation.KEY,{})
        with patch.object(distillation,"train_pair",return_value=(baseline,student)), patch.object(distillation,"exact_accuracy",side_effect=[.5,.6,.7,.5,.8]):
            result=distillation.run(engine,"hexadécimal",active,archived)
        self.assertTrue(result["accepted"])
        self.assertEqual(engine.active("hexadécimal")["id"],result["id"])
        self.assertEqual(self.store.one("SELECT state FROM networks WHERE id=?",(archived,))["state"],"archivé")
        engine.stop_check=lambda: True
        with self.assertRaises(InterruptedError):
            distillation.train_pair(engine,model,donor,spec,task,steps=2)

    def test_compression_selection_policy(self):
        self.assertEqual(distillation.compression_choice(.9,.9,.95),1)
        self.assertEqual(distillation.compression_choice(.9,.9,.9),0)
        self.assertIsNone(distillation.compression_choice(.9,.8,.89))
        self.assertIsNone(distillation.compression_choice(.9,.9,float("nan")))

    def test_compression_cpu_and_sealed_guard(self):
        if not dnge.torch_available():
            self.skipTest("PyTorch absent")
        import torch
        torch.set_num_threads(1)
        engine=dnge.DNGE(self.store,self.root)
        task=tasks_data.get("hexadécimal")
        model,spec,m=engine.train(dnge.templates(task)[0],task,steps=2)
        m.update(test_scellé=1.0,meilleur=1.0)
        ident=engine.save(model,spec,"hexadécimal",m,"test",state="actif")
        self.assertEqual(distillation.compression_candidate(engine,"hexadécimal"),{"task":"hexadécimal","active":ident})
        original={k:v.clone() for k,v in model.state_dict().items()}
        reduced,rs,_=engine.prune(model,spec,keep_ratio=.75)
        control,student=distillation.train_pair(engine,reduced,model,rs,task,steps=2)
        self.assertLess(adl.count_params(student),adl.count_params(model))
        self.assertTrue(all(torch.equal(v,model.state_dict()[k]) for k,v in original.items()))
        for final,accept in ((.99,False),(1.,True)):
            self.store.set_meta(distillation.COMPRESSION_KEY,{})
            with patch.object(distillation,"train_pair",return_value=(control,student)), patch.object(distillation,"exact_accuracy",side_effect=[.8,.8,.9,1.,final]):
                report=distillation.compress(engine,"hexadécimal",ident)
            self.assertEqual(report["accepted"],accept)
            self.assertEqual(engine.active("hexadécimal")["id"],report["id"] if accept else ident)
        self.assertEqual(self.store.one("SELECT state FROM networks WHERE id=?",(ident,))["state"],"archivé")

    def test_partition_changes_only_selected_layer(self):
        if not dnge.torch_available():
            self.skipTest("PyTorch absent")
        import torch
        torch.set_num_threads(1)
        engine=dnge.DNGE(self.store,self.root)
        task=tasks_data.get("hexadécimal")
        model,spec,m=engine.train(dnge.templates(task)[0],task,steps=2)
        parent={k:v.clone() for k,v in model.state_dict().items()}
        candidate,detail=partition.split_train(engine,model,spec,task,steps=2)
        self.assertEqual(adl.count_params(candidate),adl.count_params(model))
        self.assertEqual(sum(detail["exemples"]),len(task["train"]))
        self.assertEqual(len(detail["groupes"]),2)
        changed=[]
        for k,v in candidate.state_dict().items():
            self.assertTrue(torch.equal(parent[k],model.state_dict()[k]))
            if not torch.equal(parent[k],v):
                changed.append(k)
                self.assertIn(k,(detail["couche"]+".weight",detail["couche"]+".bias"))
        self.assertTrue(changed)
        engine.stop_check=lambda:True
        with self.assertRaises(InterruptedError):
            partition.split_train(engine,model,spec,task,steps=2)


from tests.test_plus import Base

class ChatAutonomy(Base):
    def test_multilingual_question_actual_chat(self):
        evo=self.state.evolutive
        evo.config.update(active=True,mode="strict")
        evo._publish_state()
        try:
            self.state.memory.add_note("Circuit","A capacitor stores electrical energy.")
            with patch.object(self.state.engine,"chat",side_effect=AssertionError("LLM interdit")):
                direct=self.ask("Question documentée : capacitor electrical energy",web_mode="off")
                self.assertEqual(direct["metadata"]["question_native"]["langue"],"fr")
                self.assertFalse(direct["metadata"]["unknown"])
                foreign=self.ask("What is a capacitor?",web_mode="off")
                self.assertFalse(foreign["metadata"]["llm"])
                self.assertIn("capacitor",foreign["answer"].lower())
                self.assertFalse(foreign["metadata"]["unknown"])
        finally:
            evo.config.update(active=False,mode="observation")
            evo._publish_state()

    def test_document_comparison_in_actual_chat(self):
        evo=self.state.evolutive
        evo.config.update(active=True,mode="strict")
        evo._publish_state()
        try:
            self.state.memory.add_note("Vitesse SSD","Le disque SSD offre une vitesse élevée.")
            self.state.memory.add_note("Vitesse HDD","Le disque HDD offre une vitesse variable.")
            self.state.memory.add_note("Capacité SSD","Le disque SSD a une capacité donnée.")
            with patch.object(self.state.engine,"chat",side_effect=AssertionError("LLM interdit")):
                chat=self.post("/api/chats/new")["id"]
                first=self.ask("Compare disque SSD et disque HDD sur vitesse",chat=chat,web_mode="off")
                self.assertEqual(first["metadata"]["comparaison_native"]["documents"],[1,1])
                second=self.ask("Et sur capacité ?",chat=chat,web_mode="off")
                self.assertEqual(second["metadata"]["comparaison_native"]["documents"],[1,0])
        finally:
            evo.config.update(active=False,mode="observation")
            evo._publish_state()

    def test_graph_synthesis_and_exam_strict(self):
        evo=self.state.evolutive
        evo.config.update(active=True,mode="strict")
        evo._publish_state()
        try:
            with patch.object(self.state.engine,"chat",side_effect=AssertionError("LLM interdit")):
                r=self.ask("Graphe de programme natif : "+json.dumps(graph()),web_mode="off")
                self.assertEqual(r["metadata"]["graphe_programme"]["correct"],3)
                self.assertFalse(r["metadata"]["llm"])
                brief=self.post("/api/chats/new",{"brief":True})["id"]
                r=self.ask("Synthèse native : batterie lithium ; sécurité",chat=brief,web_mode="off")
                self.assertTrue(r["metadata"]["unknown"])
                self.assertIn("mémoire",r["answer"])
        finally:
            evo.config.update(active=False,mode="observation")
            evo._publish_state()
