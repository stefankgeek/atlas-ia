"""v0.83.0 : Atlas connaît son activité. Les faits viennent de son état réel, les prévisions sont annoncées comme telles, les réparations sont vérifiées."""
import json
import random
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from atlas import conscience
from atlas.conscience import intent, period, span
from atlas.reflexes import Net, train
from tests import test_plus

NOW = ("Que fais-tu en ce moment ?", "tu fais quoi là", "que fait tu", "Qu'est-ce que tu fais ?", "Où en est l'index ?", "où en sont les fiches ?", "Es-tu en train de créer des fiches ?", "Sur quoi travailles-tu ?", "que se passe-t-il ?", "sais tu ce qui se passe en temps réel ?")
PAST = ("Qu'as-tu fait aujourd'hui ?", "qu'est-ce que tu as fait cette nuit ?", "Qu'as-tu appris hier ?", "Résume ta journée", "Qu'est-ce que tu as fait ?")
STUCK = ("Pourquoi l'index n'avance pas ?", "pourquoi tu ne fais rien ?", "Pourquoi les fiches sont bloquées ?", "Qu'est-ce qui bloque ton travail ?")
OTHER = ("Bonjour", "Donne-moi une recette de crêpes", "Pourquoi mon script Python n'avance pas ?", "Que se passe-t-il dans le monde ?", "Pourquoi le ciel est bleu ?", "Qu'est-ce que tu fais si je te donne un fichier ?", "Que fait ce code ?", "Comment créer un index en SQL ?",
         "Écris un texte sur ce qui se passe quand on dort", "tu fais quoi dans la vie ?", "Quel est le bilan de l'année 2025 ?", "pourquoi ma voiture est arrêtée ?")


class QuestionTests(unittest.TestCase):
    def test_questions_reconnues(self):
        for kind, rows in (("maintenant", NOW), ("passe", PAST), ("bloque", STUCK), ("", OTHER)):
            for q in rows:
                self.assertEqual(intent(q), kind, q)

    def test_periodes(self):
        noon = time.mktime((2030, 5, 15, 12, 0, 0, 0, 0, -1))
        self.assertEqual(period("qu'as-tu fait aujourd'hui", noon)[:2], (noon - 43200, noon))
        self.assertEqual(period("hier", noon)[:2], (noon - 43200 - 86400, noon - 43200))
        self.assertEqual(period("cette nuit", noon)[:2], (noon - 15 * 3600, noon - 4 * 3600))
        self.assertEqual([span(s) for s in (30, 300, 1200, 4000, 9999)], [n for _, n in conscience.SPANS])


class AwarenessTests(test_plus.Base):
    def setUp(self):
        super().setUp()
        self.t = time.mktime((2030, 5, 15, 12, 0, 0, 0, 0, -1))
        self.me = self.state.conscience
        self.me.clock = lambda: self.t
        self.notes, self.extra = [], []
        self.state.plus.notices.add = lambda title, text, **k: self.notes.append((title, text))
        self.exam = self.state.exam
        ready = patch.object(self.state.engine, "ready", lambda: True)
        ready.start()
        self.ready = ready

    def tearDown(self):
        self.exam.running = False
        for p in [*self.extra[::-1], self.ready]:
            p.stop()
        self.state.engine.child = None
        super().tearDown()

    def run_exam(self, message):
        self.exam.running, self.exam.message = True, message

    def look(self, seconds=5, times=1):
        for _ in range(times):
            self.t += seconds
            self.me.look()

    def ask(self, text):
        chat = self.post("/api/chats/new")["id"]
        return chat, self.post("/api/chat", {"chat": chat, "message": text})

    def test_que_fais_tu(self):
        _, r = self.ask("Que fais-tu en ce moment ?")
        self.assertIn("Aucun travail de fond", r["answer"])
        self.assertTrue(r["metadata"]["conscience"])
        self.run_exam("Question 12 sur 48")
        _, r = self.ask("Que fais-tu en ce moment ?")
        self.assertIn("**Examen** : en cours, Question 12 sur 48 (25 %)", r["answer"])
        self.assertNotIn("Réponse en cours", r["answer"])
        self.assertEqual(self.local.seen, [])                      # aucune IA n'a été interrogée

    def test_un_travail_nomme(self):
        self.run_exam("Question 12 sur 48")
        self.assertNotIn("Rien en cours", self.me.now("où en est l'examen ?"))
        said = self.me.now("où en est l'index ?")
        self.assertIn("Rien en cours pour « Index de la mémoire »", said)
        self.assertIn("Examen", said)

    def test_journal_et_bilan(self):
        self.run_exam("Question 1 sur 48")
        self.look()
        self.run_exam("Question 40 sur 48")
        self.look(600)
        self.assertIn("à ce rythme", self.me.now())
        self.exam.running = False
        self.look(5)
        self.assertEqual(self.me.done, [])                         # il peut repartir : on attend un peu
        self.look(120)
        self.assertEqual((self.me.done[-1]["name"], self.me.done[-1]["state"], self.me.done[-1]["to"]), ("Examen", "fini", 40))
        _, r = self.ask("Qu'as-tu fait aujourd'hui ?")
        self.assertIn("Examen : 10 minutes de travail, 39 de plus", r["answer"])
        self.assertEqual(len(self.state.plus.reflexes.data["duree"]), 1)
        self.assertEqual(self.state.plus.reflexes.data["duree"][0]["y"], "10 à 30 minutes")
        again = conscience.Awareness(self.state, self.me.clock)    # relu depuis le disque
        self.assertEqual(again.done, self.me.done)

    def test_atlas_ferme_pendant_un_travail(self):
        self.run_exam("Question 1 sur 48")
        self.look()
        self.me.save()
        again = conscience.Awareness(self.state, self.me.clock)
        self.assertEqual((again.done[-1]["state"], again.done[-1]["why"]), ("coupé", "Atlas s'est fermé"))

    def test_un_echec_est_dit_et_annonce(self):
        self.run_exam("Question 1 sur 48")
        self.look(5, 6)
        with self.state.memory.connect() as c:
            c.execute("INSERT INTO exam_runs(created,version,state,why,results) VALUES(1,'v','echec','Le modèle a changé','[]')")
        self.exam.running = False
        self.look(200)
        self.assertEqual(self.notes, [("Examen s'est arrêté", "Le modèle a changé")])
        self.assertIn("Le modèle a changé", self.me.past())

    def test_pourquoi_ca_n_avance_pas(self):
        self.assertIn("aucun travail de fond", self.me.blocked())
        self.run_exam("Question 3 sur 48")
        self.exam.resting = True
        self.assertIn("Tu te sers du PC", self.me.blocked("Pourquoi l'examen n'avance pas ?"))
        self.exam.resting = False
        self.assertIn("Rien n'est bloqué", self.me.blocked())
        self.look()
        self.t += 1300
        said = self.me.blocked()
        self.assertIn("aucun signe d'avancée depuis 22 minutes", said)
        self.assertIn("Je ne connais pas la raison", said)
        self.state.power.config["paused"] = True
        self.assertIn("« Tout arrêter »", self.me.blocked())

    def test_au_milieu_d_une_discussion(self):
        self.assertIsNone(self.me.answer("Que se passe-t-il ?", follow=True))
        self.assertIsNone(self.me.answer("Qu'est-ce que tu as fait ?", follow=True))
        self.assertTrue(self.me.answer("Qu'as-tu fait aujourd'hui ?", follow=True))
        self.assertTrue(self.me.answer("Que fais-tu en ce moment ?", follow=True))

    def test_une_panne_de_lecture_laisse_l_ia_repondre(self):
        with patch.object(self.me, "works", side_effect=OSError("disque")), patch("sys.stderr"):
            self.assertIsNone(self.me.answer("Que fais-tu en ce moment ?"))
            self.assertEqual(self.me.brief("Que fais-tu en ce moment ?"), "")

    def test_l_ia_locale_recoit_l_etat(self):
        self.run_exam("Question 12 sur 48")
        self.assertIn("Examen", self.me.brief("Atlas, explique ce que tu as en cours et si c'est utile"))
        self.assertEqual(self.me.brief("Donne-moi une recette de crêpes"), "")

    def test_ce_n_etait_pas_ma_question(self):
        q = "Que se passe-t-il ?"
        chat, r = self.ask(q)
        mid = self.state.memory.messages(chat)[-1]["id"]
        self.post("/api/plus/conscience/avis", {"chat": chat, "message": mid, "ok": False})
        self.assertIsNone(self.me.answer(q))
        self.assertEqual(self.state.plus.reflexes.data["etat"][-1]["y"], "autre")
        stored = "".join(p.read_text(encoding="utf-8") for p in [*self.me.dir.iterdir(), *self.state.plus.reflexes.dir.iterdir()])
        self.assertNotIn(q, stored)                                # seulement une empreinte
        self.post("/api/plus/conscience/avis", {"chat": chat, "message": mid, "ok": True})
        self.assertTrue(self.me.answer(q))

    def test_corriger_le_sujet(self):
        chat, r = self.ask("Dis-moi une chose")
        mid = self.state.memory.messages(chat)[-1]["id"]
        self.assertIn("etat", [s["id"] for s in self.get("/api/plus/reflexes")["subjects"]])
        self.post("/api/plus/reflexes/subject", {"chat": chat, "message": mid, "subject": "etat"})
        self.assertEqual(self.state.plus.reflexes.data["etat"][-1]["y"], "etat")
        self.assertEqual(self.state.plus.reflexes.data["sujet"], [])

    def test_prevision_comparee_a_la_realite(self):
        self.run_exam("Question 1 sur 48")
        self.look(5)
        self.run_exam("Question 5 sur 48")
        self.look(conscience.WINDOW)
        self.look(conscience.WINDOW)
        self.assertEqual([r["y"] for r in self.state.plus.reflexes.data["avance"]], ["avance", "sur place"])
        self.look(3 * conscience.WINDOW)                           # PC en veille : rien à apprendre
        self.assertEqual(len(self.state.plus.reflexes.data["avance"]), 2)

    def test_une_prevision_est_annoncee_comme_telle(self):
        self.exam.running, self.exam.message = True, "Préparation"
        self.look()
        with patch.object(self.state.plus.reflexes, "predict", lambda task, x, sure=.6: "2 à 10 minutes" if task == "duree" else None):
            self.assertIn("Mon estimation, pas un relevé : d'habitude, un travail comme celui-ci prend 2 à 10 minutes", self.me.now())

    def test_appareil_parti_en_plein_travail(self):
        d = {"id": "x", "name": "Portable", "state": "calcule", "work": "Manche 1", "via": "parc", "connected": True}
        with patch.object(self.state.core, "devices", lambda: [d]):
            self.me._devices(self.t)
            d = {**d, "state": "absent", "work": "", "connected": False}
            queue = {"rows": [{"label": "Manche 1", "state": "encours", "device": "pc"}], "done": []}
            with patch.object(self.state.parc.queue, "view", lambda: queue):
                self.me._devices(self.t)
        self.assertEqual(self.notes, [("Portable s'est déconnecté", "Son travail « Manche 1 » est repris par ce PC.")])
        self.assertIn("Portable : déconnecté", self.me.past())

    def test_les_avis_sont_rares_et_se_coupent(self):
        self.assertTrue(self.me.tell("a", "A", "x"))
        self.assertFalse(self.me.tell("a", "A", "x"))
        for k in "bcd":
            self.me.tell(k, k, "x")
        self.assertFalse(self.me.tell("e", "E", "x"))
        self.t += 4000
        self.post("/api/plus/conscience/config", {"alerts": False})
        self.assertFalse(self.me.tell("f", "F", "x"))
        self.assertEqual(len(self.notes), 4)

    # ----- se réparer
    def stop_engine(self, start):
        e = self.state.engine
        alive = {"on": True}
        e.child, e.closing = SimpleNamespace(poll=lambda: None if alive["on"] else 1), False
        for name, fn in (("ready", lambda: alive["on"]), ("start", lambda: start(alive))):
            p = patch.object(e, name, fn)
            p.start()
            self.extra.append(p)
        self.look()
        alive["on"] = False
        return alive

    def test_le_moteur_repart(self):
        self.stop_engine(lambda alive: alive.update(on=True))
        self.look()
        self.assertEqual(self.notes, [])                           # d'abord vérifier que ça tient
        self.look(70)
        self.assertEqual(self.notes[0][0], "Problème réparé")
        self.assertEqual(self.me.cures, {"moteur": {"redemarrer": [1, 1]}})
        self.assertIn("Réparé tout seul", self.me.past())

    def test_il_abandonne_et_le_dit(self):
        calls = []
        self.stop_engine(lambda alive: calls.append(1))
        self.look()
        self.look(400)
        self.look(400, 4)
        self.assertEqual(len(calls), 1)                            # un seul remède existe : il n'insiste pas
        self.assertIn("sans succès", self.notes[0][1])
        self.assertEqual(self.me.cures["moteur"]["redemarrer"], [0, 1])

    def test_arret_voulu_ou_tout_arreter(self):
        calls = []
        self.stop_engine(lambda alive: calls.append(1))
        self.state.engine.closing = True
        self.look()
        self.state.engine.closing = False
        self.state.power.config["paused"] = True
        self.look()
        self.assertEqual((calls, self.me.trying), ([], {}))

    def test_sans_reparation_il_previent_seulement(self):
        calls = []
        self.stop_engine(lambda alive: calls.append(1))
        self.me.configure({"repair": False})
        self.look()
        self.assertEqual(calls, [])
        self.assertIn("Se réparer tout seul", self.notes[0][1])

    def test_mini_datacenter_suit_le_travail_en_cours(self):
        parc = self.state.parc
        parc.strategy.message = parc.strategy.error = "Aucun essai n'a réussi."      # reste d'un ancien essai
        learning = parc.learning
        learning.running, learning.error = True, ""
        try:
            for done in range(4):
                learning.message = f"Intensif : 1 réseau en même temps, {done} terminés."
                self.look(conscience.STILL - 60)
            self.assertEqual(self.notes, [])
            self.look(conscience.STILL)                            # là, plus rien n'avance
            self.assertIn("n'a pas bougé", self.notes[0][0])
            self.notes.clear()
        finally:
            learning.running = False
        self.look(conscience.GAP + 5)
        self.assertEqual(self.notes, [])                           # l'ancienne erreur n'est pas la sienne
        self.assertEqual(self.me.done[-1]["state"], "fini")

    def test_mini_datacenter_dit_la_vraie_erreur(self):
        learning = self.state.parc.learning
        learning.running = True
        self.look(times=5)
        learning.running, learning.error = False, "Aucun appareil n'a rendu son travail."
        self.look(conscience.GAP + 5)
        self.assertIn("Aucun appareil", self.notes[0][1])

    def test_une_ia_de_l_index_n_est_pas_repartie(self):
        strategy = self.state.parc.strategy
        with patch.object(strategy, "files", lambda name: (["x.gguf"], ["embedding"])), self.assertRaisesRegex(ValueError, "index de la mémoire"):
            strategy.launch("petite-ia")
        self.assertFalse(strategy.running)

    def test_une_etape_figee_est_refaite(self):
        self.run_exam("Question 3 sur 48")
        self.state.share.holder = self.exam
        try:
            self.look()
            with patch.object(self.state.share, "rest") as rest:
                self.state.engine.partial = "un début"             # l'IA écrit : ce n'est pas figé
                self.look(conscience.STILL)
                rest.assert_not_called()
                self.look(conscience.STILL)
                rest.assert_called_once_with(self.exam)
        finally:
            self.state.share.holder = None
            self.state.engine.partial = ""

    def test_ce_qui_a_marche_passe_en_premier(self):
        self.assertEqual(self.me.order("immobile"), ["refaire", "recharger"])
        self.me.cures = {"immobile": {"refaire": [0, 3], "recharger": [2, 2]}}
        self.assertEqual(self.me.order("immobile"), ["recharger", "refaire"])
        self.assertEqual(self.me.order("immobile", ["recharger"]), ["refaire"])

    def test_eteint_et_oublier(self):
        self.run_exam("Question 3 sur 48")
        self.post("/api/plus/conscience/config", {"on": False})
        self.look(5, 3)
        self.assertEqual((self.me.open, self.me.done), ({}, []))
        self.assertIn("Examen", self.me.now())                     # il répond toujours
        self.post("/api/plus/conscience/config", {"on": True})
        self.me.note("Réparation", "réparé", "essai")
        view = self.post("/api/plus/conscience/oublier")
        self.assertEqual((view["today"], view["kept"]), ([], 0))
        self.assertFalse((self.me.dir / "journal.jsonl").exists())
        json.dumps(self.get("/api/plus/conscience"))


class LinkTests(test_plus.Base):
    def test_un_reseau_ecoute_un_autre(self):
        """La bonne réponse dépend de ce qu'un premier réseau a déjà compris : la liaison doit gagner l'examen, puis survivre à une relecture du disque."""
        r, rand = self.state.plus.reflexes, random.Random(3)
        r.state["salt"] = "essai"                                  # mêmes numéros de mots à chaque passage
        groups = {"court": [f"c{i}" for i in range(100)], "long": [f"l{i}" for i in range(100)]}
        rows = [(k, r.features("", rand.sample(groups[k], 1))) for k in rand.choices(list(groups), k=900)]
        first = Net(["court", "long"], 8)
        train(first, [{"x": x, "y": k} for k, x in rows])
        s = r.state["tasks"]["duree"]
        (r.dir / "duree-1.json").write_text(json.dumps(first.dump()), encoding="utf-8")
        s.update(active=1, version=1)
        linked = Net(["avance", "sur place"], 8)
        linked.links = [("duree", 1)]
        few = [{"x": x, "y": "avance" if k == "court" else "sur place"} for k, x in rows]
        heard = [{**f, "x": r.heard(linked.links, f["x"])} for f in few]
        self.assertTrue(all(len(h["x"]) == len(f["x"]) + 1 for h, f in zip(heard, few)))
        for f in few[:80]:
            r.add("avance", f["x"], f["y"], "avance")
        self.assertTrue(r.improve("avance"))
        kept = r.net("avance", r.state["tasks"]["avance"]["trial"])
        self.assertEqual([tuple(x) for x in kept.links], [("duree", 1)])
        self.assertGreater(sum(r.ask(kept, f["x"])[0] == f["y"] for f in few[80:]) / 820, .85)
        r.nets.clear()
        again = r.net("avance", 1)
        self.assertEqual(again.links, [("duree", 1)])
        r.state["tasks"]["avance"].update(active=1, trial=0)
        r.state["tasks"]["duree"]["active"] = 1
        self.assertIn(("reflexe:duree", "reflexe:avance"), [(d[0], d[1]) for d in self.links()])
        r.forget("duree")                                          # la source disparaît : il répond encore
        self.assertIn(r.ask(again, few[0]["x"])[0], ("avance", "sur place"))

    def links(self):
        from atlas.neural_live.carte import LINKS
        found = []

        class Map:
            index = {}
            node = staticmethod(lambda *a, **k: None)
            link = staticmethod(lambda a, b, kind, *rest: found.append((a, b, LINKS[kind])))
        try:
            self.state.neural_live._learning(Map)
        except Exception:                                          # la suite de la vue n'est pas l'objet de cet essai
            pass
        return found


if __name__ == "__main__":
    unittest.main()
