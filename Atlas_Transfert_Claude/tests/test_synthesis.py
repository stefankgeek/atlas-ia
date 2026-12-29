"""Contrôles de la synthèse, sans LLM, réseau ou écriture de code utilisateur."""
import json
import unittest
from unittest.mock import patch
from atlas.evolutive import synthesis as s


def examples(train, check, oracle):
    return {"entrainement": [[x, oracle(*x)] for x in train],
            "validation": [[x, oracle(*x)] for x in check]}


class SynthesisTests(unittest.TestCase):
    def assert_learns(self, train, check, oracle, extra):
        p = examples(train, check, oracle)
        source, meta = s.synthesize(p)
        self.assertTrue(meta["validé"], meta)
        self.assertEqual(meta["validation_correct"], len(check))
        ns = {}
        exec(source, ns)
        for args in extra:
            result = ns["fonction"](*args)
            self.assertIs(type(result), type(oracle(*args)))
            self.assertEqual(result, oracle(*args))
        return source

    def test_infers_composed_numeric_and_string_functions(self):
        self.assert_learns([[-4],[-1],[2],[5]], [[-7],[8]], lambda x: x*x+1, [[-19],[0],[20]])
        self.assert_learns([[2,8],[5,4],[-3,5],[6,-2]], [[-4,-6],[8,1]], lambda x,y: x-y, [[0,0],[-20,18]])
        self.assert_learns([["  Ab "],["DE "],[" fG"],["H I "]], [[" Jk "],[" LM"]],
                           lambda x: x.strip().lower(), [[" ÀBC "],["  "],["DéJà"]])
        self.assert_learns([["a", "Z"],["hi","Q"],["ba",""],["","b"]], [["xy","zz"],["ab","cd"]],
                           lambda x,y: x+y, [["e","é"],["",""]])

    def test_independent_validation_abstains_without_retraining(self):
        p=examples([[2],[3],[-4],[7]], [[0],[-9]], lambda x:x%2==0)
        with patch.object(s,"search", wraps=s.search) as search:
            source, meta=s.synthesize(p)
            self.assertIsNone(source)
            self.assertFalse(meta["validé"])
            self.assertEqual(meta["validation_correct"],1)
            search.assert_called_once()
            self.assertEqual(search.call_args.args[0],p["entrainement"])
        p=examples([[-7],[-2],[1],[2],[3],[0]], [[-9],[8]], lambda x:x%2==0)
        source, meta=s.synthesize(p)
        self.assertTrue(meta["validé"], meta)

    def test_invalid_or_overlapping_inputs_and_code_injection(self):
        p=examples([[1],[2],[3],[4]], [[5],[6]], lambda x:x+1)
        p["validation"][0][0]=[1]
        with self.assertRaises(ValueError): s.synthesize(p)
        p=examples([[1],[2],[3],[4]], [[5],[6]], lambda x:x+1)
        p["entrainement"][0][1]=True
        with self.assertRaises(ValueError): s.synthesize(p)
        p=examples([["__import__('os')"],["2"],["3"],["4"]], [["5"],["6"]], str.upper)
        answer, meta=s.answer("Apprends une fonction : "+json.dumps(p),"strict")
        self.assertFalse(meta["unknown"])
        self.assertNotIn("__import__",answer)
        self.assertTrue(s.answer("Apprends une fonction : "+ "[" * 5000+"0"+"]"*5000,"strict")[1]["unknown"])
        self.assertTrue(s.answer("Apprends une fonction : exec('test')","strict")[1]["unknown"])

    def test_budget_and_types(self):
        p=examples([[1],[2],[3],[4]], [[5],[6]], lambda x:10000+x)
        train,_,types=s.parse(p)
        e,n=s.search(train,types,budget=2)
        self.assertIsNone(e)
        self.assertEqual(n,2)
        self.assertFalse(s.synthesize(p)[1]["validé"])
        self.assertIsNone(s.answer("Explique la synthèse de fonctions","strict"))
        self.assertFalse(s.bounded(True,int))
        self.assertFalse(s.bounded(2.0,float))

    def test_examples_conversational_format_and_english(self):
        for prefix,check in [("Crée une fonction à partir d'exemples :","Vérifie:"),
                             ("Learn a function:","Verify:")]:
            r=s.answer(prefix+"\n-4 -> 17\n-1 -> 2\n2 -> 5\n5 -> 26\n"+check+"\n-7 → 50\n8 -> 65","strict")
            self.assertFalse(r[1]["unknown"],r)
        r=s.answer('Apprends une fonction :\n"a->b" -> "A->B"\n"CD" -> "CD"\n"ef" -> "EF"\n"ghi" -> "GHI"\nVérifie:\n"jk" -> "JK"\n"lm" -> "LM"',"strict")
        self.assertFalse(r[1]["unknown"],r)
        r=s.answer("Apprends une fonction :\n2 -> 3\nVérifie:\nVérifie:","strict")
        self.assertTrue(r[1]["unknown"])
