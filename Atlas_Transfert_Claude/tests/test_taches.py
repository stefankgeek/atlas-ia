"""v0.36.0 : tâches programmées, avec une horloge réglable."""
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from atlas.taches import Tasks, label, next_time, parse

DAY = 86400


class FakeAgent:
    def __init__(self):
        self.on_end, self.runs, self.started, self.busy = [], {}, [], False

    def start(self, goal, folder, rights, **kw):
        if self.busy:
            raise ValueError("Un autre travail utilise déjà ce dossier.")
        self.started.append((goal, kw))
        return {"id": f"r{len(self.started)}"}

    def _log(self, *a):
        pass


class TaskTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.now = datetime(2026, 5, 4, 7, 0).timestamp()       # un lundi
        self.agent, self.notes = FakeAgent(), []
        self.t = self.make()

    def make(self):
        return Tasks(self.tmp.name, self.agent, lambda *a, **k: self.notes.append(a), clock=lambda: self.now)

    def tearDown(self):
        self.tmp.cleanup()

    def add(self, **kw):
        self.t.save_task({"goal": "Résume les nouvelles", "kind": "jour", "time": "8:00", **kw})
        return self.t.rows[-1]

    def test_part_a_l_heure_une_seule_fois(self):
        t = self.add()
        self.assertEqual(datetime.fromtimestamp(t["next"]), datetime(2026, 5, 4, 8, 0))
        self.t.tick()
        self.assertEqual(self.agent.started, [])
        self.now += 3610
        self.t.tick()
        self.t.tick()
        self.assertEqual(len(self.agent.started), 1)
        self.assertTrue(self.agent.started[0][1]["unattended"])
        self.assertEqual(datetime.fromtimestamp(t["next"]), datetime(2026, 5, 5, 8, 0))
        self.assertEqual(self.make().rows[0]["next"], t["next"])        # gardé sur le disque

    def test_pc_eteint(self):
        a, b = self.add(), self.add(catch_up=False)
        self.now += 2 * DAY
        self.t.tick()
        self.assertEqual(len(self.agent.started), 1)                    # un seul rattrapage, pas un par jour manqué
        self.assertIn("run", a["history"][0])
        self.assertIn("éteint", b["history"][0]["error"])
        self.now += 10 * DAY
        self.t.tick()
        self.assertEqual(len(self.agent.started), 1)

    def test_jours_heures_et_une_fois(self):
        base = {"created": self.now}
        week = {**base, "kind": "semaine", "time": "06:30", "days": [0, 4]}
        self.assertEqual(datetime.fromtimestamp(next_time(week, self.now)), datetime(2026, 5, 8, 6, 30))
        self.assertEqual(label(week), "Le lundi, vendredi à 06:30")
        hours = {**base, "kind": "heures", "every": 3}
        self.assertEqual(next_time(hours, self.now), self.now + 3 * 3600)
        self.assertEqual(next_time(hours, self.now + 3 * 3600), self.now + 6 * 3600)
        t = self.add(kind="fois", at="2026-05-04T09:00")
        self.now += 7201
        self.t.tick()
        self.assertFalse(t["enabled"])
        with self.assertRaises(ValueError):
            self.t.enable(t["id"], True)

    def test_saisies_refusees(self):
        for bad in ({"goal": "x"}, {"time": "25:00"}, {"kind": "semaine", "days": []}, {"kind": "heures", "every": 0}, {"kind": "fois", "at": "2020-01-01T00:00"}, {"kind": "autre"}, {"folder": "/"}):
            with self.subTest(bad), self.assertRaises(ValueError):
                self.add(**bad)
        self.assertEqual(self.t.rows, [])

    def test_rappel(self):
        self.add(goal="Appeler le garage", remind=True)
        self.now += 3601
        self.t.tick()
        self.assertEqual((self.notes, self.agent.started), ([("Rappel", "Appeler le garage")], []))

    def test_dossier_occupe_puis_abandon(self):
        self.agent.busy = True
        t = self.add()
        for _ in range(3):
            self.now += 3601
            self.t.tick()
        self.assertEqual(self.notes[0][0], "Tâche non lancée")
        self.assertEqual(datetime.fromtimestamp(t["next"]).hour, 8)

    def test_remarque_transmise(self):
        t = self.add()
        self.agent.on_end[0]({"source": "tache:" + t["id"], "note": "Plus court"}, "avis", True)
        self.now += 3601
        self.t.tick()
        self.assertIn("Plus court", self.agent.started[0][1]["remarks"])
        self.t.forget_remark(t["id"], 0)
        self.assertEqual(t["remarks"], [])

    def test_heure_conseillee(self):
        t = self.add()
        for _ in range(5):
            self.now = t["next"] + 90 * 60                              # le PC s'allume toujours à 9 h 30
            self.t.tick()
        self.assertEqual(self.t.status()["tasks"][0]["advice"], "09:30")

    def test_suggestion_apres_trois_jours(self):
        class R:
            def __init__(self, i, day):
                self.data = {"id": str(i), "source": "toi", "goal": "Range mes factures du mois", "folder": "", "created": datetime(2026, 5, day, 9, 2).timestamp()}
        self.agent.runs = {i: R(i, 1 + i) for i in range(2)}
        self.assertEqual(self.t.status()["suggestions"], [])
        self.agent.runs = {i: R(i, 1 + i) for i in range(3)}
        self.assertEqual(self.t.status()["suggestions"][0]["time"], "09:00")
        self.add(goal="Range mes factures du mois")
        self.assertEqual(self.t.status()["suggestions"], [])


class PhraseTests(unittest.TestCase):
    NOW = datetime(2026, 5, 4, 10, 0)

    def test_demandes_reconnues(self):
        for text, when, goal, remind in (
                ("Chaque matin à 8 h, résume mes mails", "Tous les jours à 08:00", "Résume mes mails", False),
                ("Tous les lundis et jeudis à 18h30 range mes téléchargements", "Le lundi, jeudi à 18:30", "Range mes téléchargements", False),
                ("rappelle-moi demain à 9h d'appeler le garage", "Une fois, le 05/05/2026 à 09:00", "Appeler le garage", True),
                ("Peux-tu toutes les 2 heures vérifier le prix de cette page ?", "Toutes les 2 heures", "Vérifier le prix de cette page", False),
                ("Tous les jours ouvrés, prépare un résumé des nouvelles", "Du lundi au vendredi à 08:00", "Prépare un résumé des nouvelles", False),
                ("Fais-moi un point sur l’actualité tous les soirs", "Tous les jours à 19:00", "Fais-moi un point sur l'actualité", False)):
            with self.subTest(text):
                r = parse(text, self.NOW)
                self.assertEqual((r["label"], r["goal"], r["remind"]), (when, goal, remind))

    def test_phrases_ordinaires(self):
        for text in ("J'ai mal au dos chaque matin, pourquoi ?", "Explique pourquoi chaque jour le soleil se lève", "Écris un poème sur le lundi", "Je travaille tous les jours, fais un planning",
                     "Bonjour", "Que faire demain à Paris ?", "Rappelle-moi ce qu'est un proton", "rappelle-moi aujourd'hui à 9h de sortir"):
            with self.subTest(text):
                self.assertIsNone(parse(text, self.NOW))


if __name__ == "__main__":
    unittest.main()
