"""Mini-datacenter d'Atlas (v0.48.0) : tous les appareils autorisés réunis en une seule réserve de calcul.

Coupé par défaut. ``Parc`` tient la liste des appareils, leurs limites et leur état, puis confie le travail à trois parties :

- ``porte.py`` : la seule entrée réseau, chiffrée, et les tunnels du partage de mémoire ;
- ``taches.py`` : la file des petits travaux indépendants, repris si un appareil disparaît ;
- ``strategie.py`` et ``apprentissage.py`` : l'IA répartie, et les petits réseaux entraînés à plusieurs.

Rien n'est inventé : une puissance non mesurée reste vide, et des watts estimés sont signalés comme tels.
"""
import hashlib
import hmac
import json
import re
import secrets
import subprocess
import sys
import threading
import time
from pathlib import Path

from ..worker import secure_write
from . import appareil, porte
from .strategie import MODES, Strategy, answer_time
from .taches import Queue

CODE_LIFE, TRIES, MAX_DEVICES = 600, 5, 32
LOST = 15               # secondes sans nouvelles avant de dire qu'un appareil est absent
WATTS = {"telephone": 5, "tablette": 8, "mini": 8, "nas": 30, "portable": 45, "pc": 200, "serveur": 300}       # ordres de grandeur en plein calcul
ASK_LIFE = 600                  # une demande faite à un téléphone tient 10 minutes
PAGE_WAIT = 8                   # attente d'un travail par la page : bien plus courte que LOST, sinon le téléphone paraît absent entre deux appels
PAGE_FRESH = 15                 # la page ouverte d'un téléphone appelle toutes les 4 secondes
DEFAULT = {"on": False, "mode": "auto", "port": porte.PORT, "devices": [], "bench": {}, "results": {}, "active": None, "petites": False, "limits": {}}
NUMBERS = {"coeurs": (0, 512), "ram": (0, 4096), "batterie": (5, 100), "chaleur": (0, 110)}


def tidy(text, size=40):
    return " ".join(str(text).split())[:size]


def clean_limits(data):
    out = {}
    for k, v in (data or {}).items():
        if k in NUMBERS:
            low, high = NUMBERS[k]
            try:
                v = float(v or 0)
            except (TypeError, ValueError):
                raise ValueError("Limite invalide.") from None
            if not low <= v <= high:
                raise ValueError(f"Limite invalide : choisis entre {low} et {high}.")
            out[k] = v if k == "ram" else int(v)
        elif k in appareil.LIMITS:
            out[k] = bool(v)
    return out


class Parc:
    def __init__(self, state):
        self.state, self.file = state, Path(state.path) / "parc.json"
        self.lock, self.closing = threading.RLock(), threading.Event()
        self.config = json.loads(json.dumps(DEFAULT))
        try:
            self.config.update({k: v for k, v in json.loads(self.file.read_text(encoding="utf-8")).items() if k in DEFAULT})
        except (OSError, ValueError):
            pass
        self.gate, self.error, self.code, self.address = None, "", None, None
        self.asked = {}                        # v0.53.0 : téléphones à qui ce PC a demandé leur puissance
        self.live, self.tunnels, self.sharing, self.journal, self.seen_hosts, self.told = {}, {}, set(), [], (0, []), {}
        self.queue = Queue()
        self.meter, self.here, self.here_task, self.nodes = None, {}, None, []
        self.child = Child(self)
        self.strategy = Strategy(self)
        from .apprentissage import Learning
        self.learning = Learning(self)
        state.share.remote = self.write
        self.last_chat, self.tested, self.last_speed = time.time(), set(), None     # last_speed : vitesse mesurée de la dernière réponse du chat
        self.thread = None

    # ------------------------------------------------------------------ vie
    def start(self):
        """Au démarrage d'Atlas : rouvre la porte si la personne l'avait laissée ouverte."""
        if self.config["on"]:
            self._open()
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()
        self.child.start()
        Join.resume(self)

    def close(self):
        self.closing.set()
        self.strategy.cancel.set()
        self.learning.cancel.set()
        self.queue.cancel()
        self.child.close()
        Join.halt()
        self._shut()

    def save(self):
        with self.lock:
            secure_write(self.file, json.dumps(self.config, ensure_ascii=False, indent=2).encode())

    def say(self, text):
        with self.lock:
            if self.journal and self.journal[-1]["text"] == text:
                return
            self.journal = [*self.journal, {"at": time.time(), "text": text}][-40:]
        self.state.activity.say("atlas", "Mini-datacenter : " + text)

    def _open(self):
        try:
            self.gate = porte.Gate(self, self.file.parent / "parc-porte", port=self.config["port"])
        except (OSError, ValueError) as exc:
            self.error = f"La porte des appareils n'a pas pu s'ouvrir : {exc}"
            return
        self.error = ""
        for d in self.config["devices"]:
            if not d.get("page"):
                self.tunnels[d["id"]] = porte.Tunnel()
        threading.Thread(target=self.gate.serve_forever, daemon=True).start()
        a = self.config["active"]
        if a and all(i in self.tunnels for i in a["devices"]):
            self.strategy.active = a
            self.sharing |= set(a["devices"])

    def _shut(self):
        gate, self.gate = self.gate, None
        for t in self.tunnels.values():
            t.close()
        self.tunnels = {}
        if gate:
            gate.shutdown()
            gate.server_close()

    def switch(self, on):
        """Démarre ou arrête le mini-datacenter. Arrêté, plus rien n'écoute et les appareils se mettent en attente."""
        with self.lock:
            if on and not self.config["on"]:
                self._open()
                if self.error:
                    raise ValueError(self.error)
                self.say("Mini-datacenter démarré.")
            elif not on and self.config["on"]:
                active = self.strategy.active
                self.halt()
                self.config["active"] = active
                self._shut()
                self.live, self.code = {}, None
                self.say("Mini-datacenter arrêté.")
            self.config["on"] = bool(on)
            self.save()
        return self.view()

    @property
    def running(self):
        """Un travail est en cours. Une IA répartie prête à répondre ne compte pas."""
        return bool(self.strategy.running or self.learning.running or self.queue.view()["rows"])

    def halt(self):
        """Arrêt d'urgence : tout calcul s'arrête sur tous les appareils, et la mémoire prêtée est rendue."""
        self.strategy.halt()
        self.learning.cancel.set()
        self.queue.cancel()
        self.child.kill()
        for t in self.tunnels.values():
            t.cut()

    # ------------------------------------------------------------------ appareils
    def device(self, i):
        return next((d for d in self.config["devices"] if d["id"] == i), None) or {"id": i, "name": "Appareil retiré", "info": {}, "bench": {}, "limits": {}}

    def name(self, i):
        return "Ce PC" if i == "pc" else self.device(i)["name"]

    def seen(self, i, age=LOST):
        d = self.live.get(i)
        return bool(d) and time.monotonic() - d["seen"] < age

    def limits(self, i):
        """Limites en vigueur : la plus prudente entre celles d'Atlas et celles choisies sur l'appareil."""
        return appareil.merge(self.device(i).get("limits"), self.live.get(i, {}).get("local"))

    def usable(self, i, what):
        d = self.device(i)
        if not self.config["on"] or not self.seen(i) or self.live[i].get("blocked") or not self.limits(i)[what]:
            return False
        return what == "taches" or not d.get("page") and bool(d["info"].get("engine"))

    def lending(self, i, age=LOST):
        """L'appareil prête sa mémoire en ce moment. ``told`` : si on vient de lui dire d'arrêter, son moteur se ferme, même s'il disait encore tourner."""
        t = self.tunnels.get(i)
        return bool(t) and i in self.sharing and self.told.get(i, False) and self.seen(i, age) and bool(self.live[i].get("share"))

    def share(self, i, on):
        (self.sharing.add if on else self.sharing.discard)(i)

    def add_device(self, data, page=False):
        info = data.get("info") if isinstance(data.get("info"), dict) else {}
        token = secrets.token_urlsafe(32)
        d = {"id": secrets.token_hex(8), "name": tidy(data.get("name")) or "Appareil", "hash": hashlib.sha256(token.encode()).hexdigest(), "created": time.time(), "limits": {}, "info": json.loads(json.dumps(info)[:20000]) if len(json.dumps(info)) < 20000 else {},
             "bench": {}, **({"page": True} if page else {})}
        with self.lock:
            if len(self.config["devices"]) >= MAX_DEVICES:
                raise ValueError(f"{MAX_DEVICES} appareils au plus.")
            names = {x["name"] for x in self.config["devices"]}
            base, k = d["name"], 2
            while d["name"] in names:
                d["name"], k = f"{base[:36]} {k}", k + 1
            self.config["devices"].append(d)
            if not page:
                self.tunnels[d["id"]] = porte.Tunnel()
            self.save()
        self.say(f"Appareil ajouté : {d['name']}.")
        self.queue.add("mesure", {}, "Mesurer " + d["name"], only=d["id"], priority=1)
        return d, token

    def remove(self, i):
        with self.lock:
            name = self.name(i)
            self.config["devices"] = [d for d in self.config["devices"] if d["id"] != i]
            self.live.pop(i, None)
            self.share(i, False)
            t = self.tunnels.pop(i, None)
            self.save()
        if t:
            t.close()
        self.queue.lost(i)
        a = self.strategy.active
        if a and i in a["devices"]:
            self.strategy.stop()
        self.say(f"Appareil retiré : {name}.")
        return self.view()

    def update(self, i, data):
        """Renomme un appareil ou change ses limites."""
        with self.lock:
            d = self.device(i)
            if i == "pc":
                self.config["limits"] = {**self.config["limits"], **clean_limits(data.get("limits"))}
            elif "hash" not in d:
                raise ValueError("Appareil introuvable.")
            else:
                if tidy(data.get("name", "")):
                    d["name"] = tidy(data["name"])
                d["limits"] = {**d["limits"], **clean_limits(data.get("limits"))}
            self.save()
        return self.view()

    # ------------------------------------------------------------------ appelé par la porte
    def invite(self):
        """Nouvelle invitation, valable 10 minutes et une seule fois."""
        if not self.gate:
            raise ValueError("Démarre d'abord le mini-datacenter.")
        hosts = porte.addresses()
        if not hosts:
            raise ValueError("Ce PC n'est relié à aucun réseau.")
        code = "%08d" % secrets.randbelow(10 ** 8)
        with self.lock:
            self.code = {"text": code, "until": time.time() + CODE_LIFE, "tries": TRIES, "hosts": hosts, "id": ""}
        host = "%s:%d" % (hosts[0], self.gate.server_port)
        return {"invitation": self.invitation(code), "command": f"curl -kfsS --pinnedpubkey sha256//{self.gate.pin} https://{host}/a/{code}|sh", "until": self.code["until"], "hosts": hosts}

    def invitation(self, code):
        return "atlas:%s:%d:%s:%s" % (",".join(self.code["hosts"]), self.gate.server_port, code, self.gate.fingerprint)

    def code_ok(self, code):
        with self.lock:
            c = self.code
            if not c or c["id"] or c["until"] < time.time() or c["tries"] <= 0:
                return False
            if not hmac.compare_digest(c["text"], str(code)):
                c["tries"] -= 1
                return False
            return True

    def pair(self, data):
        with self.lock:
            if not self.code_ok(data.get("code", "")):
                return None
            d, token = self.add_device(data)
            self.code["id"] = d["id"]
        return {"id": d["id"], "token": token}

    def known(self, ident, token):
        d = next((d for d in self.config["devices"] if d["id"] == ident and not d.get("page")), None)
        return ident if d and hmac.compare_digest(d["hash"], hashlib.sha256(token.encode()).hexdigest()) else None

    def heard(self, i, data):
        """Garde les nouvelles de l'appareil. Les valeurs viennent du réseau : seuls les champs connus sont lus."""
        keep = {k: data.get(k) for k in ("cpu", "ram", "ram_free", "temp", "watts", "disk_free", "threads", "lend", "progress", "atlas") if isinstance(data.get(k), (int, float))}
        keep.update({k: str(data.get(k) or "")[:200] for k in ("blocked", "task", "brain", "error")}, share=bool(data.get("share")), engine_ready=bool(data.get("engine_ready")), local=clean_safe(data.get("local")),
                    battery={k: v for k, v in (data.get("battery") if isinstance(data.get("battery"), dict) else {}).items() if isinstance(v, (int, float, bool))},
                    gpus=[{k: g.get(k) for k in ("name", "vendor", "vram", "vram_free", "load", "temp", "watts") if isinstance(g.get(k), (str, int, float))} for g in (data.get("gpus") if isinstance(data.get("gpus"), list) else [])[:16] if isinstance(g, dict)])
        if "atlas" in keep:
            keep["atlas"] = max(0, min(100, round(keep["atlas"])))
        with self.lock:
            fresh = not self.seen(i)
            self.live[i] = {**keep, "seen": time.monotonic()}
        if fresh:
            self.say(f"{self.name(i)} est connecté.")

    def hosts(self):
        """Adresses de ce PC, relues au plus une fois par minute : certains systèmes mettent des secondes à répondre."""
        at, found = self.seen_hosts
        if not found or time.monotonic() - at > 60:
            self.seen_hosts = at, found = time.monotonic(), porte.addresses()
        return found

    def beat(self, i, data):
        self.heard(i, data)
        task = str(data.get("task") or "")
        ours = not task or self.queue.beat(i, task, float(data.get("progress") or 0))
        busy = i in self.sharing or task
        share = self.told[i] = i in self.sharing
        return {"limits": self.device(i)["limits"], "cancel": "" if ours else task, "share": share, "hosts": self.hosts(), "wait": 2 if busy else 3 if self.strategy.running else 5}

    def fits(self, i):
        """Un appareil qui prête sa mémoire au chat ne reçoit rien d'autre : la réponse en cours passe avant tout."""
        def ok(t):
            if t["kind"] in ("moteur", "mesure") and t["only"]:
                return True
            if i in self.sharing or self.live.get(i, {}).get("blocked"):
                return False
            if t["kind"] == "texte" and self.live.get(i, {}).get("share"):
                return False                                # le partage vient de finir ici, mais l'appareil ne l'a pas encore arrêté
            return self.limits(i)["ia" if t["kind"] in ("ia", "texte") else "taches"]
        return ok

    def next_task(self, i, data):
        self.heard(i, data)
        self.queue.lost(i, back=True)                       # il demande du travail : il n'a donc plus la tâche d'avant (programme relancé)
        gate = self.gate
        task = self.queue.wait_task(i, 25, self.fits(i), lambda: self.gate is gate and i in self.tunnels) if not data.get("blocked") else None
        eco = self.config["mode"] == "eco" and not task and i not in self.sharing
        return {"task": task, "client": porte.client_digest(), "rest": 20 if eco else 5 if data.get("blocked") else 0}

    def result(self, i, data):
        tid, value = str(data.get("id", "")), data.get("result")
        t = self.queue.rows.get(tid)
        if t and t["kind"] == "mesure" and t["device"] == i and isinstance(value, dict):
            with self.lock:
                self.device(i)["bench"] = {**{k: v for k, v in value.items() if k in ("sha", "memoire", "reseau", "threads", "numpy") and isinstance(v, (int, float, bool))}, "at": time.time(),
                                           "reseau_pc": {k: v for k, v in (value.get("reseau_pc") or {}).items() if isinstance(v, (int, float))}}
                self.save()
                if not self.config["bench"]:
                    self.child.bench()              # sans mesure de ce PC, la puissance de l'appareil ne se compare à rien
        return {"ok": self.queue.finish(i, tid, value if isinstance(value, dict) else None, str(data.get("error") or "")[:300], str(data.get("stopped") or "")[:200])}

    # ------------------------------------------------------------------ téléphone sans installation (page web)
    def page(self, phone, data):
        """Appels de la page du téléphone. ``phone`` a déjà été reconnu par ``telephone.py``."""
        i = "tel-" + phone["id"]
        with self.lock:
            d = next((d for d in self.config["devices"] if d["id"] == i), None)
            if data.get("action") == "etat":
                return {"on": self.config["on"], "joined": bool(d), "ask": self.waiting(phone["id"])}
            if data.get("action") == "non":                    # refusé sur le téléphone : le PC n'insiste pas
                self.asked.pop(phone["id"], None)
                return {"ok": True}
            if not self.config["on"]:
                raise ValueError("Le mini-datacenter est arrêté sur le PC.")
            if data.get("action") == "stop":
                self.live.pop(i, None)
                self.queue.lost(i)
                return {"ok": True}
            if not d:
                info = data.get("info") if isinstance(data.get("info"), dict) else {}
                info = {"system": "page web", "kind": "tablette" if info.get("tablet") else "telephone", "cpu": tidy(info.get("cpu", ""), 80), "cores": int(info.get("cores") or 1) if isinstance(info.get("cores"), (int, float)) else 1, "ram": info.get("ram") if isinstance(info.get("ram"), (int, float)) else 0,
                        "gpus": [{"name": tidy(info["gpu"], 80), "vendor": "autre", "vram": 0, "unified": True}] if info.get("gpu") else [], "npus": [], "features": [], "engine": False}
                d = {"id": i, "name": tidy(phone["name"]) + " (page)", "hash": "", "created": time.time(), "limits": {}, "info": info, "bench": {}, "page": True}
                self.config["devices"].append(d)
                self.save()
                self.queue.add("mesure", {}, "Mesurer " + d["name"], only=i, priority=1)
        self.asked.pop(phone["id"], None)
        if data.get("action") == "resultat":
            return self.result(i, data)
        if data.get("action") == "battement":
            return self.beat(i, data)
        self.heard(i, data)
        b, L = self.live[i]["battery"], self.limits(i)
        if b and not b.get("plugged") and (L["secteur"] or (b.get("percent") or 100) < L["batterie"]):
            return {"task": None, "blocked": "branche ce téléphone pour reprendre", "rest": 20}
        return {"task": self.queue.wait_task(i, PAGE_WAIT, self.fits(i)), "rest": 1}

    def linked(self):
        """Téléphones reliés à Atlas dans « Mon téléphone »."""
        plus = getattr(self.state, "plus", None)
        return plus.phone if plus else None

    def waiting(self, pid):
        """Le PC a demandé la puissance de ce téléphone il y a peu, et il n'a pas encore répondu."""
        return pid in self.asked and time.monotonic() - self.asked[pid] < ASK_LIFE

    def ask(self, pid):
        """Demande sa puissance à un téléphone relié : sa page affiche un bouton, et la personne y répond une seule fois."""
        phone = self.linked()
        p = next((p for p in phone.config["devices"] if p["id"] == pid), None) if phone else None
        if not p:
            raise ValueError("Téléphone introuvable. Relie-le d'abord dans « Mon téléphone ».")
        self.switch(True)
        self.asked[pid] = time.monotonic()
        self.say(f"Puissance demandée à {p['name']}.")
        return self.view()

    def phones(self):
        """Téléphones reliés qui ne prêtent rien en ce moment. ``open`` : leur page d'Atlas est ouverte."""
        phone, now = self.linked(), time.time()
        if not phone:
            return []
        rows = [(p, phone.last.get(p["id"], p["seen"])) for p in list(phone.config["devices"]) if not self.seen("tel-" + p["id"])]
        return [{"id": p["id"], "name": p["name"], "open": bool(phone.open and now - at < PAGE_FRESH), "asked": self.waiting(p["id"]), "seen": at, "url": phone.url} for p, at in rows]

    # ------------------------------------------------------------------ travaux de fond confiés à un appareil
    def write(self, job, system, user, predict):
        """Texte écrit par la petite IA d'un appareil quand le PC est pris par le chat. None : Atlas attend son tour comme avant."""
        if not self.config["on"] or self.config["mode"] == "eco":
            return None
        floor = 0 if self.config["petites"] else self.engine_size() / 2
        ready = [d["id"] for d in self.config["devices"] if d.get("ia") and self.usable(d["id"], "ia") and d["id"] not in self.sharing and next((m[3] for m in appareil.MODELS if m[0] == d["ia"]), 0) >= floor]
        if not ready:
            return None
        tid = self.queue.add("texte", {"system": system[:30000], "user": user[:24000], "predict": predict, "json": True}, "Écrire pour " + tidy(getattr(job, "message", "") or type(job).__name__, 60), fits=lambda i: i in ready, tries=1)
        t = self.queue.gather([tid], job.check, 600)[0]
        return str((t.get("result") or {}).get("texte") or "") or None

    def engine_size(self):
        try:
            name = self.state.engine.resolve("auto")[0]
            return next((m["gb"] * 1e9 for m in self.state.neurolab.models() if m["name"] == name), 0)
        except Exception:
            return 0

    def install_ai(self, i, name):
        d = self.device(i)
        if not self.usable(i, "ia"):
            raise ValueError("Cet appareil ne peut pas recevoir d'IA maintenant.")
        model = next((m for m in appareil.MODELS if m[0] == name), None)
        if not model:
            raise ValueError("Cette IA n'est pas proposée.")
        if model[5] > (self.live[i].get("ram_free") or 0):
            raise ValueError(f"Cette IA demande {model[5]:g} Gio de mémoire libre.")
        tid = self.queue.add("ia", {"nom": name}, f"Installer {name} sur {d['name']}", only=i, priority=0)

        def follow():
            t = self.queue.gather([tid], lambda: None, 4 * 3600)[0]
            if t["state"] == "fait":
                with self.lock:
                    d["ia"] = name
                    self.save()
                t = self.queue.gather([self.queue.add("texte", {"system": "Réponds en français.", "user": "Explique en trois phrases ce qu'est une marée.", "predict": 80}, "Essayer " + name, only=i, priority=0)], lambda: None, 600)[0]
                if t["state"] == "fait":
                    with self.lock:
                        d["ia_vitesse"] = t["result"].get("vitesse")
                        self.save()
            self.say(f"{d['name']} : " + (f"{name} est prête." if t["state"] == "fait" else t["error"]))
        threading.Thread(target=follow, daemon=True).start()
        return self.view()

    # ------------------------------------------------------------------ surveillance
    def _loop(self):
        known = set()
        while not self.closing.wait(3):
            try:
                self.tick(known)
            except Exception as exc:                    # la surveillance ne doit jamais s'arrêter
                self.say(f"Surveillance : {exc}")

    def tick(self, known):
        for i in [d["id"] for d in self.config["devices"]]:
            if self.seen(i):
                known.add(i)
            elif i in known:
                known.discard(i)
                self.queue.lost(i, back=True)
                self.say(f"{self.name(i)} ne répond plus. Ses tâches repartent ailleurs.")
        if self.state.chat_lock.locked():
            self.last_chat = time.time()
        if not self.config["on"]:
            return
        self.strategy.tick()
        idle = time.time() - self.last_chat > 600 and not self.running
        a = self.strategy.active
        if idle and a and self.config["mode"] in ("auto", "performance", "apprentissage"):
            ready = {d["id"] for d in self.config["devices"] if self.usable(d["id"], "partage")}
            if ready - set(self.tested) and time.time() - self.strategy.last_run > 6 * 3600:        # nouvel appareil : la répartition est refaite quand le PC est libre
                self.tested |= ready
                self.say("Nouvel appareil : Atlas refait les essais pendant que le PC est libre.")
                self.strategy.launch(a["source"])
        elif idle and self.config["mode"] == "apprentissage" and any(self.usable(d["id"], "taches") for d in self.config["devices"]):
            self.learning.due()

    # ------------------------------------------------------------------ mesures et énergie
    def measure(self, only=""):
        """« Tester les performances » : la même mesure sur ce PC et sur chaque appareil présent."""
        rows = [d for d in self.config["devices"] if self.seen(d["id"]) and only in ("", d["id"])]
        for d in rows:
            self.queue.add("mesure", {}, "Mesurer " + d["name"], only=d["id"], priority=1)
        if only in ("", "pc"):
            self.child.bench()
        return self.view()

    def watts(self, devices):
        """(watts, mesurés ?) de ce PC et de ces appareils en plein calcul."""
        total, measured = 0.0, True
        for i in ["pc", *devices]:
            live = self.here if i == "pc" else self.live.get(i, {})
            w = live.get("watts")
            if not w:
                w, measured = WATTS.get("pc" if i == "pc" else self.device(i)["info"].get("kind"), 100), False
            total += w
        return round(total, 1), measured

    def keep_results(self, name, rows, model):
        with self.lock:
            keep = ("id", "label", "devices", "at", "chargement", "lecture", "ecriture", "attente_ms", "watts", "watts_measured", "parts", "error")
            r = self.config["results"]
            r.pop(name, None)
            r[name] = {"at": time.time(), "total": model["total"], "moe": model["moe"], "rows": [{k: x[k] for k in keep if k in x} for x in rows]}
            for old in list(r)[:-12]:
                del r[old]
            self.tested = {d["id"] for d in self.config["devices"] if self.seen(d["id"])}
            self.save()

    def remember_active(self, a):
        with self.lock:
            self.config["active"] = a
            self.save()

    # ------------------------------------------------------------------ découverte passive
    def discover(self):
        """Appareils déjà connus de ce PC : liste Tailscale et table des voisins du système. Atlas n'envoie rien et ne sonde aucun port."""
        found, mine = [], set(porte.addresses())
        try:
            from ..telephone import command
            info = json.loads(command(["status", "--json"]))
            for p in (info.get("Peer") or {}).values():
                ip = next((a for a in p.get("TailscaleIPs") or [] if ":" not in a), "")
                if ip:
                    found.append({"name": tidy(p.get("HostName") or p.get("DNSName")), "ip": ip, "system": tidy(p.get("OS", ""), 20), "online": bool(p.get("Online")), "via": "Tailscale"})
        except (ValueError, AttributeError, OSError):
            pass
        import re
        table = appareil.run(["arp", "-a"]) or appareil.text("/proc/net/arp")
        for line in table.splitlines():
            m = re.search(r"(\d+\.\d+\.\d+\.\d+)", line)
            mac = re.search(r"([0-9a-f]{2}[:-]){5}[0-9a-f]{2}", line, re.I)
            if m and mac and porte.private_ip(m[1]) and m[1] not in mine and not m[1].endswith((".255", ".1")) and not re.match(r"(ff|01|33|00)[:-](ff|00|33)[:-](ff|5e|00)", mac[0], re.I):
                found.append({"name": "", "ip": m[1], "system": "", "online": True, "via": "réseau de la maison"})
        joined = {tidy(d["name"]).lower() for d in self.config["devices"]}
        return {"found": [f for f in found if not f["name"] or f["name"].lower() not in joined][:40]}

    # ------------------------------------------------------------------ écran
    def view(self):
        if self.meter is None:
            self.meter = appareil.Meter()
        load = self.state.load.read()
        gpus = [{"name": g.get("name", "Carte graphique"), "load": g.get("percent"), "vram": g.get("vram_total"), "vram_free": round((g.get("vram_total") or 0) - (g.get("vram_used") or 0), 1)} for g in load["gpus"]]
        self.here = {"cpu": load["cpu"]["percent"], "ram": load["ram"]["total"], "ram_free": round(load["ram"]["total"] - load["ram"]["used"], 1), "gpus": gpus, "temp": appareil.temperature(), "watts": self.meter.watts(), "battery": self.meter.battery.read()}
        for g, n in zip(gpus, appareil.nvidia() if any("nvidia" in g["name"].lower() for g in gpus) else []):
            g.update(temp=n["temp"], watts=n["watts"])
        rows = [{"id": "pc", "name": "Ce PC", "online": True, "state": "calcule" if self.child.busy else "principal", "info": self.child.info(), "bench": self.config["bench"], "live": self.here, "limits": self.config["limits"], "blocked": ""}]
        tasks = self.queue.view()
        for d in self.config["devices"]:
            i, online = d["id"], self.seen(d["id"])
            live = self.live.get(i, {}) if online else {}
            state = "absent" if not online else live.get("blocked") or ("prête sa mémoire" if live.get("share") else "calcule" if live.get("task") else "en veille")
            rows.append({"id": i, "name": d["name"], "online": online, "state": state, "blocked": live.get("blocked", ""), "info": d["info"], "bench": d["bench"], "live": {k: v for k, v in live.items() if k != "seen"}, "limits": d["limits"], "effective": self.limits(i),
                         "page": bool(d.get("page")), "ia": d.get("ia", ""), "ia_speed": d.get("ia_vitesse"), "created": d["created"]})
        for r in rows:
            w = r["live"].get("watts")
            r["watts"], r["watts_measured"] = (w, True) if w else (WATTS.get(r["info"].get("kind", "pc"), 100), False)
            mine, ref = r["bench"].get("sha"), self.config["bench"].get("sha")
            r["power"] = round(mine * 100 / ref) if mine and ref else None
            r["nn_power"] = r["bench"].get("reseau")
        on = [r for r in rows if r["online"]]
        total = lambda f: round(sum(f(r) or 0 for r in on), 1)
        code = self.code if self.code and (self.code["until"] > time.time() or self.code["id"]) else None
        return {"on": self.config["on"], "running": bool(self.gate), "error": self.error, "mode": self.config["mode"], "modes": MODES, "petites": self.config["petites"], "devices": rows, "phones": self.phones(), "tasks": tasks, "journal": self.journal[::-1][:15], "invited": self.code["id"] if code else "",
                "sum": {"count": len(on), "power": sum(r["power"] or 0 for r in on) or None, "unmeasured": sum(r["power"] is None for r in on), "ram": total(lambda r: r["live"].get("ram") or r["info"].get("ram")), "ram_free": total(lambda r: r["live"].get("ram_free")),
                        "vram": total(lambda r: sum(g.get("vram") or 0 for g in r["live"].get("gpus") or [])), "vram_free": total(lambda r: sum(g.get("vram_free") or 0 for g in r["live"].get("gpus") or [])),
                        "watts": total(lambda r: r["watts"]), "watts_measured": all(r["watts_measured"] for r in on)},
                "strategy": self.strategy.view(), "learning": self.learning.view(), "results": self.config["results"], "models": self.models(), "ai": [{"name": m[0], "gb": round(m[3] / 1e9, 1), "ram": m[5]} for m in appareil.MODELS],
                "nodes": [{"name": n["name"]} for n in self.state.cluster.list()], "joined": Join.status(self), "speed": self.last_speed}

    def models(self):
        out = []
        for m in self.state.neurolab.models():
            if m["ok"] or m["name"].startswith("llama.cpp/"):      # une IA en plusieurs fichiers se répartit aussi
                out.append({"name": m["name"], "gb": m["gb"]})
        return out

    # ------------------------------------------------------------------ adresses /api/parc/…
    def get(self, name, query):
        if name == "":
            return self.view()
        if name == "decouvrir":
            return self.discover()
        raise ValueError("Adresse inconnue.")

    def post(self, name, data):
        i = str(data.get("id", ""))
        if name == "marche":
            return self.switch(bool(data.get("on")))
        if name == "demander":
            return self.ask(i)
        if name == "inviter":
            from ..qr import matrix
            out = self.invite()
            return {**out, "qr": matrix(out["command"]), "public": public_network(), "away": any(h.startswith("100.") for h in out["hosts"])}
        if name == "mode":
            if data.get("mode") not in MODES:
                raise ValueError("Mode inconnu.")
            with self.lock:
                self.config["mode"] = data["mode"]
                self.save()
            return self.view()
        if name == "petites":
            self.config["petites"] = bool(data.get("on"))
            self.save()
            return self.view()
        if name == "appareil":
            return self.update(i, data)
        if name == "retirer":
            return self.remove(i)
        if name == "mesurer":
            return self.measure(i)
        if name == "optimiser":
            if not self.config["on"]:
                raise ValueError("Démarre d'abord le mini-datacenter.")
            self.strategy.launch(data.get("model", ""), bool(data.get("quick")), force=bool(data.get("quick")))
            return self.view()
        if name == "arreter":
            self.halt()
            return self.view()
        if name == "fin":
            self.strategy.stop()
            return self.view()
        if name == "ia":
            return self.install_ai(i, str(data.get("name", "")))
        if name == "apprendre":
            self.learning.launch(str(data.get("task", "addition")), str(data.get("how", "concours")))
            return self.view()
        if name == "rejoindre":
            return Join.start(self, str(data.get("invitation", "")), tidy(data.get("name", "")))
        if name == "quitter":
            return Join.leave(self)
        raise ValueError("Action inconnue.")


def public_network():
    """Windows classe un réseau de ce PC en « Public » : son pare-feu y refuse d'ordinaire les autres appareils. Lecture seule."""
    if sys.platform != "win32":
        return False
    return "public" in appareil.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", "Get-NetConnectionProfile | ForEach-Object { $_.NetworkCategory.ToString() }"], 8).lower()


def clean_safe(data):
    try:
        return clean_limits(data if isinstance(data, dict) else {})
    except ValueError:
        return {}


class Child:
    """Ce PC participe aussi aux petits travaux, dans un programme à part et de basse priorité, jamais pendant une réponse."""

    def __init__(self, parc):
        self.parc, self.proc, self.busy, self.wanted = parc, None, "", threading.Event()
        self._info = None

    def info(self):
        if self._info is None:
            self._info = {**appareil.describe(), "kind": "portable" if appareil.Battery().read().get("present") else "pc"}
        return self._info

    def start(self):
        threading.Thread(target=self._loop, daemon=True).start()

    def run(self, task, timeout=3600):
        """Exécute une tâche connue dans un processus séparé et rend son résultat."""
        cores = appareil.os.cpu_count() or 1
        env = {**appareil.os.environ, **{k: str(max(1, cores // 2)) for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}}
        flags = appareil.NO_WINDOW | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
        p = self.proc = subprocess.Popen([sys.executable, str(porte.CLIENT), "calcul"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, creationflags=flags)
        try:
            out, err = p.communicate(json.dumps(task).encode(), timeout)
        except subprocess.TimeoutExpired:
            p.kill()
            p.communicate()
            raise ValueError("Calcul trop long.") from None
        if p.returncode:
            raise ValueError(err.decode("utf-8", "replace").strip()[-300:] or "Calcul arrêté.")
        return json.loads(out)

    def kill(self):
        if self.proc and self.proc.poll() is None:
            self.proc.kill()

    def bench(self):
        self.wanted.set()

    def _loop(self):
        while not self.parc.closing.wait(0.5):
            try:
                if self.wanted.is_set():
                    self.wanted.clear()
                    self.busy = "mesure"
                    out = self.run({"kind": "mesure"}, 300)
                    self.parc.config["bench"] = {**out, "at": time.time()}
                    self.parc.save()
                elif not self.parc.state.chat_lock.locked() and self.parc.learning.running:
                    task = self.parc.queue.take("pc", lambda t: t["kind"] == "reseau")
                    if task:
                        self._work(task)
            except Exception as exc:
                if not self.parc.closing.is_set():
                    self.parc.say(f"Ce PC : {str(exc)[:200]}")
            finally:
                self.busy = ""

    def _work(self, task):
        self.busy, done, stop = task["kind"], {}, False

        def go():
            try:
                done["result"] = self.run(task)
            except Exception as exc:
                done["error"] = str(exc)[:300]
        t = threading.Thread(target=go, daemon=True)
        t.start()
        while t.is_alive():
            t.join(0.5)
            stop = self.parc.state.chat_lock.locked()
            if stop or not self.parc.queue.beat("pc", task["id"]):      # le chat reprend la main tout de suite ; un autre appareil refera ce travail
                self.kill()
                t.join(10)
                break
        self.parc.queue.finish("pc", task["id"], done.get("result"), done.get("error", ""), "le PC répond au chat" if stop else "")

    def close(self):
        self.kill()


class Join:
    """« Rejoindre un autre PC » : cet Atlas devient un appareil d'un autre Atlas. Le même client que sur les autres appareils, dans son dossier à part."""
    proc = None

    @classmethod
    def home(cls, parc):
        return parc.file.parent / "parc-client"

    @classmethod
    def command(cls, parc, *args):
        env = {**appareil.os.environ, "ATLAS_APPAREIL": str(cls.home(parc))}
        return subprocess.Popen([sys.executable, str(porte.CLIENT), *args], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE if args[0] == "relier" else subprocess.DEVNULL, stderr=subprocess.PIPE if args[0] == "relier" else subprocess.DEVNULL, env=env, creationflags=appareil.NO_WINDOW)

    @classmethod
    def status(cls, parc):
        try:
            c = json.loads((cls.home(parc) / "appareil.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return {"host": c["hosts"][0], "name": c["name"], "running": bool(cls.proc and cls.proc.poll() is None)}

    @classmethod
    def start(cls, parc, invitation, name):
        appareil.parse_invite(invitation)
        p = cls.command(parc, "relier", invitation, "--sans-demarrer", "--fixe", *(["--nom", name] if name else []))
        try:
            _, err = p.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            p.kill()
            raise ValueError(cls.blocked(invitation)) from None
        if p.returncode:
            if re.search(r"timed out|WinError 100(60|61|65|51)|refused|unreachable|No route", err.decode("utf-8", "replace")):
                raise ValueError(cls.blocked(invitation))
            raise ValueError(err.decode("utf-8", "replace").strip().removeprefix("Atlas : ")[-300:] or "L'autre PC a refusé.")
        cls.resume(parc)
        return parc.view()

    @staticmethod
    def blocked(invitation):
        """Aucune adresse de l'autre PC n'a répondu : ce qu'il faut vérifier, du plus simple au plus rare."""
        away = any(h.startswith("100.") for h in appareil.parse_invite(invitation)[0])
        return ("L'autre PC ne répond pas. Vérifie qu'Atlas y est ouvert et que son mini-datacenter est démarré. " +
                ("Allume Tailscale sur les deux PC, puis recommence : Windows bloque souvent la liaison directe." if away else "Allume Tailscale sur les deux PC, puis crée une nouvelle invitation : le pare-feu de Windows bloque souvent la liaison directe."))

    @classmethod
    def resume(cls, parc):
        if cls.status(parc) and not (cls.proc and cls.proc.poll() is None):
            cls.proc = cls.command(parc, "travailler")
            from ..ollama import bind_to_parent
            bind_to_parent(cls.proc)

    @classmethod
    def halt(cls):
        if cls.proc and cls.proc.poll() is None:
            cls.proc.terminate()
            try:
                cls.proc.wait(5)
            except subprocess.TimeoutExpired:
                cls.proc.kill()
        cls.proc = None

    @classmethod
    def leave(cls, parc):
        import shutil
        cls.halt()
        shutil.rmtree(cls.home(parc), ignore_errors=True)
        return parc.view()
