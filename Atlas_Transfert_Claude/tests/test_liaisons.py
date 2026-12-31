"""v0.70.0 : des réseaux qui grandissent d'abord, se relient, et reconnaissent les calculs demandés dans le chat."""
import json
import random
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas.evolutive import adl, demandes, eteint
from atlas.evolutive.store import Store
from atlas.evolutive.worker import Worker
from atlas.neural_live.paquets import BUS
from tests import test_plus

try:
    import torch
except ImportError:
    torch = None


def dense(*dims):
    return [{"op": "embed_octets", "dim": 8}, {"op": "aplatir"}, *({"op": "dense", "dim": d} for d in dims)]


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.s = Store(self.dir / "evolutive.sqlite3")

    def net(self, domain, score, layers=None, state="actif", params=1000):
        return self.s.execute("INSERT INTO networks(name,domain,hash,version,spec,params,state,metrics,path,origin,created) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                              (domain, domain, "x", 1, json.dumps({"nom": domain, "couches": layers or dense(32)}), params, state, json.dumps({"test_scellé": score}), "", "usine", time.time()))

    def worker(self, seed=1):
        from atlas.evolutive.dnge import DNGE
        w = Worker.__new__(Worker)
        w.store, w.data, w.rng = self.s, self.dir, random.Random(seed)
        w.dnge = DNGE(self.s, self.dir)
        return w


class RequestTests(unittest.TestCase):
    def test_calculs_exacts(self):
        for kind, text, wanted in (("couleurs", "resistance rouge rouge marron", "220"), ("couleurs", "resistance jaune violet orange or", "47"), ("tension", "tension pour 2 A dans 12 ohm", "24"),
                                   ("décimal", "0x1f en decimal", "31"), ("hexadécimal", "255 en hexa", "FF"), ("binaire", "10 en binaire", "1010"), ("pourcentage", "20% de 150", "30"), ("calcul", "combien font 12 x 12", "144")):
            got = demandes.solve(kind, demandes.clean(text))
            self.assertIsNotNone(got, text)
            self.assertIn(wanted, got[0], text)

    def test_se_tait_si_ce_n_est_pas_un_calcul(self):
        for text in ("vis 4x40", "24/7 c'est quoi", "erreur 0x80070005 windows", "bleu blanc rouge", "traduis bleu blanc rouge en anglais", "tableau rouge vert bleu en rgb", "ecris un programme qui calcule 12 x 12"):
            for kind in demandes.KINDS:
                self.assertIsNone(demandes.solve(kind, demandes.clean(text)), (kind, text))

    def test_phrases_de_l_examen_calculables(self):
        for kind, rows in demandes.EXAM.items():
            for text in rows if kind != "autre" else ():
                self.assertIsNotNone(demandes.solve(kind, demandes.clean(text)), text)


class ChoiceTests(Base):
    def test_donneurs_les_plus_proches_d_abord(self):
        w = self.worker()
        self.net("ohm", .3)
        near, far, weak = self.net("résistances", .9), self.net("inversion", .99), self.net("parité", .4)
        self.assertEqual(w.donors("ohm"), [near, far])          # la matière voisine d'abord, jamais un réseau trop faible
        self.assertNotIn(weak, w.donors("ohm"))
        w.rest("dnge_carnet", "ohm", {"reliés": [near]})
        self.assertEqual(w.donors("ohm"), [far])                # celui qui n'a pas aidé n'est pas reproposé

    def test_pas_de_liaison_sans_memoire(self):
        w = self.worker()
        self.net("ohm", .3), self.net("résistances", .9)
        with patch.object(Worker, "room", staticmethod(lambda: 1500)):
            self.assertEqual(w.donors("ohm"), [])

    def test_un_reseau_parfait_n_est_plus_reduit(self):
        w = self.worker()
        with patch.object(Worker, "neural_tasks", lambda self: ["parité", "ohm"]):
            self.net("parité", 1.0), self.net("ohm", .5)
            for t in ("parité", "ohm"):
                w.rest("dnge_carnet", t, {"modèles": 99})
            seen = {(p["task"], p["how"]) for _, p, _ in (w.next_network() for _ in range(40))}
        self.assertEqual({t for t, _ in seen}, {"ohm"})
        self.assertEqual({h for _, h in seen}, {"élargir", "approfondir", "relier"})

    def test_reseau_des_demandes_eteint(self):
        w = self.worker()
        self.assertIn("demandes", w.neural_tasks())
        eteint.mark(self.s, "réseau:demandes", "éteint")
        self.assertNotIn("demandes", w.neural_tasks())


@unittest.skipUnless(torch, "PyTorch absent")
class LinkTests(Base):
    def test_relier_garde_ce_qu_il_savait(self):
        w = self.worker()
        a, b = w.dnge.create_for("addition", steps=30), w.dnge.create_for("parenthèses", steps=30)
        for r in (a, b):
            w.dnge.activate(r["id"], "test")
        origin = {k: v.clone() for k, v in w.dnge.load(b["id"])[0].state_dict().items()}
        r = w.dnge.grow("addition", "relier", steps=20, donor=b["id"])
        self.assertLess(r["drift"], 1e-3)                       # au moment de relier, sa réponse ne change pas
        saved = json.loads(self.s.one("SELECT spec FROM networks WHERE id=?", (r["id"],))["spec"])["couches"]
        self.assertEqual([x["domaine"] for x in adl.links(saved)], ["parenthèses"])
        self.assertGreater(r["after"]["neurones_ajoutés"], 0)
        for k, v in w.dnge.load(b["id"])[0].state_dict().items():
            self.assertTrue(torch.equal(v, origin[k]), k)       # le réseau d'origine est intact
        w.dnge.load(r["id"])                                    # relisible seul, avec sa copie

    def test_un_reseau_relie_voyage_seul(self):
        """Reçu sur un PC qui n'a pas le réseau d'origine, il marche quand même : sa copie part avec lui."""
        from atlas.evolutive import usine
        w = self.worker()
        a, b = w.dnge.create_for("addition", steps=30), w.dnge.create_for("parenthèses", steps=30)
        for r in (a, b):
            w.dnge.activate(r["id"], "test")
        g = w.dnge.grow("addition", "relier", steps=20, donor=b["id"])
        self.assertEqual(usine.pack(self.s, self.dir, [g["id"]]), [g["id"]])
        raw = (Path(self.s.one("SELECT path FROM networks WHERE id=?", (g["id"],))["path"]) / usine.PACK).read_bytes()
        there = self.dir / "autre"
        there.mkdir()
        other = Store(there / "evolutive.sqlite3")
        said, kept = usine.receive(other, there, "addition", raw, {}, "croissance : relier", "PC-salon")
        self.assertTrue(kept, said)
        from atlas.evolutive.dnge import DNGE
        net = DNGE(other, there).active("addition")
        self.assertEqual([x["domaine"] for x in adl.links(json.loads(net["spec"])["couches"])], ["parenthèses"])
        x = torch.randint(0, 256, (4, 8))
        with torch.no_grad():
            self.assertTrue(torch.equal(w.dnge.load(g["id"])[0].eval()(x), DNGE(other, there).load(net["id"])[0].eval()(x)))


@unittest.skipUnless(torch, "PyTorch absent")
class ServeTests(test_plus.Base):
    """Un vrai réseau, né ici, qui répond par la vraie route du chat."""

    def setUp(self):
        super().setUp()
        torch.set_num_threads(2)
        self.evo = self.state.evolutive
        self.evo.config.update(active=True, mode="évolution")
        self.evo._publish_state()
        self.exam = self.born()

    def born(self):
        """Par le vrai moteur de fond, avec le dossier que le serveur lui donne : c'est lui qui écrit, et le chat qui lit."""
        w = Worker(self.evo.dir)
        self.dnge = w.dnge
        return w.run_task({"kind": "dnge.create", "payload": {"task": "demandes"}})["examen"]

    def test_du_reseau_a_la_reponse(self):
        store = self.evo.store
        self.assertTrue(self.exam["utilisé"], self.exam)
        self.assertEqual(self.exam["fausses"], 0)
        # Le calcul refait avec numpy donne la même chose que PyTorch.
        q = demandes.clean("kel resistence pour rouge rouge marron")
        nid = store.get_meta("demandes_bilan")["id"]
        model = self.dnge.load(nid)[0].eval()
        net = self.evo.reader.load()
        with torch.no_grad():
            there = model(torch.tensor([demandes.encode(q)]))[0]
        import numpy as np
        x = demandes._forward(net["spec"]["couches"], net["poids"], "body", np.array(demandes.encode(q)))
        here = net["poids"]["head.weight"] @ x + net["poids"]["head.bias"]
        self.assertLess(float(np.abs(here - there.numpy().ravel()).max()), 1e-3)

        cid = self.state.memory.new_chat()
        before = BUS.count
        r = self.post("/api/chat", {"chat": cid, "message": "kel resistence pour rouge rouge marron"})
        self.assertIn("220", r["answer"])
        self.assertEqual((r["metadata"]["reconnu"]["genre"], r["metadata"]["model"]), ("couleurs", ""))
        self.assertIn(f"dnge:{nid}", json.dumps(BUS.since(before), ensure_ascii=False, default=str))
        self.assertEqual(store.get_meta("demandes_servi"), 1)
        with patch.object(self.evo, "calculate", side_effect=AssertionError("une correction n'est pas un calcul")):
            self.post("/api/chat", {"chat": cid, "message": "non, 12 x 3 = 36"})

        # Une croissance moins bonne aux phrases écrites à la main ne prend pas la place.
        g = self.dnge.grow("demandes", "élargir", steps=1)
        with patch.object(demandes, "exam", return_value={"bonnes": 1, "fausses": 0, "sur": 89}):
            self.assertFalse(demandes.keep_better(store, self.dnge, g["id"], True))
        self.assertEqual((self.dnge.active("demandes")["id"], self.evo.reader.load()["id"]), (nid, nid))

        # Une base reprise sans ce fichier : le moteur le refait au démarrage, sans réentraîner.
        self.evo.reader.path.unlink()
        self.assertIsNone(self.evo.calculate("kel resistence pour rouge rouge marron"))
        Worker(self.evo.dir)
        self.assertIsNotNone(self.evo.calculate("kel resistence pour rouge rouge marron"))

        self.assertIsNone(self.evo.calculate("bonjour, raconte-moi ta journée"))
        self.assertIsNone(self.evo.calculate("vis 4x40"))
        eteint.mark(store, "réseau:demandes", "éteint")
        self.assertIsNone(self.evo.calculate("kel resistence pour rouge rouge marron"))
        eteint.mark(store, "réseau:demandes")
        self.evo.config["mode"] = "classique"
        self.assertIsNone(self.evo.calculate("kel resistence pour rouge rouge marron"))


if __name__ == "__main__":
    unittest.main()
