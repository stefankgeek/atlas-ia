"""v0.39.0 : créer des skills et des agents, les ajouter d'un clic, et leur confier un travail. Faux moteur, vrais fichiers."""
import base64
import io
import json
import unittest
import zipfile

from atlas.createur import SAFE, wants
from atlas.skills import parse
from tests.test_plus import Base

DEVIS = {"name": "Relecture vérifiée", "description": "Relit un devis et signale les erreurs de calcul. À utiliser pour contrôler un devis.",
         "body": "1. Relis chaque ligne du devis.\n2. Refais les totaux.\n3. Liste les erreurs trouvées.", "tests": [{"question": "Contrôle ce devis et ses calculs", "expect": ["total"]}]}


class PhraseTests(unittest.TestCase):
    def test_demandes(self):
        for text, kinds in {"crée un agent qui relit mes devis": ["agent"], "créer moi un skill pour ranger mes photos": ["skill"], "Crée-moi un skill : écrire des tests": ["skill"],
                            "fai un agent pour le jardin": ["agent"], "j'aimerais un agent qui vérifie mes mails": ["agent"], "peux-tu me créer un agent spécialisé en électronique ?": ["agent"],
                            "Atlas, crée un skill et un agent pour mes factures": ["skill", "agent"], "crée un agent et son skill pour mes devis": ["skill", "agent"],
                            "créé une compétence pour rédiger des mails": ["skill"], "Crée un agent de relecture": ["agent"], "crée un skill pour coder en Python": ["skill"],
                            "crée un agent expert en Python": ["agent"], "je veux que tu me crée un agent pour le SEO": ["agent"], "ajoute un nouvel agent marketing": ["agent"], "crée un skill": ["skill"]}.items():
            with self.subTest(text):
                self.assertEqual(wants(text), kinds)

    def test_autres_phrases(self):
        for text in ("comment créer un agent ?", "crée un agent conversationnel en Python avec langchain", "fais une affiche pour un agent immobilier", "crée un agent immobilier dans mon jeu",
                     "je veux un agent de voyage", "c'est quoi un skill", "écris un poème", "crée un agent au milieu de l'image", "je veux un agent", "crée un tableau des agents",
                     "j'ai besoin d'un agent d'assurance", "fais un pdf", "", "= 2 + 2", "x" * 5000):
            with self.subTest(text[:40]):
                self.assertEqual(wants(text), [])


class CreateTests(Base):
    def user(self, kind):
        return self.get(f"/api/skills?kind={kind}&filter=user&limit=50")["items"]

    def test_une_phrase_puis_un_clic(self):
        chat = self.post("/api/chats/new")["id"]
        self.local.answers = [DEVIS]
        r = self.ask("Crée un skill pour relire mes devis", chat)
        item = r["metadata"]["creation"]["items"][0]
        self.assertEqual((item["name"], item["found"]), ("relecture-verifiee", [1, 1]))
        self.assertIn("Ajouter à Atlas", r["answer"])
        self.assertEqual(self.user("skill"), [])                          # rien avant le clic
        msg = self.get(f"/api/messages?id={chat}")[-1]["id"]
        c = self.post("/api/plus/creer/ajouter", {"chat": chat, "message": msg})["creation"]
        self.post("/api/plus/creer/ajouter", {"chat": chat, "message": msg})     # double clic : une seule fiche
        rows = self.user("skill")
        self.assertEqual([(x["id"], x["enabled"]) for x in rows], [("user:skill:relecture-verifiee", True)])
        self.assertEqual(self.get(f"/api/messages?id={chat}")[-1]["metadata"]["creation"]["added"], c["added"])
        self.assertEqual(len(self.get("/api/skills/tests?kind=skill&name=relecture-verifiee")), 1)
        self.post("/api/plus/creer/retirer", {"chat": chat, "message": msg})
        self.assertEqual(self.user("skill"), [])
        self.assertTrue(any((self.root / "data" / "skills_corbeille").rglob("SKILL.md")))
        self.post("/api/plus/creer/ajouter", {"chat": chat, "message": msg})
        self.assertEqual(len(self.user("skill")), 1)

    def test_agent_et_son_skill(self):
        chat = self.post("/api/chats/new")["id"]
        self.local.answers = [DEVIS, {**DEVIS, "name": "controleur", "skills": ["invente:skill:x"], "droits": ["pc", "ecriture"], "ia": "autre"}]
        r = self.ask("Crée un agent et son skill pour contrôler mes devis", chat)
        self.assertEqual([i["kind"] for i in r["metadata"]["creation"]["items"]], ["skill", "agent"])
        self.post("/api/plus/creer/ajouter", {"chat": chat, "message": self.get(f"/api/messages?id={chat}")[-1]["id"]})
        a = self.user("agent")[0]
        self.assertEqual((a["skills"], a["droits"], a["ia"]), (["user:skill:relecture-verifiee"], list(SAFE), ""))    # l'IA n'accorde aucun droit
        agent, skills = self.state.skill_select.select("bonjour", a["id"])
        self.assertEqual((agent["name"], [s["name"] for s in skills]), ("controleur", ["relecture-verifiee"]))

    def test_reponse_illisible_puis_refus(self):
        chat = self.post("/api/chats/new")["id"]
        self.local.answers = ["pas du JSON", DEVIS]
        self.assertTrue(self.ask("Crée un skill pour relire mes devis", chat)["metadata"]["creation"])
        self.local.answers = ["non", {"name": "x", "description": "y", "body": "court"}]
        r = self.post("/api/chat", {"chat": chat, "message": "Crée un skill pour relire mes devis"}, 400)
        self.assertIn("pas réussi", r["error"])
        self.assertFalse(self.state.chat_lock.locked())
        self.assertEqual(len(self.get(f"/api/messages?id={chat}")), 2)

    def test_repondre_avec_des_mots(self):
        self.local.answers = ["D'accord."]
        self.assertEqual(self.ask("Crée un skill pour relire mes devis", create=False)["answer"], "D'accord.")

    def test_depuis_la_discussion_en_un_clic(self):
        chat = self.post("/api/chats/new")["id"]
        self.ask("Comment relire un devis ?", chat)
        self.local.answers = [DEVIS]
        self.assertEqual(self.post("/api/plus/creer/discussion", {"chat": chat})["added"][0]["name"], "relecture-verifiee")
        self.assertTrue(self.user("skill")[0]["enabled"])

    def test_nom_deja_pris(self):
        add = lambda **k: self.post("/api/plus/creer/ajouter", {"items": [{**DEVIS, "kind": "agent", **k}]})["added"][0]["name"]
        self.assertEqual([add(name="cto"), add(name="cto")], ["cto-2", "cto-3"])
        self.post("/api/plus/creer/ajouter", {"items": [{**DEVIS, "kind": "skill"}, {"kind": "agent"}]}, 400)
        self.assertEqual(self.user("skill"), [])                          # tout ou rien

    def test_essayer_sans_enregistrer(self):
        self.local.answers = ["Le total est faux."]
        r = self.post("/api/plus/creer/essayer", {"kind": "agent", **{k: DEVIS[k] for k in ("name", "description", "body")}, "question": "Contrôle ce devis", "ia": "absente"})
        self.assertEqual((r["answer"], r["model"], r["picked"]), ("Le total est faux.", "local:8b", True))
        self.assertIn("Refais les totaux", self.local.seen[-1][0][0]["content"])
        self.assertEqual(self.user("agent"), [])

    def send(self, name, raw, status=200, **kw):
        return self.post("/api/plus/creer/fichier", {"name": name, "data": base64.b64encode(raw).decode(), **kw}, status)

    def test_fichier_md(self):
        r = self.send("mon-agent.md", b'---\nname: jardinier\ndescription: Conseille pour le jardin en hiver\ntools: Bash\ndroits: pc, web\nia: autre\n---\nTu es jardinier.')
        it = r["item"]
        self.assertEqual((it["kind"], it["name"], it["enabled"], it["droits"], it["ia"], r["incomplete"]), ("agent", "jardinier", False, ["web"], "", False))
        r = self.send("Notes été.md", "# Ranger les photos\nPar année.".encode())
        self.assertEqual((r["item"]["kind"], r["item"]["name"], r["item"]["enabled"], r["incomplete"]), ("skill", "notes-ete", False, True))
        self.send("programme.exe", b"MZ", 400)
        self.send("faux.md", b"MZ\0\0", 400)

    def test_fichier_zip(self):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("photos/SKILL.md", "---\nname: photos\ndescription: Ranger des photos par date\n---\nPar date.")
            z.writestr("photos/scripts/tri.py", "print(1)")
        self.assertEqual(self.send("photos.zip", b.getvalue())["pack"]["skills"], 1)
        it = next(i for i in self.get("/api/skills?filter=lib&limit=50")["items"] if i["name"] == "photos")
        self.assertEqual((it["enabled"], it["scripts"]), (False, True))
        self.assertEqual(list((self.root / "data" / "skills").rglob("*.py")), [])

    def test_travail_confie_a_un_agent(self):
        self.post("/api/plus/creer/ajouter", {"items": [{**DEVIS, "kind": "skill"}]})
        a = self.post("/api/skills/save", {**DEVIS, "kind": "agent", "name": "controleur", "body": "Tu es contrôleur de devis.", "skills": ["user:skill:relecture-verifiee"], "droits": ["memoire", "web"], "ia": "local:8b"})
        meta, _ = parse((self.root / "data" / "agents" / "controleur.md").read_text(encoding="utf-8"))
        self.assertEqual((meta["droits"], meta["skills"], meta["ia"]), ("web, memoire", "user:skill:relecture-verifiee", "local:8b"))
        self.local.answers = [{"fini": True, "resume": "ok"}, {"ok": True}]
        r = self.post("/api/plus/agent/start", {"goal": "Contrôle mes devis", "rights": ["memoire", "code"], "plan": False, "agent": a["id"]})
        self.assertEqual((r["rights"], r["agent"]["name"], r["skills"]), (["memoire"], "controleur", ["relecture-verifiee"]))    # « code » retiré, « web » pas ajouté
        run = self.state.plus.agent.runs[r["id"]]
        run.thread.join(15)
        systems = [m[0]["content"] for m, _ in self.local.seen]
        self.assertTrue(any(s.startswith("Tu es l'agent d'Atlas") and "contrôleur de devis" in s and "Refais les totaux" in s for s in systems))
        self.post("/api/skills/toggle", {"id": a["id"], "enabled": False})
        self.assertIn("éteint", self.post("/api/plus/agent/start", {"goal": "Contrôle mes devis", "agent": a["id"]}, 400)["error"])
        self.post("/api/plus/agent/start", {"goal": "Contrôle mes devis", "agent": "user:agent:absent"}, 400)

    def test_agent_sans_droit(self):
        a = self.post("/api/skills/save", {**DEVIS, "kind": "agent", "name": "muet", "droits": []})
        self.assertEqual(a["droits"], [])
        self.assertEqual(self.post("/api/plus/agent/start", {"goal": "Contrôle mes devis", "agent": a["id"]})["rights"], [])

    def test_tache_programmee(self):
        a = self.post("/api/plus/creer/ajouter", {"items": [{**DEVIS, "kind": "agent", "name": "controleur"}]})["added"][0]
        t = self.post("/api/plus/taches/save", {"goal": "Contrôle mes devis", "kind": "jour", "time": "08:00", "agent": a["id"], "rights": ["web", "code"]})["tasks"][0]
        self.assertEqual(t["agent"], a["id"])
        self.post("/api/plus/taches/run", {"id": t["id"]})
        run = next(iter(self.state.plus.agent.runs.values()))
        self.assertEqual((run.data["agent"]["name"], run.data["rights"]), ("controleur", ["web"]))
        self.post("/api/plus/taches/save", {"goal": "Contrôle mes devis", "kind": "jour", "time": "08:00", "agent": "user:agent:absent"}, 400)

    def test_ia_de_l_agent_dans_le_chat(self):
        a = self.post("/api/skills/save", {**DEVIS, "kind": "agent", "name": "controleur", "ia": "local:8b"})
        self.assertEqual(self.ask("Bonjour", agent=a["id"], skills_mode="auto")["metadata"]["model"], "local:8b")

    def test_pack_garde_les_liens(self):
        self.post("/api/plus/creer/ajouter", {"items": [{**DEVIS, "kind": "skill"}]})
        a = self.post("/api/skills/save", {**DEVIS, "kind": "agent", "name": "controleur", "skills": ["user:skill:relecture-verifiee"], "droits": []})
        raw = base64.b64decode(self.post("/api/plus/pack/build", {"name": "Mon pack", "skills": [a["id"]]})["data"])
        meta, _ = parse(zipfile.ZipFile(io.BytesIO(raw)).read("mon-pack/agents/controleur.md").decode())
        self.assertEqual((meta["skills"], meta["droits"]), ("relecture-verifiee", "aucun"))


if __name__ == "__main__":
    unittest.main()
