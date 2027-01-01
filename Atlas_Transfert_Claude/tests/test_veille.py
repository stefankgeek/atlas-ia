"""v0.41.0 : lecture approfondie de l'apprentissage web. Faux web et faux modèle, comme pour « Apprendre un site »."""
import http.client
import json
import time
import unittest
from unittest.mock import patch

from atlas.learner import DEEP_PAGES, Learner, validate
from atlas.site_web import SiteLearner
from atlas.veille import TopicLearner, stems
from tests.test_online import ServerBase
from tests.test_site_web import ROOT, TEXT, Base, forum, page

TOPIC = "dépanner une alimentation"
SEED = ROOT + "forum/viewtopic.php?t=1"


class VisitTests(Base):
    def make(self, eyes="qui-voit"):
        t = TopicLearner(self.tmp.name, self.memory, self.share)
        t.eyes = lambda: eyes
        self.addCleanup(t.close)
        return t

    def visit(self, count=10, urls=(SEED,), topic=TOPIC, **kw):
        n = self.si.add_visit(topic, "elec.fr", list(urls), count, **kw)
        self.si.tick()
        return n

    def test_liens_images_et_fiches_sans_sortir(self):
        pages = forum()
        pages[SEED] = pages[SEED].replace(b"</article>", b"<a href='/cuisine.html'>Recette</a></article>")
        pages[ROOT + "cuisine.html"] = page("<article><p>" + "Battre les oeufs avec le sucre et la farine, puis laisser reposer la nuit au frais. " * 9 + "</p></article>", "Recette")
        fake = self.serve(pages)
        self.assertEqual(self.visit(urls=(SEED, "https://ailleurs.fr/x")), 10)
        s = self.wait()
        self.assertEqual((s["state"], s["error"], s["topic"]), ("terminee", "", TOPIC))
        self.assertEqual([u for u in fake.asked if not u.startswith(ROOT)], [])
        self.assertIn(ROOT + "forum/viewtopic.php?t=1&start=20", fake.asked)                 # le lien « Suivante » est suivi
        results = {r["url"]: r["result"] for r in s["recent"]}
        self.assertEqual(results[ROOT + "cuisine.html"], "hors de ton thème")
        self.assertFalse([c for c in self.engine.calls if "farine" in c[2]])                 # l'IA n'est pas dérangée pour cette page
        self.assertEqual(s["pictures"].get("vue"), 1)
        sheets = self.si.sheets(s["id"])
        self.assertEqual([x["title"] for x in sheets], [f"{TOPIC}, conclusion", TOPIC])
        self.assertIn(SEED, sheets[1]["text"])
        self.assertEqual(self.memory.retrieve("condensateur alimentation")[0]["kind"], "savoir-faire")

    def test_visite_suivante_continue_plus_loin(self):
        fake = self.serve(forum())
        self.visit(1)
        first = self.wait()
        self.assertEqual((first["pages"]["lue"], len(first["sheets"])), (1, 2))
        self.visit(1)
        second = self.wait()
        self.assertEqual((second["pages"]["lue"], len(self.si.sites())), (2, 1))
        self.assertEqual([x["title"] for x in self.si.sheets(second["id"])], [f"{TOPIC}, conclusion", TOPIC, TOPIC + " (2)"])
        self.assertEqual(fake.asked.count(SEED), 1)                                          # rien n'est relu
        for _ in range(8):
            if not self.visit(9):
                break
            self.wait()
        self.assertEqual(self.visit(9), 0)                                                   # tout est lu : pas de cycle à vide

    def test_page_de_depart_relue_apres_un_mois(self):
        fake = self.serve({**forum(), SEED: page(f"<article><p>{TEXT * 9}</p></article>", "Sujet")})
        self.visit()
        self.wait()
        self.assertEqual(self.visit(), 0)
        with self.memory.connect() as c:
            c.execute("UPDATE site_pages SET at=at-?", (31 * 86400,))
        self.assertEqual(self.visit(), 10)
        s = self.wait()
        self.assertEqual((fake.asked.count(SEED), s["pages"]["lue"], len(s["sheets"])), (2, 1, 2))   # inchangée : aucune nouvelle fiche

    def test_autre_theme_ne_reprend_pas_une_page_deja_lue(self):
        self.serve(forum())
        self.visit(1)
        self.wait()
        self.assertEqual(self.visit(1, topic="pont de diodes"), 0)

    def test_site_muet_puis_rien_a_apprendre(self):
        self.serve({})
        self.visit()
        s = self.wait()
        self.assertEqual((s["state"], s["sheets"]), ("terminee", []))                          # page disparue : ce n'est pas une panne

    def test_arret_et_reglages(self):
        self.serve(forum())
        self.engine.gate.clear()
        self.visit()
        self.si.add_visit("autre thème", "elec.fr", [ROOT + "cours/ohm.html"], 5)
        self.assertTrue(self.si.busy())
        self.si.retain({"topics": [TOPIC], "domains": ["www.elec.fr"], "enabled": True, "deep": True})
        states = {s["topic"]: s["state"] for s in self.si.sites()}
        self.assertEqual(states, {TOPIC: "en_cours", "autre thème": "pause"})
        self.si.halt()
        self.wait()
        self.assertFalse(self.si.busy())
        self.assertFalse(self.si.tick())

    def test_un_site_choisi_passe_avant(self):
        self.serve(forum())
        self.si.after = lambda: True
        self.visit()
        self.assertFalse(self.si.running)
        self.si.after = lambda: False
        self.assertTrue(self.si.tick())
        self.assertEqual(self.wait()["state"], "terminee")

    def test_arret_d_une_visite_mise_de_cote(self):
        """« Apprendre un site » passe devant : la visite attend son tour, et « Arrêter la lecture » doit quand même la couper."""
        self.serve(forum())
        self.engine.gate.clear()
        self.visit()
        self.si.after = lambda: True
        self.engine.gate.set()
        end = time.time() + 20
        while self.si.running and time.time() < end:
            time.sleep(0.01)
        self.assertEqual((self.si.running, self.si.sites()[0]["state"]), (False, "en_cours"))
        self.si.halt()
        self.assertEqual((self.si.sites()[0]["state"], self.si.status()["totals"]["waiting"]), ("pause", 0))
        self.si.after = lambda: False
        self.assertFalse(self.si.tick())                                                      # elle ne repart pas toute seule

    def test_arret_pendant_le_passage_de_main(self):
        """L'arrêt arrive juste quand la visite laisse la place : il gagne."""
        self.serve(forum())

        def after():
            if self.si.running:
                self.si.cancel.set()
                return True
            return False
        self.si.after = after
        self.visit()
        self.assertEqual(self.wait()["state"], "pause")

    def test_arret_en_cours_est_annonce(self):
        self.serve(forum())
        self.engine.gate.clear()
        self.visit()
        self.assertFalse(self.si.status()["stopping"])
        end = time.monotonic() + 20                     # l'arrêt n'a de sens qu'une fois l'IA appelée, sinon la visite finit avant
        while not self.engine.calls and time.monotonic() < end:
            time.sleep(.01)
        self.assertTrue(self.engine.calls)
        self.si.cancel.set()                                                                  # la réponse de l'IA n'est pas encore rendue
        self.assertTrue(self.si.status()["stopping"])
        self.engine.gate.set()
        self.wait()
        self.assertFalse(self.si.status()["stopping"])

    def test_les_deux_listes_restent_separees(self):
        self.serve(forum())
        self.visit(1)
        self.wait()
        mine = SiteLearner(self.tmp.name, self.memory, self.share)
        self.addCleanup(mine.close)
        self.assertEqual((mine.sites(), mine.tick()), ([], False))
        self.assertEqual(self.si.status()["totals"]["pages"], 1)
        self.si.forget(self.si.sites()[0]["id"])
        self.assertEqual(self.notes(), [])

    def test_limite_de_pages_gardees(self):
        self.serve(forum())
        self.visit(1)
        self.wait()
        self.memory.max_sources = 1
        with self.assertRaisesRegex(ValueError, "limite est atteinte"):
            self.visit(1)


class RuleTests(unittest.TestCase):
    def test_debuts_de_mots(self):
        self.assertEqual(stems("L'électronique de puissance"), stems("Electronics puissance"))
        self.assertEqual(stems("les bases en C++ et IA"), {"bases", "c++", "ia"})

    def test_theme(self):
        t = TopicLearner.__new__(TopicLearner)
        ask = lambda topic, host, text: t._wanted({"topic": topic, "host": host}, text)
        self.assertTrue(ask("Programmation Python", "docs.python.org", "Un texte sans rapport"))
        self.assertTrue(ask("architecture électronique", "exemple.com", "Electronics and architecture basics"))
        self.assertFalse(ask("architecture électronique", "exemple.com", "Recette de cuisine"))


class LearnerTests(Base):
    make = VisitTests.make

    def learner(self):
        lr = Learner(self.tmp.name, self.memory)
        lr.study = self.si
        self.addCleanup(lr.close)
        return lr

    def cycle(self, lr):
        lr.trigger()
        end = time.time() + 60
        while lr.status()["running"] and time.time() < end:
            time.sleep(0.01)
        return lr.status()["last_result"]

    @patch("atlas.learner.search", return_value=[{"url": SEED, "title": "Sujet"}])
    def test_cycle_approfondi_puis_attente(self, _):
        self.serve(forum())
        lr = self.learner()
        lr.configure({"topics": [TOPIC], "domains": ["elec.fr"], "pages_per_cycle": 6, "pages_per_site": 4, "enabled": True})
        self.engine.gate.clear()
        r = self.cycle(lr)
        self.assertEqual((r["planned"], r["read"], r["errors"]), (4, 0, []))
        with self.assertRaisesRegex(ValueError, "cycle précédent"):
            lr.trigger()
        self.engine.gate.set()
        self.si.tick()
        s = self.wait()
        self.assertEqual((s["topic"], s["max"]), (TOPIC, 4))

    def test_arret_pendant_la_recherche(self):
        """Arrêt demandé pendant la recherche des pages : ce qu'elle trouve n'est pas mis en lecture."""
        self.serve(forum())
        lr = self.learner()
        lr.configure({"topics": [TOPIC], "domains": ["elec.fr"], "enabled": True})

        def search(*a, **kw):
            lr.cancel_cycle.set()
            self.si.halt()
            return [{"url": SEED, "title": "Sujet"}]
        with patch("atlas.learner.search", side_effect=search):
            r = self.cycle(lr)
        self.assertEqual((r["planned"], r["cancelled"], self.si.busy()), (0, True, False))

    @patch("atlas.learner.read_page", side_effect=lambda url, allowed_hosts, limit: {"url": url, "title": "t", "text": TEXT})
    @patch("atlas.learner.search", return_value=[{"url": SEED, "title": "Sujet"}])
    def test_collecte_simple(self, *_):
        lr = self.learner()
        self.si.engine_ready = lambda: False                                                  # sans IA locale
        base = {"topics": [TOPIC], "domains": ["elec.fr"], "enabled": True}
        lr.configure(base)
        self.assertEqual((lambda r: (r["added"], r["planned"]))(self.cycle(lr)), (1, 0))
        self.si.engine_ready = lambda: True
        lr.configure({**base, "deep": False})                                                  # au choix de la personne
        self.assertEqual(self.cycle(lr)["duplicate"], 1)
        self.assertEqual(self.si.sites(), [])

    @patch("atlas.learner.read_page", return_value={"url":SEED,"title":"Cours","text":TEXT})
    @patch("atlas.learner.search", return_value=[{"url":SEED,"title":"Cours"}])
    def test_strict_collecte_sans_appeler_le_moteur(self,*_):
        lr=self.learner();lr.no_model=lambda:True
        lr.configure({"topics":[TOPIC],"domains":["elec.fr"],"deep":True,"enabled":True})
        with patch.object(self.si,"ready",side_effect=AssertionError("LLM interdit")):
            result=self.cycle(lr)
        self.assertEqual((result["added"],result["planned"],result["collecte_sans_llm"]),(1,0,True))

    def test_anciens_reglages(self):
        with open(self.tmp.name + "/learning.json", "w", encoding="utf-8") as f:
            json.dump({"topics": ["x"], "domains": ["a.fr"], "enabled": False, "pages_per_cycle": 6}, f)
        s = self.learner().status()
        self.assertEqual((s["deep"], s["images"], s["pages_per_cycle"], s["pages_per_site"]), (True, True, DEEP_PAGES, 10))
        self.assertFalse(validate({"deep": False})["deep"])
        with self.assertRaisesRegex(ValueError, "pages par site"):
            validate({"pages_per_site": 0})


class ServerTests(ServerBase):
    def call(self, path, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.app.server_port, timeout=20)
        c.request("GET" if body is None else "POST", path, None if body is None else json.dumps(body), {"X-Local-Token": self.state.token, "Content-Type": "application/json", "Origin": f"http://127.0.0.1:{self.app.server_port}"})
        r = c.getresponse()
        data = json.loads(r.read())
        c.close()
        return r.status, data

    def test_adresses(self):
        from atlas.arret import running
        self.assertIs(self.state.learner.study, self.state.topics)
        with patch.object(self.state.topics, "tick", return_value=False):
            self.state.topics.add_visit("Dépanner", "elec.fr", ["https://www.elec.fr/a"], 3)
            study = self.call("/api/learning")[1]["study"]
            self.assertEqual((study["sites"][0]["topic"], study["totals"]["waiting"]), ("Dépanner", 1))
            self.assertEqual(self.call("/api/sites")[1]["sites"], [])
            self.assertEqual(self.call("/api/learning/stop", {})[1]["sites"][0]["state"], "pause")
            ident = study["sites"][0]["id"]
            self.assertEqual(self.call("/api/learning/sheets", {"id": ident}), (200, []))
            self.assertEqual(self.call("/api/learning/forget", {"id": ident})[1]["sites"], [])
        with patch.object(self.state.topics, "running", True):
            self.assertIn("Lecture approfondie", running(self.state))


if __name__ == "__main__":
    unittest.main()
