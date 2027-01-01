"""Journaux (v0.86.0) : erreurs regroupées, anciennes ou nouvelles, nettoyage, sources relues et masquage. Aucun réseau."""
import io
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas import journaux
from atlas.journaux import DAY, Ear, Journaux, tidy
from atlas.server import AppServer, Handler, State

STATIC = Path(journaux.__file__).parent / "static"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state = State(Path(self.tmp.name))
        self.now = time.time()
        self.me = self.state.journaux
        self.me.clock = lambda: self.now

    def tearDown(self):
        self.state.close()
        self.tmp.cleanup()

    def titles(self, name, **k):
        return [r["title"] for r in self.me.rows(name, **k)]


class Errors(Base):
    def one(self):
        rows = self.me.rows("erreurs")
        self.assertEqual(len(rows), 1)
        return rows[0]

    def test_same_error_is_one_line_with_dates(self):
        first = self.now
        self.me.add("travail", "Lecture 12 arrêtée")
        self.now += 60
        self.me.add("travail", "Lecture 15 arrêtée")
        r = self.one()
        self.assertEqual((r["count"], r["first"], r["at"], r["status"]), (2, first, self.now, "nouvelle"))

    def test_old_error_is_not_presented_as_new(self):
        self.me.add("travail", "Panne")
        self.assertEqual(len(self.me.today()["look"]), 1)
        self.now += 2 * DAY
        self.assertEqual(self.one()["status"], "ancienne")
        self.assertEqual((self.me.fresh(), self.me.today()["look"]), ([], []))
        self.me.add("travail", "Panne")
        self.assertEqual(self.one()["status"], "revenue")

    def test_fixed_error_reopens_when_it_comes_back(self):
        key = self.me.add("travail", "Panne")
        self.me.fix(key, True)
        self.assertEqual((self.one()["status"], self.me.fresh()), ("reglee", []))
        self.me.add("travail", "Panne")
        self.assertEqual(self.one()["status"], "revenue")

    def test_kept_on_disk_and_cleaned_by_age(self):
        self.me.add("travail", "Vieille")
        self.now += 31 * DAY
        self.me.add("travail", "Récente")
        again = Journaux(self.state, self.me.clock)
        self.assertEqual(len(again.errors), 2)
        again.configure({"days": 30})
        self.assertEqual([e["title"] for e in again.errors.values()], ["Récente"])
        self.assertEqual(Journaux(self.state).days, 30)
        with self.assertRaises(ValueError):
            again.configure({"days": 3})

    def test_cleaning_keeps_chats_notes_and_networks(self):
        chat = self.state.memory.new_chat()
        self.state.memory.add_exchange(chat, "Bonjour", "Salut", {"model": "faux"})
        self.state.memory.add_note("Titre", "Texte")
        c = self.state.conscience
        c._write({"name": "Examen", "start": self.now - 40 * DAY, "end": self.now - 40 * DAY, "state": "fini", "why": ""})
        self.state.plus.journal.add("travail", "x", "lire", "a.txt")
        self.me.configure({"days": 30})
        self.assertEqual((c.done, len(self.state.plus.journal.view()["rows"])), ([], 1))
        for name in journaux.NAMES:
            self.now += 1
            self.me.clear(name)
            self.assertEqual(self.me.rows(name), [], name)
        self.assertEqual(len(self.state.memory.messages(chat)), 2)
        self.assertEqual(len(self.state.memory.list_notes()), 1)

    def test_nothing_private_is_written(self):
        text = tidy("Mot de passe: Abc12345 dans C:\\Users\\camille\\Documents, clé sk-abcdefghijklmnopqrstuvwxyz123456")
        for secret in ("Abc12345", "camille", "sk-abcdef"):
            self.assertNotIn(secret, text)
        self.assertIn("Documents", text)
        self.assertEqual(tidy("Le token est refusé"), "Le token est refusé")

    def test_console_errors_and_crashes_are_heard(self):
        out = io.StringIO()
        ear = Ear(out, self.me.heard)
        print("Plugins :", repr(OSError("disque")), file=ear)
        print("Erreur interne :", repr(ValueError("x")), file=ear)
        print("Atlas démarre : tout va bien", file=ear)
        self.assertIn("Atlas démarre", out.getvalue())
        self.assertEqual(self.one()["title"], "Plugins : OSError")
        try:
            {}["absent"]
        except KeyError as exc:
            self.me.crash(exc, "Essai")
        self.assertIn("test_journaux.py:", next(r for r in self.me.rows("erreurs") if r["title"] == "Essai : KeyError")["detail"])

    def test_activity_and_works_feed_the_errors(self):
        self.state.activity.say("erreur", "Demande refusée : Écris un message.")
        self.assertEqual((self.one()["label"], self.me.fresh()), ("Demande refusée", []))        # un refus n'alerte pas
        self.state.conscience._write({"name": "Examen", "start": self.now - 60, "end": self.now, "state": "raté", "why": "IA absente"})
        self.assertEqual([r["title"] for r in self.me.fresh()], ["Examen n'a pas abouti"])
        self.assertEqual(self.me.today()["failed"], "Examen")

    def test_frozen_window(self):
        self.me.screen({"kind": "fige", "seconds": 16, "where": "Atlas Neural Live"})
        r = self.one()
        self.assertEqual((r["label"], r["bad"]), ("Fenêtre figée", True))
        self.assertIn("16 s", r["text"])


class Sources(Base):
    def test_discussion_note_says_how_not_what(self):
        m = self.state.memory
        chat = m.new_chat()
        m.add_exchange(chat, "Quelle météo ?", "TEXTE DE LA REPONSE", {"model": "faux", "query": "météo demain", "memory": [{"id": 1, "title": "Ma ville"}],
                       "sources": [{"url": "https://example.org/meteo", "title": "Météo"}], "metrics": {"cancelled": True}})
        r = self.me.rows("discussions")[0]
        self.assertEqual((r["chat"], r["sites"], r["label"], r["about"]), (chat, ["https://example.org/meteo"], "Internet", False))
        self.assertIn("IA : faux", r["facts"])
        self.assertNotIn("TEXTE DE LA REPONSE", json.dumps(r))
        self.assertEqual(len(self.me.rows("discussions", q="example.org")), 1)
        self.assertEqual(self.me.rows("discussions", q="introuvable"), [])
        m.delete_chat(chat)
        self.assertEqual(self.me.rows("discussions"), [])

    def test_evolution(self):
        self.state.memory.add_note("Titre", "Texte", "document")
        self.state.evolver.log("activation", "skill", "relire-devis", "atlas")
        self.state.plus._journal("durée", "adopté", "mieux")
        got = self.titles("evolution")
        for want in ("Atlas " + self.me.version, "1 document", "relire-devis : activation", "Réflexe « durée » : adopté"):
            self.assertIn(want, got)
        self.assertEqual(self.me.today()["learned"], "1 document")

    def test_version_change_is_noted_once(self):
        self.me.events[-1]["version"] = "0.1"
        self.me._save("versions.json", self.me.events)
        again = Journaux(self.state)
        self.assertEqual((again.events[-1]["from"], len(again.events)), ("0.1", 2))
        self.assertEqual(len(Journaux(self.state).events), 2)

    def test_activity_groups_repeated_actions(self):
        for name in ("a.txt", "b.txt", "c.txt"):
            self.state.plus.journal.add("travail", "x", "lire", name)
        self.assertEqual([r["text"] for r in self.me.rows("activite")], ["c.txt (et d'autres juste avant)"])

    def test_unreadable_source_does_not_empty_the_page(self):
        with patch.object(self.state.exam, "runs", side_effect=OSError("illisible")), patch("sys.stderr", io.StringIO()):
            got = self.titles("evolution")
        self.assertIn("Une partie de ce journal est illisible", got)
        self.assertIn("Atlas " + self.me.version, got)

    def test_period_report_and_export(self):
        key = self.me.add("travail", "Panne", "Raison")
        self.assertIn("Panne", self.me.report(key)["text"])
        self.assertIn("Raison", self.me.export("erreurs")["text"])
        self.now += 3 * DAY
        self.assertEqual((len(self.me.rows("erreurs", days=1)), len(self.me.rows("erreurs", days=7))), (0, 1))


class Web(Base):
    def setUp(self):
        super().setUp()
        self.server = AppServer(("127.0.0.1", 0), Handler)
        self.server.state = self.state
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        super().tearDown()

    def ask(self, path, body=None):
        import http.client
        c = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=10)
        c.request("POST" if body is not None else "GET", path, json.dumps(body) if body is not None else None, {"X-Local-Token": self.state.token, "Content-Type": "application/json", "Origin": f"http://127.0.0.1:{self.server.server_port}"})
        r = c.getresponse()
        return r.status, r.read()

    def test_page_and_addresses(self):
        self.assertEqual(self.ask("/api/plus/journaux/ecran", {"kind": "ecran", "text": "x is undefined", "where": "http://127.0.0.1:1/app.js:3"})[0], 200)
        code, data = self.ask("/api/plus/journaux?j=erreurs&jours=7")
        row = json.loads(data)["rows"][0]
        self.assertEqual((code, row["label"], row["detail"]), (200, "Bug de l'écran", "app.js:3"))
        self.assertEqual(self.ask("/api/plus/journaux/regler", {"id": row["id"], "on": True})[0], 200)
        self.assertEqual(json.loads(self.ask("/api/plus/journaux/neuves")[1]), {"fresh": 0})
        self.assertEqual(self.ask("/api/plus/journaux?j=autre")[0], 400)
        for name in ("/journaux.js", "/veilleur.js"):
            self.assertEqual(self.ask(name)[0], 200)

    def test_internal_error_is_noted_with_its_place(self):
        with patch.object(self.state.journaux, "configure", side_effect=TypeError("valeur")), patch("sys.stderr", io.StringIO()):
            self.assertEqual(self.ask("/api/plus/journaux/config", {"days": 30})[0], 500)
        r = self.me.rows("erreurs")[0]
        self.assertEqual(r["title"], "Demande /api/plus/journaux/config : TypeError")
        self.assertIn("plus.py:", r["detail"])

    def test_screen_has_every_part(self):
        page = (STATIC / "index.html").read_text(encoding="utf-8")
        for name in journaux.NAMES:
            self.assertIn(f'data-journal="{name}"', page)


if __name__ == "__main__":
    unittest.main()
