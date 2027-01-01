"""Familles d'architectures, variantes des fiches et corrections préparées (v0.87.0). Sans PyTorch."""
import copy
import json
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas import variantes
from atlas.evolutive import adl, familles
from atlas.evolutive.dnge import templates
from atlas.evolutive.store import Store

TASK = {"length": 8, "positions": 2, "classes": 10}


def row(spec, note, generation=0, parent=None, parent2=None, name=None):
    spec = {**copy.deepcopy(spec), "nom": name or spec["nom"]}
    return {"hash": name or adl.digest(spec), "spec": json.dumps(spec), "parent": parent, "generation": generation, "created": generation, "fitness": json.dumps({"tâche": "t", "validation": note, "paramètres": 1000, "parent2": parent2})}


class FamilyTests(unittest.TestCase):
    def setUp(self):
        self.dense, self.gru, self.conv, self.sin = templates(TASK)

    def test_ce_qui_se_ressemble_reste_ensemble(self):
        bigger = copy.deepcopy(self.dense)
        bigger["couches"][2]["dim"] = 256
        self.assertEqual(familles.distance(self.dense, self.dense), 0)
        self.assertLess(familles.distance(self.dense, bigger), familles.NEAR)
        self.assertGreater(familles.distance(self.dense, self.gru), familles.NEAR)
        self.assertEqual(len(familles.group([row(t, .5) for t in templates(TASK)])), 4)       # chaque modèle de départ fonde la sienne
        self.assertEqual(len(familles.group([row(self.dense, .5), row(bigger, .6, 1), row(self.gru, .4)])), 2)

    def test_une_famille_sans_progres_s_arrete_sauf_la_meilleure(self):
        rows = [row(self.dense, .5), row(self.gru, .9)] + [row(self.dense, .4, g, name=f"d{g}") for g in range(1, 7)]
        found = {f["nom"]: f for f in familles.group(rows)}
        self.assertTrue(found["dense-gelu"]["arrêtée"])
        self.assertFalse(found["récurrent"]["arrêtée"])
        self.assertTrue(all(familles.parents(list(found.values()), {}, random.Random(i))[0]["hash"] == adl.digest(self.gru) for i in range(20)))

    def test_trop_d_enfants_laisse_la_place(self):
        rows = [row(self.dense, .8, name="a"), row(self.dense, .8, name="b")]
        rows += [row(self.dense, .1, 1, parent="a", name=f"e{i}") for i in range(20)]
        count = familles.children(rows)
        self.assertEqual(count, {"a": 20})
        picks = [familles.parents(familles.group(rows), count, random.Random(i))[0]["hash"] for i in range(200)]
        self.assertGreater(picks.count("b"), 5 * picks.count("a"))

    def test_essais_rates_comptes_mais_jamais_parents(self):
        bad = {**row(self.dense, 0, 1, parent="a", name="raté"), "fitness": json.dumps({"tâche": "t", "erreur": "instable", "parent2": "b"})}
        rows = [row(self.dense, .5, name="a"), bad]
        self.assertEqual(familles.children(rows), {"a": 1, "b": 1})
        self.assertEqual([m["hash"] for f in familles.group(rows) for m in f["membres"]], ["a"])

    def test_croisement_toujours_valide(self):
        for i in range(60):
            a, b = random.Random(i).sample([self.dense, self.gru, self.conv, self.sin], 2)
            before = json.dumps([a, b])
            child = familles.cross(a, b, random.Random(i))
            adl.validate(child)
            self.assertEqual(json.dumps([a, b]), before)
        self.assertIsNone(familles.cross({**self.dense, "couches": self.dense["couches"][:1]}, self.gru, random.Random(1)))

    def test_trop_de_familles_se_regroupent(self):
        words, rows = ["norme", "porte", "attention", "abandon", "conv1d"], []
        for i in range(60):                             # des piles de couches tirées au hasard, presque sans point commun
            rng, spec = random.Random(i), copy.deepcopy(self.dense)
            spec["couches"] = [{"op": "embed_octets", "dim": 8}, *({"op": rng.choice(words), "dim": 8} for _ in range(3 + i % 12)), {"op": "aplatir"}]
            rows.append(row(spec, .5, name=f"x{i}"))
        self.assertGreater(len(familles._group(rows, .1)), familles.MOST)
        with patch.object(familles, "NEAR", .1):
            self.assertLessEqual(len(familles.group(rows)), familles.MOST)

    def test_vue_recalculee_quand_l_archive_change(self):
        with tempfile.TemporaryDirectory() as d:
            store = Store(Path(d) / "e.sqlite3")
            self.assertEqual(familles.of_store(store), [])
            for r in (row(self.dense, .5, name="a"), row(self.gru, .6, name="b"), row(self.conv, .7, 1, "a", "b", name="c")):
                store.execute("INSERT INTO archs(hash,spec,parent,generation,run,mutation,fitness,status,created) VALUES(?,?,?,?,1,'x',?,'évaluée',?)", (r["hash"], r["spec"], r["parent"], r["generation"], r["fitness"], r["created"]))
            found = familles.of_store(store)
            self.assertEqual({f["nom"]: f["état"] for f in found}, {"a": "jeune", "b": "jeune", "c": "jeune"})
            self.assertEqual(next(f for f in found if f["nom"] == "c")["avec"], ["a", "b"])
            json.dumps(found)


class VariantTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.a = variantes.Archive(Path(tmp.name) / "v", random.Random(1))

    def add(self, body, score, mark="m", parent=""):
        return self.a.add("fiche", "desc", body, {"score": score, "details": []}, mark, parent)

    def test_questions_mises_de_cote(self):
        tests = [{"question": f"q{i}", "expect": []} for i in range(8)]
        work, aside = variantes.split(tests)
        self.assertEqual((len(work), len(aside)), (6, 2))
        self.assertEqual(variantes.split(tests[::-1])[1], aside[::-1])           # l'ordre écrit ne change pas le choix
        self.assertEqual(variantes.split(tests[:3]), (tests[:3], []))

    def test_repart_d_une_bonne_variante_peu_essayee(self):
        a, b = self.add("a", .6), self.add("b", .6)
        for _ in range(20):
            self.a.tried("fiche", a["id"])
        picks = [self.a.parent("fiche", "m")["id"] for _ in range(100)]
        self.assertGreater(picks.count(b["id"]), 80)

    def test_notes_d_anciens_tests_ecartees(self):
        self.add("vieille", .9, "ancien")
        new = self.add("neuve", .2, "m")
        self.assertEqual({self.a.parent("fiche", "m")["id"] for _ in range(30)}, {new["id"]})
        self.assertEqual([v["old"] for v in self.a.view("fiche", "desc", "neuve")], [False, True])

    def test_nombre_borne_et_la_derniere_reste(self):
        for i in range(30):
            last = self.add(f"v{i}", .9 if i < 29 else 0)
        rows = self.a.rows("fiche")
        self.assertEqual(len(rows), variantes.KEEP)
        self.assertEqual(rows[-1]["id"], last["id"])

    def test_fichier_abime(self):
        self.add("a", .5)
        (self.a.dir / "fiche.json").write_text("{", encoding="utf-8")
        self.assertEqual((self.a.rows("fiche"), self.a.summary()), ([], {}))


if __name__ == "__main__":
    unittest.main()
