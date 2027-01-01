"""Tests de l'intelligence évolutive v0.8 (ACEE, DNGE, ANRE, Guardian).

Couvrent les critères d'acceptation du premier prototype. Les tests neuronaux sont ignorés si
PyTorch est absent ; ceux de Guardian si psutil est absent.
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from atlas.evolutive import acl, adl, exercises, language, privacy
from atlas.evolutive.acee import ACEE
from atlas.evolutive.controller import Evolutive
from atlas.evolutive.store import Store

try:
    import torch
    torch.set_num_threads(2)
    HAS_TORCH = True
except ImportError:
    HAS_TORCH = False
try:
    import psutil  # noqa: F401
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False


def tmpstore():
    d = tempfile.mkdtemp()
    return Store(Path(d) / "e.sqlite3"), Path(d)


class TestACL(unittest.TestCase):
    def test_calcul_exact(self):
        self.assertEqual(acl.calc(acl.parse("(+ 2 (* 3 4))")), 14)
        self.assertEqual(acl.fmt_num(acl.calc(acl.parse("(/ 1 3)"))), "0.333333")
        with self.assertRaises(acl.ACLError):
            acl.calc(acl.parse("(/ 1 0)"))

    def test_inference_transitive(self):
        rule = acl.parse_rule(acl.parse("(règle (si (est-un ?x ?y) (est-un ?y ?z)) (alors (est-un ?x ?z)))"))
        ans = acl.ask(("est-un", "chat", "animal"), [("est-un", "chat", "mammifère"), ("est-un", "mammifère", "animal")], [rule])
        self.assertTrue(ans)

    def test_regle_variable_libre_refusee(self):
        with self.assertRaises(acl.ACLError):
            acl.parse_rule(acl.parse("(règle (si (est-un ?x a)) (alors (a ?y b)))"))

    def test_suites_et_recurrence(self):
        self.assertEqual(acl.next_in_sequence([2, 4, 8, 16])[0], 32)
        self.assertEqual(acl.next_in_sequence([1, 3, 7, 15, 31])[0], 63)

    def test_aller_retour(self):
        f = acl.parse('(fait est-un "pomme de terre" légume)')
        self.assertEqual(acl.parse(acl.dumps(f)), f)


class TestLanguage(unittest.TestCase):
    def test_francais_vers_acl(self):
        self.assertEqual(language.parse("Combien font 17 fois 23 ?")["acl"], ["calc", ["*", 17, 23]])
        self.assertEqual(language.parse("Les chats sont des mammifères")["acl"], ["fait", "est-un", "chat", "mammifère"])
        self.assertEqual(language.parse("Tous les mammifères ont des poils")["kind"], "règle")
        self.assertEqual(language.parse("Est-ce que le chat est un animal ?")["kind"], "question")
        self.assertEqual(language.parse("Bonjour, comment vas-tu ?")["kind"], "inconnu")


class TestPrivacy(unittest.TestCase):
    def test_masquage(self):
        t, n, skip = privacy.redact("mail a.b@exemple.fr et mot de passe: secret123 tel 06 12 34 56 78")
        self.assertNotIn("exemple.fr", t)
        self.assertNotIn("secret123", t)
        self.assertGreaterEqual(n, 3)
        self.assertTrue(privacy.redact("ceci est confidentiel")[2])


class TestExercises(unittest.TestCase):
    def test_jeu_scelle_disjoint(self):
        for d in exercises.DOMAINS:
            for lvl in range(1, exercises.max_level(d) + 1):
                _, hashes, seal = exercises.sealed(d, lvl)
                train = exercises.training(d, lvl, 30)
                self.assertTrue(train)
                self.assertFalse({exercises.digest(x["question"]) for x in train} & hashes)
                self.assertEqual(seal, exercises.sealed(d, lvl)[2])


class TestACEE(unittest.TestCase):
    def test_autonomie_progressive_sur_jeu_scelle(self):
        s, _ = tmpstore()
        a = ACEE(s)
        self.assertEqual(a.competence("arithmétique")["state"], "non acquis")
        a.study("arithmétique", n=20)
        self.assertEqual(a.competence("arithmétique")["state"], "en cours de validation")
        r = a.evaluate("arithmétique")
        self.assertEqual(r["total"], 50)
        self.assertEqual(a.competence("arithmétique")["level"], 2)   # programme évolutif
        self.assertIsNotNone(a.calibration("arithmétique"))

    def test_contradiction_et_oubli(self):
        s, _ = tmpstore()
        a = ACEE(s)
        a.memory.add_fact("est-un", "baleine", "poisson", 0.5, "test")
        r = a.memory.add_fact("non-est-un", "baleine", "poisson", 0.9, "test")
        self.assertEqual(r["contradictions"], 1)
        self.assertEqual(s.one("SELECT COUNT(*) n FROM facts WHERE status='contesté'")["n"], 2)
        a.memory.add_fact("est-un", "x", "y", 0.1, "test")
        s.execute("UPDATE facts SET updated=0 WHERE subject='x'")
        self.assertEqual(a.memory.forget(), 1)

    def test_observation_compare_avec_assistant(self):
        s, _ = tmpstore()
        a = ACEE(s)
        oid = s.execute("INSERT INTO observations(ts,chat,question,answer) VALUES(?,?,?,?)", (time.time(), 1, "Combien font 17 fois 23 ?", "C'est 392."))
        r = a.observe(oid)
        self.assertEqual(r["acee"]["value"], "391")
        self.assertEqual(r["comparaison"], "désaccord")
        self.assertEqual(s.queue_stats()["queued"], 1)   # exercices complémentaires générés

    def test_professeur_jamais_cru(self):
        s, _ = tmpstore()
        a = ACEE(s, teacher=lambda q: "42")
        a.solve = lambda text, context_only=False, open_world=False, use_memory_rules=True: {"value": None, "confidence": 0, "duration": 0, "kind": "calc"}
        r = a.study("arithmétique", n=5, teacher_allowed=True)
        self.assertEqual(r["teacher_asked"], 5)
        self.assertLess(r["teacher_correct"], 5)
        self.assertEqual(s.one("SELECT COUNT(*) n FROM facts")["n"], 0)


class TestQueue(unittest.TestCase):
    def test_file_persistante_apres_redemarrage(self):
        s, d = tmpstore()
        tid = s.enqueue("acee.study", {"domain": "suites"})
        t = s.lease(["acee.study"], seconds=0.01)
        self.assertEqual(t["id"], tid)
        del s
        s2 = Store(d / "e.sqlite3")      # « redémarrage »
        time.sleep(0.05)
        t2 = s2.lease(["acee.study"])
        self.assertEqual(t2["id"], tid)
        self.assertEqual(t2["attempts"], 2)
        s2.finish(tid, {"ok": 1})
        self.assertEqual(s2.queue_stats()["done"], 1)


class TestController(unittest.TestCase):
    def test_inactif_ne_change_rien(self):
        d = tempfile.mkdtemp()
        e = Evolutive(d, autostart=False)
        self.assertEqual(e.mode, "classique")
        self.assertIsNone(e.chat_answer("Combien font 2 plus 2 ?"))
        self.assertIsNone(e.observe(1, "question", "réponse"))
        self.assertIsNone(e.proc)

    def test_mode_strict_sans_llm_dans_le_chat(self):
        d = tempfile.mkdtemp()
        e = Evolutive(d, autostart=False)
        e.config.update(active=True, mode="strict")
        text, meta = e.chat_answer("Combien font 21 fois 3 ?")
        self.assertIn("63", text)
        self.assertFalse(meta["llm"])
        text, meta = e.chat_answer("Écris un poème")
        self.assertTrue(meta.get("unknown"))

    def test_observation_filtree_et_suppression(self):
        d = tempfile.mkdtemp()
        e = Evolutive(d, autostart=False)
        e.config.update(active=True, mode="observation", observe_chat=True)
        oid = e.observe(3, "mon courriel est a@b.fr, combien font 2 plus 2", "4")
        row = e.store.one("SELECT * FROM observations WHERE id=?", (oid,))
        self.assertNotIn("a@b.fr", row["question"])
        self.assertIsNone(e.observe(3, "c'est confidentiel", "ok"))
        e.config["excluded_chats"] = [4]
        self.assertIsNone(e.observe(4, "2 plus 2", "4"))
        self.assertEqual(e.delete_observations(chat=3)["deleted"], 1)

    def test_vues_interface(self):
        d = tempfile.mkdtemp()
        e = Evolutive(d, autostart=False)
        e.ensure_proposals()
        for v in (e.view_acee(), e.view_guardian(), e.view_report(), e.view_anre(), e.status()):
            json.dumps(v, ensure_ascii=False)
        html = (ROOT / "atlas" / "static" / "index.html").read_text(encoding="utf-8")
        for tab in ("ev8-tab-acee", "ev8-tab-dnge", "ev8-tab-anre", "ev8-tab-guardian", "ev8-toggle"):
            self.assertIn(tab, html)


class TestStrictGuard(unittest.TestCase):
    def test_garde_bloque_reseau_et_clients_llm(self):
        d = tempfile.mkdtemp()
        code = f"""
import sys, socket; sys.path.insert(0, {str(ROOT)!r})
from atlas.evolutive.store import Store
from atlas.evolutive import strict
s = Store({str(Path(d) / 'e.sqlite3')!r}); strict.install(s, True)
out = []
try:
    socket.create_connection(("127.0.0.1", 11435), timeout=1); out.append("connecté")
except PermissionError: out.append("bloqué")
except OSError: out.append("autre")
try:
    import atlas.ollama; out.append("importé")
except ImportError: out.append("import bloqué")
print(",".join(out))
"""
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.stdout.strip(), "bloqué,import bloqué", r.stderr)
        rows = Store(Path(d) / "e.sqlite3").rows("SELECT allowed FROM llm_calls")
        self.assertGreaterEqual(len(rows), 2)
        self.assertTrue(all(x["allowed"] == 0 for x in rows))


class TestADL(unittest.TestCase):
    def test_operation_interdite(self):
        with self.assertRaises(adl.ADLError):
            adl.validate({"adl": 1, "entrée": {"type": "octets", "longueur": 4}, "sortie": {"positions": 1, "classes": 2},
                          "couches": [{"op": "exec", "code": "import os"}]})
        with self.assertRaises(adl.ADLError):
            adl.check_formula(["__import__", "x"])


@unittest.skipUnless(HAS_TORCH, "PyTorch absent")
class TestNeural(unittest.TestCase):
    def setUp(self):
        from atlas.evolutive.dnge import DNGE
        self.s, d = tmpstore()
        self.dnge = DNGE(self.s, d)

    def test_usine_reseau_original_et_restauration(self):
        from atlas.evolutive.dnge import templates, exact_accuracy
        from atlas.evolutive import tasks_data
        task = tasks_data.get("addition")
        self.assertEqual(len({adl.digest(t) for t in templates(task)}), 4)   # configurations distinctes
        r = self.dnge.create_for("addition", steps=400)
        self.assertTrue(r["accepted"])
        self.assertGreater(r["sealed"], 0.2)    # hasard : 0,1 %
        model, spec, row = self.dnge.load(r["id"])
        self.assertAlmostEqual(exact_accuracy(model, task["sealed"]), r["sealed"], places=5)
        g = self.dnge.grow("addition", "approfondir", steps=50)
        self.assertEqual(g["drift"], 0.0)       # croissance qui conserve la fonction
        self.dnge.activate(r["id"], "test")
        self.assertEqual(self.dnge.active("addition")["id"], r["id"])

    def test_elargissement_conserve_la_fonction(self):
        from atlas.evolutive.dnge import templates
        from atlas.evolutive import tasks_data
        task = tasks_data.get("addition")
        model, spec, _ = self.dnge.train(templates(task)[0], task, steps=50)
        new, new_spec, detail = self.dnge.widen(model, spec)
        x = torch.randint(0, 256, (16, 8))
        model.eval(), new.eval()
        self.assertLess(float((model(x) - new(x)).abs().max()), 1e-2)
        self.assertEqual(detail["après"], detail["avant"] * 2)

    def test_anre_compare_des_architectures(self):
        from atlas.evolutive.anre import ANRE
        a = ANRE(self.s, self.dnge)
        g0 = a.generation("addition", steps=60, seed=1)
        self.assertEqual(len(g0["evaluated"]), 4)
        g1 = a.generation("addition", size=3, steps=60, seed=2)
        self.assertTrue(all(e.get("hash") for e in g1["evaluated"]))
        hashes = [r["hash"] for r in self.s.rows("SELECT hash FROM archs")]
        self.assertEqual(len(hashes), len(set(hashes)))      # jamais deux fois la même expérience
        self.assertTrue(self.s.rows("SELECT * FROM experiments WHERE engine='anre'"))
        self.assertTrue(a.summary()["familles"])
        self.s.set_meta("anre_familles", False)             # l'ancienne recherche reste disponible
        self.assertEqual(len(a.generation("addition", size=2, steps=20, seed=3)["evaluated"]), 2)

    def test_croisement_note_ses_deux_parents(self):
        from unittest.mock import patch
        from atlas.evolutive import familles
        from atlas.evolutive.anre import ANRE
        a = ANRE(self.s, self.dnge)
        self.s.set_meta("anre_familles", True)
        a.generation("addition", steps=10, seed=1)
        with patch.object(familles, "MIX", 1):
            a.generation("addition", size=3, steps=10, seed=2)
        rows = self.s.rows("SELECT parent, fitness FROM archs WHERE mutation='croisement'")
        self.assertTrue(rows)
        for r in rows:
            self.assertNotEqual(r["parent"], json.loads(r["fitness"])["parent2"])

    def test_un_agrandissement_est_confirme(self):
        from unittest.mock import patch
        from atlas.evolutive import dnge
        made = self.dnge.create_for("addition", candidates=dnge.templates(dnge.tasks_data.get("addition"))[:1], steps=5)
        real, marks = self.dnge.train, iter([.9, .0, .0])

        def train(spec, task, **kw):                       # le premier essai brille, les deux suivants non
            model, spec, m = real(spec, task, **{**kw, "steps": 1})
            m["validation"] = next(marks)
            return model, spec, m
        with patch.object(self.dnge, "train", train), patch.object(dnge, "exact_accuracy", return_value=1.0):
            r = self.dnge.grow("addition")
        self.assertFalse(r["accepted"])
        self.assertEqual(r["after"]["confirmation"], [1, 3])
        self.assertEqual(self.dnge.active("addition")["id"], made["id"])


@unittest.skipUnless(HAS_PSUTIL, "psutil absent")
class TestGuardian(unittest.TestCase):
    def run_guardian(self, limits, cmd, seconds):
        from atlas.evolutive.guardian import Guardian
        d = tempfile.mkdtemp()
        g = Guardian(d, limits, worker_cmd=cmd)
        th = threading.Thread(target=g.loop, daemon=True)
        th.start()
        g.command({"cmd": "start"})
        samples = []
        t0 = time.time()
        while time.time() - t0 < seconds:
            time.sleep(0.5)
            samples.append(dict(g.status()["measured"]))
        return g, th, samples

    def test_budget_cpu_applique(self):
        burn = [sys.executable, "-c", "import multiprocessing as m\ndef f():\n  while True: pass\nif __name__=='__main__':\n  [m.Process(target=f).start() for _ in range(4)]\n  f()"]
        g, th, samples = self.run_guardian({"cpu_percent_max": 20, "pause_when_user_active": False, "os_reserve_ram_gib": 0, "disk_reserve_gib": 0, "pause_on_battery": False}, burn, 8)
        late = [x["engines_cpu_percent"] for x in samples[6:]]
        g.command({"cmd": "emergency"})
        g.stop_event.set()
        th.join(10)
        self.assertTrue(late)
        self.assertLess(sum(late) / len(late), 35, late)
        self.assertEqual(g.state, "arrêt d'urgence")
        self.assertIsNone(g.proc)

    def test_budget_memoire_applique(self):
        hog = [sys.executable, "-c", "import time\nx=bytearray(400*1024*1024)\ntime.sleep(60)"]
        g, th, _ = self.run_guardian({"ram_gib_max": 0.1, "pause_when_user_active": False, "os_reserve_ram_gib": 0, "disk_reserve_gib": 0, "pause_on_battery": False}, hog, 5)
        g.stop_event.set()
        th.join(10)
        self.assertTrue(any("budget" in a["message"] for a in g.alerts), g.alerts)

    def test_pause_pendant_utilisation(self):
        sleeper = [sys.executable, "-c", "import time\nwhile True: time.sleep(1)"]
        g, th, _ = self.run_guardian({"pause_when_user_active": True, "os_reserve_ram_gib": 0, "disk_reserve_gib": 0, "pause_on_battery": False}, sleeper, 2)
        response = g.command({"cmd": "user_active", "seconds": 30})   # large : une machine lente ne doit pas dépasser le délai avant la vérification
        self.assertEqual(response["status"]["state"], "en pause")
        self.assertIn("tu utilises ATLAS : priorité à ta demande", response["status"]["pause_reasons"])
        time.sleep(1)
        state = g.state
        g.command({"cmd": "stop"})
        g.stop_event.set()
        th.join(10)
        self.assertEqual(state, "en pause")

    def test_pause_ne_verrouille_pas_la_base(self):
        """v0.80.2 : figé pendant qu'il écrivait ou fermait la base, le moteur la bloquait pour tout Atlas, des heures durant."""
        import sqlite3
        writer = [sys.executable, "-c", "import sys,sqlite3,time\nwhile True:\n  c=sqlite3.connect(sys.argv[1],timeout=30,isolation_level=None);c.execute('BEGIN EXCLUSIVE');time.sleep(.15);c.execute('COMMIT');c.close();time.sleep(.03)"]
        from atlas.evolutive.guardian import Guardian
        d = tempfile.mkdtemp()
        g = Guardian(d, {"os_reserve_ram_gib": 0, "disk_reserve_gib": 0, "pause_on_battery": False}, worker_cmd=[*writer, os.path.join(d, "evolutive.sqlite3")])
        th = threading.Thread(target=g.loop, daemon=True)
        th.start()
        try:
            g.command({"cmd": "start"})
            for _ in range(6):
                for _ in range(100):
                    if g.state == "actif" and not g.frozen:
                        break
                    time.sleep(.1)
                time.sleep(.3)
                g.command({"cmd": "pause"})
                for _ in range(100):
                    if g.frozen:
                        break
                    time.sleep(.1)
                self.assertTrue(g.frozen, "le moteur doit finir par être figé")
                with closing(sqlite3.connect(g.store.path, timeout=1, isolation_level=None)) as c:
                    c.execute("BEGIN IMMEDIATE")
                    c.execute("ROLLBACK")
                g.command({"cmd": "resume"})
        finally:
            g.stop_event.set()
            th.join(10)

    def test_chaque_moteur_fige_une_seule_fois(self):
        """Windows compte les demandes de pause : cinq par seconde demandaient autant de reprises."""
        from atlas.evolutive.guardian import Guardian
        g, calls = Guardian(tempfile.mkdtemp()), []
        p = type("P", (), {"pid": 7, "suspend": lambda s: calls.append("pause"), "resume": lambda s: calls.append("reprise")})()
        g._tree = lambda: [p]
        for flag in (True, True, True, False, False, True):
            g._suspend(flag)
        self.assertEqual(calls, ["pause", "reprise", "pause"])


if __name__ == "__main__":
    unittest.main()
