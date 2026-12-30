"""File des tâches indépendantes du mini-datacenter (v0.48.0).

Une tâche est prêtée à un appareil pour 45 secondes, et chaque battement prolonge le prêt. Si l'appareil se tait, elle retourne
dans la file et un autre la reprend, au dernier point de reprise reçu (v0.71.0). Un résultat qui arrive trop tard, ou d'un appareil qui n'a plus la tâche, est ignoré.
"""
import threading
import time
import uuid

LEASE, TRIES, KEEP = 45, 3, 60


class Queue:
    def __init__(self, clock=time.monotonic):
        self.clock, self.changed = clock, threading.Condition(threading.RLock())
        self.rows, self.history, self.turns = {}, [], {}
        # v0.63.0, branchés par le serveur : ce qu'une tâche a duré, et le retard prévu de cet appareil sur le plus rapide.
        self.done, self.handicap = lambda kind, data, device, seconds: None, lambda device, kind, data: 0

    def add(self, kind, data, label="", only="", priority=5, fits=None, tries=TRIES):
        """``only`` : réservée à cet appareil. ``fits(appareil)`` : l'appareil peut-il la faire ? Petite ``priority`` : passe devant."""
        t = {"id": uuid.uuid4().hex, "kind": kind, "data": data, "label": label or kind, "only": only, "priority": priority, "fits": fits, "tries": tries, "state": "attente", "device": "", "until": 0.0, "failed": [],
             "result": None, "reason": "", "error": "", "created": time.time(), "progress": 0.0, "saved": None, "base": 0.0, "parts": [], "n": len(self.rows) + len(self.history)}
        with self.changed:
            self.rows[t["id"]] = t
            self.changed.notify_all()
        return t["id"]

    def _expire(self):
        now = self.clock()
        for t in list(self.rows.values()):
            if t["state"] == "encours" and t["until"] < now:
                self._again(t, "l'appareil ne répond plus")

    def save(self, device, tid, point):
        """Garde un point de reprise, déjà vérifié. Seul l'appareil qui a la tâche peut en donner, et jamais en arrière."""
        with self.changed:
            t = self.rows.get(tid)
            if t and t["state"] == "encours" and t["device"] == device and (t["saved"] or {"pas": 0})["pas"] < point["pas"] < t["data"].get("pas", 0):
                t["saved"] = point
                return True
            return False

    @staticmethod
    def _shift(t):
        """La suite de la tâche part du point de reprise : autres poids, moins de pas, et une autre graine pour ne pas revoir les mêmes exemples."""
        point, data = t["saved"], t["data"]
        t["parts"].append({"device": t["device"], "pas": point["pas"], "secondes": round(time.time() - t["started"], 1)})
        t["base"] += (1 - t["base"]) * point["pas"] / data["pas"]
        t["data"] = {**data, "poids": point["poids"], "pas": data["pas"] - point["pas"], "plan": {**data["plan"], "graine": (data["plan"].get("graine", 0) + point["pas"]) % 2 ** 31}}

    def _again(self, t, why, blame=True, keep=True):
        if keep and t["saved"]:
            self._shift(t)
        t["saved"] = None
        if blame:
            t["tries"] -= 1
            t["failed"].append(t["device"])
        t.update(state="attente" if t["tries"] > 0 else "echec", device="", progress=t["base"], reason="", error=why)
        self.changed.notify_all()

    def take(self, device, fits=lambda t: True):
        """La prochaine tâche pour cet appareil, ou None. Il ne reprend pas une tâche qu'il a déjà ratée, sauf si elle lui est réservée."""
        with self.changed:
            self._expire()
            waiting = [t for t in self.rows.values() if t["state"] == "attente"]
            late = {t["id"]: self.handicap(device, t["kind"], t["data"]) for t in waiting} if len(waiting) > 1 else {}
            for t in sorted(waiting, key=lambda t: (t["priority"], late.get(t["id"], 0), t["n"])):
                if t["state"] == "attente" and t["only"] in ("", device) and (t["only"] or device not in t["failed"]) and (not t["fits"] or t["fits"](device)) and fits(t):
                    reason = "Tâche réservée à cet appareil" if t["only"] else "Appareil disponible et compatible avec la tâche"
                    reason += f" ; priorité {t['priority']} (plus petite = prioritaire)"
                    if len(waiting)>1:
                        reason += f" ; pénalité de durée (0 si inconnue) : {late.get(t['id'],0):g}"
                    if t["base"]:
                        reason = f"Reprise à {t['base']:.0%} ; " + reason
                    t.update(state="encours", device=device, until=self.clock() + LEASE, started=time.time(), progress=t["base"], reason=reason)
                    self.changed.notify_all()
                    return {k: t[k] for k in ("id", "kind", "data")}
        return None

    def wait_task(self, device, seconds, fits=lambda t: True, still=lambda: True):
        """Seule la dernière demande d'un appareil compte : celle d'un programme coupé sans prévenir attendrait encore ici et prendrait une tâche pour rien."""
        end, turn = time.monotonic() + seconds, object()
        with self.changed:
            self.turns[device] = turn
            self.changed.notify_all()
        while still():
            with self.changed:
                if self.turns[device] is not turn:
                    return None
                got = self.take(device, fits)
                left = end - time.monotonic()
                if got or left <= 0:
                    return got
                self.changed.wait(min(left, 2))
        return None

    def beat(self, device, tid, progress=0.0):
        """Prolonge le prêt. Rend faux si cet appareil n'a plus cette tâche : il doit l'abandonner."""
        with self.changed:
            self._expire()
            t = self.rows.get(tid)
            if not t or t["state"] != "encours" or t["device"] != device:
                return False
            t["until"], t["progress"] = self.clock() + LEASE, t["base"] + (1 - t["base"]) * progress
            return True

    def finish(self, device, tid, result=None, error="", stopped=""):
        with self.changed:
            self._expire()
            t = self.rows.get(tid)
            if not t or t["state"] != "encours" or t["device"] != device:
                return False
            if stopped:
                self._again(t, stopped, blame=False)
                t["created"] = time.time()
            elif error:
                self._again(t, error, keep=False)       # un réseau qui diverge ne repart pas du point où il divergeait
            else:
                t.update(state="fait", result=result, seconds=round(time.time() - t["started"], 1), progress=1.0, error="")
                self.done(t["kind"], t["data"], device, t["seconds"])
                self.changed.notify_all()
            return True

    def lost(self, device, back=False):
        """L'appareil est retiré ou ne répond plus : ses tâches repartent tout de suite. ``back`` : il peut revenir, on garde celles qui lui sont réservées."""
        kept = 0.0
        with self.changed:
            for t in self.rows.values():
                if t["state"] == "encours" and t["device"] == device:
                    self._again(t, "appareil coupé")
                    kept = max(kept, t["base"])
                elif not back and t["state"] == "attente" and t["only"] == device:
                    t.update(state="echec", error="appareil coupé")
            self.changed.notify_all()
        return kept                             # la part déjà faite qui n'est pas perdue

    def cancel(self, ids=None):
        with self.changed:
            for t in self.rows.values():
                if (ids is None or t["id"] in ids) and t["state"] in ("attente", "encours"):
                    t.update(state="annule", error="annulée")
            self.changed.notify_all()

    def collect(self, tid):
        """Retire une tâche terminée de la file et la rend. None tant qu'elle n'est pas finie."""
        with self.changed:
            self._expire()
            t = self.rows.get(tid)
            if not t or t["state"] in ("attente", "encours"):
                return None
            del self.rows[tid]
            self.history = [*self.history, {k: t.get(k) for k in ("label", "kind", "state", "device", "seconds", "error", "created", "base")}][-KEEP:]
            return t

    def gather(self, ids, check=lambda: None, timeout=None, each=lambda t: None):
        """Attend ces tâches et les rend dans l'ordre. ``check`` peut lever une exception pour tout annuler."""
        done, end = {}, None if timeout is None else time.monotonic() + timeout
        try:
            while len(done) < len(ids):
                check()
                for tid in ids:
                    t = None if tid in done else self.collect(tid)
                    if t:
                        done[tid] = t
                        each(t)
                if end and time.monotonic() > end:
                    break
                if len(done) < len(ids):
                    with self.changed:
                        self.changed.wait(0.3)
        finally:
            left = [i for i in ids if i not in done]
            if left:
                self.cancel(left)
                done.update({i: self.collect(i) or {"id": i, "state": "annule", "error": "annulée"} for i in left})
        return [done[i] for i in ids]

    def view(self):
        with self.changed:
            self._expire()
            keys = ("id", "kind", "label", "state", "device", "progress", "error", "created", "reason")
            return {"rows": [{k: t[k] for k in keys} for t in sorted(self.rows.values(), key=lambda t: t["n"]) if t["state"] in ("attente", "encours")], "done": self.history[::-1][:12]}
