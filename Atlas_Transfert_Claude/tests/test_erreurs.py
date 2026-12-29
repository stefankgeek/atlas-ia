"""Atlas apprend de ses erreurs (v0.69.0) : repérer une correction, la relire, la surveiller et la réviser. Faux moteur, aucun réseau."""
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas import assistant, erreurs, memory_training
from atlas.background import EngineShare
from atlas.erreurs import Erreurs, contrast, grade, original, read, same
from atlas.experience import BENCH, Experience, digest_question
from atlas.memory import Memory

ESP = "Quelle est la tension d'alimentation d'un ESP32 ?"
FIX = "non, c'est 3,3 V, pas 5 V"


def talk(*texts):
    return [{"role": "assistant" if i % 2 else "user", "content": t, "metadata": {}} for i, t in enumerate(texts)]


class Engine:
    last_metrics, last_thinking, last_tool_calls, think_note, tools_note = {}, "", [], "", ""

    def __init__(self):
        self.calls, self.say, self.cancel_event = [], lambda system, user: "Réponse.", threading.Event()

    def tags(self):
        return ["faux"]

    def resolve(self, model="auto", *_):
        return "faux", 8192, 2048, {}

    def chat(self, model, messages, **options):
        self.calls.append(messages)
        text = self.say(messages[0]["content"], messages[-1]["content"])
        return json.dumps(text if isinstance(text, dict) else {"answer": text}) if options.get("json_mode") else text


class Lire(unittest.TestCase):
    def test_phrases_retenues(self):
        for text, good in ((FIX, "c'est 3,3 V"), ("c'est faux, la capitale est Canberra", "la capitale est Canberra"), ("Tu te trompes : il date de 1998", "il date de 1998"),
                           ("La bonne réponse est 42.", "42."), ("cest faux sa fait 419", "sa fait 419"), ("t'as faux c'est 12", "c'est 12"),
                           ("ce n'est pas 5 V mais 3,3 V", "3,3 V"), ("non, pas 5 V, 3,3 V", "3,3 V")):
            found = read(text, "Il faut 5 V.")
            self.assertEqual((found or [""])[0], "retenue", text)
            self.assertEqual(contrast(found[1])[0], good, text)

    def test_phrases_proposees(self):
        for text in ("non c'est 1998", "en fait c'est Canberra", "non, il y en a 12 au lieu de 10"):
            self.assertEqual((read(text, "Autre chose.") or [""])[0], "proposée", text)

    def test_phrases_ignorees(self):
        for text in ("non", "c'est faux", "non merci", "non, ce n'est pas ce que je demande", "non fais-le en bleu", "non, je voulais dire l'ESP32-S3", "c'est pas Sydney", "mais pourquoi ?",
                     "je préfère le rouge, pas le bleu", "non, tu n'as pas compris", "non c'est nul", "je ne mange pas de viande", "erreur 404 sur la page", "= 3+4", "tu te trompes, c'est bien 5 V ?",
                     "c'est faux, corrige le tableau", "le pinout ne semble pas détaillé correctement"):
            self.assertIsNone(read(text, "La capitale est Sydney, sous 5 V."), text)

    def test_question_de_depart(self):
        self.assertEqual(original(talk(ESP, "5 V.", "c'est faux", "5 V.", "c'est faux, c'est 3,3 V")), (ESP, True))
        asked, alone = original(talk("Parle-moi de la tour Eiffel à Paris", "Oui.", "et elle mesure combien ?"))
        self.assertIn("tour Eiffel", asked)
        self.assertTrue(alone)
        self.assertFalse(original(talk("Que dit ce contrat ?\n\n📎 contrat.pdf"))[1])


class Juger(unittest.TestCase):
    def test_nombres_et_mots(self):
        right = "c'est 3,3 V, pas 5 V"
        for answer, expected in (("Il faut 3,3 V.", (True, False)), ("3.3V et non 5 V", (True, False)), ("Alimente-le en 5V.", (False, True)), ("5 V, pas 3,3 V", (False, True)),
                                 ("Entre 3 et 3,6 V", (False, False)), ("3,3 V ou 5 V", (None, False))):
            self.assertEqual(grade(ESP, right, answer), expected, answer)
        self.assertEqual(grade("Capitale de l'Australie ?", "Canberra, pas Sydney", "C'est Sydney."), (False, True))
        self.assertEqual(grade("Capitale de l'Australie ?", "Canberra, pas Sydney", "Canberra !"), (True, False))
        self.assertIsNone(grade("Pourquoi le ciel est bleu ?", "La lumière bleue est plus diffusée par l'air", "À cause de Rayleigh.")[0])

    def test_meme_question(self):
        self.assertEqual(same("Quelle est la capitale de l'Australie ?", "c'est quoi la capitale de l'australie"), 2)
        self.assertEqual(same(ESP, "quelle tension d'alimentation pour l'esp32 dans mon montage de lampe"), 1)
        for a, b in (("Quelle est la capitale de l'Australie ?", "capitale de l'Autriche ?"), ("Combien font 12 fois 7 ?", "combien font 12 fois 8"), ("tension d'un ESP32-S3", "tension d'un ESP32-C3"),
                     ("Population de Paris", "population de Paris en 1900"), (ESP, "bonjour")):
            self.assertEqual(same(a, b), 0, b)


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.memory, self.engine = Memory(self.path / "a.sqlite3"), Engine()
        self.experience = Experience(self.memory)
        self.m = Erreurs(self.path, self.memory, EngineShare(self.engine, threading.Lock()), self.experience)
        self.addCleanup(self.m.close)

    def notes(self):
        return [(n["kind"], n["title"]) for n in self.memory.list_notes()]

    def done(self):
        self.m.worker.join(timeout=10)
        self.assertFalse(self.m.running)


class Fiches(Base):
    def test_correction_dans_la_discussion(self):
        got = self.m.from_chat(FIX, talk(ESP, "Un ESP32 s'alimente en 5 V."))
        self.assertEqual((got["etat"], got["question"], got["solo"]), ("retenue", ESP, True))
        row = self.m.row(got["key"])
        self.assertEqual((row["right"], row["validated"], row["wrong"]), ("c'est 3,3 V, pas 5 V", 0, "Un ESP32 s'alimente en 5 V."))
        self.assertEqual(self.notes(), [(erreurs.KIND, "Erreur corrigée : " + ESP)])
        self.assertEqual(self.experience.rows(), [], "rien ne sert à l'entraînement sans « C'est vérifié »")
        self.assertIsNone(memory_training.KIND_SOURCE[erreurs.KIND])

    def test_douteux_ne_garde_rien(self):
        got = self.m.from_chat("non c'est 1998", talk("En quelle année est sorti ce jeu ?", "En 1997."))
        self.assertEqual((got["etat"], got["key"]), ("proposée", ""))
        self.assertEqual(self.notes(), [])

    def test_dire_seulement_que_c_est_faux(self):
        got = self.m.from_chat("c'est faux", talk(ESP, "5 V.", "non c'est 12 volts", "5 V."))
        self.assertEqual((got["etat"], got["question"], got["key"]), ("question", ESP, ""))
        self.assertEqual(self.notes(), [])

    def test_ce_qui_n_apprend_rien(self):
        history = talk(ESP, "5 V.")
        self.assertIsNone(self.m.from_chat("merci", history))
        self.assertIsNone(self.m.from_chat(FIX, []))
        history[1]["metadata"] = {"model": "Calculatrice locale"}
        self.assertIsNone(self.m.from_chat(FIX, history))
        history[1]["metadata"] = {"pcb": {"id": 1}}
        self.assertIsNone(self.m.from_chat(FIX, history))
        self.assertIsNone(self.m.from_chat("c'est faux, c'est 12", talk(BENCH[0][0], "391")), "question réservée aux tests")
        self.m.configure({"learn": False})
        self.assertIsNone(self.m.from_chat(FIX, talk(ESP, "5 V.")))

    def test_deuxieme_correction_remplace(self):
        self.m.learn(ESP, "c'est 3 V")
        key = self.m.learn(ESP, "c'est 3,3 V")
        self.assertEqual([r["right"] for r in self.m.rows()], ["c'est 3,3 V"])
        self.assertEqual(len(self.notes()), 1)
        self.m.approve(key)
        self.m.learn(ESP, "entre 3 et 3,6 V")
        self.assertEqual(([r["right"] for r in self.m.rows()], self.experience.rows()), (["entre 3 et 3,6 V"], []), "l'exemple contredit ne reste pas")

    def test_verifier_modifier_oublier(self):
        key = self.m.learn(ESP, "c'est 3,3 V, pas 5 V")
        row = self.m.approve(key)
        self.assertEqual((row["validated"], [r["answer"] for r in self.experience.rows()]), (1, ["c'est 3,3 V, pas 5 V"]))
        self.assertEqual([k for k, _ in self.notes()], ["correction approuvée"])
        self.assertEqual(self.m.edit(key, "Un ESP32 s'alimente en 3,3 V.")["right"], "Un ESP32 s'alimente en 3,3 V.")
        self.assertEqual([r["answer"] for r in self.experience.rows()], ["Un ESP32 s'alimente en 3,3 V."])
        self.m.forget(key)
        self.assertEqual((self.m.rows(), self.notes(), self.experience.rows()), ([], [], []))

    def test_corrections_deja_approuvees(self):
        self.experience.add("Quelle est la capitale de l'Australie ?", "Canberra")
        self.assertEqual([(r["right"], r["validated"]) for r in self.m.status()["items"]], [("Canberra", 1)])
        key = self.m.learn(ESP, "c'est 3,3 V")
        self.experience.add(ESP, "3,3 V")                              # validée depuis un autre écran
        self.assertEqual(self.m.status()["total"], 2)
        self.assertEqual((self.m.row(key)["validated"], self.m.row(key)["right"]), (1, "3,3 V"))
        self.experience.delete(digest_question(ESP))
        self.assertEqual(self.m.status()["total"], 1)

    def test_note_modifiee_ou_eteinte(self):
        key = self.m.learn(ESP, "c'est 3,3 V")
        note = self.memory.get_note(self.m.row(key)["note"])
        self.memory.update_note(note["id"], note["title"], note["text"].replace("3,3 V", "3,6 V"))
        self.assertEqual(self.m.row(key)["right"], "c'est 3,6 V")
        with self.memory.connect() as c:
            c.execute("UPDATE notes SET off=1")
        self.assertEqual((self.m.find(ESP), self.m.due()), ([], []))
        self.memory.delete_note(note["id"])
        self.assertEqual(self.m.rows(), [])

    def test_carte_gardee_apres_rechargement(self):
        chat = self.memory.new_chat()
        self.memory.add_exchange(chat, FIX, "3,3 V.", {"erreur": {"key": "", "etat": "proposée", "question": ESP, "right": "c'est 3,3 V"}})
        message = self.memory.messages(chat)[1]["id"]
        got = self.m.post("learn", {"question": ESP, "right": "c'est 3,3 V", "chat": chat, "message": message})
        self.assertEqual(self.memory.messages(chat)[1]["metadata"]["erreur"]["etat"], "retenue")
        self.m.post("forget", {"key": got["key"], "chat": chat, "message": message})
        self.assertEqual(self.memory.messages(chat)[1]["metadata"]["erreur"]["etat"], "oubliée")
        self.assertIsNone(self.m.post("inconnu", {}))


class Discussion(Base):
    def ask(self, user, **more):
        chat = self.memory.new_chat()
        return assistant.reply(self.engine, self.memory, chat, user, "faux", mistakes=self.m, **more)

    def test_fiche_relue(self):
        key = self.m.learn(ESP, "c'est 3,3 V, pas 5 V")
        self.engine.say = lambda system, user: "Il faut 3,3 V."
        answer, meta = self.ask("quelle tension d'alimentation pour un esp32 ?")
        system = self.engine.calls[-1][0]["content"]
        self.assertIn("ERREURS DÉJÀ CORRIGÉES", system)
        self.assertIn("Bonne réponse : c'est 3,3 V\n  À ne plus dire : 5 V", system)
        self.assertEqual((answer, [x["key"] for x in meta["corrected"]], meta["memory"], "relapse" in meta), ("Il faut 3,3 V.", [key], [], False))
        self.assertEqual((self.m.row(key)["used"], self.m.row(key)["relapses"]), (1, 0))

    def test_erreur_redite(self):
        key = self.m.learn(ESP, "c'est 3,3 V, pas 5 V")
        self.engine.say = lambda system, user: "Un ESP32 s'alimente en 5 V."
        answer, meta = self.ask(ESP)
        self.assertIn("**Correction d'Atlas.**", answer)
        self.assertIn("c'est 3,3 V, pas 5 V", answer)
        self.assertTrue(meta["relapse"])
        self.assertEqual(self.m.row(key)["relapses"], 1)

    def test_autre_question_sans_memoire_ou_en_ligne(self):
        self.m.learn(ESP, "c'est 3,3 V, pas 5 V")
        self.ask("Quelle est la capitale de l'Italie ?")
        self.assertNotIn("ERREURS DÉJÀ", self.engine.calls[-1][0]["content"])
        self.ask(ESP, use_memory=False)
        self.assertNotIn("ERREURS DÉJÀ", self.engine.calls[-1][0]["content"])
        with patch.object(assistant, "is_online", return_value=True):
            self.ask(ESP)
        self.assertNotIn("3,3", json.dumps(self.engine.calls[-1], ensure_ascii=False))

    def test_petit_contexte(self):
        self.m.learn(ESP, "c'est 3,3 V, pas 5 V")
        self.ask(ESP, num_ctx=2048, num_predict=512)
        self.assertIn("Bonne réponse : c'est 3,3 V", self.engine.calls[-1][0]["content"])


class Exercices(Base):
    def test_su_puis_de_plus_en_plus_tard(self):
        key = self.m.learn(ESP, "c'est 3,3 V, pas 5 V")
        self.engine.say = lambda system, user: "3,3 V"
        waits = []
        for _ in range(3):
            self.m.start(key)
            self.done()
            waits.append(round((self.m.row(key)["due"] - time.time()) / 86400))
        self.assertEqual((waits, self.m.row(key)["result"], len(self.engine.calls)), ([1, 3, 7], "seule", 3))
        self.assertFalse(self.m.begin(), "rien n'est à refaire avant la date")

    def test_avec_la_fiche_puis_echec(self):
        key = self.m.learn(ESP, "c'est 3,3 V, pas 5 V")
        self.engine.say = lambda system, user: "3,3 V" if "Bonne réponse" in system else "5 V"
        self.assertTrue(self.m.begin())
        self.done()
        self.assertEqual((self.m.row(key)["result"], self.m.row(key)["step"], self.m.status()["fiche"]), ("fiche", 1, 1))
        self.engine.say = lambda system, user: "5 V"
        self.m.start(key)
        self.done()
        row = self.m.row(key)
        self.assertEqual((row["result"], row["step"], row["answer"], row["tries"]), ("echec", 0, "5 V", 2))

    def test_une_phrase_est_comparee_par_l_ia(self):
        key = self.m.learn("Pourquoi le ciel est bleu ?", "La lumière bleue est plus diffusée par l'air")
        self.engine.say = lambda system, user: {"same": True, "why": ""} if "compares deux réponses" in system else "À cause de la diffusion de Rayleigh."
        self.m.start(key)
        self.done()
        self.assertEqual(self.m.row(key)["result"], "seule")

    def test_sans_exercice_et_independance_stricte(self):
        with self.assertRaises(ValueError):
            self.m.start()
        key = self.m.learn("Que dit ce contrat ?", "le préavis est de 3 mois", solo=False)
        self.assertEqual(self.m.due(), [])
        with self.assertRaises(ValueError):
            self.m.start(key)
        self.m.learn(ESP, "c'est 3,3 V")
        self.m.allowed = lambda: False
        with self.assertRaises(ValueError):
            self.m.start()

    def test_panne_du_moteur(self):
        def broken(system, user):
            raise RuntimeError("moteur absent")
        key = self.m.learn(ESP, "c'est 3,3 V")
        self.engine.say = broken
        self.m.start(key)
        self.done()
        self.assertEqual((self.m.status()["problem"], self.m.row(key)["tries"]), ("moteur absent", 0))


if __name__ == "__main__":
    unittest.main()
