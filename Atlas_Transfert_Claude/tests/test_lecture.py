"""v0.88.0 : un fichier long est lu du début à la fin, l'index aussi, et tout peut être repris."""
import contextlib
import re
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas import lecture
from atlas.apprendre_pc import KIND
from tests.test_acces_pc import Disk, until
from tests.test_sens import Sens

ID = "0123456789abcdef"


class Model:
    """IA factice : note le code « REPERE » trouvé dans chaque partie."""

    def __init__(self, stop=0):
        self.cancel_event, self.seen, self.last_metrics, self.stop = threading.Event(), [], {}, stop

    def chat(self, model, messages, **kw):
        assert self.partial_hidden
        text = messages[1]["content"]
        self.seen.append(text)
        if len(self.seen) == self.stop:
            self.cancel_event.set()
        return "vu " + ", ".join(re.findall(r"REPERE\d+", text))


class Fichiers(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        (self.dir / ID).mkdir()
        rows = [f"Ligne {i} du rapport, sans importance particulière." for i in range(3000)]
        for i in range(10):
            rows[i * 300 + 150] = f"REPERE{i} est noté ici."
        self.text = "\n".join(rows)
        self.file = {"id": ID, "name": "rapport.txt", "kind": "Texte", "chars": len(self.text), "text": self.text}

    def read(self, engine, ask="Résume ce fichier", budget=6000):
        return lecture.read([self.file], budget, ask, engine, "m", 8192, folder=self.dir)

    def test_couper_ne_perd_rien(self):
        for size in (1, 7, 500, 10 ** 7):
            with self.subTest(size):
                parts = lecture.cut(self.text[:3000], size)
                self.assertEqual("".join(parts), self.text[:3000])
                self.assertLessEqual(max(map(len, parts)), size)

    def test_toutes_les_parties_arrivent_dans_la_reponse(self):
        e = Model()
        text, notes = self.read(e)
        for i in range(10):
            self.assertIn(f"REPERE{i}", text)
        self.assertIn("EN ENTIER", text)
        self.assertIn("lu en entier", notes[0])
        self.assertLessEqual(len(text), 6600)
        count = len(e.seen)
        self.read(e)
        self.assertEqual(len(e.seen), count, "la même demande ne relit pas tout")

    def test_arret_puis_suite(self):
        e = Model(stop=3)
        text, notes = self.read(e)
        self.assertIn("lecture arrêtée, 2 parties", notes[0])
        self.assertIn("Lecture arrêtée", text)
        e.cancel_event.clear()
        e.stop, before = 0, len(e.seen)
        self.assertIn("lu en entier", self.read(e)[1][0])
        self.assertIn("partie 3 sur", e.seen[before])

    def test_question_precise_ou_petit_fichier_sans_lecture(self):
        e = Model()
        self.assertIn("REPERE7", self.read(e, "À quelle ligne REPERE7 apparaît dans le rapport ?")[0])
        self.file["text"] = "Court"
        self.assertIn("Court", self.read(e)[0])
        self.assertEqual(e.seen, [])

    def test_partie_trop_longue_coupee_en_deux(self):
        class Small(Model):
            def chat(self, model, messages, **kw):
                if len(messages[1]["content"]) > 7000:
                    raise RuntimeError("context length exceeded")
                return super().chat(model, messages, **kw)
        self.assertIn("REPERE9", self.read(Small())[0])

    def test_passages_d_une_page(self):
        got = lecture.best(self.text, 3000, "REPERE8 noté")
        self.assertIn("REPERE8", got)
        self.assertLessEqual(len(got), 3000)


class Index(unittest.TestCase):
    setUp, open, tearDown, index, wait = Sens.setUp, Sens.open, Sens.tearDown, Sens.index, Sens.wait

    def count(self, table, note):
        import sqlite3
        with contextlib.closing(sqlite3.connect(self.s.db)) as c:            # fermée tout de suite : Windows refuse d'effacer un fichier ouvert
            if table == "pieces":
                c.execute("ATTACH DATABASE ? AS mem", (str(self.m.db),))
                table = "mem.pieces"
            return c.execute(f"SELECT count(*) FROM {table} WHERE note=?", (note,)).fetchone()[0]

    def test_ancien_index_complete_puis_refait(self):
        long = self.m.add_note("Livre", "\n\n".join(f"Chapitre {i}. " + "Farine et beurre au four. " * 40 for i in range(12)), "document")
        self.s.complete = False                     # index d'avant la 0.88.0
        self.index()
        self.assertLess(self.count("vecteurs", long), self.count("pieces", long))
        texts, missing, total = self.s.partial()
        self.assertEqual(texts, 1)
        before = len(self.e.asked)
        self.s.whole()
        self.wait()
        self.assertEqual(self.count("vecteurs", long), self.count("pieces", long))
        self.assertEqual(len(self.e.asked) - before, missing, "seuls les passages manquants sont calculés")
        self.assertEqual(self.s.partial()[:2], (0, 0))
        self.s.whole(True)
        self.wait()
        self.assertEqual(self.s.partial()[:2], (0, 0))
        self.assertTrue(self.s.status()["complete"])

    def test_pendant_une_reprise_seuls_les_textes_nouveaux(self):
        """Une fiche créée part à l'index aussitôt ; les anciens textes attendent la fin, et rien n'est calculé deux fois."""
        self.index()
        with self.s._db() as c:
            c.execute("UPDATE textes SET complet=0")
        self.s.complete, self.s.light = True, lambda: True
        self.assertEqual(self.s._todo(9), [])
        start = time.time()
        new = self.m.add_note("Nouvelle", "Une fiche toute neuve sur les condensateurs.")
        self.assertEqual(self.s._todo(9), [new])
        self.s.tick()
        self.wait()
        self.s.light = lambda: False
        before = len(self.e.asked)
        self.s.whole(True, before=start)
        self.wait()
        self.assertFalse([t for t in self.e.asked[before:] if "toute neuve" in t])
        self.assertGreater(len(self.e.asked), before)

    def test_sans_modele_un_message_clair(self):
        self.e.names = []
        with self.assertRaisesRegex(ValueError, "Créer l'index"):
            self.s.whole()


class Documents(Disk):
    """Ne relance pas les essais de ``Disk`` : seulement la reprise."""
    test_apprend_sans_doublon_ni_secret = test_fichier_modifie_et_limite = test_pause_et_fermeture = test_rangement = test_rangement_direct_si_protection_coupee = None

    def setUp(self):
        super().setUp()
        self.file = self.disk / "livre.txt"
        self.file.write_text("\n".join(f"Ligne {i} : entretien en automne, contrat de 2021." for i in range(900)) + "\nDERNIERE LIGNE", encoding="utf-8")

    def notes(self, kind):
        return [n for n in self.memory.list_notes() if n["kind"] == kind]

    def finish(self):
        self.learner.worker.join(30)
        self.assertFalse(self.learner.running)

    def test_la_fiche_vient_de_tout_le_document(self):
        self.learn()
        self.assertTrue(any("DERNIERE LIGNE" in m[1]["content"] for _, m in self.engine.seen))
        self.assertGreater(len(self.engine.seen), 3)

    def test_reprendre_garde_l_ancienne_fiche_jusqu_a_la_nouvelle(self):
        self.learn()
        old, doc = self.notes(KIND)[0]["id"], self.notes("document")[0]["id"]
        seen = len(self.engine.seen)
        self.assertEqual(self.learner.again(), {"documents": 1, "fiches": 1})
        self.assertEqual(len(self.engine.seen), seen, "sans accord, rien ne démarre")
        chat = self.engine.chat

        def check(*a, **kw):
            self.assertIsNotNone(self.memory.get_note(old))
            return chat(*a, **kw)
        with patch.object(self.engine, "chat", check):
            self.learner.again(True, True)
            self.finish()
        self.assertEqual([n["id"] for n in self.notes("document")], [doc], "le document n'est pas ajouté deux fois")
        self.assertEqual(len(self.notes(KIND)), 1)
        self.assertNotEqual(self.notes(KIND)[0]["id"], old)

    def test_fiche_corrigee_par_la_personne_gardee(self):
        self.learn()
        old = self.notes(KIND)[0]["id"]
        self.memory.update_note(old, "Ma fiche", "Corrigée à la main.")
        self.learner.again(True, True)
        self.finish()
        self.assertIn(old, [n["id"] for n in self.notes(KIND)])

    def test_fiche_d_une_ancienne_version(self):
        """Avant la 0.88.0, aucune empreinte : la date dit si la personne a corrigé la fiche."""
        self.learn()
        old = self.notes(KIND)[0]["id"]
        with self.learner._db() as c:
            c.execute("UPDATE fichiers SET trace=''")
        self.assertTrue(self.memory.touched(old), "dernier texte créé : on ne sait pas, il reste")
        self.memory.add_note("Autre", "Une note écrite ensuite.")
        self.assertFalse(self.memory.touched(old))
        self.memory.update_note(old, "Ma fiche", "Corrigée à la main.")
        self.assertTrue(self.memory.touched(old))

    def test_une_lecture_arretee_reprend_ou_elle_en_etait(self):
        chat, calls = self.engine.chat, []

        def broken(*a, **kw):
            calls.append(1)
            if len(calls) == 3:
                self.learner.pause(True)
            return chat(*a, **kw)
        with patch.object(self.engine, "chat", broken):
            self.learner.start()
            until(lambda: self.learner.paused)
            self.learner.worker.join(30)
        with self.learner._db() as c:
            kept = c.execute("SELECT count(*) FROM parties").fetchone()[0]
        self.assertGreater(kept, 0)
        seen = len(self.engine.seen)
        self.learner.pause(False)
        self.finish()
        self.assertEqual(len(self.notes(KIND)), 1)
        first = self.engine.seen[seen][1][1]["content"]
        self.assertNotIn("Ligne 0 :", first, "la première partie n'est pas relue")

    def test_autres_pc_seulement_avec_la_case(self):
        asked = []

        def far(system, user, predict, check):
            asked.append(user)
            return {"titre": "Livre", "summary": "Contrat.", "facts": ["Entretien en automne"]}, None
        for i in range(4):
            (self.disk / f"doc{i}.txt").write_text(f"Document {i}. Contrat de 2021. " + "Entretien en automne par un artisan. " * 90, encoding="utf-8")
        self.learner.judges = lambda kind: {"pc2": far}
        self.learn()
        self.assertEqual(asked, [])
        self.assertFalse(self.learner.status()["pcs"] if "pcs" in self.learner.status() else self.learner.config["pcs"])
        self.learner.configure({"pcs": True})
        slow = self.engine.chat

        def wait(*a, **kw):
            until(lambda: asked, 5)
            return slow(*a, **kw)
        with patch.object(self.engine, "chat", wait):
            self.learner.again(True, True)
            self.finish()
        self.assertTrue(asked)
        self.assertEqual(len(self.notes(KIND)), 5)


if __name__ == "__main__":
    unittest.main()
