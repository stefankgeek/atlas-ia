import tempfile
import threading
import time
import types
import unittest
from pathlib import Path

from atlas import resources
from atlas.ollama import Engine
from atlas.skill_index import MODEL, Choices, Index, Net, fingerprint
from atlas.skill_select import Selector, meaning, query_words
from atlas.skills import Library

CONCEPTS = ["facture invoice billing devis", "chien dog chiot animal", "jardin garden plante potager"]


class FakeEngine:
    """Vecteurs de sens simulés : une dimension par sujet, quelle que soit la langue."""
    def __init__(self):
        self.calls, self.gate, self.fail = [], None, False
        self.download = {"active": False}

    def tags(self):
        return [MODEL + ":latest"]

    def embed(self, model, texts):
        if self.gate:
            self.gate.wait(5)
        if self.fail:
            raise RuntimeError("moteur arrêté")
        self.calls.append(list(texts))
        out = []
        for t in texts:
            v = [float(any(w in t.lower() for w in c.split())) for c in CONCEPTS]
            out.append([*v, 0.0 if any(v) else 1.0, 0.05])
        return out


def card(root, name, about, source="essai", kind="skill"):
    base = Path(root) / (kind + "s") / "_bibliotheque" / source
    f = base / name / "SKILL.md" if kind == "skill" else base / f"{name}.md"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(f'---\nname: "{name}"\ndescription: "{about}"\n---\n\nMéthode {name}.', encoding="utf-8")
    return f


def settle(index, seconds=10):
    end = time.time() + seconds
    while index.running and time.time() < end:
        time.sleep(0.01)
    return not index.running


class Base(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.engine = FakeEngine()

    def open(self, model=True):
        self.lib = Library(self.root)
        self.sel = Selector(self.root, self.lib, self.engine)
        if model:
            self.sel.config["embed_model"] = MODEL
        self.addCleanup(self.sel.index.close)
        return self.sel

    def names(self, text):
        return [s["name"] for s in self.sel.select(text)[1]]


class BulkTests(Base):
    def test_tout_selectionner_demande_annule_et_respecte_la_portee(self):
        for i in range(60):
            card(self.root, f"seo-{i}" if i < 25 else f"divers-{i}", f"Fiche importée numéro {i} pour essayer")
        lib = self.open().library
        lib.set_enabled("lib:skill:essai/seo-3", True)
        lib.set_enabled("lib:skill:essai/seo-4", False)
        r = lib.set_many("skill", "seo-", "lib", True)
        self.assertEqual((r["confirm"], r["count"], r["imported"]), (True, 24, 24))
        self.assertFalse(lib.enabled(lib._all()["lib:skill:essai/seo-9"]))                    # rien avant l'accord
        self.assertEqual(lib.set_many("skill", "seo-", "lib", True, confirm=True), {"changed": 24})
        page = lib.list("skill", "seo-", "lib", limit=10)
        self.assertEqual((page["total"], page["on"], page["undo"]), (25, 25, 24))
        self.assertFalse(lib.enabled(lib._all()["lib:skill:essai/divers-30"]))                # hors du filtre
        before = dict(lib.state["enabled"])
        self.assertTrue(before)
        lib.undo_many()
        self.assertEqual(lib.state["enabled"], {"lib:skill:essai/seo-3": True, "lib:skill:essai/seo-4": False})
        self.assertRaises(ValueError, lib.undo_many)
        agents = lib.counts()["agent"]["enabled"]
        lib.set_many("skill", "", "all", False)
        self.assertEqual((lib.counts()["skill"]["enabled"], lib.counts()["agent"]["enabled"]), (0, agents))
        self.assertEqual(self.sel.select("crée un jeu godot")[1], [])
        self.assertEqual(Library(self.root).counts()["skill"]["enabled"], 0)                  # gardé au redémarrage


class ChoiceTests(Base):
    def test_mots_du_dictionnaire(self):
        for word, key in (("referensement", "referencement"), ("securitee", "securite"), ("deploie", "deployer"), ("automatise", "automatiser")):
            self.assertEqual(meaning(word), key)
        self.assertEqual(meaning("ronronnent"), "")
        self.assertEqual([w for w, _ in query_words("j'ai mal à la tête")], ["mal"])

    def test_fiche_modifiee_a_longueur_egale(self):
        card(self.root, "fiche-a", "Handles kubernetes cluster work")
        self.open(model=False).library.set_enabled("lib:skill:essai/fiche-a", True)
        self.assertIn("fiche-a", self.names("installe kubernetes"))
        card(self.root, "fiche-a", "Handles woodworks cluster work.")
        self.lib.reload()
        self.assertNotIn("fiche-a", self.names("installe kubernetes"))

    def test_grande_bibliotheque_sans_doublon_ni_hasard(self):
        for i in range(200):
            card(self.root, f"outil-{i}", f"Handles topic{i} subject{i} for teams")
        for source in ("un", "deux", "trois"):
            card(self.root, "docker-pro", "Docker containers and images", source)
        card(self.root, "film-studio", "Plan a film with scenes and shots")
        lib = self.open(model=False).library
        lib.set_many("skill", "", "lib", True, confirm=True)
        self.assertEqual(self.names("déploie mon conteneur docker").count("docker-pro"), 1)
        self.assertNotIn("film-studio", self.names("quel réalisateur italien a tourné ce film célèbre"))
        self.assertEqual(self.names("Bonjour, comment ça va ?"), [])
        t = time.perf_counter()
        self.sel.select("déploie mon conteneur docker")
        self.assertLess(time.perf_counter() - t, 1)

    def test_avis_corrige_un_choix_et_se_contredit(self):
        card(self.root, "mes-devis", "Relit un devis et refait les calculs")
        card(self.root, "autre-devis", "Écrit un devis de peinture avec les prix")
        lib = self.open(model=False).library
        lib.set_many("skill", "devis", "lib", True, confirm=True)
        bad, good = "lib:skill:essai/autre-devis", "lib:skill:essai/mes-devis"
        self.assertIn("autre-devis", self.names("contrôle ce devis de peinture"))
        self.sel.vote("contrôle ce devis de peinture", bad, False)
        self.sel.vote("contrôle ce devis de peinture", good, True)
        self.assertEqual(self.names("contrôle ce devis de peinture")[0], "mes-devis")
        self.assertNotIn("autre-devis", self.names("contrôle le devis peinture stp"))
        self.assertIn("autre-devis", self.names("écris un devis avec les prix pour une toiture"))      # autre demande : rien ne change
        view = self.sel.preview("contrôle ce devis de peinture")
        self.assertEqual(view["skills"][0]["pourquoi"], "Ton avis sur une demande proche")
        self.assertIn(("autre-devis", False), [(x["name"], x["avis"]) for x in view["others"]])        # on peut revenir dessus
        lib.set_enabled(good, False)
        self.assertNotIn("mes-devis", self.names("contrôle ce devis de peinture"))                     # éteinte : jamais rallumée par un avis
        self.sel.vote("contrôle ce devis de peinture", bad, None)
        self.assertIn("autre-devis", self.names("contrôle ce devis de peinture"))
        again = Selector(self.root, lib)
        self.assertEqual(again.choices.record(good), {"bons": 1, "mauvais": 0, "choisie": 0})
        self.assertNotIn("contrôle ce devis", (self.root / "skills_choix.json").read_text(encoding="utf-8"))   # jamais la phrase entière
        self.assertRaises(ValueError, again.vote, "et alors ?", good, True)

    def test_ia_du_sens_jamais_dans_le_chat(self):
        items = [{"name": MODEL + ":latest", "size": 5e8}, {"name": "qwen3:4b", "size": 2.5e9}]
        self.assertEqual(resources.select_installed(items, {"ram": 16, "ram_free": 12, "gpu": [], "cpu": 8})[0], "qwen3:4b")
        self.assertRaises(ValueError, resources.select_installed, items[:1], {"ram": 16, "ram_free": 12, "gpu": [], "cpu": 8})


class NetTests(unittest.TestCase):
    def fill(self, useful):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        c = Choices(t.name)
        for i in range(80):
            ok = i % 2 == 0
            # Le classement d'origine propose tout ; la vraie différence est la part de la demande couverte, quand ``useful``.
            facts = [0.9, (0.9 if ok else 0.3) if useful else 0.5, 0.5, 0, 0, 0.5]
            c.data["examples"].append({"words": [f"mot{i}", f"sujet{i}"], "votes": {f"f{i}": {"ok": ok, "x": facts}}})
        c.train()
        return c

    def test_le_reseau_ne_sert_que_s_il_fait_mieux(self):
        c = self.fill(True)
        self.assertTrue(c.exam["active"], c.exam)
        self.assertGreater(c.exam["after"], c.exam["before"])
        good, bad = c.judge(["nouveau", "sujet"], [("x", [0.9, 0.9, 0.5, 0, 0, 0.5]), ("y", [0.9, 0.3, 0.5, 0, 0, 0.5])])
        self.assertGreater(good, 0.7)
        self.assertLess(bad, 0.3)
        self.assertFalse(self.fill(False).exam["active"])

    def test_trop_peu_d_avis(self):
        with tempfile.TemporaryDirectory() as t:
            c = Choices(t)
            c.vote(["devis", "peinture"], "a", True, [1, 1, 1, 0, 0, 1])
            self.assertIsNone(c.judge(["devis", "peinture"], [("a", [1, 1, 1, 0, 0, 1])]))
            self.assertFalse(c.status()["active"])
            (Path(t) / "skills_choix.json").write_text('{"examples": 3, "used": []}')
            self.assertEqual(Choices(t).data["examples"], [])


class IndexTests(Base):
    def cards(self, n=40):
        for i in range(n):
            card(self.root, f"outil-{i}", f"Handles topic{i} subject{i} for teams")
        card(self.root, "billing-pro", "Create an invoice for a customer")
        self.open()
        self.lib.set_many("skill", "", "lib", True, confirm=True)

    def test_sens_sans_mot_commun_et_mise_a_jour_partielle(self):
        self.cards()
        self.assertNotIn("billing-pro", self.names("mon toutou est un chien malade"))
        self.sel.index.start()
        self.assertTrue(settle(self.sel.index))
        state = self.sel.index.status()
        self.assertEqual((state["done"], state["errors"]), (state["total"], 0))
        self.assertIn("billing-pro", self.names("prépare un devis de toiture"))
        self.assertTrue((self.root / "skills_index.npz").is_file())
        self.engine.calls.clear()
        f = card(self.root, "outil-3", "Handles topic3 subject3 for teamz")                       # même longueur
        self.assertTrue(f.is_file())
        self.lib.reload()
        self.sel.index.start()
        settle(self.sel.index)
        self.assertEqual([len(c) for c in self.engine.calls], [1])
        self.assertEqual(Selector(self.root, self.lib, self.engine).index.missing(self.sel.index.cards(False)), self.sel.index.cards(False))   # sans modèle réglé, rien n'est relu
        again = self.open()
        self.assertEqual(again.index.missing(again.index.cards(False)), [])                       # relu du disque

    def test_fiches_eteintes_indexees_mais_jamais_choisies(self):
        self.cards()
        self.lib.set_enabled("lib:skill:essai/billing-pro", False)
        self.sel.index.start(disabled=True)
        settle(self.sel.index)
        self.assertIn("lib:skill:essai/billing-pro", self.sel.index.rows)
        self.assertNotIn("billing-pro", self.names("prépare un devis de toiture"))

    def test_pause_chat_arret_et_reprise(self):
        self.cards(100)
        index, busy = self.sel.index, threading.Event()
        index.busy = busy.is_set
        busy.set()
        index.start()
        time.sleep(0.2)
        self.assertEqual(self.engine.calls, [])
        self.assertIn("chat", index.message)
        index.paused = True
        busy.clear()
        time.sleep(0.5)
        self.assertEqual((self.engine.calls, index.message), ([], "En pause."))
        self.assertRaises(ValueError, index.start)
        index.halt()
        self.assertTrue(settle(index))
        self.assertEqual(index.info["built"], 0)
        index.power = types.SimpleNamespace(paused=False, rest=lambda s: 0)
        self.engine.gate = threading.Event()
        index.start()
        threading.Timer(0.2, index.halt).start()
        threading.Timer(0.3, self.engine.gate.set).start()
        self.assertTrue(settle(index))
        kept = len(index.rows)
        self.assertGreater(kept, 0)                                                              # le lot fini est gardé
        self.engine.calls.clear()
        index.start()
        settle(index)
        self.assertEqual(sum(map(len, self.engine.calls)), len(index.cards(False)) - kept)

    def test_moteur_en_panne_ou_fichier_abime(self):
        self.cards()
        self.engine.fail = True
        self.sel.index.start()
        settle(self.sel.index)
        self.assertIn("ne répond pas", self.sel.index.message)
        self.assertIn("billing-pro", self.names("create an invoice"))                            # les mots-clés suffisent
        (self.root / "skills_index.npz").write_bytes(b"PK\x03\x04coupe")
        self.assertEqual(self.open().index.load(), {})

    def test_ia_absente_proposee_puis_telechargee(self):
        self.open(model=False)
        done = []
        self.engine.tags = lambda: [MODEL + ":latest"] if done else []
        self.engine.ensure = lambda: None
        self.engine.launch = lambda job, text: done.append(job)
        self.assertEqual(self.sel.start_index()["need"], MODEL)
        self.assertEqual(done, [])
        self.sel.start_index(download=True)
        end = time.time() + 5
        while not self.sel.index.info["built"] and time.time() < end:
            time.sleep(0.02)
        self.assertEqual(done, [{"kind": "modele", "name": MODEL}])
        self.assertEqual(self.sel.config["embed_model"], MODEL)
        self.assertTrue(settle(self.sel.index))

    def test_nom_du_modele_avec_latest(self):
        class E(Engine):
            def __init__(self):
                pass

            def tags(self):
                return ["autre:latest"]
        self.assertRaisesRegex(Exception, "absent", E().embed, "nomic-embed-text", ["a"])

    def test_empreinte(self):
        a = {"name": "a", "description": "abc"}
        self.assertNotEqual(fingerprint(a), fingerprint({**a, "description": "abd"}))


if __name__ == "__main__":
    unittest.main()
