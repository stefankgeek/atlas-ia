"""Charge en direct de ce PC : processeur, carte graphique, mémoire vive et mémoire vidéo.

- Windows : mêmes compteurs que le Gestionnaire des tâches (PDH), valables pour AMD, NVIDIA et Intel.
- Linux : /proc/stat, sysfs pour AMD, nvidia-smi pour NVIDIA.

Lecture seule, sans dépendance. Une valeur non mesurable vaut None : rien n'est inventé.
"""
import ctypes
import glob
import os
import re
import threading
import time

from .resources import memory_info

GIB = 1024 ** 3
MIN_INTERVAL = 1.0     # plusieurs onglets ouverts partagent la même mesure
MAX_INTERVAL = 10.0    # au-delà, la moyenne ne dirait plus rien de la charge actuelle
FIRST_WAIT = 0.3
ENGINE_RE = re.compile(r"luid_0x([0-9a-f]+)_0x([0-9a-f]+)_phys_(\d+)_eng_(\d+)", re.I)
MEMORY_RE = re.compile(r"luid_0x([0-9a-f]+)_0x([0-9a-f]+)_phys_(\d+)", re.I)


def percent(used, total):
    return round(min(100.0, max(0.0, used * 100 / total)), 1) if total else None


# --- Processeur --------------------------------------------------------------------------------
def cpu_times():
    """(temps inactif, temps total) cumulés depuis le démarrage, ou None."""
    if os.name == "nt":
        idle, kernel, user = (ctypes.c_ulonglong() for _ in range(3))   # FILETIME : 64 bits
        if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
            return None
        return idle.value, kernel.value + user.value   # le temps noyau contient déjà l'inactivité
    try:
        with open("/proc/stat", encoding="ascii") as f:
            values = [int(x) for x in f.readline().split()[1:9]]
        return values[3] + values[4], sum(values)
    except (OSError, ValueError, IndexError):
        return None


def cpu_percent(before, after):
    if not before or not after or after[1] <= before[1]:
        return None
    total = after[1] - before[1]
    return percent(total - (after[0] - before[0]), total)


# --- Cartes graphiques sous Windows ------------------------------------------------------------
def group_engines(rows):
    """Occupation par carte : somme des programmes par moteur, puis moteur le plus chargé
    (règle du Gestionnaire des tâches ; le calcul des IA passe souvent par un moteur « Compute »)."""
    engines = {}
    for name, value in rows:
        m = ENGINE_RE.search(name)
        if m:
            key = (int(m[1], 16), int(m[2], 16)), (int(m[3]), int(m[4]))
            engines[key] = engines.get(key, 0.0) + value
    cards = {}
    for (luid, _), value in engines.items():
        cards[luid] = max(cards.get(luid, 0.0), value)
    return cards


def group_memory(rows):
    cards = {}
    for name, value in rows:
        m = MEMORY_RE.search(name)
        if m:
            luid = int(m[1], 16), int(m[2], 16)
            cards[luid] = cards.get(luid, 0.0) + value
    return cards


def dxgi_adapters():
    """Cartes physiques vues par Windows : identifiant (LUID), nom et mémoire dédiée totale."""
    class Guid(ctypes.Structure):
        _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]

    class Desc(ctypes.Structure):
        _fields_ = [("name", ctypes.c_wchar * 128), ("vendor", ctypes.c_uint32), ("device", ctypes.c_uint32),
                    ("subsys", ctypes.c_uint32), ("revision", ctypes.c_uint32), ("dedicated", ctypes.c_size_t),
                    ("dedicated_system", ctypes.c_size_t), ("shared", ctypes.c_size_t),
                    ("luid_low", ctypes.c_uint32), ("luid_high", ctypes.c_uint32), ("flags", ctypes.c_uint32)]

    def call(obj, slot, *types):
        table = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *types)(table[slot])

    # IID_IDXGIFactory1 {770aae78-f26f-4dba-a829-253c83d1b387}
    iid = Guid(0x770AAE78, 0xF26F, 0x4DBA, (ctypes.c_ubyte * 8)(0xA8, 0x29, 0x25, 0x3C, 0x83, 0xD1, 0xB3, 0x87))
    factory = ctypes.c_void_p()
    create = ctypes.WinDLL("dxgi").CreateDXGIFactory1
    create.argtypes, create.restype = [ctypes.c_void_p, ctypes.c_void_p], ctypes.c_long
    if create(ctypes.byref(iid), ctypes.byref(factory)) < 0:
        return []
    cards = []
    try:
        for index in range(16):
            adapter = ctypes.c_void_p()
            if call(factory, 12, ctypes.c_uint32, ctypes.c_void_p)(factory, index, ctypes.byref(adapter)) < 0:   # EnumAdapters1
                break
            try:
                desc = Desc()
                ok = call(adapter, 10, ctypes.c_void_p)(adapter, ctypes.byref(desc)) >= 0   # GetDesc1
                if ok and not desc.flags & 2:   # 2 = carte simulée par logiciel
                    cards.append({"luid": (desc.luid_high, desc.luid_low), "name": desc.name, "total": desc.dedicated})
            finally:
                call(adapter, 2)(adapter)   # Release
    finally:
        call(factory, 2)(factory)
    return cards


class WindowsGpu:
    def __init__(self):
        class Value(ctypes.Structure):
            _fields_ = [("status", ctypes.c_uint32), ("double", ctypes.c_double)]

        class Item(ctypes.Structure):
            _fields_ = [("name", ctypes.c_wchar_p), ("value", Value)]
        self.Item = Item
        self.pdh = ctypes.WinDLL("pdh")
        ptr, dword = ctypes.c_void_p, ctypes.c_uint32
        for name, args in (("PdhOpenQueryW", [ptr, ctypes.c_size_t, ptr]),
                           ("PdhAddEnglishCounterW", [ptr, ctypes.c_wchar_p, ctypes.c_size_t, ptr]),
                           ("PdhCollectQueryData", [ptr]),
                           ("PdhGetFormattedCounterArrayW", [ptr, dword, ptr, ptr, ptr])):
            f = getattr(self.pdh, name)
            f.argtypes, f.restype = args, dword
        self.query = ptr()
        if self.pdh.PdhOpenQueryW(None, 0, ctypes.byref(self.query)):
            raise OSError("Compteurs Windows indisponibles.")
        self.engine = self._add(r"\GPU Engine(*)\Utilization Percentage")
        self.memory = self._add(r"\GPU Adapter Memory(*)\Dedicated Usage")
        self.held = self._add(r"\GPU Process Memory(*)\Dedicated Usage")
        self.cards, self.cards_at, self.detail, self.wanted = [], None, None, 0      # v0.59.0 : détail par moteur et par programme, lu seulement si Atlas Neural Live regarde

    def _add(self, path):
        counter = ctypes.c_void_p()
        return None if self.pdh.PdhAddEnglishCounterW(self.query, path, 0, ctypes.byref(counter)) else counter

    def _rows(self, counter):
        """[(instance, valeur)] ou None si le compteur ne répond pas."""
        if counter is None:
            return None
        double, more = 0x200 | 0x8000, 0x800007D2   # PDH_FMT_DOUBLE | NOCAP100, PDH_MORE_DATA
        size, count = ctypes.c_uint32(0), ctypes.c_uint32(0)
        for _ in range(4):   # la liste des programmes peut grandir entre les deux appels
            buffer = ctypes.create_string_buffer(size.value) if size.value else None
            code = self.pdh.PdhGetFormattedCounterArrayW(counter, double, ctypes.byref(size), ctypes.byref(count), buffer)
            if code == 0 and buffer is not None:
                items = ctypes.cast(buffer, ctypes.POINTER(self.Item))
                return [(items[i].name, items[i].value.double) for i in range(count.value) if items[i].value.status in (0, 1)]
            if code != more:
                return None
        return None

    def prime(self):
        self.pdh.PdhCollectQueryData(self.query)

    def read(self):
        self.prime()
        if self.cards_at is None or time.monotonic() - self.cards_at > 60:   # l'identifiant change si le pilote redémarre
            self.cards, self.cards_at = dxgi_adapters(), time.monotonic()
        engines, memory = self._rows(self.engine), self._rows(self.memory)
        loads = None if engines is None else group_engines(engines)
        used = {} if memory is None else group_memory(memory)
        self.detail = (self.cards, engines, self._rows(self.held)) if time.monotonic() < self.wanted else None
        return [card(c["name"], None if loads is None else loads.get(c["luid"], 0.0), used.get(c["luid"]), c["total"])
                for c in self.cards]


# --- Cartes graphiques sous Linux --------------------------------------------------------------
class LinuxGpu:
    def prime(self):
        pass

    def read(self):
        def number(path):
            try:
                with open(path, encoding="ascii") as f:
                    return int(f.read())
            except (OSError, ValueError):
                return None
        rows = []
        for device in sorted(glob.glob("/sys/class/drm/card[0-9]*/device")):
            total = number(device + "/mem_info_vram_total")   # publié par le pilote amdgpu seulement
            if total:
                rows.append(card("AMD Radeon", number(device + "/gpu_busy_percent"), number(device + "/mem_info_vram_used"), total))
        from .evolutive.sensors import _nvidia
        for g in _nvidia():
            rows.append(card(g["name"], g["utilization_pct"], g["vram_used_gib"] * GIB, g["vram_total_gib"] * GIB))
        return rows


def card(name, load, used, total):
    return {"name": name, "percent": None if load is None else percent(load, 100),
            "vram_used": None if used is None else round(used / GIB, 1), "vram_total": round(total / GIB, 1),
            "vram_percent": None if used is None else percent(used, total)}


class LoadMonitor:
    """Mesure à la demande : rien ne tourne quand l'interface ne regarde pas."""

    def detail(self):
        """(cartes, moteurs, mémoire par programme) de la dernière mesure, ou None. Demander ce détail le fait lire pendant 10 secondes."""
        if not isinstance(self.gpu, WindowsGpu):
            return None
        self.gpu.wanted = time.monotonic() + 10
        return self.gpu.detail

    def __init__(self):
        self.lock = threading.Lock()
        self.gpu = None
        self.gpu_failed = False
        self.before, self.at, self.last = None, None, None

    def _gpu(self, action):
        if self.gpu_failed:
            return []
        try:
            if self.gpu is None:
                self.gpu = WindowsGpu() if os.name == "nt" else LinuxGpu()
            return getattr(self.gpu, action)() or []
        except (OSError, AttributeError, ValueError):   # compteurs absents : le reste s'affiche quand même
            self.gpu_failed = True
            return []

    def card_space(self):
        """v0.71.0 : {"free": Go libres sur la plus grande carte, "holders": [(programme, Go)], "ram": pareil en mémoire vive}, ou None. Ollama ne voit pas ce que les autres
        programmes occupent sur une carte AMD ; Windows, si."""
        cards = self.read()["gpus"]
        if not cards or cards[0]["vram_used"] is None:
            return None
        holders, ram = {}, {}
        try:
            import psutil
            for p in psutil.process_iter(["name", "memory_info"]):
                if p.info["memory_info"]:
                    name = p.info["name"] or "?"
                    ram[name] = ram.get(name, 0) + p.info["memory_info"].rss / GIB
        except (ImportError, OSError):
            pass
        if isinstance(self.gpu, WindowsGpu):
            from .neural_live import systeme
            try:
                import psutil
                with self.lock:
                    rows = systeme.held(self.gpu._rows(self.gpu.held))
                for (_, pid), size in rows.items():
                    try:
                        name = psutil.Process(pid).name()
                    except psutil.Error:
                        name = "un programme protégé"
                    holders[name] = holders.get(name, 0) + size / GIB
            except (ImportError, OSError, AttributeError, ValueError, TypeError):
                holders = {}
        return {"free": max(0.0, cards[0]["vram_total"] - cards[0]["vram_used"]), "holders": sorted(holders.items(), key=lambda x: -x[1]),
                "ram": sorted(ram.items(), key=lambda x: -x[1])}

    def read(self):
        with self.lock:
            age = None if self.at is None else time.monotonic() - self.at
            if self.last and age < MIN_INTERVAL:
                return self.last
            if age is None or age > MAX_INTERVAL:
                self.before = cpu_times()
                self._gpu("prime")
                time.sleep(FIRST_WAIT)
            now = cpu_times()
            cpu, self.before = cpu_percent(self.before, now), now
            total, free = memory_info()
            gpus = sorted(self._gpu("read"), key=lambda g: -g["vram_total"])   # la carte principale d'abord
            self.at = time.monotonic()
            self.last = {"cpu": {"percent": cpu, "threads": os.cpu_count() or 1},
                         "ram": {"percent": percent(total - free, total), "used": round(total - free, 1), "total": total},
                         "gpus": gpus}
            return self.last
