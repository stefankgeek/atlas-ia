"""Le noyau (v0.49.0) : ce qui est affiché vient de l'état réel de chaque appareil."""
import json
import time
import unittest
from unittest.mock import patch

from atlas import noyau, parc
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

    def test_l_ia_locale_connait_les_appareils(self):
        with patch.object(self.core, "refresh"):
            self.assertIn("aucun appareil relié", self.core.brief("Mon téléphone est-il connecté ?"))
        _, cookie = self.pair()
        self.mobile("GET", "/api/chats", cookie=cookie)
        self.assertIn("- Mon téléphone : connecté, télécommande seulement", self.core.brief("Vois-tu mon téléphone ?"))
        self.assertEqual(self.core.brief("Donne-moi une recette de crêpes"), "")

    def test_vois_tu_les_telephones(self):
        said = "vois tu les telephone connecté sur atlas"            # phrase réelle, à laquelle une IA répondait « je ne peux pas voir »
        with patch.object(self.core, "refresh"):
            self.assertIn("Aucun appareil n'est relié", self.core.answer(said))
            _, cookie = self.pair()
            self.mobile("GET", "/api/chats", cookie=cookie)
            for q in (said, "Quels appareils sont connectés ?", "Est-ce que tu vois mon téléphone ?", "que fait mon téléphone", "combien de batterie reste-t-il sur mon téléphone ?", "liste les appareils reliés", "pourquoi tu ne voi pas mon telephone ?"):
                self.assertIn("**Mon téléphone**", self.core.answer(q) or "", q)
            for q in ("Mon téléphone ne se connecte pas au wifi", "Comment voir les appareils connectés à mon ESP32 ?", "Quel téléphone acheter ?", "La batterie de mon téléphone est gonflée", "Pourquoi mon téléphone n'est pas connecté ?",
                      "Écris un script qui liste les téléphones connectés", "Bonjour", "connecte mon téléphone", "Quel est l'état de ma voiture ?"):
                self.assertIsNone(self.core.answer(q), q)
            chat = self.post("/api/chats/new")["id"]
            self.assertIn("**Mon téléphone**", self.post("/api/chat", {"chat": chat, "message": said})["answer"])

    def test_petite_ia_donnee_au_telephone(self):
        _, cookie = self.pair()
        self.assertEqual(self.mobile("GET", "/ia/qwen3-1.7b", cookie=cookie)[0], 404)
        self.assertEqual(self.mobile("GET", "/ia/..%2Fparc.json", cookie=cookie)[0], 404)
        file = self.parc.file.parent / "essai.gguf"
        file.write_bytes(b"0123456789")
        self.phone.brain = lambda name: file
        self.assertEqual(self.mobile("GET", "/ia/x")[0], 401)
        self.assertEqual(self.mobile("GET", "/ia/x", cookie=cookie)[:2], (200, b"0123456789"))

    def test_le_pc_demande_sa_puissance(self):
        _, cookie = self.pair()
        pid = self.phone.config["devices"][0]["id"]
        ask = lambda action, **kw: json.loads(self.mobile("POST", "/calcul", {"action": action, **kw}, cookie)[1])
        with patch.object(self.parc, "_open"), patch.object(self.parc, "_shut"):
            self.parc.config["auto"] = False
            self.assertEqual(ask("etat"), {"on": False, "auto": False, "joined": False, "ask": False})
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

    def test_etat_reel_du_telephone(self):
        self.assertLess(parc.PAGE_WAIT + 3, parc.LOST, "le téléphone paraîtrait absent entre deux demandes")
        _, cookie = self.pair()
        self.parc.config["on"] = True
        try:
            call = lambda **kw: json.loads(self.mobile("POST", "/calcul", kw, cookie)[1])
            t = call(action="tache", info={"cores": 9, "ram": 8, "gpu": "ANGLE (ARM, Mali-G715, OpenGL ES 3.2)"}, atlas=11.2, battery={"present": True, "percent": 86, "plugged": True})["task"]
            with patch.object(self.parc.child, "bench") as bench:
                call(action="resultat", id=t["id"], result={"sha": 947, "reseau": 20949, "reseau_pc": {"latence": 17.9}})
            bench.assert_called_once()
            self.parc.queue.collect(t["id"])
            d = self.rows()["Mon téléphone"]
            self.assertEqual((d["atlas"], d["cpu"], d["ram"]), (11, None, None))
            self.assertEqual(d["facts"][:6], ["9 cœurs", "8 Go de mémoire", "Mali-G715", "20\u202f949 exemples par seconde", "réponse en 18 ms", "batterie 86 %, en charge"])
            self.assertTrue(d["facts"][6].startswith("dernier travail fini : Mesurer"), d["facts"])
        finally:
            self.parc.config["on"] = False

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
        end = time.monotonic() + 5              # la réponse arrive juste avant d'être notée comme finie
        while self.core.work()[1] is None and time.monotonic() < end:
            time.sleep(.02)
        now, last = self.core.work()
        self.assertEqual((now, last["agent"]), ([], "Rédacteur"))

    def test_vue_complete(self):
        d = self.get("/api/noyau")
        self.assertEqual((d["connected"], d["computing"]), (0, 0))
        self.assertIn("cpu", d["pc"])


if __name__ == "__main__":
    unittest.main()
