"""v0.63.0 : Atlas travaille sur une copie de son programme. Ici, un petit programme factice ; les vrais fichiers ne sont jamais touchés."""
import shutil
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from atlas import programme, updater
from atlas.programme import TO_DO, Programme, digest, listing, merge, transplant

CHECK = "import atlas.outil\nprint('ESSENTIEL OK')\n"
TEST = "import unittest\nfrom atlas.outil import double\n\n\nclass T(unittest.TestCase):\n    def test_double(self):\n        self.assertEqual(double(4), 8)\n"
TOOL = "# début\ndef double(n):\n    return n * 2\n\n\n# milieu\n\n\ndef triple(n):\n    return n * 3\n# fin\n"


class MergeTests(unittest.TestCase):
    def test_deux_evolutions(self):
        base = "a\nb\nc\nd\ne\nf\n"
        self.assertEqual(merge(base, base.replace("a", "A"), base.replace("e", "E")), "A\nb\nc\nd\nE\nf\n")
        self.assertEqual(merge(base, base.replace("c\n", ""), base + "g\n"), "a\nb\nd\ne\nf\ng\n")
        self.assertEqual(merge(base, base.replace("a", "A"), base.replace("a", "A").replace("f", "F")), "A\nb\nc\nd\ne\nF\n")
        self.assertIsNone(merge(base, base.replace("b", "1"), base.replace("b", "2")))
        self.assertIsNone(merge(base, base.replace("b\n", "b\nx\n"), base.replace("b\n", "b\ny\n")))

    def test_report_sans_ecraser(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "x.txt").write_bytes(b"moi")
            (root / "y.txt").write_bytes(b"y1")
            self.assertEqual(transplant(root, [("x.txt", b"base", b"autre"), ("y.txt", b"y1", None), ("n/z.txt", None, b"z")]), (["y.txt", "n/z.txt"], ["x.txt"]))
            self.assertEqual((root / "x.txt").read_bytes(), b"moi")
            self.assertTrue(not (root / "y.txt").exists() and (root / "n" / "z.txt").is_file())


class ProgrammeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.app, self.home, self.data = self.root / "app", self.root / "moi", self.root / "data"
        self.home.mkdir()
        for rel, text in {"atlas/__init__.py": '__version__="1.0.0"\n', "atlas/outil.py": TOOL, "atlas/verification.py": CHECK, "atlas/static/app.js": "let x=1;\n", "tests/__init__.py": "", "tests/test_outil.py": TEST,
                          "LISEZ.txt": "bonjour\n", ".env": "CLE=secrete\n", "_backups/vieux.zip": "x", ".venv/lib.py": "x", "atlas/__pycache__/a.pyc": "x"}.items():
            p = self.app / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        self.agent = SimpleNamespace(runs={})
        real = programme.check_folder
        for p in (patch("atlas.programme.check_folder", lambda path, data, app: real(path, data, home=self.home, app=app)), patch("atlas.updater.other_instances", lambda *a: []), patch("atlas.programme.webbrowser.open")):
            p.start()
            self.addCleanup(p.stop)
        self.p = Programme(self.data, self.agent, app=self.app)
        self.addCleanup(self.p.close)

    def create(self):
        view = self.p.create(self.home)
        return view["created"], Path(view["copies"][0]["path"])

    def row(self, cid):
        return next(c for c in self.p.view()["copies"] if c["id"] == cid)

    def controle(self, cid):
        self.p.test(cid)
        self.p.thread.join(60)
        self.assertEqual(self.p.job["error"], "")
        return self.row(cid)

    def edit(self, folder, old, new, rel="atlas/outil.py"):
        p = folder / rel
        text = p.read_text(encoding="utf-8")
        self.assertIn(old, text)
        p.write_text(text.replace(old, new), encoding="utf-8")

    def install(self, cid):
        self.p.install(cid, self.row(cid)["digest"])
        note = updater.apply_local(self.app, log=lambda *a: None)
        self.p = Programme(self.data, self.agent, app=self.app)          # Atlas redémarre
        return note

    def tool(self):
        return (self.app / "atlas" / "outil.py").read_text(encoding="utf-8")

    def test_la_copie_ne_prend_ni_cle_ni_donnees(self):
        cid, folder = self.create()
        self.assertEqual(sorted(listing(folder)), ["LISEZ.txt", "atlas/__init__.py", "atlas/outil.py", "atlas/static/app.js", "atlas/verification.py", "tests/__init__.py", "tests/test_outil.py"])
        self.assertFalse((folder / ".env").exists() or (folder / "_backups").exists())
        self.assertIn("copie de travail d'Atlas", self.p.guide(folder))
        self.assertEqual(self.p.guide(self.home), "")
        self.assertEqual(self.row(cid)["block"], "Aucun changement à installer.")
        self.assertTrue(self.p.create(self.home)["copies"][0]["path"].endswith(" 2"))

    def test_rien_ne_s_installe_sans_test_reussi(self):
        cid, folder = self.create()
        self.edit(folder, "n * 2", "n * 5")
        self.assertIn("Teste d'abord", self.row(cid)["block"])
        self.assertIn("ont échoué", self.controle(cid)["block"])
        self.assertIn("test_double", self.row(cid)["tested"]["text"])
        with self.assertRaisesRegex(ValueError, "échoué"):
            self.p.install(cid, self.row(cid)["digest"])
        self.edit(folder, "n * 5", "2 * n")
        self.assertEqual(self.controle(cid)["block"], "")
        old = self.row(cid)["digest"]
        self.edit(folder, "# milieu", "# changé après les tests")
        with self.assertRaisesRegex(ValueError, "Teste d'abord"):
            self.p.install(cid, old)
        with self.assertRaisesRegex(ValueError, "relis"):
            self.controle(cid)
            self.p.install(cid, old)
        self.assertEqual(updater.pending_local(self.app), {})
        self.assertEqual(self.tool(), TOOL)

    def test_une_copie_qui_ne_demarre_pas(self):
        cid, folder = self.create()
        self.edit(folder, "import atlas.outil", "print('GRAVE: Le programme est abîmé');raise SystemExit(1)", "atlas/verification.py")
        self.assertEqual(self.controle(cid)["tested"]["text"], "Le programme est abîmé.")

    def test_un_echec_deja_present_ne_compte_pas(self):
        (self.app / "tests" / "test_vieux.py").write_text("import unittest\nclass V(unittest.TestCase):\n    def test_v(self):\n        self.fail()\n", encoding="utf-8")
        cid, folder = self.create()
        self.edit(folder, "n * 2", "2 * n")
        r = self.controle(cid)
        self.assertTrue(r["tested"]["ok"], r["tested"])
        self.assertEqual(r["block"], "")

    def test_l_ecran_change_doit_etre_essaye(self):
        cid, folder = self.create()
        self.edit(folder, "let x=1", "let x=2", "atlas/static/app.js")
        self.assertIn("Essayer", self.controle(cid)["block"])
        (folder / "lancer.py").write_text("import sys,time,os\nprint('interface : http://127.0.0.1:4567/',os.environ['ATLAS_ESSAI'],flush=True)\ntime.sleep(60)\n", encoding="utf-8")
        self.controle(cid)
        view = self.p.trial(cid)
        self.assertEqual(view["trial"]["url"], "http://127.0.0.1:4567/")
        p, data = self.p.essai["process"], Path(self.p.essai["data"])
        self.assertEqual(self.row(cid)["block"], "")
        self.p.trial_stop()
        self.assertTrue(p.poll() is not None and not data.exists())

    def test_installer_puis_revenir_a_l_officielle(self):
        cid, folder = self.create()
        self.agent.runs = {"r": SimpleNamespace(data={"folder": str(folder), "created": time.time(), "state": "termine", "goal": "Écris le double autrement", "talk": [{"who": "toi", "text": "et ajoute un quadruple"}]})}
        self.edit(folder, "n * 2", "2 * n")
        (folder / "atlas" / "neuf.py").write_text("X = 1\n", encoding="utf-8")
        (folder / "LISEZ.txt").unlink()
        self.assertEqual(self.controle(cid)["block"], "")
        self.p.install(cid, self.row(cid)["digest"])
        self.assertEqual(self.tool(), TOOL)                                  # rien ne bouge tant qu'Atlas est ouvert
        view = self.p.view()
        self.assertEqual((view["changes"][0]["state"], view["changes"][0]["title"]), ("attente", "Écris le double autrement"))
        self.assertIn("attend déjà", view["copies"][0]["block"])
        self.assertEqual(updater.apply_local(self.app, log=lambda *a: None)["kind"], "perso")
        self.assertIn("2 * n", self.tool())
        self.assertTrue((self.app / "atlas" / "neuf.py").is_file() and not (self.app / "LISEZ.txt").exists())
        self.assertEqual((self.app / ".env").read_text(encoding="utf-8"), "CLE=secrete\n")
        self.assertIsNone(updater.apply_local(self.app))
        view = self.p.view()
        self.assertEqual((view["changes"][0]["state"], view["changes"][0]["files"], view["official"]), ("applique", ["LISEZ.txt", "atlas/neuf.py", "atlas/outil.py"], True))
        self.assertEqual((view["copies"][0]["count"], view["copies"][0]["outdated"]), (0, False))
        self.assertEqual({f["path"]: f["state"] for f in self.p.diff(view["changes"][0]["id"])["files"]}, {"LISEZ.txt": "supprimé", "atlas/neuf.py": "nouveau", "atlas/outil.py": "modifié"})
        self.p.official()
        self.assertEqual(updater.apply_local(self.app, log=lambda *a: None)["kind"], "officielle")
        self.assertEqual(self.tool(), TOOL)
        self.assertTrue((self.app / "LISEZ.txt").is_file() and not (self.app / "atlas" / "neuf.py").exists())
        view = self.p.view()
        self.assertEqual((view["changes"][0]["state"], view["official"], view["custom"]), ("retire", False, {}))

    def test_annuler_une_installation_preparee(self):
        cid, folder = self.create()
        self.edit(folder, "n * 2", "2 * n")
        self.controle(cid)
        self.p.install(cid, self.row(cid)["digest"])
        view = self.p.cancel_install()
        self.assertEqual((view["changes"], view["pending"]), ([], {}))
        self.assertIsNone(updater.apply_local(self.app))

    def test_echec_au_demarrage_ou_fichier_modifie(self):
        cid, folder = self.create()
        self.edit(folder, "n * 2", "2 * n")
        self.controle(cid)
        self.p.install(cid, self.row(cid)["digest"])
        with patch("atlas.updater.essential_check", return_value=("La copie ne démarre pas.", "")), self.assertRaisesRegex(updater.UpdateError, "Retour à la version"):
            updater.apply_local(self.app, log=lambda *a: None)
        self.assertEqual((self.tool(), updater.custom(self.app), updater.pending_local(self.app)), (TOOL, {}, {}))
        self.p.install(cid, self.row(cid)["digest"])
        with open(self.app / "_backups" / updater.LOCAL_ZIP, "ab") as f:
            f.write(b"x")
        with self.assertRaisesRegex(updater.UpdateError, "refusée"):
            updater.apply_local(self.app, log=lambda *a: None)
        self.assertEqual(self.tool(), TOOL)
        self.assertEqual(self.p.view()["changes"][0]["state"], "retire")

    def test_retirer_un_changement_et_garder_le_suivant(self):
        cid, folder = self.create()
        self.edit(folder, "n * 2", "2 * n")
        self.controle(cid)
        self.install(cid)
        self.edit(folder, "n * 3", "3 * n")
        self.assertEqual(self.controle(cid)["count"], 1)
        self.install(cid)
        second, first = self.p.history()
        self.assertEqual((second["state"], first["state"]), ("applique", "melange"))
        self.assertEqual([x["id"] for x in self.p.needs(first["id"])], [second["id"]])
        with patch.object(Path, "home", return_value=self.home):
            made = self.p.withdraw(first["id"])["created"]
        self.p.thread.join(60)
        self.assertEqual(self.row(made)["block"], "")
        self.install(made)
        self.assertIn("return n * 2", self.tool())
        self.assertIn("return 3 * n", self.tool())
        self.assertTrue(self.p.history()[0]["title"].startswith("Retirer : "))

    def test_mise_a_jour_officielle_puis_report(self):
        cid, folder = self.create()
        self.edit(folder, "n * 2", "2 * n")
        self.edit(self.app, "# fin", "# fin officielle")
        self.assertIn("copie neuve", self.row(cid)["block"])
        made = self.p.renew(cid)["created"]
        text = (Path(self.row(made)["path"]) / "atlas" / "outil.py").read_text(encoding="utf-8")
        self.assertTrue("2 * n" in text and "# fin officielle" in text)
        self.edit(self.app, "n * 2", "n + n")
        made = self.p.renew(made)["created"]                              # mêmes lignes : Atlas ne choisit pas
        folder = Path(self.row(made)["path"])
        self.assertIn("+    return 2 * n", (folder / TO_DO).read_text(encoding="utf-8"))
        self.assertIn(TO_DO, self.row(made)["block"])
        (folder / TO_DO).unlink()
        self.edit(folder, "n + n", "2 * n")
        self.assertIn("Teste d'abord", self.row(made)["block"])

    def test_oublier(self):
        cid, folder = self.create()
        self.assertEqual(self.p.forget(cid)["copies"], [])
        self.assertTrue(folder.is_dir())                                   # le dossier reste à la personne

    def test_occupee(self):
        cid, folder = self.create()
        self.agent.runs = {"r": SimpleNamespace(data={"folder": str(folder), "state": "en_cours"})}
        for work in (self.p.test, self.p.trial, self.p.renew, self.p.forget):
            with self.assertRaisesRegex(ValueError, "travaille dans cette copie"):
                work(cid)

    def repair(self, **end):
        """Une correction lancée, puis la fin du travail de l'agent."""
        asked = []

        def start(goal, folder, rights, source=""):
            asked.append(goal)
            run = SimpleNamespace(data={"id": f"r{len(self.agent.runs)}", "folder": folder, "state": "en_cours", "error": "", "summary": ""})
            self.agent.runs[run.data["id"]] = run
            return run.data
        self.agent.start = start
        with patch.object(self.p, "_place", lambda folder: self.home / f"copie{len(self.p.data['copies'])}"):
            view = self.p.repair("err1", "Page : KeyError", "outil.py:3")
        return view, self.agent.runs[view["run"]], Path(view["copies"][0]["path"]), asked[0]

    def finish(self, run, **data):
        run.data.update(state="termine", summary="cause corrigée", **data)
        self.p.on_run(run.data, "fin", True)
        if self.p.thread:
            self.p.thread.join(60)
        return self.p.view()["repairs"][0]

    def test_une_panne_devient_une_correction_testee(self):
        view, run, folder, goal = self.repair()
        self.assertIn("outil.py:3", goal)
        self.assertEqual(view["repairs"][0]["state"], "travail")
        with self.assertRaisesRegex(ValueError, "déjà en cours"):
            self.p.repair("err2", "x", "y")
        self.edit(folder, "# milieu", "# mieux")
        self.assertEqual(self.finish(run)["state"], "prête")
        self.assertIn("# milieu", self.tool())                              # le programme en service n'a pas bougé
        self.assertFalse(self.p.view()["pending"])

    def test_une_correction_ratee_est_racontee_a_la_suivante(self):
        _, run, folder, _ = self.repair()
        self.edit(folder, "n * 2", "n * 9")
        self.assertEqual(self.finish(run)["state"], "ratée")
        _, run, folder, goal = self.repair()
        self.assertIn("Essais précédents", goal)
        self.assertIn("Aucun changement", self.finish(run)["said"])

    def test_une_correction_arretee_ne_bloque_pas_la_suite(self):
        _, run, _, _ = self.repair()
        run.data["state"] = "arrete"
        self.assertEqual(self.p.view()["repairs"][0]["state"], "ratée")
        self.repair()

    def test_sans_agent_la_copie_ne_reste_pas(self):
        def refuse(*a, **k):
            raise ValueError("Trop de travaux")
        self.agent.start = refuse
        with patch.object(self.p, "_place", lambda folder: self.home / "copie"), self.assertRaisesRegex(ValueError, "Trop de travaux"):
            self.p.repair("err1", "x", "y")
        self.assertEqual((self.p.view()["copies"], (self.home / "copie").exists()), ([], False))

    def test_tests_rates_atlas_corrige_deux_fois(self):
        told = []
        _, run, folder, _ = self.repair()

        def tell(rid, text):
            told.append(text)
            run.data["state"] = "en_cours"
        self.agent.tell = tell
        self.edit(folder, "n * 2", "n * 9")
        states = [self.finish(run)["state"] for _ in range(3)]
        self.assertEqual((states, len(told)), (["travail", "travail", "ratée"], 2))
        self.assertIn("tests complets", told[0])

    def test_changement_demande_dans_la_discussion(self):
        self.repair()                                           # prépare le faux agent
        self.agent.runs["r0"].data["state"] = "arrete"
        with patch.object(self.p, "_place", lambda folder: self.home / "autre"):
            view = self.p.evolve("Ajoute un bouton pour effacer la question")
        self.assertEqual((view["repairs"][0]["title"], view["repairs"][0]["error"]), ("Ajoute un bouton pour effacer la question", ""))
        with self.assertRaises(ValueError):
            self.p.evolve("x")

    def test_report_apres_une_mise_a_jour(self):
        cid, folder = self.create()
        self.edit(folder, "# milieu", "# mieux")
        self.p.test(cid)
        self.p.thread.join(60)
        view = self.p.view()["copies"][0]
        self.p.install(cid, view["digest"])
        old = (self.app / "atlas" / "outil.py").read_bytes()
        (self.app / "atlas" / "outil.py").write_bytes((folder / "atlas" / "outil.py").read_bytes())
        programme.updater.drop_local(self.app)
        self.assertEqual(self.p.history()[0]["state"], "applique")
        self.assertIsNone(self.p.recover())                     # toujours en service : rien à reporter
        (self.app / "atlas" / "outil.py").write_bytes(old)      # la mise à jour remet le fichier officiel
        with patch("atlas.programme.__version__", "9.9"), patch.object(self.p, "_place", lambda f: self.home / "report"):
            new = self.p.recover()
            self.p.thread.join(60)
            self.assertIsNone(self.p.recover())                 # une seule fois
        self.assertIn("# mieux", (self.home / "report" / "atlas" / "outil.py").read_text(encoding="utf-8"))
        self.assertTrue(self.p.get(new)["tested"]["ok"])
        self.assertIn("# milieu", self.tool())                  # rien n'est installé

    def test_un_changement_retire_n_est_pas_reporte(self):
        self.p.data["changes"] = [{"id": "a" * 12, "title": "t", "at": 1, "version": "1", "goals": [], "files": [], "tests": "", "applied": True, "seen": programme.__version__}]
        with patch.object(self.p, "_state", lambda *a: "retire"):
            self.p.history()
            with patch("atlas.programme.__version__", "9.9"):
                self.assertIsNone(self.p.recover())

    def test_outil_de_l_agent(self):
        from atlas.agent_outils import Folder, ToolError
        cid, folder = self.create()
        run = SimpleNamespace(data={"folder": str(folder), "allowed": []}, cleanup=[], check=lambda: None)
        self.agent._folder = lambda r: Folder(folder, self.data / "garde", [])
        self.assertEqual(self.p.tools(run, {"dossier"}), [])
        self.assertEqual(self.p.tools(SimpleNamespace(data={"folder": str(self.home)}), {"commandes"}), [])
        tool = self.p.tools(run, {"commandes"})[0]
        self.assertIn("tes droits", tool.why({}))
        run.data["allowed"].append(tool.key({}))
        self.assertEqual(tool.why({}), "")
        self.edit(folder, "n * 2", "n * 5")
        self.assertIn("ÉCHEC (code 1)", tool.run())
        self.edit(folder, "n * 5", "n * 2")
        self.assertIn("Réussie", tool.run(tests="test_outil"))
        with self.assertRaisesRegex(ToolError, "Test inconnu"):
            tool.run(tests="os.system")
        names = {t.name for t in self.p.tools(run, {"commandes"})}
        self.assertEqual(names, {"tester_atlas"})                          # aucun outil pour installer


if __name__ == "__main__":
    unittest.main()
