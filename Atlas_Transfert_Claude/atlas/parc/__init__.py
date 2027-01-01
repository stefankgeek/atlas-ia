"""Mini-datacenter d'Atlas (v0.48.0) : tous les appareils autorisés réunis en une seule réserve de calcul.

Coupé par défaut. ``Parc`` tient la liste des appareils, leurs limites et leur état, puis confie le travail à trois parties :

- ``porte.py`` : la seule entrée réseau, chiffrée, et les tunnels du partage de mémoire ;
- ``taches.py`` : la file des petits travaux indépendants, repris si un appareil disparaît ;
- ``strategie.py`` et ``apprentissage.py`` : l'IA répartie, et les petits réseaux entraînés à plusieurs.

Rien n'est inventé : une puissance non mesurée reste vide, et des watts estimés sont signalés comme tels.
"""
import hashlib
import hmac
import http.client
import json
import re
import secrets
import socket
import subprocess
import sys
import threading
import time
from functools import partial
from pathlib import Path

from ..background import parse_object
from ..worker import secure_write
from . import appareil, copies, echange, porte, releve, sonnette, travaux
from .strategie import MODES, Strategy, answer_time
from .taches import Queue

CODE_LIFE, TRIES, MAX_DEVICES = 600, 5, 32
LOST = 15               # secondes sans nouvelles avant de dire qu'un appareil est absent
WATTS = {"telephone": 5, "tablette": 8, "mini": 8, "nas": 30, "portable": 45, "pc": 200, "serveur": 300}       # ordres de grandeur en plein calcul
ASK_LIFE = 600                  # une demande faite à un téléphone tient 10 minutes
PAGE_WAIT = 8                   # attente d'un travail par la page : bien plus courte que LOST, sinon le téléphone paraît absent entre deux appels
PAGE_IA, PAGE_RAM, PAGE_CTX = "qwen3-1.7b", 6, 4096         # v0.56.0 : IA confiée à la page d'un téléphone. Plus petite, elle se trompe trop ; sous 6 Go de mémoire, la page se ferme
IA_RETRY, LIGHT_MAX = 86400, 300        # une installation ratée est retentée le lendemain ; un texte de fond trop long pour l'appareil reste sur le PC
PAGE_FRESH = 15                 # la page ouverte d'un téléphone appelle toutes les 4 secondes
DEFAULT = {"on": False, "mode": "auto", "port": porte.PORT, "devices": [], "bench": {}, "results": {}, "active": None, "petites": False, "limits": {}, "auto": True, "learn_on_connect": True, "learn_cycles": 1, "learn_multiplier": 1, "eteint": None, "discret": False, "sonnette": {"on": True, "maison": False}}
NUMBERS = {"puissance": (0, 100), "coeurs": (0, 512), "ram": (0, 4096), "batterie": (5, 100), "chaleur": (0, 110)}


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
            if not low <= v <= high or k == "puissance" and 0 < v < 10:
                raise ValueError(f"Limite invalide : choisis entre {10 if k == 'puissance' else low} et {high}.")
            out[k] = v if k == "ram" else int(v)
        elif k == "rythme":
            if v not in ("", *appareil.RHYTHMS):
                raise ValueError("Choix inconnu : « Quand tu te sers de la machine ».")
            out[k] = v
        elif k in appareil.LIMITS:
            out[k] = bool(v)
    if "rythme" in out:
        out["libre"] = out["rythme"] == "absent"        # les clients plus anciens ne connaissent que « libre »
    elif "libre" in out:
        out["rythme"] = "absent" if out["libre"] else ""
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
        if self.config["eteint"] is None:       # avant la 0.56.0 : arrêté alors qu'il a des appareils, donc arrêté par la personne
            self.config["eteint"] = bool(self.config["devices"]) and not self.config["on"]
        self.gate, self.error, self.code, self.address = None, "", None, None
        self.asked = {}                        # v0.53.0 : téléphones à qui ce PC a demandé leur puissance
        self.live, self.tunnels, self.sharing, self.journal, self.seen_hosts, self.told = {}, {}, set(), [], (0, []), {}
        self.queue, self.fetching = Queue(), threading.Lock()
        self.meter, self.here, self.here_task, self.nodes = None, {}, None, []
        self.child = Child(self)
        self.strategy = Strategy(self)
        from .apprentissage import Learning
        self.learning = Learning(self)
        state.share.remote, state.share.hands, state.share.told = self.write, self.hands, self.say
        self.reading = {}                       # v0.82.0 : PC qui relit ou indexe en ce moment, à garder libre entre deux textes
        self.bell = sonnette.Bell(self)         # v0.63.0 : inviter un autre PC d'un clic
        self.exchange = echange.Exchange(self)  # v0.64.0 : ce qu'un PC apprend profite aux autres
        self.travaux = travaux.Travaux(self)    # v0.77.0 : confier un travail à un autre PC
        self.copies = copies.Copies(self)       # v0.70.0 : récupérer ses IA depuis un autre PC
        self.relay = releve.Relay(self)         # v0.71.0 : un PC relié continue quand celui qu'il aide s'éteint
        self.leaving, self.warned = False, set()    # le mini-datacenter s'arrête exprès, et les PC qui le savent
        if hasattr(state.cluster, "parc"):
            state.cluster.parc = self           # les PC reliés d'un clic donnent aussi leur avis dans « Réseau de calcul »
        for part, name, does in (("reviewer", "judges", self.judges), ("sense", "helpers", self.senses), ("pc_learner", "judges", self.judges)):
            if hasattr(state, part):
                setattr(getattr(state, part), name, does)
        if hasattr(state, "skill_select"):
            state.skill_select.index.helpers = self.senses
        self.last_chat, self.tested, self.last_speed = time.time(), set(), None     # last_speed : vitesse mesurée de la dernière réponse du chat
        self.thread = None

    # ------------------------------------------------------------------ vie
    def start(self):
        """Au démarrage d'Atlas : rouvre la porte si la personne l'avait laissée ouverte."""
        if self.config["on"] and not self.config["discret"]:
            self._open()
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()
        self.child.start()
        Join.resume(self, True)
        self.bell.start()
        self.exchange.start()
        self.copies.start()
        self.travaux.start()

    def close(self):
        self.closing.set()
        self.strategy.cancel.set()
        self.learning.cancel.set()
        self.queue.cancel()
        self.child.close()
        self.bell.close()
        self.copies.close()
        Join.quit(self)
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

    def switch(self, on, quiet=False):
        """Démarre ou arrête le mini-datacenter. Arrêté, plus rien n'écoute et les appareils se mettent en attente.

        ``quiet`` : démarré tout seul par un téléphone relié. Sa page passe par « Mon téléphone », donc aucune porte de plus ne s'ouvre sur le réseau."""
        if not on and self.config["on"]:
            self.farewell()
        with self.lock:
            if on and not quiet and not self.gate:
                self._open()
                if self.error:
                    raise ValueError(self.error)
            if on and not self.config["on"]:
                self.say("Mini-datacenter démarré" + (" par un téléphone relié." if quiet else "."))
            elif not on and self.config["on"]:
                active = self.strategy.active
                self.halt()
                self.config["active"] = active
                self._shut()
                self.live, self.code = {}, None
                self.say("Mini-datacenter arrêté.")
            self.config.update(on=bool(on), eteint=not on, discret=bool(on and not self.gate))
            self.save()
        return self.view()

    def mates(self):
        """Les PC reliés à celui-ci, éteints compris."""
        return [d["id"] for d in self.config["devices"] if d.get("pin") or d["id"] in self.exchange.links]

    def farewell(self, wait=3):
        """Arrêt voulu par la personne : les PC reliés l'apprennent avant la fermeture, pour ne pas prendre la relève."""
        linked = {i for i in self.mates() if self.seen(i)}
        if not linked or not self.gate:
            return
        self.warned, self.leaving = set(), True
        self.queue.cancel()                     # réveille aussi les appareils qui attendent du travail
        end = time.monotonic() + wait
        while linked - self.warned and time.monotonic() < end:
            time.sleep(0.1)
        time.sleep(0.2)                         # le temps que la dernière réponse parte
        self.leaving = False

    def resting(self, i):
        """Vrai si la personne a tout arrêté ici : ce PC n'est pas en panne, un autre ne doit pas continuer à sa place."""
        if self.leaving:
            self.warned.add(i)
        return self.leaving or self.held

    @property
    def running(self):
        """Un travail est en cours. Une IA répartie prête à répondre ne compte pas."""
        return bool(self.strategy.running or self.learning.running or self.queue.view()["rows"])

    @property
    def held(self):
        """« Tout arrêter » : rien ne part tout seul avant « Reprendre »."""
        power = getattr(self.state, "power", None)
        return power is not None and power.paused

    def joined(self):
        return Join.status(self)

    def lending_out(self):
        """Nom du PC à qui celui-ci prête sa puissance en ce moment, ou rien."""
        s = self.joined()
        return (s["to"] or s["host"]) if s and s["running"] else ""

    def stop_lending(self):
        """« Tout arrêter » coupe aussi le prêt, sans défaire la liaison."""
        was = bool(self.lending_out())
        Join.halt()
        return was

    def wake(self, active):
        """« Reprendre » : le prêt de ce PC et l'IA répartie que « Tout arrêter » avait coupés."""
        Join.resume(self)
        if active and self.gate and not self.strategy.active and all(i in self.tunnels for i in active["devices"]):
            self.strategy.active = active
            self.sharing |= set(active["devices"])
            self.remember_active(active)

    def halt(self):
        """Arrêt d'urgence : tout calcul s'arrête sur tous les appareils, et la mémoire prêtée est rendue."""
        self.strategy.halt()
        self.learning.cancel.set()
        self.learning.halted = time.time()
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
        if not self.config["on"] or d.get("actif") is False or not self.seen(i) or self.live[i].get("blocked") or not self.limits(i)[what]:
            return False
        if d.get("page"):                       # v0.56.0 : une page sait aussi faire tourner une petite IA, si le navigateur le permet
            return what == "taches" or what == "ia" and d["info"].get("ia") is True
        return what == "taches" or bool(d["info"].get("engine"))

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

    # ------------------------------------------------------------------ prêt d'un PC à l'autre
    @staticmethod
    def my_name():
        return tidy(socket.gethostname()) or "PC"

    def lender(self):
        """Certificat du PC que celui-ci aide, ou rien."""
        return (Join.config(self) or {}).get("fingerprint", "")

    def ring(self, name):
        """Une invitation attend une réponse : la fenêtre d'Atlas l'affiche, et Windows prévient si elle est cachée."""
        self.say(f"{name} demande la puissance de ce PC.")
        notify = getattr(getattr(self.state, "plus", None), "notices", None)
        if notify:
            notify.add("Invitation d'un autre PC", f"{name} demande la puissance de ce PC. Ouvre Atlas pour répondre.", kind="accord")

    def join(self, invitation, limits, end, name):
        Join.start(self, invitation, "", limits, end, name)
        self.say(f"Ce PC prête sa puissance à {name}.")

    # ------------------------------------------------------------------ v0.64.0 : apprentissage partagé, et PC mis en pause sans les retirer
    def lent(self):
        """Réglages de la liaison vers le PC que celui-ci aide, ou None."""
        return Join.config(self)

    def find_lender(self):
        return Join.find(self)

    def set_link(self, link, key, value):
        """Un choix de la personne, gardé avec la liaison."""
        if link == "chez":
            Join.adjust(self, **{key: value})
            return
        with self.lock:
            d = self.device(link)
            if "hash" not in d or d.get("page"):
                raise ValueError("PC introuvable.")
            d[key] = value
            self.save()

    def enable(self, i, on):
        """Éteint, un appareil garde sa liaison et sa place dans la liste, mais ne reçoit plus aucun travail."""
        if i == "chez":
            Join.adjust(self, actif=on)
            if on:
                Join.resume(self)
            else:
                Join.halt()
            return self.view()
        with self.lock:
            d = self.device(i)
            if "hash" not in d:
                raise ValueError("Appareil introuvable.")
            d["actif"] = on
            self.save()
        if not on:
            self.queue.lost(i, back=True)
            a = self.strategy.active
            if a and i in a["devices"]:
                self.strategy.stop()
            self.share(i, False)
        self.say(f"{d['name']} : {'activé' if on else 'désactivé, il reste relié'}.")
        return self.view()

    def advisers(self):
        """PC reliés dont la propre IA peut donner un avis maintenant."""
        return [d["id"] for d in self.config["devices"] if self.usable(d["id"], "ia") and (self.live[d["id"]].get("ia_pc") or {}).get("gb") and d["id"] not in self.sharing]

    def advise(self, i, system, question):
        tid = self.queue.add("texte", {"system": system, "user": question, "predict": 900, "ia_pc": True}, "Donner un avis", only=i, priority=1)
        t = self.queue.gather([tid], lambda: None, 600)[0]
        text = str((t.get("result") or {}).get("texte") or "")
        if t["state"] != "fait" or not text:
            raise ValueError(t.get("error") or "Pas de réponse.")
        return text

    def goodbye(self, i, data):
        """L'appareil a cessé de prêter sa puissance : il n'a plus à rester dans la liste."""
        self.remove(i)
        return {}

    # ------------------------------------------------------------------ appelé par la porte
    def invite(self, hosts=None, pin="", until=0.0, quiet=False):
        """Nouvelle invitation, valable 10 minutes et une seule fois. ``until`` : fin d'un prêt éphémère ; ``pin`` : le PC invité d'un clic."""
        if self.config["on"] and not self.gate:
            self.switch(True)                   # démarré par un téléphone : la porte s'ouvre au premier appareil qui en a besoin
        if not self.gate:
            raise ValueError("Démarre d'abord le mini-datacenter.")
        hosts = hosts or porte.addresses()
        if not hosts:
            raise ValueError("Ce PC n'est relié à aucun réseau.")
        code = "%08d" % secrets.randbelow(10 ** 8)
        with self.lock:
            self.code = {"text": code, "until": time.time() + CODE_LIFE, "tries": TRIES, "hosts": hosts, "id": "", "pin": pin, "end": until}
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
            d["savoir"] = echange.NOTHING              # v0.75.0 : rien ne se partage avant la réponse de la personne
            self.save()
            if self.code.get("pin"):
                d.update(pin=self.code["pin"], fin=self.code["end"])
                self.save()
        return {"id": d["id"], "token": token}

    def known(self, ident, token):
        d = next((d for d in self.config["devices"] if d["id"] == ident and not d.get("page")), None)
        return ident if d and hmac.compare_digest(d["hash"], hashlib.sha256(token.encode()).hexdigest()) else None

    def heard(self, i, data):
        """Garde les nouvelles de l'appareil. Les valeurs viennent du réseau : seuls les champs connus sont lus."""
        keep = {k: data.get(k) for k in ("cpu", "ram", "ram_free", "temp", "watts", "disk_free", "threads", "lend", "progress", "atlas", "allure") if isinstance(data.get(k), (int, float))}
        keep.update({k: str(data.get(k) or "")[:200] for k in ("blocked", "task", "brain", "error")}, share=bool(data.get("share")), engine_ready=bool(data.get("engine_ready")), carte=data.get("carte") is True, local=clean_safe(data.get("local")), ia_pc=clean_ia(data.get("ia_pc")),
                    battery={k: v for k, v in (data.get("battery") if isinstance(data.get("battery"), dict) else {}).items() if isinstance(v, (int, float, bool))},
                    gpus=[{k: g.get(k) for k in ("name", "vendor", "vram", "vram_free", "load", "temp", "watts") if isinstance(g.get(k), (str, int, float))} for g in (data.get("gpus") if isinstance(data.get("gpus"), list) else [])[:16] if isinstance(g, dict)])
        if "atlas" in keep:
            keep["atlas"] = max(0, min(100, round(keep["atlas"])))
        with self.lock:
            fresh = not self.seen(i)
            self.live[i] = {**keep, "seen": time.monotonic()}
        if fresh:
            self.say(f"{self.name(i)} est connecté.")

    def changed(self, i, info):
        """Le matériel d'un appareil a changé : Atlas le note, le mesure de nouveau et refera les essais quand le PC sera libre."""
        d = self.device(i)
        if not isinstance(info, dict) or "hash" not in d or len(json.dumps(info)) >= 20000:
            return False
        same = hardware(info) == hardware(d["info"])
        with self.lock:
            d["info"] = json.loads(json.dumps(info))
            if not same:
                d.update(bench={}, ia_vitesse=None, ia_lecture=None, ia_essai=0)
                self.tested.discard(i)
            self.save()
        if not same:
            self.say(f"Matériel changé sur {d['name']} : nouvelle mesure.")
            self.queue.add("mesure", {}, "Mesurer " + d["name"], only=i, priority=1)
        return not same

    def hosts(self):
        """Adresses de ce PC, relues au plus une fois par minute : certains systèmes mettent des secondes à répondre."""
        at, found = self.seen_hosts
        if not found or time.monotonic() - at > 60:
            self.seen_hosts = at, found = time.monotonic(), porte.addresses()
        return found

    def beat(self, i, data):
        self.heard(i, data)
        if data.get("info"):
            self.changed(i, data["info"])
        task = str(data.get("task") or "")
        ours = not task or self.queue.beat(i, task, float(data.get("progress") or 0))
        if ours and task:
            self.keep_point(i, task, data.get("reprise"))
        busy = i in self.sharing or task
        share = self.told[i] = i in self.sharing
        return {"limits": self.device(i)["limits"], "cancel": "" if ours else task, "share": share, "hosts": self.hosts(), "arret": self.resting(i), "wait": 2 if busy else 3 if self.strategy.running else 5}

    def keep_point(self, i, tid, point):
        """Point de reprise reçu d'un appareil. Des poids absurdes sont ignorés : la tâche repartirait alors du point d'avant."""
        from .apprentissage import valid_weights
        t = self.queue.rows.get(tid)
        if t and t["kind"] == "reseau" and isinstance(point, dict) and point.get("id", tid) == tid and type(point.get("pas")) is int and valid_weights(point.get("poids"), appareil.count(t["data"]["plan"])):
            self.queue.save(i, tid, {"pas": point["pas"], "poids": point["poids"]})

    def fits(self, i):
        """Un appareil qui prête sa mémoire au chat ne reçoit rien d'autre : la réponse en cours passe avant tout."""
        def ok(t):
            if t["kind"] in ("moteur", "mesure") and t["only"]:
                return True
            if i in self.sharing or self.live.get(i, {}).get("blocked"):
                return False
            if t["kind"] == "reseau" and time.monotonic() < self.reading.get(i, 0):
                return False
            if t["kind"] == "texte" and self.live.get(i, {}).get("share"):
                return False                                # le partage vient de finir ici, mais l'appareil ne l'a pas encore arrêté
            return self.device(i).get("actif") is not False and self.limits(i)["ia" if t["kind"] in ("ia", "texte", "vecteurs") else "taches"]
        return ok

    def next_task(self, i, data):
        self.heard(i, data)
        self.queue.lost(i, back=True)                       # il demande du travail : il n'a donc plus la tâche d'avant (programme relancé)
        gate = self.gate
        task = self.queue.wait_task(i, 25, self.fits(i), lambda: self.gate is gate and i in self.tunnels and not self.leaving) if not data.get("blocked") else None
        eco = self.config["mode"] == "eco" and not task and i not in self.sharing
        return {"task": task, "arret": self.resting(i), "client": porte.client_digest(), "rest": 20 if eco else 5 if data.get("blocked") else 0}

    def learn(self, i, data):
        """L'Atlas d'un PC relié compare ce qu'il sait avec celui-ci."""
        return self.exchange.answer(i, data)

    def share_models(self, i, data):
        """Un PC relié propose ses IA, ou prend un morceau d'une IA de ce PC."""
        return self.copies.answer(i, data)

    def jobs(self, i, data):
        """Un PC relié confie un travail, ou donne des nouvelles des siens."""
        return self.travaux.answer(i, data)

    def result(self, i, data):
        tid, value = str(data.get("id", "")), data.get("result")
        error, stopped = str(data.get("error") or "")[:300], str(data.get("stopped") or "")[:200]
        if stopped and data.get("reprise"):
            self.keep_point(i, tid, data.get("reprise"))
        with self.queue.changed:
            t = self.queue.rows.get(tid)
            ok = self.queue.finish(i, tid, value if isinstance(value, dict) else None, error, stopped)
            measured = ok and t["kind"] == "mesure" and t["state"] == "fait" and isinstance(value, dict)
        if measured:
            # Aucun résultat expiré, annulé, en erreur ou étranger ne modifie les performances de l'appareil.
            finite = lambda v: isinstance(v, (int, float)) and 0 <= v < float("inf")
            links = value.get("reseau_pc")
            with self.lock:
                self.device(i)["bench"] = {**{k: v for k, v in value.items() if k in ("sha", "memoire", "reseau", "threads", "numpy") and finite(v)}, "at": time.time(),
                                           "reseau_pc": {k: v for k, v in links.items() if finite(v)} if isinstance(links, dict) else {}}
                self.save()
                if not self.config["bench"]:
                    self.child.bench()              # sans mesure de ce PC, la puissance de l'appareil ne se compare à rien
        return {"ok": ok}

    # ------------------------------------------------------------------ téléphone sans installation (page web)
    def page(self, phone, data):
        """Appels de la page du téléphone. ``phone`` a déjà été reconnu par ``telephone.py``."""
        i = "tel-" + phone["id"]
        with self.lock:
            d = next((d for d in self.config["devices"] if d["id"] == i), None)
            if data.get("action") == "etat":
                if self.config["auto"] and not self.config["on"] and not self.config["eteint"]:
                    self.switch(True, quiet=True)
                return {"on": self.config["on"], "auto": self.config["auto"], "joined": bool(d), "ask": self.waiting(phone["id"])}
            if data.get("action") == "non":                    # refusé sur le téléphone : le PC n'insiste pas
                self.asked.pop(phone["id"], None)
                return {"ok": True}
            if not self.config["on"]:
                raise ValueError("Le mini-datacenter est arrêté sur le PC.")
            if data.get("action") == "stop":
                self.live.pop(i, None)
                self.queue.lost(i)
                return {"ok": True}
            if isinstance(data.get("info"), dict) or not d:
                info = data.get("info") if isinstance(data.get("info"), dict) else {}
                info = {"system": "page web", "kind": "tablette" if info.get("tablet") else "telephone", "cpu": tidy(info.get("cpu", ""), 80), "cores": int(info.get("cores") or 1) if isinstance(info.get("cores"), (int, float)) else 1, "ram": info.get("ram") if isinstance(info.get("ram"), (int, float)) else 0,
                        "gpus": [{"name": tidy(info["gpu"], 80), "vendor": "autre", "vram": 0, "unified": True}] if info.get("gpu") else [], "npus": [], "features": [], "engine": False,
                        "ia": info.get("ia") is True, "mobile": info.get("mobile") is True}
            if d and isinstance(data.get("info"), dict) and d["info"] != info:      # navigateur mis à jour, wifi ou réseau mobile
                d["info"] = info
                self.save()
            if not d:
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
        return {"task": self.queue.wait_task(i, PAGE_WAIT, self.fits(i)), "rest": 1, "part": L["puissance"], "intensif": self.config["mode"] == "intensif"}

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
    def write(self, job, system, user, predict, light=False):
        """Texte écrit par la petite IA d'un appareil quand le PC est pris par le chat. None : Atlas attend son tour comme avant.

        ``light`` (v0.56.0) : prendre des notes ou trouver un titre. Une petite IA y suffit, donc un appareil libre le fait même si le PC est disponible."""
        if not self.config["on"] or self.config["mode"] == "eco":
            return None
        if light and self.config["mode"] == "performance" and not self.state.chat_lock.locked():
            return None                             # le PC va plus vite : dans ce mode, les appareils ne servent que s'il est pris
        ready, big, waiting = self.writers(light, len(system) + len(user), predict)
        if not ready or waiting >= len(ready):
            return None
        tid = self.queue.add("texte", {"system": system[:30000], "user": user[:24000], "predict": predict, "json": True, **({"ia_pc": True} if big else {})}, "Écrire pour " + tidy(getattr(job, "message", "") or type(job).__name__, 60), fits=lambda i: i in ready, tries=1, priority=2)
        t = self.queue.gather([tid], job.check, 2 * LIGHT_MAX)[0]
        return str((t.get("result") or {}).get("texte") or "") or None

    # ------------------------------------------------------------------ mode « Intensif » (v0.82.0) : la relecture et l'index avancent aussi sur les autres PC
    def readers(self, kind, need):
        """PC reliés à qui la personne donne déjà ce type de contenu (« Mes autres PC », « Ce que ce PC partage »), et qui ont de quoi le lire maintenant.
        ``kind`` None : la personne a donné son accord ailleurs (« Mes PC reliés aident », pour les fiches de ses documents)."""
        if self.config["mode"] != "intensif" or not self.config["on"] or self.held:
            return []
        return [d["id"] for d in self.config["devices"] if self.usable(d["id"], "ia") and d["id"] not in self.sharing and not d.get("page") and (kind is None or kind in self.exchange.choice(d["id"])["donne"]) and need(self.live[d["id"]].get("ia_pc") or {})]

    def _lent(self, i, kind, data, label, check, timeout):
        self.reading[i] = time.monotonic() + timeout
        try:
            t = self.queue.gather([self.queue.add(kind, data, label, only=i, priority=2, tries=1)], check, timeout)[0]
        finally:
            self.reading[i] = time.monotonic() + 5
        return t["result"] if t["state"] == "fait" and isinstance(t.get("result"), dict) else {}

    def judges(self, kind):
        """[demander(consignes, texte, longueur, arrêt)] : une fonction par PC capable de relire une fiche. Elle rend (réponse, IA), ou None."""
        def ask(i):
            def go(system, user, predict, check):
                out = self._lent(i, "texte", {"system": system[:30000], "user": user[:24000], "predict": predict, "json": True, "ia_pc": True}, "Relire une fiche", check, 600)
                return (parse_object(str(out.get("texte") or "")), f"{tidy(out.get('ia', ''), 80)}, sur {self.name(i)}")
            return go
        floor = max(1, self.engine_size() / 2)
        return {i: ask(i) for i in self.readers(kind, lambda ia: ia.get("gb", 0) * 1e9 >= floor)}

    def senses(self, kind, model):
        """La même chose pour l'index : [vecteurs(textes, arrêt)], seulement sur un PC qui a exactement le même modèle de sens."""
        mark = sense_mark(self.state, model)

        def ask(i):
            def go(texts, check):
                rows = self._lent(i, "vecteurs", {"modele": model, "empreinte": mark, "textes": list(texts)}, "Préparer l'index", check, 300).get("vecteurs")
                number = lambda v: type(v) in (int, float) and -1e6 < v < 1e6
                if not isinstance(rows, list) or len(rows) != len(texts) or not all(isinstance(v, list) and len(v) == len(rows[0]) > 0 and all(map(number, v)) for v in rows):
                    raise ValueError("Réponse d'un autre PC refusée.")
                return rows
            return go
        return {i: ask(i) for i in self.readers(kind, lambda ia: bool(mark) and mark in ia.get("sens", ()))}

    def writers(self, light, size, predict):
        """(appareils libres capables d'écrire ce texte, avec l'IA de leur propre Atlas ?, textes déjà en attente).

        Un travail léger va aux petites IA. Une fiche ou une synthèse demande une IA au moins à moitié aussi grosse que celle de ce PC, sauf si la personne accepte les petites."""
        small = lambda d: next((m[3] for m in appareil.MODELS if m[0] == d.get("ia")), 0)
        large = lambda d: (self.live.get(d["id"], {}).get("ia_pc") or {}).get("gb", 0) * 1e9
        floor = 1e9 if light is True else 1 if self.config["petites"] else max(1, self.engine_size() / 2)
        rows = [t for t in self.queue.view()["rows"] if t["kind"] != "reseau"] if light else []         # un petit réseau dure quelques secondes : le texte passe juste après
        taken = {t["device"] for t in rows}
        free = [d for d in self.config["devices"] if (d.get("ia") or large(d)) and self.usable(d["id"], "ia") and d["id"] not in self.sharing and d["id"] not in taken]
        little = [d["id"] for d in free if small(d) >= floor and self.manages(d, size, predict)]
        strong = [d["id"] for d in free if large(d) >= floor]
        first, big = (little or strong, not little) if light is True else (strong or little, bool(strong))
        return first, big, sum(t["kind"] == "texte" and t["state"] == "attente" for t in rows)

    def hands(self, light):
        """Combien d'appareils peuvent écrire en ce moment, en plus de ce PC."""
        if not self.config["on"] or self.config["mode"] == "eco" or light is True and self.config["mode"] == "performance" and not self.state.chat_lock.locked():
            return 0
        ready, _, waiting = self.writers(light, 6000, 1100)
        return max(0, len(ready) - waiting)

    @staticmethod
    def manages(d, size, predict):
        """Ce texte tient dans la petite IA de l'appareil, et il en viendrait à bout en un temps raisonnable, d'après sa vitesse mesurée."""
        tokens, speed = size / 3, d.get("ia_vitesse")
        if d.get("page") and (tokens + predict > PAGE_CTX or not speed):
            return False
        return not speed or tokens / (d.get("ia_lecture") or speed * 3) + predict / 2 / speed <= LIGHT_MAX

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
        if not d.get("page") and model[5] > (self.live[i].get("ram_free") or 0):
            raise ValueError(f"Cette IA demande {model[5]:g} Gio de mémoire libre.")
        page = d.get("page")

        def follow():
            if page:                                    # le téléphone la reçoit de ce PC, qui la garde pour les suivants
                try:
                    self.say(f"{name} : préparée sur ce PC pour {d['name']}.")
                    self.fetch(model)
                except (OSError, ValueError) as exc:
                    self.say(f"{d['name']} : {str(exc)[:200]}")
                    return
            tid = self.queue.add("ia", {"nom": name, **({"taille": model[3]} if page else {})}, f"Installer {name} sur {d['name']}", only=i, priority=0)
            t = self.queue.gather([tid], lambda: None, 4 * 3600)[0]
            if t["state"] == "fait":
                with self.lock:
                    d["ia"] = name
                    self.save()
                t = self.queue.gather([self.queue.add("texte", {"system": "Réponds en français.", "user": "Explique en trois phrases ce qu'est une marée.", "predict": 80}, "Essayer " + name, only=i, priority=0)], lambda: None, 600)[0]
                if t["state"] == "fait":
                    with self.lock:
                        d["ia_vitesse"], d["ia_lecture"] = t["result"].get("vitesse"), t["result"].get("lecture")
                        self.save()
            self.say(f"{d['name']} : " + (f"{name} est prête." if t["state"] == "fait" else t["error"]))
        threading.Thread(target=follow, daemon=True).start()
        return self.view()

    def model_file(self, model):
        return self.file.parent / "parc-ia" / model[2]

    def fetch(self, model):
        """Télécharge une fois sur ce PC l'IA que les pages des téléphones viendront y chercher."""
        def check(part):
            if self.closing.is_set():
                raise ValueError("Atlas se ferme.")
        with self.fetching:
            target = self.model_file(model)
            if not target.is_file() or target.stat().st_size != model[3]:
                appareil.download(f"https://huggingface.co/{model[1]}/resolve/{model[6]}/{model[2]}", target, model[3], model[4], check, model[0])

    def page_model(self, name):
        """Fichier demandé par la page d'un téléphone déjà reconnu, ou None."""
        model = next((m for m in appareil.MODELS if m[0] == name), None)
        path = self.model_file(model) if model and self.config["on"] else None
        return path if path and path.is_file() else None

    def suits(self, d):
        """La petite IA à installer d'office sur cet appareil, ou rien s'il vaut mieux ne pas la lui imposer."""
        if d.get("page"):
            return PAGE_IA if (d["info"].get("ram") or 0) >= PAGE_RAM and not d["info"].get("mobile") else ""
        if d["info"].get("kind") in ("telephone", "tablette", "nas"):       # Termux et NAS : au choix de la personne
            return ""
        free = self.live[d["id"]].get("ram_free") or 0
        return next((m[0] for m in reversed(appareil.MODELS[1:3]) if m[5] * 1.5 <= free), "")

    def equip(self):
        """v0.56.0 : chaque appareil relié reçoit une petite IA tout seul, une fois mesuré, pour prendre des tâches de fond."""
        if not self.config["auto"] or self.config["mode"] == "eco":
            return
        for d in list(self.config["devices"]):
            i = d["id"]
            if not self.usable(i, "ia") or i in self.sharing or not d["bench"]:
                continue
            if d.get("ia"):
                if d.get("page") and not self.live[i].get("brain"):         # le navigateur a effacé ses données
                    d["ia"], d["ia_essai"] = "", 0
                continue
            name = self.suits(d) if time.time() - d.get("ia_essai", 0) > IA_RETRY else ""
            if name:
                d["ia_essai"] = time.time()
                self.save()
                self.install_ai(i, name)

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
                kept = self.queue.lost(i, back=True)
                self.say(f"{self.name(i)} ne répond plus. " + (f"Son travail continue ailleurs, à partir de {kept:.0%}." if kept else "Ses tâches repartent ailleurs."))
        for d in [d for d in self.config["devices"] if d.get("fin") and d["fin"] < time.time()]:
            self.say(f"Le prêt de {d['name']} est terminé.")
            self.remove(d["id"])
        Join.tick(self)
        self.relay.tick()
        if self.state.chat_lock.locked():
            self.last_chat = time.time()
        if not self.config["on"] or self.held:
            self.learning.connected([], False, True)
            return
        old = self.config["bench"].get("materiel")
        if old and old != json.loads(json.dumps(hardware(self.child.info()))) and not self.child.wanted.is_set() and not self.child.busy:       # ce PC aussi a changé
            self.config["bench"] = {}
            self.child.bench()
        self.strategy.tick()
        self.equip()
        helpers = self.helpers()
        auto_learning = self.config["mode"] != "eco" and (self.config["auto"] or self.config["mode"] in ("apprentissage", "intensif"))
        self.learning.connected(helpers, auto_learning and self.learning.settings()["on_connect"], self.running)
        if not self.running:
            self.learning.recover()             # une expérience coupée par un arrêt d'Atlas ou du PC
        idle = time.time() - self.last_chat > 600 and not self.running
        a = self.strategy.active
        if idle and a and self.config["mode"] in ("auto", "performance", "apprentissage"):
            ready = {d["id"] for d in self.config["devices"] if self.usable(d["id"], "partage")}
            if ready - set(self.tested) and time.time() - self.strategy.last_run > 6 * 3600:        # nouvel appareil : la répartition est refaite quand le PC est libre
                self.tested |= ready
                self.say("Nouvel appareil : Atlas refait les essais pendant que le PC est libre.")
                self.strategy.launch(a["source"])
        elif not self.running and (helpers and auto_learning or idle and self.config["mode"] == "apprentissage"):
            self.learning.due()                 # v0.56.0 : le laboratoire tourne sur les appareils libres, même pendant une discussion

    def force(self, i):
        """Taille des réseaux que cet appareil entraîne sans traîner : « grand » avec une carte graphique, « moyen » sur un PC, « petit » ailleurs."""
        return "grand" if self.live.get(i, {}).get("carte") else "moyen" if self.device(i)["bench"].get("numpy") and self.device(i)["info"].get("kind") not in ("telephone", "tablette", "mini") else "petit"

    def helpers(self):
        """Appareils présents qui acceptent les petits calculs."""
        return [d["id"] for d in self.config["devices"] if d["bench"] and self.usable(d["id"], "taches") and d["id"] not in self.sharing]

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
            state = "absent" if not online else "désactivé" if d.get("actif") is False else live.get("blocked") or ("prête sa mémoire" if live.get("share") else "calcule" if live.get("task") else "en veille")
            rows.append({"id": i, "name": d["name"], "online": online, "state": state, "blocked": live.get("blocked", ""), "info": d["info"], "bench": d["bench"], "live": {k: v for k, v in live.items() if k != "seen"}, "limits": d["limits"], "effective": self.limits(i),
                         "page": bool(d.get("page")), "ia": d.get("ia", ""), "ia_speed": d.get("ia_vitesse"), "created": d["created"], "end": d.get("fin") or 0, "enabled": d.get("actif") is not False, "pc": bool(d.get("pin") or live.get("ia_pc") or d["id"] in self.exchange.links)})
        for r in rows:
            w = r["live"].get("watts")
            r["watts"], r["watts_measured"] = (w, True) if w else (WATTS.get(r["info"].get("kind", "pc"), 100), False)
            mine, ref = r["bench"].get("sha"), self.config["bench"].get("sha")
            r["power"] = round(mine * 100 / ref) if mine and ref else None
            r["nn_power"] = r["bench"].get("reseau")
        on = [r for r in rows if r["online"]]
        total = lambda f: round(sum(f(r) or 0 for r in on), 1)
        code = self.code if self.code and (self.code["until"] > time.time() or self.code["id"]) else None
        return {"on": self.config["on"], "running": bool(self.gate), "error": self.error, "mode": self.config["mode"], "modes": MODES, "petites": self.config["petites"], "auto": self.config["auto"], "devices": rows, "phones": self.phones(), "tasks": tasks, "journal": self.journal[::-1][:15], "invited": self.code["id"] if code else "",
                "sum": {"count": len(on), "power": sum(r["power"] or 0 for r in on) or None, "unmeasured": sum(r["power"] is None for r in on), "ram": total(lambda r: r["live"].get("ram") or r["info"].get("ram")), "ram_free": total(lambda r: r["live"].get("ram_free")),
                        "vram": total(lambda r: sum(g.get("vram") or 0 for g in r["live"].get("gpus") or [])), "vram_free": total(lambda r: sum(g.get("vram_free") or 0 for g in r["live"].get("gpus") or [])),
                        "watts": total(lambda r: r["watts"]), "watts_measured": all(r["watts_measured"] for r in on)},
                "strategy": self.strategy.view(), "learning": self.learning.view(), "results": self.config["results"], "models": self.models(), "ai": [{"name": m[0], "gb": round(m[3] / 1e9, 1), "ram": m[5]} for m in appareil.MODELS],
                "nodes": [{"name": n["name"]} for n in self.state.cluster.list()], "joined": Join.status(self), "speed": self.last_speed, "bell": self.bell.view(), "savoir": self.exchange.view()}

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
        if name == "sonnette":                  # lu toutes les 3 secondes par l'interface : une invitation peut arriver à tout moment
            more = {"machines": self.bell.machines(), "joined": Join.status(self), "hours": sonnette.HOURS, "savoir": self.exchange.view()} if query.get("pc") else {}
            return {**self.bell.view(), "partages": self.exchange.pending(), "types": self.exchange.types(), **more}
        if name == "mesures":
            return {"rows": self.strategy.history()[::-1][:100]}
        if name == "copies":
            return self.copies.view()
        if name == "travaux":
            return self.travaux.view()
        if name == "versions":
            return self.exchange.versions()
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
        if name == "inviter-pc":
            self.bell.invite(str(data.get("ip", "")))
            return self.view()
        if name == "annuler-invitation":
            self.bell.cancel()
            return self.view()
        if name == "repondre":
            hours = data.get("hours", 0)
            self.bell.reply(bool(data.get("ok")), hours if isinstance(hours, int) else -1, clean_limits(data.get("limits")))
            return self.bell.view()
        if name == "sonnette":
            self.bell.configure(data)
            return self.view()
        if name == "savoir":
            self.exchange.configure(i, data["choix"] if isinstance(data.get("choix"), dict) else data.get("niveau"))
            return self.view()
        if name == "savoir-retirer":
            return {"retires": self.exchange.forget(i), **self.view()}
        if name == "version-reprendre":
            return self.exchange.restore(data.get("version"))
        if name == "ia-partage":
            self.copies.allow(i, data.get("on") is True)
            return self.copies.view()
        if name.startswith("travail"):
            t = self.travaux
            does = {"travail-permis": lambda: t.allow(i, data.get("on") is True), "travail": lambda: t.send(i, data.get("goal"), data.get("folder"), data.get("rights")), "travail-arreter": lambda: t.stop(i), "travail-effacer": lambda: t.forget(i),
                    "travail-repondre": lambda: t.reply(i, data.get("pending"), data.get("ok") is True, data.get("text", ""))}.get(name)
            if does:
                does()
                return t.view()
        if name == "ia-prendre":
            left = self.copies.take_all(i) if data.get("tout") is True else self.copies.take(i, str(data.get("nom", "")))
            return {**self.copies.view(), "refus": left or []}
        if name == "ia-annuler":
            self.copies.cancel(str(data.get("nom", "")))
            return self.copies.view()
        if name == "activer":
            return self.enable(i, data.get("on") is True)
        if name == "preter":
            Join.adjust(self, clean_limits(data.get("limits")), **({"releve": data["releve"]} if type(data.get("releve")) is bool else {}))
            return self.view()
        if name == "mode":
            if data.get("mode") not in MODES:
                raise ValueError("Mode inconnu.")
            with self.lock:
                self.config["mode"] = data["mode"]
                self.save()
            return self.view()
        if name in ("petites", "auto"):
            self.config[name] = bool(data.get("on"))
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
        if name == "apprendre-reglages":
            from .apprentissage import budget
            cycles, multiplier = budget(data.get("cycles", 1), data.get("multiplier", 1))
            on_connect = data.get("on_connect", self.config["learn_on_connect"])
            if type(on_connect) is not bool:
                raise ValueError("Réglage automatique invalide.")
            with self.lock:
                self.config.update(learn_cycles=cycles, learn_multiplier=multiplier, learn_on_connect=on_connect)
                self.save()
            return self.view()
        if name == "apprendre":
            self.learning.launch(str(data.get("task", "addition")), str(data.get("how", "concours")),
                                 cycles=data.get("cycles", 1), multiplier=data.get("multiplier", 1))
            return self.view()
        if name == "apprendre-arreter":
            self.learning.stop()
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


def hardware(info):
    """Ce qui compte pour la vitesse, sans supposer aucune marque ni aucun nombre de cartes."""
    cards = [(str(g.get("name")), round(g.get("vram") or 0)) for g in info.get("gpus") or [] if isinstance(g, dict)]
    return [info.get("machine"), info.get("cpu"), info.get("cores"), round(info.get("ram") or 0), sorted(cards)]


def clean_ia(data):
    """L'IA que l'Atlas d'un autre PC met à disposition : un nom et une taille, rien d'autre."""
    data = data if isinstance(data, dict) else {}
    gb = data.get("gb")
    return {"nom": tidy(data.get("nom", ""), 80), "gb": float(gb), **({"sens": [tidy(m, 80) for m in data["sens"][:4]]} if data.get("sens") and isinstance(data["sens"], list) else {})} if data.get("nom") and isinstance(gb, (int, float)) and 0 < gb < 2000 else {}


def sense_mark(state, model):
    """Empreinte du petit modèle de sens installé ici. Deux PC qui ont la même calculent les mêmes vecteurs."""
    try:
        return next((str(m.get("digest") or "")[:80] for m in state.engine.model_items() if m.get("name") in (model, model + ":latest")), "")
    except Exception:
        return ""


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

    def run(self, task, timeout=3600, point=None):
        """Exécute une tâche connue dans un processus séparé et rend son résultat."""
        limits = self.parc.relay.limits() or appareil.merge({}, self.parc.config["limits"])
        if task["kind"] == "mesure":
            task = {**task, "data": {"puissance": limits["puissance"]}}
        env = {**appareil.os.environ, **{k: str(appareil.cores_for(limits)) for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}}
        flags = appareil.NO_WINDOW | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
        p = self.proc = subprocess.Popen([sys.executable, str(porte.CLIENT), "calcul", *(["--reprise", str(point)] if point else [])], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, creationflags=flags)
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
                Join.busy(self.parc)
                if self.wanted.is_set():
                    self.wanted.clear()
                    self.busy = "mesure"
                    out = self.run({"kind": "mesure"}, 300)
                    self.parc.config["bench"] = {**out, "at": time.time(), "materiel": hardware(self.info())}
                    self.parc.save()
                elif not self.parc.state.chat_lock.locked() and self.parc.learning.running and not self.parc.relay.pause():
                    # Les appareils d'abord. Ce PC s'y met s'il n'en reste aucun, ou s'ils ont tous déjà perdu cette tâche.
                    ready = set(self.parc.helpers()) if self.parc.learning.alone else set()
                    task = self.parc.queue.take("pc", lambda t: t["kind"] == "reseau" and not ready - set(t["failed"]))
                    if task:
                        self._work(task)
            except Exception as exc:
                if not self.parc.closing.is_set():
                    self.parc.say(f"Ce PC : {str(exc)[:200]}")
            finally:
                self.busy = ""

    def _work(self, task):
        self.busy, done, stop = task["kind"], {}, ""
        point = self.parc.file.parent / "parc-reprise.json"
        point.unlink(missing_ok=True)

        def go():
            try:
                done["result"] = self.run(task, point=point)
            except Exception as exc:
                done["error"] = str(exc)[:300]
        t = threading.Thread(target=go, daemon=True)
        t.start()
        while t.is_alive():
            t.join(0.5)
            stop = "le PC répond au chat" if self.parc.state.chat_lock.locked() else self.parc.relay.pause()
            if stop or not self.parc.queue.beat("pc", task["id"]):      # le chat reprend la main tout de suite ; un autre appareil refera ce travail
                self.kill()
                t.join(10)
                break
        if stop:
            try:
                self.parc.keep_point("pc", task["id"], json.loads(point.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                pass
        point.unlink(missing_ok=True)
        self.parc.queue.finish("pc", task["id"], done.get("result"), done.get("error", ""), stop)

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
    def config(cls, parc):
        try:
            return json.loads((cls.home(parc) / "appareil.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    @classmethod
    def status(cls, parc):
        c = cls.config(parc)
        return c and {"host": c["hosts"][0], "to": c.get("chez") or "", "name": c["name"], "running": bool(cls.proc and cls.proc.poll() is None), "limits": appareil.merge({}, c.get("limits")), "end": c.get("fin") or 0, "enabled": c.get("actif") is not False, "relay": parc.relay.view(c)}

    @classmethod
    def adjust(cls, parc, limits=None, **more):
        """Change les limites sans couper le prêt : le client les relit à chaque battement."""
        with parc.lock:
            c = cls.config(parc)
            if not c:
                raise ValueError("Ce PC ne prête rien en ce moment.")
            c["limits"] = {**(c.get("limits") or {}), **(limits or {})}
            c.update(more)
            secure_write(cls.home(parc) / "appareil.json", json.dumps(c, ensure_ascii=False, indent=2).encode())

    @classmethod
    def own_ai(cls, parc):
        """L'IA principale de cet Atlas, si Ollama la fait tourner : elle peut écrire des fiches pour l'autre PC. Elle est lue, jamais modifiée."""
        from ..ollama import PORT
        try:
            name = parc.state.engine.resolve("auto")[0]
            gb = next((m["gb"] for m in parc.state.neurolab.models() if m["name"] == name and m["ok"]), 0)
        except Exception:
            return {}
        return {"nom": name, "gb": gb, "url": f"http://127.0.0.1:{PORT}", "sens": [m for m in map(partial(sense_mark, parc.state), ("embeddinggemma", "paraphrase-multilingual")) if m]} if gb and not name.startswith("llama.cpp/") else {}

    @classmethod
    def busy(cls, parc):
        """Cet Atlas répond à la personne : son prêt s'efface aussitôt."""
        if cls.proc and parc.state.chat_lock.locked() and parc.state.share.holder is None and cls.home(parc).is_dir():
            (cls.home(parc) / "occupe").touch()

    @classmethod
    def tick(cls, parc):
        c = cls.config(parc) if cls.proc or cls.home(parc).is_dir() else None
        if not c:
            return
        if c.get("fin") and time.time() > c["fin"]:
            parc.say("Le prêt de ce PC est terminé.")
            cls.leave(parc)
        elif cls.proc and cls.proc.poll() == 2:                 # retiré par l'autre PC
            parc.say("L'autre PC a retiré celui-ci : le prêt est terminé.")
            cls.leave(parc, False)
        elif cls.proc and time.monotonic() - cls.looked > 60:
            cls.looked = time.monotonic()
            mine = cls.own_ai(parc)
            if mine != (c.get("ia_pc") or {}):
                cls.adjust(parc, ia_pc=mine)
            cls.resume(parc)                                    # le programme du prêt s'est arrêté tout seul : il repart

    looked = 0.0

    @classmethod
    def quit(cls, parc):
        """Atlas se ferme : un prêt éphémère se termine, un prêt permanent reprendra à la prochaine ouverture."""
        if (cls.config(parc) or {}).get("fin"):
            cls.leave(parc)
        cls.halt()

    @classmethod
    def start(cls, parc, invitation, name, limits=None, end=0, to=""):
        appareil.parse_invite(invitation)
        if cls.config(parc):                                    # un seul prêt à la fois : le nouveau remplace l'ancien
            cls.leave(parc)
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
        cls.adjust(parc, limits, fin=end, chez=to, ia_pc=cls.own_ai(parc), savoir=echange.NOTHING)
        cls.resume(parc)
        return parc.view()

    @staticmethod
    def blocked(invitation):
        """Aucune adresse de l'autre PC n'a répondu : ce qu'il faut vérifier, du plus simple au plus rare."""
        away = any(h.startswith("100.") for h in appareil.parse_invite(invitation)[0])
        return ("L'autre PC ne répond pas. Vérifie qu'Atlas y est ouvert et que son mini-datacenter est démarré. " +
                ("Allume Tailscale sur les deux PC, puis recommence : Windows bloque souvent la liaison directe." if away else "Allume Tailscale sur les deux PC, puis crée une nouvelle invitation : le pare-feu de Windows bloque souvent la liaison directe."))

    @classmethod
    def resume(cls, parc, opening=False):
        if opening and (cls.config(parc) or {}).get("fin"):     # Atlas avait été coupé sans se fermer proprement
            cls.leave(parc)
        if opening and parc.held:                               # « Tout arrêter » vaut aussi après une fermeture
            return
        if (cls.status(parc) or {}).get("enabled") and not (cls.proc and cls.proc.poll() is None):
            cls.proc = cls.command(parc, "travailler")
            from ..ollama import bind_to_parent
            bind_to_parent(cls.proc)

    @classmethod
    def find(cls, parc):
        """L'autre PC a changé d'adresse : le reconnaître à son certificat, sans nouvelle invitation. Vrai s'il est retrouvé."""
        c = cls.config(parc)
        parc.bell._scan()
        ip = next((m["ip"] for m in parc.bell.found if c and m.get("fingerprint") == c["fingerprint"]), "")
        if not ip or ip == c["hosts"][0]:
            return False
        cls.adjust(parc, hosts=[ip, *(h for h in c["hosts"] if h != ip)][:4])
        cls.halt()
        cls.resume(parc)
        parc.say("L'autre PC a changé d'adresse : liaison retrouvée.")
        return True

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
    def leave(cls, parc, tell=True):
        import shutil
        cls.halt()
        c = cls.config(parc)
        if c and tell:
            try:                                                # l'autre PC l'apprend tout de suite ; s'il est éteint, tant pis
                appareil.Link(c["hosts"][:2], c["port"], c["fingerprint"], c["id"], c["token"]).call("/adieu", {}, 3)
            except (OSError, ValueError, http.client.HTTPException):
                pass
        shutil.rmtree(cls.home(parc), ignore_errors=True)
        return parc.view()
