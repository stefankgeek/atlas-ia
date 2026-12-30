"""v0.69.0 : tableau de notes, mêmes questions pour Atlas et d'autres IA. Aucun vrai modèle, aucune connexion."""
import threading
import unittest
from unittest.mock import patch

from atlas import __version__
from atlas import tableau_questions as tq
from atlas.background import EngineShare
from atlas.experience import exam_keys
from atlas.ollama import OllamaError
from atlas.online import Refused
from atlas.tableau import order
from tests.test_memory_training import wait_for
from tests.test_online import CLOUD, ServerBase

GOOD = [q[3] for q in tq.QUESTIONS]
NUMBER = {q[1]: i for i, q in enumerate(tq.QUESTIONS)}


class QuestionTests(unittest.TestCase):
    def test_la_serie_ne_change_pas_en_silence(self):
        """Une question, une correction ou la consigne modifiée : augmente SERIES et mets cette empreinte à jour."""
        self.assertEqual((tq.SERIES, tq.fingerprint()), (1, "aefe4e89cd01"))
        self.assertEqual((len(tq.QUESTIONS), len(set(NUMBER)), len(tq.DOMAINS)), (40, 40, 8))
        self.assertEqual({sum(q[0] == d for q in tq.QUESTIONS) for d in tq.DOMAINS}, {5})

    def test_bonnes_reponses_verifiees_par_le_calcul(self):
        prime = lambda n: all(n % k for k in range(2, n))
        shop = {"calcul": [48 * 37, 240 * .85 * 1.1, 3.5 * 84, 0x2F, sum(map(prime, range(11, 30)))],
                "ohms": [(5 - 2) / .015, 1 / (1 / 100 + 1 / 300), 9 * 1000 / 3000, 10 * 10 ** 2],
                "vélos": [3 * 12, next(n for n in range(1, 99) if 20 + 12 * n < 18 * n)]}
        expected = lambda a, b: [q[2][1] for q in tq.QUESTIONS[a:b]]
        for got, want in ((expected(0, 5), shop["calcul"]), (expected(25, 29), shop["ohms"]), (expected(31, 33), shop["vélos"])):
            for a, b in zip(got, want, strict=True):
                self.assertAlmostEqual(a, b)
        self.assertEqual("réfrigérateur".count("r"), 4)
        self.assertEqual(["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"][(2 + 100) % 7], "vendredi")
        self.assertEqual([x * x for x in range(5) if x % 2], [1, 9])
        self.assertEqual(len(bin(1000)) - 2, 10)

    def test_correction(self):
        for i, good in enumerate(GOOD):
            with self.subTest(i + 1):
                for text in (good, f"Voyons 12 et 13.\n\n**Réponse : {good}.**", f"Réponse :\n{good}"):
                    self.assertEqual(tq.grade(i, text)[0], "juste")
                self.assertEqual(tq.grade(i, "Réponse : 999 Paris")[0], "faux")
                self.assertEqual(tq.grade(i, "Réponse : je ne sais pas")[0], "juste" if tq.QUESTIONS[i][2][0] == "piege" else "sans")
                self.assertEqual(tq.grade(i, "")[0], "sans")

    def test_formes_courantes(self):
        for number, text, verdict in ((1, "Réponse : 1 776", "juste"), (1, "Réponse : 1,776", "juste"), (1, "48 × 37 = 1776, donc 1777 est faux.\nRéponse : 1775", "faux"),
                                      (2, "Réponse : 224,4 €", "juste"), (9, "Réponse : une seule", "juste"), (29, "Réponse : 1 kΩ", "juste"), (4, "Réponse : 0x2F en décimal vaut 47.", "juste"), (30, "Réponse : 1. 3.3V", "juste"), (3, "Réponse : Réponse : 294", "juste"), (29, r"Réponse : $\boxed{1000}$ ohms", "juste"),
                                      (32, "Réponse : 3 × 12 = 36 €", "juste"), (18, "Réponse : le 9 novembre 1989", "juste"), (31, "Réponse : Marlène", "faux"), (31, "Réponse : Marlène ou Joris", "faux"),
                                      (34, "Réponse : 12 h", "juste"), (34, "Réponse : 17 h 30", "faux"), (36, "Réponse : personne", "juste"), (36, "Réponse : John Nash", "faux"),
                                      (39, "Réponse : ils pèsent pareil", "juste"), (39, "Réponse : le plomb", "faux"), (40, "Réponse : 1902", "faux"), (11, "Réponse : des chevaux bleus clairs", "faux")):
            with self.subTest(number=number, texte=text):
                self.assertEqual(tq.grade(number - 1, text)[0], verdict)

    def test_reponse_collee(self):
        text = "Voici :\n```\n" + "\n".join(f"Q{i} = {a}" for i, a in enumerate(GOOD, 1)) + "\n```\nBonne lecture !"
        self.assertEqual([tq.parse(text)[i] for i in range(40)], GOOD)
        self.assertEqual(tq.parse("**Q1** : 5 Q2 = 7 Q41 = 3"), {0: "5", 1: "7 Q41 = 3"})
        self.assertTrue(all(q[1].split("\n")[-1] in tq.questionnaire() for q in tq.QUESTIONS))

    def test_ordre_des_versions(self):
        self.assertEqual(sorted(["0.70.0-exp", "0.9.1", "0.69.0-exp"], key=order), ["0.9.1", "0.69.0-exp", "0.70.0-exp"])


class ShareTests(unittest.TestCase):
    def test_la_personne_passe_avant_et_la_question_est_reposee(self):
        engine = type("E", (), {"cancel_event": threading.Event()})()
        share, job = EngineShare(engine, threading.Lock()), type("J", (), {"cut": False})()
        self.assertTrue(share.lend(job))
        got = []
        person = threading.Thread(target=lambda: got.append(share.claim(5)))
        person.start()
        self.assertTrue(engine.cancel_event.wait(5))       # la réponse en cours est coupée
        self.assertFalse(share.lend(job))
        share.give(job)
        share.lock.release()
        person.join(5)
        self.assertEqual((got, job.cut, engine.cancel_event.is_set()), ([True], True, False))
        share.lock.release()


class BoardTests(ServerBase):
    """Le vrai serveur, sa vraie adresse /api/chat, et un faux moteur qui connaît les réponses choisies."""

    def setUp(self):
        super().setUp()
        self.board, self.engine = self.state.tableau, self.state.engine
        self.board.port = self.app.server_port
        self.right, self.asked, self.hook = 40, [], None
        for name, value in {"tags": lambda: ["petite:1b", "autre:2b", "huihui_ai/qwen3-abliterated:4b-v2-q4_K_M"], "chat": self.chat_reply,
                            "resolve": lambda name="auto", ctx=0, predict=0: ("petite:1b" if name in ("", "auto") else name, ctx or 8192, predict or 1024, {"fit": True})}.items():
            p = patch.object(self.engine, name, value)
            p.start()
            self.addCleanup(p.stop)

    def chat_reply(self, model, messages, **kw):
        if kw.get("json_mode"):
            return "{}"
        user = messages[-1]["content"]
        number = next((i for q, i in NUMBER.items() if q in user), None)
        if number is None:
            return "Bonjour."
        self.asked.append((model, number, len(messages)))
        if self.hook:
            self.hook(number)
        return "Je réfléchis.\nRéponse : " + (GOOD[number] if number < self.right else "999 Paris")

    def go(self, *who):
        self.post("/api/tableau/start", {"who": list(who)})
        wait_for(lambda: not self.board.running, 60)
        return self.board.status()

    def test_atlas_passe_par_la_discussion_sans_laisser_de_trace(self):
        before = self.state.memory.list_chats()
        brief = self.state.memory.new_brief()
        s = self.go("atlas")
        self.assertEqual([(r["good"], r["wrong"], r["state"], r["version"]) for r in s["board"]], [(40, 0, "termine", __version__)], s["unfinished"])
        self.assertGreaterEqual(sum(x["model"] == "petite:1b" for x in self.board.runs()[0]["results"]), 30)
        self.assertEqual(self.state.memory.list_chats(), before)
        self.assertEqual(list(self.state.memory.brief), [brief])         # la conversation éphémère de la personne est restée
        self.assertFalse(self.state.chat_lock.locked())
        self.assertIsNone(self.state.share.holder)

    def test_ia_seule_sans_rien_d_atlas(self):
        self.right = 30
        s = self.go("autre:2b")
        self.assertEqual({(m, n) for m, _, n in self.asked}, {("autre:2b", 1)})
        r = s["board"][0]
        self.assertEqual((r["good"], r["wrong"], r["domains"]["Pièges"]), (30, 10, {"good": 0, "asked": 5}))
        self.assertIsNone(r["versus"])                                    # Atlas n'a pas encore de note

    def test_une_reponse_vide_ne_bloque_pas_la_serie(self):
        def empty(number):
            if number == 3:
                raise OllamaError("Réponse vide du modèle.")
        self.hook = empty
        s = self.go("autre:2b", "atlas")
        self.assertEqual([(r["good"], r["unsure"], r["asked"]) for r in s["board"]], [(39, 1, 40)] * 2, s["unfinished"])

    def test_arret_puis_reprise(self):
        def stop(number):
            if number == 7:
                self.hook = None
                self.board.halt()
        self.hook = stop
        s = self.go("autre:2b")
        self.assertEqual((s["board"], s["unfinished"][0]["asked"], s["unfinished"][0]["state"]), ([], 7, "interrompu"))
        s = self.go("autre:2b")
        self.assertEqual((s["board"][0]["asked"], s["unfinished"], len(self.board.runs())), (40, [], 1))
        self.assertEqual([n for _, n, _ in self.asked], [*range(8), *range(7, 40)])      # seule la question coupée est reposée

    def test_ecrire_dans_le_chat_pendant_la_serie(self):
        answers = []

        def person(number):
            if number == 5 and not answers:
                answers.append(None)
                t = threading.Thread(target=lambda: answers.append(self.post("/api/chat", {"chat": self.chat, "message": "Salut toi", "web_mode": "off"})))
                t.start()
                self.engine.cancel_event.wait(10)
        self.hook = person
        s = self.go("atlas")
        wait_for(lambda: len(answers) == 2)
        self.assertEqual(answers[1]["answer"], "Bonjour.")
        self.assertEqual(s["board"][0]["good"], 40, s["unfinished"])
        self.assertEqual([n for _, n, _ in self.asked].count(5), 2)

    def test_versions_et_ecarts(self):
        with patch("atlas.tableau.__version__", "0.9.0"):
            self.right = 20
            self.go("atlas")
        self.right = 40
        s = self.go("atlas", "autre:2b")
        self.assertEqual([(r["version"], r["good"]) for r in s["history"]], [("0.9.0", 20), (__version__, 40)])
        v = s["history"][1]["versus"]
        self.assertEqual((v["before"], v["after"], v["clear"]), (20, 40, True))
        self.assertEqual([r["who"] for r in s["board"]], ["atlas", "autre:2b"])       # l'ancienne version n'est pas dans le classement
        self.assertEqual((s["board"][1]["versus"]["after"], s["board"][1]["versus"]["clear"]), (40, False))

    def test_ia_en_ligne(self):
        self.assertIn((CLOUD, "en ligne"), [(c["who"], c["kind"]) for c in self.board.choices()])
        calls = []

        def answer(quiet, name, messages, **kw):
            calls.append(messages)
            if len(calls) == 1:
                raise Refused("quota de la minute atteint")
            return "Réponse : 999 Paris"
        with patch.object(self.state.online, "chat", answer), patch("atlas.tableau.PATIENCE", (0.1,)):
            s = self.go(CLOUD)
        self.assertEqual((s["board"][0]["wrong"], s["board"][0]["kind"]), (40, "en ligne"))
        self.assertEqual(calls[0], [{"role": "user", "content": tq.prompt(tq.QUESTIONS[0][1])}])       # rien d'autre ne part
        with patch.object(self.state.online, "chat", side_effect=Refused("quota gratuit du jour atteint")), patch("atlas.tableau.PATIENCE", (0.1,)):
            s = self.go(CLOUD)
        self.assertEqual((s["unfinished"][0]["state"], s["unfinished"][0]["why"]), ("echec", "quota gratuit du jour atteint"))
        self.assertEqual(s["board"][0]["wrong"], 40)                     # le dernier passage complet reste au classement

    def test_reponses_collees(self):
        text = "\n".join(f"Q{i} = {a}" for i, a in enumerate(GOOD[:35], 1))
        s = self.post("/api/tableau/paste", {"name": " ChatGPT ", "text": text})
        self.assertEqual([(r["label"], r["good"], r["wrong"], r["unsure"], r["kind"]) for r in s["board"]], [("ChatGPT", 35, 0, 5, "collée")])
        d = self.post("/api/tableau/detail", {"id": s["board"][0]["id"]})
        self.assertEqual((len(d["answers"]), d["answers"][0]["expected"]), (40, "1776"))
        self.post("/api/tableau/paste", {"name": "ChatGPT", "text": "Q1 = 3"}, 400)
        self.post("/api/tableau/paste", {"name": "Atlas 9", "text": text}, 400)
        self.post("/api/tableau/paste", {"name": "", "text": text}, 400)
        self.assertEqual(self.post("/api/tableau/delete", {"id": d["id"]})["board"], [])

    def test_choix_et_independance_stricte(self):
        self.assertNotIn("huihui_ai/qwen3-abliterated:4b-v2-q4_K_M", [c["who"] for c in self.board.choices()])
        for who in ([], ["absente"], "atlas"):
            self.post("/api/tableau/start", {"who": who}, 400)
        with patch.object(type(self.state.evolutive), "mode", "strict"):
            self.assertEqual([c["who"] for c in self.board.choices()], ["atlas"])
            self.assertIn("stricte", self.post("/api/tableau/start", {"who": ["autre:2b"]}, 400)["error"])
            s = self.go("atlas")
        self.assertEqual(self.asked, [])                                  # aucune IA appelée
        self.assertEqual((s["board"][0]["asked"], s["board"][0]["models"]), (40, ["sans IA"]))
        verdicts = {x["n"] + 1: x["verdict"] for x in self.board.runs()[0]["results"]}
        self.assertEqual((verdicts[1], verdicts[4], verdicts[9], verdicts[16]), ("juste", "juste", "sans", "sans"))      # calcul exact, sinon abstention

    def test_une_fois_par_version(self):
        self.board.configure({"enabled": True})
        self.assertTrue(self.board.tick())
        wait_for(lambda: not self.board.running, 60)
        self.board.last_run = 0
        self.assertFalse(self.board.tick())
        with patch("atlas.tableau.__version__", "9.0.0"):
            self.assertTrue(self.board.tick())
            self.board.halt()
            wait_for(lambda: not self.board.running, 60)

    def test_jamais_appris(self):
        from atlas.experience import digest_question
        keys = exam_keys(self.state.memory)
        self.assertTrue(all(digest_question(q) in keys and digest_question(tq.prompt(q)) in keys for q in NUMBER))


if __name__ == "__main__":
    unittest.main()
