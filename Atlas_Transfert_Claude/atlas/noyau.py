"""Le noyau (v0.49.0) : une seule vue de ce PC et de ses appareils.

Pour chacun : connecté ou non, simple télécommande ou vrai calcul, charge mesurée, et l'agent ou le skill qui travaille.
Rien n'est deviné : une charge inconnue vaut None. Un téléphone qui ouvre seulement la page ne sait pas donner sa charge.
"""
import json
import re
import threading
import time
import unicodedata

FRESH = 15                       # la page ouverte d'un téléphone appelle toutes les 4 secondes
SLOW = 30                        # Tailscale et les PC experts ne sont interrogés qu'au plus toutes les 30 secondes
MOBILE = {"android": "Android", "ios": "iPhone ou iPad"}
LABELS = {"calcule": "Calcule", "pret": "Prêt à calculer", "telecommande": "Connecté, télécommande seulement", "pause": "Connecté, calcul en pause", "expert": "Connecté, répond comme expert",
          "absent": "Pas connecté", "a_relier": "Dans Tailscale, pas relié à Atlas"}
ABOUT = re.compile(r"t[ée]l[ée]phone|smartphone|tablette|appareil|mini-?\s?data|datacenter|noyau|batterie|puissance|t[âa]ches? de fond|\b(pixel|iphone|android|samsung)\b|autres? pc|qui (calcule|travaille)|connect[ée]s?\b|reli[ée]s?\b", re.I)
# Question dont la réponse est la liste des appareils : Atlas la donne lui-même, car une petite IA prétend ne rien voir.
NOUN = r"(?:telephones?|smartphones?|portables?|tablettes?|appareils?|pixel|iphones?|ipads?|android)"
SEE = re.compile(r"\b(?:voi[srt]?|voyez|detectes?|reconnais|connait|connais|connectee?s?|reliee?s?|en ligne|disponibles?|calculent?|travaillent?|branchee?s?|en charge|statut|status|etat|que fai(?:t|s)|que font|fait quoi|font quoi|(?:combien|niveau|quelle)\b.*\bbatterie)\b")
OTHER = re.compile(r"\b(?:comment|pourquoi|pas|aide|aider|panne|repar\w*|esp32|esp8266|arduino|raspberry|bluetooth|usb|wifi|wi-fi|ecran|gonfl\w*|chauff\w*|achet\w*|choisir|meilleure?s?|conseil\w*|code|script|programme|application|site|page|circuit|schema|chang\w*|rempla\w*|ecris|explique|c'est quoi|qu'est-ce)\b")
ONLINE = ("calcule", "pret", "telecommande", "pause", "expert")


def peers(run):
    """Téléphones et tablettes de la personne que Tailscale connaît. Un appareil prêté par quelqu'un d'autre n'est pas à elle."""
    info = json.loads(run(["status", "--json"]))
    if not isinstance(info, dict) or info.get("BackendState") != "Running":
        return []
    mine = (info.get("Self") or {}).get("UserID")
    return [{"name": str(p.get("DNSName") or "").split(".")[0] or str(p.get("HostName") or "Téléphone"), "system": MOBILE[str(p.get("OS", "")).lower()], "online": bool(p.get("Online")), "ips": [str(a) for a in p.get("TailscaleIPs") or []]}
            for p in (info.get("Peer") or {}).values() if str(p.get("OS", "")).lower() in MOBILE and p.get("UserID") == mine]


class Core:
    def __init__(self, state):
        self.state, self.lock, self.asked, self.busy = state, threading.Lock(), None, False
        self.peers, self.experts = [], {}

    # ------------------------------------------------------------------ mesures lentes, hors de l'affichage
    def refresh(self):
        with self.lock:
            if self.busy or self.asked is not None and time.monotonic() - self.asked < SLOW:
                return
            self.busy, self.asked = True, time.monotonic()
        threading.Thread(target=self._slow, daemon=True).start()

    def _slow(self):
        try:
            try:
                self.peers = peers(self.state.plus.phone.run)
            except (ValueError, OSError, AttributeError, TypeError):
                self.peers = []
            try:
                self.experts = {n["key"]: n for n in self.state.cluster.health()} if self.state.cluster.list() else {}
            except (ValueError, OSError, RuntimeError):
                self.experts = {}
        finally:
            self.busy = False

    # ------------------------------------------------------------------ appareils
    def facts(self, d, live):
        """Ce que l'appareil a mesuré ou annoncé, en phrases courtes. Une valeur inconnue est absente."""
        info, bench, b = d["info"], d.get("bench") or {}, live.get("battery") or {}
        number = lambda n: f"{n:,.0f}".replace(",", "\u202f")
        gpu = str(((info.get("gpus") or [{}])[0]).get("name") or "")
        gpu = re.sub(r"^ANGLE \([^,]*,\s*([^,)]*).*$", r"\1", gpu)
        done = next((t for t in self.state.parc.queue.view()["done"] if t.get("device") == d["id"] and t.get("state") == "fait"), None)
        out = [f"{info['cores']} cœurs" if (info.get("cores") or 0) > 1 else "", f"{info['ram']:g} Go de mémoire" if d.get("page") and info.get("ram") else "", gpu,
               f"{number(bench['reseau'])} exemples par seconde" if bench.get("reseau") else "", f"réponse en {number(bench['reseau_pc']['latence'])} ms" if (bench.get("reseau_pc") or {}).get("latence") else "",
               f"batterie {number(b['percent'])} %" + (", en charge" if b.get("plugged") else "") if b.get("present") and b.get("percent") is not None else "", f"dernier travail fini : {done['label']}" if done else ""]
        return [x for x in out if x]

    def lent(self, d, tasks):
        """Un appareil du mini-datacenter."""
        parc, i = self.state.parc, d["id"]
        online = parc.config["on"] and parc.seen(i)
        live = dict(parc.live.get(i, {})) if online else {}
        task = next((t for t in tasks if t["state"] == "encours" and t["device"] == i), None)
        state = "absent" if not online else "calcule" if task or live.get("share") or i in parc.sharing else "pause" if live.get("blocked") else "pret"
        gpu = next((g for g in live.get("gpus") or [] if g.get("load") is not None or g.get("vram_free") is not None), {})
        ram, free = live.get("ram"), live.get("ram_free")
        vt, vf = gpu.get("vram"), gpu.get("vram_free")
        vram = max(0, min(100, round(100 * (vt - vf) / vt))) if isinstance(vt,(int,float)) and vt>0 and isinstance(vf,(int,float)) else None
        return {"id": i, "name": d["name"], "kind": d["info"].get("kind", "pc"), "state": state, "cpu": live.get("cpu"), "gpu": gpu.get("load"), "ram": round(100 * (ram - free) / ram) if ram and free is not None else None,
                "work": task["label"] if task else "Prête sa mémoire à ton IA" if state == "calcule" else live.get("blocked", ""), "progress": task["progress"] if task else None, "seen": None, "via": "parc",
                "atlas": live.get("atlas"), "vram": vram, "facts": self.facts(d, live)}

    def devices(self):
        parc, phone = self.state.parc, self.state.plus.phone
        tasks = parc.queue.view()["rows"]
        lent = {d["id"]: self.lent(d, tasks) for d in list(parc.config["devices"])}
        rows, now = [], time.time()
        for p in list(phone.config["devices"]):
            row = lent.pop("tel-" + p["id"], None)
            at = phone.last.get(p["id"], p["seen"])
            if not row or row["state"] == "absent":         # la page est ouverte, ou fermée, sans prêter sa puissance
                row = {"id": "tel-" + p["id"], "kind": "telephone", "state": "telecommande" if phone.open and now - at < FRESH else "absent",
                       "cpu": None, "gpu": None, "ram": None, "work": "", "progress": None}
            rows.append({**row, "name": p["name"], "seen": at, "via": "telephone", "asked": parc.waiting(p["id"])})
        rows += lent.values()
        for n in self.state.cluster.list():
            h = self.experts.get(n["key"])
            on = bool(h and h.get("online"))
            rows.append({"id": "pc-" + n["key"], "name": n["name"], "kind": "pc", "state": "absent" if not on else "calcule" if h.get("busy") else "expert", "cpu": None, "gpu": None, "ram": None,
                         "work": "Répond à une question d'Atlas" if on and h.get("busy") else "", "progress": None, "seen": None, "via": "expert"})
        # Dans Tailscale mais pas dans Atlas : dit seulement quand l'adresse de chaque téléphone relié est connue.
        ips = [p.get("ip") for p in phone.config["devices"]]
        if all(ips):
            rows += [{"id": "ts-" + p["name"], "name": p["name"], "kind": "telephone", "state": "a_relier", "cpu": None, "gpu": None, "ram": None, "work": "", "progress": None, "seen": None, "via": "tailscale", "system": p["system"],
                      "online": p["online"]} for p in list(self.peers) if not set(ips) & set(p["ips"])]
        order = list(LABELS)
        return sorted(({**r, "label": LABELS[r["state"]], "connected": r["state"] in ONLINE} for r in rows), key=lambda r: order.index(r["state"]))

    def names(self):
        return [d["name"].split()[0] for d in [*self.state.plus.phone.config["devices"], *self.state.parc.config["devices"]] if d["name"].split() and len(d["name"].split()[0]) > 3]

    def answer(self, question):
        """v0.56.0 : « vois-tu les téléphones connectés ? » : la liste réelle, écrite par Atlas sans passer par une IA. None pour toute autre question."""
        q = "".join(c for c in unicodedata.normalize("NFD", question.lower().replace("\u2019", "'")) if not unicodedata.combining(c)).strip()
        if re.search(r"\btu\b.{0,12}\bvoi|\bvoi[st]?[- ]tu\b", q):         # « pourquoi tu ne vois pas mon téléphone ? » : la même réponse convient
            q = re.sub(r"\b(?:pourquoi|pas)\b", "", q)
        named = any(re.search(r"\b" + re.escape(n.lower()) + r"\b", q) for n in self.names())
        if len(q) > 110 or "\n" in q or q.startswith(("connecte ", "relie ")) or not (named or re.search(r"\b" + NOUN + r"\b", q)) or not SEE.search(q) or OTHER.search(q):
            return None
        self.refresh()
        rows, brains = self.devices(), {d["id"]: d["ia"] for d in self.state.parc.config["devices"] if d.get("ia")}
        on, off = [r for r in rows if r["connected"]], [r for r in rows if not r["connected"]]
        if not rows:
            return "Aucun appareil n'est relié à Atlas pour l'instant. Pour relier un téléphone, ouvre « Appareils connectés », puis « Mon téléphone »."
        lines = [(f"Je vois {len(on)} appareil{'s' if len(on) > 1 else ''} connecté{'s' if len(on) > 1 else ''} en ce moment :" if on else "Aucun appareil n'est connecté en ce moment."), ""]
        for r in on:
            facts = [f"{r['label'].lower()}" + (f" ({r['work']})" if r["work"] else ""), *[f for f in r.get("facts") or [] if f.startswith(("batterie", "dernier"))], f"petite IA : {brains[r['id']]}" if r["id"] in brains else ""]
            lines.append(f"- **{r['name']}** : " + ", ".join(f for f in facts if f) + ".")
        if off:
            lines += ["", "Pas connecté" + ("s" if len(off) > 1 else "") + " : " + ", ".join(r["name"] + (" (dans Tailscale, pas relié à Atlas)" if r["state"] == "a_relier" else "") for r in off) + ". Un téléphone apparaît quand sa page d'Atlas est ouverte."]
        return "\n".join(lines)

    def brief(self, question):
        """v0.56.0 : ce que l'IA locale sait des appareils, seulement si la question en parle. Rien pour une IA en ligne."""
        if not ABOUT.search(question) and not any(n.lower() in question.lower() for n in self.names()):
            return ""
        self.refresh()
        brains = {d["id"]: d["ia"] for d in self.state.parc.config["devices"] if d.get("ia")}
        lines = []
        for r in self.devices()[:12]:
            facts = [r["work"] if r["work"] and r["work"] != r["label"] else "", *(r.get("facts") or [] if r["connected"] else []), f"petite IA {brains[r['id']]}" if r["id"] in brains else "",
                     f"Atlas occupe {r['atlas']} % de son processeur" if r.get("atlas") is not None else ""]
            lines.append(f"- {r['name']} : {r['label'].lower()}" + "".join(" ; " + x for x in facts if x))
        return ("APPAREILS RELIÉS À ATLAS. Tu les vois vraiment : Atlas vient de lire leur état. Si on te parle d'eux, réponds avec ces valeurs, sans en inventer, et ne dis jamais que tu ne peux pas les voir.\n" + ("\n".join(lines) or "- aucun appareil relié à Atlas") +
                f"\nMini-datacenter : {'en marche' if self.state.parc.config['on'] else 'arrêté'}. Un appareil qui prête sa puissance entraîne de petits réseaux et, s'il a une petite IA, prend des notes et trouve des titres. "
                "Cette réponse-ci est écrite par le PC.")

    # ------------------------------------------------------------------ qui travaille
    def work(self):
        """Agent, skills et IA de la réponse en cours et des travaux confiés, puis les autres tâches de fond."""
        from .agent import ACTIVE
        from .arret import running
        s, rows = self.state, []
        used = s.using
        chatting = bool(used) and not used.get("end")
        if chatting:
            rows.append({"what": "Réponse en cours", "agent": used["agent"], "skills": used["skills"], "model": used["model"]})
        for r in list(s.agent.runs.values()):
            if r.data["state"] in ACTIVE:
                rows.append({"what": r.data["goal"][:120], "agent": (r.data.get("agent") or {}).get("name", ""), "skills": list(r.data.get("skills") or []), "model": r.data.get("ia") or "", "waiting": r.data["state"] == "accord"})
        doing = [x for x in running(s) if x not in ("Agent", "Réponse en cours")]
        rows += [{"what": x, "agent": "", "skills": [], "model": ""} for x in doing]
        last = {k: used[k] for k in ("agent", "skills", "model", "end")} if used and used.get("end") else None
        return rows, last

    def view(self):
        self.refresh()
        load = self.state.load.read()
        gpu = load["gpus"][0] if load["gpus"] else {}
        work, last = self.work()
        rows = self.devices()
        return {"pc": {"name": "Ce PC", "cpu": load["cpu"]["percent"], "ram": load["ram"]["percent"], "gpu": gpu.get("percent"), "vram": gpu.get("vram_percent"), "busy": bool(work)}, "devices": rows, "work": work, "last": last,
                "connected": sum(r["connected"] for r in rows), "computing": sum(r["state"] == "calcule" for r in rows), "sharing": self.state.parc.config["on"]}
