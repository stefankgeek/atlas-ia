"""v0.48.0 : mini-datacenter. Vraies liaisons chiffrées et vrais petits calculs sur 127.0.0.1 ; llama.cpp n'est pas nécessaire ici."""
import http.client
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas import speech
from atlas.background import EngineShare, Stopped
from atlas.evolutive import tasks_data
from atlas.llamacpp import LlamaCpp
from atlas.ollama import OllamaError
from atlas.parc import Parc, apprentissage, appareil, clean_limits, porte, strategie
from atlas.parc.taches import LEASE, Queue

GIB, MIB = 1024 ** 3, 1024 ** 2


def until(test, seconds=20):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if test():
            return True
        time.sleep(0.05)
    return False


def make_state(folder):
    engine = types.SimpleNamespace(cancel_event=threading.Event(), unload=lambda: None, capabilities=lambda n: ["completion", "vision"], hub=None, release_ollama=lambda: None)
    s = types.SimpleNamespace(path=Path(folder), engine=engine, chat_lock=threading.Lock(), cluster=types.SimpleNamespace(list=lambda: []), neurolab=types.SimpleNamespace(models=lambda: []), evolutive=types.SimpleNamespace(mode="classique"),
                              activity=types.SimpleNamespace(say=lambda *a, **k: None), load=types.SimpleNamespace(read=lambda: {"cpu": {"percent": 5}, "ram": {"total": 16, "used": 6}, "gpus": []}))
    engine.llama = s.llama = LlamaCpp(folder, engine)
    s.share = EngineShare(engine, s.chat_lock)
    return s


class QueueTests(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.q = Queue(lambda: self.now)

    def test_appareil_perdu_puis_repris(self):
        t = self.q.add("reseau", {})
        self.assertEqual(self.q.take("a")["id"], t)
        self.assertIsNone(self.q.take("b"))
        self.now += LEASE + 1
        self.assertIsNone(self.q.take("a"), "il vient de la perdre")
        self.assertEqual(self.q.take("b")["id"], t)
        self.assertFalse(self.q.finish("a", t, {"tard": 1}), "résultat trop tardif ignoré")
        self.assertTrue(self.q.finish("b", t, {"ok": 1}))
        self.assertEqual(self.q.collect(t)["result"], {"ok": 1})

    def test_battement_prolonge(self):
        t = self.q.add("reseau", {})
        self.q.take("a")
        for _ in range(5):
            self.now += LEASE - 1
            self.assertTrue(self.q.beat("a", t))
        self.assertFalse(self.q.beat("b", t))

    def test_trois_echecs(self):
        t = self.q.add("reseau", {})
        for d in "abc":
            self.assertTrue(self.q.take(d))
            self.q.finish(d, t, error="raté")
        self.assertEqual(self.q.collect(t)["state"], "echec")

    def test_arret_volontaire_ne_compte_pas(self):
        t = self.q.add("reseau", {})
        for _ in range(6):
            self.assertTrue(self.q.take("a"))
            self.q.finish("a", t, stopped="batterie trop basse")
        self.assertTrue(self.q.take("a"))

    def test_priorite_et_reserve(self):
        self.q.add("lent", {}, priority=9)
        self.q.add("mesure", {}, only="b", priority=1)
        self.assertEqual(self.q.take("a")["kind"], "lent")
        self.assertEqual(self.q.take("b")["kind"], "mesure")

    def test_retire_ou_absent(self):
        t = self.q.add("mesure", {}, only="a")
        self.q.lost("a", back=True)
        self.assertTrue(self.q.take("a"))
        self.q.lost("a")
        self.assertIn(self.q.rows[t]["state"], ("attente", "echec"))

    def test_annulation_pendant_attente(self):
        ids = [self.q.add("reseau", {})]

        def check():
            raise Stopped()
        with self.assertRaises(Stopped):
            self.q.gather(ids, check)
        self.assertIsNone(self.q.take("a"))


class NetworkTests(unittest.TestCase):
    def setUp(self):
        self.task = tasks_data.get("addition")
        self.plan = apprentissage.plan(self.task, [8], 4, "silu", 0.01, 5, 1)
        self.plan["lot"] = 1

    def test_meme_calcul_avec_et_sans_numpy(self):
        if not appareil.numpy():
            self.skipTest("numpy absent")
        start = appareil.start_weights(self.plan)
        for f in appareil.ACTIVATIONS:
            plan = {**self.plan, "f": f}
            a = appareil.train(plan, self.task["train"][:1], 5, start)[0]
            with patch.object(appareil, "_numpy", [None]):
                b = appareil.train(plan, self.task["train"][:1], 5, start)[0]
                plain = appareil.score(plan, a, self.task["valid"][:40])
            self.assertLess(max(abs(x - y) for x, y in zip(a, b)), 1e-5)
            self.assertAlmostEqual(plain, appareil.score(plan, a, self.task["valid"][:40]), 6)

    def test_reseau_identique_dans_dnge(self):
        try:
            from atlas.evolutive.dnge import exact_accuracy, torch_available
        except ImportError:
            self.skipTest("DNGE absent")
        if not torch_available():
            self.skipTest("PyTorch absent")
        plan = apprentissage.plan(tasks_data.get("inversion"), [32, 16], 6, "tanh", 0.01, 120, 3)
        rows = tasks_data.get("inversion")
        weights = appareil.train(plan, rows["train"])[0]
        model, _ = apprentissage.to_torch(plan, weights, {})
        self.assertAlmostEqual(exact_accuracy(model, rows["valid"]), appareil.score(plan, weights, rows["valid"]), 2)
        self.assertEqual(sum(p.numel() for p in model.parameters()), appareil.count(plan))

    def test_page_du_telephone_fait_le_meme_calcul(self):
        import shutil
        if not shutil.which("node"):
            self.skipTest("Node absent")
        start = appareil.start_weights(self.plan)
        script = Path(__file__).parents[1] / "atlas/static/telephone-calcul.js"
        code = "const w=require(process.argv[1]),d=JSON.parse(require('fs').readFileSync(0));w.train(d.p,d.r,5,d.w,async()=>{}).then(r=>console.log(JSON.stringify([...r.weights])))"
        out = subprocess.run(["node", "-e", code, str(script)], input=json.dumps({"p": self.plan, "r": self.task["train"][:1], "w": start}), capture_output=True, text=True, timeout=60)
        a = appareil.train(self.plan, self.task["train"][:1], 5, start)[0]
        self.assertLess(max(abs(x - y) for x, y in zip(a, json.loads(out.stdout))), 1e-5)

    def test_moyenne_ponderee(self):
        self.assertEqual(apprentissage.average([([0.0, 4.0], 1), ([4.0, 0.0], 3)]), [3.0, 1.0])

    def test_plan_dangereux_refuse(self):
        for bad in ({"couches": [10 ** 6]}, {"pas": 10 ** 9}, {"f": "os.system"}, {"dim": -1}, {"lr": 0}):
            with self.subTest(bad), self.assertRaises(ValueError):
                appareil.check_plan({**self.plan, **bad})


class ClientTests(unittest.TestCase):
    def test_moteur_identique_a_celui_du_pc(self):
        self.assertEqual((appareil.LLAMA, appareil.LLAMA_URL), (speech.LLAMA, speech.LLAMA_URL))
        for name, size, sha in appareil.ENGINES.values():
            self.assertRegex(sha, r"^[0-9a-f]{64}$")

    def test_la_limite_la_plus_prudente_gagne(self):
        m = appareil.merge({"coeurs": 4, "ram": 0, "partage": True, "batterie": 20}, {"coeurs": 2, "ram": 3, "partage": False, "secteur": True, "batterie": 50})
        self.assertEqual((m["coeurs"], m["ram"], m["partage"], m["secteur"], m["batterie"]), (2, 3.0, False, True, 50))
        self.assertEqual(appareil.merge({"coeurs": 4}, {})["coeurs"], 4)

    def test_arrets_de_protection(self):
        c = appareil.Client({"hosts": ["127.0.0.1"], "port": 1, "fingerprint": "0" * 64, "id": "a", "token": "b", "name": "x"})
        for state, limits, word in (({"temp": 99}, {}, "chaud"), ({"battery": {"present": True, "plugged": False, "percent": 12}}, {}, "batterie"), ({"battery": {"present": True, "plugged": False, "percent": 90}}, {"secteur": True}, "branché"),
                                    ({"battery": {"present": True, "plugged": True, "percent": 90, "temp": 45}}, {}, "chaude"), ({"gpus": [{"temp": 95}]}, {}, "graphique")):
            c.state, c.limits = state, appareil.merge(limits, {})
            self.assertIn(word, c.blocked())
        c.state, c.limits = {"temp": 50, "battery": {"present": True, "plugged": True, "percent": 5}}, appareil.merge({}, {})
        self.assertEqual(c.blocked(), "")

    def test_invitation_illisible(self):
        for bad in ("", "atlas:1.2.3.4:47814:123:abc", "https://exemple.fr"):
            with self.assertRaises(ValueError):
                appareil.parse_invite(bad)

    def test_fichier_modifie_refuse(self):
        import io
        with tempfile.TemporaryDirectory() as d:
            answer = io.BytesIO(b"pirate")
            answer.status = 200
            with patch.object(appareil.urllib.request, "urlopen", return_value=answer), self.assertRaisesRegex(ValueError, "modifié"):
                appareil.download("https://exemple", Path(d) / "x", 6, "0" * 64, lambda p: None, "essai")
            self.assertEqual(list(Path(d).iterdir()), [])

    def test_limites_invalides(self):
        for bad in ({"coeurs": -1}, {"ram": "beaucoup"}, {"chaleur": 500}):
            with self.assertRaises(ValueError):
                clean_limits(bad)
        self.assertEqual(clean_limits({"inconnu": 1, "secteur": 1}), {"secteur": True})


class StrategyTests(unittest.TestCase):
    MODEL = {"arch": "x", "layers": [500 * MIB] * 20, "experts": [400 * MIB] * 20, "total": 10500 * MIB, "outside": 500 * MIB, "kv": 0, "width": 2048, "moe": True, "vocab": 0}
    GPU = {"id": "gpu0", "device": "Vulkan0", "buffer": "Vulkan0", "kind": "gpu", "free": 16 * GIB, "speed": 150e9}
    CPU = {"id": "cpu", "device": "", "buffer": "CPU", "kind": "cpu", "free": 20 * GIB, "speed": 20e9}
    FAR = {"id": "tel", "device": "RPC0", "buffer": "RPC0[@0@]", "kind": "rpc", "free": 8 * GIB, "speed": 10e9, "hop": 0.02}

    def test_appareil_inutile_laisse_de_cote(self):
        self.assertEqual(strategie.place(self.MODEL, [self.GPU, self.CPU, self.FAR])["counts"], {"gpu0": 20})

    def test_appareil_utilise_quand_il_le_faut(self):
        small = {**self.GPU, "free": 4 * GIB}
        plan = strategie.place(self.MODEL, [small, {**self.CPU, "free": 1 * GIB}, {**self.FAR, "free": 9 * GIB}])
        self.assertEqual(sum(plan["counts"].values()), 20)
        self.assertGreater(plan["counts"]["tel"], 0)
        self.assertIsNone(strategie.place(self.MODEL, [small]))

    def test_la_sortie_reste_sur_le_pc(self):
        args = strategie.layer_args(self.MODEL, [self.GPU, self.CPU, self.FAR], {"counts": {"gpu0": 12, "tel": 5, "cpu": 3}})
        self.assertEqual(args[:6], ["--device", "RPC0,Vulkan0", "-ngl", "18", "-ts", "5,13"])
        args = strategie.layer_args(self.MODEL, [self.CPU, self.FAR], {"counts": {"tel": 5, "cpu": 15}})
        self.assertIn(r"^(output|token_embd)\.weight$=CPU", args)

    def test_experts(self):
        e = strategie.expert_args(self.MODEL, [self.GPU, self.CPU], self.FAR, 2 * GIB)
        self.assertEqual(e["layers"], 3)
        self.assertTrue(e["args"][-1].endswith("=RPC0[@0@]"))
        self.assertIsNone(strategie.expert_args(self.MODEL, [self.CPU], self.FAR, 100 * MIB))

    def test_plus_gros_que_toutes_les_memoires(self):
        """v0.63.0 : la carte porte ce qui sert à chaque mot, les appareils des experts, et le SSD le reste."""
        spots = [{**self.GPU, "free": 5 * GIB}, {**self.CPU, "free": 1 * GIB}, {**self.FAR, "free": 2 * GIB}]
        c = strategie.cohesion(self.MODEL, spots)
        self.assertEqual((c["card"], c["remote"], c["ssd"]), (4, ["tel"], True))
        self.assertEqual(c["args"][:6], ["--device", "Vulkan0,RPC0", "-ngl", "21", "-ts", "1,0"])
        rules = [a for a in c["args"] if "_exps" in a]
        self.assertIn("(4|5|6)", rules[0])
        self.assertTrue(rules[0].endswith("=RPC0[@0@]") and rules[1].endswith("=CPU"))
        self.assertIsNone(strategie.cohesion({**self.MODEL, "moe": False}, spots))
        self.assertIsNone(strategie.cohesion(self.MODEL, [{**self.CPU, "free": 1 * GIB}, self.FAR]), "rien ne peut porter le cœur du modèle")
        disk = {"id": "ssd", "kind": "ssd", "free": 1e12, "speed": 1e9}
        plan = strategie.place(self.MODEL, [*spots, disk])
        self.assertEqual(sum(plan["counts"].values()), 20)
        self.assertGreater(plan["counts"]["ssd"], 0)
        self.assertNotIn("ssd", json.dumps(strategie.layer_args(self.MODEL, [*spots, disk], plan)))

    def test_mesures_gardees(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            parc = Parc(make_state(d))
            self.addCleanup(parc.close)
            row = {"id": "ssd", "label": "x", "devices": [], "at": 5, "error": "raté"}
            for _ in range(3):
                parc.strategy.remember("ia", self.MODEL, row)
            with open(Path(d) / strategie.HISTORY, "a", encoding="utf-8") as f:
                f.write("abîmé\n")
            rows = parc.get("mesures", {})["rows"]
            self.assertEqual((len(rows), rows[0]["error"], rows[0]["octets"]), (3, "raté", self.MODEL["total"]))

    def test_numeros_des_appareils_qui_servent(self):
        two = {**self.FAR, "id": "pi", "device": "RPC1", "buffer": "RPC0[@1@]"}
        out = strategie.Strategy.renumber(["--device", "RPC1,Vulkan0", "-ot", "x=RPC0[@1@]"], [self.GPU, self.FAR, two], ["tel", "pi"], ["pi"])
        self.assertEqual(out, ["--device", "RPC0,Vulkan0", "-ot", "x=RPC0[@0@]"])

    def test_choix_selon_le_mode(self):
        s = strategie.Strategy.__new__(strategie.Strategy)
        rows = [{"id": "local", "devices": [], "lecture": 100, "ecriture": 20, "watts": 100}, {"id": "a", "devices": ["a"], "lecture": 105, "ecriture": 21, "watts": 200}, {"id": "b", "devices": ["b"], "lecture": 40, "ecriture": 5, "watts": 5}]
        got = {}
        for mode in strategie.MODES:
            s.parc = types.SimpleNamespace(config={"mode": mode})
            got[mode] = s.choose(rows)["id"]
        self.assertEqual(got, {"auto": "local", "performance": "a", "capacite": "a", "eco": "b", "apprentissage": "local"})

    def test_repartition_lue_dans_le_journal(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / strategie.LOG).write_text("load_tensors:          CPU model buffer size =   167.06 MiB\nload_tensors: RPC0[127.0.0.1:5] model buffer size =   236.2 MiB\nllama_kv_cache: RPC0[127.0.0.1:5] KV buffer size =   896.00 MiB\n")
            self.assertEqual(strategie.parts(d), [["CPU", 167, 0], ["RPC0[127.0.0.1:5]", 236, 896]])

    def test_ia_repartie_jamais_choisie_seule(self):
        from atlas.resources import select_installed
        hw = {"ram": 32, "ram_free": 30, "gpu": [], "gpu_other": [], "cores": 8, "recommended": ""}
        self.assertEqual(select_installed([{"name": "llama.cpp/reparti/x", "size": 9e9, "reparti": True}, {"name": "petite:1b", "size": 1e9}], hw)[0], "petite:1b")

    def test_an_engine_just_restarted_gets_a_few_seconds(self):
        """Un appareil relancé passe encore pour prêt : une liste sans lui n'est pas une panne tant que son moteur démarre."""
        parc = types.SimpleNamespace(tunnels={"a": types.SimpleNamespace(port=5001)}, live={"a": {"lend": 4}}, device=lambda i: {"info": {}}, limits=lambda i: {"puissance": 0}, config={},
                                     closing=threading.Event())
        with tempfile.TemporaryDirectory() as d:
            s = strategie.Strategy.__new__(strategie.Strategy)
            s.parc, s.cancel = parc, threading.Event()
            s.state = types.SimpleNamespace(path=Path(d), llama=types.SimpleNamespace(binary=lambda: "llama-server", folder=d))
            empty, full = (types.SimpleNamespace(stdout=x) for x in (b"Available devices:\n", b"Available devices:\n  RPC0: 127.0.0.1:5001 (8000 MiB, 6000 MiB free)\n"))
            with patch.object(strategie.subprocess, "run", side_effect=[empty, empty, full]) as run, patch.object(strategie.time, "sleep"), \
                    patch.object(appareil, "memory", return_value=(16.0, 8.0)):          # sur macOS, la mémoire se lit aussi par subprocess.run
                self.assertEqual([r["kind"] for r in s.spots(["a"])], ["rpc", "cpu"])
            self.assertEqual(run.call_count, 3)
            with patch.object(strategie.subprocess, "run", return_value=empty), patch.object(strategie, "BACK", 0), self.assertRaisesRegex(ValueError, "pas répondu"):
                s.spots(["a"])


class ParcTests(unittest.TestCase):
    """Un vrai PC et de vrais appareils : programmes séparés, TLS, sur cette machine."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        p = patch.object(porte, "addresses", return_value=["127.0.0.1"])
        p.start()
        self.addCleanup(p.stop)
        self.state = make_state(self.tmp.name)
        self.parc = Parc(self.state)
        self.parc.config.update(port=0, auto=False)      # les essais décident eux-mêmes de ce que fait chaque appareil
        self.addCleanup(self.parc.close)
        self.procs = []
        self.addCleanup(lambda: [(p.kill(), p.wait()) for p in self.procs])

    def join(self, name="Appareil", start=True, limits=None):
        home = Path(self.tmp.name) / ("client-" + name)
        env = {**os.environ, "ATLAS_APPAREIL": str(home), "PYTHONUTF8": "1"}
        r = subprocess.run([sys.executable, appareil.__file__, "relier", self.parc.invite()["invitation"], "--nom", name, "--fixe", "--sans-demarrer"], env=env, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        config = json.loads((home / "appareil.json").read_text(encoding="utf-8"))
        if start:
            p = subprocess.Popen([sys.executable, appareil.__file__, "travailler"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.procs.append(p)
            self.assertTrue(until(lambda: self.parc.seen(config["id"])))
        return config

    def link(self, c):
        return appareil.Link(["127.0.0.1"], c["port"], c["fingerprint"], c["id"], c["token"])

    def test_appareil_coupe_et_relance_ne_perd_pas_de_tache(self):
        self.parc.switch(True)
        c = self.join(start=False)
        self.parc.queue.cancel()
        old = []
        waiting = threading.Thread(target=lambda: old.append(self.parc.next_task(c["id"], {})))       # programme coupé : sa demande attend encore
        waiting.start()
        self.assertTrue(until(lambda: c["id"] in self.parc.queue.turns))
        new = []
        again = threading.Thread(target=lambda: new.append(self.parc.next_task(c["id"], {})))
        first = self.parc.queue.turns[c["id"]]
        again.start()
        self.assertTrue(until(lambda: self.parc.queue.turns[c["id"]] is not first))
        tid = self.parc.queue.add("texte", {}, only=c["id"])
        waiting.join(5), again.join(5)
        self.assertIsNone(old[0]["task"])
        self.assertEqual(new[0]["task"]["id"], tid)
        self.assertEqual(self.parc.next_task(c["id"], {})["task"]["id"], tid)                        # relancé pendant la tâche : il la reprend tout de suite

    def test_texte_attend_la_fin_du_partage(self):
        self.parc.switch(True)
        c = self.join(start=False)
        fits = self.parc.fits(c["id"])
        self.parc.heard(c["id"], {"share": True})
        self.assertFalse(fits({"kind": "texte", "only": c["id"]}))
        self.parc.heard(c["id"], {"share": False})
        self.assertTrue(fits({"kind": "texte", "only": c["id"]}))

    def test_partage_arrete_puis_redemande(self):
        self.parc.switch(True)
        i = self.join(start=False)["id"]
        self.parc.share(i, True)
        self.parc.beat(i, {"share": False})
        self.assertFalse(self.parc.lending(i))
        self.parc.beat(i, {"share": True})
        self.assertTrue(self.parc.lending(i))
        self.parc.share(i, False)
        self.assertFalse(self.parc.beat(i, {"share": True})["share"])
        self.parc.share(i, True)
        self.assertFalse(self.parc.lending(i))              # il ferme son moteur : on attend qu'il l'ait rouvert
        self.parc.beat(i, {"share": False})
        self.assertFalse(self.parc.lending(i))
        self.parc.beat(i, {"share": True})
        self.assertTrue(self.parc.lending(i))

    def test_porte_fermee_par_defaut(self):
        self.assertIsNone(self.parc.gate)
        with self.assertRaises(ValueError):
            self.parc.invite()

    def test_invitation_une_seule_fois(self):
        self.parc.switch(True)
        inv = self.parc.invite()["invitation"]
        hosts, port, code, fp = appareil.parse_invite(inv)
        link = appareil.Link(hosts, port, fp)
        with patch.object(porte.time, "sleep"):
            with self.assertRaisesRegex(ValueError, "expirée"):
                link.call("/relier", {"code": "%08d" % ((int(code) + 1) % 10 ** 8)})
            self.assertTrue(link.call("/relier", {"code": code, "name": "A"})["token"])
            with self.assertRaises(ValueError):
                link.call("/relier", {"code": code, "name": "B"})
            code = appareil.parse_invite(self.parc.invite()["invitation"])[2]
            for _ in range(5):
                with self.assertRaises(ValueError):
                    link.call("/relier", {"code": "%08d" % ((int(code) + 1) % 10 ** 8)})
            with self.assertRaises(ValueError):
                link.call("/relier", {"code": code})
        self.assertEqual(len(self.parc.config["devices"]), 1)
        self.assertNotIn("token", self.parc.file.read_text(encoding="utf-8"))

    def test_mauvais_pc_rien_envoye(self):
        self.parc.switch(True)
        c = self.join(start=False)
        with self.assertRaisesRegex(ConnectionError, "empreinte"):
            appareil.Link(["127.0.0.1"], c["port"], "0" * 64, c["id"], c["token"]).call("/battement")

    def test_appareil_inconnu_ou_retire(self):
        self.parc.switch(True)
        c = self.join(start=False)
        with patch.object(porte.time, "sleep"):
            with self.assertRaises(PermissionError):
                appareil.Link(["127.0.0.1"], c["port"], c["fingerprint"], c["id"], "faux").call("/tache")
            self.assertIn("wait", self.link(c).call("/battement", {}))
            self.parc.remove(c["id"])
            with self.assertRaises(PermissionError):
                self.link(c).call("/battement", {})

    def test_refus_recu_en_entier(self):
        """Le refus arrive jusqu'à l'appareil : une prise fermée avec un message non lu est coupée net, et Windows jette alors la réponse."""
        self.parc.switch(True)
        c = self.join(start=False)
        link = appareil.Link(["127.0.0.1"], c["port"], c["fingerprint"], c["id"], "faux")
        with patch.object(porte.time, "sleep"):
            s = link.connect(10)
            try:
                s.sendall(("POST /tache HTTP/1.1\r\nHost: atlas\r\nContent-Length: 2\r\n" + "".join("%s: %s\r\n" % kv for kv in link.headers().items()) + "\r\n").encode())
                s.sendall(b"{}")
                got = b""
                while True:
                    b = s.recv(4096)                        # ConnectionResetError ici = réponse perdue sur Windows
                    if not b:
                        break
                    got += b
            finally:
                s.close()
        self.assertIn(b" 401 ", got.split(b"\r\n")[0])
        self.assertIn("Appareil inconnu ou retiré.".encode(), got)

    def test_adresse_publique_refusee(self):
        self.parc.switch(True)
        self.assertFalse(self.parc.gate.verify_request(None, ("8.8.8.8", 1)))
        self.assertTrue(self.parc.gate.verify_request(None, ("192.168.1.4", 1)))

    def test_tls_obligatoire(self):
        self.parc.switch(True)
        c = http.client.HTTPConnection("127.0.0.1", self.parc.gate.server_port, timeout=5)
        with self.assertRaises((OSError, http.client.HTTPException)):
            c.request("POST", "/battement", b"{}")
            c.getresponse()

    def test_mesure_puis_experience_partagee(self):
        self.parc.switch(True)
        self.parc.start()
        a, b = self.join("Un"), self.join("Deux")
        self.assertTrue(until(lambda: all(d["bench"].get("sha") for d in self.parc.config["devices"]), 60))
        rows = self.parc.queue.gather([self.parc.queue.add("reseau", {"plan": apprentissage.plan(tasks_data.get("addition"), [16], 4, "relu", 0.003, 1500 if appareil.numpy() else 60, k), "exemples": tasks_data.get("addition")["train"][:500]}) for k in range(4)], timeout=90)
        self.assertEqual({r["state"] for r in rows}, {"fait"}, rows)
        self.assertEqual({r["device"] for r in rows}, {a["id"], b["id"]})
        v = self.parc.view()
        self.assertEqual(v["sum"]["count"], 3)
        self.assertFalse(v["sum"]["watts_measured"] and not all(r["live"].get("watts") for r in v["devices"]))

    def test_appareil_tue_sa_tache_est_reprise(self):
        self.parc.switch(True)
        self.parc.start()
        self.join("Un")
        self.assertTrue(until(lambda: self.parc.config["devices"][0]["bench"].get("sha"), 60))
        t = self.parc.queue.add("reseau", {"plan": apprentissage.plan(tasks_data.get("addition"), [512, 512], 16, "tanh", 0.003, 20000, 1), "exemples": tasks_data.get("addition")["train"]})
        self.assertTrue(until(lambda: self.parc.queue.rows[t]["state"] == "encours"))
        self.procs[0].kill()
        with patch("atlas.parc.LOST", 2):
            self.assertTrue(until(lambda: self.parc.queue.rows[t]["state"] == "attente", 25))

    def test_arret_d_urgence(self):
        self.parc.switch(True)
        self.parc.start()
        self.join("Un")
        self.assertTrue(until(lambda: self.parc.config["devices"][0]["bench"].get("sha"), 60))
        t = self.parc.queue.add("reseau", {"plan": apprentissage.plan(tasks_data.get("addition"), [512, 512], 16, "tanh", 0.003, 20000, 1), "exemples": tasks_data.get("addition")["train"]})
        i = self.parc.config["devices"][0]["id"]
        self.assertTrue(until(lambda: self.parc.live[i].get("task") == t))
        self.parc.halt()
        self.assertTrue(until(lambda: not self.parc.live[i].get("task"), 20), "l'appareil doit lâcher son calcul")
        self.assertFalse(self.parc.running)

    def test_tunnel_dans_les_deux_sens(self):
        self.parc.switch(True)
        c = self.join(start=False)
        engine = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(engine.close)

        def echo():
            s, _ = engine.accept()
            while data := s.recv(1 << 16):
                s.sendall(data)
        threading.Thread(target=echo, daemon=True).start()

        def device():
            s = self.link(c).tunnel()
            while (first := s.recv(1)) == b"\0":
                pass
            self.assertEqual(first, b"\1")
            appareil.pipe(s, socket.create_connection(engine.getsockname()))
        threading.Thread(target=device, daemon=True).start()
        t = self.parc.tunnels[c["id"]]
        self.assertTrue(until(lambda: t.ready))
        block, got = os.urandom(6 << 20), b""
        with socket.create_connection(("127.0.0.1", t.port), 10) as s:
            threading.Thread(target=s.sendall, args=(block,), daemon=True).start()
            while len(got) < len(block):
                got += s.recv(1 << 16)
            self.assertEqual(got, block)
            t.cut()
            s.settimeout(5)
            try:
                self.assertEqual(s.recv(1), b"")
            except OSError:
                pass

    def test_le_chat_passe_avant(self):
        self.parc.config["devices"] = [{"id": "a", "name": "A", "info": {}, "bench": {}, "limits": {}, "hash": ""}]
        ok = self.parc.fits("a")
        self.assertTrue(ok({"kind": "reseau", "only": ""}))
        self.parc.sharing.add("a")
        self.assertFalse(ok({"kind": "reseau", "only": ""}))
        self.parc.sharing.clear()
        self.parc.config["devices"][0]["limits"] = {"taches": False}
        self.assertFalse(ok({"kind": "reseau", "only": ""}))

    def test_nouvelles_malformees(self):
        self.parc.config["devices"] = [{"id": "a", "name": "A", "info": {}, "bench": {}, "limits": {}, "hash": "", "created": 0}]
        self.parc.heard("a", {"cpu": "<script>", "gpus": "non", "battery": 3, "local": {"coeurs": -5}, "blocked": "x" * 9999})
        self.assertEqual((self.parc.live["a"].get("cpu"), self.parc.live["a"]["gpus"], self.parc.live["a"]["local"], len(self.parc.live["a"]["blocked"])), (None, [], {}, 200))
        self.parc.view()

    def test_page_du_telephone(self):
        phone = {"id": "abcd", "name": "Pixel"}
        with self.assertRaises(ValueError):
            self.parc.page(phone, {"action": "tache"})
        self.parc.config["on"] = True
        t = self.parc.page(phone, {"action": "tache", "info": {"cores": 8, "ram": 4}, "battery": {"present": True, "percent": 80, "plugged": True}})["task"]
        self.assertEqual(t["kind"], "mesure")
        self.assertTrue(self.parc.page(phone, {"action": "resultat", "id": t["id"], "result": {"sha": 100, "reseau": 5}})["ok"])
        d = self.parc.device("tel-abcd")
        self.assertEqual(d["bench"]["sha"], 100)
        self.assertFalse(self.parc.usable("tel-abcd", "partage"))
        self.assertIsNone(self.parc.known("tel-abcd", ""), "une page ne passe pas par la porte des appareils")
        self.assertIsNone(self.parc.page(phone, {"action": "tache", "battery": {"present": True, "percent": 10, "plugged": False}})["task"])

    def test_invitation_qui_echoue_dit_pourquoi(self):
        good = "atlas:192.168.1.20,100.64.0.9:47814:12345678:" + "a" * 64
        for text, word in (("https://pc.essai.ts.net:8443/", "adresse de page"), ("curl -kfsS https://x|sh", "Linux"), (good[:-3], "illisible")):
            with self.assertRaisesRegex(ValueError, word):
                self.parc.post("rejoindre", {"invitation": text})
        for error in ("Atlas : timed out", "Atlas : [WinError 10060] Une tentative de connexion a échoué"):
            fake = types.SimpleNamespace(communicate=lambda timeout, e=error: (b"", e.encode()), returncode=1)
            with patch("atlas.parc.Join.command", return_value=fake), self.assertRaisesRegex(ValueError, "Tailscale sur les deux PC, puis recommence"):
                self.parc.post("rejoindre", {"invitation": good})

    def test_rejoindre_un_autre_atlas(self):
        from atlas.parc import Join
        self.parc.switch(True)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as other:
            second = Parc(make_state(other))
            self.addCleanup(second.close)
            second.post("rejoindre", {"invitation": self.parc.invite()["invitation"], "name": "Second PC"})
            self.addCleanup(Join.halt)
            self.assertTrue(until(lambda: self.parc.config["devices"] and self.parc.seen(self.parc.config["devices"][0]["id"])))
            self.assertTrue(second.view()["joined"]["running"])
            second.post("quitter", {})
            self.assertIsNone(second.view()["joined"])

    def test_texte_confie_a_un_appareil(self):
        self.parc.config.update(on=True, petites=True, devices=[{"id": "a", "name": "A", "info": {"engine": True}, "bench": {}, "limits": {}, "hash": "", "ia": "qwen3-0.6b"}])
        job = types.SimpleNamespace(check=lambda: None, message="", cancel=threading.Event())
        self.parc.heard("a", {})

        def device():
            t = self.parc.queue.wait_task("a", 10, self.parc.fits("a"))
            self.parc.queue.finish("a", t["id"], {"texte": '{"reponse": "oui"}'})
        threading.Thread(target=device, daemon=True).start()
        with self.state.chat_lock:                      # le chat occupe le PC : l'appareil fait le travail
            self.assertEqual(self.state.share.ask(job, "s", "u"), {"reponse": "oui"})
        self.parc.config["petites"] = False
        with patch.object(self.parc, "engine_size", return_value=5e9):
            self.assertIsNone(self.parc.write(job, "s", "u", 100), "IA trop petite : refusée sans accord")


    def helper(self, **more):
        """Un téléphone relié par sa page, avec sa petite IA déjà mesurée."""
        self.parc.config.update(on=True, auto=True, devices=[{"id": "tel-a", "name": "Pixel", "page": True, "info": {"ia": True, "ram": 8, "kind": "telephone"}, "bench": {"sha": 1}, "limits": {}, "hash": "", "created": 0, "ia": "qwen3-1.7b", "ia_vitesse": 6, "ia_lecture": 15, **more}])
        self.parc.heard("tel-a", {"brain": "qwen3-1.7b"})
        return self.parc.config["devices"][0]

    def test_tache_legere_faite_par_le_telephone(self):
        self.helper()
        job, asked = types.SimpleNamespace(check=lambda: None, message="", cancel=threading.Event()), []
        self.state.engine.resolve = lambda m: ("pc", 8192, 0, 0)
        self.state.engine.chat = lambda *a, **k: asked.append(1) or '{"par": "pc"}'

        def device():
            t = self.parc.queue.wait_task("tel-a", 10, self.parc.fits("tel-a"))
            self.parc.queue.finish("tel-a", t["id"], {"texte": '{"par": "telephone"}'})
        threading.Thread(target=device, daemon=True).start()
        self.assertEqual((self.state.share.ask(job, "s", "u", light=True), asked), ({"par": "telephone"}, []), "le PC est libre, mais le téléphone s'en charge")
        self.assertEqual(self.state.share.ask(job, "s", "u"), {"par": "pc"}, "un travail difficile reste sur le PC")
        self.assertEqual(self.state.share.ask(job, "s", "u" * 20000, light=True), {"par": "pc"}, "trop long pour lui")
        self.parc.live.clear()
        self.assertEqual(self.state.share.ask(job, "s", "u", light=True), {"par": "pc"}, "téléphone parti : le PC prend le relais")

    def test_ia_installee_sans_rien_demander(self):
        d = self.helper(ia="", ram=0)
        with patch.object(self.parc, "install_ai") as install:
            d["info"]["mobile"] = True
            self.parc.equip()
            d["info"].update(mobile=False, ram=4)
            self.parc.equip()
            install.assert_not_called()                     # réseau mobile, ou pas assez de mémoire
            d["info"]["ram"] = 8
            self.parc.config["auto"] = False
            self.parc.equip()
            install.assert_not_called()
            self.parc.config["auto"] = True
            self.parc.equip()
            self.parc.equip()
            install.assert_called_once_with("tel-a", "qwen3-1.7b")
            d.update(ia="qwen3-1.7b")
            self.parc.heard("tel-a", {"brain": ""})          # navigateur vidé : à refaire
            self.parc.equip()
            self.assertEqual(d["ia"], "")

    def test_telephone_relie_met_en_marche_sans_ouvrir_de_porte(self):
        phone = {"id": "abcd", "name": "Pixel"}
        self.parc.config["auto"] = True
        self.assertTrue(self.parc.page(phone, {"action": "etat"})["on"])
        self.assertIsNone(self.parc.gate)
        self.parc.switch(False)
        self.assertFalse(self.parc.page(phone, {"action": "etat"})["on"], "arrêté par la personne : un téléphone ne le relance pas")
        self.parc.switch(True)
        self.assertTrue(self.parc.gate)

    def test_laboratoire_sur_le_telephone_puis_sur_le_pc(self):
        self.helper()
        self.parc.child.start()
        done = {"reseau": 0}
        with patch.object(self.parc.child, "run", side_effect=lambda t, *a, **k: done.update(reseau=done["reseau"] + 1) or {}):
            self.parc.tick(set())
            self.assertTrue(self.parc.learning.running and self.parc.learning.alone)
            self.assertTrue(until(lambda: self.parc.queue.view()["rows"]))
            time.sleep(1.2)
            self.assertEqual(done["reseau"], 0, "le téléphone est là : le PC se repose")
            self.parc.live.clear()
            self.assertTrue(until(lambda: done["reseau"], 5), "téléphone parti : le PC continue l'expérience")
        self.parc.learning.cancel.set()
        self.assertTrue(until(lambda: not self.parc.learning.running))

    def test_titre_trouve_par_le_telephone(self):
        self.helper()
        kept = []
        self.state.memory = types.SimpleNamespace(title=lambda c: "Bonjour, mon imprimante ne marche plus", retitle=lambda *a: kept.append(a))
        with patch.object(self.parc, "write", return_value='{"titre": "Panne d\'imprimante"}'):
            self.assertTrue(self.parc.title(3, "Bonjour, mon imprimante ne marche plus"))
            self.assertTrue(until(lambda: kept))
            self.assertFalse(self.parc.title(3, "Une seconde question, plus loin dans la discussion"))
        self.assertEqual(kept, [(3, "Bonjour, mon imprimante ne marche plus", "Panne d'imprimante")])


class ResumeTests(unittest.TestCase):
    def test_la_reponse_reprend_la_ou_elle_en_etait(self):
        with tempfile.TemporaryDirectory() as d:
            llama, asked = LlamaCpp(d), []
            llama.shared = types.SimpleNamespace(models=dict, recover=lambda name: True)

            def stream(payload, timeout=900):
                asked.append(payload["messages"])
                if len(asked) == 1:
                    yield {"message": {"content": "Il était "}}
                    raise OllamaError("appareil perdu")
                yield {"message": {"content": "une fois."}}
            with patch.object(llama, "_stream", stream):
                text = "".join(p["message"]["content"] for p in llama.stream({"model": "llama.cpp/reparti/x", "messages": [{"role": "user", "content": "Raconte"}]}))
            self.assertEqual(text, "Il était une fois.")
            self.assertEqual((asked[1][-1]["role"], asked[1][-1]["content"]), ("assistant", "Il était "))
            llama.shared = None
            with patch.object(llama, "_stream", side_effect=OllamaError("x")), self.assertRaises(OllamaError):
                list(llama.stream({"model": "a", "messages": []}))


if __name__ == "__main__":
    unittest.main()
