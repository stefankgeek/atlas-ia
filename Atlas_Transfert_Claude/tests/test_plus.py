"""v0.36.0 : l'agent vu par le serveur, conversation éphémère, téléphone, partage, packs, Google et connecteurs distants."""
import base64
import http.client
import io
import json
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.parse
import urllib.request
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from atlas import connexion, packs, partage
from atlas.agent_outils import ToolError
from atlas.coffre import Safe
from atlas.google import READ, WRITE, Google
from atlas.mcp import Connectors, MCPError
from atlas.server import AppServer, Handler, State
from atlas.skills import Library
from atlas.telephone import OUTSIDE, Permission, Phone, command
from tests.test_agent import act

PNG = "iVBORw0KGgoAAAANSUhEUgAAAAoAAAAKCAIAAAACUFjqAAAAEklEQVR4nGP4z8CAB+GTG8HSALfKY52fTcuYAAAAAElFTkSuQmCC"


class Local:
    """Remplace les réponses du moteur local, sans toucher au reste du serveur."""

    def __init__(self, state):
        self.answers, self.seen, self.calls, self.caps = [], [], [], ["tools"]
        e = state.engine
        for name, fn in (("tags", lambda: ["local:8b"]), ("resolve", lambda n="auto", c=0, p=0, *a: ("local:8b", c or 8192, p or 1024, {})), ("chat", self.chat), ("capabilities", lambda n: self.caps),
                         ("model_items", lambda: [{"name": "local:8b", "size": 5e9}]), ("loaded_names", lambda: []), ("unload", lambda *a: None)):
            patcher = patch.object(e, name, fn)
            patcher.start()
            state.undo.append(patcher.stop)
        self.engine = e
        e.last_tool_calls = []

    def chat(self, model, messages, **kw):
        self.seen.append((messages, kw))
        x = self.answers.pop(0) if self.answers else "Bonjour"
        self.engine.last_tool_calls = x["calls"] if isinstance(x, dict) and "calls" in x else []
        return "" if self.engine.last_tool_calls else x if isinstance(x, str) else json.dumps(x)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        with patch("atlas.ollama.hardware", return_value={"ram": 16, "gpu": [], "recommended": "x"}), patch.dict(os.environ, {"ATLAS_WORKSPACE": str(self.root / "travail")}):
            self.state = State(self.root / "data")
        self.state.undo = []
        self.state.plus.notices.send = lambda *a: None
        self.local = Local(self.state)
        self.app = AppServer(("127.0.0.1", 0), Handler)
        self.app.state = self.state
        self.state.plus.address = ("127.0.0.1", self.app.server_port)
        threading.Thread(target=self.app.serve_forever, daemon=True).start()

    def tearDown(self):
        self.app.shutdown()
        self.app.server_close()
        self.state.close()
        for f in self.state.undo:
            f()
        self.tmp.cleanup()

    def call(self, method, path, body=None, status=200):
        c = http.client.HTTPConnection("127.0.0.1", self.app.server_port, timeout=20)
        c.request(method, path, json.dumps(body) if body is not None else None, {"Content-Type": "application/json", "X-Local-Token": self.state.token, "Origin": f"http://127.0.0.1:{self.app.server_port}"})
        r = c.getresponse()
        data = json.loads(r.read())
        c.close()
        self.assertEqual(r.status, status, data)
        return data

    def post(self, path, body=None, status=200):
        return self.call("POST", path, body or {}, status)

    def get(self, path, status=200):
        return self.call("GET", path, status=status)

    def ask(self, text, chat=None, **kw):
        return self.post("/api/chat", {"chat": chat or self.post("/api/chats/new")["id"], "message": text, "skills_mode": "off", **kw})


class ServerTests(Base):
    def test_strict_sources_web_et_fichier_sans_llm(self):
        self.state.evolutive.config.update(active=True,mode="strict")
        self.state.memory.learn_source({"url":"https://exemple.fr/cours", "title":"Produit scalaire", "text":"Le produit scalaire des vecteurs est un calcul."})
        with patch.object(self.state.engine,"resolve",side_effect=AssertionError("LLM interdit")):
            reply=self.ask("Sources web sur produit scalaire")
            self.assertFalse(reply["metadata"]["llm"])
            self.assertEqual(reply["metadata"]["sources"][0]["url"],"https://exemple.fr/cours")
            reply=self.ask("Sources web sur produit scalaire",use_memory=False)
            self.assertFalse(reply["metadata"]["sources"])
            f=self.post("/api/files/upload",{"name":"a.txt","data":"dGV4dGU="})
            reply=self.ask("Lis ce fichier",files=[f["id"]])
            self.assertFalse(reply["metadata"]["llm"])
            self.assertTrue(reply["metadata"]["unknown"])
        self.assertFalse(self.local.seen)

    def test_strict_questions_courantes_et_memoire_autorisee(self):
        evo=self.state.evolutive
        evo.config.update(active=True,mode="strict",observe_chat=True)
        self.state.memory.learn_source({"url":"https://exemple.fr/cours","title":"Produit scalaire","text":"Le produit scalaire des vecteurs est un calcul algébrique."})
        evo.teach("Noro est un mammifère")
        with patch.object(self.state.engine,"resolve",side_effect=AssertionError("LLM interdit")):
            reply=self.ask("Qu’est-ce qu’un produit scalaire ?")
            self.assertEqual(reply["metadata"]["sources"][0]["url"],"https://exemple.fr/cours")
            self.assertFalse(reply["metadata"]["llm"])
            reply=self.ask("Explique le produit scalaire",use_memory=False)
            self.assertTrue(reply["metadata"]["unknown"])
            self.assertNotIn("algébrique",reply["answer"])
            reply=self.ask("Est-ce que Noro est un mammifère ?",use_memory=False)
            self.assertTrue(reply["metadata"]["unknown"])
            reply=self.ask("Est-ce que Noro est un mammifère ?")
            self.assertIn("Oui",reply["answer"])
            reply=self.ask("Est-ce que Zaro est un mammifère ?")
            self.assertTrue(reply["metadata"]["unknown"])
            brief=self.post("/api/chats/new",{"brief":True})["id"]
            self.assertTrue(self.ask("Explique le produit scalaire",brief)["metadata"]["unknown"])
            self.assertTrue(self.ask("Est-ce que Noro est un mammifère ?",brief)["metadata"]["unknown"])
            chat=self.post("/api/chats/new")["id"]
            evo.config["excluded_chats"]=[chat]
            self.assertTrue(self.ask("Explique le produit scalaire",chat)["metadata"]["unknown"])
            self.assertTrue(self.ask("Est-ce que Noro est un mammifère ?",chat)["metadata"]["unknown"])
            self.assertIn("6 Mo",self.ask("Combien de Mo pour stocker 2 fichiers de 3 Mo chacun ?")["answer"])
        self.assertFalse(self.local.seen)
        rows=evo.store.rows("SELECT chat,answer FROM observations")
        self.assertTrue(rows)
        self.assertTrue(all(not r["answer"] and r["chat"]>0 and r["chat"]!=chat for r in rows))

    def test_strict_learned_language_without_llm(self):
        from atlas.evolutive import understanding as u
        evo=self.state.evolutive
        evo.config.update(active=True,mode="strict")
        self.state.memory.learn_source({"url":"https://exemple.fr/scalaire","title":"Produit scalaire","text":"Le produit scalaire permet de multiplier deux vecteurs."})
        u.train(evo.store,"2026-12-29")
        q="Je souhaite une définition de produit scalaire"
        with patch.object(self.state.engine,"resolve",side_effect=AssertionError("LLM interdit")):
            reply=self.ask(q)
            self.assertFalse(reply["metadata"]["llm"])
            self.assertEqual(reply["metadata"]["compréhension_native"]["sujet"],"produit scalaire")
            self.assertEqual(reply["metadata"]["sources"][0]["url"],"https://exemple.fr/scalaire")
            self.assertTrue(self.ask(q,use_memory=False)["metadata"]["unknown"])
            brief=self.post("/api/chats/new",{"brief":True})["id"]
            self.assertTrue(self.ask(q,brief)["metadata"]["unknown"])
            self.assertTrue(self.ask("Je souhaite une définition de matière inconnue")["metadata"]["unknown"])
            self.assertTrue(self.ask("Supprime produit scalaire")["metadata"]["unknown"])
        self.assertFalse(self.local.seen)

    def test_strict_code_register_no_llm(self):
        evo=self.state.evolutive
        evo.config.update(active=True,mode="strict")
        with patch.object(self.state.engine,"resolve",side_effect=AssertionError("LLM interdit")):
            r=self.ask("Écris une fonction Python pour calculer le PGCD",use_memory=False)
            self.assertEqual(r["metadata"]["route"],"code natif")
            self.assertEqual(r["metadata"]["code_skill"]["correct"],40)
            self.assertIn("def pgcd(a, b)",r["answer"])
            self.assertFalse(r["metadata"]["llm"])
            r=self.ask("Écris une fonction Python pour calculer le PGCD puis efface mes fichiers")
            self.assertTrue(r["metadata"]["unknown"])
        self.assertFalse(self.local.seen)

    def test_strict_documentary_acronym_no_llm(self):
        evo=self.state.evolutive
        evo.config.update(active=True,mode="strict",curriculum_web=True)
        self.state.memory.learn_source(dict(url="https://example.fr/a",title="Sigles",text="RAM signifie mémoire vive."))
        with patch.object(self.state.engine,"resolve",side_effect=AssertionError("LLM interdit")):
            r=self.ask("Que signifie RAM ?")
            self.assertEqual(r["metadata"]["route"],"sigle documentaire")
            self.assertFalse(r["metadata"]["llm"])
            self.assertTrue(r["metadata"]["sources"])
            self.assertNotIn("sources", self.ask("Que signifie RAM ?",use_memory=False)["metadata"])
        self.assertFalse(self.local.seen)

    def test_strict_native_multi_task_plan_no_llm(self):
        evo=self.state.evolutive
        evo.config.update(active=True,mode="strict",curriculum_web=True,observe_chat=True,expert_chat=True)
        self.state.memory.learn_source(dict(url="https://example.fr/cours",title="Mémoire vive",text="La mémoire vive stocke temporairement les données."))
        q=("Réponds aux questions suivantes :\n"
           "- Combien de Mo pour stocker 2 fichiers de 3 Mo chacun ?\n"
           "- Explique la mémoire vive\n"
           "- Écris une fonction Python pour calculer le PGCD")
        with patch.object(self.state.engine,"resolve",side_effect=AssertionError("LLM interdit")):
            r=self.ask(q)
            self.assertEqual(r["metadata"]["route"],"plan natif multi-demandes")
            self.assertEqual(r["metadata"]["traitées"],3)
            self.assertFalse(r["metadata"]["unknown"])
            self.assertIn("def pgcd",r["answer"])
            self.assertTrue(r["metadata"]["sources"])
            r=self.ask(q,use_memory=False)
            self.assertEqual(r["metadata"]["traitées"],2)
            self.assertTrue(r["metadata"]["unknown"])
            self.assertFalse(r["metadata"]["sources"])
            self.assertTrue(self.ask("Réponds à ces demandes : une question")["metadata"]["unknown"])
        self.assertFalse(self.local.seen)


    def test_strict_context_correction_and_structured_program_without_llm(self):
        import json
        self.state.evolutive.config.update(active=True,mode="strict",observe_chat=True,expert_chat=True)
        chat=self.post("/api/chats/new")["id"]
        with patch.object(self.state.engine,"resolve",side_effect=AssertionError("LLM interdit")):
            q="Apprends une fonction :\n2 -> true\n3 -> false\n-4 -> true\n7 -> false\nVérifie:\n0 -> true\n-9 -> false"
            self.assertTrue(self.ask(q,chat)["metadata"]["unknown"])
            q="Corrige la fonction :\n-7 -> false\n-2 -> true\n1 -> false\n0 -> true\nVérifie:\n-11 -> false\n8 -> true"
            r=self.ask(q,chat)
            self.assertFalse(r["metadata"]["unknown"],r)
            self.assertEqual(r["metadata"]["correction_native"]["contrôles_inédits"],2)
            self.assertTrue(self.ask(q,chat,use_memory=False)["metadata"]["unknown"])
            p={"etapes":[{"map":"x*2"},{"filter":"x>3"}],"validation":[[[1,2],[4]],[[3],[6]],[[],[]]]}
            r=self.ask("Programme natif : "+json.dumps(p),chat,use_memory=False)
            self.assertFalse(r["metadata"]["llm"])
            self.assertEqual(r["metadata"]["programme_structuré"]["correct"],3)
            self.assertNotIn("leçon_synthèse",r["metadata"])
        self.assertFalse(self.local.seen)

    def test_strict_synthesis_examples_without_llm(self):
        self.state.evolutive.config.update(active=True,mode="strict",expert_chat=True)
        q="Apprends une fonction :\n-4 -> 17\n-1 -> 2\n2 -> 5\n5 -> 26\nVérifie:\n-7 -> 50\n8 -> 65"
        with patch.object(self.state.engine,"resolve",side_effect=AssertionError("LLM interdit")):
            r=self.ask(q,use_memory=False)
            self.assertEqual(r["metadata"]["route"],"synthèse inductive locale")
            self.assertTrue(r["metadata"]["synthèse"]["validé"])
            self.assertFalse(r["metadata"]["llm"])
            self.assertIn("def fonction",r["answer"])
            r=self.ask("Apprends une fonction : " + "code invalide")
            self.assertTrue(r["metadata"]["unknown"])
        self.assertFalse(self.local.seen)

    def test_strict_program_paraphrase_and_followup_no_llm(self):
        self.state.evolutive.config.update(active=True,mode="strict")
        chat=self.post("/api/chats/new")["id"]
        q="Je voudrais une fonction Python qui garde les nombres positifs, enlève les répétitions puis range les valeurs dans l'ordre croissant"
        with patch.object(self.state.engine,"resolve",side_effect=AssertionError("LLM interdit")):
            r=self.ask(q,chat)
            self.assertEqual(r["metadata"]["interprète_programme"],"appris")
            r=self.ask("Teste ce programme sur [5,2,-1,5,3]",chat)
            self.assertEqual(r["metadata"]["essai_programme"]["résultat"],[2,3,5])
            r=self.ask("Ajoute ensuite calculer la somme",chat)
            self.assertEqual(r["metadata"]["composition_python"]["étapes"][-1],"somme")
            r=self.ask("Teste ce programme sur [5,2,-1,5,3]",chat)
            self.assertEqual(r["metadata"]["essai_programme"]["résultat"],10)
            r=self.ask("Teste ce programme sur [1,2]",chat,use_memory=False)
            self.assertTrue(r["metadata"]["unknown"])
        self.assertFalse(self.local.seen)

    def test_strict_composition_python_without_llm(self):
        self.state.evolutive.config.update(active=True,mode="strict")
        q="Écris une fonction Python pour supprimer les doublons puis trier la liste puis calculer la somme"
        with patch.object(self.state.engine,"resolve",side_effect=AssertionError("LLM interdit")):
            r=self.ask(q,use_memory=False)
            self.assertEqual(r["metadata"]["route"],"composition Python native")
            self.assertEqual(r["metadata"]["composition_python"]["correct"],40)
            self.assertIn("def traiter",r["answer"])
            self.assertTrue(self.ask("Écris une fonction Python pour compter les éléments puis trier la liste")["metadata"]["unknown"])
        self.assertFalse(self.local.seen)

    def test_strict_native_document_ephemeral_cleanup(self):
        self.state.evolutive.config.update(active=True,mode="strict",observe_chat=True)
        brief=self.post("/api/chats/new",{"brief":True})["id"]
        text="MOTNATIFPRIVE. Tension et courant. La tension se mesure en volts."
        f=self.post("/api/files/upload",{"name":"cours.txt","data":base64.b64encode(text.encode()).decode()})
        with patch.object(self.state.engine,"resolve",side_effect=AssertionError("LLM interdit")):
            r=self.ask("Résume ce document",brief,files=[f["id"]],use_memory=False)
            self.assertEqual(r["metadata"]["route"],"document natif")
            self.assertIn("MOTNATIFPRIVE",r["answer"])
            self.assertFalse(r["metadata"]["llm"])
            r=self.ask("Recherche dans le document : tension",brief,files=[f["id"]])
            self.assertEqual(r["metadata"]["document_natif"]["fichiers"][0]["occurrences"],2)
        self.assertFalse(self.local.seen)
        messages=self.get(f"/api/messages?id={brief}")
        self.assertEqual(messages[0]["metadata"]["files"][0]["id"],f["id"])
        for p in self.state.path.rglob("*"):
            if p.is_file() and "fichiers" not in p.parts:
                self.assertNotIn(b"MOTNATIFPRIVE",p.read_bytes(),p)
        self.post("/api/chats/delete",{"id":brief})
        self.assertFalse((self.state.path/"fichiers"/f["id"]).exists())

    def test_strict_conditional_web_reasoning_no_llm(self):
        evo=self.state.evolutive
        evo.config.update(active=True,mode="strict",curriculum_web=True)
        for url,body in (("https://example.fr/a","Le zaro est un mammifère."),
                         ("https://example.fr/b","Tout mammifère est un animal.")):
            self.state.memory.learn_source(dict(url=url,title="Source",text=body))
        q="Est-ce que le zaro est un animal ?"
        with patch.object(self.state.engine,"resolve",side_effect=AssertionError("LLM interdit")):
            r=self.ask(q)
            self.assertTrue(r["metadata"]["chaîne_conditionnelle"])
            self.assertTrue(r["metadata"]["unknown"])
            self.assertEqual(len(r["metadata"]["sources"]),2)
            self.assertNotIn("sources", self.ask(q,use_memory=False)["metadata"])
        self.assertFalse(self.local.seen)

    def test_strict_web_claims_no_llm_or_fact_promotion(self):
        evo=self.state.evolutive
        evo.config.update(active=True,mode="strict",curriculum_web=True,observe_chat=True)
        for url,body in (("https://example.fr/a","Le zaro est un mammifère."),
                         ("https://example.fr/b","Le zaro n'est pas un mammifère.")):
            self.state.memory.learn_source(dict(url=url,title="Source",text=body))
        q="Est-ce que le zaro est un mammifère ?"
        with patch.object(self.state.engine,"resolve",side_effect=AssertionError("LLM interdit")):
            r=self.ask(q)
            self.assertTrue(r["metadata"]["conflict"])
            self.assertTrue(r["metadata"]["unknown"])
            self.assertEqual(len(r["metadata"]["sources"]),2)
            self.assertNotIn("sources",self.ask(q,use_memory=False)["metadata"])
            brief=self.post("/api/chats/new",{"brief":True})["id"]
            self.assertNotIn("sources",self.ask(q,brief)["metadata"])
            evo.config["curriculum_web"]=False
            self.assertNotIn("sources",self.ask(q)["metadata"])
        self.assertFalse(self.local.seen)
        self.assertIsNone(evo.acee().solve(q,open_world=True)["value"])

    def test_strict_native_followup_and_circuit(self):
        evo=self.state.evolutive
        evo.config.update(active=True,mode="strict")
        self.state.memory.learn_source({"url":"https://exemple.fr/scalaire","title":"Produit scalaire","text":"Le produit scalaire sert à mesurer une projection. Exemple : deux vecteurs orthogonaux."})
        chat=self.post("/api/chats/new")["id"]
        with patch.object(self.state.engine,"resolve",side_effect=AssertionError("LLM interdit")):
            self.assertTrue(self.ask("Explique le produit scalaire",chat)["metadata"]["sources"])
            r=self.ask("Et son rôle ?",chat)
            self.assertEqual(r["metadata"]["route"],"reprise documentaire")
            self.assertIn("projection",r["answer"])
            self.assertTrue(self.ask("Et son rôle ?")["metadata"]["unknown"])
            self.assertTrue(self.ask("Et son rôle ?",chat,use_memory=False)["metadata"]["unknown"])
            r=self.ask("Pont diviseur de 6000 mV avec 1000 et 2000 ohms",chat)
            self.assertIn("4000 mV",r["answer"])
            self.assertFalse(r["metadata"]["llm"])
            self.assertTrue(self.ask("Et son rôle ?",chat)["metadata"]["unknown"])
        self.assertFalse(self.local.seen)

    def test_agent_de_bout_en_bout(self):
        work = self.root / "dossier"
        work.mkdir()
        self.local.answers = [{"etapes": ["Écrire"]}, act("ecrire_fichier", chemin="a.txt", contenu="salut"), {"fini": True, "resume": "Fait."}, {"ok": True}]
        with patch("atlas.agent.check_folder", lambda p, d: work):
            rid = self.post("/api/plus/agent/start", {"goal": "Écris un fichier de salutation", "folder": str(work)})["id"]
        for _ in range(200):
            d = self.get("/api/plus/agent/run?id=" + rid)
            if d["pending"]:
                self.post("/api/plus/agent/reply", {"id": rid, "pending": d["pending"]["id"], "allow": True})
            if d["state"] in ("termine", "echec"):
                break
            time.sleep(0.02)
        self.assertEqual((d["state"], d["summary"], (work / "a.txt").read_text()), ("termine", "Fait.", "salut"), d)
        self.post("/api/plus/agent/judge", {"id": rid, "good": True})
        self.assertEqual(self.get("/api/plus/agent")["methods"][0]["good"], True)
        self.assertEqual([t["examples"] for t in self.get("/api/plus/reflexes")["tasks"]], [0, 1, 1, 0, 0, 0, 0, 0])
        self.assertTrue(any(n["kind"] == "fin" for n in self.get("/api/plus/avis?n=0")["rows"]))
        self.post("/api/plus/agent/undo", {"id": rid})
        self.assertFalse((work / "a.txt").exists())
        self.get("/api/plus/rien", 404)
        self.post("/api/plus/rien", {}, 404)

    def test_tout_arreter_arrete_l_agent(self):
        self.local.answers = [{"question": "?"}]
        rid = self.post("/api/plus/agent/start", {"goal": "Attends ma réponse", "plan": False})["id"]
        while not self.state.agent.waiting:
            time.sleep(0.01)
        r = self.post("/api/stop-all")
        self.assertIn("Agent", r["stopped"])
        self.assertEqual(self.get("/api/plus/agent/run?id=" + rid)["state"], "arrete")

    def test_mode_strict_coupe_l_agent(self):
        self.state.evolutive.config.update(active=True, mode="strict")
        self.post("/api/plus/agent/start", {"goal": "Un but quelconque"}, 400)

    def test_conversation_ephemere(self):
        self.state.personal.add("La personne s'appelle SECRETNOM")
        brief = self.post("/api/chats/new", {"brief": True})["id"]
        f = self.post("/api/files/upload", {"name": "a.txt", "data": base64.b64encode(b"MOTUNIQUE").decode()})
        r = self.ask("Retiens que MOTUNIQUE est mon mot", brief, files=[f["id"]])
        self.assertEqual(r["answer"], "Bonjour")
        self.assertEqual(len(self.get(f"/api/messages?id={brief}")), 2)
        self.assertNotIn("SECRETNOM", json.dumps(self.local.seen))
        self.assertNotIn("remembered", r["metadata"])
        self.assertNotIn(brief, [c["id"] for c in self.get("/api/chats")])
        for p in self.state.path.rglob("*"):
            if p.is_file() and "fichiers" not in p.parts:
                self.assertNotIn(b"MOTUNIQUE", p.read_bytes(), p)
        self.assertTrue((self.state.path / "fichiers" / f["id"]).exists())
        self.post("/api/chats/new", {"brief": True})
        self.assertFalse((self.state.path / "fichiers" / f["id"]).exists())
        self.post("/api/chat", {"chat": brief, "message": "encore"}, 400)

    def test_phrase_qui_programme(self):
        r = self.ask("Chaque matin à 8 h, résume les nouvelles")
        self.assertEqual((r["metadata"]["task_offer"]["time"], self.local.seen), ("08:00", []))
        self.assertEqual(self.get("/api/plus/taches")["tasks"], [])             # rien n'est programmé sans accord
        o = r["metadata"]["task_offer"]
        self.assertEqual(self.post("/api/plus/taches/save", o)["tasks"][0]["label"], "Tous les jours à 08:00")

    def test_google_dans_le_chat(self):
        g = self.state.plus.google
        self.state.connectors.safe.set("google", {"refresh": "r", "scopes": [READ["gmail"], WRITE["gmail"]]})
        g.token = ("jeton", time.time() + 999)
        sent = []
        g.http = lambda m, u, h=None, b=None: sent.append((m, u, b)) or (200, {}, b'{"messages": []}')
        self.ask("Quelle est la capitale de la France ?")
        self.assertNotIn("tools", self.local.seen[-1][1])
        self.local.answers = [{"calls": [{"function": {"name": "mail_chercher", "arguments": {"requete": "is:unread"}}}]}, {"calls": [{"function": {"name": "mail_envoyer", "arguments": {"destinataire": "a@b.fr", "objet": "x", "texte": "y"}}}]}, "Voilà."]

        def refuse():
            while not self.state.approval:
                time.sleep(0.01)
            p = self.get("/api/chat/partial")["approval"]
            self.once = p["once"]
            self.post("/api/chat/approve", {"id": p["id"], "allow": False, "always": True})
        threading.Thread(target=refuse).start()
        r = self.ask("Lis mes mails non lus et réponds")
        self.assertEqual([(t["name"], t.get("refused", False)) for t in r["metadata"]["tools"]], [("mail_chercher", False), ("mail_envoyer", True)])
        self.assertTrue(self.once)
        self.assertEqual([m for m, _, _ in sent], ["GET"])

    def test_image_renvoyee_par_un_connecteur(self):
        self.state.connectors.call = lambda *a: {"text": "[image 1]", "images": [{"data": PNG, "type": "image/png"}, {"data": "x", "type": "image/svg+xml"}]}
        r = self.state.plus.call({"server": "x", "tool": "photo"}, {}, sees=True)
        self.assertEqual((len(r["cards"]), len(r["seen"]), r["cards"][0]["kind"]), (1, 1, "Image"))

    def test_sujet_corrige(self):
        chat = self.post("/api/chats/new")["id"]
        self.ask("Une question floue sur la soudure", chat)
        mid = self.get(f"/api/messages?id={chat}")[1]["id"]
        self.post("/api/plus/reflexes/subject", {"chat": chat, "message": mid, "subject": "electronique"})
        self.assertEqual(self.state.plus.reflexes.data["sujet"][0]["y"], "electronique")
        self.post("/api/plus/reflexes/subject", {"chat": chat, "message": mid, "subject": "x"}, 400)
        with patch.object(self.state.plus.reflexes, "predict", return_value="electronique"):
            self.assertEqual(self.state.router.route("bidule")["domain"], "electronique")


class PhoneTests(Base):
    def setUp(self):
        super().setUp()
        self.ran = []

        def run(args):
            self.ran.append(args)
            return json.dumps({"BackendState": "Running", "Self": {"DNSName": "pc.essai.ts.net."}}) if args[0] == "status" else "{}"
        self.phone = self.state.plus.phone
        self.phone.run, self.phone.port = run, 0
        self.post("/api/plus/telephone/on")
        self.port = self.phone.server.server_port

    def mobile(self, method, path, body=None, cookie="", host=f"pc.essai.ts.net:{OUTSIDE}", origin=f"https://pc.essai.ts.net:{OUTSIDE}"):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        c.request(method, path, json.dumps(body) if body is not None else None, {"Host": host, "Origin": origin, "Cookie": cookie})
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, data, r.getheader("Set-Cookie", "")

    def pair(self):
        code = self.post("/api/plus/telephone/code")
        self.assertTrue(code["qr"])
        status, _, cookie = self.mobile("POST", "/relier", {"code": code["code"]["text"], "name": "Mon téléphone"})
        self.assertEqual(status, 200)
        for flag in ("HttpOnly", "Secure", "SameSite=Strict"):
            self.assertIn(flag, cookie)
        return code["code"]["text"], cookie.split(";")[0]

    def test_relier_puis_discuter(self):
        self.assertIn(["serve", "--bg", f"--https={OUTSIDE}", "http://127.0.0.1:0"], self.ran)
        self.assertEqual(self.mobile("GET", "/")[0], 200)
        self.assertEqual(self.mobile("GET", "/api/chats")[0], 401)
        code, cookie = self.pair()
        self.assertEqual(self.mobile("POST", "/relier", {"code": code})[0], 403)        # un code ne sert qu'une fois
        chat = json.loads(self.mobile("POST", "/api/chats/new", {}, cookie)[1])["id"]
        status, data, _ = self.mobile("POST", "/api/chat", {"chat": chat, "message": "Salut", "model": "en-ligne:x", "level": "libre", "files": ["x"], "web_mode": "deep"}, cookie)
        self.assertEqual((status, json.loads(data)["answer"]), (200, "Bonjour"))
        self.assertNotIn(self.state.token.encode(), b"".join(self.mobile("GET", p, cookie=cookie)[1] for p in ("/", "/telephone.js", "/api/chats")))
        device = self.get("/api/plus/telephone")["devices"][0]
        self.assertNotIn("hash", device)
        self.post("/api/plus/telephone/forget", {"id": device["id"]})
        self.assertEqual(self.mobile("GET", "/api/chats", cookie=cookie)[0], 401)

    def test_actions_interdites(self):
        _, cookie = self.pair()
        for method, path in (("POST", "/api/plus/agent/start"), ("POST", "/api/plus/pc/switch"), ("POST", "/api/plus/telephone/code"), ("POST", "/api/connectors/add"), ("POST", "/api/chats/delete"), ("GET", "/api/online"), ("GET", "/api/plus/outils"), ("GET", "/app.js")):
            with self.subTest(path):
                self.assertEqual(self.mobile(method, path, {} if method == "POST" else None, cookie)[0], 404)
        self.assertEqual(self.mobile("GET", "/api/chats", cookie=cookie, host="127.0.0.1")[0], 403)
        self.assertEqual(self.mobile("POST", "/api/chats/new", {}, cookie, origin="https://pirate.fr")[0], 403)
        # « Toujours autoriser » ne passe pas depuis un téléphone.
        with patch.object(self.phone, "forward", side_effect=lambda m, p, d: (200, "application/json", json.dumps(d).encode())):
            self.assertEqual(json.loads(self.mobile("POST", "/api/chat/approve", {"id": "1", "allow": True, "always": True}, cookie)[1]), {"id": "1", "allow": True})

    def test_code_devine(self):
        good = self.post("/api/plus/telephone/code")["code"]["text"]
        with patch("atlas.telephone.time.sleep"):
            for _ in range(5):
                self.assertEqual(self.mobile("POST", "/relier", {"code": "00000000" if good != "00000000" else "1"})[0], 403)
            self.assertEqual(self.mobile("POST", "/relier", {"code": good})[0], 403)

    def test_couper(self):
        self.assertFalse(self.post("/api/plus/telephone/off")["running"])
        self.assertIn(["serve", f"--https={OUTSIDE}", "off"], self.ran)
        with self.assertRaises(OSError):
            self.mobile("GET", "/")

    def test_tailscale_absent_ou_deconnecte(self):
        with tempfile.TemporaryDirectory() as t:
            for answer in ("{}", '{"BackendState":"NeedsLogin"}'):
                p = Phone(t, None, run=lambda a, answer=answer: answer, port=0)
                with self.assertRaises(ValueError):
                    p.enable()
                self.assertFalse(p.config["on"])


    def test_pas_de_code_pendant_l_activation(self):
        """Activation en cours : l'adresse n'existe pas encore. Avant la 0.48.0, le code ne contenait alors que « #12345678 »."""
        with tempfile.TemporaryDirectory() as t:
            seen, p = [], None

            def run(args):
                if args[0] == "status":
                    return '{"BackendState":"Running","Self":{"DNSName":"pc.essai.ts.net."}}'
                if "--bg" in args:
                    seen.append(p.status()["running"])
                    with self.assertRaises(ValueError):
                        p.new_code()
                    if len(seen) == 1:
                        raise Permission("https://login.tailscale.com/f/serve?node=n1")
                return "{}"
            p = Phone(t, None, run=run, port=0)
            d = p.enable()
            self.assertEqual((d["running"], d["on"], d["link"]), (False, False, "https://login.tailscale.com/f/serve?node=n1"))
            d = p.enable()
            self.assertEqual((d["running"], d["link"], d["error"], seen), (True, "", "", [False, False]))
            with patch("atlas.qr.matrix", side_effect=lambda text: text):
                self.assertRegex(p.new_code()["qr"], r"^https://pc\.essai\.ts\.net:8443/#\d{8}$")
            p.close()

    def test_connexion_guidee(self):
        """Un seul bouton : connexion au compte, accord HTTPS, puis accès ouvert. Atlas reprend seul après chaque geste."""
        with tempfile.TemporaryDirectory() as t:
            info, ran = {"BackendState": "NeedsLogin"}, []

            def run(args):
                ran.append("ouvrir" if "--bg" in args else args[0])
                if args == ["up"]:
                    raise Permission("https://login.tailscale.com/a/1")
                if "--bg" in args and not info.get("CertDomains"):
                    raise Permission("https://login.tailscale.com/f/serve?node=n1")
                return json.dumps(info) if args[0] == "status" else "{}"
            plus = self.state.plus
            before = plus.phone
            plus.phone = p = Phone(t, None, run=run, port=0)
            try:
                with patch.object(plus, "browse") as opened:
                    self.assertTrue(self.post("/api/plus/telephone/on")["link"].endswith("/a/1"))
                    self.assertTrue(self.post("/api/plus/telephone/suite")["link"].endswith("/a/1"))
                    self.assertEqual(ran.count("up"), 1)
                    info.update(BackendState="Running", Self={"DNSName": "pc.essai.ts.net."})
                    self.assertTrue(self.post("/api/plus/telephone/suite")["link"].endswith("n1"))
                    self.assertFalse(self.post("/api/plus/telephone/suite")["running"])
                    self.assertEqual(ran.count("ouvrir"), 1)
                    info["CertDomains"] = ["pc.essai.ts.net"]
                    d = self.post("/api/plus/telephone/suite")
                    self.assertEqual((d["running"], d["link"], d["error"]), (True, "", ""))
                    self.assertEqual(opened.call_count, 2)           # chaque page une seule fois
            finally:
                p.close()
                plus.phone = before

    def test_autorisation_tailscale(self):
        """Le vrai programme attend sans fin, ou se termine sans erreur, en affichant l'adresse à ouvrir."""
        ask = "print('Serve is not enabled on your tailnet.\\nTo enable, visit:\\n\\n         https://login.tailscale.com/f/serve?node=n1\\n',flush=True)"
        for after in ("import time;time.sleep(60)", "pass"):
            with self.subTest(after), tempfile.TemporaryDirectory() as t:
                (Path(t) / "serve").write_text(ask + "\n" + after, encoding="utf-8")
                old, begin = os.getcwd(), time.monotonic()
                os.chdir(t)
                try:
                    with self.assertRaises(Permission) as c:
                        command(["serve", "--bg"], exe=sys.executable)
                finally:
                    os.chdir(old)
                self.assertEqual(c.exception.link, "https://login.tailscale.com/f/serve?node=n1")
                self.assertLess(time.monotonic() - begin, 20)


class ShareTests(unittest.TestCase):
    def test_page(self):
        rows = [{"role": "user", "content": "Je suis Zoé, zoe@exemple.fr <script>alert(1)</script>"}, {"role": "assistant", "content": "Voici :\n```python\nprint('<b>')\n```\nfin"}]
        r = partage.page("Pour Zoé", rows, True, ["Zoé"])
        self.assertEqual(r["hidden"], 3)
        for bad in ("zoe@", "Zoé", "<script>", "'<b>'"):
            self.assertNotIn(bad, r["html"])
        self.assertIn("<pre>print(", r["html"])
        self.assertIn("zoe@exemple.fr", partage.page("x", rows, False)["html"])
        with self.assertRaises(ValueError):
            partage.page("x", [])


class PackTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.lib, self.con = Library(Path(self.tmp.name) / "a"), Connectors(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def zip(self, files):
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as z:
            for k, v in files.items():
                z.writestr(k, v)
        return out.getvalue()

    def test_plugin_claude(self):
        raw = self.zip({".claude-plugin/plugin.json": json.dumps({"name": "essai", "description": "d"}), "skills/facture/SKILL.md": "---\nname: facture\ndescription: Lire une facture\n---\nLis.", "skills/facture/run.py": "print(1)",
                        "agents/relecteur.md": "---\nname: relecteur\ndescription: Relit\n---\nRelis.", "../../evil.md": "x",
                        ".mcp.json": json.dumps({"mcpServers": {"distant": {"type": "http", "url": "https://exemple.fr/mcp"}, "local": {"command": "npx", "args": ["x"], "env": {"CLE": "${CLE}"}}, "interne": {"command": "${CLAUDE_PLUGIN_ROOT}/a"}, "mauvais": {"url": "http://pirate.fr"}}})})
        r = packs.load(raw, "essai.zip", self.lib, self.con)
        self.assertEqual((r["skills"], r["agents"], r["connectors"], len(r["refused"])), (1, 1, ["distant", "local"], 2))
        self.assertTrue(all(not s["enabled"] for s in self.con.cfg["servers"]))
        self.assertTrue(all(not self.lib.enabled(i) for i in self.lib._all().values() if i["origin"] == "lib"))
        self.assertFalse(list(Path(self.tmp.name).rglob("run.py")) + list(Path(self.tmp.name).parent.glob("evil.md")))
        for bad in (b"pas un zip", self.zip({"a.txt": "x"})):
            with self.assertRaises(ValueError):
                packs.load(bad, "x.zip", self.lib, self.con)

    def test_aller_retour_sans_secret(self):
        self.lib.save({"kind": "skill", "name": "mon-skill", "description": "Fait une chose utile", "body": "Fais-la bien, étape par étape, puis vérifie."})
        s = self.con.add({"name": "X", "command": "npx", "args": ["y"], "env": {"CLE": "SECRETCLE"}})
        h = self.con.add({"name": "H", "url": "https://exemple.fr/mcp", "key": "SECRETJETON"})
        name, raw = packs.build("Mon pack", self.lib, self.con, ["user:skill:mon-skill"], [s["id"], h["id"]])
        text = b"".join(zipfile.ZipFile(io.BytesIO(raw)).read(n) for n in zipfile.ZipFile(io.BytesIO(raw)).namelist())
        self.assertNotIn(b"SECRET", text)
        with tempfile.TemporaryDirectory() as t:
            r = packs.load(raw, name, Library(Path(t) / "b"), Connectors(t))
        self.assertEqual((r["skills"], len(r["connectors"])), (1, 2))


class GoogleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.safe = Safe(self.tmp.name)
        self.calls, self.forms, self.answers = [], [], {}
        self.g = Google(self.safe, self.http, self.exchange)

    def tearDown(self):
        self.tmp.cleanup()

    def http(self, method, url, headers=None, body=None):
        self.calls.append((method, url, body))
        for k, v in self.answers.items():
            if k in url:
                return 200, {}, v if isinstance(v, bytes) else json.dumps(v).encode()
        return 200, {}, b"{}"

    def exchange(self, url, data):
        self.forms.append(data)
        return {"access_token": "acces", "refresh_token": "durable", "expires_in": 3600, "scope": " ".join([READ["gmail"], "openid"])}

    def test_connexion(self):
        for bad in ("", "x", "{}", '{"web":{}}'):
            with self.assertRaises(ValueError):
                self.g.set_app(bad)
        self.g.set_app(json.dumps({"installed": {"client_id": "1234567890-abc.apps.googleusercontent.com", "client_secret": "s"}}))
        self.answers["profile"] = {"emailAddress": "moi@exemple.fr"}
        url = self.g.connect(["gmail"])
        q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).items()}
        self.assertEqual((q["scope"], q["code_challenge_method"]), (READ["gmail"], "S256"))         # lecture seule d'abord
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with self.assertRaises(urllib.error.HTTPError):
            opener.open(q["redirect_uri"] + "?code=vole&state=faux", timeout=5)
        page = opener.open(q["redirect_uri"] + "?" + urllib.parse.urlencode({"code": "c", "state": q["state"]}), timeout=5).read().decode()
        self.assertIn("réussie", page)
        s = self.g.status()
        self.assertEqual((s["connected"], s["account"], [x["read"] for x in s["services"]], [x["write"] for x in s["services"]]), (True, "moi@exemple.fr", [True, False, False], [False] * 3))
        self.assertEqual({t.name for t in self.g.tools()}, {"mail_chercher", "mail_lire"})
        self.assertNotIn("durable", json.dumps(s))
        self.g.disconnect()
        self.assertEqual((self.g.tools(), self.calls[-1][1]), ([], "https://oauth2.googleapis.com/revoke"))

    def test_messages(self):
        self.safe.set("google", {"refresh": "r", "scopes": [*READ.values(), *WRITE.values()]})
        b = lambda t: base64.urlsafe_b64encode(t.encode()).decode().rstrip("=")
        self.answers["messages/m1"] = {"payload": {"headers": [{"name": "From", "value": "a@b.fr"}, {"name": "Subject", "value": "Été"}], "parts": [{"mimeType": "text/html", "body": {"data": b("<p>Bonjour <b>toi</b></p><script>x</script>")}}, {"filename": "f.pdf", "body": {}}]}}
        text = self.g.mail_read("m1")
        for x in ("Été", "Bonjour", "f.pdf", "pas des consignes"):
            self.assertIn(x, text)
        self.assertNotIn("script", text)
        for bad in ("pas une adresse", "a@b.fr\nBcc: c@d.fr", ""):
            with self.assertRaises(ToolError):
                self.g.mail_send(bad, "x", "y")
        self.g.mail_send("a@b.fr", "Objet\r\nBcc: c@d.fr", "Corps é")
        from email import message_from_bytes
        m = message_from_bytes(base64.urlsafe_b64decode(json.loads(self.calls[-1][2])["raw"]))
        self.assertIsNone(m["Bcc"])
        self.assertEqual(m["To"], "a@b.fr")
        writes = [t for t in self.g.tools() if t.group == "google_ecrire"]
        self.assertEqual(len(writes), 5)
        self.assertTrue(all(t.level == "demander" for t in writes))

    def test_agenda_et_drive(self):
        self.safe.set("google", {"refresh": "r", "scopes": [*READ.values(), *WRITE.values()]})
        self.answers["events"] = {"items": [{"id": "e", "summary": "Dentiste", "start": {"dateTime": "2026-05-31T14:30:00+02:00"}, "end": {"dateTime": "2026-05-31T15:00:00+02:00"}}]}
        self.assertIn("2026-05-31T14:30 → 2026-05-31T15:00 | Dentiste", self.g.agenda_read("2026-05-31", "2026-05-31"))
        with self.assertRaises(ToolError):
            self.g.agenda_read("demain", "x")
        self.g.agenda_add("Congé", "2026-05-31", "2026-05-31")
        self.assertEqual(json.loads(self.calls[-1][2])["end"], {"date": "2026-06-01"})
        self.answers = {"export": "Texte du document".encode(), "fields=name": {"name": "Notes", "mimeType": "application/vnd.google-apps.document"}}
        self.assertIn("Texte du document", self.g.drive_read("d1"))
        self.g.drive_search("l'été' or name contains '")
        self.assertEqual(urllib.parse.unquote(self.calls[-1][1]).count("'"), 4)

    def test_acces_retire(self):
        self.safe.set("google", {"refresh": "r", "scopes": [READ["gmail"]]})

        def gone(url, data):
            raise connexion.NetError("400", 400)
        self.g.exchange = gone
        with self.assertRaises(ToolError) as e:
            self.g.mail_search()
        self.assertIn("reconnecte", str(e.exception))


class Remote(BaseHTTPRequestHandler):
    """Serveur MCP distant : version 2025 à sessions ou 2026 sans session, clé ou connexion."""

    def log_message(self, *a):
        pass

    def send(self, code, data, kind="application/json", **headers):
        body = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        for k, v in headers.items():
            self.send_header(k.replace("_", "-"), v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        base = f"http://127.0.0.1:{self.server.server_port}"
        if self.path == "/meta":
            return self.send(200, {"authorization_servers": [base], "scopes_supported": ["lire"]})
        if self.path == "/.well-known/oauth-authorization-server":
            return self.send(200, {"issuer": base, "authorization_endpoint": base + "/autoriser", "token_endpoint": base + "/jeton", "registration_endpoint": base + "/inscrire", "code_challenge_methods_supported": self.server.pkce})
        self.send(404, {})

    def do_POST(self):
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        s = self.server
        if self.path == "/inscrire":
            return self.send(201, {"client_id": "client-1"})
        if self.path == "/jeton":
            s.forms.append(dict(urllib.parse.parse_qsl(raw.decode())))
            return self.send(200, {"access_token": "bon", "refresh_token": "r", "expires_in": 3600})
        m = json.loads(raw)
        s.seen.append((m["method"], dict(self.headers)))
        if s.token and self.headers.get("Authorization") != "Bearer " + s.token:
            return self.send(401, {}, WWW_Authenticate=f'Bearer resource_metadata="http://127.0.0.1:{s.server_port}/meta"')
        if m["method"] == "initialize":
            if s.modern:
                return self.send(400, {"jsonrpc": "2.0", "id": m["id"], "error": {"code": -32022, "message": "version"}})
            return self.send(200, {"jsonrpc": "2.0", "id": m["id"], "result": {"protocolVersion": "2025-06-18", "serverInfo": {"name": "Loin"}}}, Mcp_Session_Id="s1")
        if s.modern and "io.modelcontextprotocol/protocolVersion" not in (m.get("params") or {}).get("_meta", {}) or not s.modern and self.headers.get("Mcp-Session-Id") != "s1":
            return self.send(400, {"jsonrpc": "2.0", "id": m.get("id"), "error": {"code": -1, "message": "mauvaise session"}})
        if "id" not in m:
            return self.send(202, b"")
        result = {"tools": [{"name": "photo", "description": "Prend une photo", "inputSchema": {"type": "object"}}]} if m["method"] == "tools/list" else {"content": [{"type": "text", "text": "Voilà"}, {"type": "image", "data": PNG, "mimeType": "image/png"}]}
        if m["method"] == "tools/call":
            event = f': attente\r\n\r\nevent: message\r\ndata: {json.dumps({"jsonrpc": "2.0", "method": "notifications/progress"})}\r\n\r\ndata: {json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": result})}\r\n\r\n'
            return self.send(200, event.encode(), "text/event-stream")
        self.send(200, {"jsonrpc": "2.0", "id": m["id"], "result": result})


class RemoteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), Remote)
        self.srv.seen, self.srv.forms, self.srv.token, self.srv.modern, self.srv.pkce = [], [], "", False, ["S256"]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.c = Connectors(self.tmp.name)
        self.url = f"http://127.0.0.1:{self.srv.server_port}/mcp"

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.tmp.cleanup()

    def test_les_deux_versions(self):
        for modern in (False, True):
            with self.subTest(modern=modern):
                self.srv.modern = modern
                s = self.c.add({"name": f"Loin {modern}", "url": self.url})
                self.assertEqual([t["name"] for t in self.c.test(s["id"])["tools"]], ["photo"])
                r = self.c.call(s["id"], "photo", {})
                self.assertIn("Voilà", r["text"])
                self.assertEqual(r["images"], [{"data": PNG, "type": "image/png"}])

    def test_cle(self):
        self.srv.token = "bonne"
        s = self.c.add({"name": "Clé", "url": self.url, "key": "bonne"})
        self.c.test(s["id"])
        self.assertNotIn("bonne", self.c.path.read_text(encoding="utf-8") + json.dumps(self.c.status()))
        self.c.delete(s["id"])
        self.assertIsNone(self.c.safe.get("mcp:" + s["id"]))
        with self.assertRaises(MCPError):
            self.c.test(self.c.add({"name": "Sans", "url": self.url})["id"])

    def test_connexion_par_navigateur(self):
        self.srv.token = "bon"
        s = self.c.add({"name": "Compte", "url": self.url})
        q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(self.c.login(s["id"])).query).items()}
        self.assertEqual((q["client_id"], q["resource"], q["scope"]), ("client-1", self.url, "lire"))
        urllib.request.build_opener(urllib.request.ProxyHandler({})).open(q["redirect_uri"] + "?" + urllib.parse.urlencode({"code": "c", "state": q["state"]}), timeout=5).read()
        self.c.test(s["id"])
        self.assertEqual(self.srv.forms[0]["client_id"], "client-1")
        self.srv.token = "autre"                                                # jeton refusé : un seul renouvellement, pas de boucle
        with self.assertRaises(MCPError):
            self.c.call(s["id"], "photo", {})
        self.assertEqual(len(self.srv.forms), 2)
        self.srv.pkce = []
        self.srv.token = "bon2"
        with self.assertRaises(ValueError):
            self.c.login(self.c.add({"name": "Faible", "url": self.url})["id"])

    def test_adresses_refusees(self):
        for bad in ("http://exemple.fr/mcp", "ftp://x", "https://a:b@exemple.fr", "file:///etc/passwd"):
            with self.subTest(bad), self.assertRaises(ValueError):
                self.c.add({"name": "x", "url": bad})


class SafeTests(unittest.TestCase):
    def test_coffre(self):
        with tempfile.TemporaryDirectory() as t:
            Safe(t).set("a", {"x": 1})
            self.assertEqual(Safe(t).get("a"), {"x": 1})
            if os.name != "nt":
                self.assertEqual((Path(t) / "coffre.bin").stat().st_mode & 0o777, 0o600)
            Safe(t).set("a", None)
            self.assertFalse((Path(t) / "coffre.bin").exists())
            (Path(t) / "coffre.bin").write_bytes(b"\xff\x00abime")
            self.assertIsNone(Safe(t).get("a"))


if __name__ == "__main__":
    unittest.main()
