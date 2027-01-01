"""Bureau de l'agent (v0.36.0) : réunit l'agent, ses tâches, ses outils et leurs réglages, et répond aux adresses ``/api/plus/…``."""
import base64
import re
import threading
import time
from pathlib import Path
from urllib.parse import quote

from . import navigateur, partage, pc
from .agent import ACTIVE, Agent
from .avis import Notices
from .createur import Creator
from .google import WORDS, Google
from .journal_pc import Journal
from .methodes import Methods
from .online import is_online
from .plugins import Plugins
from .programme import Programme
from .reflexes import Reflexes
from .routes import Routes
from .routeur import LABELS
from .sandbox import run_snippet
from .savoir.bibliotheques import Libraries
from .taches import Tasks, offer_text, parse
from .telephone import Phone, forwarder

LOCAL = "atlas"         # « connecteur » qui désigne les outils d'Atlas dans le chat
OPTIONAL = {"navigateur": ("playwright>=1.55,<2", "Navigateur d'Atlas", navigateur.available), "pc": ("uiautomation>=2.0.20,<3", "Contrôle du PC", pc.available)}



def missing_tools():
    """Modules facultatifs absents : le contrôle du PC n'existe que sous Windows."""
    import importlib.util
    import os
    modules = {"navigateur": "playwright", "pc": "uiautomation"}
    return [name for key, (_, name, _) in OPTIONAL.items() if (key != "pc" or os.name == "nt") and importlib.util.find_spec(modules[key]) is None]


def tool_specs():
    import os
    return [spec for key, (spec, _, _) in OPTIONAL.items() if key != "pc" or os.name == "nt"]


class Plus:
    def __init__(self, state):
        self.state, path = state, state.path
        self.closing = threading.Event()
        self.notices = Notices()
        self.google = Google(state.connectors.safe)
        self.sites, self.apps = navigateur.Sites(path), pc.Apps(path)
        self.reflexes = Reflexes(path, self.notices.add, self._journal)
        state.routes = Routes(path, self.reflexes, lambda: state.power.paused, state.activity.say)
        self.methods = Methods(path)
        self.savoir = Libraries(path)                       # v0.50.0 : fiches et bibliothèques techniques
        self.plugins = Plugins(path, state.connectors, state.skills, state.memory, state.engine, self.reflexes, state.files.work, self.notices.add,
                               lambda: state.skill_select.config.get("embed_model") or "")          # v0.79.0
        self.agent = Agent(path, state.share, state.memory, state.connectors, self._code, self.methods, state.activity, self.notices.add)
        self.agent.access = self.access = state.access       # v0.76.0
        from .apprendre_pc import Sorter
        self.sorter = Sorter(path, state.share, state.access, lambda folder: self.agent._root(folder)[0], state.pc_learner, self.agent.uses)
        self.journal = Journal(path)
        self.agent.journal = self.sorter.journal = state.pc_learner.journal = self.journal.add
        self.sorter.allowed = lambda: state.evolutive.mode != "strict"
        self.agent.taken = lambda folder: self.sorter.running and self.agent._overlap(folder, self.sorter.plan["folder"])
        self.agent.allowed = lambda: state.evolutive.mode != "strict"
        self.agent.extras += [self._google_tools, self._browser_tools, self._pc_tools]
        self.programme = Programme(path, self.agent, state.activity, self.notices.add)      # v0.63.0 : Atlas travaille sur une copie de lui-même
        from .ajouts import Ajouts
        self.ajouts = Ajouts(path, state.share, self._coder, state.activity, self.notices.add)                # v0.89.0 : fonctions ajoutées à la demande
        self.ajouts.allowed = lambda: state.evolutive.mode != "strict"
        self.agent.extras.append(self.programme.tools)
        self.agent.folder_ready = self.programme.guide
        self.agent.on_end.append(self._learn)
        self.agent.on_end.append(self.programme.on_run)
        self.agent.advice = self._advice
        self.agent.risky = lambda data: self.reflexes.predict("risque", self.reflexes.features(data["goal"], data["rights"]), 0.7) == "à revoir"
        self.agent.pick_model = self._model
        self.creator = Creator(state.skills, state.skill_select, state.evolver, state.engine, state.memory)   # v0.39.0
        self.agent.expert, self.agent.usable = self.creator.expert, self.creator.usable
        self.tasks = Tasks(path, self.agent, self.notices.add)
        self.tasks.halted = lambda: getattr(state, "power", None) is not None and state.power.paused
        self.phone = Phone(path, forwarder(self._address, state.token))
        self.phone.note = lambda text: state.activity.say("atlas", text)
        self.address = None
        self.job = {"active": False, "id": "", "error": "", "done": ""}
        state.router.hint = lambda text: self.reflexes.predict("sujet", self.reflexes.features(text))

    def _address(self):
        if not self.address:
            raise OSError("Atlas démarre.")
        return self.address

    def start(self, address):
        """Appelé une fois l'interface ouverte."""
        self.address = address
        self.tasks.start()
        threading.Thread(target=self.phone.resume, daemon=True).start()
        threading.Thread(target=self._background, daemon=True).start()

    def close(self):
        self.closing.set()
        self.reflexes.stop.set()
        self.tasks.close()
        self.savoir.close()
        self.programme.close()
        self.ajouts.close()
        self.phone.close()
        self.plugins.close()
        self.sorter.close()
        self.agent.close()

    def _background(self):
        """Reprend les travaux coupés quand le moteur répond, puis fait grandir les réflexes quand le PC est libre."""
        halted = lambda: getattr(self.state, "power", None) is not None and self.state.power.paused
        for _ in range(60):
            if self.closing.wait(5):
                return
            while halted():
                if self.closing.wait(5):
                    return
            try:
                self.programme.recover()               # v0.89.0 : changements emportés par une mise à jour
            except (OSError, ValueError, RuntimeError) as exc:
                self.state.activity.say("erreur", f"Report des changements : {exc}")
            try:
                if self.state.engine.tags():
                    self.agent.resume_all()
                    break
            except Exception:
                continue
        while not self.closing.wait(120):
            if halted() or self.state.chat_lock.locked() or self.agent.running:
                continue
            try:
                self.grow()
            except InterruptedError:
                return
            except Exception as exc:
                self.state.activity.say("erreur", f"Réflexes : {exc}")

    def grow(self):
        task = self.reflexes.due()
        if task:
            self.state.activity.say("apprentissage", "Atlas crée un petit réseau à partir de son usage.")
            self.reflexes.improve(task)
        return task

    def _journal(self, name, event, text):
        """Les réflexes apparaissent aussi dans le journal de l'intelligence évolutive."""
        try:
            self.state.evolutive.store.experiment("dnge", f"Réflexe « {name} » : {event}", "Un petit réseau né de l'usage réel fait mieux que la méthode habituelle.", "Réseau de poche entraîné sur ce PC.", {}, event, {}, text)
        except Exception:
            pass

    # ------------------------------------------------------------------ branchements de l'agent
    def _code(self, language, code):
        return run_snippet(language, code, hw=self.state.engine.refresh_hardware(), timeout=60)

    def _google_tools(self, run, rights):
        return self.google.tools() if rights & {"google", "google_ecrire"} else []

    def _browser_tools(self, run, rights):
        if "navigateur" not in rights or not navigateur.available():
            return []
        b = navigateur.Browser(self.state.path, run, self.sites.list())
        run.cleanup.append(b.close)
        return b.tools()

    def _pc_tools(self, run, rights):
        if "pc" not in rights or not self.apps.on or not pc.available():
            return []
        eyes = self.state.sites.eyes() if self.apps.eyes else ""
        look = (lambda system, user, images, words: self.agent.share.ask(run, system, user, words, model=eyes, images=images)) if eyes else None
        d = pc.Desk(run, self.apps, stop_all=self.agent.halt, look=look)
        run.cleanup.append(d.close)
        return d.tools()

    def _learn(self, data, event, first):
        if event == "avis" and first:
            self.reflexes.learn_verdict(data, data["verdict"])
            if data["verdict"]:
                self.reflexes.learn_run(data)
                self.learn_plugins(data["goal"], [(*s["origin"], s.get("arguments"), s["state"] == "faite", "" if s["state"] == "faite" else s.get("result", "")) for s in data["steps"] if s.get("origin")])

    def learn_plugins(self, text, calls):
        try:
            return self.plugins.learn(text, calls) if calls else []
        except Exception as exc:
            self.state.activity.say("erreur", f"Savoir-faire : {exc}")
            return []

    # ------------------------------------------------------------------ plugins (v0.79.0)
    def plugin_answer(self, d):
        """La personne juge un plugin sous une réponse : « Ça a marché », « Bon choix » ou « Mauvais choix »."""
        chat, mid, ident, what = int(d["chat"]), int(d["message"]), str(d.get("id", "")), str(d.get("what", ""))
        rows = self.state.memory.messages(chat)
        i = next((i for i, m in enumerate(rows) if m["id"] == mid and m["role"] == "assistant"), None)
        if not i:
            raise ValueError("Message introuvable.")
        meta, text, out = rows[i]["metadata"], rows[i - 1]["content"], {}
        known = {t["plugin"]["id"] for t in meta.get("tools") or [] if t.get("plugin")} | {p["id"] for p in meta.get("plugins") or []} | ({meta["plugin_offer"]["id"]} if meta.get("plugin_offer") else set())
        if ident not in known:
            raise ValueError("Ce plugin n'a pas servi dans cette réponse.")
        if what == "sans":
            self.plugins.refuse(chat, ident)
            meta["plugin_offer"]["refused"] = True
        elif what in ("bon", "mauvais"):
            self.plugins.vote(text, ident, what == "bon")
            meta.setdefault("plugin_votes", {})[ident] = what
        elif what == "reussi":
            calls = [(t["plugin"]["server"], t["tool"], t.get("arguments"), not t.get("error"), t.get("result", "") if t.get("error") else "") for t in meta.get("tools") or [] if t.get("plugin", {}).get("id") == ident and not t.get("refused")]
            brief = chat < 0 or chat in self.state.evolutive.config.get("excluded_chats", []) or meta.get("uncensored")
            out["notes"] = [] if brief else self.learn_plugins(text, calls)
            try:
                self.plugins.vote(text, ident, True)
            except ValueError:
                pass                                              # demande trop courte pour en tirer une leçon de choix
            meta.setdefault("plugin_votes", {})[ident] = "reussi"
            meta["plugin_notes"] = out["notes"]
        else:
            raise ValueError("Réponse inconnue.")
        self.state.memory.set_metadata(chat, mid, meta)
        return {**out, "metadata": meta}

    def plugin_add(self, d):
        p = self.plugins
        if d.get("url"):
            r = p.add_github(str(d["url"]))
        elif d.get("folder"):
            r = p.add_folder(d["folder"])
        else:
            try:
                r = p.add_zip(base64.b64decode(str(d.get("data", "")), validate=True), str(d.get("name", "plugin.zip")))
            except base64.binascii.Error as exc:
                raise ValueError("Fichier mal transmis.") from exc
        return {**r, "view": p.view()}

    def plugin_translate(self, ident):
        model = self.state.engine.resolve("auto", 0, 0)[0]
        return self.busy(lambda: self.plugins.translate(ident, self.state.engine, model))

    def _advice(self, data):
        done = [s["tool"] for s in data["steps"] if s["state"] == "faite" and s["tool"] != "question"]
        tool = self.reflexes.predict("outil", self.reflexes.features(data["goal"], [done[-1] if done else "(début)"]))
        return f"CONSEIL D'UN RÉSEAU D'ATLAS : l'action suivante est souvent « {tool} »." if tool else ""

    def _coder(self):
        """L'IA que la personne, ou Atlas, a choisie pour écrire du code."""
        try:
            return self.state.router.route("", domain="programmation")["model"]
        except Exception:
            return "auto"

    def _model(self, goal):
        try:
            return self.state.router.route(goal)["model"]
        except Exception:
            return "auto"

    # ------------------------------------------------------------------ chat
    def chat_tools(self, text):
        """Outils Google proposés dans le chat, seulement quand la demande en parle."""
        from .skill_select import fold
        if not WORDS.search(fold(text)):
            return {}
        out = {}
        for t in self.google.tools():
            props = {k.rstrip("?"): {"type": "string", "description": v or k.rstrip("?")} for k, v in t.args.items()}
            out[t.name] = {"server": LOCAL, "tool": t.name, "label": t.label, "policy": "ask" if t.level == "demander" else "auto", "once": True, "run": t,
                           "spec": {"type": "function", "function": {"name": t.name, "description": t.help, "parameters": {"type": "object", "properties": props, "required": [k for k in t.args if not k.endswith("?")]}}}}
        return out

    def call(self, info, args, sees=False):
        """Exécute un outil du chat, et range les images renvoyées par un connecteur."""
        if info["server"] == LOCAL:
            try:
                return {"text": info["run"].run(**info["run"].clean(args))}
            except RuntimeError as exc:
                return {"error": True, "text": str(exc)}
        r = self.state.connectors.call(info["server"], info["tool"], args)
        cards, seen = [], []
        for i, im in enumerate(r.pop("images", []), 1):
            ext = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", "image/gif": "gif"}.get(im["type"])
            if not ext:
                continue
            try:
                from .files import card
                meta = self.state.files.upload(f"{info['tool']}-{i}.{ext}", im["data"])
                cards.append(card(meta))
                if sees:
                    b = self.state.files.image(meta["id"])
                    seen += [b] if b else []
            except ValueError:
                continue
        return {**r, **({"cards": cards} if cards else {}), **({"seen": seen} if seen else {})}

    def task_offer(self, text):
        return parse(text)

    def answer_offer(self, offer):
        return offer_text(offer)

    # ------------------------------------------------------------------ modules facultatifs
    def install(self, what):
        if what not in OPTIONAL:
            raise ValueError("Module inconnu.")
        if self.job["active"] or self.state.setup.job.get("active"):
            raise ValueError("Une installation est déjà en cours.")
        self.job = {"active": True, "id": what, "error": "", "done": ""}

        def work():
            import importlib
            import sys
            from .setup_auto import _run
            spec, name, ready = OPTIONAL[what]
            try:
                ok = _run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", spec], self.state.setup._log, timeout=1200)
                importlib.invalidate_caches()
                if not ok or not ready():
                    raise RuntimeError("Installation impossible. Vérifie la connexion Internet, puis recommence.")
                self.job = {"active": False, "id": what, "error": "", "done": f"{name} : prêt."}
            except Exception as exc:
                self.job = {"active": False, "id": what, "error": str(exc)[:300], "done": ""}
        threading.Thread(target=work, daemon=True).start()
        return self.tools_view()

    def seer(self):
        """L'IA qui regarderait l'écran, relue au plus toutes les 30 secondes : cette page se rafraîchit souvent."""
        if not self.apps.eyes:
            return ""
        at, name = getattr(self, "_seer", (0, ""))
        if time.monotonic() - at > 30:
            try:
                name = self.state.sites.eyes()
            except Exception:
                name = ""
            self._seer = (time.monotonic(), name)
        return name

    def tools_view(self):
        import os
        return {"google": self.google.status(), "browser": {"ready": navigateur.available(), "sites": self.sites.list()},
                "pc": {"windows": os.name == "nt", "ready": pc.available(), "on": self.apps.on, "all": self.apps.all, "eyes": self.apps.eyes, "seer": self.seer(), "apps": [{"key": a["key"], "name": a["name"], "game": a.get("game") is True} for a in self.apps.apps]}, "job": self.job}

    # ------------------------------------------------------------------ accès au PC (v0.76.0)
    def access_view(self):
        from .acces_pc import drives
        return {**self.access.view(), "drives": drives(), "learner": self.state.pc_learner.status(), "sorter": self.sorter.view()}

    def access_total(self, on):
        """« Accès total » : tous les disques du PC d'un coup. Éteint, plus rien n'est ouvert, mais la liste reste."""
        if on:
            self.access.add_all()
        self.access.switch(on)
        self.access_closed()

    def access_closed(self):
        """Un lieu fermé l'est tout de suite, même au milieu d'un travail."""
        open_ = [p["path"] for p in self.access.places] if self.access.on else []
        inside = lambda folder: any(Path(folder) == Path(o) or Path(o) in Path(folder).parents for o in open_)
        for run in list(self.agent.runs.values()):
            if run.data.get("wide") and run.data["state"] in ACTIVE and not inside(run.data["folder"]):
                self.agent.stop(run.id)
        if self.sorter.running and not inside(self.sorter.plan["folder"]):
            self.sorter.halt()

    def access_actions(self, d):
        a, l, s, path = self.access, self.state.pc_learner, self.sorter, str(d.get("path", ""))

        def then(work):
            def go():
                r = work()
                return {**self.access_view(), **({"count": r["count"], "confirm": r.get("confirm")} if isinstance(r, dict) and "count" in r else {})}
            return go
        on = d.get("on") is True
        return {"acces/total": then(lambda: self.access_total(on)), "acces/switch": then(lambda: (a.switch(on), self.access_closed())), "acces/protection": then(lambda: a.protect(str(d.get("id", "")), on)),
                "acces/add": then(lambda: (a.add(path), a.switch(True))), "acces/remove": then(lambda: (a.remove(path), self.access_closed())), "acces/learn": then(lambda: a.learn(path, on)),
                "acces/apprendre": then(l.start), "acces/pause": then(lambda: l.pause(d.get("paused") is True)), "acces/stop": then(l.stop), "acces/config": then(lambda: l.configure(d)),
                "acces/journal/effacer": then(self.journal.clear), "acces/oublier": then(lambda: l.forget(path, d.get("confirm") is True)),
                "acces/ranger": then(lambda: s.propose(path, d.get("deep"))), "acces/ranger/appliquer": then(lambda: s.apply(d.get("id"), d.get("rows"))), "acces/ranger/annuler": then(lambda: s.undo(d.get("id"))), "acces/ranger/stop": then(s.halt)}

    # ------------------------------------------------------------------ adresses
    def get(self, path, q):
        if path == "agent":
            return {**self.agent.status(), "methods": self.methods.list(), "skills": self.methods.ripe()}
        if path == "agent/run":
            return self.agent.detail(q.get("id", ""))
        if path == "agent/diff":
            return self.agent.diff(q.get("id", ""))
        if path == "ajouts":
            return self.ajouts.view()
        if path == "programme":
            return self.programme.view()
        if path == "programme/diff":
            return self.programme.diff(q.get("id", ""))
        if path == "taches":
            return self.tasks.status()
        if path == "avis":
            return {**self.notices.since(int(q.get("n", 0) or 0)), "waiting": self.agent.waiting, "running": self.agent.running, "paused": self.state.power.paused}
        if path == "reflexes":
            return {**self.reflexes.status(), "subjects": [{"id": k, "label": v} for k, v in LABELS.items() if k != "images"] + [{"id": "etat", "label": "Atlas lui-même : ce qu'il fait"}]}
        if path == "conscience":
            return self.state.conscience.view()
        if path == "journaux":
            return self.state.journaux.view(q.get("j", "erreurs"), q.get("q", ""), int(q.get("jours", 0) or 0), int(q.get("n", 100) or 100))
        if path == "journaux/neuves":
            return {"fresh": len(self.state.journaux.fresh())}
        if path == "journaux/rapport":
            return self.state.journaux.report(q.get("id", ""))
        if path == "journaux/export":
            return self.state.journaux.export(q.get("j", "erreurs"), q.get("q", ""), int(q.get("jours", 0) or 0))
        if path == "routes":
            return self.state.routes.status()
        if path == "outils":
            return self.tools_view()
        if path == "pc/logiciels":
            return {"apps": pc.installed()}
        if path == "acces":
            return self.access_view()
        if path == "acces/journal":
            r = self.journal.view(q.get("q", ""))
            undo = {x.id for x in self.agent.runs.values() if x.data["ops"] and x.data["state"] not in ACTIVE} | {p["id"] for p in [self.sorter.plan, *self.sorter.old] if p and p["ops"]}
            return {**r, "undo": sorted(undo & {x["id"] for x in r["rows"]})}
        if path == "telephone":
            return self.phone.status()
        if path == "savoir":
            return self.savoir.view()
        if path == "plugins":
            return self.plugins.view()
        if path == "plugins/chercher":
            return self.plugins.search(q.get("q", ""), q.get("domaine", ""), q.get("origine", ""), q.get("debut", 0) or 0)
        if path == "plugins/fiche":
            return self.plugins.card(q.get("id", ""), full=True)
        return None

    def repair(self, error):
        """Une panne notée dans les journaux, confiée à l'agent. Seulement un bug d'Atlas : lui seul se corrige dans le programme."""
        row = self.state.journaux.bug(error)
        return self.programme.repair(error, row["title"], self.state.journaux.report(error)["text"])

    def post(self, path, d):
        a, t, r, g, m = self.agent, self.tasks, self.reflexes, self.google, self.ajouts
        rid, tid = str(d.get("id", "")), str(d.get("task", ""))
        actions = {
            "agent/start": lambda: a.start(d.get("goal"), d.get("folder"), d.get("rights"), d.get("plan"), agent=d.get("agent", ""), cut=d.get("cut") or (), blank=d.get("blank") is True),
            "agent/config": lambda: a.configure(d), "agent/stop": lambda: a.stop(rid), "agent/resume": lambda: a.resume(rid), "agent/delete": lambda: a.delete(rid), "agent/undo": lambda: a.undo(rid),
            "agent/reply": lambda: a.reply(rid, d.get("pending"), d.get("allow"), d.get("text", ""), d.get("plan"), d.get("always") is True),
            "agent/tell": lambda: a.tell(rid, d.get("text")),
            "programme/create": lambda: self.programme.create(d.get("folder")), "programme/renew": lambda: self.programme.renew(rid), "programme/forget": lambda: self.programme.forget(rid),
            "programme/repair": lambda: self.repair(rid), "programme/test": lambda: self.programme.test(rid), "programme/stop": lambda: self.programme.halt(), "programme/try": lambda: self.programme.trial(rid), "programme/try/stop": lambda: self.programme.trial_stop(),
            "programme/install": lambda: self.programme.install(rid, d.get("digest")), "programme/cancel": lambda: self.programme.cancel_install(), "programme/official": lambda: self.programme.official(),
            "programme/withdraw": lambda: self.programme.withdraw(rid), "programme/reapply": lambda: self.programme.reapply(rid), "programme/delete": lambda: self.programme.delete(rid),
            "programme/evolve": lambda: self.programme.evolve(d.get("goal")),
            "ajouts/start": lambda: m.start(d.get("goal"), rid), "ajouts/report": lambda: m.report(rid, d.get("digest"), d.get("problems")), "ajouts/stop": lambda: m.stop(rid),
            "ajouts/open": lambda: m.open(rid, d.get("draft") is True, d.get("trial") is True, d.get("dark") is True), "ajouts/write": lambda: m.write(rid, d.get("data")), "ajouts/ask": lambda: m.question(rid, d.get("text")),
            "ajouts/install": lambda: m.install(rid, d.get("digest")), "ajouts/discard": lambda: m.discard(rid), "ajouts/switch": lambda: m.switch(rid, d.get("on")), "ajouts/back": lambda: m.back(rid), "ajouts/delete": lambda: m.delete(rid),
            "agent/judge": lambda: a.judge(rid, d.get("good") is True, d.get("note", "")),
            "agent/method/delete": lambda: (self.methods.delete(rid), self.get("agent", {}))[1],
            "agent/method/skill": lambda: self.make_skill(rid),
            "taches/save": lambda: t.save_task(d), "taches/enable": lambda: t.enable(rid, d.get("on") is True), "taches/delete": lambda: t.delete(rid), "taches/run": lambda: t.run_now(rid),
            "taches/remark/delete": lambda: t.forget_remark(rid, d.get("index", -1)), "taches/parse": lambda: {"task": parse(str(d.get("text", "")))},
            "reflexes/config": lambda: r.configure(d), "reflexes/adopt": lambda: r.adopt(tid), "reflexes/refuse": lambda: r.refuse(tid), "reflexes/revert": lambda: r.revert(tid), "reflexes/forget": lambda: r.forget(tid),
            "reflexes/subject": lambda: self.subject(d),
            "journaux/ecran": lambda: {"ok": bool(self.state.journaux.screen(d))}, "journaux/regler": lambda: self.state.journaux.fix(rid, d.get("on") is True) or {}, "journaux/effacer": lambda: self.state.journaux.clear(str(d.get("j", ""))) or {}, "journaux/config": lambda: self.state.journaux.configure(d) or {},
            "conscience/config": lambda: self.state.conscience.configure(d), "conscience/avis": lambda: self.state.conscience.opinion(d), "conscience/oublier": lambda: self.state.conscience.forget(),
            "routes/config": lambda: self.state.routes.configure(d), "routes/switch": lambda: self.state.routes.switch(rid), "routes/forget": lambda: self.state.routes.forget(), "routes/keep": lambda: (self.state.keep_answer(int(d["chat"]), int(d["message"])), self.state.routes.status())[1], "routes/prepare": lambda: self.prepare_reply(d),
            "google/app": lambda: g.set_app(d.get("client"), d.get("secret", "")), "google/connect": lambda: self.browse(g.connect(d.get("services"), d.get("write") is True)), "google/disconnect": g.disconnect,
            "outils/dossier": lambda: {"path": pc.pick_folder(download=d.get("download") is True)}, "outils/install": lambda: self.install(str(d.get("what", ""))), "sites/add": lambda: {"sites": self.sites.add(d.get("site"))}, "sites/delete": lambda: {"sites": self.sites.delete(d.get("site"))},
            "pc/switch": lambda: (self.apps.switch(d.get("on") is True), self.tools_view())[1], "pc/add": lambda: (self.apps.add(d.get("exe"), d.get("name", "")), self.tools_view())[1], "pc/choose": lambda: (self.apps.choose(str(d.get("what", "")), d.get("on") is True), self.tools_view())[1], "pc/game": lambda: (self.apps.game(d.get("key"), d.get("on") is True), self.tools_view())[1], "pc/remove": lambda: (self.apps.remove(d.get("key")), self.tools_view())[1],
            **self.access_actions(d),
            "telephone/on": lambda: self.guide_phone(self.phone.enable, True), "telephone/suite": lambda: self.guide_phone(self.phone.follow), "telephone/off": self.phone.disable, "telephone/code": self.phone.new_code, "telephone/forget": lambda: self.phone.forget(rid),
            "connecteur/login": lambda: self.browse(self.state.connectors.login(rid)),
            "creer": lambda: self.create(d), "creer/ajouter": lambda: self.create_add(d), "creer/retirer": lambda: self.create_remove(d), "creer/essayer": lambda: self.busy(lambda: self.creator.trial(d)),
            "creer/fichier": lambda: self.create_file(d), "creer/discussion": lambda: {"added": self.busy(lambda: self.creator.add([self.creator.from_chat(d["chat"])], "depuis une conversation"))},
            "savoir/chercher": lambda: self.search_savoir(str(d.get("text", ""))), "savoir/installer": lambda: self.savoir.install(rid), "savoir/pause": self.savoir.pause,
            "savoir/supprimer": lambda: self.savoir.delete(rid), "savoir/reglage": lambda: self.savoir.configure(d.get("chat")),
            **self.plugin_actions(d, rid),
            "partage": lambda: self.share(d), "pack/load": lambda: self.pack_load(d), "pack/build": lambda: self.pack_build(d),
        }
        return actions[path]() if path in actions else None

    def plugin_actions(self, d, rid):
        p, on = self.plugins, d.get("on") is True
        return {"plugins/ouvrir": lambda: (p.index_meaning(), p.view())[1], "plugins/installer": lambda: p.install(rid, on, d.get("keys")), "plugins/arreter": p.stop_job, "plugins/allumer": lambda: p.enable(rid, on), "plugins/retirer": lambda: p.remove(rid),
                "plugins/ajouter": lambda: self.plugin_add(d), "plugins/cles": lambda: p.set_keys(rid, d.get("keys")), "plugins/actualiser": p.refresh, "plugins/versions": p.updates, "plugins/mettre-a-jour": lambda: p.update(rid), "plugins/accepter": lambda: p.accept(rid, d.get("yes") is True),
                "plugins/revenir": lambda: p.rollback(rid), "plugins/domaines": lambda: p.choose_domains(d.get("domains")), "plugins/source/retirer": lambda: (p.remove_source(str(d.get("repo", ""))), p.view())[1], "plugins/traduire": lambda: self.plugin_translate(rid),
                "plugins/avis": lambda: self.plugin_answer(d), "plugins/regle": lambda: (self.state.connectors.update(str(d.get("server", "")), {"tool": d.get("tool"), "policy": d.get("policy")}), p.view())[1], "plugins/fixer": lambda: {"pinned": self.state.connectors.pin(rid.removeprefix("c:")), "view": p.view()}}

    def guide_phone(self, step, again=False):
        """Ouvre chaque page de Tailscale une seule fois, sauf si la personne redemande."""
        before = "" if again else self.phone.link
        view = step()
        if view["link"] and view["link"] != before:
            self.browse(view["link"])
        return view

    @staticmethod
    def browse(url):
        import webbrowser
        webbrowser.open(url)
        return {"url": url}

    def subject(self, d):
        """La personne dit quel était le vrai sujet d'une question : c'est la leçon du réflexe « sujet »."""
        subject = str(d.get("subject", ""))
        if subject not in LABELS and subject != "etat":
            raise ValueError("Sujet inconnu.")
        rows = self.state.memory.messages(int(d["chat"]))
        i = next((i for i, m in enumerate(rows) if m["id"] == int(d["message"]) and m["role"] == "assistant"), None)
        if not i:
            raise ValueError("Message introuvable.")
        self.state.conscience.learn(rows[i - 1]["content"], subject == "etat")
        if subject == "etat":                              # v0.83.0 : une question sur Atlas n'a pas d'IA spécialisée
            return {"ok": True, "label": "Atlas lui-même"}
        self.learn_subject(rows[i - 1]["content"], subject)
        return {"ok": True, "label": LABELS[subject]}

    def prepare_reply(self, d):
        """La personne commence à écrire : l'IA qui va sans doute répondre peut déjà se charger. Rien n'est généré ni gardé."""
        s, model = self.state, str(d.get("model", "auto"))
        if not s.routes.on or is_online(model) or d.get("level", "normal") != "normal" or s.chat_lock.locked() or s.evolutive.mode == "strict":
            return {"ready": False}
        if model in ("", "auto"):
            last = next((x["metadata"].get("routing") for x in reversed(s.memory.messages(int(d.get("chat") or 0))) if x["role"] == "assistant" and x.get("metadata")), None) if d.get("chat") else None
            model = s.router.route(str(d.get("text", ""))[:2000], False, last)["model"]
        ctx = int(d.get("num_ctx", 0) or 0)
        name, ctx, _, _ = s.engine.resolve(model, ctx if ctx in (4096, 8192, 16384, 32768) else 0, 0)
        return {"ready": s.routes.prepare(s.engine, s.share, name, ctx)}

    def learn_subject(self, text, subject):
        from .routeur import detect
        self.reflexes.add("sujet", self.reflexes.features(text), subject, detect(text))

    def search_savoir(self, text):
        """L'IA locale traduit les mots pour les bibliothèques en anglais, sauf si elle est déjà en train de répondre."""
        if not self.savoir.ready() or self.state.evolutive.mode == "strict" or not self.state.share.claim():
            return self.savoir.look(text)
        try:
            return self.savoir.look(text, self.state.engine, self.state.engine.resolve("auto", 0, 0)[0])
        except RuntimeError:                                  # Ollama est arrêté : la recherche se fait sans traduction
            return self.savoir.look(text)
        finally:
            self.state.chat_lock.release()

    def make_skill(self, mid):
        return self.state.evolver.create_from_request(self.methods.request(mid))

    # ------------------------------------------------------------------ skills et agents créés à la demande
    def busy(self, work):
        """Une demande de la personne : elle passe avant les travaux autonomes, comme un message du chat."""
        if not self.state.share.claim():
            raise ValueError("Une autre génération est en cours. Attends sa fin, puis recommence.")
        try:
            event = getattr(self.state.engine, "cancel_event", None)
            if event is not None:
                event.clear()
            return work()
        finally:
            self.state.chat_lock.release()

    def create(self, d):
        kinds = ["agent" if d.get("kind") == "agent" else "skill"]
        return {"items": self.busy(lambda: self.creator.draft(kinds, d.get("request", "")))}

    def create_add(self, d):
        if d.get("message"):
            return self.creator.add_from_message(d["chat"], d["message"])
        return {"added": self.creator.add(d.get("items"))}

    def create_remove(self, d):
        if d.get("message"):
            return self.creator.remove_from_message(d["chat"], d["message"])
        return self.creator.remove(d.get("ids") or [])

    def create_file(self, d):
        try:
            raw = base64.b64decode(str(d.get("data", "")), validate=True)
        except ValueError as exc:
            raise ValueError("Fichier mal transmis.") from exc
        name = str(d.get("name", ""))
        if name.lower().endswith((".zip", ".skill")):
            return {"pack": self.pack_load(d)}
        if not name.lower().endswith((".md", ".markdown", ".txt")):
            raise ValueError("Choisis une fiche .md ou une archive .zip.")
        return self.creator.load_file(name, raw, str(d.get("kind", "skill")))

    def share(self, d):
        chat = int(d["chat"])
        rows = self.state.memory.messages(chat)
        title = next((c["title"] for c in self.state.memory.list_chats() if c["id"] == chat), "Conversation")
        r = partage.page(title, rows, d.get("hide") is not False, [n for n in re.split(r"[,;\n]", str(d.get("names", "")))])
        name = partage.filename(title if not d.get("names") else "atlas")
        if d.get("save") is not True:
            return {**{k: r[k] for k in ("hidden", "messages")}, "html": r["html"], "name": name}
        folder = self.state.files.work / "Partages"
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / name
        if target.exists():
            target = folder / f"{target.stem}-{time.strftime('%Y%m%d-%H%M%S')}.html"
        target.write_text(r["html"], encoding="utf-8")
        return {"path": str(target), "hidden": r["hidden"], "messages": r["messages"]}

    def pack_load(self, d):
        from . import packs
        try:
            raw = base64.b64decode(str(d.get("data", "")), validate=True)
        except ValueError as exc:
            raise ValueError("Fichier mal transmis.") from exc
        return packs.load(raw, str(d.get("name", "pack.zip")), self.state.skills, self.state.connectors)

    def pack_build(self, d):
        from . import packs
        name, raw = packs.build(str(d.get("name", "")), self.state.skills, self.state.connectors, d.get("skills") or [], d.get("servers") or [])
        return {"name": name, "data": base64.b64encode(raw).decode(), "mime": "application/zip", "file": quote(name)}
