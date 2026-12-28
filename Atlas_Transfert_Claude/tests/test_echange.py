"""v0.64.0 : ce qu'un PC apprend profite aux autres. Deux Atlas reliés par une vraie liaison chiffrée sur 127.0.0.1."""
import json
import random
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas import cluster, mesdonnees
from atlas.evolutive import eteint, inventer, tasks_data, usine
from atlas.evolutive.dnge import DNGE, torch_available
from atlas.evolutive.store import Store
from atlas.experience import Experience
from atlas.lessons import Lessons
from atlas.memory import Memory
from atlas.parc import Join, Parc, appareil, apprentissage, echange, porte
from atlas.personal import PersonalMemory
from tests.test_parc import make_state, until


def make_atlas(case, name):
    tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    case.addCleanup(tmp.cleanup)
    s = make_state(tmp.name)
    s.memory = Memory(Path(tmp.name) / "atlas.sqlite3")
    s.personal, s.lessons = PersonalMemory(s.memory), Lessons(s.memory)
    s.evolution = types.SimpleNamespace(experience=Experience(s.memory))
    s.evolutive = types.SimpleNamespace(mode="classique", store=Store(Path(tmp.name) / "evolutive" / "evolutive.db"), dir=Path(tmp.name) / "evolutive")
    parc = Parc(s)
    parc.config.update(port=0, auto=False)
    parc.my_name = lambda: name
    parc.exchange._torch = ("", time.monotonic())           # les réseaux ont leurs propres essais
    case.addCleanup(parc.close)
    return parc


class ExchangeCase(unittest.TestCase):
    def setUp(self):
        p = patch.object(porte, "addresses", return_value=["127.0.0.1"])
        p.start()
        self.addCleanup(p.stop)
        self.main, self.other = make_atlas(self, "fixe"), make_atlas(self, "salon")
        self.link()
        # Les scénarios de partage personnel supposent un choix explicite des deux côtés.
        self.main.post("savoir", {"id": self.id, "niveau": 3})
        self.other.post("savoir", {"id": "chez", "niveau": 3})

    def link(self, end=0.0, pin="0" * 64):
        self.main.switch(True)
        made = self.main.invite(pin=pin, until=end)
        hosts, port, code, fingerprint = appareil.parse_invite(made["invitation"])
        d = appareil.Link(hosts, port, fingerprint).call("/relier", {"code": code, "name": "salon", "info": {}})
        home = Join.home(self.other)
        home.mkdir(exist_ok=True)
        (home / "appareil.json").write_text(json.dumps({"hosts": hosts, "port": port, "fingerprint": fingerprint, "id": d["id"], "token": d["token"], "name": "salon", "chez": "fixe" if pin else "", "fin": end}), encoding="utf-8")
        self.id = d["id"]

    def visit(self, times=2):
        for _ in range(times):
            self.other.exchange.visit(self.other.lent())
        self.assertEqual(self.other.exchange.links["chez"].get("texte"), "")

    def notes(self, parc):
        with parc.state.memory.connect() as c:
            return {r["title"]: r["text"] for r in c.execute("SELECT title,text FROM notes")}

    def chats(self, parc):
        m = parc.state.memory
        return {c["title"]: [x["content"] for x in m.messages(c["id"])] for c in m.list_chats()}

    def talk(self, parc, question, answer, chat=None, meta=None, files=()):
        m = parc.state.memory
        chat = chat or m.new_chat()
        m.add_exchange(chat, question, answer, meta or {"model": "ia"}, files)
        return chat


PAGE = "Source : https://exemple.fr/moteur\nSite appris : exemple.fr\nThème : Moteurs\n\nLe rotor tourne."


class KnowledgeTests(ExchangeCase):
    def test_vider_un_pc_en_desinstallant_ne_vide_pas_les_autres(self):
        self.talk(self.main, "Garde-moi", "Oui.")
        self.visit()
        self.assertIn("Garde-moi", str(self.chats(self.other)))
        mesdonnees.purge_tables(self.other.exchange.file.parent / "atlas.sqlite3", {"discussions"})
        self.assertEqual(self.chats(self.other), {})
        self.other.exchange = echange.Exchange(self.other)          # Atlas réinstallé, avec le même lien
        self.visit()
        self.assertIn("Garde-moi", str(self.chats(self.main)))
        self.assertIn("Garde-moi", str(self.chats(self.other)))

    def test_dans_les_deux_sens_et_sans_doublon(self):
        a, b = self.main.state, self.other.state
        a.memory.add_note("Site exemple.fr : Moteur", PAGE, "web automatique")
        a.memory.add_note("Savoir-faire exemple.fr : Réglage", "Site appris : exemple.fr\nRègle le jeu.", "savoir-faire")
        a.lessons.add("Qu'est-ce qu'un stator ?", "La partie fixe.", source="chat", provider="x", model="y")
        b.evolution.experience.add("Couleur du fil de terre ?", "Vert et jaune.")
        b.personal.add("L'utilisateur bricole des moteurs.")
        self.talk(self.other, "Bonjour", "Salut")
        a.memory.add_note("Mon contrat", "Document à moi", "document")
        a.memory.add_note("Ma note", "Écrite par moi", "note")
        self.visit()
        both = {"Site exemple.fr : Moteur", "Savoir-faire exemple.fr : Réglage", "Leçon : Qu'est-ce qu'un stator ?", "Correction : Couleur du fil de terre ?"}
        self.assertEqual(set(self.notes(self.other)), both, "les documents et les notes de la personne ne partent pas")
        self.assertEqual(set(self.notes(self.main)), both | {"Mon contrat", "Ma note"})
        self.assertEqual(self.chats(self.main), {"Bonjour": ["Bonjour", "Salut"]})
        self.assertEqual([f["text"] for f in a.personal.list()], ["L'utilisateur bricole des moteurs."])
        self.assertEqual(len(a.evolution.experience.rows()), 1)
        self.assertEqual(b.lessons.list()["total"], 1)
        with b.memory.connect() as c:
            self.assertTrue(c.execute("SELECT 1 FROM pieces_fts WHERE pieces_fts MATCH 'rotor'").fetchone(), "la recherche du chat la trouve")
        with patch.object(appareil.Link, "call", autospec=True, side_effect=appareil.Link.call) as call:
            self.visit(1)
        self.assertEqual(call.call_count, 1, "rien de neuf : une seule question, sans liste")
        self.assertEqual(self.other.exchange.links["chez"]["recu"], {"page": 1, "fiche": 1, "lecon": 1})
        self.assertEqual(self.other.exchange.links["chez"]["donne"], {"correction": 1, "souvenir": 1, "chat": 1})

    def test_supprimé_ici_ne_revient_pas(self):
        m = self.main.state.memory
        n = m.add_note("Site exemple.fr : Moteur", PAGE, "web automatique")
        self.visit()
        copy = next(x["id"] for x in self.other.state.memory.list_notes())
        self.other.state.memory.delete_note(copy)
        self.visit()
        self.assertEqual(self.notes(self.other), {})
        self.assertEqual(len(self.notes(self.main)), 1, "une page supprimée ici reste sur l'autre PC")
        m.update_note(n, "Site exemple.fr : Moteur", PAGE + " Encore.")
        self.visit()
        self.assertEqual(self.notes(self.other), {}, "même changée ailleurs")

    def test_une_suppression_personnelle_passe_partout(self):
        a, b = self.main.state, self.other.state
        chat = self.talk(self.main, "Secret de famille", "Bien noté")
        fact = a.personal.add("L'utilisateur a un chien.")
        a.evolution.experience.add("Deux et deux ?", "Quatre.")
        self.visit()
        self.assertEqual((len(self.chats(self.other)), len(b.personal.list()), len(b.evolution.experience.rows())), (1, 1, 1))
        a.memory.delete_chat(chat)
        a.personal.delete(fact)
        b.evolution.experience.delete(b.evolution.experience.rows()[0]["key"])
        self.visit()
        self.assertEqual((self.chats(self.other), b.personal.list(), a.evolution.experience.rows(), self.notes(self.main)), ({}, [], [], {}))
        self.visit()
        self.assertEqual((self.chats(self.main), a.personal.list()), ({}, []))
        self.talk(self.main, "Nouvelle", "Oui")                         # même numéro que la discussion supprimée : c'en est bien une autre
        self.visit()
        self.assertEqual(self.chats(self.other), {"Nouvelle": ["Nouvelle", "Oui"]})

    def test_discussion_continuée_sur_l_autre_pc(self):
        a, b = self.main.state, self.other.state
        chat = self.talk(self.main, "Un", "1", files=[{"id": "f1", "name": "plan.png", "kind": "Image"}])
        self.visit()
        there = b.memory.list_chats()[0]["id"]
        self.assertEqual(b.memory.messages(there)[0]["metadata"], {"ailleurs": ["plan.png"], "chez": "fixe"}, "le fichier reste sur son PC, son nom suit")
        self.talk(self.other, "Deux", "2", there)
        self.visit()
        self.assertEqual(self.chats(self.main), {"Un": ["Un", "1", "Deux", "2"]})
        self.assertEqual(a.memory.messages(chat)[0]["metadata"]["files"][0]["id"], "f1", "le début garde ses fichiers ici")

    def test_continuée_des_deux_côtés_rien_n_est_perdu(self):
        chat = self.talk(self.main, "Un", "1")
        self.visit()
        self.talk(self.main, "Ici", "a", chat)
        time.sleep(0.02)
        self.talk(self.other, "Là-bas", "b", self.other.state.memory.list_chats()[0]["id"])
        self.visit(3)
        for parc in (self.main, self.other):
            self.assertEqual(self.chats(parc), {"Un": ["Un", "1", "Là-bas", "b"], "Un (suite sur ce PC)": ["Un", "1", "Ici", "a"]})

    def test_le_même_souvenir_des_deux_côtés(self):
        for parc in (self.main, self.other):
            parc.state.personal.add("L'utilisateur aime le bleu.")
        self.visit(3)
        for parc in (self.main, self.other):
            self.assertEqual(len(parc.state.personal.list()), 1)
        self.assertEqual(*[[u for u, r in p.exchange.scan().items() if not r["mort"]] for p in (self.main, self.other)])
        self.main.state.personal.delete(everything=True)
        self.visit()
        self.assertEqual(self.other.state.personal.list(), [])

    def test_éteint_ici_n_est_ni_envoyé_ni_remplacé(self):
        a, b = self.main.state, self.other.state
        fact = a.personal.add("L'utilisateur parle breton.")
        with a.memory.connect() as c:
            c.execute("UPDATE personal_facts SET off=1 WHERE id=?", (fact,))
        a.memory.add_note("Site exemple.fr : Moteur", PAGE, "web automatique")
        b.memory.muted = lambda title, text, kind: "exemple.fr" in text
        self.visit()
        self.assertEqual((b.personal.list(), self.notes(self.other)), ([], {}))

    def test_pendant_une_réponse_la_discussion_attend(self):
        self.talk(self.other, "Un", "1")
        with self.main.state.chat_lock:
            self.other.exchange.visit(self.other.lent())
            self.assertEqual(self.chats(self.main), {})
        self.visit()
        self.assertEqual(len(self.chats(self.main)), 1)

    def test_coupure_au_milieu(self):
        for k in range(6):
            self.main.state.memory.add_note(f"Page {k}", f"Source : https://exemple.fr/{k}\n" + "x" * 500, "web automatique")
        real, seen = appareil.Link.call, []

        def cut(link, path, data=None, *a, **k):
            seen.append(data["action"])
            if seen.count("prendre") == 3:
                raise ConnectionResetError()
            return real(link, path, data, *a, **k)
        with patch.object(echange, "BATCH", 900), patch.object(appareil.Link, "call", cut), patch.object(Join, "find", return_value=False):
            self.other.exchange.visit(self.other.lent())
        self.assertEqual(len(self.notes(self.other)), 2)
        self.assertIn("reprendra", self.other.exchange.links["chez"]["texte"])
        self.visit()
        self.assertEqual(len(self.notes(self.other)), 6)


class RightsTests(ExchangeCase):
    def fill(self):
        self.main.state.personal.add("L'utilisateur aime le bleu.")
        self.talk(self.main, "Un", "1")
        self.main.state.memory.add_note("Site exemple.fr : Moteur", PAGE, "web automatique")
        self.main.state.evolutive.store.set_meta("exercices_inventés", [{"matière": "calcul", "niveau": 1, "pourquoi": "essai", "name": "inv-calcul-1"}])
        self.addCleanup(tasks_data.INVENTED.pop, "inv-calcul-1", None)

    def known(self):
        return [r["name"] for r in inventer.known(self.other.state.evolutive.store)]

    def test_ancien_lien_ne_partage_pas_les_donnees_personnelles_par_defaut(self):
        self.main.remove(self.id)
        self.link()
        self.fill()
        self.assertEqual(self.main.exchange.level(self.id), (echange.NETS, echange.ALL))
        self.assertEqual(self.other.exchange.level("chez"), (echange.NETS, echange.ALL))
        self.visit()
        self.assertEqual((self.known(), self.notes(self.other), self.chats(self.other), self.other.state.personal.list()),
                         (["inv-calcul-1"], {}, {}, []))

    def test_prêt_éphémère(self):
        self.main.remove(self.id)
        self.link(end=time.time() + 600)
        self.fill()
        self.visit()
        self.assertEqual((self.known(), self.notes(self.other), self.chats(self.other), self.other.state.personal.list()), (["inv-calcul-1"], {}, {}, []))
        self.main.post("savoir", {"id": self.id, "niveau": 3})
        self.assertEqual(self.main.exchange.level(self.id), (1, 1), "même demandé, un prêt pour un temps n'a pas plus")

    def test_lien_collé_à_la_main(self):
        self.main.remove(self.id)
        self.link(pin="")
        self.fill()
        self.visit()
        self.assertEqual((self.known(), self.notes(self.other), self.chats(self.other)), (["inv-calcul-1"], {}, {}))

    def test_le_choix_le_plus_prudent_gagne(self):
        self.fill()
        self.main.post("savoir", {"id": self.id, "niveau": 0})
        self.visit()
        self.assertEqual((self.known(), self.notes(self.other)), ([], {}))
        self.main.post("savoir", {"id": self.id, "niveau": 3})
        self.other.post("savoir", {"id": "chez", "niveau": 2})
        self.visit()
        self.assertEqual((self.known(), len(self.notes(self.other)), self.chats(self.other)), (["inv-calcul-1"], 1, {}))
        link = appareil.Link(*[self.other.lent()[k] for k in ("hosts", "port", "fingerprint", "id", "token")])
        self.main.post("savoir", {"id": self.id, "niveau": 1})
        want = list(self.main.exchange.catalogue(3))
        self.assertEqual({i["genre"] for i in link.call("/savoir", {"action": "prendre", "niveau": 3, "ids": want})["elements"]}, {"exercice"}, "demander plus ne donne pas plus")
        with self.assertRaises(ValueError):
            self.main.post("savoir", {"id": self.id, "niveau": 7})

    def test_exercice_supprimé(self):
        self.fill()
        eteint.mark(self.other.state.evolutive.store, "exercice:inv-calcul-1", "effacé")
        self.visit()
        self.assertEqual(self.known(), [])

    def test_faux_éléments(self):
        x = self.main.exchange
        good = {"uid": echange.digest("page", "https://exemple.fr/moteur"), "genre": "page", "empreinte": echange.digest("T", PAGE), "date": time.time(), "title": "T", "text": PAGE}
        for bad in ({**good, "uid": "0" * 32}, {**good, "text": PAGE + "!"}, {**good, "genre": "scan"}, {**good, "date": "x"}, {k: v for k, v in good.items() if k != "text"}):
            self.assertFalse(x.take(bad, "salon"), bad)
        self.assertEqual(self.notes(self.main), {})
        self.assertFalse(x.take({"uid": "exercice:inv-calcul-999", "genre": "exercice", "exercice": {"matière": "calcul", "niveau": 999, "pourquoi": ""}}, "salon"))
        self.assertTrue(x.take(good, "salon"))
        self.main.state.memory.muted = None
        self.assertEqual(self.main.exchange.wanted({"a": "x", "b": ["chat"], "c": ["inconnu", "", 0, 0], "d": ["chat", "x", None, 0]}, 3), [])

    def test_atlas_trop_ancien(self):
        with patch.object(appareil.Link, "call", side_effect=ValueError("Action inconnue.")):
            self.other.exchange.visit(self.other.lent())
        self.assertIn("mets-le à jour", self.other.exchange.view()["liens"][0]["texte"])


class PauseTests(ExchangeCase):
    """Un PC désactivé garde sa place et sa liaison, mais ne travaille plus."""

    def test_désactiver_puis_réactiver(self):
        link = appareil.Link(*[self.other.lent()[k] for k in ("hosts", "port", "fingerprint", "id", "token")])
        beat = lambda: link.call("/battement", {"ia_pc": {"nom": "ia", "gb": 5}, "local": {}})
        self.main.device(self.id)["info"] = {"engine": True}
        beat()
        self.assertTrue(self.main.usable(self.id, "taches"))
        self.assertEqual(self.main.advisers(), [self.id])
        self.main.post("activer", {"id": self.id, "on": False})
        beat()
        row = next(d for d in self.main.view()["devices"] if d["id"] == self.id)
        self.assertEqual((row["state"], row["enabled"], row["online"]), ("désactivé", False, True))
        self.assertFalse(self.main.usable(self.id, "taches"))
        self.assertFalse(self.main.fits(self.id)({"kind": "reseau", "only": ""}))
        self.assertEqual(self.main.advisers(), [])
        again = Parc(self.main.state)
        self.assertFalse(again.device(self.id)["actif"], "le choix survit à un redémarrage")
        self.main.post("activer", {"id": self.id, "on": True})
        self.assertTrue(self.main.usable(self.id, "taches"))

    def test_mettre_en_pause_depuis_le_pc_qui_prête(self):
        with patch.object(Join, "command") as command, patch("atlas.ollama.bind_to_parent"):
            command.return_value.poll.return_value = None
            self.other.post("activer", {"id": "chez", "on": False})
            Join.resume(self.other)
            command.assert_not_called()
            self.assertFalse(self.other.view()["joined"]["enabled"])
            self.other.post("activer", {"id": "chez", "on": True})
            command.assert_called_once()
            Join.proc = None

    def test_nouvelle_adresse_retrouvée(self):
        c = self.other.lent()
        Join.adjust(self.other, hosts=["127.0.0.9"])
        self.other.bell._scan = lambda: setattr(self.other.bell, "found", [{"ip": "127.0.0.1", "fingerprint": c["fingerprint"]}])
        with patch.object(Join, "resume"):
            self.other.exchange.visit({**self.other.lent(), "port": 1})
        self.assertEqual(self.other.lent()["hosts"], ["127.0.0.1", "127.0.0.9"])
        self.visit()

    def test_experts_du_réseau_de_calcul(self):
        with tempfile.TemporaryDirectory() as d:
            net = cluster.Cluster(d)
            net.nodes = [{"key": "k", "name": "vieux", "url": "https://x:1", "fingerprint": "", "id": "i"}]
            net.enable("k", False)
            self.assertFalse(cluster.Cluster(d).list()[0]["enabled"])
            self.assertEqual(net.training_nodes(), [])
            net.parc = types.SimpleNamespace(advisers=lambda: ["a"], name=lambda i: "salon", live={"a": {"ia_pc": {"nom": "ia"}}}, advise=lambda i, s, q: "avis " + q)
            with patch.object(cluster, "call", side_effect=AssertionError("désactivée : rien ne part")), patch.object(net, "health", return_value=[]):
                self.assertEqual([(r["name"], r["answer"], r["ok"]) for r in net.consult("test")], [("salon", "avis test", True)])


@unittest.skipUnless(torch_available(), "PyTorch absent")
class NetworkTests(ExchangeCase):
    def setUp(self):
        super().setUp()
        for p in (self.main, self.other):
            p.exchange._torch = ("2", time.monotonic())

    def net(self, parc, steps, name="parité", dim=32, f="relu"):
        p = apprentissage.plan(tasks_data.get(name), [dim], 8, f, 0.003, 300, 1)
        dnge = DNGE(parc.state.evolutive.store, parc.state.evolutive.dir)
        model, spec, m = dnge.train(apprentissage.spec_of(p), tasks_data.get(name), steps=steps)
        from atlas.evolutive.dnge import exact_accuracy
        m["test_scellé"] = exact_accuracy(model, tasks_data.get(name)["sealed"])
        nid = dnge.save(model, spec, name, m, "usine")
        dnge.activate(nid, "essai")
        return m["test_scellé"]

    def active(self, parc, name="parité"):
        return DNGE(parc.state.evolutive.store, parc.state.evolutive.dir).active(name)

    def test_le_meilleur_réseau_gagne(self):
        good, bad = self.net(self.main, 1500), self.net(self.other, 5)
        self.assertGreater(good, bad)
        self.visit()
        self.assertEqual(len(self.other.exchange.nets), 1)
        self.other.exchange.study()
        now = self.active(self.other)
        self.assertEqual((now["origin"], json.loads(now["metrics"])["machines"], json.loads(now["metrics"])["test_scellé"]), ("autre PC", ["fixe"], good))
        self.assertEqual(self.other.exchange.links["chez"]["recu"], {"reseau": 1})
        self.visit()
        self.assertEqual((self.main.exchange.nets, self.other.exchange.nets), ([], []), "la même copie ne voyage plus")
        self.assertEqual(self.active(self.main)["origin"], "usine")

    def test_reseau_recu_ne_remplace_pas_activation_concurrente(self):
        self.net(self.main, 5)
        store = self.other.state.evolutive.store
        raw = self.main.exchange._networks()["parité"]["fichier"].read_bytes()
        original = DNGE.activate

        def concurrent(dnge, nid, reason, **kwargs):
            # L'utilisateur a éteint la matière après la vérification des poids.
            eteint.mark(store, "réseau:parité", "éteint")
            return original(dnge, nid, reason, **kwargs)

        with patch.object(DNGE, "activate", concurrent):
            verdict, kept = usine.receive(store, self.other.state.evolutive.dir, "parité", raw, {}, "", "fixe")
        self.assertFalse(kept)
        self.assertIn("candidat", verdict)
        self.assertIsNone(self.active(self.other))
        self.assertEqual(store.one("SELECT state FROM networks WHERE domain='parité'")["state"], "candidat")

    def test_reseau_recu_ne_remplace_pas_reseau_active_entretemps(self):
        self.net(self.main, 5)
        self.net(self.other, 5)
        store = self.other.state.evolutive.store
        # Faites accepter le candidat à l'examen initial, puis simulez une autre activation.
        raw = self.main.exchange._networks()["parité"]["fichier"].read_bytes()
        original = DNGE.activate
        before = self.active(self.other)
        store.execute("UPDATE networks SET metrics=json_set(metrics,'$.test_scellé',-1) WHERE id=?", (before["id"],))

        def concurrent(dnge, nid, reason, **kwargs):
            with store.connect() as c:
                c.execute("UPDATE networks SET state='archivé' WHERE id=?", (before["id"],))
            return original(dnge, nid, reason, **kwargs)

        with patch.object(DNGE, "activate", concurrent):
            verdict, kept = usine.receive(store, self.other.state.evolutive.dir, "parité", raw, {}, "", "fixe")
        self.assertFalse(kept)
        self.assertIn("candidat", verdict)
        self.assertIsNone(self.active(self.other))

    def test_note_mensongère(self):
        self.net(self.main, 5)
        good = self.net(self.other, 1500)
        with self.main.state.evolutive.store.connect() as c:
            c.execute("UPDATE networks SET metrics=json_set(metrics,'$.test_scellé',1.0)")
        self.visit()
        self.other.exchange.study()
        self.assertEqual(json.loads(self.active(self.other)["metrics"])["test_scellé"], good, "l'examen est refait ici")
        self.visit()
        self.assertEqual(self.other.exchange.nets, [], "déjà examiné, pas redemandé")

    def test_matière_éteinte(self):
        self.net(self.main, 5)
        eteint.mark(self.other.state.evolutive.store, "réseau:parité", "effacé")
        self.visit()
        self.assertEqual(self.other.exchange.nets, [])

    def test_fichier_abîmé(self):
        self.net(self.main, 5)
        store = self.main.state.evolutive.store
        raw = self.main.exchange._networks()["parité"]["fichier"].read_bytes()
        for bad in (raw[:-4], b"autre", raw[:13]):
            self.assertFalse(usine.receive(self.other.state.evolutive.store, self.other.state.evolutive.dir, "parité", bad, {}, "", "x")[1])
        verdict, kept = usine.receive(store, self.main.state.evolutive.dir, "addition", raw, {}, "", "x")
        self.assertIn("pas fait pour cet exercice", verdict)

    def test_agrandir_sans_oublier(self):
        self.net(self.main, 400)
        store = self.main.state.evolutive.store
        p, weights, _ = usine.dense_plan(store, "parité")
        task = tasks_data.get("parité")
        self.assertAlmostEqual(appareil.score(p, weights, task["sealed"]), json.loads(self.active(self.main)["metrics"])["test_scellé"], delta=0.01)
        q, wide = apprentissage.grow(p, weights, [16], random.Random(1))
        self.assertEqual((q["couches"], len(wide)), ([48], appareil.count(q)))
        self.assertAlmostEqual(appareil.score(q, wide, task["valid"]), appareil.score(p, weights, task["valid"]), delta=0.1)
        r, deep = apprentissage.deepen(p, weights)
        self.assertEqual(r["couches"], [32, 32])
        self.assertEqual(appareil.score(r, deep, task["valid"]), appareil.score(p, weights, task["valid"]))

    def test_un_agrandissement_complet(self):
        before = self.net(self.main, 150)
        self.main.config["bench"] = {"sha": 1}
        self.main.start()
        self.main.learning.launch("parité", "agrandir", 3)
        self.assertTrue(until(lambda: not self.main.learning.running, 90))
        self.assertEqual(self.main.learning.error, "")
        now = self.active(self.main)
        self.assertTrue(now["origin"].startswith("croissance : "), now["origin"])
        m = json.loads(now["metrics"])
        self.assertGreater(m["test_scellé"], before)
        self.assertGreater(m["neurones_ajoutés"], 0)
        self.assertIsNotNone(now["parent"])


if __name__ == "__main__":
    unittest.main()
