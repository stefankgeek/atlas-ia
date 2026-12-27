"""Le noyau (v0.49.0) : ce qui est affiché vient de l'état réel de chaque appareil."""
import json
import time
import unittest
from unittest.mock import patch

from atlas import noyau
from tests import test_plus

TAILSCALE = {"BackendState": "Running", "Self": {"DNSName": "pc.essai.ts.net.", "UserID": 1}, "Peer": {
    "a": {"DNSName": "pixel.essai.ts.net.", "OS": "android", "UserID": 1, "Online": True, "TailscaleIPs": ["100.64.0.2"]},
    "b": {"DNSName": "tablette.essai.ts.net.", "OS": "iOS", "UserID": 1, "Online": False, "TailscaleIPs": ["100.64.0.3"]},
    "c": {"DNSName": "ami.essai.ts.net.", "OS": "android", "UserID": 2, "Online": True, "TailscaleIPs": ["100.64.0.4"]},
    "d": {"DNSName": "autre-pc.essai.ts.net.", "OS": "windows", "UserID": 1, "Online": True, "TailscaleIPs": ["100.64.0.5"]}}}


class CoreTests(test_plus.Base):
    mobile, pair = test_plus.PhoneTests.mobile, test_plus.PhoneTests.pair

    def setUp(self):
        super().setUp()
        self.phone, self.parc, self.core = self.state.plus.phone, self.state.parc, self.state.core
        self.phone.run, self.phone.port = lambda args: json.dumps(TAILSCALE) if args[0] == "status" else "{}", 0
        self.post("/api/plus/telephone/on")
        self.port = self.phone.server.server_port

    def rows(self):
        return {d["name"]: d for d in self.core.devices()}

    def test_telephone_connecte_puis_ferme(self):
        _, cookie = self.pair()
        self.assertEqual(self.mobile("GET", "/api/chats", cookie=cookie)[0], 200)
        d = self.rows()["Mon téléphone"]
        self.assertEqual((d["state"], d["connected"], d["cpu"]), ("telecommande", True, None))       # charge inconnue : jamais inventée
        i = self.phone.config["devices"][0]["id"]
        self.phone.last[i] -= noyau.FRESH + 1
        self.assertEqual((self.rows()["Mon téléphone"]["state"]), "absent")

    def test_telephone_qui_calcule(self):
        _, cookie = self.pair()
        i = "tel-" + self.phone.config["devices"][0]["id"]
        self.parc.config["on"] = True
        self.parc.config["devices"].append({"id": i, "name": "Mon téléphone (page)", "hash": "", "created": time.time(), "limits": {}, "info": {"kind": "telephone"}, "bench": {}, "page": True})
        try:
            self.parc.heard(i, {})
            self.assertEqual([(d["name"], d["state"]) for d in self.core.devices()], [("Mon téléphone", "pret")])         # une seule fois dans la liste
            tid = self.parc.queue.add("reseau", {}, "Manche 1", only=i)
            self.parc.queue.wait_task(i, 1, lambda t: True)
            d = self.rows()["Mon téléphone"]
            self.assertEqual((d["state"], d["work"]), ("calcule", "Manche 1"))
            self.parc.queue.cancel(tid)
            self.parc.heard(i, {"blocked": "trop chaud", "cpu": 12, "ram": 8, "ram_free": 6})
            d = self.rows()["Mon téléphone"]
            self.assertEqual((d["state"], d["work"], d["cpu"], d["ram"]), ("pause", "trop chaud", 12, 25))
            self.parc.live.clear()                              # il ne prête plus rien, mais sa page vient de parler à Atlas
            self.assertEqual(self.rows()["Mon téléphone"]["state"], "telecommande")
        finally:
            self.parc.config["on"] = False

    def test_le_pc_demande_sa_puissance(self):
        _, cookie = self.pair()
        pid = self.phone.config["devices"][0]["id"]
        ask = lambda action, **kw: json.loads(self.mobile("POST", "/calcul", {"action": action, **kw}, cookie)[1])
        with patch.object(self.parc, "_open"), patch.object(self.parc, "_shut"):
            self.assertEqual(ask("etat"), {"on": False, "joined": False, "ask": False})
            p = self.get("/api/parc")["phones"][0]
            self.assertEqual((p["id"], p["open"], p["asked"]), (pid, True, False))
            self.post("/api/parc/demander", {"id": "inconnu"}, 400)
            self.assertFalse(self.parc.config["on"], "un téléphone inconnu ne démarre rien")
            self.assertTrue(self.post("/api/parc/demander", {"id": pid})["phones"][0]["asked"])
            self.assertEqual((ask("etat")["on"], ask("etat")["ask"], self.rows()["Mon téléphone"]["asked"]), (True, True, True))
            ask("non")
            self.assertFalse(ask("etat")["ask"])
            self.post("/api/parc/demander", {"id": pid})
            self.assertEqual(ask("tache", info={"cores": 8})["task"]["kind"], "mesure")
            self.assertEqual((ask("etat")["ask"], self.get("/api/parc")["phones"], self.rows()["Mon téléphone"]["connected"]), (False, [], True))
            self.parc.switch(False)

    def test_page_ouverte_laisse_une_trace(self):
        said = []
        self.phone.note = said.append
        self.mobile("GET", "/")
        self.mobile("GET", "/")
        self.assertEqual(said, ["Page du téléphone ouverte, par un téléphone pas encore reconnu."])

    def test_dans_tailscale_sans_etre_relie(self):
        self.core._slow()
        rows = self.rows()
        self.assertEqual(sorted(rows), ["pixel", "tablette"])                 # ni le PC, ni le téléphone d'un ami
        self.assertEqual((rows["pixel"]["state"], rows["pixel"]["connected"], rows["pixel"]["online"]), ("a_relier", False, True))
        _, cookie = self.pair()
        self.assertEqual(sorted(self.rows()), ["Mon téléphone"])              # adresse encore inconnue : Atlas ne suppose rien
        self.phone.device(cookie.split("=")[1], "100.64.0.2")
        self.assertEqual(sorted(self.rows()), ["Mon téléphone", "tablette"])

    def test_adresse_transmise_par_tailscale(self):
        class Fake:
            headers = {"X-Forwarded-For": "100.64.0.2"}
        from atlas.telephone import make_handler
        origin = make_handler(self.phone, "x").origin
        self.assertEqual(origin(Fake), "100.64.0.2")
        Fake.headers = {"X-Forwarded-For": "<script>"}
        self.assertEqual(origin(Fake), "")

    def test_agent_et_skill_en_cours(self):
        self.assertEqual(self.core.work(), ([], None))
        seen, chat = [], self.local.chat

        def spy(model, messages, **kw):
            seen.append(self.core.work()[0])
            return chat(model, messages, **kw)
        cid = self.post("/api/chats/new")["id"]
        with patch.object(self.state.engine, "chat", spy), patch.object(self.state.skill_select, "select", return_value=(
                {"kind": "agent", "name": "Rédacteur", "id": "x", "description": "", "body": "Écris."}, [{"kind": "skill", "name": "Écrire clairement", "id": "y", "description": "", "body": "Court."}])):
            self.post("/api/chat", {"chat": cid, "message": "Écris une phrase sur la mer"})
        self.assertEqual({k: seen[0][0][k] for k in ("what", "agent", "skills", "model")}, {"what": "Réponse en cours", "agent": "Rédacteur", "skills": ["Écrire clairement"], "model": "local:8b"})
        now, last = self.core.work()
        self.assertEqual((now, last["agent"]), ([], "Rédacteur"))

    def test_vue_complete(self):
        d = self.get("/api/noyau")
        self.assertEqual((d["connected"], d["computing"]), (0, 0))
        self.assertIn("cpu", d["pc"])


if __name__ == "__main__":
    unittest.main()
