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


class Protection:
    def __init__(self, state, sensors=None):
        self.state, self.path, self.sensors = state, state.path, sensors or Sensors()
        self.stop, self.strikes, self.alert, self.last = threading.Event(), 0, None, {}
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

    def check(self):
        """Une lecture. Renvoie True si le travail vient d'être coupé."""
        from .arret import running, stop_all
        config = load(self.path)
        if not config["enabled"] or not running(self.state):
            self.strikes = 0
            return False
        self.last = self.sensors.read()
        why = self.problem(config, self.last)
        self.strikes = self.strikes + 1 if why else 0
        if self.strikes < STRIKES:
            return False
        self.strikes = 0
        stopped = stop_all(self.state)["stopped"]
        text = f"Atlas a tout arrêté pour protéger ton PC : {why}. Rien ne repart avant que tu appuies sur « Reprendre ». Limites : « Paramètres », puis « Protection du PC »."
        self.alert = {"at": time.time(), "text": text, "stopped": stopped}
        self.state.activity.say("erreur", text)
        return True

    def _loop(self):
        while not self.stop.wait(EVERY):
            try:
                self.check()
            except Exception as exc:
                print("Protection :", repr(exc), file=sys.stderr)

    def close(self):
        self.stop.set()
