"""Tâches autonomes d'Atlas (explorateur, professeur) : partage du moteur local avec le chat, horaires, arrêt.

Le chat est prioritaire : quand l'utilisateur écrit, la tâche en cours rend le moteur (``claim``), puis reprend son étape."""
import json
import re
import threading
import time
from collections import deque
from pathlib import Path

from .worker import secure_write


class Stopped(Exception):
    """L'utilisateur a demandé l'arrêt, ou Atlas se ferme."""


def parse_object(text):
    m = re.search(r"\{.*\}", str(text), re.S)
    try:
        data = json.loads(m[0]) if m else None
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def strings(value, count, size=400):
    if not isinstance(value, list):
        return []
    return [" ".join(x.split())[:size] for x in value if isinstance(x, str) and x.strip()][:count]


def number(data, key, low, high, label, default):
    try:
        n = int(data.get(key, default))
    except (TypeError, ValueError):
        raise ValueError(f"{label} : nombre entier attendu.") from None
    if not low <= n <= high:
        raise ValueError(f"{label} : choisis entre {low} et {high}.")
    return n


def in_hours(cfg, hour):
    a, b = cfg["start_hour"], cfg["end_hour"]
    return a == b or (a <= hour < b if a < b else hour >= a or hour < b)


def midnight():
    t = time.localtime()
    return time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 0, 0, 0, 0, 0, -1))


class EngineShare:
    """Moteur local partagé entre le chat et les tâches autonomes. Une seule instance par serveur."""

    def __init__(self, engine, lock):
        self.engine, self.lock = engine, lock
        self.wanted = threading.Event()
        self.holder = None             # tâche qui utilise le moteur en ce moment
        self.calm = None               # v0.57.0 : « Garder Windows fluide », branché par fluidite.Fluidity
        self.guard, self.rested = threading.Lock(), False
        self.remote = None             # v0.48.0 : petite IA d'un appareil du mini-datacenter, quand le chat occupe le PC
        self.power = None              # v0.68.0 : « Configuration », branchée par le serveur
        self.short = False             # v0.75.1 : mémoire vive presque pleine, le travail de fond attend (``protection``)
        self.index = None              # v0.75.1 : index de la mémoire, qui passe avant les autres travaux de fond (``sens``)
        self.hands = lambda light: 0   # v0.63.0 : appareils libres pour ce genre de texte, branché par le mini-datacenter

    @property
    def halted(self):
        """« Tout arrêter » : rien ne part tout seul avant « Reprendre »."""
        return self.power is not None and self.power.paused

    LOW = "En attente : il reste peu de mémoire vive. Atlas reprend tout seul quand la place revient"
    AFTER = "En attente : l'index de la mémoire se termine d'abord"

    def yields(self, job=None):
        """Pourquoi ce travail de fond doit attendre, ou "". Le chat, l'agent et un examen lancé par la personne n'attendent jamais ici."""
        if job is not None and not (getattr(job, "patient", False) or getattr(job, "KIND", "")):
            return ""
        return self.LOW if self.short else self.AFTER if self.index is not None and job is not self.index and self.index.busy(getattr(job, "WITHOUT_INDEX", False)) else ""

    def pace(self, job, seconds):
        """Repos après un texte écrit par ce PC, pour respecter la puissance et l'intensité choisies."""
        if self.power is None:
            return
        begin, kind = time.monotonic(), getattr(job, "KIND", "")
        try:
            while time.monotonic() - begin < self.power.rest(seconds, kind):        # relu à chaque fois : un curseur bougé agit tout de suite
                job.pacing = True
                job.check()
                time.sleep(0.1)
        finally:
            job.pacing = False

    def interrupt(self, job=None):
        """Coupe la génération d'une tâche autonome ; sans effet sur une réponse du chat."""
        event = getattr(self.engine, "cancel_event", None)
        if event is not None and self.holder is not None and job in (None, self.holder):
            event.set()

    def rest(self, job):
        """La personne se sert du PC : coupe la génération de cette tâche de fond, jamais celle d'une autre ni une réponse du chat."""
        event = getattr(self.engine, "cancel_event", None)
        with self.guard:
            if event is not None and self.holder is job:
                self.rested = True
                event.set()

    def claim(self, timeout=30):
        """Demande venant de l'utilisateur. True si le verrou est obtenu ; à rendre avec ``lock.release()``."""
        if self.holder is None:
            # La réponse précédente part juste avant que son verrou soit rendu : un message envoyé aussitôt patiente un instant.
            return self.lock.acquire(timeout=1)
        self.wanted.set()
        try:
            self.interrupt()
            got = self.lock.acquire(timeout=timeout)
            if got and getattr(self.engine, "cancel_event", None) is not None:
                self.engine.cancel_event.clear()   # l'arrêt visait la tâche autonome, pas la réponse qui commence
            return got
        finally:
            self.wanted.clear()

    def lend(self, job):
        """Prête le moteur à une question que ``job`` pose par le chemin normal du chat (« Tableau de notes »). À rendre avec ``give``, puis ``lock.release()``."""
        if self.wanted.is_set() or not self.lock.acquire(timeout=1):
            return False
        with self.guard:
            if getattr(self.engine, "cancel_event", None) is not None:
                self.engine.cancel_event.clear()
            self.rested, job.cut, self.holder = False, False, job
        if self.wanted.is_set():               # la personne vient d'écrire : son arrêt a pu être effacé juste au-dessus
            self.interrupt(job)
        return True

    def give(self, job):
        """Fin du prêt. ``job.cut`` : la réponse a été coupée pour la personne, la question est à reposer."""
        with self.guard:
            job.cut, self.rested, self.holder = self.wanted.is_set() or self.rested, False, None

    def ask(self, job, system, user, predict=700, ctx_max=8192, model="auto", images=(), light=False, source="", here=False, raw=False):
        """Réponse JSON du modèle local, ou None après deux réponses illisibles. ``raw`` : le texte tel quel, sans format imposé. ``images`` : base64, pour un modèle qui voit.

        ``light`` : une petite IA y suffit. Un appareil du mini-datacenter, s'il est libre, le fait à la place du PC.
        ``source`` : texte lu, pour contrôler ce qu'un appareil en a retenu. ``here`` : ce PC commence tout de suite."""
        if light is True and not here and self.remote and model == "auto" and not images:
            data = self.afar(job, system, user, predict, True, source)
            if data is not None:
                return data
        failures = 0
        while failures < 2:
            job.check()
            calm = self.calm is not None and self.calm.waits(job)
            if hasattr(job, "resting"):
                job.resting = calm
            if calm or self.wanted.is_set() or not self.lock.acquire(timeout=1):
                data = self.afar(job, system, user, predict, light, source) if self.remote and model == "auto" and not images else None
                if data is not None:
                    return data
                time.sleep(1 if calm else 0.05)
                continue
            self.holder, begin = job, time.monotonic()
            try:
                job.check()
                name, ctx, _, _ = self.engine.resolve(model)
                room = max(600, (min(ctx, ctx_max) - predict) * 2 - len(system))   # environ deux caractères par token, par prudence
                text = self.engine.chat(name, [*([{"role": "system", "content": system}] if system else []), {"role": "user", "content": user[:room], **({"images": list(images)} if images else {})}],
                                        json_mode=not raw, num_ctx=min(ctx, ctx_max), num_predict=min(predict, max(128, ctx // 2)))
            except Stopped:
                raise
            except Exception:
                if self.wanted.is_set() or self.rested or job.cancel.is_set():
                    continue
                raise
            finally:
                with self.guard:
                    self.holder = None
                    interrupted, self.rested = self.wanted.is_set() or self.rested, False
                    if getattr(self.engine, "cancel_event", None) is not None:
                        self.engine.cancel_event.clear()
                self.lock.release()
            if interrupted or getattr(job, "cancel", None) is not None and job.cancel.is_set():
                continue                                          # réponse coupée par une pause ou un arrêt : on ne la garde pas
            self.pace(job, time.monotonic() - begin)
            data = text if raw else parse_object(text)
            if data is not None:
                return data
            failures += 1
        return None


    def afar(self, job, system, user, predict, light=False, source=""):
        """Texte écrit par un appareil relié, contrôlé ici avant de servir. None : aucun appareil libre, ou réponse refusée."""
        data = parse_object(self.remote(job, system, user, predict, light=light))
        if data is None or not source:
            return data
        from .parc.controle import check
        data, dropped = check(data, source)
        if dropped:
            self.told(f"{dropped} information{'s' if dropped > 1 else ''} d'un appareil retirée{'s' if dropped > 1 else ''} : introuvable{'s' if dropped > 1 else ''} dans la source." + ("" if data else " Ce PC refait ce texte."))
        return data

    told = staticmethod(lambda text: None)      # journal du mini-datacenter

    def spread(self, job, asks, alone):
        """v0.63.0 : plusieurs demandes à la fois, une par appareil libre, pendant que ce PC avance de son côté. Réponses dans l'ordre.

        ``alone(**demande)`` : comment ce PC fait une demande lui-même. Ce qu'un appareil refuse ou rate revient toujours au PC."""
        if len(asks) < 2 or not self.remote:
            return [alone(**a) for a in asks]
        todo, out, over = deque(enumerate(asks)), [None] * len(asks), threading.Event()

        class Far:
            message = getattr(job, "message", "")

            @staticmethod
            def check():
                job.check()
                if over.is_set():
                    raise Stopped()

        def far():
            while not over.is_set():
                try:
                    i, a = todo.pop()               # le PC prend au début, les appareils à la fin
                except IndexError:
                    return
                try:
                    out[i] = self.afar(Far, a["system"], a["user"], a.get("predict", 700), a.get("light") or False, a.get("source", ""))
                except Exception:
                    out[i] = None
                if out[i] is None:
                    todo.append((i, a))
                    return
        team = [threading.Thread(target=far, daemon=True) for _ in range(min(self.hands(asks[0].get("light")), len(asks) - 1))]
        for t in team:
            t.start()
        try:
            while True:
                try:
                    i, a = todo.popleft()
                except IndexError:
                    if any(t.is_alive() for t in team):
                        job.check()
                        time.sleep(0.05)
                        continue
                    if todo:                        # rendue par un appareil entre les deux lectures
                        continue
                    return out
                out[i] = alone(**a, here=bool(team))
        finally:
            over.set()


class Job:
    """Tâche autonome : réglages enregistrés, départs réguliers dans les horaires choisis, arrêt immédiat."""
    FILE = ""
    DEFAULT = {}
    ALWAYS_PATIENT = False         # vrai pour une lecture qui dure des heures, même lancée par la personne
    KIND = ""                      # apprentissage réglé dans « Configuration » : « web » ou « site »
    PACING = "Petite pause : Atlas respecte la puissance choisie dans « Configuration »"
    RESTING = "En attente : tu te sers du PC. Atlas reprend après 2 minutes sans souris ni clavier"

    def __init__(self, path, share):
        self.path = Path(path) / self.FILE
        self.share = share
        self.allowed = lambda: True            # branché par le serveur : faux en indépendance stricte
        self.lock = threading.RLock()
        self.closing, self.cancel = threading.Event(), threading.Event()
        self.resting = False                   # v0.57.0 : attend que la personne ne se serve plus du PC
        self.pacing = False                    # v0.68.0 : repos entre deux textes
        self.patient, self.scheduled = self.ALWAYS_PATIENT, False
        self.running, self.message = False, ""
        self.last_run, self.cursor = 0.0, 0
        self.config = json.loads(json.dumps(self.DEFAULT))
        if self.path.is_file():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                self.config = self.clean(raw)
                self.last_run, self.cursor = float(raw.get("last_run", 0)), int(raw.get("cursor", 0))
            except (OSError, ValueError, TypeError, AttributeError):
                pass
        self.thread = threading.Thread(target=self._scheduler, daemon=True)
        self.worker = None                     # séance en cours

    @property
    def message(self):
        return (self.share.yields(self) or self.RESTING) if self.running and self.resting else self.PACING if self.running and self.pacing else self._message

    @message.setter
    def message(self, text):
        self._message = text

    @staticmethod
    def clean(data):
        raise NotImplementedError

    def begin(self):
        """Départ régulier, appelé quand les conditions communes sont réunies. Renvoie False si rien n'est à faire."""
        raise NotImplementedError

    def _save(self):
        secure_write(self.path, json.dumps({**self.config, "last_run": self.last_run, "cursor": self.cursor}, ensure_ascii=False, indent=2).encode())

    def configure(self, data):
        with self.lock:
            new = self.clean({**self.config, **data})
            if new["enabled"] and not self.config["enabled"]:
                self.last_run = 0.0            # premier départ sans attendre
            self.config = new
            self._save()
        return self.status()

    def next_run(self):
        return self.last_run + self.config["every_hours"] * 3600 if self.config["enabled"] else 0

    def check(self):
        if self.cancel.is_set() or self.closing.is_set():
            raise Stopped()

    def ready(self):
        """À appeler avant un départ, sous ``self.lock``."""
        if self.running:
            raise ValueError("Une séance est déjà en cours.")
        if not self.allowed():
            raise ValueError("Mode indépendance stricte : cette fonction est coupée.")

    def launch(self, message, target, *args):
        self.last_run = time.time()
        self._save()
        self.cancel.clear()
        self.patient, self.resting = self.ALWAYS_PATIENT or self.scheduled, False
        self.running, self.message = True, message

        def run():
            try:
                target(*args)
            finally:
                with self.lock:
                    self.running, self.message = False, ""
        self.worker = threading.Thread(target=run, daemon=True)
        self.worker.start()

    def halt(self):
        self.cancel.set()
        self.share.interrupt(self)

    def close(self):
        self.closing.set()
        self.halt()
        for thread in (self.thread, self.worker):
            if thread and thread.is_alive():
                thread.join(timeout=5)         # la séance finit d'écrire avant la fermeture de la base

    def tick(self, now=None):
        now = now or time.time()
        if self.share.halted:
            return False
        with self.lock:
            c = self.config
            if (not c["enabled"] or self.running or now - self.last_run < c["every_hours"] * 3600
                    or not in_hours(c, time.localtime(now).tm_hour) or not self.allowed()):
                return False
            self.scheduled = True              # départ automatique : cette séance laissera la place à la personne
            try:
                return self.begin() is not False
            finally:
                self.scheduled = False

    def _scheduler(self):
        while not self.closing.wait(20):
            try:
                self.tick()
            except Exception as exc:
                self.message = str(exc)[:300]
