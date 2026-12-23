"""v0.13.0 : page Direction (mission, objectifs, règles, caractère, autonomie). Modèle local et hébergeurs simulés."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas.direction import CONTEXT_CHARS, Direction, block, clean, compare
from atlas.lessons import Lessons
from atlas.memory import Memory
from atlas.memory_training import build
from tests import test_online


def sample(**kw):
    return {"mission": "Devenir experte en Unity", "objectives": [{"text": "Créer un jeu de plateforme", "state": "en_cours"},
            {"text": "Vieil objectif", "state": "atteint"}],
            "rules": [{"kind": "toujours", "text": "Donner un exemple"}, {"kind": "jamais", "text": "Vouvoyer"},
                      {"kind": "toujours", "text": "Règle suspendue", "on": False}], "tone": "direct", **kw}


class FakeEngine:
    def __init__(self):
        self.calls = []

    def chat(self, model, messages, **kw):
        self.calls.append(messages)
        return f"réponse {len(self.calls)}"


class DirectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.memory = Memory(Path(self.tmp.name) / "a.db")
        self.d = Direction(self.memory)

    def tearDown(self):
        self.tmp.cleanup()

    def test_vide_au_depart(self):
        self.assertEqual(self.d.context(), ("", 0))
        self.assertEqual(self.d.view()["versions"], [])

    def test_contexte(self):
        self.d.save(sample())
        text, left = self.d.context()
        self.assertEqual(left, 0)
        for part in ("TOUJOURS : Donner un exemple", "JAMAIS : Vouvoyer", "experte en Unity", "jeu de plateforme", "sans détour"):
            self.assertIn(part, text)
        self.assertNotIn("suspendue", text)
        self.assertNotIn("Vieil objectif", text)
        self.d.save(sample(enabled=False))
        self.assertEqual(self.d.context(), ("", 0))

    def test_en_ligne_seulement_avec_accord(self):
        self.d.save(sample())
        self.assertEqual(self.d.context(online=True), ("", 0))
        self.d.save(sample(online=True))
        self.assertIn("Unity", self.d.context(online=True)[0])

    def test_validation(self):
        for bad in ({"mission": "x" * 1501}, {"tone": "inconnu"}, {"rules": "texte"}, {"objectives": [{"text": f"o{i}"} for i in range(21)]},
                    {"mission": "mon mot de passe est azerty"}, {"rules": [{"text": "clé sk-abcdefghijklmnop"}]}):
            with self.assertRaises(ValueError, msg=str(bad)[:60]):
                clean(bad)
        # Une règle qui parle de mots de passe sans en donner un reste permise.
        self.assertEqual(clean({"rules": [{"kind": "jamais", "text": "Afficher un mot de passe"}]})["rules"][0]["kind"], "jamais")
        self.assertEqual(clean({"rules": [{"text": "  "}, {"text": "a"}, {"text": "a"}]})["rules"], [{"kind": "toujours", "text": "a", "on": True}])

    def test_place_limitee_les_regles_passent_en_premier(self):
        data = clean({"mission": "M" * 1400, "objectives": [{"text": f"objectif {i} " + "o" * 250} for i in range(20)], "rules": [{"text": "Règle utile"}]})
        text, left = block(data)
        self.assertLessEqual(len(text), CONTEXT_CHARS)
        self.assertIn("Règle utile", text)
        self.assertGreater(left, 0)

    def test_versions_et_retour(self):
        self.d.save(sample())
        self.d.save(sample())                       # rien de changé : pas de nouvelle version
        first = self.d.versions()[0]["id"]
        self.d.save(sample(mission="Autre mission", tone="neutre"))
        self.assertEqual(self.d.versions()[0]["note"], "Changé : mission, caractère")
        self.d.restore(first)
        self.assertEqual(self.d.get()["mission"], "Devenir experte en Unity")
        self.assertEqual(len(self.d.versions()), 3)  # rien n'est perdu
        with self.assertRaises(ValueError):
            self.d.restore(999)

    def test_comparaison_sans_enregistrer(self):
        engine = FakeEngine()
        r = compare(engine, "m", "Explique une boucle", sample())
        self.assertEqual((r["without"], r["with"]), ("réponse 1", "réponse 2"))
        self.assertNotIn("DIRECTION", engine.calls[0][0]["content"])
        self.assertIn("Vouvoyer", engine.calls[1][0]["content"])
        self.assertEqual(self.d.versions(), [])
        with self.assertRaises(ValueError):
            compare(engine, "m", "Explique une boucle", {})

    def test_entrainement(self):
        lessons = Lessons(self.memory)
        lessons.add("Comment créer un personnage de plateforme sous Unity ?", "Utilise un Rigidbody2D et un script de saut.", source="chat",
                    provider="cloudflare", model="m", trainable=True)
        lessons.add("Quelle est la recette de la tarte aux pommes ?", "Des pommes, une pâte et du sucre, puis le four.", source="chat",
                    provider="cloudflare", model="m", trainable=True)
        self.d.save(sample())
        data = build(self.memory)
        rows = {r["question"]: r["answer"] for r in data["train"] + data["valid"]}
        self.assertEqual(rows["Quelle est ta mission ?"], "Devenir experte en Unity")
        self.assertNotIn("suspendue", rows["Quelles règles suis-tu ?"])
        self.assertEqual(data["counts"]["direction"], 3)
        from atlas.memory_training import _items, default_selection
        order = [t for s, _r, t, _p in _items(self.memory, default_selection()) if s == "lecons"]
        self.assertIn("Unity", order[0])            # proche d'un objectif : en premier


class DirectionServer(test_online.ServerBase):
    def test_routes_et_autonomie(self):
        view = self.post("/api/direction/save", sample(autonomy="seul"))
        self.assertEqual(self.state.evolver.config["level"], "auto")
        self.state.evolver.configure({"level": "proposer"})          # changé dans « Skills & agents »
        self.assertEqual(self.state.direction_view()["direction"]["autonomy"], "propose")
        self.post("/api/direction/restore", {"id": view["versions"][0]["id"]})
        self.assertEqual(self.state.evolver.config["level"], "auto")
        self.post("/api/direction/save", {"tone": "inconnu"}, 400)
        self.assertIn("Unity", self.state.evolver._guidance())
        self.assertIn("Unity", self.state.studio.skill_hook("Un jeu en Python")[0])

    def test_rien_en_ligne_sans_accord(self):
        self.post("/api/direction/save", sample(mission="SECRETMISSION"))
        self.ask()
        self.assertNotIn("SECRETMISSION", json.dumps(self.srv.posts))
        self.post("/api/direction/save", sample(mission="SECRETMISSION", online=True))
        self.ask()
        self.assertIn("SECRETMISSION", json.dumps(self.srv.posts))

    def test_chat_local(self):
        self.post("/api/direction/save", sample())
        seen = {}

        def fake(_engine, _memory, _chat, _user, _model, **kw):
            seen.update(kw)
            return "ok", {"sources": [], "memory": [], "warnings": [], "model": "local", "query": ""}
        with patch("atlas.server.reply", side_effect=fake), patch.object(self.state.engine, "resolve", return_value=("local", 8192, 1024, {})):
            self.ask(model="auto")
        self.assertIn("JAMAIS : Vouvoyer", seen["skills_context"])
        with patch.object(self.state.engine, "resolve", return_value=("local", 8192, 1024, {})), patch.object(self.state.engine, "chat", return_value="r"):
            self.assertEqual(self.post("/api/direction/test", {"question": "Une boucle ?"})["with"], "r")


if __name__ == "__main__":
    unittest.main()
