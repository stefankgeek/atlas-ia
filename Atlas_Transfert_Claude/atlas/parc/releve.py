"""v0.71.0 : quand le PC principal s'éteint, un PC relié continue son expérience, puis lui rend le résultat.

Chaque PC relié pour toujours garde une copie de l'expérience en cours, prise toutes les 15 secondes environ. Si le PC aidé ne répond
plus depuis une minute, ce PC continue la sienne, avec la puissance qu'il prêtait déjà. Il n'y a pas de chef à élire et rien à trancher :
deux PC qui se croient seuls travaillent chacun sur leur copie, avec un autre hasard, et l'examen refait à l'arrivée garde le meilleur réseau.

Un arrêt voulu n'est pas une panne : le PC principal le dit avant de fermer (``arret``), et personne ne prend sa place.
"""
import hashlib
import http.client
import json
import threading
import time

from ..worker import secure_write
from . import appareil

ABSENT, TRIES = 60, 3       # secondes sans nouvelles avant la relève ; essais ratés avant d'abandonner une expérience
FOLLOW = 15                 # secondes entre deux copies pendant qu'une expérience avance
NETS = 1                    # niveau de partage minimal : réseaux et exercices (voir echange.py)


class Relay:
    def __init__(self, parc):
        self.parc, self.file, self.lock = parc, parc.file.parent / "parc-releve.json", threading.RLock()
        self.on, self.checked, self.why, self.meter, self.next = False, -60.0, "", None, 0.0
        # etat : la copie de l'expérience du PC aidé ; rendu : ce qu'il faudra lui rendre
        self.data = {"etat": None, "rendu": None, "essais": 0}
        from .apprentissage import clean_state
        try:
            kept = json.loads(self.file.read_text(encoding="utf-8"))
            self.data.update(essais=int(kept.get("essais") or 0), etat=kept.get("etat") and clean_state(kept["etat"], True), rendu=kept.get("rendu"))
        except (OSError, ValueError, AttributeError, TypeError):
            pass

    def _keep(self, **more):
        with self.lock:
            self.data.update(more)
            secure_write(self.file, json.dumps(self.data, ensure_ascii=False).encode())

    # ------------------------------------------------------------------ sur le PC aidé
    @staticmethod
    def _light(state):
        """Ce qui voyage : les deux meilleurs réseaux suffisent pour continuer."""
        s = state["etat"]
        return {**state, "etat": {"k": s["k"], "rounds": s["rounds"], "rows": s["rows"][:2], "best": s["best"]}}

    def answer(self, device, data, level):
        """Un PC relié demande où en est l'expérience, ou rend ce qu'il a continué pendant l'absence de celui-ci."""
        if level < NETS or self.parc.device(device).get("fin"):
            return {"etat": None}
        if isinstance(data.get("rendu"), dict):
            self._adopt(self.parc.name(device), device, data["rendu"])
        now = self._now()
        return {"meme": True} if data.get("vu") == self.mark() else {"etat": now and self._light(now)}

    def _now(self):
        """L'expérience de ce PC, après sa dernière manche finie."""
        learning = self.parc.learning
        return None if learning.relayed else learning.current or learning.saved

    def mark(self):
        """Dit en quelques lettres où en est l'expérience : l'autre PC ne demande la copie que si elle a changé."""
        now = self._now()
        return f"{now['id']}:{now['etat']['k']}" if now else ""

    def _adopt(self, who, device, given):
        """Seule l'expérience qui attend encore ici peut avancer grâce à un autre PC. Ses notes seront refaites."""
        from .apprentissage import clean_state
        learning = self.parc.learning
        mine = learning.saved
        if learning.running or not mine or given.get("id") != mine["id"]:
            return
        if given.get("integre") is True:
            learning.forget()
            self.parc.say(f"{who} a fini l'expérience pendant l'absence de ce PC. Son réseau arrive avec l'échange.")
            return
        try:
            state = clean_state(given.get("etat"), True)
        except ValueError:
            return
        if state["id"] != mine["id"] or state["name"] != mine["name"] or state["how"] != mine["how"] or state["etat"]["rounds"] != mine["etat"]["rounds"] or state["etat"]["k"] <= mine["etat"]["k"]:
            return
        spent = given.get("travail") if isinstance(given.get("travail"), dict) else {}
        number = lambda k: spent[k] if type(spent.get(k)) in (int, float) and 0 <= spent[k] < 1e12 else 0
        work = {**mine["etat"]["work"], device: {"taches": int(number("taches")), "exemples": int(number("exemples")), "secondes": round(float(number("secondes")), 1)}}
        learning.saved = {**mine, "etat": {**state["etat"], "work": work, "table": mine["etat"]["table"]}}
        learning.born = -float("inf")                   # rien d'autre à attendre
        self.parc.say(f"{who} a continué l'expérience pendant l'absence de ce PC : {state['etat']['k'] - mine['etat']['k']} manche(s) de gagnée(s).")

    # ------------------------------------------------------------------ sur le PC qui aide
    def allowed(self, c):
        return bool(c) and not c.get("fin") and c.get("actif") is not False and c.get("releve") is not False and not self.parc.held and self.parc.exchange.level("chez")[0] >= NETS

    def sync(self, say, mark):
        """Pendant l'échange de chaque minute : rend ce qui a été continué, puis met la copie à jour."""
        c = self.parc.lent()
        old, back = self.data["etat"], self.data["rendu"]
        if not c or c.get("fin") or type(mark) is not str or not back and mark == (f"{old['id']}:{old['etat']['k']}" if old else ""):
            return                                      # sans ``mark``, l'autre Atlas est plus ancien
        d = say("releve", **({"rendu": back} if back else {}))
        if back:
            self._keep(rendu=None)
        self._copy(d.get("etat"))

    def follow(self, c):
        """Une expérience avance là-bas : la copie la suit de près, sans attendre l'échange complet. Un grand réseau voyage moins souvent."""
        state = self.data["etat"]
        if not state or self.on or not self.allowed(c) or time.monotonic() < self.next or self.parc.state.chat_lock.locked():
            return
        size = sum(len(r["poids"]) for r in state["etat"]["rows"])
        self.next = time.monotonic() + max(FOLLOW, size / 10000)
        link = appareil.Link(c["hosts"], c["port"], c["fingerprint"], c["id"], c["token"])
        try:
            d = link.call("/savoir", {"action": "releve", "niveau": NETS, "vu": f"{state['id']}:{state['etat']['k']}"}, 30)
        except (OSError, ValueError, http.client.HTTPException):
            return                                      # l'échange de chaque minute dira ce qui ne va pas
        if not d.get("meme"):
            self._copy(d.get("etat"))

    def _copy(self, state):
        from .apprentissage import clean_state
        try:
            self._keep(etat=state and clean_state(state, True), essais=0)
        except ValueError:
            self._keep(etat=None)

    def away(self, c):
        """Secondes d'absence du PC aidé, ou 0. Un arrêt voulu là-bas n'est pas une absence."""
        from . import Join
        home = Join.home(self.parc)
        try:
            gone = time.time() - (home / "vu").stat().st_mtime
        except OSError:
            return 0                                    # jamais joint : rien à continuer
        return gone if gone > ABSENT and not (home / "arret").exists() else 0

    def tick(self):
        """Toutes les 3 secondes, avec la surveillance du mini-datacenter."""
        c, learning = self.parc.lent(), self.parc.learning
        who = (c or {}).get("chez") or "L'autre PC"
        if not self.allowed(c) or not self.away(c):
            if self.on:
                self.on = False
                learning.hand_over()
                self.parc.exchange.next = 0.0           # l'échange part tout de suite
                if self.allowed(c):
                    self.parc.say(f"{who} est de retour : ce PC lui rend le travail.")
            return
        if not self.on:
            self.on = True
            self.parc.say(f"{who} ne répond plus : ce PC continue le travail tout seul.")
        if learning.running or learning.saved or self.pause():
            return
        state = self.data["etat"]
        if state and self.data["essais"] < TRIES:
            mine = {**state, "seed": (state["seed"] + self._own()) % 2 ** 31}
            mine["etat"] = {**state["etat"], "rows": [{**r, "plan": {**r["plan"], "graine": (r["plan"]["graine"] + self._own()) % 2 ** 31}} for r in state["etat"]["rows"]], "work": {}, "table": []}
            self._keep(essais=self.data["essais"] + 1)
            if learning.resume_from(mine, True):
                self.parc.say(f"L'expérience de {who} reprend ici à la manche {state['etat']['k'] + 1}.")
            else:
                self._keep(etat=None)
        elif not self.parc.config["on"] and self.parc.exchange.torch():      # ensuite, une expérience par quart d'heure, comme le PC absent
            learning.relayed = learning.due()

    def _own(self):
        """Un nombre propre à ce PC : deux PC qui prennent la même relève n'essaient pas la même chose."""
        return int(hashlib.sha256(str((self.parc.lent() or {}).get("id")).encode()).hexdigest()[:6], 16)

    def finished(self, i, state, kept, outcome):
        """Fin d'une expérience menée à la place de l'autre PC."""
        mine = self.data["etat"]
        if not mine or mine["id"] != i:
            return                                      # une expérience de ce PC : son réseau part avec l'échange
        if outcome == "finished" and kept:
            self._keep(etat=None, rendu={"id": i, "integre": True})
        elif state and state["etat"]["k"] > mine["etat"]["k"]:
            work = [w for w in state["etat"]["work"].values()]
            total = {k: round(sum(w[k] for w in work), 1) for k in ("taches", "exemples", "secondes")}
            self._keep(etat=None if outcome == "finished" else {**state, "etat": {**state["etat"], "work": {}, "table": []}}, rendu={"id": i, "etat": self._light(state), "travail": total})
        if not self.on:
            self.parc.exchange.next = 0.0               # l'autre PC est déjà revenu : il attend ce travail

    # ------------------------------------------------------------------ puissance : celle du prêt, jamais plus
    def limits(self):
        """Limites à respecter pendant la relève : la plus prudente entre celles du prêt et celles de ce PC. None hors relève."""
        c = self.parc.lent() if self.parc.learning.relayed or self.on else None
        return appareil.merge(self.parc.config["limits"], c.get("limits")) if c else None

    def pause(self):
        """Pourquoi la relève doit attendre (batterie, chaleur, quelqu'un se sert du PC), ou une chaîne vide."""
        limits = self.limits()
        if not limits:
            return ""
        if time.monotonic() - self.checked > 5:
            self.checked, self.meter = time.monotonic(), self.meter or appareil.Meter()
            self.why = appareil.paused(self.meter.read(), limits)
        return self.why

    def view(self, c):
        """Pour « Ce que ce PC prête »."""
        text = ""
        if self.on:
            title = self.parc.learning.message if self.parc.learning.running else ""
            text = f"« {c.get('chez') or c['hosts'][0]} » ne répond plus : ce PC continue le travail tout seul. " + (f"En attente : {self.why}." if self.why else title)
        return {"on": c.get("releve") is not False, "active": self.on, "text": text.strip()}
