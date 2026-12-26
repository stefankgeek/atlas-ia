"""v0.37.0 : apprendre un site entier. Faux web et faux modèle : aucune connexion réelle."""
import http.client
import io
import json
import sys
import tempfile
import threading
import time
import traceback
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas import web
from atlas.background import EngineShare
from atlas.direction import Direction
from atlas.explorer import Explorer
from atlas.memory import Memory
from atlas.memory_training import build
from atlas.site_web import SiteLearner, SitePage, inside, parse_start, tidy, useless
from tests.test_online import ServerBase

ROOT = "https://www.elec.fr/"
TEXT = "Mesurer la tension du condensateur de filtrage avant de changer le pont de diodes de l'alimentation. "


def page(body, title="Page", head=""):
    return f"<html><head><title>{title}</title>{head}</head><body>{body}</body></html>".encode()


def picture(color, size=(400, 300)):
    from PIL import Image
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, "PNG")
    return out.getvalue()


def forum():
    article = lambda n, extra="": page(f"<nav><a href='/'>Accueil</a><a href='/forum/'>Forum</a></nav><article><p>{TEXT * 8} Cas {n}.</p>{extra}</article>", f"Sujet {n}")
    return {
        ROOT: page("<nav><a href='/forum/'>Forum</a><a href='/cours/ohm.html'>Cours</a><a href='/login.php'>Connexion</a></nav>"
                   "<a href='https://fr.wikipedia.org/wiki/Diode'>Diode</a><a href='http://autre.com/'>Pub</a>", "Accueil"),
        ROOT + "forum/": page("<a href='viewtopic.php?t=1&sid=0123456789abcdef0123456789abcdef'>Alim en panne</a><a href='viewtopic.php?t=2#p4'>Schéma ampli</a>"
                              "<a href='viewtopic.php?p=9'>Dernier message</a><a href='posting.php?mode=reply&t=1'>Répondre</a><a href='memberlist.php'>Membres</a>", "Forum"),
        ROOT + "forum/viewtopic.php?t=1": article(1, "<a href='viewtopic.php?t=1&start=20'>Suivante</a><a href='https://fr.wikipedia.org/wiki/Pont'>pont</a>"
                                                     "<img src='/img/schema.png' alt='Schéma alimentation'><img src='/img/logo.png'><img src='https://imgur.com/x.png'>"),
        ROOT + "forum/viewtopic.php?t=1&start=20": article("1 suite"),
        ROOT + "forum/viewtopic.php?t=2": article(2, "<img src='/img/copie.png'><p>Contacte moi : jean@mail.fr</p>"),
        ROOT + "cours/ohm.html": article("ohm"),
        ROOT + "cache.html": article("plan"),
        ROOT + "sitemap.xml": b"<urlset><url><loc>https://www.elec.fr/cache.html</loc></url><url><loc>https://ailleurs.fr/a</loc></url></urlset>",
        ROOT + "img/schema.png": picture("white"), ROOT + "img/copie.png": picture("white"),
    }


class FakeWeb:
    def __init__(self, pages, redirects=None):
        self.pages, self.redirects, self.asked = pages, redirects or {}, []

    def fetch(self, url, max_bytes=0, allowed_hosts=None, check=None):
        for _ in range(5):
            if check:
                check(url)
            self.asked.append(url)
            if url not in self.redirects:
                break
            url = self.redirects[url]
        if url not in self.pages:
            error = web.WebError("Le site a renvoyé HTTP 404.")
            error.status = 404
            raise error
        value = self.pages[url]
        if callable(value):
            value = value()
        if isinstance(value, Exception):
            raise value
        return url, "image/png" if url.endswith(".png") else "text/plain" if url.endswith(".txt") else "text/html; charset=utf-8", value


class FakeEngine:
    def __init__(self):
        self.cancel_event, self.calls, self.gate = threading.Event(), [], threading.Event()
        self.gate.set()
        self.broken = 0

    def resolve(self, name, *a):
        return name, 8192, 1024, {}

    def chat(self, model, messages, **kw):
        system, user = messages[0]["content"], messages[1]["content"]
        self.calls.append((model, system[:12], user, bool(messages[1].get("images"))))
        while not self.gate.is_set() and not self.cancel_event.is_set():
            time.sleep(0.01)
        if self.broken:
            self.broken -= 1
            raise RuntimeError("moteur arrêté")
        if system.startswith("Tu regardes"):
            return json.dumps({"useful": True, "kind": "schéma", "description": "Alimentation à pont de diodes", "details": ["C1 470 µF"]})
        if system.startswith("Tu ranges"):
            return json.dumps({"themes": [{"title": "Alimentations", "numbers": [1, 2, 3, 4]}]})
        if system.startswith("Tu transformes"):
            return json.dumps({"summary": "Dépanner une alimentation", "know": ["Le condensateur se mesure en premier [1]"],
                               "problems": [{"symptom": "Pas de 12 V", "cause": "Pont grillé", "checks": ["Mesurer C1", "Mesurer D1"], "fix": "Changer le pont [1]"}], "method": ["Couper le secteur [1]"], "care": ["Condensateur chargé [1]"]})
        if system.startswith("Tu tires"):
            return json.dumps({"summary": "Atlas sait dépanner une alimentation.", "skills": ["Tester un pont de diodes"], "gaps": ["Les alimentations à découpage"]})
        return json.dumps({"useful": True, "theme": "Alimentation", "summary": "Panne d'alimentation résolue", "facts": ["C1 vaut 470 µF"],
                           "problems": [{"symptom": "Pas de 12 V", "cause": "Pont grillé", "checks": "", "fix": "Changer le pont"}, "faux"], "steps": []})

    def kinds(self, start):
        return [c for c in self.calls if c[1].startswith(start)]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.memory = Memory(Path(self.tmp.name) / "a.db")
        self.engine = FakeEngine()
        self.share = EngineShare(self.engine, threading.Lock())
        for target, value in (("atlas.explorer.GAP", 0), ("atlas.site_web.SiteLearner._delay", staticmethod(lambda n: 0))):
            p = patch(target, value)
            p.start()
            self.addCleanup(p.stop)
        self.si = self.make()

    def make(self, eyes="qui-voit"):
        si = SiteLearner(self.tmp.name, self.memory, self.share)
        si.eyes = lambda: eyes
        self.addCleanup(si.close)
        return si

    def serve(self, pages, redirects=None):
        fake = self.web = FakeWeb(pages, redirects)
        for target in ("atlas.explorer.fetch", "atlas.web.fetch", "atlas.site_web.fetch"):
            p = patch(target, fake.fetch)
            p.start()
            self.addCleanup(p.stop)
        return fake

    def wait(self, si=None):
        """Attend la fin de la lecture. Un disque lent a le droit de l'être : seul l'arrêt de tout progrès est un échec, avec l'endroit du blocage."""
        si, seen, since = si or self.si, None, time.monotonic()
        limit = since + 240
        while si.running:
            step, now = (len(self.engine.calls), len(self.web.asked), si.message), time.monotonic()
            if step != seen:
                seen, since = step, now
            if now - since > 45 or now > limit:
                frame = sys._current_frames().get(si.worker.ident)
                self.fail(f"lecture bloquée à {seen} :\n" + "".join(traceback.format_stack(frame) if frame else []))
            time.sleep(0.01)
        return si.status()["sites"][0]

    def notes(self, kind=None):
        return [self.memory.get_note(n["id"]) for n in self.memory.list_notes() if kind in (None, n["kind"])]


class LearnTests(Base):
    def test_site_entier_sans_sortir(self):
        fake = self.serve(forum())
        self.si.add(ROOT, "dépanner une alimentation")
        s = self.wait()
        self.assertEqual((s["state"], s["error"]), ("terminee", ""))
        self.assertEqual([u for u in fake.asked if not u.startswith(ROOT)], [])           # ni Wikipédia, ni publicité, ni image d'ailleurs
        self.assertEqual([u for u in fake.asked if "login" in u or "posting" in u or "memberlist" in u or "p=9" in u or "sid=" in u or "logo" in u], [])
        self.assertEqual(s["pages"]["lue"], 5)                                           # 2 sujets, une suite, un cours et la page du plan
        topics = [u for u in fake.asked if "viewtopic" in u]
        self.assertEqual(topics[:2], [ROOT + "forum/viewtopic.php?t=1", ROOT + "forum/viewtopic.php?t=1&start=20"])      # discussion lue jusqu'au bout
        self.assertEqual((s["pictures"].get("vue"), s["pictures"].get("double")), (1, 1))
        self.assertEqual([c[0] for c in self.engine.kinds("Tu regardes")], ["qui-voit"])
        sheets = self.si.sheets(s["id"])
        self.assertTrue(sheets[0]["last"])
        self.assertIn("À mesurer : Mesurer C1 ; Mesurer D1 · Solution : Changer le pont", sheets[1]["text"])
        self.assertIn(ROOT + "forum/viewtopic.php?t=1", sheets[1]["text"])
        self.assertEqual(s["skills"], ["Tester un pont de diodes"])
        texts = "\n".join(n["text"] for n in self.notes())
        self.assertIn("C1 470 µF", texts)
        self.assertNotIn("jean@mail.fr", texts)
        self.assertNotIn("jean@mail.fr", str(self.engine.calls))

    def test_chat_retrouve_la_fiche_et_oubli(self):
        self.memory.add_note("Perso", "Ma note à garder")
        self.serve(forum())
        self.si.add(ROOT)
        s = self.wait()
        self.assertEqual(self.memory.retrieve("panne alimentation pont de diodes condensateur")[0]["kind"], "savoir-faire")
        self.assertEqual(build(self.memory)["counts"]["web"], 0)                         # jamais dans l'entraînement sans accord
        self.assertEqual(build(self.memory)["counts"]["notes"], 1)
        for i in range(260):                                                             # au-delà de 250 notes, l'index plein texte prend le relais
            self.memory.add_note(f"Autre {i}", "Recette de cuisine")
        self.assertEqual(self.memory.retrieve("panne alimentation pont de diodes condensateur")[0]["kind"], "savoir-faire")
        self.assertEqual(self.memory.retrieve("recette cuisine")[0]["kind"], "note")
        self.si.forget(s["id"])
        self.assertEqual({n["title"].split()[0] for n in self.notes()}, {"Perso", "Autre"})
        self.assertEqual(self.si.status()["sites"], [])

    def test_redirection_vers_un_autre_site(self):
        fake = self.serve({**forum(), "https://wikipedia.org/": page(TEXT * 9)}, {ROOT + "cours/ohm.html": "https://wikipedia.org/"})
        self.si.add(ROOT)
        s = self.wait()
        self.assertNotIn("https://wikipedia.org/", fake.asked)
        self.assertIn("non lue : adresse d'un autre site : non ouverte", [r["result"] for r in s["recent"]])

    def test_robots_et_refus_des_ia(self):
        pages = {**forum(), ROOT + "robots.txt": b"User-agent: *\nDisallow: /forum/\n", ROOT + "cours/ohm.html": page(TEXT * 9, head="<meta name='robots' content='noai'>")}
        fake = self.serve(pages)
        self.si.add(ROOT)
        s = self.wait()
        self.assertFalse([u for u in fake.asked if "/forum/" in u])
        self.assertEqual(s["pages"]["lue"], 1)

    def test_seulement_une_partie(self):
        fake = self.serve(forum())
        self.si.add(ROOT + "forum/", part=True)
        self.wait()
        self.assertFalse([u for u in fake.asked if "/cours/" in u or "cache" in u])
        self.assertIn(ROOT + "img/schema.png", fake.asked)                               # les images du site restent permises

    def test_limite_puis_suite(self):
        fake = self.serve(forum())
        self.si.configure({"max_pages": 5})
        with patch.dict(self.si.config, {"max_pages": 2}):
            self.si.add(ROOT)
            s = self.wait()
            self.assertEqual((s["state"], s["limit"], s["pages"]["lue"]), ("terminee", True, 2))
            self.si.resume(s["id"])
            self.assertEqual(self.wait()["pages"]["lue"], 4)
        self.assertEqual(len([u for u in fake.asked if u.endswith("viewtopic.php?t=1")]), 1)      # rien n'est relu

    def test_pause_puis_reprise(self):
        fake = self.serve(forum())
        self.engine.gate.clear()
        self.si.add(ROOT)
        while not self.engine.calls:
            time.sleep(0.01)
        self.si.pause(self.si.current)
        s = self.wait()
        self.assertEqual(s["state"], "pause")
        self.assertFalse(self.si.tick())                                                 # une pause attend la personne
        self.engine.gate.set()
        self.si.resume(s["id"])
        s = self.wait()
        self.assertEqual((s["state"], s["pages"]["lue"]), ("terminee", 5))
        self.assertEqual(fake.asked.count(ROOT + "sitemap.xml"), 1)

    def test_fermeture_puis_reprise_seule(self):
        self.serve(forum())
        self.engine.gate.clear()
        self.si.add(ROOT)
        while not self.engine.calls:
            time.sleep(0.01)
        self.si.close()
        self.assertEqual(self.si.sites()[0]["state"], "en_cours")
        self.engine.gate.set()
        again = self.make()
        again.engine_ready = lambda: False
        self.assertFalse(again.tick())
        again.engine_ready = lambda: True
        self.assertTrue(again.tick())
        self.assertEqual(self.wait(again)["state"], "terminee")

    def test_conclure_sans_tout_lire(self):
        fake = self.serve(forum())
        with patch.dict(self.si.config, {"max_pages": 1}):
            self.si.add(ROOT)
            s = self.wait()
        asked = len(fake.asked)
        self.si.conclude(s["id"])
        self.assertEqual(self.wait()["state"], "terminee")
        self.assertEqual(len(fake.asked), asked)
        self.assertEqual(len(self.si.sheets(s["id"])), 2)                                # les anciennes fiches sont remplacées

    def test_schema_decrit_mais_dit_inutile(self):
        chat = self.engine.chat

        def small(model, messages, **kw):
            if messages[0]["content"].startswith("Tu regardes"):
                return json.dumps({"useful": False, "kind": kind, "description": "Transformateur, pont D1 à D4, condensateur C1 puis régulateur vers la sortie 5 V.", "details": ["composant", "C1 1000 µF"]})
            return chat(model, messages, **kw)
        self.engine.chat = small
        for kind, state in (("schéma", "vue"), ("photo", "ecartee")):
            self.serve(forum())
            self.si.add(ROOT)
            s = self.wait()
            self.assertEqual(s["pictures"].get(state), 1)
            if state == "vue":
                self.assertTrue([n for n in self.notes("web automatique") if "Détails : C1 1000 µF" in n["text"]])
            self.si.forget(s["id"])

    def test_sans_ia_qui_voit(self):
        self.si.eyes = lambda: ""
        self.serve(forum())
        self.si.add(ROOT)
        s = self.wait()
        self.assertEqual((s["state"], s["pictures"]), ("terminee", {"a_voir": 2}))
        self.si.eyes = lambda: "qui-voit"
        self.si.resume(s["id"])
        self.assertEqual(self.wait()["pictures"].get("vue"), 1)

    def test_nouveautes(self):
        pages = forum()
        self.serve(pages)
        self.si.add(ROOT)
        s = self.wait()
        pages[ROOT + "forum/"] = page("<a href='viewtopic.php?t=3'>Nouveau</a>", "Forum")
        pages[ROOT + "forum/viewtopic.php?t=3"] = page(TEXT * 8 + "Cas 3", "Sujet 3")
        self.si.resume(s["id"])
        self.assertEqual(self.wait()["pages"]["lue"], 6)

    def test_page_en_panne_et_site_muet(self):
        cut = web.WebError("Lecture impossible : coupure")
        fake = self.serve({**forum(), ROOT + "cours/ohm.html": cut})
        self.si.add(ROOT)
        s = self.wait()
        self.assertEqual((s["state"], s["pages"]["lue"], fake.asked.count(ROOT + "cours/ohm.html")), ("terminee", 4, 3))
        self.si.forget(s["id"])
        fake.pages = {k: cut for k in fake.pages}
        self.si.add(ROOT)
        s = self.wait()
        self.assertEqual(s["state"], "echec")
        self.assertIn("ouvrir ce site", s["error"])

    def test_moteur_en_panne(self):
        self.serve(forum())
        self.engine.broken = 1
        self.si.add(ROOT)
        self.assertEqual(self.wait()["state"], "terminee")                               # un second essai suffit
        self.si.forget(1)
        self.engine.broken = 99
        self.si.add(ROOT)
        s = self.wait()
        self.assertEqual(s["state"], "echec")
        self.assertIn("IA locale", s["error"])
        self.assertEqual(s["pages"].get("lue", 0), 0)

    def test_heures(self):
        hour = time.localtime().tm_hour
        self.si.configure({"start_hour": (hour + 2) % 24, "end_hour": (hour + 3) % 24})
        self.serve(forum())
        self.si.add(ROOT)
        self.assertFalse(self.si.running)
        self.assertEqual(self.si.status()["sites"][0]["state"], "en_attente")
        self.si.configure({"start_hour": 0, "end_hour": 0})
        self.assertTrue(self.si.tick())
        self.wait()

    def test_avis_contradictoire_et_rubrique_deplacee(self):
        self.serve({ROOT + "cours/a.html": page(TEXT * 9 + "<a href='b.html'>b</a><a href='/autre/c.html'>c</a>"), ROOT + "cours/b.html": page(TEXT * 9 + "b"), ROOT + "autre/c.html": page(TEXT * 9 + "c")},
                   {ROOT + "fr/cours/a.html": ROOT + "cours/a.html"})
        self.engine.chat = lambda model, messages, **kw: json.dumps({"theme": "T", "summary": "S", "facts": ["1", "2", "3"], "problems": [], "steps": [], "useful": False})
        self.si.add(ROOT + "fr/cours/a.html", part=True)
        s = self.wait()
        self.assertEqual((s["prefix"], s["pages"]["lue"]), ("/cours/", 2))

    def test_modele_illisible(self):
        """Sans réponse exploitable pour les fiches, les notes brutes sont gardées."""
        self.serve(forum())
        chat = self.engine.chat
        self.engine.chat = lambda model, messages, **kw: "?" if messages[0]["content"].startswith(("Tu ranges", "Tu transformes", "Tu tires")) else chat(model, messages, **kw)
        self.si.add(ROOT)
        s = self.wait()
        self.assertEqual(s["state"], "terminee")
        self.assertIn("C1 vaut 470 µF", self.si.sheets(s["id"])[1]["text"])


class RuleTests(unittest.TestCase):
    def test_adresses(self):
        site, start = parse_start("www.elec.fr/forum/index.php?sid=" + "a" * 32, True)
        self.assertEqual((site["host"], site["prefix"], start), ("elec.fr", "/forum/", "https://www.elec.fr/forum/index.php"))
        self.assertEqual(tidy(site, start, "http://elec.fr/a?utm_source=x&id=2#z"), "https://www.elec.fr/a?id=2")
        self.assertEqual(tidy(site, start, "/showthread.php?t=11&page=1"), "https://www.elec.fr/showthread.php?t=11")
        self.assertTrue(inside(site, "https://docs.elec.fr/forum/x"))
        for url in ("https://elec.fr.pirate.com/", "https://autreelec.fr/", "https://www.elec.fr@pirate.com/", "https://www.elec.fr:8080/", "ftp://www.elec.fr/", "https://192.168.1.1/"):
            self.assertFalse(inside(site, url, part=False), url)
            self.assertEqual(tidy(site, start, url), "", url)
        self.assertFalse(inside(site, "https://www.elec.fr/boutique/"))
        for bad in ("", "bonjour", "http://localhost/", "http://192.168.1.1/", "https://moi:secret@elec.fr/", "https://elec.fr:8080/", "file:///etc/passwd"):
            with self.assertRaises(ValueError, msg=bad):
                parse_start(bad)

    def test_pages_inutiles(self):
        r = "https://elec.fr/"
        for x in ("login.php", "wp-admin/x", "index.php?action=profile;u=2&action=profile", "a?sort=price", "viewtopic.php?p=3", "wiki/Special:Random", "a.zip", "a/b/a/b/a/b", "x?replytocom=2"):
            self.assertTrue(useless(r + x), x)
        for x in ("", "comment-remove-solder-iron.html", "compte-rendu/tp1.html", "doc/shift-register.html", "notice.pdf", "viewtopic.php?f=1&t=3", "showthread.php?123-alim", "download/schema.pdf"):
            self.assertFalse(useless(r + x), x)

    def test_lecture_page(self):
        p = SitePage()
        p.feed("<nav><a href='/a'>A</a></nav><table><tr><td>R1</td><td>100 ohms</td></tr></table><a href='/grand.jpg'><img src='/petit.jpg' alt='Carte'></a><img src='x.png' width='16'><a href='/fin'>Fin")
        p.close()
        self.assertEqual([x[0] for x in p.found], ["/a", "/grand.jpg", "/fin"])
        self.assertEqual(p.images, [("/grand.jpg", "Carte")])
        self.assertIn("R1 | 100 ohms", p.result())

    def test_ancien_alphabet(self):
        body = "<html><head><meta charset='iso-8859-1'><title>x</title></head><body>".encode() + ("Dépannage électronique. " * 5).encode("latin-1") + b"</body></html>"
        with patch("atlas.web.fetch", return_value=("https://a.fr/", "text/html", body)):
            self.assertIn("Dépannage électronique", web.read_page("https://a.fr/")["text"])

    def test_explorateur_refuse_une_adresse(self):
        with tempfile.TemporaryDirectory() as tmp:
            memory = Memory(Path(tmp) / "a.db")
            ex = Explorer(tmp, memory, EngineShare(FakeEngine(), threading.Lock()), Direction(memory))
            try:
                with self.assertRaisesRegex(ValueError, "Apprendre un site"):
                    ex.start("https://www.elec.fr/forum/")
                ex.configure({"topics": ["https://www.elec.fr/", "électronique"]})
                self.assertEqual(ex.topics(), ["électronique"])
            finally:
                ex.close()


class ServerTests(ServerBase):
    def call(self, path, body=None, code=200):
        c = http.client.HTTPConnection("127.0.0.1", self.app.server_port, timeout=20)
        c.request("GET" if body is None else "POST", path, None if body is None else json.dumps(body), {"X-Local-Token": self.state.token, "Content-Type": "application/json", "Origin": f"http://127.0.0.1:{self.app.server_port}"})
        r = c.getresponse()
        data = json.loads(r.read())
        c.close()
        self.assertEqual(r.status, code, data)
        return data

    def test_adresses_et_reglages(self):
        with patch.object(self.state.sites, "tick", return_value=False):
            self.call("/api/sites/add", {"url": "http://192.168.1.1/"}, 400)
            self.call("/api/sites/inconnu", {}, 400)
            self.assertEqual(self.call("/api/sites/config", {"max_pages": 200, "start_hour": 23, "end_hour": 7})["config"]["max_pages"], 200)
            r = self.call("/api/sites/add", {"url": "https://www.elec.fr/", "goal": "Dépanner"})["sites"][0]
            self.assertEqual((r["host"], r["state"], r["max"]), ("elec.fr", "en_attente", 200))
            self.assertEqual(self.call("/api/sites/pause", {"id": r["id"]})["sites"][0]["state"], "pause")
            self.assertEqual(self.call("/api/sites/sheets", {"id": r["id"]}), [])
            self.assertEqual(self.call("/api/sites/forget", {"id": r["id"]})["sites"], [])
            self.assertEqual(self.call("/api/sites")["sites"], [])

    def test_tout_arreter_met_en_pause(self):
        from atlas.arret import running
        with patch.object(self.state.sites, "running", True):
            self.assertIn("Apprendre un site", running(self.state))

    def test_effacer_les_souvenirs_detache_les_pages(self):
        """Un numéro de note libéré peut resservir : « Oublier ce site » ne doit jamais effacer une autre note."""
        from atlas.mesdonnees import purge_tables
        with self.state.memory.connect() as c:
            c.execute("INSERT INTO site_pages(site,url,state,priority,depth,note) VALUES(1,'https://a.fr/','lue',0,0,NULL)")
            c.execute("INSERT INTO notes(id,title,text,kind,updated) VALUES(77,'t','x','web automatique',0)")
            c.execute("UPDATE site_pages SET note=77")
        purge_tables(self.state.memory.db, {"souvenirs"})
        with self.state.memory.connect() as c:
            self.assertIsNone(c.execute("SELECT note FROM site_pages").fetchone()[0])


if __name__ == "__main__":
    unittest.main()
