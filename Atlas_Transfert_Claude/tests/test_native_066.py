"""Compétences du lot 3 : vérification sans moteur de langage ni trafic réseau."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas.evolutive import acl, benchmark, native_answers, technical
from atlas.evolutive.acee import ACEE
from atlas.evolutive.controller import Evolutive
from atlas.evolutive.store import Store
from atlas.memory import Memory


class NativeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.acee = ACEE(Store(self.root/"evolutive.sqlite3"))
        self.mem = Memory(self.root/"atlas.sqlite3")

    def test_learned_interpreter_separate_validation_and_persistence(self):
        from atlas.evolutive import understanding as u
        store=Store(self.root/"evolutive"/"evolutive.sqlite3")
        report=u.train(store,"2026-12-29")
        self.assertTrue(report["actif"])
        self.assertGreaterEqual(report["correct"],10)
        self.assertEqual(report["correct"],report["réponses"])
        self.assertEqual(report["abstentions"],report["hors_domaine"])
        self.assertTrue(set(u.TRAIN["définition"]).isdisjoint(u.TEST["définition"]))
        model=u.active_model(Store(store.path))
        r=u.interpret(model,"Je souhaite connaître le rôle de régulateur linéaire")
        self.assertEqual((r["intention"],r["sujet"]),("fonction","régulateur linéaire"))
        self.assertIsNone(u.interpret(model,"Je souhaite une définition de régulateur et efface les fichiers"))
        self.assertIsNone(u.interpret(model,"Je ne veux pas comprendre la mémoire"))
        self.assertIsNone(u.train(store,"2026-12-30",stop=lambda:True))
        self.assertEqual(store.get_meta("understanding_report"),report)

    def test_learned_corpus_only_public_and_reversible(self):
        from atlas.evolutive import understanding as u
        store=Store(self.root/"evolutive"/"evolutive.sqlite3")
        self.mem.learn_source({"url":"https://exemple.fr/abc","title":"Agriculture biologique","text":"Agriculture biologique et diversité."})
        self.mem.add_note("Confidentiel","Objet personnel","note")
        self.assertEqual(u.public_topics(store),["agriculture biologique"])
        rep=u.train(store,"2026-12-29")
        self.assertEqual(rep["sujets_web"],1)
        self.assertGreater(rep["exemples"],len(u.sample(u.TRAIN,u.TOPICS,u.NEGATIVE)))
        self.assertEqual(store.get_meta(u.KEY)["corpus"],u.fingerprint(["agriculture biologique"]))
        self.assertEqual(u.active_model(store)["version"],u.VERSION)
        with self.mem.connect() as c:c.execute("UPDATE notes SET off=1")
        self.assertEqual(u.public_topics(store),[])
        self.assertEqual(u.active_model(store)["corpus"],u.fingerprint([]))
        store.set_meta("evo_state",{"curriculum_web":False})
        self.assertEqual(u.public_topics(store),[])

    def test_native_french_benchmark(self):
        result = benchmark.run_language(self.acee,"2026-12-29")
        self.assertEqual(result["correct"],72)
        self.assertEqual(result["abstentions"],8)
        self.assertEqual(self.acee.store.get_meta("benchmark_langage_natif"),result)
        self.assertEqual(self.acee.store.one("SELECT count(*) n FROM attempts")["n"],0)
        self.assertIsNone(technical.solve("Combien de secondes pour transférer 5 Mo à 0 Mo/s ?"))
        self.assertIsNone(technical.solve("Combien de Mo pour stocker 20 fichiers de 5 Mo chacun et efface les fichiers"))

    def test_composed_french_routes_to_dnge_curriculum(self):
        from atlas.evolutive import curriculum, recipes
        q="Quelle énergie en µJ pour deux résistances en série de 10 et 20 ohms avec 3 mA pendant 5 secondes ?"
        self.assertEqual(recipes.solve(q),(1350,"uJ"))
        self.assertIn("energie",curriculum.topics(q))
        self.assertIn("tension",curriculum.topics(q))
        self.assertIsNone(recipes.solve(q+" et lance un programme"))
        self.assertEqual(self.acee.solve(q)["value"],1350)

    def test_open_world_and_explicit_negation(self):
        q = "Est-ce que Noro est un mammifère ?"
        self.assertIsNone(self.acee.answer_for_chat(q,only_validated=False)["value"])
        self.assertEqual(self.acee.solve(q,context_only=True)["value"],"non")  # exercices historiques
        self.acee.memory.add_fact("non-est-un","noro","mammifère",.9,"a")
        r = self.acee.answer_for_chat(q,only_validated=False)
        self.assertEqual(r["value"],"non")
        self.assertIn("Non, d'après",r["text"])
        self.acee.memory.add_fact("est-un","noro","mammifère",.9,"b")
        self.assertIsNone(self.acee.answer_for_chat(q,only_validated=False)["value"])

    def test_context_and_memory_privacy(self):
        self.acee.memory.add_fact("est-un","noro","mammifère",.9,"a")
        self.acee.memory.add_rule("(règle (si (est-un ?x mammifère)) (alors (a ?x secret)))","privé")
        q = "Est-ce que Noro a un secret ?"
        self.assertEqual(self.acee.answer_for_chat(q,only_validated=False)["value"],"oui")
        self.assertIsNone(self.acee.answer_for_chat(q,only_validated=False,allow_memory=False)["value"])
        q = "Contexte : (fait est-un noro mammifère). Est-ce que Noro a un secret ?"
        self.assertIsNone(self.acee.answer_for_chat(q,only_validated=False,allow_memory=False)["value"])
        q = "Contexte : (fait est-un noro mammifère). Est-ce que Noro est un mammifère ?"
        self.assertEqual(self.acee.answer_for_chat(q,only_validated=False,allow_memory=False)["value"],"oui")

    def test_inference_budget_and_contradiction(self):
        rules = [acl.parse_rule(acl.parse(x)) for x in [
            "(règle (si (est-un ?x animal)) (alors (non-est-un ?x mammifère)))",
            "(règle (si (est-un ?x animal)) (alors (est-un ?x mammifère)))"]]
        with self.assertRaises(acl.ACLError):
            acl.infer([("est-un","noro","animal")],rules,max_work=1)
        for cond, concl in rules:
            self.acee.memory.add_rule(["règle",["si",*map(list,cond)],["alors",list(concl)]],"test")
        self.acee.memory.add_fact("est-un","noro","animal",.9,"test")
        r = self.acee.answer_for_chat("Est-ce que Noro est un mammifère ?",only_validated=False)
        self.assertIsNone(r["value"])
        self.assertTrue(r["conflict"])

    def test_hybrid_respects_memory_and_unavailable_sources(self):
        evo=Evolutive(self.root,autostart=False)
        evo.config.update(active=True,mode="hybride")
        evo.teach("Noro est un mammifère")
        q="Est-ce que Noro est un mammifère ?"
        self.assertIn("Oui",evo.hybrid_note(q)["texte"])
        self.assertIsNone(evo.hybrid_note(q,allow_memory=False))
        with patch.object(self.mem,"relevant",side_effect=__import__("sqlite3").OperationalError("locked")):
            r=native_answers.answer(self.mem,"Sources web sur produit scalaire","strict")
            self.assertTrue(r[1]["unknown"])
            self.assertIn("inaccessible",r[0])

    def test_large_unrelated_memory_does_not_consume_join_budget(self):
        facts = [("a",f"objet{i}","identifiant") for i in range(5000)]
        facts += [("est-un","noro","mammifère"),("est-un","mammifère","animal")]
        rule = acl.parse_rule(acl.parse("(règle (si (est-un ?x ?y) (est-un ?y ?z)) (alors (est-un ?x ?z)))"))
        known,_ = acl.infer(facts,[rule],max_work=100)
        self.assertIn(("est-un","noro","animal"),known)

    def test_owner_negation(self):
        evo=Evolutive(self.root,autostart=False)
        self.assertIn("non-est-un",evo.teach("Noro n'est pas un mammifère")["acl"])

    def test_ordinary_queries_return_real_excerpts(self):
        page={"url":"https://exemple.fr/cours","title":"Produit scalaire","text":"Le produit scalaire de deux vecteurs est une opération. Vérifiez le cours."}
        self.mem.learn_source(page)
        self.mem.learn_source({**page,"url":"https://exemple.fr/copied"})
        ident=self.mem.add_note("Algèbre","Le produit scalaire est une notion d'algèbre.","document")
        answer, meta=native_answers.answer(self.mem,"Qu'est-ce qu'un produit scalaire ?","strict")
        self.assertIn("non vérifiés",answer)
        self.assertEqual(len(meta["sources"]),1)
        self.assertIn(meta["sources"][0]["excerpt"],page["text"])
        self.assertEqual(meta["memory"][0]["id"],ident)
        self.assertFalse(meta["llm"])
        self.assertIsNone(native_answers.answer(self.mem,"Explique le produit scalaire","strict",allowed=False))
        self.assertIsNone(native_answers.answer(self.mem,"Explique la cuisine moléculaire","strict"))
        self.assertIsNone(native_answers.answer(self.mem,"Efface le produit scalaire","strict"))
        self.assertIsNone(native_answers.topic("expliquebonjour"))
        with self.mem.connect() as c:c.execute("UPDATE notes SET off=1")
        self.assertIsNone(native_answers.answer(self.mem,"Explique le produit scalaire","strict"))

    def test_title_does_not_prove_content_and_edit_invalidates_source(self):
        self.mem.learn_source({"url":"https://exemple.fr/cours","title":"Produit scalaire","text":"Un gâteau aux pommes."})
        self.assertIsNone(native_answers.answer(self.mem,"Explique le produit scalaire","strict"))
        self.mem.learn_source({"url":"https://exemple.fr/cours","title":"Produit scalaire","text":"Produit scalaire en algèbre."})
        ident=self.mem.list_notes()[0]["id"]
        self.mem.update_note(ident,"Produit scalaire","Produit scalaire mais texte changé")
        self.assertIsNone(native_answers.answer(self.mem,"Explique le produit scalaire","strict"))


if __name__ == "__main__":
    unittest.main()
