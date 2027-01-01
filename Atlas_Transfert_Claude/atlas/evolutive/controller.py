"""Pilote de l'intelligence évolutive, côté serveur ATLAS.

Démarre ATLAS Guardian (processus indépendant) qui démarre lui-même les moteurs. Le serveur ne
fait que : enregistrer les choix du propriétaire, transmettre les commandes à Guardian, déposer
les observations autorisées dans la file et lire les résultats. Rien ici ne bloque le chat.
"""
import json
import os
import secrets
import subprocess
import sys
import threading
import time
from multiprocessing.connection import Client
from pathlib import Path

from . import demandes, privacy
from .guardian import validate_limits, DEFAULT_LIMITS, PROJECT
from .store import Store

MODES = {
    "classique": "Mode classique : ATLAS fonctionne comme avant, les moteurs sont arrêtés.",
    "observation": "Observation : ACEE analyse les conversations autorisées sans intervenir.",
    "élève": "Élève : ACEE étudie, les modèles locaux servent de professeurs (réponses vérifiées).",
    "hybride": "Hybride : ACEE vérifie et complète les réponses de l'assistant.",
    "autonomie": "Autonomie partielle : ACEE répond seul dans ses compétences validées.",
    "strict": "Indépendance stricte : aucun LLM, ni dans le chat ni dans les moteurs.",
    "recherche": "Recherche : DNGE et ANRE expérimentent de nouvelles architectures.",
    "évolution": "Évolution permanente : ACEE, DNGE et ANRE travaillent ensemble en continu.",
}
DEFAULT = {"active": False, "mode": "évolution", "observe_chat": False, "excluded_chats": [], "expert_chat": False, "curriculum_memory": False, "curriculum_web": True, "teacher": True,
           "teacher_model": "", "auto_categories": ["courte"], "limits": DEFAULT_LIMITS}


class Evolutive:
    def __init__(self, data_path, autostart=True):
        self.root = Path(data_path)
        self.dir = self.root / "evolutive"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.store = Store(self.dir / "evolutive.sqlite3")
        self.config_path = self.dir / "config.json"
        self.config = dict(DEFAULT)
        try:
            self.config.update(json.loads(self.config_path.read_text(encoding="utf-8")))
            self.config["limits"] = validate_limits(self.config.get("limits"))
        except (OSError, ValueError, TypeError):
            pass
        self.lock = threading.RLock()
        self.proc = None
        self.conn = None
        self.last_error = ""
        self._acee = None
        self._table = (0, {})
        self.reader = demandes.Reader(self.store)
        self._publish_state()
        if autostart and self.config["active"] and self.config["mode"] != "classique":
            threading.Thread(target=self._safe_start, daemon=True).start()   # reprise après redémarrage d'ATLAS

    # ------------------------------------------------------------------ configuration
    def _save(self):
        tmp = self.config_path.with_name("config.json.tmp")
        tmp.write_text(json.dumps(self.config, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.config_path)
        self._publish_state()

    def _publish_state(self):
        self.store.set_meta("evo_state", {"active": bool(self.config["active"]) and self.config["mode"] != "classique",
                                          "mode": self.config["mode"], "teacher": self.config["teacher"],
                                          "teacher_model": self.config["teacher_model"], "expert_chat": self.config["expert_chat"],
                                          "observe_chat": self.config["observe_chat"], "excluded_chats": self.config["excluded_chats"],
                                          "curriculum_memory": self.config["curriculum_memory"], "curriculum_web": self.config["curriculum_web"]})

    @property
    def mode(self):
        return self.config["mode"] if self.config["active"] else "classique"

    # ------------------------------------------------------------------ Guardian
    def _start_guardian(self):
        if self.proc and self.proc.poll() is None and self.conn:
            return
        key = secrets.token_bytes(32)
        flags = 0x08000000 if os.name == "nt" else 0   # CREATE_NO_WINDOW
        self.proc = subprocess.Popen([sys.executable, "-m", "atlas.evolutive.guardian", "--data-dir", str(self.dir)], cwd=str(PROJECT),
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=open(self.dir / "guardian.err", "ab"),
                                     text=True, creationflags=flags, env=dict(os.environ, PYTHONUTF8="1", PYTHONUNBUFFERED="1"))
        self.proc.stdin.write(json.dumps({"key": key.hex(), "limits": self.config["limits"]}) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError("Guardian n'a pas démarré : voir evolutive/guardian.err.")
        port = json.loads(line)["port"]
        self.conn = Client(("127.0.0.1", port), authkey=key)

    def send(self, cmd, **kw):
        with self.lock:
            if not self.conn:
                self._start_guardian()
            try:
                self.conn.send({"cmd": cmd, **kw})
                return self.conn.recv()
            except (EOFError, OSError):
                self.conn = None
                self._start_guardian()
                self.conn.send({"cmd": cmd, **kw})
                return self.conn.recv()

    def _safe_start(self):
        try:
            self.send("start")
        except Exception as exc:
            self.last_error = str(exc)

    # ------------------------------------------------------------------ commandes du propriétaire
    def activate(self, mode=None):
        mode = mode or (self.config["mode"] if self.config["mode"] != "classique" else "évolution")
        if mode not in MODES or mode == "classique":
            raise ValueError("Mode invalide.")
        with self.lock:
            self.config.update(active=True, mode=mode)
            self._save()
            r = self.send("stop")
            r = self.send("start")
        self.store.log("système", f"Intelligence évolutive activée ({MODES[mode]})")
        if not r.get("ok"):
            raise ValueError(r.get("error", "Démarrage refusé par Guardian."))
        return self.status()

    def set_mode(self, mode):
        if mode not in MODES:
            raise ValueError("Mode invalide.")
        if mode == "classique":
            return self.deactivate()
        if not self.config["active"]:
            self.config["mode"] = mode
            self._save()
            return self.status()
        return self.activate(mode)   # redémarrage propre : la garde stricte s'installe au lancement

    def deactivate(self):
        with self.lock:
            self.config["active"] = False
            self._save()
            if self.conn:
                self.send("stop")
        self.store.log("système", "Retour au mode classique : moteurs arrêtés.")
        return self.status()

    def pause(self):
        return self.send("pause")

    def resume(self):
        return self.send("resume")

    def emergency(self):
        self.config["active"] = False
        self._save()
        return self.send("emergency")

    def hold(self):
        """« Tout arrêter » : les moteurs s'arrêtent et rendent leur mémoire. Le mode choisi ne change pas. Vrai s'ils étaient en service."""
        was = bool(self.config["active"]) and self.mode != "classique"
        if was and self.conn:
            self.send("stop")
        return was

    def wake(self):
        if self.config["active"] and self.mode != "classique":
            threading.Thread(target=self._safe_start, daemon=True).start()

    def rearm(self):
        return self.send("rearm")

    def set_limits(self, limits):
        self.config["limits"] = validate_limits({**self.config["limits"], **(limits or {})})
        self._save()
        if self.conn:
            self.send("limits", limits=self.config["limits"])
        return self.status()

    def configure(self, data):
        if "observe_chat" in data:
            self.config["observe_chat"] = data["observe_chat"] is True
        for k in ("expert_chat", "curriculum_memory", "curriculum_web"):
            if k in data:
                self.config[k] = data[k] is True
        if "teacher" in data:
            self.config["teacher"] = data["teacher"] is True
        if "teacher_model" in data:
            self.config["teacher_model"] = str(data["teacher_model"])[:100]
        if "anre_familles" in data:
            self.store.set_meta("anre_familles", data["anre_familles"] is True)
        if "auto_categories" in data:
            cats = [c for c in data["auto_categories"] if c in ("courte", "longue")]
            self.config["auto_categories"] = cats
        if "excluded_chats" in data:
            self.config["excluded_chats"] = [int(x) for x in data["excluded_chats"]][:10000]
        self._save()
        return self.status()

    # ------------------------------------------------------------------ chat : non bloquant
    def user_active(self):
        if self.conn and self.config["active"]:
            threading.Thread(target=lambda: self._quiet("user_active", seconds=5), daemon=True).start()

    def give_way(self, why):
        """v0.75.1 : les moteurs laissent la place 20 secondes. À redemander tant qu'il le faut."""
        if self.conn and self.config["active"]:
            threading.Thread(target=lambda: self._quiet("yield", seconds=20, why=why), daemon=True).start()

    def _quiet(self, cmd, **kw):
        try:
            self.send(cmd, **kw)
        except Exception:
            pass

    def observe(self, chat, question, answer):
        """Dépose une observation autorisée (filtrée) dans la file. Retourne son id ou None."""
        if not (self.config["active"] and self.config["observe_chat"]) or int(chat) in self.config["excluded_chats"]:
            return None
        q, n1, skip1 = privacy.redact(question)
        a, n2, skip2 = privacy.redact(answer)
        if skip1 or skip2:
            return None
        oid = self.store.execute("INSERT INTO observations(ts,chat,question,answer,redacted) VALUES(?,?,?,?,?)",
                                 (time.time(), int(chat), q[:4000], a[:8000], n1 + n2))
        self.store.enqueue("acee.observe", {"observation": oid}, priority=70)
        return oid

    def acee(self):
        if self._acee is None:
            from .acee import ACEE
            self._acee = ACEE(self.store, None)
        return self._acee

    def chat_answer(self, text, prefer_native=False, allow_memory=True):
        """Réponse propre d'ACEE selon le mode. Retourne (texte, meta) ou None pour laisser l'assistant répondre."""
        mode = self.mode
        if mode not in ("hybride", "autonomie", "strict") and not (mode == "évolution" and prefer_native):
            return None
        r = self.acee().answer_for_chat(text, only_validated=(mode in ("autonomie","évolution")), allow_memory=allow_memory)
        if mode == "strict":
            if r and r["kind"] in ("fait", "règle"):
                return ("Affirmation ou règle reconnue. Elle n’est pas une preuve ; son apprentissage "
                        "dépend de l’observation des discussions autorisée (ou de l’enseignement direct dans ACEE).",
                        {"acee":True,"mode":"strict","llm":False,"acl":r["acl"],"route":"affirmation"})
            if r and r.get("conflict"):
                return r["text"], {"acee":True,"mode":"strict","llm":False,"unknown":True,"conflict":True}
            if r and r.get("value") is not None and r["kind"] not in ("inconnu",):
                return r["text"], {"acee": True, "mode": "strict", "confidence": r["confidence"], "acl": r["acl"], "llm": False}
            return ("Mode indépendance stricte : je ne dispose pas encore de la compétence nécessaire pour répondre sans LLM. "
                    "Passe en mode classique ou hybride si tu veux une réponse de l'assistant habituel."), {"acee": True, "mode": "strict", "llm": False, "unknown": True}
        if mode in ("autonomie","évolution") and r:
            return r["text"], {"acee": True, "mode": mode, "confidence": r["confidence"], "acl": r["acl"], "llm": False}
        return None

    def calculate(self, text):
        """Un petit réseau reconnaît le calcul demandé, une formule exacte répond. None au moindre doute : l'IA répond."""
        return self.reader.answer(text) if self.mode != "classique" else None

    def hybrid_note(self, text, allow_memory=True):
        if self.mode != "hybride":
            return None
        r = self.acee().answer_for_chat(text, only_validated=False, allow_memory=allow_memory)
        if r and r.get("value") is not None:
            return {"texte": r["text"], "confiance": r["confidence"], "acl": r["acl"]}
        return None

    def delete_observations(self, ids=None, chat=None, all_=False):
        with self.store.connect() as c:
            if all_:
                n = c.execute("DELETE FROM observations").rowcount
            elif chat is not None:
                n = c.execute("DELETE FROM observations WHERE chat=?", (int(chat),)).rowcount
            else:
                ids = [int(i) for i in (ids or [])]
                n = sum(c.execute("DELETE FROM observations WHERE id=?", (i,)).rowcount for i in ids)
        self.store.log("système", f"{n} expérience(s) enregistrée(s) supprimée(s) par le propriétaire.")
        return {"deleted": n}

    # ------------------------------------------------------------------ propositions d'expériences
    def ensure_proposals(self):
        existing = {r["title"] for r in self.store.rows("SELECT title FROM proposals")}
        catalog = [
            ("anre", "Octets contre tokenizer", "Comparer un réseau qui lit les octets bruts et un réseau à tokenizer sur les guides d'ATLAS, même budget.",
             "≈ 1 à 3 min CPU", "aucun : expérience isolée", "bits par octet plus bas sur un texte jamais vu", {"kind": "anre.tokenizer", "payload": {}}, "courte"),
            ("anre", "Recherche longue : 20 générations", "Laisser ANRE explorer 20 générations d'architectures sur l'addition en octets.",
             "≈ 10 à 30 min CPU", "charge CPU prolongée (limitée par Guardian)", "une candidate confirmée sur 3 graines",
             {"kind": "anre.generation", "payload": {"size": 8}, "repeat": 20}, "longue"),
        ]
        for eng, title, expl, cost, risk, crit, task, cat in catalog:
            if title not in existing:
                self.store.execute("INSERT INTO proposals(ts,engine,title,explanation,cost,risk,criterion,task,category) VALUES(?,?,?,?,?,?,?,?,?)",
                                   (time.time(), eng, title, expl, cost, risk, crit, json.dumps(task, ensure_ascii=False), cat))
        for r in self.store.rows("SELECT * FROM proposals WHERE state='en attente'"):
            if r["category"] in self.config["auto_categories"] and self.config["active"]:
                self.answer_proposal(r["id"], True, auto=True)

    def answer_proposal(self, pid, accept, auto=False):
        r = self.store.one("SELECT * FROM proposals WHERE id=?", (int(pid),))
        if not r or r["state"] != "en attente":
            raise ValueError("Proposition introuvable ou déjà traitée.")
        state = "acceptée" + (" (préautorisée)" if auto else "") if accept else "refusée"
        self.store.execute("UPDATE proposals SET state=?, answered=? WHERE id=?", (state, time.time(), int(pid)))
        if accept:
            task = json.loads(r["task"])
            for _ in range(int(task.get("repeat", 1))):
                self.store.enqueue(task["kind"], task["payload"], priority=55)
        return {"id": pid, "state": state}

    # ------------------------------------------------------------------ mini-datacenter
    def machine_run(self, kind, data, device, seconds):
        """v0.63.0 : durée mesurée d'une tâche. Le réseau « quelle machine pour quelle tâche » s'entraîne dessus."""
        from . import machines
        try:
            machines.record(self.store, kind, data, device, seconds)
        except Exception as exc:
            self.last_error = str(exc)

    def handicap(self, device, kind, data):
        """Retard prévu de cet appareil sur le plus rapide, d'après le réseau en service ou des durées mesurées."""
        from . import machines
        try:
            if time.time() - self._table[0] > 60:
                row = self.store.get_meta("machines_table", {}) or {}
                net = self.store.one("SELECT state FROM networks WHERE id=?", (row["réseau"],)) if row else None
                self._table = (time.time(), row["table"] if net and net["state"] in ("actif", "archivé") else machines.measured_table(self.store))
            return machines.handicap(self._table[1], device, kind, machines.effort(kind, data)) if self._table[1] else 0
        except Exception as exc:                # un conseil perdu ne doit jamais bloquer une tâche
            self.last_error = str(exc)
            return 0

    # ------------------------------------------------------------------ lectures pour l'interface
    def guardian_status(self):
        try:
            g = json.loads((self.dir / "guardian_status.json").read_text(encoding="utf-8"))
            g["fresh"] = time.time() - g.get("time", 0) < 10
        except (OSError, ValueError):
            from . import sensors
            g = {"state": "non démarré", "fresh": False, "machine": sensors.snapshot(self.dir), "limits": self.config["limits"], "alerts": []}
        return g

    def status(self):
        hb = self.store.get_meta("worker_heartbeat", 0) or 0
        return {"active": self.config["active"], "mode": self.mode, "modes": MODES, "config": self.config,
                "guardian": {k: v for k, v in self.guardian_status().items() if k in ("state", "pause_reasons", "emergency", "fresh", "measured")},
                "queue": self.store.queue_stats(), "worker_alive": time.time() - hb < 120, "error": self.last_error}

    def view_acee(self):
        a = self.acee()
        from .exercises import DOMAINS
        comps = [a.competence(d) for d in DOMAINS]
        llm = self.store.rows("SELECT mode, allowed, COUNT(*) n FROM llm_calls GROUP BY mode, allowed")
        evals = self.store.rows("""SELECT domain, difficulty, route, teacher, SUM(correct) ok, COUNT(*) n FROM attempts
                                    WHERE split='sealed' GROUP BY domain, difficulty, route, teacher ORDER BY domain, difficulty""")
        train = self.store.rows("""SELECT domain, route, teacher, SUM(correct) ok, COUNT(*) n FROM attempts WHERE split='train'
                                    GROUP BY domain, route, teacher""")
        day = time.time() - 86400
        return {"mémoires": a.memory.stats(), "compétences": comps, "métacognition": a.metacognition(), "curiosité": a.curiosity(),
                "graphe": a.memory.graph(200), "évaluations_scellées": evals, "entraînement": train, "appels_llm": llm,
                "observations": self.store.rows("SELECT id, ts, chat, question, redacted, state, analysis FROM observations ORDER BY id DESC LIMIT 50"),
                "aujourd'hui": self.store.one("SELECT COUNT(*) n, SUM(correct) ok FROM attempts WHERE ts>?", (day,)),
                "vocabulaire": self.store.rows("SELECT word, count, first_seen FROM vocab ORDER BY first_seen DESC LIMIT 50")}

    def view_dnge(self):
        from . import usine
        from .dnge import DNGE
        cap = self.guardian_status().get("capacity")
        out = {**DNGE(self.store, self.dir).summary(cap), **usine.state(self.store)}
        out["en_cours"] = self.store.rows("SELECT id, kind, payload, updated FROM tasks WHERE state='running' AND kind LIKE 'dnge.%'")
        out["expériences"] = self.store.rows("SELECT * FROM experiments WHERE engine='dnge' ORDER BY id DESC LIMIT 30")
        return out

    def view_anre(self):
        from .anre import ANRE
        from .dnge import DNGE
        out = ANRE(self.store, DNGE(self.store, self.dir)).summary() if self._torch_free_ok() else {}
        out["expériences"] = self.store.rows("SELECT * FROM experiments WHERE engine='anre' ORDER BY id DESC LIMIT 30")
        out["en_cours"] = self.store.rows("SELECT id, kind, payload, updated FROM tasks WHERE state='running' AND kind LIKE 'anre.%'")
        out["propositions"] = self.store.rows("SELECT * FROM proposals ORDER BY id DESC")
        out["coût_total_s"] = sum(json.loads(e["cost"]).get("durée_s", 0) for e in self.store.rows("SELECT cost FROM experiments WHERE engine='anre'"))
        return out

    @staticmethod
    def _torch_free_ok():
        return True   # le résumé ANRE ne nécessite pas PyTorch (lecture de la base seulement)

    def view_guardian(self):
        g = self.guardian_status()
        g["journal"] = self.store.events(100, "guardian")
        g["config_limits"] = self.config["limits"]
        return g

    def view_report(self, day=None):
        from .report import daily
        return daily(self.store, self.acee(), day)

    def events(self, n=100):
        return self.store.events(n)

    def restore_network(self, nid):
        from . import eteint
        from .dnge import DNGE
        row = self.store.one("SELECT domain FROM networks WHERE id=?", (int(nid),))
        if row:                                 # demandé ici par la personne : l'interrupteur se rallume
            eteint.mark(self.store, "réseau:" + row["domain"])
            self.store.execute("UPDATE networks SET state='archivé' WHERE domain=? AND state='éteint'", (row["domain"],))
        r = DNGE(self.store, self.dir).activate(int(nid), "restauration demandée par le propriétaire")
        return {"id": r["id"], "name": r["name"], "version": r["version"]}

    def teach(self, text):
        """Le propriétaire enseigne directement un fait ou une règle (en français ou en ACL)."""
        from . import acl, language
        a = self.acee()
        t = str(text).strip()
        form = acl.parse(t) if t.startswith("(") else language.parse(t)["acl"]
        if not form or form[0] not in ("fait", "règle"):
            raise ValueError("Je n'ai reconnu ni un fait (« le chat est un mammifère ») ni une règle (« tous les mammifères ont des poils »).")
        if form[0] == "fait":
            _, rel, s, o = form
            res = a.memory.add_fact(rel, s, o, 0.9, "enseigné par le propriétaire")
        else:
            res = {"règle": a.memory.add_rule(form, "enseignée par le propriétaire", 0.9)}
        return {"acl": acl.dumps(form), **res}

    def ask(self, text):
        r = self.acee().solve(text)
        r.pop("answers", None)
        from fractions import Fraction
        if isinstance(r.get("value"), Fraction):
            from .acl import fmt_num
            r["value"] = fmt_num(r["value"])
        return r

    def close(self):
        with self.lock:
            if self.conn:
                try:
                    self.conn.send({"cmd": "shutdown"})
                except Exception:
                    pass
                try:
                    self.conn.close()
                except Exception:
                    pass
                self.conn = None
            if self.proc:
                try:
                    self.proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
                self.proc = None
