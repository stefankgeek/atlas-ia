"""Routes d'Atlas (v0.81.0) : gardées seulement si la mesure le prouve."""
import tempfile
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import test_plus
from atlas import routes
from atlas.reflexes import Reflexes
from atlas.routes import NEED, Clock, Routes, key


class RoutesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.paused = False
        self.net = Reflexes(self.tmp.name)
        self.r = Routes(self.tmp.name, self.net, lambda: self.paused)

    def answer(self, spent, kind="", subject="", follow=True, size=1000, chat=1, **kw):
        """Une réponse : ``spent(use)`` donne les durées selon le chemin pris."""
        c = Clock()
        use = self.r.arm(kind, subject, c) if kind else None
        c.spent, c.size = spent(use), size
        self.r.finish(c, chat, "ia", follow, **kw)
        return use

    def test_ouvre_la_route_de_l_etape_la_plus_longue(self):
        for _ in range(5):
            self.answer(lambda _: {"lecture": 20, "recherches": 1})
        self.assertEqual([r["kind"] for r in self.r.rows()], ["debut"])
        self.assertEqual(self.r.rows()[0]["state"], "essai")

    def test_gardee_si_plus_rapide(self):
        self.r.open("groupe")
        used = [self.answer(lambda use: {"recherches": 1 if use else 2}, "groupe") for _ in range(2 * NEED)]
        self.assertEqual(sum(used), NEED)                               # un message sur deux par chaque chemin
        row = self.r.rows()[0]
        self.assertEqual((row["state"], row["won"], row["usual"]), ("active", 1, 2))
        self.assertEqual(Routes(self.tmp.name, self.net).rows()[0]["state"], "active")      # relue depuis le disque

    def test_annulee_sinon_et_pas_reessayee_tout_de_suite(self):
        self.r.open("groupe")
        for _ in range(2 * NEED):
            self.answer(lambda use: {"recherches": 1.9 if use else 2}, "groupe")
        self.assertEqual(self.r.rows()[0]["state"], "annulée")
        self.assertIsNone(self.r.arm("groupe"))
        self.assertIsNone(self.r.open("groupe"))
        with patch.object(routes.time, "time", return_value=time.time() + routes.AGAIN + 1):
            self.assertIsNotNone(self.r.open("groupe"))

    def test_reponses_a_cote(self):
        self.r.open("groupe")
        before = False
        for _ in range(5):
            before = self.answer(lambda use: {"recherches": .1 if use else 2}, "groupe", missed=before)
        self.assertIn("à côté", self.r.rows()[0]["why"])

    def test_en_service_puis_inutile(self):
        self.r.open("groupe", state="active")
        for _ in range(40):
            self.answer(lambda use: {"recherches": 2}, "groupe")
        self.assertEqual(self.r.rows()[0]["state"], "annulée")

    def test_debut_garde_compare_par_groupes_et_a_longueur_egale(self):
        self.r.open("debut", "ia")
        used = [self.answer(lambda use: {"lecture": 2 if use else 5}, "debut", "ia") for _ in range(8)]
        self.assertEqual(used, [True] * 4 + [False] * 4)
        r = self.r.routes["debut:" + key("ia")]
        self.assertEqual((len(r["with"]), len(r["without"])), (3, 3))     # le premier de chaque groupe ne compte pas

    def test_eteintes_ou_tout_arreter(self):
        self.r.open("groupe")
        self.paused = True
        self.assertIsNone(self.r.arm("groupe"))
        self.paused = False
        self.r.configure({"on": False})
        self.assertIsNone(self.r.arm("groupe"))
        for _ in range(6):
            self.answer(lambda _: {"lecture": 20})
        self.assertEqual(len(self.r.rows()), 1)

    def test_reponse_arretee_ne_compte_pas(self):
        self.answer(lambda _: {"lecture": 20}, cancelled=True)
        self.assertEqual(self.r.times, [])

    def test_aucun_texte_sur_le_disque(self):
        self.r.keep_answer("Mon mot secret est abracadabra", 3, 9, "x")
        self.r.learn_web("Mon mot secret est abracadabra", False, False)
        for f in list(self.r.file.parent.glob("*.json")) + list((self.r.file.parent / "reflexes").iterdir()):
            self.assertNotIn("abracadabra", f.read_text(encoding="utf-8"))

    def test_reponse_gardee(self):
        rows = [{"id": 8, "role": "user", "content": "Q"}, {"id": 9, "role": "assistant", "content": "La réponse"}]
        memory = SimpleNamespace(messages=lambda chat: rows if chat == 3 else [])
        self.r.keep_answer("Comment faire une crêpe ?", 3, 9, "réglages")
        self.assertEqual(self.r.answer("comment faire  une crêpe", "réglages", memory)[0], "La réponse")
        self.assertIsNone(self.r.answer("comment faire une crêpe", "autres", memory)[0])
        rows.clear()                                                    # discussion supprimée
        self.assertIsNone(self.r.answer("comment faire une crêpe", "réglages", memory)[0])
        self.assertEqual(self.r.rows(), [])

    def test_reseau_internet(self):
        c = Clock()
        self.assertFalse(self.r.skip_web("explique les fractions", False, c))        # aucun réseau : l'IA décide
        self.net.state["tasks"]["web"]["active"] = 1
        for said, skips in (("non", 9), ("oui", 0), (None, 0)):
            self.r.routes.clear()
            with patch.object(self.net, "predict", return_value=said):
                self.assertEqual(sum(self.r.skip_web("explique les fractions", False, Clock()) for _ in range(10)), skips)

    def test_preparation(self):
        loaded = []
        engine = SimpleNamespace(holds=lambda m, c: False, prepare=lambda m, c: loaded.append((m, c)))
        share = SimpleNamespace(halted=False, short=False, lock=SimpleNamespace(locked=lambda: False))
        self.assertFalse(self.r.prepare(engine, share, "ia", 8192))       # pas de route : rien ne se charge
        self.r.open("avance", "ia")
        self.assertTrue(self.r.prepare(engine, share, "ia", 8192))
        self.r.loading.join(5)
        self.assertEqual(loaded, [("ia", 8192)])
        c = Clock()
        self.r.ready("ia", c)
        self.assertEqual(c.arms, {"avance:" + key("ia"): (True, False)})
        self.assertFalse(self.r.prepare(engine, share, "ia", 8192))       # message suivant sans préparation, pour comparer
        share.short = True
        self.assertFalse(self.r.prepare(engine, share, "ia", 8192))

    def test_chronometre(self):
        c = Clock()
        c.spent = {"decision": 5.0}
        c.last -= 30
        Routes.split(c, [{"json": True, "load": 4, "read": .2}, {"json": False, "load": 0, "read": 10}])
        self.assertAlmostEqual(c.spent["chargement"], 4, 1)
        self.assertAlmostEqual(c.spent["decision"], 1, 1)
        self.assertAlmostEqual(c.spent["lecture"], 10, 1)
        self.assertAlmostEqual(c.spent["ecriture"], 20, 1)


class ScreenTests(test_plus.Base):
    def test_dans_la_3d_et_les_boutons(self):
        r = self.state.routes
        r.open("groupe")
        self.state.neural_live.at = None
        d = self.state.neural_live.view()
        by = {n[0]: i for i, n in enumerate(d["nodes"])}
        ident = "route:" + r.rows()[0]["id"]
        self.assertEqual(d["nodes"][by[ident]][1], "routes")
        self.assertEqual({j for i, j, k in d["links"] if i == by[ident] and k == 12}, {by["s:skills"], by["s:memoire"]})
        post = self.state.plus.post
        self.assertEqual(post("routes/switch", {"id": r.rows()[0]["id"]})["routes"][0]["state"], "coupée")
        self.assertEqual(post("routes/forget", {})["routes"], [])
        self.assertIs(post("routes/prepare", {"text": "bonjour à toi"})["ready"], False)          # allumées : l'appel va jusqu'au bout (v0.85.1)
        self.assertEqual(post("routes/prepare", {"text": "bonjour", "model": "en-ligne:x/y"}), {"ready": False})
        self.assertFalse(post("routes/config", {"on": False})["on"])
        self.assertEqual(post("routes/prepare", {"text": "bonjour à toi"}), {"ready": False})

    def ask(self, text, chat, **kw):
        return self.post("/api/chat", {"chat": chat, "message": text, "model": "auto", **kw})

    def test_discussion_entiere(self):
        self.state.evolutive.config["expert_chat"] = False
        chat = self.state.memory.new_chat()
        d = self.ask("Explique la division euclidienne", chat)
        self.assertEqual(d["metadata"]["routes"], [])
        self.assertEqual(len(self.state.routes.times), 1)
        head = self.local.seen[-1][0][0]["content"]
        # Même discussion par la route : le début ne change pas, les consignes arrivent avec la demande.
        self.state.routes.open("debut", "local:8b")
        self.state.routes.open("groupe")
        for question in ("Et la multiplication ?", "Donne une méthode de calcul posé"):
            d = self.ask(question, chat, skills_mode="off")
            self.assertIn("Début gardé", d["metadata"]["routes"])
        a, b = (seen[0] for seen in self.local.seen[-2:])
        self.assertEqual(a[0], b[0])
        self.assertEqual(a[1:len(a) - 1], b[1:len(a) - 1])
        self.assertTrue(b[-1]["content"].rstrip().endswith("posé") or "Donne une méthode de calcul posé" in b[-1]["content"])
        # Rien ne change d'une question à l'autre : rien ne part à la fin, l'IA n'a donc rien à relire en plus.
        self.assertNotIn("CONSIGNES D'ATLAS", a[-1]["content"])
        with patch.object(self.state.core, "brief", lambda text: "APPAREILS : un téléphone relié."):
            self.ask("Et une division avec des décimales ?", chat, skills_mode="off")
        c = self.local.seen[-1][0]
        self.assertEqual(c[0], b[0])
        self.assertIn("CONSIGNES D'ATLAS", c[-1]["content"])
        self.assertIn("un téléphone relié", c[-1]["content"])
        self.assertLessEqual(len(b[0]["content"]), len(head) + 50)

    def test_tres_petite_ia_sans_debut_garde(self):
        """Avec une très petite IA, la route « Début gardé » ne sert pas : elle ne doit pas s'ouvrir et bloquer les autres."""
        r = self.state.routes
        for model, steady in (("mini", False), ("grande", True)):
            for _ in range(6):
                c = Clock()
                c.steady, c.size = steady, 1000
                c.spent["lecture"] = 9
                r.finish(c, model=model, follow=True)
            self.assertEqual([x["label"] for x in r.routes.values()], ["grande"] if steady else [])
        for _ in range(6):                                                # une autre IA n'attend pas la fin de cet essai
            c = Clock()
            c.size, c.spent["lecture"] = 1000, 9
            r.finish(c, model="autre", follow=True)
        self.assertEqual([x["label"] for x in r.routes.values()], ["grande", "autre"])

    def test_reponse_gardee_dans_le_chat(self):
        self.state.evolutive.config["expert_chat"] = False
        chat = self.state.memory.new_chat()
        self.local.answers = ["Une réponse utile."]
        self.ask("Explique la division euclidienne", chat)
        row = self.state.memory.messages(chat)[1]
        self.post("/api/plus/routes/keep", {"chat": chat, "message": row["id"]})
        asked = len(self.local.seen)
        d = self.ask("explique la division euclidienne ?", self.state.memory.new_chat())
        self.assertEqual(d["answer"], "Une réponse utile.")
        self.assertTrue(d["metadata"]["kept"])
        self.assertEqual(len(self.local.seen), asked)                     # aucune IA appelée
        self.ask("Explique la division euclidienne", self.state.memory.new_chat(), again=True)
        self.assertEqual(len(self.local.seen), asked + 1)                 # « Régénérer »
        self.post("/api/plus/routes/keep", {"chat": chat, "message": 999}, 400)

    def test_internet_evite_par_le_reseau(self):
        self.state.evolutive.config["expert_chat"] = False
        self.state.plus.reflexes.state["tasks"]["web"]["active"] = 1
        with patch.object(self.state.plus.reflexes, "predict", lambda task, x, sure=.6: "non" if task == "web" else None):
            d = self.ask("Explique la division euclidienne", self.state.memory.new_chat(), web_mode="auto")
        self.assertEqual(len(self.local.seen), 1)                         # la réponse seule, sans la question « faut-il chercher ? »
        self.assertEqual(d["metadata"]["routes"], ["Décision Internet"])
        self.local.answers = [{"search": False, "query": ""}, "Bonjour"]
        self.state.plus.reflexes.state["tasks"]["web"]["active"] = 0
        self.ask("Explique la division euclidienne", self.state.memory.new_chat(), web_mode="auto")
        self.assertEqual([r["y"] for r in self.state.plus.reflexes.data["web"]], ["non"])


if __name__ == "__main__":
    unittest.main()
