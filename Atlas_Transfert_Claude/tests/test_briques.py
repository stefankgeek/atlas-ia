"""« Créations d'Atlas » (v0.63.0) : éteindre retire vraiment du fonctionnement, supprimer se rattrape, et rien ne revient tout seul."""
import json
import re
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas import briques, greffe, progres
from atlas.evolutive import eteint, inventer, tasks_data
from atlas.memory import Memory
from atlas.server import State

STATIC = Path(briques.__file__).parent / "static"
PAGE = "La station météo mesure la pression avec un capteur BME280 relié en I2C."


class Base(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.s = State(Path(self.t.name))
        self.b = self.s.briques
        self.evo = self.s.evolutive.store

    def tearDown(self):
        self.s.close()
        self.t.cleanup()

    def ids(self, kind):
        return [b["id"] for g in self.b.view()["groupes"] if g["id"] == kind for b in g["briques"]]

    def one(self, ident):
        return next(b for g in self.b.view()["groupes"] for b in g["briques"] if b["id"] == ident)

    def net(self, domain, state="actif"):
        folder = self.s.evolutive.dir / "evolutive" / "reseaux" / domain / "v0001"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "model.pt").write_bytes(b"x")
        return self.evo.execute("INSERT INTO networks(name,domain,hash,version,spec,params,state,metrics,path,parent,origin,created) VALUES('n',?,'h',1,'{\"couches\":[]}',10,?,'{\"test_scellé\":0.9}',?,NULL,'usine',1)",
                                (domain, state, str(folder)))


class NoteTests(Base):
    def learn(self, n=1, host="capteurs.fr"):
        return self.s.memory.learn_source({"url": f"https://{host}/p{n}", "title": f"Page {n}", "text": PAGE + f" Page numéro {n}."})

    def test_eteindre_une_source(self):
        self.learn(1)
        mine = self.s.memory.add_note("Ma note", PAGE)
        self.assertEqual(self.ids("notes"), ["notes:capteurs.fr"])                      # ma propre note n'est pas une création d'Atlas
        self.assertEqual(len(self.s.memory.retrieve("capteur pression BME280")), 2)
        self.b.set("notes:capteurs.fr", False)
        self.assertEqual([r["id"] for r in self.s.memory.retrieve("capteur pression BME280")], [mine])
        self.learn(2)                                                                   # une page lue après arrive éteinte
        self.assertEqual([r["id"] for r in self.s.memory.retrieve("capteur pression BME280")], [mine])
        self.assertIs(self.one("notes:capteurs.fr")["allumé"], False)
        self.b.set("notes:capteurs.fr", True)
        self.assertEqual(len(self.s.memory.retrieve("capteur pression BME280")), 3)

    def test_recherche_rapide_aussi(self):
        for i in range(260):                                                            # au-delà de 250 notes, la recherche passe par l'index
            self.learn(i)
        self.assertTrue(self.s.memory.retrieve("capteur pression BME280"))
        self.b.set("notes:capteurs.fr", False)
        self.assertEqual(self.s.memory.retrieve("capteur pression BME280"), [])

    def test_une_seule_note(self):
        self.learn(1), self.learn(2)
        a, b = self.b.inside("notes:capteurs.fr")["notes"]
        self.b.set(f"notes:#{a['id']}", False)
        self.assertEqual([r["id"] for r in self.s.memory.retrieve("capteur pression")], [b["id"]])
        self.assertIn("1 éteinte", self.one("notes:capteurs.fr")["détail"])
        with self.assertRaises(ValueError):                                             # une note de la personne ne passe pas par ici
            self.b.delete(f"notes:#{self.s.memory.add_note('Ma note', PAGE)}")

    def test_corbeille(self):
        self.learn(1), self.learn(2)
        a = self.b.inside("notes:capteurs.fr")["notes"][0]["id"]
        self.b.set(f"notes:#{a}", False)
        self.b.delete("notes:capteurs.fr")
        self.assertEqual(self.ids("notes"), [])
        self.assertEqual(self.s.memory.list_notes(), [])
        self.assertEqual(self.s.memory.retrieve("capteur pression"), [])
        n = self.b.view()["corbeille"][0]["n"]
        self.b.restore(n)
        self.assertEqual([x["allumé"] for x in self.b.inside("notes:capteurs.fr")["notes"] if x["id"] == a], [False])       # chacune revient comme elle était
        self.assertEqual(len(self.s.memory.retrieve("capteur pression")), 1)
        self.b.delete("notes:capteurs.fr")
        self.b.purge()
        with self.s.memory.connect() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM notes").fetchone()[0], 0)
        self.assertEqual([x["id"] for x in self.b.view()["écartées"]], ["notes:capteurs.fr"])
        self.learn(3)
        self.assertEqual(self.s.memory.retrieve("capteur pression"), [])
        self.b.allow("notes:capteurs.fr")
        self.learn(4)
        self.assertEqual(len(self.s.memory.retrieve("capteur pression")), 1)

    def test_lecon_eteinte_n_entraine_plus(self):
        from atlas.lessons import training_rows
        self.s.lessons.add("Quelle est la loi d'Ohm ?", "U = R x I", source="chat", provider="p", model="m")
        count = lambda: len(list(training_rows(c)))
        with self.s.memory.connect() as c:
            self.assertEqual(count(), 1)
        self.b.set("notes:lecons", False)
        with self.s.memory.connect() as c:
            self.assertEqual(count(), 0)

    def test_groupes(self):
        self.assertEqual(briques.group("Savoir-faire ifixit.com : Écran", "texte", "savoir-faire")[0], "ifixit.com")
        self.assertEqual(briques.group("x", "Source : https://www.ifixit.com/a\nSite appris : www.ifixit.com\n", "web automatique")[0], "ifixit.com")
        self.assertEqual(briques.group("Exploration : LED", "x", "web automatique")[0], "explorations")
        self.assertEqual(briques.group("x", "Source : http://[mauvais\n", "web automatique")[0], "autres")

    def test_ancienne_base(self):
        """Une base d'avant la v0.63.0 reçoit la colonne, sans perdre une note."""
        file = Path(self.t.name) / "vieille.sqlite3"
        c = sqlite3.connect(file)
        c.executescript("CREATE TABLE notes(id INTEGER PRIMARY KEY, title TEXT NOT NULL, text TEXT NOT NULL, kind TEXT NOT NULL, updated REAL NOT NULL);"
                        "INSERT INTO notes VALUES(1,'Avant','La pression du capteur','note',1);")
        c.close()
        self.assertEqual(Memory(file).list_notes()[0]["off"], 0)


class FactTests(Base):
    def test_souvenirs(self):
        p = self.s.personal
        p.add("Préfère les réponses courtes")
        fid = p.add("Possède une imprimante 3D", "auto")
        self.assertEqual(self.ids("souvenir"), [f"souvenir:{fid}"])
        self.b.set(f"souvenir:{fid}", False)
        self.assertNotIn("imprimante", p.context())
        self.assertIn("courtes", p.context())
        with self.assertRaises(ValueError):
            p.add("Possède une imprimante 3D", "auto")                                  # Atlas ne le rallume pas lui-même
        self.b.delete(f"souvenir:{fid}")
        self.assertEqual(len(p.list()), 1)
        self.b.purge()
        with self.assertRaises(ValueError):
            p.add("Possède une imprimante 3D", "auto")
        self.assertNotIn("écartés", p.settings())
        p.add("Possède une imprimante 3D")                                              # la personne, elle, peut le redire
        self.assertIn("imprimante", p.context())


class NetworkTests(Base):
    def test_reseau_eteint(self):
        nid = self.net("addition")
        self.b.set("reseau:addition", False)
        self.assertEqual(self.evo.one("SELECT state FROM networks WHERE id=?", (nid,))["state"], "éteint")
        self.assertNotIn("addition", tasks_data.names(self.evo))                        # ni entraîné, ni recréé, ni donné aux appareils
        self.assertNotIn("addition", self.s.parc.learning._names())
        self.assertEqual(progres.networks(self.evo), [])
        self.b.set("reseau:addition", True)
        self.assertEqual(self.evo.one("SELECT state FROM networks WHERE id=?", (nid,))["state"], "actif")
        self.assertIn("addition", tasks_data.names(self.evo))

    def test_fin_d_entrainement_pendant_l_arret(self):
        from atlas.evolutive.dnge import DNGE
        self.net("addition")
        late = self.net("addition", "candidat")
        self.b.set("reseau:addition", False)
        d = DNGE(self.evo, self.s.evolutive.dir)
        d.activate(late, "essai")
        self.assertIsNone(d.active("addition"))
        self.s.evolutive.restore_network(late)                                          # « Restaurer » dans DNGE est un choix de la personne
        self.assertEqual(d.active("addition")["id"], late)
        self.assertEqual(self.evo.one("SELECT COUNT(*) n FROM networks WHERE state IN ('actif','éteint')")["n"], 1)

    def test_supprimer_un_reseau(self):
        self.net("addition")
        folder = self.s.evolutive.dir / "evolutive" / "reseaux" / "addition" / "v0001"
        self.b.set("reseau:addition", False)
        self.b.delete("reseau:addition")
        self.assertTrue(folder.exists())
        self.b.restore(self.b.view()["corbeille"][0]["n"])
        self.assertIs(self.one("reseau:addition")["allumé"], False)                     # éteint avant, éteint après
        self.b.delete("reseau:addition")
        self.b.purge()
        self.assertFalse(folder.exists())
        self.assertNotIn("addition", tasks_data.names(self.evo))
        self.assertEqual(self.b.view()["écartées"][0]["id"], "reseau:addition")
        self.b.allow("reseau:addition")
        self.assertIn("addition", tasks_data.names(self.evo))

    def test_dossier_etranger_jamais_efface(self):
        nid = self.net("addition")
        other = Path(self.t.name) / "documents"
        other.mkdir()
        self.evo.execute("UPDATE networks SET path=? WHERE id=?", (str(other), nid))
        self.b.delete("reseau:addition")
        self.b.purge()
        self.assertTrue(other.exists())

    def test_reseau_des_machines(self):
        nid = self.net("machines")
        self.evo.set_meta("machines_table", {"réseau": nid, "table": {"a": {"reseau": {"0": 1}}, "b": {"reseau": {"0": 4}}}})
        with patch("atlas.evolutive.machines.effort", return_value=0):
            self.assertEqual(self.s.evolutive.handicap("b", "reseau", {}), 3)
            self.b.set("reseau:machines", False)
            self.assertEqual(self.s.evolutive.handicap("b", "reseau", {}), 0)
            self.b.set("reseau:machines", True)
            self.assertEqual(self.s.evolutive.handicap("b", "reseau", {}), 3)

    def test_exercice(self):
        name = inventer.invent(self.evo, lambda n: 0.1)["tâche"]
        self.net(name)
        self.assertTrue(self.b.needs("exercice:" + name)["besoins"])
        self.b.set("exercice:" + name, False)
        self.assertNotIn(name, tasks_data.names(self.evo))
        self.b.delete("exercice:" + name)
        self.b.purge()
        for _ in range(20):
            if not inventer.invent(self.evo, lambda n: 1.0):
                break
        self.assertEqual([r["name"] for r in inventer.known(self.evo)].count(name), 1)  # jamais réinventé
        self.assertNotIn(name, tasks_data.names(self.evo))
        self.b.allow("exercice:" + name)
        self.assertIn(name, tasks_data.names(self.evo))

    def test_reglage(self):
        self.evo.set_meta("réglage", {"appareil": "cpu", "threads": 2, "pas_par_seconde": 120.5, "ts": 1, "essais": [1, 2], "matériel": "x"})
        self.assertIn("120,5", self.one("reglage:entrainement")["détail"])
        self.b.set("reglage:entrainement", False)
        from atlas.evolutive import reglage
        self.assertFalse(reglage.due(self.evo))
        self.b.delete("reglage:entrainement")
        self.b.purge()
        self.assertFalse(reglage.due(self.evo))
        self.b.allow("reglage:entrainement")
        self.assertFalse(eteint.off(self.evo, "réglage"))


class OtherTests(Base):
    def test_reflexe(self):
        from atlas.reflexes import Net
        r = self.s.plus.reflexes
        net = Net(["a", "b"])
        net.b = [5.0, 0.0]
        r.nets[("sujet", 1)] = net
        r.state["tasks"]["sujet"].update(active=1, version=1)
        x = r.features("bonjour le monde")
        self.assertEqual(r.predict("sujet", x), "a")
        self.b.set("reflexe:sujet", False)
        self.assertIsNone(r.predict("sujet", x))
        r.add("sujet", x, "a", "b")
        self.assertEqual(r.data["sujet"], [])
        self.b.set("reflexe:sujet", True)
        self.assertEqual(r.predict("sujet", x), "a")
        self.b.delete("reflexe:sujet")
        self.assertEqual(self.ids("reflexe"), [])
        self.b.purge()
        self.assertEqual(r.state["tasks"]["sujet"]["active"], 0)
        self.assertEqual(self.b.view()["écartées"][0]["id"], "reflexe:sujet")

    def test_skill_et_agent(self):
        lib, make = self.s.skills, self.s.plus.creator
        body = "1. Lis la demande.\n2. Réponds avec soin et précision."
        lib.save({"kind": "skill", "name": "a-moi", "description": "Écrit par la personne elle-même.", "body": body})
        skill = make.add([{"kind": "skill", "name": "devis", "description": "Relit un devis et refait les calculs.", "body": body, "tests": [{"question": "Relis ce devis", "expect": ["total"]}]}])[0]
        agent = make.add([{"kind": "agent", "name": "comptable", "description": "Contrôle les comptes de la maison.", "body": body, "skills": [skill["id"]]}])[0]
        self.assertEqual(self.ids("skill"), ["skill:" + skill["id"]])                   # le skill de la personne n'est pas dans la liste
        self.assertIn("comptable", self.b.needs("skill:" + skill["id"])["besoins"][0])
        self.b.set("skill:" + skill["id"], False)
        self.assertNotIn(skill["id"], [i["id"] for i in lib.active("skill")])
        self.b.delete("skill:" + skill["id"])
        self.assertEqual(self.ids("skill"), [])
        self.b.restore(self.b.view()["corbeille"][0]["n"])
        self.assertIs(self.one("skill:" + skill["id"])["allumé"], False)
        self.assertTrue(self.s.evolver.read_tests("skill", "devis"))
        self.b.delete("agent:" + agent["id"])
        kept = Path(self.b.data["corbeille"][0]["gardé"]["copie"])
        self.assertTrue(kept.is_file())
        self.b.purge(self.b.view()["corbeille"][0]["n"])
        self.assertFalse(kept.exists())
        with self.assertRaises(ValueError):
            self.b.delete("skill:user:skill:a-moi")

    def test_reprise_refusee_si_le_nom_est_pris(self):
        body = "1. Lis la demande.\n2. Réponds avec soin et précision."
        row = {"kind": "skill", "name": "devis", "description": "Relit un devis et refait les calculs.", "body": body}
        self.s.plus.creator.add([row])
        self.b.delete("skill:user:skill:devis")
        self.s.skills.save(row)
        with self.assertRaises(ValueError):
            self.b.restore(1)
        self.assertEqual(len(self.b.view()["corbeille"]), 1)

    def version(self, rid, state="accepted"):
        e = self.s.evolution
        (e.jobs / rid / "adapter").mkdir(parents=True)
        for f in ("adapter_model.safetensors", "adapter_config.json"):
            (e.jobs / rid / "adapter" / f).write_text("{}")
        (e.jobs / rid / "report.json").write_text(json.dumps({"id": rid, "created": 5, "state": state, "base": "qwen3:14b", "method": "morceaux", "name": "atlas-dense:rev-" + rid[:8], "base_revision": "r",
                                                               "evaluation": {"decision": {"accepted": state == "accepted"}}}))

    def test_version_de_l_ia(self):
        e, a, b = self.s.evolution, "a" * 32, "b" * 32
        self.version(a), self.version(b, "rejected")
        with patch.object(e, "_ready"), patch.object(e.engine, "unload"), patch.object(e, "status", return_value={}), patch.object(greffe, "names", return_value={"atlas-dense:rev-aaaaaaaa", "qwen3:14b"}), patch.object(greffe, "remove") as gone:
            self.b.set("version:" + a, True)
            self.assertEqual(e.active, a)
            self.assertTrue(self.b.needs("version:" + a)["besoins"])
            self.assertIsNone(self.one("version:" + b)["allumé"])                       # refusée à l'examen : pas d'interrupteur
            self.b.delete("version:" + a)
            self.assertIsNone(e.active)
            self.assertNotIn(a, [r["id"] for r in e.revisions()])
            gone.assert_not_called()
            self.b.restore(1)
            self.assertIs(self.one("version:" + a)["allumé"], False)
            self.b.delete("version:" + a)
            self.b.purge()
            gone.assert_called_once_with("atlas-dense:rev-aaaaaaaa")                    # jamais l'IA d'origine
        self.assertFalse((e.root / "corbeille" / a).exists())

    def test_version_moteur_absent(self):
        self.version("a" * 32)
        self.b.delete("version:" + "a" * 32)
        with patch.object(greffe, "names", side_effect=OSError("refusé")), self.assertRaises(ValueError):
            self.b.purge()
        self.assertEqual(len(self.b.view()["corbeille"]), 1)                            # rien n'est perdu à moitié

    def test_programme_et_panne_d_une_source(self):
        row = {"id": "g1", "title": "Bouton", "at": 1, "goals": [], "files": ["a.js"], "tests": "", "version": "", "applied": True, "state": "applique"}
        with patch.object(self.s.plus.programme, "history", return_value=[row]):
            self.assertIsNone(self.one("programme:g1")["allumé"])
        with self.assertRaises(ValueError):
            self.b.delete("programme:g1")
        with patch.object(self.s.plus.programme, "history", side_effect=OSError("disque")):
            v = self.b.view()
        self.assertEqual([g["erreur"] for g in v["groupes"] if g["id"] == "programme"], ["disque"])

    def test_demandes_invalides(self):
        for bad in ("", "x", "reseau:", "reseau:inconnu", "skill:builtin:skill:security", "version:../..", "notes:rien", "souvenir:9"):
            with self.assertRaises(ValueError, msg=bad):
                self.b.delete(bad)
        with self.assertRaises(ValueError):
            self.b.post("purge", {})
        self.assertEqual(self.b.view()["corbeille"], [])

    def test_etat_garde_apres_redemarrage(self):
        self.b.mute("capteurs.fr", True)
        self.assertEqual(briques.Briques(self.s).data["muets"], ["capteurs.fr"])


class PageTests(unittest.TestCase):
    def test_page(self):
        html, js = ((STATIC / n).read_text(encoding="utf-8") for n in ("index.html", "creations.js"))
        for ident in set(re.findall(r'\$\("([\w-]+)"\)', js)):
            self.assertIn(f'id="{ident}"', html, ident)
        self.assertIn('data-info="creations"', html)
        self.assertNotIn("innerHTML", js)


if __name__ == "__main__":
    unittest.main()
