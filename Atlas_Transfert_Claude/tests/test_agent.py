"""v0.36.0 : mode agent. Un faux moteur joue des réponses écrites à l'avance ; le dossier, les fichiers et les sauvegardes sont vrais."""
import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas.agent import Agent
from atlas.agent_outils import Folder, ToolError, Web, check_folder, sensitive
from atlas.background import EngineShare
from atlas.memory import Memory
from atlas.methodes import Methods


def act(tool, **arguments):
    return {"etape": 1, "pensee": "x", "outil": tool, "arguments": arguments}


class FakeEngine:
    """Joue ``script`` dans l'ordre. Le plan et le contrôle ont leurs propres réponses."""

    def __init__(self, script=(), check=({"ok": True},)):
        self.script, self.checks, self.seen, self.cancel_event = list(script), list(check), [], threading.Event()

    def resolve(self, name, *a):
        return "faux:8b", 16384, 2048, {}

    def chat(self, model, messages, **kw):
        system, user = messages[0]["content"], messages[1]["content"]
        self.seen.append((system, user))
        if system.startswith("Tu prépares le plan"):
            return json.dumps({"etapes": ["Lire", "Écrire"], "question": ""})
        if system.startswith("Tu contrôles"):
            return json.dumps(self.checks.pop(0) if len(self.checks) > 1 else self.checks[0])
        if not self.script:
            return json.dumps({"fini": True, "resume": "ok"})
        step = self.script.pop(0)
        return json.dumps(step(user) if callable(step) else step)


class Connectors:
    def active(self):
        return False


class AgentBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.data, self.work = self.root / "data", self.root / "moi" / "factures"
        self.data.mkdir()
        self.work.mkdir(parents=True)
        (self.work / "a.txt").write_text("Facture A : 10,50 €", encoding="utf-8")
        (self.work / "b.txt").write_text("Facture B : 4,50 €", encoding="utf-8")
        self.notices = []
        self.agents = []
        # Sur Windows, le dossier temporaire est dans AppData, que l'agent refuse avec raison : le test a son propre dossier personnel.
        home = patch("atlas.agent.check_folder", lambda path, data: check_folder(path, data, home=self.root / "moi"))
        home.start()
        self.addCleanup(home.stop)

    def tearDown(self):
        for a in self.agents:
            a.close()
        self.tmp.cleanup()

    def agent(self, *script, **kw):
        self.engine = FakeEngine(script, **kw)
        share = EngineShare(self.engine, threading.Lock())
        a = Agent(self.data, share, Memory(self.data / "m.db"), Connectors(), lambda lang, code: {"ok": True, "log": "42"}, Methods(self.data),
                  notify=lambda *x, **k: self.notices.append((x, k)))
        self.agents.append(a)
        return a

    def until(self, agent, rid, *states, timeout=15):
        end = time.time() + timeout
        while time.time() < end:
            d = agent.runs[rid].data
            if d["state"] in states and (d["state"] != "accord" or d["pending"]):
                if d["state"] != "accord":
                    agent.runs[rid].thread.join(5)
                return d
            time.sleep(0.01)
        self.fail(f"état {agent.runs[rid].data['state']} au lieu de {states} : {agent.runs[rid].data['error']}")

    def go(self, agent, goal="Range ces factures et fais un tableau", **kw):
        return agent.start(goal, str(self.work), plan=False, **kw)["id"]


class LoopTests(AgentBase):
    def test_travail_complet_puis_annulation(self):
        a = self.agent(act("lister"), act("lire_fichier", chemin="a.txt"), act("ajouter_texte", chemin="t.csv", texte="Facture;Total\nA;10.5\nB;4.5"),
                       act("calculer", calcul="10.5+4.5"), act("convertir", source="t.csv", destination="tableau.xlsx"), act("supprimer", chemin="t.csv"),
                       act("deplacer", source="a.txt", destination="2026/a.txt"), {"fini": True, "resume": "Tableau fait."})
        rid = self.go(a)
        d = self.until(a, rid, "termine", "echec")
        self.assertEqual((d["state"], d["summary"], d["verified"]), ("termine", "Tableau fait.", True), d["error"])
        self.assertEqual([s["state"] for s in d["steps"]], ["faite"] * 7)
        self.assertEqual(d["steps"][3]["result"], "15.0")
        import openpyxl
        sheet = openpyxl.load_workbook(self.work / "tableau.xlsx").active
        self.assertEqual([[c.value for c in r] for r in sheet.iter_rows()], [["Facture", "Total"], ["A", 10.5], ["B", 4.5]])
        self.assertTrue((self.work / "2026" / "a.txt").is_file() and not (self.work / "t.csv").exists())
        self.assertEqual(self.notices[-1][0][0], "Travail terminé")
        r = a.undo(rid)
        self.assertEqual(r["undone"]["kept"], [])
        self.assertEqual(sorted(p.name for p in self.work.rglob("*")), ["a.txt", "b.txt"])
        self.assertEqual((self.work / "a.txt").read_text(encoding="utf-8"), "Facture A : 10,50 €")

    def test_documents_et_archives(self):
        a = self.agent(act("ecrire_fichier", chemin="rapport.pdf", contenu="# Rapport\n\nTotal : 15 €"), act("ecrire_fichier", chemin="vieux.doc", contenu="x"),
                       act("compresser", source=".", destination="tout.zip"), act("extraire", source="tout.zip", destination="copie"),
                       act("extraire", source="tout.zip", destination="copie"), act("compresser", source="a.txt", destination="a.rar"))
        rid = self.go(a)
        d = self.until(a, rid, "termine", "echec")
        self.assertEqual([s["state"] for s in d["steps"]], ["faite", "erreur", "faite", "faite", "faite", "erreur"], d["steps"])
        self.assertTrue((self.work / "rapport.pdf").read_bytes().startswith(b"%PDF"))
        self.assertIn("vieux.docx", d["steps"][1]["result"])
        self.assertEqual((self.work / "copie" / "a.txt").read_text(encoding="utf-8"), "Facture A : 10,50 €")
        self.assertIn("Laissés de côté", d["steps"][4]["result"])
        self.assertEqual(a.undo(rid)["undone"]["kept"], [])
        self.assertEqual(sorted(p.name for p in self.work.rglob("*")), ["a.txt", "b.txt"])

    def test_archive_piegee_ou_protegee(self):
        import zipfile
        with zipfile.ZipFile(self.work / "piege.zip", "w") as z:
            z.writestr("../../dehors.txt", "x")
            z.writestr("bon.txt", "y")
        f = Folder(self.work, self.data / "garde")
        f.unpack("piege.zip", "sorti")
        self.assertEqual(sorted(p.name for p in (self.work / "sorti").iterdir()), ["bon.txt", "dehors.txt"])
        self.assertFalse((self.root / "dehors.txt").exists() or (self.root / "moi" / "dehors.txt").exists())
        from atlas.archives import PasswordNeeded
        with patch("atlas.archives.read_archive", side_effect=PasswordNeeded("protégé")), self.assertRaisesRegex(ToolError, "mot de passe"):
            f.unpack("piege.zip", "autre")

    def test_annuler_garde_ce_que_la_personne_a_change(self):
        a = self.agent(act("ecrire_fichier", chemin="a.txt", contenu="agent"), act("ecrire_fichier", chemin="b.txt", contenu="agent"))
        rid = self.go(a)
        self.until(a, rid, "termine")
        (self.work / "a.txt").write_text("retouché par moi", encoding="utf-8")
        self.assertEqual(a.undo(rid)["undone"]["kept"], ["a.txt"])
        self.assertEqual((self.work / "a.txt").read_text(encoding="utf-8"), "retouché par moi")
        self.assertIn("Facture B", (self.work / "b.txt").read_text(encoding="utf-8"))

    def test_plan_a_valider_et_a_corriger(self):
        a = self.agent()
        rid = a.start("Range ces factures", str(self.work))["id"]
        d = self.until(a, rid, "accord")
        self.assertEqual((d["pending"]["kind"], d["pending"]["plan"]), ("plan", ["Lire", "Écrire"]))
        a.reply(rid, d["pending"]["id"], True, plan="Une seule étape")
        self.assertEqual(self.until(a, rid, "termine")["plan"], ["Une seule étape"])
        rid = a.start("Range ces factures", str(self.work))["id"]
        a.reply(rid, self.until(a, rid, "accord")["pending"]["id"], False)
        self.assertEqual(self.until(a, rid, "arrete")["steps"], [])

    def test_question_puis_reponse_visible(self):
        a = self.agent({"question": "Quelle année ?"}, lambda user: {"fini": True, "resume": "2026" if "2026" in user.split("JOURNAL")[1] else "perdu"})
        rid = self.go(a)
        p = self.until(a, rid, "accord")["pending"]
        with self.assertRaises(ValueError):
            a.reply(rid, p["id"], True, "")
        a.reply(rid, p["id"], True, "2026")
        self.assertEqual(self.until(a, rid, "termine")["summary"], "2026")
        with self.assertRaises(ValueError):
            a.reply(rid, p["id"], True, "encore")

    def test_accord_pour_ecrire(self):
        a = self.agent(act("supprimer", chemin="a.txt"), act("supprimer", chemin="b.txt"))
        a.configure({"ask_write": True})
        rid = self.go(a)
        a.reply(rid, self.until(a, rid, "accord")["pending"]["id"], False, "garde-le")
        while a.runs[rid].data["pending"] is None or len(a.runs[rid].data["steps"]) < 1:
            time.sleep(0.01)
        a.reply(rid, a.runs[rid].data["pending"]["id"], True)
        d = self.until(a, rid, "termine")
        self.assertEqual([s["state"] for s in d["steps"]], ["refusee", "faite"])
        self.assertIn("garde-le", d["steps"][0]["result"])
        self.assertTrue((self.work / "a.txt").exists() and not (self.work / "b.txt").exists())

    def test_droits(self):
        a = self.agent(act("ecrire_fichier", chemin="x.txt", contenu="non"), act("chercher_web", requete="x"))
        rid = self.go(a, rights=["dossier"])
        d = self.until(a, rid, "termine")
        self.assertTrue(all("non permis" in s["result"] for s in d["steps"]))
        self.assertFalse((self.work / "x.txt").exists())
        self.assertNotIn("ecrire_fichier", self.engine.seen[1][0])

    def test_controle_renvoie_au_travail(self):
        a = self.agent({"fini": True, "resume": "fini ?"}, act("lister"), {"fini": True, "resume": "cette fois oui"}, check=({"ok": False, "manque": "le tableau"}, {"ok": True}))
        d = self.until(a, self.go(a), "termine")
        self.assertEqual((d["summary"], d["verified"]), ("cette fois oui", True))
        self.assertIn("le tableau", d["steps"][0]["result"])

    def test_controle_jamais_satisfait_est_annonce(self):
        a = self.agent(check=({"ok": False, "manque": "tout"},))
        self.assertIs(self.until(a, self.go(a), "termine")["verified"], False)

    def test_modele_perdu(self):
        a = self.agent(*[act("lister")] * 20)
        d = self.until(a, self.go(a), "echec")
        self.assertIn("n'arrive plus", d["error"])
        a = self.agent(*[{"n'importe": "quoi"}] * 20)
        self.assertLess(len(self.until(a, self.go(a), "echec")["steps"]), 8)

    def test_arret_immediat(self):
        a = self.agent(*[lambda u: time.sleep(0.05) or act("ajouter_texte", chemin="x.txt", texte=str(time.time()))] * 100)
        rid = self.go(a)
        while not a.runs[rid].data["steps"]:
            time.sleep(0.01)
        a.halt()
        self.until(a, rid, "arrete")
        self.assertFalse(a.running)

    def test_reprise_apres_coupure(self):
        a = self.agent(act("lister"), {"question": "On continue ?"})
        rid = self.go(a)
        self.until(a, rid, "accord")
        a.close()
        self.assertEqual(a.runs[rid].data["state"], "interrompu")
        # Une coupure pendant une action : le disque garde « lancée ».
        f = self.data / "agent" / f"{rid}.json"
        d = json.loads(f.read_text(encoding="utf-8"))
        d["steps"].append({"n": 2, "tool": "supprimer", "arguments": {}, "result": "", "state": "lancee"})
        d["state"] = "en_cours"
        f.write_text(json.dumps(d), encoding="utf-8")
        b = self.agent({"fini": True, "resume": "repris"})
        self.assertEqual(b.runs[rid].data["state"], "interrompu")
        self.assertIn("Vérifie", b.runs[rid].data["steps"][-1]["result"])
        self.assertEqual(b.resume_all(), 1)
        self.assertEqual(self.until(b, rid, "termine")["summary"], "repris")

    def test_un_dossier_un_travail(self):
        a = self.agent({"question": "?"})
        rid = self.go(a)
        self.until(a, rid, "accord")
        with self.assertRaises(ValueError):
            self.go(a)
        with self.assertRaises(ValueError):
            a.undo(rid)
        other = a.start("Un autre but sans dossier", plan=False)["id"]      # un travail qui attend ne bloque pas les autres
        self.until(a, other, "termine")

    def test_apprendre_de_l_avis(self):
        a = self.agent(act("lister"), act("ecrire_fichier", chemin="r.txt", contenu="x"))
        rid = self.go(a)
        self.until(a, rid, "termine")
        self.assertEqual(a.methods.advice("Range ces factures dans un tableau"), "")
        a.judge(rid, True, "parfait")
        text = a.methods.advice("Range mes factures et fais un tableau")
        self.assertIn("lister ; ecrire_fichier", text)
        self.assertEqual(a.methods.advice("Quel temps fera-t-il demain"), "")
        a.judge(rid, False, "Il faut trier par date")
        self.assertIn("trier par date", a.methods.advice("Range mes factures et fais un tableau"))
        rid = self.go(a)
        self.until(a, rid, "termine")
        self.assertTrue(any("trier par date" in u for _, u in self.engine.seen))
        with self.assertRaises(ValueError):
            a.judge("inconnu", True)

    def test_un_secret_n_est_pas_appris(self):
        a = self.agent()
        rid = a.start("Écris à jean@exemple.fr au sujet des factures", plan=False)["id"]
        self.until(a, rid, "termine")
        a.judge(rid, True)
        self.assertNotIn("jean@", (self.data / "agent" / "methodes.json").read_text(encoding="utf-8"))


class FolderTests(AgentBase):
    def folder(self):
        return Folder(self.work, self.data / "keep")

    def test_impossible_de_sortir(self):
        f = self.folder()
        (self.root / "secret.txt").write_text("secret", encoding="utf-8")
        for bad in ("../../secret.txt", str(self.root / "secret.txt"), "..\\..\\secret.txt", "a.txt:cache", "CON", "nul.txt", "NUL ", "sous/com1.txt", "LPT¹", "CONIN$", "a\x00b"):
            with self.subTest(bad), self.assertRaises(ToolError):
                f.read(bad)
        for bad in ("../x.txt", "", ".", "a|b.txt"):
            with self.subTest(bad), self.assertRaises(ToolError):
                f.write(bad, "x")
        with self.assertRaises(ToolError):
            f.delete(".")
        with self.assertRaises(ToolError):
            f.write("virus.exe", "x")

    def test_chemin_que_windows_refuse_de_resoudre(self):
        with patch("pathlib.Path.resolve", side_effect=OSError(6, "Descripteur non valide")):
            f = Folder.__new__(Folder)
            f.root = self.work
            with self.assertRaises(ToolError):
                f.path("a.txt")

    def test_noms_ordinaires_acceptes(self):
        f = self.folder()
        for good in ("Contrat.pdf", "console.txt", "comptes/com10.txt", "nulle part.txt", "Auxerre.csv"):
            self.assertEqual(f.rel(f.path(good, new=True)), good)

    @unittest.skipIf(os.name == "nt", "liens réservés aux administrateurs")
    def test_lien_vers_l_exterieur(self):
        (self.root / "secret.txt").write_text("secret", encoding="utf-8")
        (self.work / "lien.txt").symlink_to(self.root / "secret.txt")
        (self.work / "dehors").symlink_to(self.root)
        f = self.folder()
        for bad in ("lien.txt", "dehors/secret.txt"):
            with self.assertRaises(ToolError):
                f.read(bad)
        self.assertNotIn("secret", f.list() + f.find("secret"))

    def test_dossiers_refuses(self):
        home = self.root / "moi"
        for sub in ("AppData/Local/x", ".ssh"):
            (home / sub).mkdir(parents=True)
        for bad in ("", "relatif", str(self.root / "absent"), "/", str(home), str(self.root), str(self.data), str(home / "AppData/Local/x"), str(home / ".ssh"), "/etc", "//nas/partage"):
            with self.subTest(bad), self.assertRaises(ValueError):
                check_folder(bad, self.data, home=home)
        self.assertEqual(check_folder(f'"{self.work}"', self.data, home=home), self.work)

    def test_ne_remplace_pas_par_erreur(self):
        f = self.folder()
        with self.assertRaises(ToolError):
            f.move("a.txt", "b.txt")
        with self.assertRaises(ToolError):
            f.copy("a.txt", "b.txt")
        (self.work / "d.txt").write_text("x x", encoding="utf-8")
        with self.assertRaises(ToolError):
            f.replace("d.txt", "x", "y")
        self.assertEqual(f.ops, [])

    def test_recherche_et_chiffres_exacts(self):
        f = self.folder()
        (self.work / "v.csv").write_text("mois;total\n1;10\n2;20\n", encoding="utf-8")
        self.assertIn("Chiffres exacts", f.read("v.csv"))
        self.assertIn("a.txt", f.find("FACTURE a"))
        self.assertEqual(f.find("introuvable"), "Aucun fichier trouvé.")


class SafetyTests(unittest.TestCase):
    def test_adresse_inventee_refusee(self):
        w = Web("Résume https://exemple.fr/page.")
        with patch("atlas.agent_outils.read_page", return_value={"title": "T", "url": "u", "text": "voir https://exemple.fr/suite"}) as read:
            w.read("https://exemple.fr/page")
            w.read("https://exemple.fr/suite")
            with self.assertRaises(ToolError):
                w.read("https://exemple.fr/?vole=donnees")
        self.assertEqual(read.call_count, 2)

    def test_boutons_sensibles(self):
        for b in ("Acheter maintenant", "PAYER 12 €", "Envoyer", "Supprimer le compte", "Submit", "Confirmer la commande", "Valider", "Désinstaller", "OK"):
            self.assertTrue(sensitive(b), b)
        for b in ("Accueil", "Recherche", "Page suivante", "Horaires", "Menu", "Lire la suite", "Fichier"):
            self.assertFalse(sensitive(b), b)


if __name__ == "__main__":
    unittest.main()
