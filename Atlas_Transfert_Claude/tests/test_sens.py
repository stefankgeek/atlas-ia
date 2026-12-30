"""v0.74.0 : index du contenu, lexique et recherche par le sens. Le modèle est remplacé par un faux, qui range les textes par thème."""
import re
import sqlite3
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

from atlas import rappel, sens
from atlas.background import EngineShare
from atlas.memory import Memory

THEMES = (r"pay|removemoney|argent|joueur", r"four|farine|recette|cuire|tarte", r"givre|defrost|froid", r"poeme|mer\b", r"fivem|fxmanifest|cfx")


class Engine:
    def __init__(self):
        self.names, self.asked, self.down = ["embeddinggemma:latest"], [], False
        self.cancel_event, self.download = threading.Event(), {"active": False}

    def tags(self):
        return self.names

    def embed(self, model, texts, timeout=120):
        if self.down:
            raise OSError("moteur arrêté")
        self.asked += texts
        out = []
        for t in texts:
            body = t.split("query: ")[-1].split("text: ", 1)[-1].lower()
            v = [0.0] * 768
            for i, rule in enumerate(THEMES):
                v[i] = float(bool(re.search(rule, body)))
            v[10 + sum(map(ord, body)) % 400] += .4
            out.append(v)
        return out

    def ensure(self):
        pass

    def launch(self, what, text):
        self.names.append(what["name"] + ":latest")


class Sens(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.m, self.e = Memory(Path(self.tmp.name) / "a.db"), Engine()
        add = self.m.add_note
        self.code = add("Downloads/recette/a1.lua", "local xPlayer = ESX.GetPlayerFromId(source)\nxPlayer.removeMoney(price)\nend", "document")
        self.tarte = add("Downloads/Complete/code.txt", "Farine et beurre. Cuire au four, remplir le moule au maximum.", "document")
        for i in range(4):
            add(f"Savoir-faire forum.exemple.re : Ressources ({i})", f"FiveM lit le fichier fxmanifest de chaque ressource {i}.", "savoir-faire")
        self.s = self.open()

    def open(self):
        self.share = EngineShare(self.e, threading.Lock())
        s = self.m.sense = sens.Sense(self.tmp.name, self.share, self.m)
        self.addCleanup(s.close)
        return s

    def tearDown(self):
        self.s.close()
        self.tmp.cleanup()

    def index(self):
        self.s.start()
        self.wait()

    def wait(self):
        end = time.monotonic() + 20
        while self.s.running and time.monotonic() < end:
            time.sleep(.01)
        self.assertFalse(self.s.running)

    def ids(self, text, history=()):
        return [h["id"] for h in rappel.find(self.m, text, history=history)[0]]

    def test_une_question_en_francais_trouve_le_code(self):
        self.assertEqual(self.ids("comment faire payer quelqu'un"), [])
        self.index()
        self.assertEqual(self.ids("comment faire payer quelqu'un"), [self.code])

    def test_un_nom_de_fichier_ou_un_mot_courant_ne_designe_rien(self):
        self.index()
        self.assertNotIn(self.tarte, self.ids("complete le code au maximum"))
        self.assertNotIn(self.code, self.ids("une recette de tarte à cuire au four"))
        self.assertFalse(any("Downloads" in t for t in self.e.asked))           # le modèle ne voit jamais un nom de fichier importé
        self.assertEqual(self.ids("écris un poème sur la mer"), [])

    def test_sans_modele_ni_accord_rien_n_est_telecharge(self):
        self.e.names = []
        r = self.s.start()
        self.assertEqual((r["need"], self.e.names, r["on"]), ("embeddinggemma", [], False))
        self.s.start(None)                                                      # mots seulement
        self.wait()
        self.assertEqual((self.s.status()["left"], self.s.status()["vectors"]), (0, 0))
        self.s.start(True)
        end = time.monotonic() + 10
        while self.s.status()["vectors"] == 0 and time.monotonic() < end:
            time.sleep(.02)
        self.wait()
        self.assertEqual(self.s.status()["left"], 0)

    def test_texte_modifie_eteint_ou_supprime(self):
        self.index()
        self.m.update_note(self.code, "a1.lua", "Rien à voir ici.")
        self.assertEqual(self.ids("comment faire payer quelqu'un"), [])          # l'ancien passage ne sort plus
        self.assertEqual(self.s.status()["left"], 1)
        before = len(self.e.asked)
        self.assertTrue(self.s.tick())
        self.wait()
        self.assertEqual(len([t for t in self.e.asked[before:] if t.startswith("title:")]), 1)      # seul le texte changé est relu
        with self.m.connect() as c:
            c.execute("UPDATE notes SET off=1 WHERE id=?", (self.tarte,))
        self.assertNotIn(self.tarte, self.ids("cuire une tarte au four"))

    def test_pause_puis_reprise_apres_redemarrage(self):
        gate, real = threading.Event(), self.e.embed
        self.e.embed = lambda m, t, wait=0: (gate.wait(5), real(m, t))[1]
        self.s.start()
        time.sleep(.05)
        self.s.pause(True)
        gate.set()
        self.wait()
        left = self.s.status()["left"]
        self.assertGreater(left, 0)
        self.assertFalse(self.s.tick())
        self.s.close()
        self.s = self.open()
        self.assertTrue(self.s.status()["paused"])
        self.s.pause(False)
        self.wait()
        self.assertEqual(self.s.status()["left"], 0)

    def test_le_chat_passe_avant_et_une_panne_met_en_pause(self):
        with self.share.lock:
            self.s.start()
            time.sleep(.1)
            self.assertEqual(self.e.asked, [])
        self.wait()
        self.assertEqual(self.s.status()["left"], 0)
        self.e.down = True
        self.assertEqual(self.ids("farine beurre four"), [self.tarte])           # sans le sens, les mots suffisent
        for i in range(6):
            self.m.add_note(f"n{i}", "texte neuf")
        self.s.tick()
        self.wait()
        self.assertTrue(self.s.status()["paused"])
        self.assertIn("ne répond pas", self.s.status()["message"])

    def test_lexique_automatique_et_corrige(self):
        self.index()
        words = lambda w: [r["mot"] for r in self.s.related(w)]
        for i in range(8):
            self.m.add_note(f"Savoir-faire x.fr : Autre ({i})", f"Sujet{i} sans rapport avec les jeux.", "savoir-faire")
        self.s.tick()
        self.wait()
        self.assertIn("fxmanifest", words("FiveM"))
        self.s.link("fivem", "fxmanifest", False)
        self.assertNotIn("fxmanifest", words("fivem"))
        self.s.link("fivem", "cerfeuil", True)
        self.assertEqual(self.s.related("cerfeuil"), [{"mot": "fivem", "a_toi": True}])
        self.assertRaises(ValueError, self.s.link, "le", "la", True)
        self.s.erase()
        self.assertEqual((self.s.status()["vectors"], words("fivem")), (0, ["cerfeuil"]))       # ses corrections restent
        self.assertIsNotNone(self.m.get_note(self.code))

    def test_genre_d_apres_le_contenu(self):
        self.assertEqual(sens.genre("crash.txt", "local a = 1\nfunction f()\nreturn a\nend", "document"), "code")
        self.assertEqual(sens.genre("Site f.re : [FREE] Balance - Releases", "Une balance pour camions.", "web automatique"), "annonce")
        self.assertEqual(sens.genre("Savoir-faire f.re : Pannes (2)", "Redémarre le serveur.", "savoir-faire"), "panne")

    def test_index_abime_refait_et_independance_stricte(self):
        self.index()
        self.s.close()
        (Path(self.tmp.name) / "sens.sqlite3").write_bytes(b"abime" * 500)
        self.s = self.open()
        self.assertEqual(self.s.status()["vectors"], 0)
        self.index()
        self.s.allowed = lambda: False
        self.assertEqual(self.s.closest("payer"), [])
        self.assertRaises(ValueError, self.s.start)

    def test_essayer_une_recherche(self):
        self.index()
        r = rappel.trial(self.m, "comment faire payer quelqu'un")
        self.assertEqual([x["id"] for x in r["resultats"]], [self.code])
        self.assertEqual((r["sens"], r["resultats"][0]["genre"]), (True, "code"))


if __name__ == "__main__":
    unittest.main()
