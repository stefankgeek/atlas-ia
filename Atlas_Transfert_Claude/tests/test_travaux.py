"""v0.77.0 : confier un travail à un autre PC relié, par une vraie liaison chiffrée sur 127.0.0.1 et avec un vrai agent."""
import types
from pathlib import Path
from unittest.mock import patch

from atlas import acces_pc
from atlas.acces_pc import Access
from atlas.agent import Agent
from atlas.agent_outils import Tool
from atlas.background import EngineShare
from atlas.methodes import Methods
from atlas.parc import travaux
from tests.test_acces_pc import until
from tests.test_agent import Connectors, FakeEngine, act
from tests.test_echange import ExchangeCase


class RemoteTests(ExchangeCase):
    def setUp(self):
        super().setUp()
        for p in (patch.object(acces_pc, "SECRET_DIRS", acces_pc.SECRET_DIRS - {"appdata"}), patch.object(acces_pc, "own_paths", lambda data, app=None: [Path(data) / "atlas"])):
            p.start()
            self.addCleanup(p.stop)
        self.done = []
        for parc in (self.main, self.other):
            self.equip(parc)
        self.far = self.other.state.plus.agent                  # « salon » travaille pour « fixe »
        self.disk = Path(self.other.file.parent).resolve() / "disque"        # Windows : le nom court RUNNER~1 devient le vrai nom
        self.disk.mkdir()
        (self.disk / "note.txt").write_text("Bonjour", encoding="utf-8")

    def equip(self, parc):
        import threading
        root = Path(parc.file.parent)
        data = root / "atlas"
        data.mkdir(exist_ok=True)
        engine = FakeEngine()
        agent = Agent(data, EngineShare(engine, threading.Lock()), parc.state.memory, Connectors(), lambda language, code: "", Methods(data))
        agent.access = Access(data)
        agent.extras.append(lambda run, rights: [Tool("payer", "pc", "demander", "paie", lambda: self.done.append("payé") or "Payé.", label="Payer")] if "pc" in rights else [])
        parc.state.plus = types.SimpleNamespace(agent=agent, apps=None, notices=types.SimpleNamespace(add=lambda *a, **k: self.done.append(a[0])))
        parc.engine_ = engine
        self.addCleanup(agent.close)

    def pass_by(self, times=1):
        for _ in range(times):
            self.other.travaux.visit(self.other.lent())
            self.assertEqual(self.other.travaux.links["chez"].get("texte"), "")

    def permit(self):
        self.other.post("travail-permis", {"id": "chez", "on": True})
        self.pass_by()

    def send(self, goal="Lis la note du salon", folder="", rights=("dossier", "pc", "commandes", "google")):
        view = self.main.post("travail", {"id": self.id, "goal": goal, "folder": folder, "rights": list(rights)})
        return view["travaux"][0]["id"]

    def job(self, ident):
        return self.main.travaux.sent[ident]

    def follow(self, ident, state):
        def check():
            self.pass_by()
            return self.job(ident)["etat"] == state
        self.assertTrue(until(check), self.job(ident))
        return self.job(ident)

    def test_rien_sans_permission(self):
        self.pass_by()
        with self.assertRaises(ValueError):
            self.send()
        # Un PC modifié qui enverrait quand même un travail n'obtient rien.
        self.main.travaux.links[self.id]["permis"] = True
        ident = self.send()
        self.pass_by(3)
        self.assertEqual((self.far.runs, self.job(ident)["etat"]), ({}, "attente"))
        self.assertFalse(self.other.travaux.view()["liens"][0]["ici"])

    def test_un_travail_entier(self):
        self.far.access.add(str(self.disk))
        self.far.access.switch(True)
        self.other.engine_.script = [act("lire_fichier", chemin="note.txt")]
        self.permit()
        self.assertEqual(self.main.travaux.view()["liens"][0]["lieux"], [str(self.disk)])
        ident = self.send(folder=str(self.disk))
        job = self.follow(ident, "termine")
        self.assertEqual((job["resume"], job["etapes"][0]["outil"]), ("ok", "lire_fichier"))
        run = next(iter(self.far.runs.values()))
        self.assertEqual((run.data["source"], run.data["rights"], run.data["wide"]), ("pc", ["dossier", "pc"], True))
        self.pass_by(3)
        self.assertEqual(len(self.far.runs), 1, "lancé une seule fois")
        self.assertIn("Travail terminé", self.done)
        self.main.post("travail-effacer", {"id": ident})
        self.assertEqual(self.main.travaux.view()["travaux"], [])

    def test_dossier_ferme_la_bas(self):
        self.permit()
        ident = self.send(folder=str(self.disk))
        self.assertIn("Accès d'Atlas", self.follow(ident, "echec")["erreur"])
        self.far.access.add(str(self.disk))
        self.far.access.switch(True)
        ident = self.send(folder=str(self.other.file.parent))
        self.assertTrue(self.follow(ident, "echec")["erreur"])
        self.assertEqual(self.far.runs, {})

    def test_accord_donne_d_ici(self):
        self.other.engine_.script = [act("payer"), act("payer")]
        self.permit()
        ident = self.send()
        first = self.follow(ident, "accord")["attend"]
        self.assertIn("Payer", first["texte"])
        self.assertNotIn("payé", self.done)
        self.main.post("travail-repondre", {"id": ident, "pending": first["id"], "ok": False})
        with self.assertRaises(ValueError):
            self.main.post("travail-repondre", {"id": ident, "pending": first["id"], "ok": True})
        self.assertTrue(until(lambda: self.pass_by() or (self.job(ident)["attend"] or first)["id"] != first["id"]))
        self.assertNotIn("payé", self.done, "le refus n'est pas devenu un accord")
        self.main.post("travail-repondre", {"id": ident, "pending": self.job(ident)["attend"]["id"], "ok": True})
        self.follow(ident, "termine")
        self.assertEqual(self.done.count("payé"), 1)

    def test_arreter_d_ici(self):
        self.other.engine_.script = [act("payer")]
        self.permit()
        ident = self.send()
        self.follow(ident, "accord")
        self.main.post("travail-arreter", {"id": ident})
        self.follow(ident, "arrete")
        self.assertNotIn("payé", self.done)

    def test_permission_coupee_la_bas(self):
        self.other.engine_.script = [act("payer")]
        self.permit()
        ident = self.send()
        self.follow(ident, "accord")
        self.other.post("travail-permis", {"id": "chez", "on": False})
        self.assertTrue(until(lambda: next(iter(self.far.runs.values())).data["state"] == "arrete"))
        self.follow(ident, "arrete")
        with self.assertRaises(ValueError):
            self.send()

    def test_tout_arreter_d_ici(self):
        self.other.engine_.script = [act("payer")]
        self.permit()
        ident = self.send()
        self.follow(ident, "accord")
        self.main.state.power = types.SimpleNamespace(paused=True)
        self.follow(ident, "arrete")
        with self.assertRaises(ValueError):
            self.send()
        self.main.state.power.paused = False

    def test_dans_l_autre_sens(self):
        self.main.engine_.script = []
        self.main.post("travail-permis", {"id": self.id, "on": True})
        self.pass_by()
        view = self.other.post("travail", {"id": "chez", "goal": "Range le fixe", "rights": ["pc"]})
        ident = view["travaux"][0]["id"]
        self.assertTrue(until(lambda: self.pass_by() or self.other.travaux.sent[ident]["etat"] == "termine"))
        self.assertEqual(len(self.main.state.plus.agent.runs), 1)

    def test_reprise_apres_redemarrage(self):
        self.permit()
        ident = self.send()
        self.main.travaux.save()
        again = travaux.Travaux(self.main)
        self.assertEqual(again.sent[ident]["but"], "Lis la note du salon")
        self.other.travaux.got = {}
        self.job(ident)["etat"] = "en_cours"                    # déjà commencé, mais l'autre PC a tout oublié : jamais relancé
        self.follow(ident, "echec")
        self.assertEqual(self.far.runs, {})

    def test_pret_limite_dans_le_temps(self):
        self.main.set_link(self.id, "fin", 9e12)
        with self.assertRaises(ValueError):
            self.main.post("travail-permis", {"id": self.id, "on": True})
