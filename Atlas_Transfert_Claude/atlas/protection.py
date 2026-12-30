"""Protection du PC (v0.32.0) : coupe le travail d'Atlas quand la carte graphique ou le processeur chauffe trop, ou quand la mémoire vive manque.

Les capteurs ne sont lus que pendant qu'Atlas travaille. Une température illisible est annoncée comme telle, jamais devinée.
Cette couche n'est pilotée par aucune IA : seuls les réglages de la personne comptent.
"""
import ctypes
import glob
import sys
import threading
import time

from .installation import read, write

FILE = "protection.json"
DEFAULT = {"enabled": True, "gpu_c": 90, "cpu_c": 95, "ram_gb": 0.8}
RANGE = {"gpu_c": (60, 105), "cpu_c": (60, 105), "ram_gb": (0.3, 32)}
EVERY = 5               # secondes entre deux lectures
STRIKES = 3             # lectures de suite au-dessus de la limite avant d'agir : un pic d'une seconde ne coupe rien
EASE, MARGIN, TIMES = 2, 2.0, 3     # v0.75.1 : lectures avant la pause du travail de fond, Go à retrouver pour reprendre, pauses par heure avant de tout arrêter


def validate(data, base=DEFAULT):
    out = dict(base)
    if "enabled" in data:
        if not isinstance(data["enabled"], bool):
            raise ValueError("Réglage invalide.")
        out["enabled"] = data["enabled"]
    for key, (low, high) in RANGE.items():
        if key in data:
            try:
                value = float(data[key])
            except (TypeError, ValueError):
                raise ValueError("Écris un nombre.") from None
            if not low <= value <= high:
                raise ValueError(f"Choisis une valeur entre {low} et {high}.")
            out[key] = value
    return out


def load(path):
    try:
        return validate(read(path, FILE))
    except ValueError:
        return dict(DEFAULT)


# ---------------------------------------------------------------- températures des cartes
class AmdWindows:
    """Capteurs d'une carte AMD, lus par la bibliothèque du pilote (atiadlxx.dll, AMD Display Library). Lecture seule."""
    EDGE = 8                        # PMLOG_TEMPERATURE_EDGE (adl_defines.h)

    class Sensor(ctypes.Structure):
        _fields_ = [("supported", ctypes.c_int), ("value", ctypes.c_int)]

    def __init__(self):
        class Output(ctypes.Structure):
            _fields_ = [("size", ctypes.c_int), ("sensors", AmdWindows.Sensor * 256)]
        self.Output = Output
        self.dll = ctypes.WinDLL("atiadlxx.dll")
        self.memory = []            # le pilote demande un tampon et ne le rend pas : il doit rester vivant
        allocate = ctypes.WINFUNCTYPE(ctypes.c_void_p, ctypes.c_int)

        def give(size):
            self.memory.append(ctypes.create_string_buffer(size))
            return ctypes.addressof(self.memory[-1])
        self.allocate, self.context = allocate(give), ctypes.c_void_p()
        if self.dll.ADL2_Main_Control_Create(self.allocate, 1, ctypes.byref(self.context)) != 0:
            raise OSError("Pilote AMD muet.")

    def read(self):
        count, found = ctypes.c_int(), []
        if self.dll.ADL2_Adapter_NumberOfAdapters_Get(self.context, ctypes.byref(count)) != 0:
            return []
        for i in range(min(count.value, 32)):
            out = self.Output()
            out.size = ctypes.sizeof(out)
            if self.dll.ADL2_New_QueryPMLogData_Get(self.context, i, ctypes.byref(out)) == 0:
                s = out.sensors[self.EDGE]
                if s.supported and 0 < s.value < 130:
                    found.append(float(s.value))
        return [max(found)] if found else []        # une carte a une entrée par écran


def amd_linux():
    out = []
    for name in glob.glob("/sys/class/drm/card[0-9]*/device/hwmon/hwmon*/temp1_input"):
        try:
            with open(name, encoding="ascii") as f:
                out.append(int(f.read()) / 1000)
        except (OSError, ValueError):
            pass
    return out


class Sensors:
    def __init__(self):
        self.amd, self.failed = None, False

    def gpu(self):
        from .evolutive.sensors import _nvidia
        temps = [g["temperature_c"] for g in _nvidia() if g["temperature_c"]]
        if sys.platform != "win32":
            return max(temps + amd_linux(), default=None)
        if not self.failed:
            try:
                self.amd = self.amd or AmdWindows()
                temps += self.amd.read()
            except (OSError, AttributeError):
                self.failed = True          # pas de carte AMD, ou pilote trop ancien
        return max(temps, default=None)

    def read(self):
        from .evolutive.sensors import cpu_temperature
        from .resources import memory_info
        return {"gpu_c": self.gpu(), "cpu_c": cpu_temperature(), "ram_gb": round(memory_info()[1], 1) or None}


def before(path, kind):
    """v0.75.1 : coup d'œil avant un long travail. Deux mesures immédiates, sans réseau ni moteur : il prévient, il n'empêche rien."""
    import shutil
    from .resources import memory_info
    out, text = [], lambda x: f"{x:.1f}".replace(".", ",")
    try:
        ram, limit = memory_info()[1], load(path)["ram_gb"]
        if ram and ram < limit + (MARGIN if kind == "relecture" else 1):
            out.append(f"il ne reste que {text(ram)} Go de mémoire vive. Ferme un jeu ou un navigateur, " + ("ou choisis une IA plus légère" if kind == "relecture" else "ou attends un peu"))
    except (OSError, TypeError, ValueError):
        pass
    try:
        disk = shutil.disk_usage(path).free / 1e9
        if disk < (2 if kind == "index" else 0.5):
            out.append(f"il ne reste que {text(disk)} Go sur le disque des données d'Atlas")
    except OSError:
        pass
    return "Attention : " + " ; ".join(out) + ". Le travail démarre quand même, et Atlas le mettra en attente s'il le faut." if out else ""


class Protection:
    def __init__(self, state, sensors=None):
        self.state, self.path, self.sensors = state, state.path, sensors or Sensors()
        self.stop, self.strikes, self.alert, self.last = threading.Event(), 0, None, {}
        self.eased, self.after = [], 0.0       # pauses de la dernière heure ; heure de reprise possible
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def view(self):
        try:
            self.last = self.sensors.read()
        except Exception:
            self.last = {}
        return {"config": load(self.path), "now": {k: self.last.get(k) for k in RANGE}, "alert": self.alert}

    def configure(self, data):
        write(self.path, FILE, validate(data, load(self.path)))
        self.strikes = 0
        return self.view()

    @staticmethod
    def problem(config, now):
        """Phrase qui dit quelle limite est dépassée, ou « » ."""
        if now.get("gpu_c") and now["gpu_c"] >= config["gpu_c"]:
            return f"la carte graphique est à {now['gpu_c']:.0f} °C"
        if now.get("cpu_c") and now["cpu_c"] >= config["cpu_c"]:
            return f"le processeur est à {now['cpu_c']:.0f} °C"
        if now.get("ram_gb") and now["ram_gb"] <= config["ram_gb"]:
            return f"il ne reste que {now['ram_gb']:.1f} Go de mémoire vive".replace(".", ",")
        return ""

    def ease(self, config):
        """v0.75.1 : avant de tout arrêter, met en pause le seul travail de fond et rend la mémoire des IA. Faux s'il n'y a rien à mettre en pause."""
        from .arret import running
        s, now = self.state, time.monotonic()
        share = s.share
        jobs = [j for j in (s.explorer, s.sites, s.topics, s.teacher, s.exam, s.mistakes, s.reviewer, s.sense, s.pc_learner, s.lab) if j.running and (j.patient or j.KIND)]
        self.eased = [t for t in self.eased if now - t < 3600]
        if share.short or not jobs or len(self.eased) >= TIMES or not running(s):
            return False
        self.eased.append(now)
        self.after = now + 60 * 2 ** len(self.eased)       # 2, 4 puis 8 minutes : pas de va-et-vient sans fin
        share.short = True
        holder = share.holder
        if holder is not None and share.yields(holder):
            share.rest(holder)
            end = time.monotonic() + 3
            while share.holder is holder and time.monotonic() < end:
                time.sleep(0.05)
            if share.holder is holder:
                s.engine.abort_load()                # une IA qui se charge n'écoute pas la demande d'arrêt
        if s.chat_lock.acquire(timeout=8):           # une réponse du chat garde son IA
            try:
                s.engine.unload()
            finally:
                s.chat_lock.release()
        s.activity.say("memoire", f"Il ne reste que {self.last['ram_gb']:.1f} Go de mémoire vive : ".replace(".", ",") + "le travail de fond attend et l'IA rend sa place. Il reprendra tout seul.", repeat=2)
        return True

    def release(self, config):
        """La place est revenue : le travail de fond reprend seul, là où il en était."""
        if self.state.share.short and time.monotonic() >= self.after:
            free = self.sensors.read().get("ram_gb")
            if free is None or free >= config["ram_gb"] + MARGIN or not config["enabled"]:
                self.state.share.short = False
                self.state.activity.say("memoire", "La mémoire vive est revenue : le travail de fond reprend.", repeat=2)

    def quiet(self):
        """L'intelligence évolutive laisse aussi la place."""
        why = self.state.share.yields()
        if why:
            self.state.evolutive.give_way("l'index de la mémoire se termine d'abord" if why == self.state.share.AFTER else "peu de mémoire vive")

    def check(self):
        """Une lecture. Renvoie True si le travail vient d'être coupé."""
        from .arret import running, stop_all
        config = load(self.path)
        self.release(config)
        if not config["enabled"] or not running(self.state):
            self.strikes = 0
            return False
        self.last = self.sensors.read()
        why = self.problem(config, self.last)
        self.strikes = self.strikes + 1 if why else 0
        if self.strikes >= EASE and "mémoire vive" in why and self.last["ram_gb"] > config["ram_gb"] / 2 and self.ease(config):
            self.strikes = 0
            return False
        if self.strikes < STRIKES:
            return False
        self.strikes, self.state.share.short = 0, False
        stopped = stop_all(self.state)["stopped"]
        text = f"Atlas a tout arrêté pour protéger ton PC : {why}. Rien ne repart avant que tu appuies sur « Reprendre ». Limites : « Paramètres », puis « Protection du PC »."
        self.alert = {"at": time.time(), "text": text, "stopped": stopped}
        self.state.activity.say("erreur", text)
        return True

    def _loop(self):
        while not self.stop.wait(EVERY):
            try:
                self.quiet()
                self.check()
            except Exception as exc:
                print("Protection :", repr(exc), file=sys.stderr)

    def close(self):
        self.stop.set()
