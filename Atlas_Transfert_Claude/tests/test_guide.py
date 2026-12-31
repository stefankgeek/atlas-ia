"""v0.18.0 : guide « Premiers pas ». Moteur local et hébergeur simulés."""
import json
import re
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas.guide import STEPS, Guide, clean
from tests.test_online import OVH, ServerBase

STATIC = Path(__file__).parents[1] / "atlas" / "static"


class GuideTests(ServerBase):
    def setUp(self):
        super().setUp()
        self.post("/api/online/config", {"enabled": False})
        self.engine(["qwen3:4b"])

    def engine(self, models, connected=True):
        """Remplace l'état du moteur : aucun Ollama n'est lancé pendant les tests."""
        status = {"connected": connected, "models": models, "message": "", "auto": {"model": models[0]} if models else {},
                  "download": {"active": False, "text": "", "progress": 0}}
        p = patch.object(self.state.engine, "status", return_value=status)
        p.start()
        self.addCleanup(p.stop)

    def step(self, name):
        return next(s for s in self.state.guide.status()["steps"] if s["id"] == name)

    def run_row(self, state, why=""):
        with self.state.memory.connect() as c:
            c.execute("INSERT INTO exam_runs(created,version,state,why,results) VALUES(1,'v',?,?,?)",
                      (state, why, json.dumps([{"key": "a", "topic": "Bases", "question": "q", "ok": True}, {"key": "b", "topic": "Bases", "question": "r", "ok": False}])))

    def test_depart(self):
        s = self.state.guide.status()
        self.assertEqual([x["id"] for x in s["steps"]], list(STEPS))
        self.assertEqual((s["done"], s["finished"], s["hidden"]), (1, False, False))     # seule l'IA locale est là
        self.assertEqual(self.srv.posts, [])                                             # regarder le guide n'envoie rien
        self.assertFalse(self.state.online.config["enabled"])

    def test_ia_conseillee(self):
        self.engine([])
        with patch.object(self.state.engine, "refresh_hardware", return_value={"ram": 16, "ram_free": 12, "cores": 8, "gpu": []}), \
                patch("atlas.guide.disk_free", return_value=500):
            s = self.step("modele")
        self.assertFalse(s["done"])
        self.assertGreater(s["suggested"]["gb"], 0)
        self.engine([], connected=False)
        self.assertIsNone(self.step("modele")["suggested"])

    def test_niveau(self):
        s = self.step("niveau")
        self.assertEqual((s["done"], s["model"], s["recommended"]["gb"] > 0), (False, None, True))
        self.post("/api/guide", {"choice": "examen"})                                    # seule cette étape se valide par un choix
        self.assertFalse(self.step("niveau")["done"] or self.step("examen")["done"])
        self.post("/api/guide", {"choice": "niveau"})
        self.assertTrue(self.step("niveau")["done"])
        self.assertEqual(self.srv.posts, [])

    def test_essai_en_ligne(self):
        self.srv.modes["ovh"] = 500
        self.post("/api/guide/online", {}, 400)
        self.assertFalse(self.state.online.config["enabled"])                            # essai raté : rien n'est autorisé
        self.assertFalse(self.step("enligne")["done"])
        self.srv.modes.clear()
        self.srv.posts.clear()
        r = self.post("/api/guide/online", {})
        self.assertIn("OVHcloud répond", r["tested"])
        self.assertTrue(self.state.online.config["enabled"])
        self.assertTrue(self.step("enligne")["done"])
        self.assertEqual([(p["_provider"], p["messages"][0]["content"]) for p in self.srv.posts], [("ovh", "Bonjour")])

    def test_mode_strict(self):
        with patch.object(type(self.state.evolutive), "mode", "strict"):
            self.assertIn("stricte", self.post("/api/guide/online", {}, 400)["error"])
        self.assertEqual(self.srv.posts, [])

    def test_essai_ou_reponse_hors_du_guide(self):
        self.post("/api/online/test", {"provider": "ovh"})
        self.assertFalse(self.step("enligne")["done"])                                   # pas encore autorisées
        self.post("/api/online/config", {"enabled": True})
        self.assertFalse(self.step("enligne")["done"])
        self.ask(model=OVH)
        self.assertTrue(self.step("enligne")["done"])

    def test_objectif(self):
        self.state.direction.save({"mission": "Ma mission", "rules": [{"text": "Une règle"}], "objectives": [{"text": "Ancien", "state": "atteint"}],
                                   "enabled": False})
        self.assertFalse(self.step("objectif")["done"])
        self.post("/api/guide/objective", {"text": "  Apprendre   Python "})
        d = self.state.direction.get()
        self.assertEqual([o["text"] for o in d["objectives"]], ["Ancien", "Apprendre Python"])
        self.assertEqual((d["mission"], d["rules"][0]["text"], d["enabled"]), ("Ma mission", "Une règle", True))
        self.post("/api/guide/objective", {"text": "Ancien"})                            # un objectif atteint peut être repris
        self.assertEqual(self.step("objectif")["goals"], ["Ancien", "Apprendre Python"])
        for bad in ("", "ab", "écrire à moi@exemple.fr", "mon mot de passe est azerty12"):
            self.post("/api/guide/objective", {"text": bad}, 400)
        self.assertEqual(len(self.state.direction.get()["objectives"]), 2)

    def test_autonomie_locale(self):
        self.state.teacher.configure({"local_only": True})
        self.assertTrue(self.state.teacher.topics())                                     # domaines ajoutés par Atlas
        self.assertFalse(self.step("objectif")["done"])                                  # ce n'est pas un objectif de la personne
        s = self.step("professeur")
        self.assertEqual((s["local"], s["obstacle"]), (True, ""))
        self.post("/api/guide/objective", {"text": "Apprendre Python"})
        self.assertEqual(self.step("objectif")["goals"], ["Apprendre Python"])

    def test_examen(self):
        self.run_row("echec", "Moteur coupé")
        self.assertEqual((self.step("examen")["done"], self.step("examen")["why"]), (False, "Moteur coupé"))
        self.run_row("termine")
        s = self.step("examen")
        self.assertEqual((s["done"], s["good"], s["asked"], s["why"]), (True, 1, 2, ""))

    def test_professeur_reste_fait_apres_effacement(self):
        t = self.state.teacher
        t.last_run = 1.0
        item = {"topic": "Python", "kind": "savoir", "question": "q", "known": None, "mine": "", "answers": [], "proof": "", "log": ""}
        t._record({**item, "state": "echec", "why": "Aucune réponse"})
        self.assertEqual((self.step("professeur")["done"], self.step("professeur")["why"]), (False, "Aucune réponse"))
        t._record({**item, "state": "apprise", "why": ""})
        self.assertEqual(self.step("professeur")["counts"]["apprise"], 1)
        self.post("/api/teacher/clear", {})
        self.assertTrue(self.step("professeur")["done"])

    def test_passer_masquer_et_garder(self):
        for s in STEPS[1:]:
            r = self.post("/api/guide", {"skip": s})
        self.assertEqual((r["finished"], r["done"]), (True, 1))
        self.post("/api/guide", {"skip": "autre"}, 400)
        self.assertTrue(self.post("/api/guide", {"hidden": True})["hidden"])
        again = Guide(self.state.path, self.state).status()                              # relu au redémarrage
        self.assertTrue(again["hidden"] and again["finished"])

    def test_fichier_abime(self):
        self.assertEqual(clean([1]), {"hidden": False, "skipped": [], "reached": []})
        self.assertEqual(clean({"skipped": ["examen", "x", 3], "reached": "examen"})["skipped"], ["examen"])

    def test_interface(self):
        html, js = ((STATIC / n).read_text(encoding="utf-8") for n in ("index.html", "app.js"))
        for name in ("guide-open", "guide-card", "guide-dialog", "guide-steps", "guide-view", "guide-foot"):
            self.assertIn(f'id="{name}"', html)
        block = js.split("guide « Premiers pas »")[1]
        for name in STEPS:
            self.assertIn(name + "(s)", block)

    def test_memoire_et_nouveautes(self):
        """v0.79.1 : la mémoire est vide au départ, et les accès, l'écran, les plugins et la 3D ont leur place."""
        block = (STATIC / "app.js").read_text(encoding="utf-8").split("guide « Premiers pas »")[1].split("manuel intégré")[0]
        self.assertIn("la mémoire d'Atlas est vide au départ", block)
        html = (STATIC / "index.html").read_text(encoding="utf-8")
        for name in ("memory-open", "site-open", "learning-open", "savoir-open", "access-open", "plugins-open", "neural-open"):
            self.assertIn(f'"{name}"', block)
            self.assertIn(f'id="{name}"', html)
        self.assertIn("Voir l'écran", block)


class Aides(unittest.TestCase):
    """v0.79.1 : le vrai clic sur chaque « i » est dans outils/essai_aides.js."""

    def setUp(self):
        self.html, self.js = ((STATIC / n).read_text(encoding="utf-8") for n in ("index.html", "app.js"))

    def test_identifiants_uniques(self):
        ids = re.findall(r'\sid="([^"]+)"', self.html)
        self.assertEqual({i for i in ids if ids.count(i) > 1}, set())

    def test_chaque_i_a_son_texte(self):
        texts = self.js.split("const INFOS={")[1].split("\n};")[0]
        names = re.findall(r'(?m)^  "?([\w-]+)"?:"', texts)
        self.assertEqual({n for n in names if names.count(n) > 1}, set())      # un nom en double : un « i » montre le texte d'un autre
        known = set(names)
        self.assertEqual(set(re.findall(r'data-info="([^"]+)"', self.html)) - known, set())


if __name__ == "__main__":
    unittest.main()
