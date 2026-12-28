"""Contrats de contexte et de continuité, tests déterministes ; pas de score inventé de l'IA."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas import conversation as c, comprehension
from atlas.assistant import reply
from atlas.memory import Memory
from atlas.skills import Library
from atlas.skill_select import Selector


def history(*parts):
    return [{"role": "user" if i%2 == 0 else "assistant", "content":t} for i,t in enumerate(parts)]


class ContextTests(unittest.TestCase):
    def test_contrainte_apres_premiere_phrase_et_provenance(self):
        rows = history("Projet Atlas version 0.65.2. Garde exactement le visuel ; ne supprime pas les fonctions.", "Tout est publié depuis hier, test secret réussi.", *["Autre message sur Atlas.", "Réponse."]*25)
        digest = c.digest(rows, "continue le projet Atlas", 2200)
        self.assertIn("Garde exactement le visuel", digest)
        self.assertIn("ne supprime pas les fonctions", digest)
        self.assertNotIn("test secret", digest)
        self.assertLessEqual(len(digest), 2200)
        self.assertIn("pas des faits vérifiés", digest)

    def test_rappel_ancien_et_budget(self):
        rows = history("Créer Atlas. Garde le visuel exactement identique.", "affirmation", *["Texte utilisateur " * 120, "Réponse " * 300]*20)
        digest, kept = comprehension.recall(rows, 9000, "continue Atlas")
        self.assertIn("Garde le visuel exactement", digest)
        self.assertLessEqual(len(digest)+sum(len(x["content"]) for x in kept), 9000)
        self.assertEqual(kept[0]["role"], "user")
        self.assertEqual(comprehension.recall(rows, 0), ("", []))

    def test_renvoi_et_nouveau_sujet(self):
        rows = history("Sauvegarde du projet Atlas sur disque et NAS", "ok")
        self.assertIn("Sauvegarde", c.contextual_query("continue", rows))
        self.assertEqual(c.contextual_query("Quelle est la capitale de l'Italie ?", rows), "Quelle est la capitale de l'Italie ?")
        self.assertEqual(c.contextual_query("bonjour", rows), "bonjour")

    def test_correction_explicite_pas_deduction_de_fait(self):
        rows = history("Utilise version 0.65.1", "C'est fait.", "Finalement utilise la version 0.65.2", "OK")
        rec = c.records(rows, "continue la version")
        self.assertTrue(any("correction" in r["type"] and "0.65.2" in r["text"] for r in rec))
        self.assertNotIn("C'est fait.", c.digest(rows,"continue",1500))


class SkillTests(unittest.TestCase):
    def test_fiches_auto_et_opt_out(self):
        with tempfile.TemporaryDirectory() as d:
            lib = Library(d); s = Selector(d, lib)
            rows = history("Améliore le projet Atlas en conservant toutes les fonctions.", "OK")
            for name in ("conversation-memory","conversation-understanding","conversation-coherence","conversation-learning"):
                a=lib.get("builtin:agent:"+name)
                self.assertEqual(a["droits"], [])
            a, skills = s.select("continue",history=rows,max_skills=3)
            self.assertTrue(a)
            self.assertIn("conversation-continuity", [x["name"] for x in skills])
            self.assertLessEqual(len(skills),3)
            lib.set_enabled("builtin:skill:conversation-continuity", False)
            a, skills = s.select("continue",history=rows,max_skills=3)
            self.assertNotIn("conversation-continuity",[x["name"] for x in skills])
            a, skills = s.select("continue",agent="none",history=rows,max_skills=0)
            self.assertIsNone(a); self.assertEqual(skills,[])
            a, _ = s.select("continue",agent="builtin:agent:tester",history=rows)
            self.assertEqual(a["name"],"tester")
            self.assertEqual(len([x for x in lib.active("skill") if x["category"]=="coherence-conversation"]),11)


class Engine:
    def __init__(self):
        self.calls=[]; self.last_metrics={"tokens":3}
    def tags(self): return ["local"]
    def chat(self, model, messages, **kw):
        self.calls.append((messages,kw))
        if kw.get("json_mode"):
            return json.dumps({"issues":[{"user_quote":"garde le visuel","answer_quote":"Changer le visuel","reason":"Contradiction explicite."},{"user_quote":"citation inventée","answer_quote":"Changer le visuel","reason":"Faux extrait."}]})
        return "Changer le visuel est proposé."


class ReplyTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.memory=Memory(Path(self.tmp.name)/"db.sqlite3");self.chat=self.memory.new_chat()
        self.memory.add_exchange(self.chat,"Projet Atlas sauvegarde NAS, garde le visuel","D'accord",{})
        self.engine=Engine()

    def ask(self, **kw):
        return reply(self.engine,self.memory,self.chat,"continue, garde le visuel","local",**kw)

    def test_mode_eco_et_requete_memoire_ancree(self):
        with patch.object(self.memory,"relevant",return_value=[]) as find:
            _, meta=self.ask(coherence_mode="eco")
        self.assertIn("sauvegarde NAS",find.call_args.args[0])
        self.assertTrue(meta["coherence"]["contextual_recall"])
        self.assertEqual(len(self.engine.calls),1)
        self.assertEqual(meta["coherence"]["status"],"not_run")

    def test_memoire_desactivee(self):
        with patch.object(self.memory,"relevant",return_value=[]) as find:
            self.ask(use_memory=False)
            find.assert_not_called()

    def test_performance_relecture_citations_reelles(self):
        answer, meta=self.ask(coherence_mode="performance")
        self.assertEqual(len(self.engine.calls),2)
        self.assertEqual(answer,"Changer le visuel est proposé.")
        self.assertEqual(meta["coherence"]["status"],"reviewed")
        self.assertEqual(len(meta["coherence"]["issues"]),1)
        self.assertIn("Contradiction explicite.", " ".join(meta["warnings"]))
        self.assertEqual(self.engine.last_metrics,{"tokens":3})

    def test_autre_discussion_explicitement_demandee(self):
        old=self.memory.new_chat()
        self.memory.add_exchange(old,"Sauvegarde Synology version 0.65.2, conserver le dossier.", "ASSERTION IA NON PROUVEE",{})
        q="Retrouve notre ancienne discussion sur sauvegarde Synology version 0.65.2"
        rows=c.prior_discussions(self.memory,self.chat,q)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["chat"],old)
        self.assertNotIn("ASSERTION IA",str(rows))
        self.assertEqual(c.prior_discussions(self.memory,self.chat,q,[old]),[])
        self.assertEqual(c.prior_discussions(self.memory,-1,q),[])
        self.assertEqual(c.prior_discussions(self.memory,self.chat,"sauvegarde Synology"),[])
        _,meta=reply(self.engine,self.memory,self.chat,q,"local",use_memory=False)
        self.assertEqual(meta["coherence"]["other_discussions"],[])
        _,meta=reply(self.engine,self.memory,self.chat,q,"local",excluded_chats=[old])
        self.assertEqual(meta["coherence"]["other_discussions"],[])
        _,meta=reply(self.engine,self.memory,self.chat,q,"local")
        self.assertEqual(meta["coherence"]["other_discussions"][0]["chat"],old)
        self.memory.delete_chat(old)
        self.assertEqual(c.prior_discussions(self.memory,self.chat,q),[])

    def test_examen_quotidien_sans_texte(self):
        j=comprehension.Journal(Path(self.tmp.name))
        j.context_exam();j.context_exam()
        self.assertEqual(c.context_exam(),(6,6))
        self.assertEqual(j.view()[0]["examen_contexte_total"],6)
        self.assertEqual(j.view()[0]["examen_contexte_ok"],6)
        self.assertNotIn("Delta",(Path(self.tmp.name)/"comprehension.json").read_text())

    def test_donnees_de_discussion_distinctes(self):
        other=self.memory.new_chat()
        self.memory.add_exchange(other,"SECRET AUTRE DISCUSSION","ok",{})
        self.ask(use_memory=False,coherence_mode="eco")
        self.assertNotIn("SECRET AUTRE DISCUSSION",str(self.engine.calls))


if __name__=="__main__":
    unittest.main()
