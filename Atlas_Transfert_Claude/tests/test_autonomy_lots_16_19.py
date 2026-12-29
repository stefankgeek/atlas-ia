import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from atlas.evolutive import context_learning as c, structured_program as sp, native_router, synthesis
from atlas.evolutive.controller import Evolutive
from atlas.memory import Memory

class AutonomyTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.memory=Memory(self.root/"atlas.sqlite3")
        self.evo=Evolutive(self.root,autostart=False)
        self.evo.config.update(active=True,mode="strict",curriculum_web=True)
        self.chat=self.memory.new_chat()

    def ask(self,text,memory=True,chat=None):
        chat=self.chat if chat is None else chat
        r=native_router.answer(self.memory,self.evo,chat,text,allow_memory=memory)
        self.memory.add_exchange(chat,text,*r)
        return r

    def test_context_document_topic_and_exclusion(self):
        self.memory.learn_source(dict(url="https://example.fr/ram",title="Mémoire vive",text="La mémoire vive stocke les données temporairement."))
        self.memory.learn_source(dict(url="https://example.fr/cpu",title="Processeur",text="Le processeur exécute des instructions."))
        self.assertIn("temporairement",self.ask("Explique la mémoire vive")[0])
        r=self.ask("Même question sur : processeur")
        self.assertIn("exécute",r[0])
        self.assertTrue(r[1]["contexte_natif"])
        self.assertIn("Sujet identifié",self.ask("Qu'as-tu compris de ma demande ?")[0])
        self.assertTrue(self.ask("Même question sur : processeur",memory=False)[1]["unknown"])
        self.assertTrue(self.ask("Qu'as-tu compris ?",chat=self.memory.new_chat())[1]["unknown"])

    def test_correction_learns_from_failure_and_fresh_cases(self):
        p="Apprends une fonction :\n2 -> true\n3 -> false\n-4 -> true\n7 -> false\nVérifie:\n0 -> true\n-9 -> false"
        r=self.ask(p)
        self.assertTrue(r[1]["unknown"])
        self.assertIn("leçon_synthèse",r[1])
        q="Corrige la fonction :\n-7 -> false\n-2 -> true\n1 -> false\n0 -> true\nVérifie:\n-11 -> false\n8 -> true"
        with patch.object(synthesis,"search",wraps=synthesis.search) as search:
            r=self.ask(q)
            self.assertFalse(r[1]["unknown"],r)
            self.assertEqual(r[1]["correction_native"]["contrôles_inédits"],2)
            search.assert_called_once()
            self.assertNotIn([[-11],False],search.call_args.args[0])
        r=self.ask("Vérifie la fonction :\nVérifie:\n-9 -> false\n12 -> true")
        self.assertTrue(r[1]["unknown"])
        self.assertIn("inédits",r[0])
        r=self.ask("Vérifie la fonction :\nVérifie:\n-13 -> false\n12 -> true")
        self.assertFalse(r[1]["unknown"],r)
        self.assertTrue(self.ask(q,memory=False)[1]["unknown"])

    def test_structured_data_cross_domain(self):
        stages=[{"filter":'x["stock"]>0'},{"map":'x["prix"]*x["stock"]'},{"reduce":"sum"}]
        p={"etapes":stages,"validation":[[[],0],[[{"stock":2,"prix":3}],6],[[{"stock":4,"prix":5},{"stock":0,"prix":99}],20]]}
        r=self.ask("Programme natif : "+json.dumps(p),memory=False)
        self.assertFalse(r[1]["unknown"],r)
        self.assertEqual(r[1]["programme_structuré"]["correct"],3)
        source,_=sp.validate(p)
        ns={}; exec(source,ns)
        self.assertEqual(ns["traiter"]([{"stock":11,"prix":13},{"stock":3,"prix":2}]),149)
        rep=sp.benchmark(self.evo.store,"test")
        self.assertEqual(rep["correct"],4)
        self.assertEqual(rep["cas"],12)

    def test_condition_loop_and_independent_cases(self):
        phases=[{"map":"x*2 if x>=0 else 0"},{"filter":"x>3"}]
        p={"etapes":phases,"validation":[[[1,-2,3],[6]],[[4,0],[8]],[[],[]]]}
        source,report=sp.validate(p)
        self.assertTrue(report["validé"])
        ns={}; exec(source,ns)
        self.assertEqual(ns["traiter"]([-5,5,8,2]),[10,16,4])
        p["validation"][0][1]=[7]
        self.assertFalse(sp.validate(p)[1]["validé"])
        self.assertIsNone(sp.validate(p)[0])

    def test_reject_unsafe_expressions_and_malformed_programs(self):
        for expr in ("__import__('os')","x.__class__","open('x')","[a for a in x]","x**1000000","x[0]","(lambda: 1)()"):
            with self.subTest(expr=expr),self.assertRaises(ValueError):
                sp.expression(expr)
        for expr in ("x*1000000","x//0","x+True"):
            p={"etapes":[{"map":expr}],"validation":[[[2],[2]],[[3],[3]],[[4],[4]]]}
            self.assertFalse(sp.validate(p)[1]["validé"])
        self.assertTrue(sp.answer("Programme natif : {}", "strict")[1]["unknown"])
        self.assertFalse(sp.equal(True,1))
        self.assertFalse(sp.equal([True],[1]))
        self.assertFalse(sp.data([1]*65))

    def test_generated_mini_projects_real_python_process(self):
        # Exécuter uniquement des artefacts générés par la grammaire contrôlée
        # dans un dossier temporaire, Python sans site ni PYTHONPATH.
        import subprocess
        import sys
        projects=[
            ([{"map":'x["quantite"]*x["prix"]'},{"reduce":"sum"}],
             [[[],0],[[{"quantite":1,"prix":5}],5],[[{"quantite":3,"prix":2}],6]],
             [{"quantite":7,"prix":8},{"quantite":2,"prix":3}],62),
            ([{"map":"x if x>=0 else 0"},{"reduce":"sum"}],
             [[[],0],[[1,-2,3],4],[[-3,-7],0]],[-1,8,7],15),
            ([{"filter":"len(x)>2"},{"map":"x+x"}],
             [[[],[]],[["abc","x"],["abcabc"]],[["xyz"],["xyzxyz"]]],["à","élan"],["élanélan"]),
            ([{"filter":"x>=10"},{"reduce":"count"}],
             [[[],0],[[10,11,7],2],[[8,9],0]],[1,20,19,10,9],3),
        ]
        for i,(stages,validation,inputs,expected) in enumerate(projects):
            code,report=sp.validate({"etapes":stages,"validation":validation})
            self.assertTrue(report["validé"])
            script=self.root/f"mini_{i}.py"
            script.write_text("import json, sys\n"+code+"\nprint(json.dumps(traiter(json.loads(sys.stdin.read()))))\n",encoding="utf-8")
            proc=subprocess.run([sys.executable,"-I","-S",str(script)],input=json.dumps(inputs,ensure_ascii=True),
                                capture_output=True,text=True,cwd=self.root,timeout=10)
            self.assertEqual(proc.returncode,0,proc.stderr)
            self.assertTrue(sp.equal(json.loads(proc.stdout),expected))

    def test_failed_previous_control_is_not_forgotten(self):
        # La fonction x<3 passe sur deux nouveaux exemples, mais ne doit
        # pas être promue car elle reste fausse sur le contrôle -9.
        self.ask("Apprends une fonction :\n2 -> true\n3 -> false\n-4 -> true\n7 -> false\nVérifie:\n0 -> true\n-9 -> false")
        r=self.ask("Vérifie la fonction :\nVérifie:\n-2 -> true\n4 -> false")
        self.assertTrue(r[1]["unknown"])
        self.assertEqual(r[1]["synthèse"]["validation_correct"],2)
        self.assertEqual(r[1]["synthèse"]["régression_correct"],1)
        self.assertEqual(r[1]["synthèse"]["régression_total"],2)
