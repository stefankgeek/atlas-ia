"""v0.63.0 : inviter un autre PC d'un clic, doser la puissance, répartir et contrôler. Vraies liaisons chiffrées sur 127.0.0.1, faux Tailscale."""
import json
import os
import socket
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas.background import EngineShare, Stopped
from atlas.parc import Join, Parc, appareil, clean_limits, controle, porte, sonnette
from atlas.parc.sonnette import Bell, code_of, promise, ring
from tests.test_parc import make_state, until


class FakeTailscale:
    """Répond comme ``tailscale``, sans rien toucher."""

    def __init__(self, state="Running", peers=(), tcp=None):
        self.state, self.peers, self.tcp, self.calls = state, list(peers), dict(tcp or {}), []

    def __call__(self, args):
        self.calls.append(args)
        if args[0] == "status":
            return json.dumps({"BackendState": self.state, "Self": {"UserID": 1, "TailscaleIPs": ["127.0.0.1"]}, "Peer": {str(i): p for i, p in enumerate(self.peers)}})
        if args[:2] == ["serve", "status"]:
            return json.dumps({"TCP": self.tcp})
        port = next(a for a in args if a.startswith("--tcp="))[6:]
        if args[-1] == "off":
            self.tcp.pop(port, None)
        else:
            self.tcp[port] = {"TCPForward": args[-1].removeprefix("tcp://")}
        return ""


PEER = {"DNSName": "salon.exemple.ts.net.", "OS": "windows", "Online": True, "UserID": 1, "TailscaleIPs": ["127.0.0.1", "fd7a::1"]}


class InviteTests(unittest.TestCase):
    """Deux Atlas complets : le premier invite, la personne accepte sur le second."""

    def setUp(self):
        for p in (patch.object(porte, "addresses", return_value=["127.0.0.1"]), patch.object(sonnette, "PAUSE", 30)):
            p.start()
            self.addCleanup(p.stop)
        self.main, self.other = self.atlas("principal"), self.atlas("salon")
        self.addCleanup(Join.halt)

    def atlas(self, name):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        parc = Parc(make_state(tmp.name))
        parc.config.update(port=0, auto=False)
        parc.my_name = lambda: name
        parc.bell = Bell(parc, FakeTailscale(peers=[PEER]), 0)
        parc.bell._scan = lambda: None          # la liste est donnée par l'essai
        parc.bell.open()
        self.addCleanup(parc.close)
        return parc

    def invite(self):
        row = {"name": "x", "ip": "127.0.0.1", "port": self.other.bell.port, "system": "Windows", "online": True, "via": "Tailscale"}
        self.main.bell._probe(row)
        self.assertEqual((row["state"], row["name"]), ("atlas", "salon"))
        self.main.bell.found = [row]
        self.main.post("inviter-pc", {"ip": "127.0.0.1"})
        self.assertTrue(until(lambda: self.main.bell.outgoing["state"] in ("attente", "echec")))
        self.assertEqual(self.main.bell.outgoing["state"], "attente", self.main.bell.outgoing["text"])

    def test_un_clic_puis_un_accord(self):
        self.invite()
        seen, asked = self.other.get("sonnette", {})["incoming"], self.main.view()["bell"]["outgoing"]
        self.assertEqual(seen["code"], asked["code"])
        self.assertRegex(seen["code"], r"^\d{3} \d{3}$")
        self.assertTrue(seen["mine"], "l'adresse rappelée est celle d'un PC du même compte Tailscale")
        self.assertIsNone(Join.config(self.other), "rien n'est prêté avant l'accord")
        self.other.post("repondre", {"ok": True, "hours": 0, "limits": {"puissance": 40, "libre": True}})
        self.assertTrue(until(lambda: self.main.bell.outgoing["state"] in ("relie", "echec")))
        self.assertEqual(self.main.bell.outgoing["state"], "relie", self.main.bell.outgoing["text"])
        d = self.main.config["devices"][0]
        self.assertTrue(until(lambda: self.main.seen(d["id"])))
        self.assertEqual(self.main.limits(d["id"])["puissance"], 40, "le curseur choisi là-bas s'applique ici")
        self.assertEqual(self.other.view()["joined"]["to"], "principal")
        self.assertEqual(self.main.get("sonnette", {"pc": "1"})["machines"][0]["device"], d["id"], "« Inviter » laisse la place à « Retirer »")
        self.assertIn(str(self.main.gate.server_port), self.main.bell.run.tcp, "la porte passe par Tailscale, pas par le pare-feu")
        self.other.post("preter", {"limits": {"puissance": 20}})        # curseur baissé sans couper le prêt
        self.assertTrue(until(lambda: self.main.limits(d["id"])["puissance"] == 20))
        self.other.post("quitter", {})
        self.assertEqual(self.main.config["devices"], [], "l'autre PC est prévenu tout de suite")

    def test_prêt_éphémère(self):
        self.invite()
        self.other.post("repondre", {"ok": True, "hours": 1, "limits": {"puissance": 50}})
        self.assertTrue(until(lambda: self.main.bell.outgoing["state"] in ("relie", "echec")))
        end = self.main.config["devices"][0]["fin"]
        self.assertAlmostEqual(end, time.time() + 3600, delta=30)
        self.assertAlmostEqual(self.other.view()["joined"]["end"], end, delta=1)
        with patch("atlas.parc.time.time", return_value=end + 5):
            Join.tick(self.other)
            self.main.tick(set())
        self.assertIsNone(Join.config(self.other))
        self.assertEqual(self.main.config["devices"], [])

    def test_fermer_atlas_termine_un_prêt_éphémère(self):
        for end, kept in ((time.time() + 600, False), (0, True)):
            home = Join.home(self.other)
            home.mkdir(exist_ok=True)
            (home / "appareil.json").write_text(json.dumps({"hosts": ["127.0.0.1"], "port": 9, "fingerprint": "a" * 64, "id": "x", "token": "y", "name": "n", "fin": end}), encoding="utf-8")
            Join.quit(self.other)
            self.assertEqual(Join.config(self.other) is not None, kept)

    def test_refus(self):
        self.invite()
        self.other.post("repondre", {"ok": False})
        self.assertTrue(until(lambda: self.main.bell.outgoing["state"] == "refus"))
        self.assertEqual(self.main.config["devices"], [])
        self.main.post("inviter-pc", {"ip": "127.0.0.1"})
        self.assertTrue(until(lambda: self.main.bell.outgoing["state"] == "echec"))
        self.assertIn("refusée", self.main.bell.outgoing["text"])

    def test_puissance_obligatoire(self):
        self.invite()
        for bad in ({}, {"puissance": 0}, {"puissance": 5}, {"puissance": 150}):
            with self.assertRaises(ValueError):
                self.other.post("repondre", {"ok": True, "hours": 0, "limits": bad})
        with self.assertRaises(ValueError):
            self.other.post("repondre", {"ok": True, "hours": 7, "limits": {"puissance": 50}})

    def test_annuler(self):
        self.invite()
        self.main.post("annuler-invitation", {})
        self.assertTrue(until(lambda: self.other.get("sonnette", {})["incoming"] is None))

    def ask(self, **more):
        gate = self.main
        gate.switch(True)
        nonce = "ab" * 16
        body = {"proto": 1, "name": "Intrus", "hosts": ["127.0.0.1"], "port": gate.gate.server_port, "fingerprint": gate.gate.fingerprint, "promise": promise(nonce, gate.gate.fingerprint), **more}
        return lambda path, data=body: ring("127.0.0.1", self.other.bell.port, path, data)[0], nonce

    def test_nombre_changé_en_route(self):
        say, _ = self.ask()
        d = say("/demande")
        with self.assertRaises(ValueError):
            say("/preuve", {"ticket": d["ticket"], "nonce": "cd" * 16})
        self.assertIsNone(self.other.bell.incoming)

    def test_faux_certificat_rappelé_avant_de_déranger(self):
        nonce, pin = "ab" * 16, "e" * 64
        say, _ = self.ask(fingerprint=pin, promise=promise(nonce, pin))
        d = say("/demande")
        with self.assertRaises(ValueError):
            say("/preuve", {"ticket": d["ticket"], "nonce": nonce})
        self.assertIsNone(self.other.get("sonnette", {})["incoming"])

    def test_invitation_d_un_autre_pc_refusée(self):
        say, nonce = self.ask()
        d = say("/demande")
        with self.assertRaises(ValueError):
            say("/invitation", {"ticket": d["ticket"], "invitation": self.main.invite()["invitation"]})       # avant l'accord
        say("/preuve", {"ticket": d["ticket"], "nonce": nonce})
        self.other.post("repondre", {"ok": True, "hours": 0, "limits": {"puissance": 50}})
        with self.assertRaises(ValueError):
            say("/invitation", {"ticket": d["ticket"], "invitation": "atlas:127.0.0.1:%d:12345678:%s" % (self.main.gate.server_port, "f" * 64)})
        self.assertIsNone(Join.config(self.other))

    def test_adresse_publique_et_demandes_malformées(self):
        for more in ({"hosts": ["8.8.8.8"]}, {"hosts": []}, {"port": 0}, {"fingerprint": "x"}, {"proto": 9}):
            say, _ = self.ask(**more)
            with self.assertRaises(ValueError):
                say("/demande")
        self.assertIsNone(self.other.bell.incoming)

    def test_une_seule_demande_à_la_fois(self):
        say, _ = self.ask()
        say("/demande")
        with self.assertRaises(ValueError):
            say("/demande")


class BellTests(unittest.TestCase):
    def bell(self, run):
        parc = types.SimpleNamespace(config={"sonnette": {"on": True, "maison": False}}, save=lambda: None, file=Path(self.tmp.name) / "parc.json", my_name=lambda: "x", lender=lambda: "")
        b = Bell(parc, run, 0)
        self.addCleanup(b.close)
        return b

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)

    def test_code(self):
        a = code_of("a", "b", "1", "2")
        self.assertEqual(a, code_of("a", "b", "1", "2"))
        self.assertNotEqual(a, code_of("a", "c", "1", "2"))

    def test_seuls_mes_ordinateurs(self):
        rows = [PEER, {**PEER, "UserID": 2, "DNSName": "voisin."}, {**PEER, "OS": "android", "DNSName": "pixel."}]
        self.assertEqual([r["name"] for r in sonnette.tailnet(FakeTailscale(peers=rows))[1]], ["salon"])
        self.assertEqual(sonnette.tailnet(FakeTailscale("Stopped", rows)), ("", []))

    def test_chemin_par_tailscale(self):
        run = FakeTailscale()
        b = self.bell(run)
        self.assertTrue(b.lead(47815))
        self.assertIn(["serve", "--bg", "--tcp=47815", "tcp://127.0.0.1:47815"], run.calls)
        n = len(run.calls)
        self.assertTrue(b.lead(47815))
        self.assertFalse([c for c in run.calls[n:] if "--bg" in c], "déjà en place : rien n'est changé")
        self.assertFalse(b.lead(47815, False))
        self.assertEqual(run.tcp, {})

    def test_port_deja_pris_dans_tailscale(self):
        run = FakeTailscale(tcp={"47815": {"TCPForward": "127.0.0.1:22"}})
        b = self.bell(run)
        self.assertFalse(b.lead(47815))
        self.assertIn("autre chose", b.error)
        b.lead(47815, False)
        self.assertIn("47815", run.tcp, "ce qu'Atlas n'a pas ouvert n'est pas refermé")

    def test_par_defaut_n_ecoute_que_ce_pc(self):
        b = self.bell(FakeTailscale("Stopped"))
        b.open()
        self.assertEqual(b.servers[0].server_address[0], "127.0.0.1")
        self.assertEqual(len(b.servers), 1)

    def test_reseau_de_la_maison_sans_tailscale(self):
        b = self.bell(FakeTailscale("Stopped"))
        b.config["maison"] = True
        b.open()
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(3)
            s.sendto(b"autre chose", ("127.0.0.1", b.port))
            s.sendto(sonnette.CALL, ("127.0.0.1", b.port))
            self.assertEqual(s.recvfrom(64)[0], b"ATLAS-IA %d" % b.port)


class PowerTests(unittest.TestCase):
    def client(self, **limits):
        c = appareil.Client({"hosts": ["127.0.0.1"], "port": 1, "fingerprint": "", "id": "", "token": "", "name": "x", "limits": limits})
        return c

    def test_curseur(self):
        for part, cores in ((10, 2), (50, 8), (100, 16)):
            self.assertEqual(appareil.cores_for({"puissance": part}, 16), cores)
        self.assertEqual(appareil.cores_for({}, 16), 8)
        self.assertEqual(appareil.cores_for({"puissance": 10}, 4), 1)
        self.assertEqual(appareil.cores_for({"puissance": 25, "coeurs": 12}, 16), 4, "la part choisie est un plafond")
        with patch.object(appareil, "memory", return_value=(32, 20)):
            self.assertEqual(self.client(puissance=25).ram(), 5)
            self.assertEqual(self.client(puissance=100).ram(), 18)
            self.assertEqual(self.client().ram(), 14)

    def test_le_plus_bas_gagne(self):
        self.assertEqual(appareil.merge({"puissance": 80}, {"puissance": 30})["puissance"], 30)
        self.assertEqual(appareil.merge({}, {"puissance": 80})["puissance"], 80)
        self.assertTrue(appareil.merge({"libre": True}, {})["libre"])
        self.assertEqual(clean_limits({"puissance": 0}), {"puissance": 0})
        for bad in (5, 101, -1):
            with self.assertRaises(ValueError):
                clean_limits({"puissance": bad})

    def test_repos_apres_un_texte(self):
        self.assertEqual(self.client(puissance=50).rest("texte", 20), 20)
        self.assertEqual(self.client(puissance=20).rest("texte", 10), 40)
        self.assertEqual(self.client(puissance=100).rest("texte", 10), 0)
        self.assertEqual(self.client(puissance=50).rest("reseau", 10), 0)

    def test_seulement_quand_personne_ne_s_en_sert(self):
        c = self.client(libre=True)
        for idle, waits in ((3, True), (500, False), (None, False)):
            with patch.object(appareil, "idle_seconds", return_value=idle):
                self.assertEqual(bool(c.blocked()), waits)
        with patch.object(appareil, "idle_seconds", return_value=3):
            self.assertEqual(self.client().blocked(), "")

    def test_son_propre_atlas_passe_avant(self):
        with tempfile.TemporaryDirectory() as home, patch.object(appareil, "HOME", Path(home)):
            c = self.client()
            c.config["fixe"] = True
            self.assertEqual(c.blocked(), "")
            (Path(home) / "occupe").touch()
            self.assertIn("propre Atlas", c.blocked())
            with self.assertRaises(appareil.Stop):
                c.check()
            os.utime(Path(home) / "occupe", (1, 1))
            self.assertEqual(c.blocked(), "")

    def test_ia_du_pc_seulement_en_local(self):
        c = self.client()
        c.config["ia_pc"] = {"nom": "x", "url": "http://exemple.fr"}
        with self.assertRaises(ValueError):
            c.write({"ia_pc": True})


    def test_part_du_telephone(self):
        import shutil
        import subprocess
        if not shutil.which("node"):
            self.skipTest("Node absent")
        code = "const m=require(process.argv[1]);console.log(JSON.stringify([m.threadsFor(0,8),m.threadsFor(100,8),m.threadsFor(25,8),m.threadsFor(10,8),m.restFor(0,8,1,1e4),m.restFor(10,8,1,8000),m.restFor(50,8,1,1e4),m.restFor(10,8,4,1e6)]))"
        out = subprocess.run(["node", "-e", code, str(Path(appareil.__file__).parents[1] / "static/telephone-calcul.js")], capture_output=True, text=True, timeout=30)
        self.assertEqual(json.loads(out.stdout), [4, 4, 2, 1, 0, 2000, 0, 120000], out.stderr)


class ControlTests(unittest.TestCase):
    SOURCE = "Le condensateur C12 de 1 200,50 µF se charge à 325 V. Attendre 30 secondes."

    def test_nombre_invente_retire(self):
        data, out = controle.check({"summary": "Alimentation.", "facts": ["C12 fait 1200.5 µF", "La tension est 325 V", "Le fusible fait 16 A"]}, self.SOURCE)
        self.assertEqual((data["facts"], out), (["C12 fait 1200.5 µF", "La tension est 325 V"], 1))

    def test_trop_d_inventions(self):
        self.assertEqual(controle.check({"facts": ["Il faut 48 V", "Attendre 30 secondes"]}, self.SOURCE), (None, 1))

    def test_resume_et_pannes(self):
        data, _ = controle.check({"summary": "Il y a 325 V. Le prix est 99 euros.", "facts": [], "problems": [{"symptom": "rien", "fix": "attendre 30 s"}], "steps": ["Voir la note [27] en 3 étapes"]}, self.SOURCE)
        self.assertEqual(data["summary"], "Il y a 325 V.")
        self.assertEqual((len(data["problems"]), len(data["steps"])), (1, 1))


class SpreadTests(unittest.TestCase):
    def setUp(self):
        self.share = EngineShare(types.SimpleNamespace(cancel_event=None), threading.Lock())
        self.job = types.SimpleNamespace(check=lambda: None, message="")
        self.asks = [{"system": "s", "user": str(i), "light": True} for i in range(6)]

    def alone(self, **a):
        time.sleep(0.1)
        return {"par": "pc", "n": a["user"]}

    def test_plusieurs_machines_en_meme_temps(self):
        def remote(job, system, user, predict, light=False):
            time.sleep(0.1)
            return json.dumps({"par": "autre", "n": user})
        self.share.remote, self.share.hands = remote, lambda light: 2
        begin = time.monotonic()
        rows = self.share.spread(self.job, self.asks, self.alone)
        self.assertLess(time.monotonic() - begin, 0.45)
        self.assertEqual([r["n"] for r in rows], list("012345"), "réponses dans l'ordre")
        self.assertEqual({r["par"] for r in rows}, {"pc", "autre"})

    def test_appareil_perdu_le_pc_refait_tout(self):
        self.share.remote, self.share.hands = lambda *a, **k: None, lambda light: 3
        rows = self.share.spread(self.job, self.asks, self.alone)
        self.assertEqual([r["par"] for r in rows], ["pc"] * 6)
        self.share.remote = lambda *a, **k: 1 / 0
        self.assertEqual([r["n"] for r in self.share.spread(self.job, self.asks, self.alone)], list("012345"))

    def test_texte_refuse_refait_par_le_pc(self):
        self.share.remote, self.share.hands = lambda *a, **k: '{"facts": ["il faut 999 V"]}', lambda light: 1
        rows = self.share.spread(self.job, [{**a, "source": "230 V"} for a in self.asks[:2]], self.alone)
        self.assertEqual([r["par"] for r in rows], ["pc", "pc"])

    def test_arret(self):
        def check():
            raise Stopped()
        self.job.check = check
        self.share.remote, self.share.hands = lambda job, *a, **k: job.check(), lambda light: 1

        def alone(**a):
            check()
        with self.assertRaises(Stopped):
            self.share.spread(self.job, self.asks, alone)


class WriterTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.parc = Parc(make_state(tmp.name))
        self.addCleanup(self.parc.close)
        base = {"info": {"engine": True}, "bench": {}, "limits": {}, "hash": ""}
        self.parc.config.update(on=True, auto=False, devices=[{**base, "id": "a", "name": "A", "ia": "qwen3-1.7b"}, {**base, "id": "b", "name": "B"}])
        self.parc.heard("a", {})
        self.parc.heard("b", {"ia_pc": {"nom": "qwen3:8b", "gb": 5.2, "url": "http://ailleurs"}})

    def test_qui_ecrit_quoi(self):
        self.assertEqual(self.parc.live["b"]["ia_pc"], {"nom": "qwen3:8b", "gb": 5.2}, "l'adresse annoncée n'est jamais gardée")
        with patch.object(self.parc, "engine_size", return_value=9e9):
            self.assertEqual(self.parc.writers(True, 100, 100)[:2], (["a"], False), "notes : la petite IA")
            self.assertEqual(self.parc.writers("fiche", 100, 100)[:2], (["b"], True), "fiches : l'IA du second PC")
            self.assertEqual(self.parc.hands("fiche"), 1)
        with patch.object(self.parc, "engine_size", return_value=20e9):
            self.assertEqual(self.parc.hands("fiche"), 0, "IA trop petite : ce PC garde les fiches")

    def test_materiel_change(self):
        """Une carte ajoutée ou retirée : aucune marque ni aucun nombre de cartes n'est supposé."""
        info = {"engine": True, "cpu": "x", "cores": 8, "ram": 16, "gpus": [{"name": "A", "vram": 8}]}
        self.assertTrue(self.parc.changed("a", info))
        self.assertFalse(self.parc.changed("a", {**info, "engine_ready": True}))
        for cards in ([{"name": "A", "vram": 8}, {"name": "B", "vram": 24}], [], [{"name": "C"}]):
            self.parc.config["devices"][0]["bench"] = {"sha": 1}
            self.assertTrue(self.parc.changed("a", {**info, "gpus": cards}))
            self.assertEqual(self.parc.config["devices"][0]["bench"], {})
        self.assertFalse(self.parc.changed("inconnu", info))
        self.assertFalse(self.parc.changed("a", "abîmé"))

    def test_mode_economie(self):
        self.parc.config["mode"] = "eco"
        self.assertEqual(self.parc.hands(True), 0)


if __name__ == "__main__":
    unittest.main()
