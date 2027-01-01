"""v0.88.0 : « Tout reprendre en entier ». Faux web et faux modèle : aucune connexion réelle."""
import contextlib
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from atlas.direction import Direction
from atlas.explorer import Explorer
from atlas.relecture_notes import Notes
from atlas.reprise_totale import Reprise
from atlas.veille import TopicLearner
from tests.test_site_web import ROOT, TEXT, Base, forum, page

LONG = "".join(f"Point {i} : mesurer la tension du condensateur {i} avant de changer la diode {i}. " for i in range(1500))
END = "DERNIERE PHRASE DE LA PAGE."


class Quiet:
    """Un travail de fond qui n'a rien à faire ici."""
    on = paused = running = complete = False
    sure, note, config = True, "", {"fiches": False}

    def __init__(self, base):
        self.base = base

    def model(self):
        return ""

    def _save(self):
        pass

    def again(self, *a):
        return {"documents": 0, "fiches": 0}

    def redoing(self):
        return 0, 0

    def pace(self):
        return 0

    def partial(self):
        return 0, 0, 0

    @contextlib.contextmanager
    def _db(self):
        with self.base.connect() as c:
            c.execute("CREATE TEMP TABLE fichiers(path,note,motif,fiche,trace)")
            yield c


class RepriseTests(Base):
    def setUp(self):
        super().setUp()
        self.topics = TopicLearner(self.tmp.name, self.memory, self.share)
        self.topics.eyes, self.topics.after = lambda: "", lambda: self.si.running
        self.explorer = Explorer(self.tmp.name, self.memory, self.share, Direction(self.memory))
        self.quiet = Quiet(self.memory)
        for job in (self.topics, self.explorer):
            self.addCleanup(job.close)
        self.state = SimpleNamespace(memory=self.memory, share=self.share, sites=self.si, topics=self.topics, explorer=self.explorer, pc_learner=self.quiet, sense=self.quiet, reviewer=SimpleNamespace(notes=Notes(self.memory)))
        with patch.object(Reprise, "EVERY", 3600):
            self.r = self.again()

    def again(self):
        r = Reprise(self.tmp.name, self.state)
        self.addCleanup(r.close)
        return r

    def drive(self, r=None, until="terminee"):
        r, end = r or self.r, time.time() + 40
        while r.data["etat"] != until and time.time() < end:
            r.turn()
            self.si.tick()
            self.topics.tick()
            time.sleep(.02)
        self.assertEqual(r.data["etat"], until, r.view())

    def learn(self, pages=None):
        fake = self.serve(pages or {ROOT + "a.html": page(f"<article><p>{LONG}{END}</p></article>", "A"), ROOT: page(f"<article><p>{TEXT * 8}</p></article><a href='/a.html'>A</a>", "Accueil")})
        self.si.add(ROOT)
        s = self.wait(self.si)
        self.assertEqual(s["state"], "terminee", s["error"])
        return fake

    def rows(self, sql, *args):
        with self.memory.connect() as c:
            return [tuple(r) for r in c.execute(sql, args)]

    def test_page_longue_gardee_et_lue_en_entier(self):
        self.learn()
        text = next(t for (t,) in self.rows("SELECT text FROM notes WHERE title LIKE 'Site %: A'"))
        self.assertIn(END, text)
        self.assertTrue(any(END in c[2] for c in self.engine.calls), "l'IA voit aussi la fin")

    def test_site_relu_sans_rien_perdre(self):
        fake = self.learn()
        notes, sheets = self.rows("SELECT id,url FROM site_pages p JOIN notes n ON n.id=p.note ORDER BY 1"), self.rows("SELECT note FROM site_sheets")
        with self.memory.connect() as c:                       # comme une ancienne version : extrait coupé
            c.execute("UPDATE notes SET text=substr(text,1,instr(text,'Extrait de la page')+6000) WHERE title LIKE 'Site %: A'")
        self.assertEqual(self.r.preview(False)["parties"][1]["pages"], 1, "seule la page coupée")
        self.assertEqual(self.r.preview(True)["parties"][1]["pages"], 2)
        asked = len(fake.asked)
        self.assertEqual(self.r.view()["etat"], "")
        self.r.start(True, ["sites"])
        self.drive()
        self.assertGreater(len(fake.asked), asked)
        self.assertEqual(self.rows("SELECT id,url FROM site_pages p JOIN notes n ON n.id=p.note ORDER BY 1"), notes, "les mêmes notes, mises à jour")
        self.assertIn(END, self.rows("SELECT text FROM notes WHERE title LIKE 'Site %: A'")[0][0])
        new = self.rows("SELECT note FROM site_sheets")
        self.assertEqual(len(new), len(sheets))
        self.assertFalse(set(new) & set(sheets), "les fiches sont réécrites")
        self.assertEqual(self.r.leftovers()["total"], 0)

    def test_page_disparue_garde_son_texte_et_passe_dans_la_liste(self):
        fake = self.learn()
        before = self.rows("SELECT text FROM notes WHERE title LIKE 'Site %: A'")
        del fake.pages[ROOT + "a.html"]
        self.r.start(True, ["sites"])
        self.drive()
        self.assertEqual(self.rows("SELECT text FROM notes WHERE title LIKE 'Site %: A'"), before)
        left = self.r.leftovers()
        self.assertEqual((left["total"], left["liste"][0]["lieu"]), (1, ROOT + "a.html"))
        self.assertIn("404", left["liste"][0]["motif"])

    def test_textes_corriges_par_la_personne_gardes(self):
        self.learn()
        page_note = self.rows("SELECT note FROM site_pages WHERE url=?", ROOT + "a.html")[0][0]
        sheet = self.rows("SELECT note FROM site_sheets WHERE last=0")[0][0]
        for nid in (page_note, sheet):
            self.memory.update_note(nid, "Corrigé", "Mon texte à moi.")
        self.r.start(True, ["sites"])
        self.drive()
        for nid in (page_note, sheet):
            self.assertEqual(self.memory.get_note(nid)["text"], "Mon texte à moi.")
        self.assertNotEqual(self.rows("SELECT note FROM site_pages WHERE url=?", ROOT + "a.html")[0][0], page_note)

    def test_themes_du_web_collecte_et_exploration(self):
        fake = self.serve(forum())
        seed = ROOT + "forum/viewtopic.php?t=1"
        self.topics.add_visit("dépanner une alimentation", "elec.fr", [seed], 10)
        self.topics.tick()
        self.wait(self.topics)
        fake.pages["https://cours.fr/long"] = page(f"<article><p>{LONG}{END}</p></article>", "Long")
        for n in (1, 2):
            fake.pages[f"https://explore.fr/{n}"] = page(f"<article><p>{TEXT * 9}</p></article>", f"Essai {n}")
            self.memory.learn_source({"url": f"https://explore.fr/{n}", "title": f"Essai {n}", "text": f"Sujet : alimentation\nNotes d'Atlas, à vérifier avec la source :\nVieux résumé {n}"})
        self.memory.learn_source({"url": "https://cours.fr/long", "title": "Long", "text": "coupé"})
        self.memory.learn_source({"url": "https://parti.fr/x", "title": "Parti", "text": "ancien texte"})
        self.assertEqual(self.r.preview(True)["parties"][2]["pages"], 4 + self.topics.redo_count()[0])
        asked = fake.asked.count(seed)
        with patch("atlas.explorer.online", lambda: True):
            self.r.start(True, ["web"])
            self.drive()
        self.assertGreater(fake.asked.count(seed), asked)
        self.assertIn(END, self.rows("SELECT n.text FROM learned l JOIN notes n ON n.id=l.note WHERE url='https://cours.fr/long'")[0][0])
        self.assertNotIn("Vieux résumé", "".join(t for (t,) in self.rows("SELECT n.text FROM learned l JOIN notes n ON n.id=l.note WHERE url LIKE 'https://explore.fr/%'")))
        self.assertEqual([x["lieu"] for x in self.r.leftovers()["liste"]], ["https://parti.fr/x"])
        self.assertEqual(self.explorer.redo_left(), 0)

    def test_pause_fermeture_et_arret(self):
        self.learn()
        before = self.rows("SELECT title,text FROM notes ORDER BY id")
        self.engine.gate.clear()
        self.r.start(True, ["sites", "web"])
        self.r.turn()
        self.assertTrue(self.si.running)
        self.r.pause(True)
        self.wait(self.si)
        self.assertEqual(self.r.view()["etat"], "pause")
        self.r.close()
        with patch.object(Reprise, "EVERY", 3600):
            r = self.again()
        self.assertEqual((r.view()["etat"], r._step()), ("pause", "sites"))
        r.pause(False)
        self.assertEqual(self.si.sites()[0]["state"], "en_attente")
        r.pause(True)
        r.stop()
        self.engine.gate.set()                                 # l'IA reste bloquée jusqu'ici : sinon une page peut être relue avant l'arrêt
        self.assertEqual((r.view()["etat"], self.si.sites()[0]["state"], self.si.redo_left()), ("arretee", "terminee", 0))
        self.assertEqual(self.rows("SELECT title,text FROM notes ORDER BY id"), before, "rien n'est perdu")
        self.assertEqual(r.leftovers()["total"], 2)

    def test_site_muet_abandonne_apres_plusieurs_essais(self):
        fake = self.learn()
        from atlas.web import WebError
        for url in list(fake.pages):
            fake.pages[url] = WebError("Le site ne répond pas.")
        self.si.robots = {}
        with patch("atlas.reprise_totale.online", lambda: True), patch("atlas.site_web.online", lambda: True), patch("atlas.reprise_totale.RETRY", 0):
            self.r.start(True, ["sites"])
            self.drive()
        self.assertEqual(self.r.leftovers()["total"], 2)

    def test_internet_coupe_rien_n_est_abandonne(self):
        fake = self.learn()
        from atlas.web import WebError
        for url in list(fake.pages):
            fake.pages[url] = WebError("Le site ne répond pas.")
        with patch("atlas.reprise_totale.online", lambda: False), patch("atlas.site_web.online", lambda: False), patch("atlas.reprise_totale.RETRY", 0):
            self.r.start(True, ["sites"])
            end = time.time() + 2
            while time.time() < end:
                self.r.turn()
                self.si.tick()
                time.sleep(.01)
        self.assertEqual((self.r.view()["etat"], self.r.leftovers()["total"]), ("en_cours", 0))

    def test_doublons_le_plus_complet_reste_et_on_peut_annuler(self):
        add = self.memory.add_note
        short = add("Fiche A", LONG[:20000], "savoir-faire")
        full = add("Fiche A bis", LONG[:20600], "savoir-faire")
        doc, same, other = add("v1", LONG, "document"), add("copie", LONG, "document"), add("v2", LONG.replace("diode 1499", "diode 9"), "document")
        mine = [add("Ma note", LONG[:9000], "note") for _ in range(2)]
        fixed = add("Corrigée", LONG[:20100], "savoir-faire")
        add("Fin", "Une note écrite ensuite.")
        time.sleep(.01)
        self.memory.update_note(fixed, "Corrigée", LONG[:20100])
        self.r.start(True, ["doublons"])
        self.drive()
        off = {i for (i,) in self.rows("SELECT id FROM notes WHERE off=1")}
        self.assertEqual(off - {short}, {same})
        self.assertIn(short, off)
        self.assertFalse(off & {full, doc, other, fixed, *mine})
        self.assertEqual(self.r.undo()["rallumes"], 2)
        self.assertEqual(self.rows("SELECT count(*) FROM notes WHERE off=1"), [(0,)])

    def test_strict_et_tout_arreter(self):
        self.si.allowed = lambda: False
        with self.assertRaisesRegex(ValueError, "stricte"):
            self.r.start(True)
        self.si.allowed = lambda: True
        with self.assertRaisesRegex(ValueError, "Coche"):
            self.r.start(True, [])


if __name__ == "__main__":
    unittest.main()
