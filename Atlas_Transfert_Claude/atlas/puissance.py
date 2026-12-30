"""« Configuration » (v0.68.0) : un seul réglage de la puissance de ce PC, des apprentissages web et de l'arrêt général.

- « Automatique » : rien n'est imposé, chaque écran garde ses propres réglages, comme avant.
- Un profil ou un curseur : la valeur est aussi posée dans Guardian, dans le mini-datacenter et dans « Cluster intelligent ». La changer là-bas la change ici.
  Revenir à « Automatique » remet dans ces écrans ce qui s'y trouvait avant.
- « Extrême » : l'apprentissage web et « Apprendre un site » travaillent sans pause, même quand la personne se sert du PC.
- « Tout arrêter » pose ``paused`` : plus rien ne part tout seul avant « Reprendre », même après une fermeture d'Atlas.

Une carte graphique ne se bride pas : Atlas se repose entre deux textes de fond, pour respecter la part choisie en moyenne.
Une réponse du chat n'est jamais ralentie de cette façon. La protection contre la chaleur reste active dans tous les cas.
"""
import os
import sys
import threading
import time

from .background import in_hours
from .installation import read, write

FILE = "puissance.json"
KEYS = ("cpu", "gpu", "ram")
PROFILES = {"silencieux": {"cpu": 25, "gpu": 40, "ram": 25}, "equilibre": {"cpu": 50, "gpu": 70, "ram": 50}, "puissant": {"cpu": 90, "gpu": 100, "ram": 80}}
KINDS = {"web": "Apprentissage web", "site": "Apprendre un site"}
LOW, REST = 10, 120                 # plus petite part, en % ; plus long repos entre deux textes, en secondes
EVERY = 15                          # secondes entre deux contrôles de l'horaire
DEFAULT = {"profile": "auto", **PROFILES["equilibre"], "extreme": False, "paused": False,
           "learning": {k: {"idle": True, "intensity": 100} for k in KINDS},
           "schedule": {"on": False, "start_hour": 22, "end_hour": 7, "profile": "puissant"}}


def whole(value, low, high, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        raise ValueError(f"{label} : choisis entre {low} et {high}.")
    return int(value)


def flag(value):
    if not isinstance(value, bool):
        raise ValueError("Réglage invalide.")
    return value


def clean(data, base):
    """``base`` modifié par ce que la personne vient de changer. Bouger un curseur quitte le profil choisi."""
    out = {**base, "learning": {k: dict(v) for k, v in base["learning"].items()}, "schedule": dict(base["schedule"])}
    if "profile" in data:
        if data["profile"] not in ("auto", "perso", *PROFILES):
            raise ValueError("Profil inconnu.")
        out.update(PROFILES.get(data["profile"], {}), profile=data["profile"])
    for k in KEYS:
        if k in data:
            out[k] = whole(data[k], LOW, 100, "Puissance")
            if "profile" not in data:
                out["profile"] = "perso"
    if "extreme" in data:
        out["extreme"] = flag(data["extreme"])
    for name, change in dict(data.get("learning") or {}).items():
        if name not in KINDS:
            raise ValueError("Apprentissage inconnu.")
        if "idle" in change:
            out["learning"][name]["idle"] = flag(change["idle"])
        if "intensity" in change:
            out["learning"][name]["intensity"] = whole(change["intensity"], LOW, 100, "Intensité")
    plan = dict(data.get("schedule") or {})
    if "on" in plan:
        out["schedule"]["on"] = flag(plan["on"])
    for k in ("start_hour", "end_hour"):
        if k in plan:
            out["schedule"][k] = whole(plan[k], 0, 23, "Heure")
    if "profile" in plan:
        if plan["profile"] not in PROFILES:
            raise ValueError("Profil inconnu.")
        out["schedule"]["profile"] = plan["profile"]
    return out


class Power:
    def __init__(self, path, clock=time.time):
        self.path, self.clock, self.state = path, clock, None
        self.lock, self.stop = threading.RLock(), threading.Event()
        saved, base = read(path, FILE), DEFAULT
        if not saved:                                   # première ouverture : le choix déjà fait dans « Garder Windows fluide » est repris
            waits = read(path, "fluidite.json").get("background") != "pleine"
            base = {**DEFAULT, "learning": {k: {"idle": waits, "intensity": 100} for k in KINDS}}
        try:
            self.config = clean(saved, base)
        except (ValueError, TypeError, AttributeError):
            self.config = clean({}, base)
        self.config["paused"] = saved.get("paused") is True
        self.before = saved.get("before") if isinstance(saved.get("before"), dict) else {}       # réglages des autres écrans avant le premier profil
        self.halted = saved.get("halted") if isinstance(saved.get("halted"), dict) else {}       # ce que « Tout arrêter » a coupé et que « Reprendre » relance
        self.sent, self.thread, self.error = {}, None, ""

    def _save(self):
        write(self.path, FILE, {**self.config, "before": self.before, "halted": self.halted})

    # ------------------------------------------------------------------ ce que les autres parties d'Atlas demandent
    @property
    def paused(self):
        return self.config["paused"]

    @property
    def extreme(self):
        return self.config["extreme"] and not self.paused

    def on_schedule(self):
        s = self.config["schedule"]
        return s["on"] and in_hours(s, time.localtime(self.clock()).tm_hour)

    def values(self):
        """Limites en vigueur maintenant, ou None en « Automatique »."""
        if self.on_schedule():
            return dict(PROFILES[self.config["schedule"]["profile"]])
        return None if self.config["profile"] == "auto" else {k: self.config[k] for k in KEYS}

    def threads(self):
        """Fils du processeur pour les IA de ce PC. 0 : le moteur choisit."""
        v = self.values()
        return max(1, round((os.cpu_count() or 1) * v["cpu"] / 100)) if v else 0

    def gpu(self):
        v = self.values()
        return v["gpu"] / 100 if v else 1.0

    def idle_only(self, kind):
        return not self.extreme and self.config["learning"][kind]["idle"]

    def intensity(self, kind):
        return 1.0 if self.extreme or kind not in KINDS else self.config["learning"][kind]["intensity"] / 100

    def rest(self, seconds, kind="", card=True):
        """Secondes de repos après un calcul de fond. ``card`` : il a occupé la carte graphique."""
        part = self.intensity(kind) * (self.gpu() if card and not (self.extreme and kind in KINDS) else 1.0)
        return min(REST, seconds * (1 - part) / part) if part < 1 else 0

    # ------------------------------------------------------------------ réglages
    def configure(self, data):
        with self.lock:
            if data.get("extreme") is True and self.paused:
                raise ValueError("Tout est arrêté : appuie d'abord sur « Reprendre ».")
            self.config = clean(data, self.config)
            self._save()
            self.apply()
        return self.view()

    def fluid(self, waits):
        """« Garder Windows fluide » vaut pour toutes les tâches de fond, donc aussi pour les deux apprentissages."""
        self.configure({"learning": {k: {"idle": waits} for k in KINDS}})

    # ------------------------------------------------------------------ les mêmes valeurs dans les autres écrans
    def _hardware(self):
        hw = self.state.engine.refresh_hardware()
        cards = [float(g.get("vram") or 0) for g in (*(hw.get("gpu") or ()), *(hw.get("gpu_other") or ()))]
        return os.cpu_count() or 1, float(hw.get("ram") or 0), max(cards, default=0.0)

    def _wanted(self, v):
        cores, ram, vram = self._hardware()
        return {"guardian": {"cpu_percent_max": min(95, v["cpu"]), "ram_gib_max": round(ram * v["ram"] / 100, 1)},
                "parc": {"puissance": v["cpu"]},
                "cluster": {"cpu_threads": max(1, round(cores * v["cpu"] / 100)), "ram_gib": round(ram * v["ram"] / 100, 1), "vram_gib": round(vram * v["gpu"] / 100, 1)}}

    def _now(self, where):
        from .limits import read as limits
        s = self.state
        return dict(s.evolutive.config["limits"] if where == "guardian" else {"puissance": 0, **s.parc.config["limits"]} if where == "parc" else limits(self.path))

    def _put(self, where, values):
        from .limits import read as limits, save
        now = self._now(where)
        if all(now.get(k) == v for k, v in values.items()):
            return
        if where == "guardian":
            self.state.evolutive.set_limits(values)
        elif where == "parc":
            self.state.parc.update("pc", {"limits": values})
        else:
            save(self.path, {**limits(self.path), **values})

    def apply(self):
        """Pose les limites en vigueur dans les autres écrans, ou y remet celles d'avant."""
        if self.state is None:
            return
        with self.lock:
            v, problems = self.values(), []
            wanted = self._wanted(v) if v else self.before
            if v and not self.before:
                self.before = {w: {k: self._now(w).get(k, 0) for k in keys} for w, keys in wanted.items()}
                self._save()
            for where, values in wanted.items():
                try:
                    self._put(where, values)
                except Exception as exc:                # un écran en panne n'empêche pas les autres
                    problems.append(f"{where} : {str(exc)[:200]}")
            self.sent, self.error = wanted if v else {}, " ; ".join(problems)
            if not v and self.before and not problems:
                self.before = {}
                self._save()

    def guard(self, where, data):
        """Avant qu'un autre écran enregistre : pendant l'horaire, son changement serait effacé."""
        if self.on_schedule() and any(k in data and float(data[k] or 0) != v for k, v in self.sent.get(where, {}).items()):
            raise ValueError("L'horaire de « Configuration » fixe ces valeurs en ce moment : change-les là-bas.")

    def took(self, where):
        """Un autre écran vient d'enregistrer : si une valeur reliée a changé, elle change partout."""
        with self.lock:
            sent = self.sent.get(where)
            if not sent or self.state is None:
                return
            now, (cores, ram, vram), new = self._now(where), self._hardware(), {}
            part = lambda n, total: max(LOW, min(100, round(100 * n / total))) if n and total else 100      # 0 y veut dire « sans limite »
            for key, name, read_part in (("cpu_percent_max", "cpu", lambda n: part(n, 100)), ("puissance", "cpu", lambda n: part(n, 100)), ("cpu_threads", "cpu", lambda n: part(n, cores)),
                                         ("ram_gib_max", "ram", lambda n: part(n, ram)), ("ram_gib", "ram", lambda n: part(n, ram)), ("vram_gib", "gpu", lambda n: part(n, vram))):
                if key in sent and now.get(key) != sent[key]:
                    new[name] = read_part(now.get(key) or 0)
            if new:
                self.configure(new)

    # ------------------------------------------------------------------ « Tout arrêter » et « Reprendre »
    def hold(self, halted):
        """Plus rien ne part tout seul. Un second appui n'oublie pas ce que le premier avait coupé."""
        with self.lock:
            for k, v in halted.items():
                self.halted[k] = sorted({*self.halted.get(k, []), *v}) if isinstance(v, list) else v or self.halted.get(k)
            self.config.update(paused=True, extreme=False)
            self._save()

    def release(self):
        with self.lock:
            halted, self.halted = self.halted, {}
            self.config.update(paused=False, extreme=False)
            self._save()
        return halted

    # ------------------------------------------------------------------ écran
    def works(self):
        """Ce qui travaille en ce moment : [(nom, détail)]."""
        from .arret import running
        s = self.state
        jobs = {"Explorateur web": s.explorer, "Apprendre un site": s.sites, "Lecture approfondie": s.topics, "Mode Professeur": s.teacher, "Examen": s.exam, "Erreurs corrigées": s.mistakes, "Tableau de notes": s.tableau, "Relecture des fiches": s.reviewer, "Index de la mémoire": s.sense, "Apprendre le PC": s.pc_learner, "Rangement": s.pc_sorter,
                "Entraînement": s.evolution, "Mini-datacenter": s.parc.strategy}
        rows = [{"name": name, "detail": str(getattr(jobs.get(name), "message", "") or "")[:200]} for name in running(s)]
        if s.evolutive.config["active"] and s.evolutive.mode != "classique":
            state = s.evolutive.guardian_status()
            rows.append({"name": "Intelligence évolutive", "detail": (str(state.get("state", "")) + (" : " + ", ".join(state["pause_reasons"]) if state.get("pause_reasons") else ""))[:200]})
        lent = s.parc.lending_out()
        if lent:
            rows.append({"name": "Prêt de ce PC", "detail": "à « " + lent + " »"})
        return rows

    def lend(self):
        """Le prêt de ce PC à un autre, avec son curseur, ou rien."""
        j = self.state.parc.joined()
        return j and {"to": j["to"] or j["host"], "running": j["running"], "puissance": j["limits"].get("puissance") or 50}

    def view(self):
        out = {"config": {k: v for k, v in self.config.items()}, "profiles": PROFILES, "values": self.values(), "source": "horaire" if self.on_schedule() else self.config["profile"], "error": self.error}
        s = self.state
        if s is None:
            return out
        use, topics = s.fluidity.in_use(), s.learner.config
        return {**out, "measured": use is not None, "in_use": bool(use), "works": self.works(), "lend": self.lend(), "load": s.load.read(), "threads": self.threads(), "cores": os.cpu_count() or 1,
                "ready": {"web": bool(topics["topics"] and topics["domains"]), "site": bool(s.sites.pending())}}

    # ------------------------------------------------------------------ vie
    def start(self, state):
        self.state = state
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def _loop(self):
        last = object()
        while True:
            try:
                now = self.values()
                if now != last or self.error:           # à l'ouverture, puis quand l'horaire commence ou finit
                    if now is not None or self.before:
                        self.apply()
                    last = now
            except Exception as exc:
                print("Configuration :", repr(exc), file=sys.stderr)
            if self.stop.wait(EVERY):
                return

    def close(self):
        self.stop.set()
