"""v0.89.0 : les fonctions qu'Atlas s'ajoute. Le vrai navigateur est dans outils/essai_ajouts.py."""
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace

from atlas.ajouts import POLICY, SAMPLE, TRIES, Ajouts, build, check, extract, names, offer_text, wanted
from tests.test_online import ServerBase


def page(name="Minuteur", value="1"):
    return SAMPLE.replace("Compteur</title>", name + "</title>").replace("x + pas", "x + pas * " + value)


class DemandeTests(unittest.TestCase):
    def test_reconnue(self):
        for text, way in (("ajoute un minuteur à Atlas", "module"), ("peux-tu ajouter une fonction calculatrice de TVA dans atlas ?", "module"), ("rajoute toi un convertisseur de devises", "module"),
                          ("modifie ton programme pour ajouter un minuteur", "module"), ("je veux que tu t'ajoutes un bloc-notes", "module"), ("crée-toi une liste de courses", "module"),
                          ("ajoute un jeu de morpion dans altas", "module"), ("ajoute-toi un bouton pour exporter la discussion", "programme"), ("change ton interface pour mettre les boutons en haut", "programme")):
            with self.subTest(text):
                offer = wanted(text)
                self.assertEqual(offer["way"], way)
                self.assertIn("Rien ne démarre avant ton clic", offer_text(offer))

    def test_autre_chose(self):
        for text in ("ajoute ce document à ta mémoire", "ajoute un skill à Atlas", "ajoute des fonctions à atlas", "peux-tu t'ajouter des fonctions ?", "comment ajouter une fonction à atlas ?", "crée un minuteur en python",
                     "ajoute une fonction à ce code", "corrige le code pour qu'il compile", "peux-tu modifier ton code pour ajouter une boucle ?", "ajoute une boucle dans ton code", "ajoute le plugin Excel à Atlas", "fais un résumé sur toi", "mets-toi à ma place", "ajoute mes photos dans atlas", "crée un logo pour atlas", "fais une recherche sur ton programme",
                     "ajoute du sel", "crée un PCB pour Atlas", "programme un rappel à 8 h"):
            with self.subTest(text):
                self.assertIsNone(wanted(text))


class PageTests(unittest.TestCase):
    def test_controle(self):
        self.assertEqual(check(SAMPLE), "")
        for bad, why in ((SAMPLE.replace("</script>", ""), "coupée"), (SAMPLE.replace("<script>", '<script src="https://x.fr/a.js"></script><script>'), "à part"), (SAMPLE.replace("let n", "fetch('x');let n"), "Internet"),
                         ("<p>rien</p>", "<script>"), (SAMPLE.replace("<script>", "<script type='module'>"), "classique")):
            self.assertIn(why, check(bad))

    def test_lecture_de_la_reponse(self):
        self.assertEqual(extract("<think>```html\nnon\n```</think>Voici :\n```html\n" + SAMPLE + "\n```\nVoilà"), SAMPLE)
        with self.assertRaises(ValueError):
            extract("Je ne sais pas.")
        self.assertEqual(names(SAMPLE, "but"), ("Compteur", "Compte des objets, un par un ou par paquets."))
        self.assertEqual(names("<p>x</p>", "Un but"), ("Un but", ""))

    def test_cadre_isole(self):
        self.assertIn("connect-src 'none'", POLICY)
        self.assertNotIn("allow-same-origin", POLICY)
        doc = build("<html><header>Titre</header></html>", {"a": "</script><b>"}, "jeton", True)
        self.assertNotIn("</script><b>", doc)                      # une donnée ne peut pas fermer le script
        self.assertIn("<header>Titre</header>", doc)


class AjoutsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path, self.asked, self.answers = Path(tmp.name), [], []
        self.share = SimpleNamespace(ask=self.ask, interrupt=lambda job: None)
        self.a = Ajouts(self.path, self.share)

    def ask(self, job, system, user, **k):
        self.asked.append(user)
        out = self.answers.pop(0)
        if isinstance(out, Exception):
            raise out
        return f"```html\n{out}\n```"

    def start(self, *answers, goal="Un minuteur", rid=""):
        self.answers[:] = answers
        rid = self.a.start(goal, rid)["id"]
        return self.wait(rid)

    def wait(self, rid):
        while (t := self.a.thread) and t.is_alive():
            t.join(5)
        return self.a.rows[rid]

    def installed(self, *a, **k):
        row = self.start(*(a or (page(),)), **k)
        self.a.report(row["id"], row["digest"], [])
        self.a.install(row["id"], row["digest"])
        return row

    def test_essai_rate_puis_corrige(self):
        row = self.start(page(value="2"), page())
        self.assertEqual((row["state"], row["tries"], row["name"]), ("essai", 1, "Minuteur"))
        with self.assertRaises(ValueError):
            self.a.install(row["id"], row["digest"])                # jamais avant un essai réussi
        old = row["digest"]
        self.a.report(row["id"], old, ["Le champ « pas » n'est jamais lu"])
        self.wait(row["id"])
        self.assertIn("« pas » n'est jamais lu", self.asked[1])
        self.assertIn("x + pas * 2", self.asked[1])
        self.a.report(row["id"], old, [])                           # bilan en retard : ne compte pas
        self.assertEqual(row["state"], "essai")
        self.a.report(row["id"], row["digest"], [])
        self.assertEqual(row["state"], "pret")
        self.a.install(row["id"], row["digest"])
        self.assertEqual((row["installed"], row["on"], row["state"]), (True, True, ""))

    def test_trois_essais_au_plus(self):
        row = self.start("<p>", "<p>", "<p>", page())
        self.assertEqual((row["state"], row["tries"], len(self.asked)), ("rate", TRIES, TRIES))

    def test_page_qui_bloque(self):
        row = self.start(page(), page())
        self.a.open(row["id"], draft=True, trial=True)
        with self.assertRaisesRegex(ValueError, "déjà en cours"):   # une deuxième fenêtre
            self.a.open(row["id"], draft=True, trial=True)
        again = Ajouts(self.path, self.share)                       # la fenêtre a figé, Atlas a été relancé
        with self.assertRaisesRegex(ValueError, "jamais fini"):
            again.open(row["id"], draft=True, trial=True)
        again.thread.join(5)
        self.assertIn("boucle sans fin", self.asked[1])

    def test_changer_garde_la_version_en_service(self):
        row = self.installed()
        self.a.write(row["id"], '{"n": 3}')
        self.start(page("Minuteur plus"), goal="Ajoute un bouton pause", rid=row["id"])
        self.assertIn("PAGE ACTUELLE", self.asked[-1])
        self.assertIn("Minuteur</title>", self.a._read(row, "page.html"))
        self.a.report(row["id"], row["digest"], [])
        self.a.install(row["id"], row["digest"])
        self.assertEqual((row["name"], self.a._data(row)), ("Minuteur plus", {"n": 3}))
        self.a.back(row["id"])
        self.assertEqual(row["name"], "Minuteur")
        self.start("<p>", "<p>", "<p>", goal="Change encore", rid=row["id"])
        self.a.discard(row["id"])
        self.assertEqual((row["state"], row["name"]), ("", "Minuteur"))

    def test_un_ajout_reussi_sert_d_exemple(self):
        self.installed(page("Minuteur de cuisson"), goal="Un minuteur de cuisson")
        self.start(page(), goal="Un minuteur pour le sport")
        self.assertIn("Minuteur de cuisson</title>", self.asked[-1])
        self.start(page(), goal="Une palette")
        self.assertIn("Compteur</title>", self.asked[-1])

    def test_eteint_il_ne_s_ouvre_plus(self):
        row = self.installed()
        self.assertEqual(self.a.offer("Ouvre le minuteur"), {"open": row["id"], "name": "Minuteur"})
        self.a.switch(row["id"], False)
        self.assertIsNone(self.a.offer("ouvre le minuteur"))
        for work in (lambda: self.a.open(row["id"]), lambda: self.a.write(row["id"], "{}"), lambda: self.a.question(row["id"], "x")):
            with self.assertRaises(ValueError):
                work()
        self.a.delete(row["id"])
        self.assertEqual(self.a.view()["rows"], [])
        self.assertFalse((self.path / "ajouts" / row["id"]).exists())

    def test_bornes(self):
        row = self.installed()
        for bad in ("[]", "x", json.dumps({"a": "b" * 600_000})):
            with self.assertRaises(ValueError):
                self.a.write(row["id"], bad)
        self.a.allowed = lambda: False
        with self.assertRaisesRegex(ValueError, "stricte"):
            self.a.start("Un minuteur")

    def test_reprise(self):
        row = self.installed()
        gone = self.start(RuntimeError("moteur arrêté"))
        self.assertEqual((gone["state"], gone["said"]), ("rate", "moteur arrêté"))
        gone["state"] = "travail"
        self.a._save(gone)
        (self.path / "ajouts" / "abime").mkdir()
        (self.path / "ajouts" / "abime" / "fiche.json").write_text("{", encoding="utf-8")
        again = Ajouts(self.path, self.share)
        self.assertEqual((again.rows[gone["id"]]["state"], again.rows[row["id"]]["on"], len(again.rows)), ("rate", True, 2))

    def test_arret(self):
        self.share.ask = lambda job, *a, **k: (threading.Event().wait(.2), job.check())
        rid = self.a.start("Un minuteur")["id"]
        self.assertTrue(self.a.running)
        self.a.stop(rid)
        self.assertEqual(self.wait(rid)["said"], "Arrêté.")


class ServeurTests(ServerBase):
    def test_discussion_et_cadre(self):
        r = self.ask("ajoute un minuteur à Atlas")
        self.assertEqual(r["metadata"]["ajout_offer"]["way"], "module")
        ajouts = self.state.plus.ajouts
        aid = ajouts.pages.add_page("<p>x</p>")
        for name, status in ((aid, 200), ("inconnu", 404)):
            c = http.client.HTTPConnection("127.0.0.1", self.app.server_port, timeout=20)
            c.request("GET", "/ajout/" + name)
            r = c.getresponse()
            self.assertEqual(r.status, status)
            if status == 200:
                self.assertEqual(r.getheader("Content-Security-Policy"), POLICY)
            c.close()


if __name__ == "__main__":
    unittest.main()
