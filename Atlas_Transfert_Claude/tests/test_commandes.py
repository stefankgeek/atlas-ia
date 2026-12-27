"""v0.63.0 : travailler sur du code. Lecture par lignes, modifications contrôlées, commandes avec accord, avant et après, conversation."""
import json
import os
import sys
import time
import unittest
from unittest.mock import patch

from atlas import commandes
from atlas.agent_outils import Folder, ToolError, unified
from tests.test_agent import AgentBase, act

ALL = ("dossier", "ecriture", "commandes")
CALC = "def somme(a, b):\n    return a - b\n\n\ndef double(a):\n    return a * 2\n"
TEST = "import unittest\nfrom calcul import somme\n\n\nclass T(unittest.TestCase):\n    def test_somme(self):\n        self.assertEqual(somme(2, 3), 5)\n\n\nif __name__ == '__main__':\n    unittest.main()\n"


class Base(AgentBase):
    def setUp(self):
        super().setUp()
        (self.work / "calcul.py").write_text(CALC, encoding="utf-8")
        (self.work / "test_calcul.py").write_text(TEST, encoding="utf-8")
        self.folder = Folder(self.work, self.data / "garde")

    def read(self, name):
        return (self.work / name).read_text(encoding="utf-8")


class EditTests(Base):
    def test_lire_et_chercher(self):
        f = self.folder
        self.assertIn("    2|     return a - b", f.lines("calcul.py", 1, 3))
        self.assertIn("suite : debut=4", f.lines("calcul.py", 1, 3))
        with self.assertRaisesRegex(ToolError, "n'a que"):
            f.lines("calcul.py", 99)
        self.assertEqual(f.grep("somme(").splitlines()[0], "calcul.py:1: def somme(a, b):")
        self.assertEqual(len(f.grep("SOMME|double", fichiers="calcul.py").splitlines()), 2)
        self.assertIn("Aucune ligne trouvée", f.grep("introuvable"))
        # Une petite IA sépare aussi les fichiers par « | ».
        self.assertIn("calcul.py:1:", f.grep("somme(", fichiers="absent.py|calcul.py"))
        self.assertIn("calcul.py", f.list(motif="absent.py, calcul.py"))
        self.assertIn("Aucun fichier de code", f.grep("somme(", fichiers="absent.py"))
        self.assertIn("1-2: def somme", f.outline("calcul.py"))
        self.assertIn("test_calcul.py (12 lignes)", f.outline("."))
        self.assertEqual(f.list(motif="test_*.py").count("\n"), 0)

    def test_modifier_par_lignes(self):
        f = self.folder
        said = f.replace_lines("calcul.py", 2, 2, "    return a + b")
        self.assertIn("    2|     return a + b", said)
        self.assertNotIn("ATTENTION", said)
        f.replace_lines("calcul.py", 1, 0, "# en-tête")
        self.assertTrue(self.read("calcul.py").startswith("# en-tête\ndef somme(a, b):\n    return a + b\n"))
        f.replace_lines("calcul.py", 1, 1)
        self.assertEqual(self.read("calcul.py"), CALC.replace("a - b", "a + b"))
        for bad in ((0, 1), (3, 1), (1, 99), ("x", "y")):
            with self.subTest(bad), self.assertRaisesRegex(ToolError, "Lignes invalides"):
                f.replace_lines("calcul.py", *bad, "x")
        with self.assertRaisesRegex(ToolError, "sans les numéros"):
            f.replace_lines("calcul.py", 1, 1, "    1| def somme(a, b):")
        self.assertIn("ATTENTION", f.replace_lines("calcul.py", 1, 1, "def somme(a, b"))
        self.assertIn("ATTENTION", f.write("x.json", '{"a": }'))
        f.undo()
        self.assertEqual(self.read("calcul.py"), CALC)

    def test_fonction_retiree_par_erreur(self):
        """Une vraie IA a remplacé la ligne « def » par le corps de la fonction : le fichier restait lisible, sans la fonction."""
        said = self.folder.replace_lines("calcul.py", 1, 1, "X = 1\nif X:")
        self.assertIn("a retiré somme du fichier", said)
        self.assertIn("Lignes retirées :\n    1| def somme(a, b):", said)
        self.folder.undo()
        self.assertNotIn("a retiré", self.folder.replace_lines("calcul.py", 1, 1, "def addition(a, b):"))     # renommée
        self.assertNotIn("a retiré", self.folder.replace_lines("calcul.py", 1, 2))                              # effacée exprès

    def test_fins_de_ligne_gardees(self):
        p = self.work / "script.txt"
        p.write_bytes(b"\xef\xbb\xbfun\r\ndeux\r\ntrois\r\n")
        self.folder.replace("script.txt", "un\ndeux", "1\n2")
        self.assertEqual(p.read_bytes(), b"\xef\xbb\xbf1\r\n2\r\ntrois\r\n")
        self.folder.write("script.txt", "a\nb\n")
        self.assertEqual(p.read_bytes(), b"\xef\xbb\xbfa\r\nb\r\n")
        self.folder.write("neuf.bat", "@echo off\necho ok\n")
        self.assertEqual((self.work / "neuf.bat").read_bytes(), b"@echo off\r\necho ok\r\n")

    def test_git_protege(self):
        (self.work / ".git" / "hooks").mkdir(parents=True)
        (self.work / ".git" / "config").write_text("x", encoding="utf-8")
        for work in (lambda: self.folder.write(".git/hooks/pre-commit", "x"), lambda: self.folder.replace(".git/config", "x", "y"), lambda: self.folder.delete(".git"),
                     lambda: self.folder.move("a.txt", ".git/a.txt"), lambda: self.folder.mkdir(".git/x")):
            with self.assertRaisesRegex(ToolError, "Git"):
                work()

    def test_avant_apres(self):
        f = self.folder
        f.replace("calcul.py", "a - b", "a + b")
        f.replace("calcul.py", "a * 2", "2 * a")
        f.write("neuf.txt", "un\n")
        f.write("bref.txt", "x")
        f.delete("bref.txt")
        f.move("a.txt", "rang/a.txt")
        f.append("rang/a.txt", "payée")
        f.delete("b.txt")
        rows = {r["path"]: r for r in f.compare()}
        self.assertEqual({k: r["state"] for k, r in rows.items()}, {"calcul.py": "modifié", "neuf.txt": "nouveau", "rang/a.txt": "déplacé", "b.txt": "supprimé"})
        self.assertEqual(rows["calcul.py"]["before"].decode().replace("\r\n", "\n"), CALC)
        text, more, less = unified(rows["calcul.py"])
        self.assertEqual((more, less), (2, 2))
        self.assertIn("-    return a - b\n+    return a + b", text)
        self.assertEqual((rows["rang/a.txt"]["from"], rows["rang/a.txt"]["before"].decode()), ("a.txt", "Facture A : 10,50 €"))
        self.assertIn("neuf.txt : nouveau", f.diff())
        self.assertEqual(f.undo()["kept"], [])
        self.assertEqual(sorted(p.name for p in self.work.rglob("*")), ["a.txt", "b.txt", "calcul.py", "test_calcul.py"])


class CommandTests(Base):
    def resolve(self, text):
        return commandes.resolve(self.folder, text)

    def test_ce_qui_est_refuse(self):
        for text, why in {"python a.py && rm -rf /": "Une seule commande", "python a.py | more": "Une seule commande", "python a.py > x": "Une seule commande", "python a.py; ls": "Une seule commande",
                          "bash -c ls": "terminal complet", "C:\\Windows\\System32\\cmd.exe /c dir": "terminal complet", "powershell -c ls": "terminal complet", "shutdown /s": "système",
                          "REG.EXE delete x": "système", "pip install x": "Python est celui d'Atlas", "python -m pip install x": "Python est celui d'Atlas", "": "seule commande",
                          "python 'x": "Guillemet", "a\nb": "seule commande", "../dehors/x": "sort du dossier", "programme-qui-n-existe-pas": "pas installé"}.items():
            with self.subTest(text), self.assertRaisesRegex(ToolError, why):
                self.resolve(text)

    def test_arguments(self):
        self.assertEqual(self.resolve("python -m unittest test_calcul"), [commandes.own_python(), "-m", "unittest", "test_calcul"])
        self.assertEqual(self.resolve('python a.py "D:\\Mes Fichiers\\x"')[-1], "D:\\Mes Fichiers\\x")
        self.assertEqual(self.resolve("./calcul.py 1")[1:], [str(self.work / "calcul.py"), "1"])
        with patch("atlas.commandes.shutil.which", return_value="C:/node/npm.cmd"), self.assertRaisesRegex(ToolError, "caractères"):
            self.resolve('npm run "a&calc"')

    def test_les_secrets_ne_passent_pas(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "s1", "ATLAS_GITHUB_TOKEN": "s2", "MOT_PASSWORD": "s3", "UTILE": "oui"}):
            r = commandes.execute(self.resolve('python -c "import os;print(sorted(os.environ.items()))"'), self.work)
        self.assertEqual(r["code"], 0, r)
        self.assertIn("UTILE", r["log"])
        self.assertFalse([x for x in ("'s1'", "'s2'", "'s3'") if x in r["log"]])

    def test_trop_longue(self):
        (self.work / "lent.py").write_text("import subprocess,sys,time\np=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)'])\nprint(p.pid,flush=True)\ntime.sleep(60)\n", encoding="utf-8")
        start = time.time()
        r = commandes.execute(self.resolve("python lent.py"), self.work, timeout=3)
        self.assertTrue(r["late"])
        self.assertLess(time.time() - start, 30)
        import psutil
        time.sleep(0.5)
        child = int(r["log"].split()[0])
        self.assertFalse(psutil.pid_exists(child) and psutil.Process(child).status() != psutil.STATUS_ZOMBIE, "un programme est resté ouvert")

    def test_changements_d_une_commande_annules(self):
        (self.work / "gros").mkdir()
        (self.work / "gros" / "vieux.txt").write_text("v", encoding="utf-8")
        (self.work / "fait.py").write_text("import os,pathlib\npathlib.Path('a.txt').write_text('ecrase')\nos.remove('b.txt')\nos.makedirs('sortie/x')\npathlib.Path('sortie/x/n.txt').write_text('n')\n"
                                           "import shutil;shutil.rmtree('gros')\n", encoding="utf-8")
        r, changed = commandes.tracked(self.folder, lambda: commandes.execute(self.resolve("python fait.py"), self.work))
        self.assertEqual(r["code"], 0, r)
        for line in ("modifié : a.txt", "supprimé : b.txt", "créé : sortie/x/n.txt", "supprimé : gros/vieux.txt"):
            self.assertIn(line, changed)
        self.assertEqual(commandes.tracked(self.folder, lambda: 1), (1, ""))
        self.folder.forget()
        self.assertEqual(self.folder.undo()["kept"], [])
        self.assertEqual((self.read("a.txt"), self.read("gros/vieux.txt")), ("Facture A : 10,50 €", "v"))
        self.assertTrue((self.work / "b.txt").is_file() and not (self.work / "sortie").exists())


class ConversationTests(Base):
    def test_corriger_tester_puis_continuer(self):
        run = "python -m unittest test_calcul"
        a = self.agent(act("lire_lignes", chemin="calcul.py"), act("lancer_commande", commande=run), act("remplacer_lignes", chemin="calcul.py", debut=2, fin=2, contenu="    return a + b"),
                       act("lancer_commande", commande=run), act("voir_changements"), {"fini": True, "resume": "Somme corrigée."})
        rid = self.go(a, "Corrige la fonction somme", rights=ALL)
        d = self.until(a, rid, "accord", "echec")
        self.assertEqual((d["pending"]["kind"], d["pending"]["arguments"]["commande"]), ("accord", run), d["error"])
        a.reply(rid, d["pending"]["id"], True, always=True)
        d = self.until(a, rid, "termine", "echec")         # la même commande n'a pas redemandé
        self.assertEqual((d["state"], d["verified"]), ("termine", True), d["error"])
        results = [s["result"] for s in d["steps"]]
        self.assertIn("ÉCHEC (code 1)", results[1])
        self.assertIn("AssertionError", results[1])
        self.assertIn("Réussie (code 0)", results[3])
        self.assertIn("+    return a + b", results[4])
        self.assertEqual([(f["path"], f["more"], f["less"]) for f in a.diff(rid)["files"]], [("calcul.py", 1, 1)])

        self.engine.script = [act("remplacer_texte", chemin="calcul.py", ancien="a * 2", nouveau="a + a"), act("lancer_commande", commande="python -V"), {"fini": True, "resume": "Double changé."}]
        a.tell(rid, "Maintenant change aussi double")
        d = self.until(a, rid, "accord", "echec")          # une autre commande demande de nouveau
        self.assertEqual(d["pending"]["arguments"]["commande"], "python -V")
        self.assertIn("DEMANDE ACTUELLE, à faire maintenant :\nMaintenant change aussi double", self.engine.seen[-1][1])
        a.reply(rid, d["pending"]["id"], False, "pas utile")
        d = self.until(a, rid, "termine", "echec")
        self.assertEqual([t["who"] for t in d["talk"]], ["atlas", "toi", "atlas"])
        self.assertIn("a + a", self.read("calcul.py"))
        self.assertEqual(a.undo(rid)["undone"]["kept"], [])
        self.assertEqual(self.read("calcul.py"), CALC)
        with self.assertRaisesRegex(ValueError, "annulés"):
            a.tell(rid, "encore")

    def test_precision_pendant_le_travail(self):
        a = self.agent()

        def last(user):
            a.tell(rid, "Ajoute aussi un fichier note.txt")
            return {"fini": True, "resume": "ok"}
        self.engine.script = [act("lister"), last, act("ecrire_fichier", chemin="note.txt", contenu="n"), {"fini": True, "resume": "Tout est fait."}]
        with a.lock:
            rid = self.go(a, "Regarde ce dossier", rights=ALL)
        d = self.until(a, rid, "termine", "echec")
        self.assertEqual((d["state"], d["summary"]), ("termine", "Tout est fait."), d["error"])
        self.assertTrue((self.work / "note.txt").is_file())

    def test_sans_le_droit_ni_hors_du_dossier(self):
        a = self.agent(act("lancer_commande", commande="python -V"), {"fini": True, "resume": "x"})
        rid = self.go(a, rights=("dossier", "ecriture"))
        d = self.until(a, rid, "termine", "echec")
        self.assertIn("Outil inconnu ou non permis", d["steps"][0]["result"])
        self.assertNotIn("commandes", a.status()["defaults"])

    def test_reponse_coupee(self):
        """Une réponse trop longue ne fait plus échouer tout le travail."""
        a = self.agent("ceci n'est pas un objet", "encore", {"fini": True, "resume": "ok"})
        rid = self.go(a)
        d = self.until(a, rid, "termine", "echec")
        self.assertEqual(d["state"], "termine", d["error"])
        self.assertIn("plus petite", d["steps"][0]["result"])

    def test_conventions_du_projet(self):
        (self.work / "AGENTS.md").write_text("Toujours des noms en français.", encoding="utf-8")
        a = self.agent({"fini": True, "resume": "ok"})
        self.until(a, self.go(a), "termine", "echec")
        self.assertIn("CONVENTIONS DU PROJET (AGENTS.md)", self.engine.seen[0][1])
        self.assertIn("noms en français", self.engine.seen[0][1])


if __name__ == "__main__":
    unittest.main()
