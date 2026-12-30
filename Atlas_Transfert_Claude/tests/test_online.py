"""v0.12.0 : routeur interne et connexions gratuites. Un faux serveur local remplace tous les fournisseurs."""
import http.client
import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from atlas import memory_training
from atlas.connexions import CONNEXIONS
from atlas.lessons import Lessons
from atlas.memory import Memory
from atlas.ollama import OllamaError
from atlas.online import AUTO, Online, find_secret, local_only, task_kind, write_env
from atlas.server import AppServer, Handler, State

KEY = "cle-gratuite-" + "a" * 32 + "WXYZ"
ACCOUNT = "0123456789abcdef" * 2
GROQ = "en-ligne:groq/openai/gpt-oss-120b"
CLOUD = "en-ligne:cloudflare/@cf/openai/gpt-oss-120b"
OVH = "en-ligne:ovh/DeepSeek-V4.1-Flash-1017"


class Provider(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, data, headers=()):
        raw = json.dumps(data).encode()
        self.send_response(code)
        for k, v in headers:
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        self.server.gets.append(self.path)
        self.reply(200, {"data": self.server.lists.get(self.path.split("/")[1], [])})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        provider, auth = self.path.split("/")[1], self.headers.get("Authorization")
        self.server.posts.append({**body, "_provider": provider, "_auth": auth, "_path": self.path})
        if CONNEXIONS[provider].key_name and auth != "Bearer " + KEY:
            return self.reply(401, {"error": {"message": "bad key " + str(auth)[7:]}})
        mode = self.server.modes.get(provider, self.server.modes.get("*", ""))
        if isinstance(mode, int):
            return self.reply(mode, {"error": {"message": "refus"}}, [("Retry-After", "30")] if mode == 429 else ())
        if mode == "redirection":
            return self.reply(302, {}, [("Location", "/ailleurs")])
        if mode == "option" and "reasoning_effort" in body:
            return self.reply(400, {"error": {"message": "unknown field"}})
        if not body.get("stream"):
            return self.reply(200, {"choices": [{"message": {"content": "Bonjour"}}]})
        self.send_response(200)
        self.end_headers()

        def send(x):
            self.wfile.write(("data: " + (x if isinstance(x, str) else json.dumps(x)) + "\n\n").encode())
            self.wfile.flush()
        self.wfile.write(b": attente\n\n")
        text = '{"search": true, "query": "python"}' if "routeur de recherche" in body["messages"][0]["content"] else "Bonjour"
        send({"choices": [{"delta": {"content": text}}]})
        if mode == "erreur":
            return send({"error": {"message": "panne"}, "choices": [{"finish_reason": "error"}]})
        if mode == "attente":
            self.server.release.wait(5)
        send({"choices": [{"delta": {"content": " toi"} if text == "Bonjour" else {}, "finish_reason": "length" if mode == "coupe" else "stop"}]})
        if mode != "sans releve":
            send({"choices": [], "usage": {"prompt_tokens": 10, "completion_tokens": 20}})
            send("[DONE]")


class Engine:
    STOPPED = "[arrêt]"

    def __init__(self):
        self.cancel_event = threading.Event()
        self.partial = self.partial_thinking = ""
        self.local_calls = []

    def resolve(self, name, ctx=0, predict=0):
        return "qwen-local", 8192, 2048, {}

    def chat(self, model, messages, **kw):
        self.local_calls.append((model, messages))
        return "réponse locale"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), Provider)
        self.srv.daemon_threads = True
        self.srv.gets, self.srv.posts, self.srv.modes, self.srv.release = [], [], {}, threading.Event()
        self.srv.lists = {}
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{self.srv.server_port}/"
        names = {n for c in CONNEXIONS.values() for n in (c.key_name, c.account_name)}
        self.patches = [patch.object(c, "base", base + c.id + ("/{account}" if c.account_name else "")) for c in CONNEXIONS.values()]
        self.patches.append(patch.dict(os.environ, {k: v for k, v in os.environ.items() if k not in names}, clear=True))
        for p in self.patches:
            p.start()

    def tearDown(self):
        self.srv.release.set()
        self.srv.shutdown()
        self.srv.server_close()
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()


class OnlineTests(Base):
    def setUp(self):
        super().setUp()
        self.memory = Memory(self.root / "a.db")
        self.env = self.root / ".env"
        self.env.write_text("# note\nATLAS_GITHUB_TOKEN=garde\n", encoding="utf-8")
        self.o = Online(self.root, self.memory, self.env)
        self.engine = Engine()

    def ready(self, *providers):
        for p in providers:
            self.o.set_key(p, KEY, ACCOUNT)
        self.o.configure({"enabled": True})
        self.srv.posts.clear()

    def ask(self, text="Salut", model=AUTO, purpose="test", **kw):
        with self.o.allow(purpose) as scope:
            return self.o.chat(self.engine, model, [{"role": "user", "content": text}], **kw), scope

    def test_coupe_par_defaut(self):
        self.assertFalse(self.o.status()["config"]["enabled"])
        self.assertEqual(self.o.choices(), [])
        with self.assertRaises(OllamaError):
            self.o.resolve(AUTO)
        with self.assertRaises(OllamaError):
            self.ask()
        self.assertEqual(self.srv.posts, [])

    def test_ovh_sans_cle(self):
        self.ready()
        names = [c["name"] for c in self.o.choices()]
        self.assertEqual(names[0], AUTO)
        self.assertTrue(all(n.startswith("en-ligne:ovh/") for n in names[1:]))
        answer, scope = self.ask("Écris une fonction Python")
        self.assertEqual((answer, self.engine.partial), ("Bonjour toi", "Bonjour toi"))
        self.assertEqual(scope["used"][0]["provider"], "OVHcloud")
        self.assertEqual((self.srv.posts[0]["_auth"], self.srv.posts[0]["model"]), (None, "DeepSeek-V4.1-Flash-1017"))
        with self.assertRaises(ValueError):   # une clé OVH activerait la facturation
            self.o.set_key("ovh", KEY)

    def test_cle_verifiee_cachee_et_env_preserve(self):
        with self.assertRaises(OllamaError) as e:
            self.o.set_key("groq", "mauvaise-cle-inventee")
        self.assertNotIn("mauvaise-cle-inventee", str(e.exception))
        self.assertNotIn("mauvaise", self.env.read_text())
        self.ready("groq")
        self.assertIn("ATLAS_GITHUB_TOKEN=garde", self.env.read_text())
        self.assertNotIn(KEY, json.dumps(self.o.status()))
        self.assertEqual(next(p for p in self.o.status()["providers"] if p["id"] == "groq")["hint"], "…WXYZ")
        self.o.set_key("groq", "")
        self.assertEqual(self.env.read_text(), "# note\nATLAS_GITHUB_TOKEN=garde\n")
        with self.assertRaises(ValueError):
            self.o.set_key("groq", KEY + "\nATLAS_UPDATE_REPO=pirate/x")

    def test_compte_cloudflare(self):
        for bad in ("", "../../autre", "x" * 32):
            with self.assertRaises(ValueError):
                self.o.set_key("cloudflare", KEY, bad)
        self.assertEqual(self.srv.posts, [])
        self.ready("cloudflare")
        self.ask(model=CLOUD)
        self.assertEqual(self.srv.posts[0]["_path"], f"/cloudflare/{ACCOUNT}/chat/completions")
        self.o.set_key("cloudflare", "")
        self.assertNotIn("CLOUDFLARE", self.env.read_text())

    def test_tester_la_connexion(self):
        self.assertIn("OVHcloud répond", self.o.test("ovh")["tested"])
        self.assertEqual([m["content"] for m in self.srv.posts[0]["messages"]], ["Bonjour"])
        with self.assertRaises(ValueError):
            self.o.test("groq")

    def test_choix_selon_la_demande(self):
        def kind(text, **kw):
            return task_kind([{"role": "user", "content": text}], **kw)
        self.assertEqual(kind("Corrige ce script Python"), "code")
        self.assertEqual(kind("Pourquoi le ciel est bleu ?"), "raisonnement")
        self.assertEqual(kind("Salut"), "rapide")
        self.assertEqual(kind("Raconte. " * 30), "general")
        self.assertEqual(kind("x", purpose="studio"), "code")
        self.assertEqual(kind("Salut\n\n--- FICHIERS JOINTS ---\npython"), "rapide")
        self.ready("groq")
        self.assertEqual(self.ask("Salut")[1]["used"][0]["provider"], "Groq")                   # rapide
        self.assertEqual(self.ask("Écris un script Python")[1]["used"][0]["provider"], "OVHcloud")   # code

    def test_bascule_puis_secours_local(self):
        self.ready("groq")
        self.srv.modes["groq"] = 429
        answer, scope = self.ask("Salut")
        self.assertEqual((answer, scope["used"][0]["provider"]), ("Bonjour toi", "OVHcloud"))
        self.assertTrue(any("quota atteint" in x for x in scope["skipped"]))
        n = sum(p["_provider"] == "groq" for p in self.srv.posts)
        self.ask("Salut")   # en pause : les IA refusées ne sont pas rappelées
        self.assertEqual(sum(p["_provider"] == "groq" for p in self.srv.posts), n)
        for failure in (500, "erreur", 402):
            self.o.paused.clear()
            with self.memory.connect() as c:
                c.execute("DELETE FROM online_calls")
            self.srv.modes = {"*": failure}
            answer, scope = self.ask("Salut")
            self.assertEqual(answer, "réponse locale", failure)
            self.assertTrue(scope["used"][0]["local"])
            self.assertIn("qwen-local", scope["notes"][0])
            self.assertEqual(self.engine.partial, "")

    def test_ia_precise_sans_bascule(self):
        self.ready("groq")
        self.srv.modes["groq"] = 429
        with self.assertRaises(OllamaError):
            self.ask(model=GROQ)
        self.assertEqual({p["_provider"] for p in self.srv.posts}, {"groq"})

    def test_quotas_comptes_avant_envoi(self):
        self.ready()
        self.ask(model=OVH)
        self.ask(model=OVH)
        with self.assertRaises(OllamaError) as e:
            self.ask(model=OVH)   # 2 demandes par minute et par IA
        self.assertIn("minute", str(e.exception))
        self.assertEqual(len(self.srv.posts), 2)
        self.ready("cloudflare")
        with self.memory.connect() as c:
            c.execute("UPDATE online_calls SET neurons=9900 WHERE provider='cloudflare'")
        with self.assertRaises(OllamaError) as e:
            self.ask(model=CLOUD)   # le pire cas dépasserait les 10 000 neurones gratuits
        self.assertIn("jour", str(e.exception))
        self.assertEqual(self.srv.posts, [])

    def test_releve_exact_ou_estimation(self):
        self.ready("cloudflare")
        self.ask(model=CLOUD)
        with self.memory.connect() as c:
            row = c.execute("SELECT tokens,neurons FROM online_calls ORDER BY id DESC LIMIT 1").fetchone()
        self.assertEqual(row[0], 30)
        self.assertAlmostEqual(row[1], (10 * 31818 + 20 * 68182) / 1e6)
        self.srv.modes["*"] = "sans releve"
        self.ask(model=CLOUD)
        with self.memory.connect() as c:
            self.assertGreater(c.execute("SELECT tokens FROM online_calls ORDER BY id DESC LIMIT 1").fetchone()[0], 100)

    def test_demande_trop_longue_pour_une_ia(self):
        self.ready("groq")
        _, scope = self.ask("Résume : " + "mot " * 9000)
        self.assertEqual(scope["used"][0]["provider"], "OVHcloud")
        self.assertNotIn("groq", {p["_provider"] for p in self.srv.posts})
        self.assertLessEqual(self.o.resolve(GROQ)[1], 8000)

    def test_non_verifie_coupe_puis_active(self):
        self.ready()
        manual = {c.id for c in CONNEXIONS.values() if c.manual}
        self.assertTrue({c.id for c in CONNEXIONS.values() if not c.verified} <= manual)
        self.assertEqual({m["provider"] for m in self.o.models()}, {"ovh"})
        self.assertEqual(self.srv.gets, [])   # rien n'est contacté avant l'activation
        self.o.activate("llm7", True)
        self.assertIn("llm7", {m["provider"] for m in self.o.models()})
        self.assertEqual(self.ask(model="en-ligne:llm7/gpt-oss:20b")[1]["used"][0]["provider"], "LLM7")
        self.assertIn("llm7", Online(self.root, self.memory, self.env).config["activated"])
        self.o.activate("llm7", False)
        self.assertEqual({m["provider"] for m in self.o.models()}, {"ovh"})
        self.o.set_key("vaaya", KEY)   # coller une clé vaut activation, la retirer coupe
        self.assertIn("vaaya", self.o.config["activated"])
        self.o.set_key("vaaya", "")
        self.assertNotIn("vaaya", self.o.config["activated"])

    def test_liste_en_direct_gratuite_seulement(self):
        self.srv.lists["blockrun"] = [
            {"id": "nvidia/nemotron-3-ultra-550b", "billing_mode": "free", "pricing": {"input": 0, "output": 0}, "context_window": 1000},
            {"id": "x/payant", "billing_mode": "paid"}, {"id": "x/annonce-gratuit", "billing_mode": "free", "pricing": {"input": "0.2"}},
            {"id": "x/arrete", "billing_mode": "free", "available": False}, {"id": "openrouter/free", "billing_mode": "free"}, "casse", {}]
        self.srv.lists["kilo"] = [{"id": "z/glm-5.3-flash:free"}, {"id": "z/glm-5.3"}, {"id": "openrouter/auto:free"}, {"id": "q/qwen3.5-4b:free"}]
        self.o.activate("blockrun", True)
        self.o.activate("kilo", True)
        found = {(m["provider"], m["id"]) for m in self.o.models() if m["provider"] != "ovh"}
        self.assertEqual(found, {("blockrun", "nvidia/nemotron-3-ultra-550b"), ("kilo", "z/glm-5.3-flash:free")})
        self.assertEqual(len(Online(self.root, self.memory, self.env).found), 2)
        self.srv.lists["kilo"] = []   # une liste vide ou en panne ne remplace pas la bonne
        self.o.refresh(CONNEXIONS["kilo"])
        self.assertEqual(self.o.found["kilo"]["models"][0]["id"], "z/glm-5.3-flash:free")

    def test_cle_avec_liste_vide_au_depart(self):
        with self.assertRaises(OllamaError):
            self.o.set_key("unorouter", KEY)
        self.srv.lists["unorouter"] = [{"id": "deepseek-v4-pro:free"}, {"id": "deepseek-v4-pro"}]
        self.o.set_key("unorouter", KEY)
        self.assertEqual([m["id"] for m in self.o.models() if m["provider"] == "unorouter"], ["deepseek-v4-pro:free"])

    def test_reponse_courte_et_nombre_d_essais(self):
        self.ready()
        self.o.activate("aihorde", True)
        self.ask(model="en-ligne:aihorde/Qwen/Qwen4-35B-A3B")
        self.assertEqual((self.srv.posts[-1]["max_tokens"], self.srv.posts[-1]["_auth"]), (512, "Bearer 0000000000"))
        self.srv.posts.clear()
        self.srv.modes["*"] = "erreur"
        self.assertEqual(self.ask()[0], "réponse locale")
        self.assertLessEqual(len(self.srv.posts), 8)

    def test_quota_du_mois(self):
        self.ready("cohere")
        with self.memory.connect() as c:
            c.executemany("INSERT INTO online_calls(ts,provider,model,purpose,tokens,neurons) VALUES(strftime('%s','now'),'cohere',?,'x',1,0)", [("a",)] * 1000)
        c = CONNEXIONS["cohere"]
        with patch.object(c, "per_minute", 0):
            self.assertIn("mois", self.o._quota_reason(c, c.models[0], 1))

    def test_chaque_hebergeur_est_explique(self):
        for p in self.o.status()["providers"]:
            self.assertTrue(p["quota"] and p["url"].startswith("https://") and p["country"], p["id"])
            self.assertTrue(all(m["label"] and m["info"] for m in p["models"]), p["id"])
            self.assertFalse(any("openrouter" in m["name"].lower() for m in p["models"]))

    def test_ia_decochee(self):
        self.ready("groq")
        self.o.configure({"excluded": [GROQ, "en-ligne:inconnue/x"]})
        self.assertEqual(self.o.config["excluded"], [GROQ])
        self.assertNotIn(GROQ, [c["name"] for c in self.o.choices()])
        with self.assertRaises(OllamaError):
            self.ask(model=GROQ)
        self.assertEqual(Online(self.root, self.memory, self.env).config["excluded"], [GROQ])

    def test_sans_autorisation_rien_ne_part(self):
        self.ready()
        with self.assertRaises(OllamaError):
            self.o.chat(self.engine, AUTO, [{"role": "user", "content": "privé"}])
        errors = []

        def other():
            try:
                self.o.chat(self.engine, AUTO, [{"role": "user", "content": "privé"}])
            except OllamaError as exc:
                errors.append(exc)
        with self.o.allow("chat"):   # l'autorisation ne vaut que pour son propre fil
            t = threading.Thread(target=other)
            t.start()
            t.join()
        self.assertEqual(len(errors), 1)
        self.assertEqual(self.srv.posts, [])
        self.assertEqual(local_only(AUTO), "auto")
        self.assertEqual(local_only("qwen3:8b"), "qwen3:8b")

    def test_secrets_jamais_envoyes(self):
        self.ready()
        for text in ("ma clé gsk_" + "a" * 30, "mot de passe : soleil", "Le mot de passe du wifi est Ab12cd!", "carte 4111 1111 1111 1111",
                     'password = "hunter2hunter2"', "FR76 3000 6000 0112 3456 7890 189", "nvapi-" + "b" * 30):
            with self.assertRaises(OllamaError, msg=text):
                self.ask(text, model=OVH)
            self.assertEqual(self.ask(text)[0], "réponse locale", text)   # le routeur répond en local
        self.assertEqual(self.srv.posts, [])
        for text in ("Explique ce qu'est un token et un mot de passe.", "password = input()", "Le mot de passe est obligatoire",
                     "num = 1234567890123456", "token = get_token()"):
            self.assertEqual(find_secret(text), "", text)

    def test_pas_de_redirection_et_option_refusee(self):
        self.ready("groq")
        self.srv.modes["groq"] = "redirection"
        with self.assertRaises(OllamaError):
            self.ask(model=GROQ)
        self.assertEqual(self.srv.gets, [])
        self.srv.modes["groq"] = "option"
        self.assertEqual(self.ask(model=GROQ)[0], "Bonjour toi")
        self.assertNotIn("reasoning_effort", self.srv.posts[-1])

    def test_json_coupe_jamais_rendu(self):
        self.ready()
        self.srv.modes["*"] = "coupe"
        self.assertEqual(self.ask(json_mode=True)[0], "réponse locale")
        self.o.paused.clear()
        with self.memory.connect() as c:
            c.execute("DELETE FROM online_calls")
        self.assertIn("continue", self.ask()[0])

    def test_couper_arrete_la_reponse(self):
        self.ready()
        self.srv.modes["*"] = "attente"
        out = []
        t = threading.Thread(target=lambda: out.append(self.ask()[0]))
        t.start()
        for _ in range(200):
            if self.engine.partial:
                break
            threading.Event().wait(.01)
        self.o.configure({"enabled": False})
        self.srv.release.set()
        t.join(5)
        self.assertTrue(out[0].endswith("[arrêt]"))

    def test_lecons(self):
        lessons = Lessons(self.memory)
        kw = dict(source="chat", provider="OpenRouter", model="DeepSeek")
        lessons.add("Que fait zip en Python ?", "Il assemble des listes.", **kw)
        b = lessons.add("Que fait zip en Python ?", "Il parcourt en parallèle.", **kw)   # remplace la première
        self.assertEqual(len(self.memory.list_notes()), 1)
        self.assertEqual(lessons.list()["total"], 1)
        self.assertTrue(self.memory.retrieve("zip Python"))
        lessons.add("Et en Rust ?", "Réponse liée au contexte.", trainable=False, **kw)
        lessons.add("Question longue ?", "x" * 7000, **kw)
        data = memory_training.build(self.memory)
        rows = [r for r in data["train"] + data["valid"]]
        self.assertEqual([(r["question"], r["answer"], r["origin"]) for r in rows], [("Que fait zip en Python ?", "Il parcourt en parallèle.", "lecons")])
        self.assertEqual(len(memory_training.preview(self.memory)["items"]), 1)
        self.memory.delete_note(b)   # supprimer la note supprime la leçon
        self.assertEqual(lessons.list()["total"], 2)
        self.assertEqual(lessons.delete(everything=True), 2)
        self.assertEqual(self.memory.list_notes(), [])


class ServerBase(Base):
    """Vrai serveur Atlas, avec un faux hébergeur connecté."""
    def setUp(self):
        super().setUp()
        self.env = self.root / "cle.env"
        with patch("atlas.ollama.hardware", return_value={"ram": 16, "gpu": [], "recommended": "x"}):
            self.state = State(self.root / "data")
        self.state.fluidity.idle = lambda: None     # le clavier du PC qui lance les tests ne les fait pas attendre
        self.state.online.env_file = self.env
        self.app = AppServer(("127.0.0.1", 0), Handler)
        self.app.state = self.state
        threading.Thread(target=self.app.serve_forever, daemon=True).start()
        self.post("/api/online/key", {"provider": "cloudflare", "key": KEY, "account": ACCOUNT})
        self.post("/api/online/config", {"enabled": True})
        self.srv.posts.clear()
        self.chat = self.post("/api/chats/new", {})["id"]

    def tearDown(self):
        self.app.shutdown()
        self.app.server_close()
        self.state.close()
        super().tearDown()

    def post(self, path, body, status=200):
        c = http.client.HTTPConnection("127.0.0.1", self.app.server_port, timeout=20)
        c.request("POST", path, json.dumps(body), {"Content-Type": "application/json", "X-Local-Token": self.state.token,
                                                   "Origin": f"http://127.0.0.1:{self.app.server_port}"})
        r = c.getresponse()
        data = json.loads(r.read())
        c.close()
        self.assertEqual(r.status, status, data)
        return data

    def ask(self, message="Que fait la fonction zip ?", status=200, **kw):
        return self.post("/api/chat", {"chat": self.chat, "message": message, "model": CLOUD, "web_mode": "off", **kw}, status)


class ServerTests(ServerBase):
    def test_rien_de_prive_ne_part(self):
        self.state.memory.add_note("zip fonction", "SECRETNOTE zip fonction")
        self.state.personal.add("L'utilisateur SECRETSOUVENIR")
        self.state.personal.configure({"custom_style": "SECRETSTYLE", "style": "perso"})
        project = self.state.projects.create({"name": "P", "instructions": "SECRETPROJET"})
        self.post("/api/projects/chat/move", {"chat": self.chat, "project": project["id"]})
        self.state.memory.add_exchange(self.chat, "SECRETQUESTION", "SECRETREPONSE", {"model": "local"})
        first = self.ask(experts=True)
        self.assertEqual(first["answer"], "Bonjour toi")
        self.ask("Et la suite ?")
        sent = json.dumps(self.srv.posts, ensure_ascii=False)
        self.assertNotIn("SECRET", sent)
        self.assertNotIn("exécuté localement", sent)
        self.assertIn("Bonjour toi", json.dumps(self.srv.posts[-1]))   # l'échange en ligne précédent, lui, est repris
        self.assertEqual((first["metadata"]["online"]["provider"], first["metadata"]["model"]), ("Cloudflare", "GPT-OSS 120B"))
        items = self.state.lessons.list()["items"]
        self.assertEqual([(x["trainable"], x["source"]) for x in items], [(0, "chat"), (1, "chat")])

    def test_fichier_avec_accord_seulement(self):
        import base64
        f = self.post("/api/files/upload", {"name": "a.txt", "data": base64.b64encode("CONTENU du fichier".encode()).decode()})
        self.ask(files=[f["id"]], status=400)
        self.assertEqual(self.srv.posts, [])
        self.ask(files=[f["id"]], online_files=True)
        self.assertIn("CONTENU", json.dumps(self.srv.posts))
        self.assertEqual(self.state.lessons.list()["items"][0]["trainable"], 0)

    def test_recherche_web(self):
        page = {"url": "https://exemple.fr", "title": "T", "text": "Texte public", "kind": "page"}
        with patch("atlas.assistant.research", return_value=([page], [])):
            r = self.ask(web_mode="on")
        self.assertEqual(len(self.srv.posts), 2)
        item = self.state.lessons.list()["items"][0]
        self.assertEqual((item["source"], item["trainable"]), ("recherche", 0))

    def test_sans_apprentissage_et_mode_strict(self):
        self.post("/api/online/config", {"learn": False})
        self.ask()
        self.assertEqual(self.state.lessons.list()["total"], 0)
        n = len(self.srv.posts)
        self.state.evolutive.config.update(active=True, mode="strict")
        try:
            r = self.ask()
            self.assertFalse(r["metadata"]["llm"])
        finally:
            self.state.evolutive.config.update(active=False, mode="classique")
        self.assertEqual(len(self.srv.posts), n)

    def test_studio(self):
        folder = self.root / "src"
        folder.mkdir()
        (folder / "solution.py").write_text("def f(): return 1")
        (folder / "test_solution.py").write_text("SECRETTEST")
        report = {"runtime": "python", "spec": "une fonction f", "online": {"provider": "Cloudflare", "label": "GPT-OSS", "trainable": True}}
        self.state.learn_studio(report, folder)
        item = self.state.lessons.list()["items"][0]
        self.assertEqual((item["verified"], item["trainable"], item["source"]), (1, 1, "studio"))
        text = self.state.memory.get_note(item["id"])["text"]
        self.assertIn("def f()", text)
        self.assertNotIn("SECRETTEST", text)
        self.state.learn_studio({"runtime": "python", "spec": "local"}, folder)
        self.state.learn_studio({**report, "spec": "secours", "online": {**report["online"], "local": True}}, folder)
        self.assertEqual(self.state.lessons.list()["total"], 1)

    def test_studio_complet_en_ligne(self):
        self.state.memory.add_note("zip fonction", "SECRETNOTE zip fonction")
        files = [{"files": {"test_solution.py": "import solution"}}, {"files": {"solution.py": "x = 1"}}]
        passed = {"passed": True, "exit_code": 0, "log": "", "reason": ""}
        with patch("atlas.studio.prepare_status", return_value={"available": True, "images": {"python": True}, "message": ""}), \
                patch("atlas.studio.parse_files", side_effect=[f["files"] for f in files]), patch("atlas.studio.run_tests", return_value=passed):
            job = self.post("/api/studio/start", {"spec": "la fonction zip", "runtime": "python", "model": CLOUD})["id"]
            self.state.studio.thread.join(130)       # Git range ensuite le skill créé : sous Windows il peut tarder, Atlas l'attend jusqu'à deux fois 60 s
        r = self.state.studio.get(job)
        self.assertEqual(r["state"], "passed", r["message"])
        self.assertEqual((r["online"]["label"], r["online"]["trainable"]), ("GPT-OSS 120B", True))
        self.assertNotIn("SECRET", json.dumps(self.srv.posts))
        self.assertEqual(len(self.srv.posts), 2)   # la création de skill qui suit reste locale
        self.assertEqual(self.state.lessons.list()["total"], 1)

    def test_routeur_dans_le_chat(self):
        r = self.ask("Salut", model=AUTO)
        self.assertFalse(r["metadata"]["online"]["local"])
        self.srv.modes["*"] = 500
        with patch.object(self.state.engine, "resolve", side_effect=lambda n, c=0, p=0: self.state.online.resolve(n, c, p) if n == AUTO else ("local", 4096, 1024, {})), \
                patch.object(self.state.engine, "chat", side_effect=lambda m, msgs, **kw: self.state.online.chat(
                    self.state.engine, m, msgs, json_mode=kw.get("json_mode", False), num_predict=kw["num_predict"]) if m == AUTO else "secours"):
            r = self.ask("Autre question", model=AUTO)
        self.assertEqual((r["answer"], r["metadata"]["model"]), ("secours", "local"))
        self.assertTrue(r["metadata"]["online"]["local"] and r["metadata"]["online"]["skipped"])
        self.assertTrue(any("modèle local" in w for w in r["metadata"]["warnings"]))
        self.assertEqual(self.state.lessons.list()["total"], 1)   # une réponse locale n'est pas une leçon

    def test_lecon_sans_droit_etabli(self):
        self.ask(model=OVH)
        item = self.state.lessons.list()["items"][0]
        self.assertEqual((item["provider"], item["trainable"]), ("OVHcloud", 0))


class EnvTests(unittest.TestCase):
    def test_write_env(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / ".env"
            write_env(p, "A", "1")
            write_env(p, "B", "2")
            write_env(p, "A", "3")
            self.assertEqual(p.read_text(), "A=3\nB=2\n")


if __name__ == "__main__":
    unittest.main()
