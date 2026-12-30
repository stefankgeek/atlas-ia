"""Mesures du PC pour Atlas Neural Live : processus et threads d'Atlas, cœurs, moteurs de la carte graphique, disques, connexions.

Sous Windows, un seul appel système donne tous les processus et tous leurs threads, avec leur temps de calcul : quelques millisecondes,
contre une seconde en les interrogeant un par un. Ailleurs, psutil fait le même travail. Lecture seule. Une mesure absente vaut None.
"""
import ctypes
import os
import re
import struct
import time

try:
    import psutil
except ImportError:              # les cœurs, les disques et les connexions restent alors vides
    psutil = None

IDLE_WAIT = {5: "en attente", 2: "calcule"}
HEAD = struct.Struct("<II24x3qHHIQiIQ")      # SYSTEM_PROCESS_INFORMATION (64 bits), jusqu'à InheritedFromUniqueProcessId exclu
THREAD = struct.Struct("<3qIIQQQiiIIII")     # SYSTEM_THREAD_INFORMATION (64 bits)
ENGINE = re.compile(r"pid_(\d+)_luid_0x([0-9a-f]+)_0x([0-9a-f]+)_phys_(\d+)_eng_(\d+)_engtype_(.*)", re.I)
HELD = re.compile(r"pid_(\d+)_luid_0x([0-9a-f]+)_0x([0-9a-f]+)_phys_(\d+)", re.I)


class Processes:
    """``read(racine)`` : les processus de la famille d'Atlas, avec la part de processeur de chacun et de chaque thread depuis la lecture précédente."""

    def __init__(self):
        self.size, self.before, self.at = 1 << 20, {}, None
        self.query = None
        if os.name == "nt" and ctypes.sizeof(ctypes.c_void_p) == 8:
            self.query = ctypes.WinDLL("ntdll").NtQuerySystemInformation
            self.query.argtypes, self.query.restype = [ctypes.c_ulong, ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong)], ctypes.c_ulong

    def _windows(self):
        """{pid: (parent, nom, mémoire, créé, [(tid, temps, état)], octets lus et écrits, temps)}. Temps en secondes de calcul."""
        need = ctypes.c_ulong()
        for _ in range(5):
            buffer = ctypes.create_string_buffer(self.size)
            code = self.query(5, buffer, self.size, ctypes.byref(need))
            if code != 0xC0000004:                # STATUS_INFO_LENGTH_MISMATCH : la liste a grandi
                break
            self.size = need.value + (256 << 10)
        if code:
            return {}
        base, raw, out, at = ctypes.addressof(buffer), buffer, {}, 0
        view = memoryview(raw).cast("B")
        while True:
            step, count = struct.unpack_from("<II", view, at)
            created, user, kernel = struct.unpack_from("<3q", view, at + 32)
            length, _, _, name = struct.unpack_from("<HHIQ", view, at + 56)
            pid, parent = struct.unpack_from("<QQ", view, at + 80)
            working, = struct.unpack_from("<Q", view, at + 144)
            private, = struct.unpack_from("<Q", view, at + 200)
            read, write = struct.unpack_from("<2q", view, at + 232)
            begin = name - base
            text = bytes(view[begin:begin + length]).decode("utf-16-le", "replace") if name and 0 <= begin < self.size else ""
            out[pid] = (parent, text, working, private, created, at + 256, count, read + write, (user + kernel) / 1e7)
            if not step:
                break
            at += step
        self.view = view
        return out

    def _threads(self, at, count):
        rows = []
        for i in range(count):
            kernel, user = struct.unpack_from("<2q", self.view, at + 80 * i)
            tid, = struct.unpack_from("<Q", self.view, at + 80 * i + 48)
            state, = struct.unpack_from("<I", self.view, at + 80 * i + 68)
            rows.append((tid, (kernel + user) / 1e7, state))
        return rows

    def _others(self, root):
        out = {}
        try:
            top = psutil.Process(root)
            family = [top, *top.children(recursive=True)]
        except (psutil.Error, AttributeError):
            return out
        for p in family:
            try:
                with p.oneshot():
                    t, m = p.cpu_times(), p.memory_info()
                    try:
                        io = p.io_counters()
                        moved = io.read_bytes + io.write_bytes
                    except (psutil.Error, AttributeError):
                        moved = 0
                    out[p.pid] = (p.ppid(), p.name(), m.rss, m.rss, p.create_time(), [(x.id, x.user_time + x.system_time, 5) for x in p.threads()], None, moved, t.user + t.system)
            except psutil.Error:
                continue
        return out

    def read(self, root):
        """``root`` : le processus du serveur. Sa fenêtre (Atlas-IA.exe) et tout ce qu'elle a lancé en font partie."""
        everyone = self._windows() if self.query else self._others(root)
        now = time.monotonic()
        span, self.at = None if self.at is None or now - self.at < .05 else now - self.at, now       # trop court pour mesurer quoi que ce soit
        if root not in everyone:
            self.before = {}
            return []
        top = root
        # Remonte à la fenêtre d'Atlas : lanceur Python de l'environnement virtuel, puis Atlas-IA.exe.
        for _ in range(4):
            parent = everyone[top][0]
            if parent not in everyone or everyone[parent][4] > everyone[top][4] or not everyone[parent][1].lower().startswith(("python", "atlas-ia")):
                break
            top = parent
        children = {}
        for pid, p in everyone.items():
            if p[0] in everyone and p[0] != pid and everyone[p[0]][4] <= p[4]:      # un numéro réutilisé n'est pas un parent
                children.setdefault(p[0], []).append(pid)
        family, queue = [], [top]
        while queue:
            pid = queue.pop()
            family.append(pid)
            queue += children.get(pid, [])
        after, rows = {}, []
        for pid in family:
            parent, name, working, private, created, where, count, moved, spent = everyone[pid]
            threads = where if count is None else self._threads(where, count)
            share = lambda key, value: None if span is None or key not in self.before else min(1.0, max(0.0, (value - self.before[key]) / span))
            total = None if span is None or pid not in self.before else max(0.0, (spent - self.before[pid][0]) / span)
            rate = None if span is None or pid not in self.before else max(0.0, (moved - self.before[pid][1]) / span)
            rows.append({"pid": pid, "parent": parent if pid != top else None, "name": name, "ram": working, "private": private, "created": created, "cpu": total, "io": rate,
                         "threads": [{"tid": t, "cpu": share((pid, t), s), "state": state} for t, s, state in threads]})
            after[pid] = (spent, moved)
            after.update({(pid, t): s for t, s, _ in threads})
        self.before = after
        self.view = None
        return rows


def cores(before):
    """(part occupée de chaque cœur logique, état à garder pour la prochaine lecture)."""
    if not psutil:
        return [], before
    now = psutil.cpu_times(percpu=True)
    out = []
    for i, t in enumerate(now):
        old = before[i] if before and i < len(before) else None
        total = sum(t[:3]) - sum(old[:3]) if old else 0            # utilisateur, système, inactif : les mêmes champs partout
        if os.name != "nt" and old:
            total = sum(t) - sum(old)
        out.append(None if total <= 0 else min(1.0, max(0.0, 1 - (t.idle - old.idle) / total)))
    return out, now


def engines(rows):
    """Compteur « GPU Engine » : occupation de chaque moteur de chaque carte, et part de chaque processus. {(carte, n): {"type", "load", "pids"}}."""
    out = {}
    for name, value in rows or []:
        m = ENGINE.search(name)
        if m:
            e = out.setdefault(((int(m[2], 16), int(m[3], 16)), int(m[5])), {"type": m[6].strip() or "autre", "load": 0.0, "pids": {}})
            e["load"] += value
            if value > 0:
                e["pids"][int(m[1])] = e["pids"].get(int(m[1]), 0.0) + value
    return out


def held(rows):
    """Compteur « GPU Process Memory » : mémoire vidéo occupée par processus. {(carte, pid): octets}."""
    out = {}
    for name, value in rows or []:
        m = HELD.search(name)
        if m and value > 0:
            key = ((int(m[2], 16), int(m[3], 16)), int(m[1]))
            out[key] = out.get(key, 0) + value
    return out


def disks():
    """Disques fixes : place, et octets lus ou écrits depuis le démarrage quand le système les compte."""
    if not psutil:
        return []
    out = []
    for p in psutil.disk_partitions(all=False):
        if "cdrom" in p.opts or not p.fstype or p.mountpoint.startswith(("/snap", "/boot", "/etc")):
            continue
        try:
            u = psutil.disk_usage(p.mountpoint)
        except OSError:                          # lecteur de cartes vide
            continue
        out.append({"id": p.mountpoint, "total": u.total, "used": u.used, "percent": u.percent})
    return out


def physical(places):
    """{lecteur: [disque physique]}, avec les noms des compteurs du système. Un lecteur dont le disque n'est pas connu est absent. Sans droit d'administrateur."""
    out = {}
    if os.name == "nt":
        kernel = ctypes.WinDLL("kernel32")
        kernel.CreateFileW.restype, kernel.CreateFileW.argtypes = ctypes.c_void_p, [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
        kernel.DeviceIoControl.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p]
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        for place in places:
            if not re.fullmatch(r"[A-Za-z]:\\?", place):
                continue
            handle = kernel.CreateFileW("\\\\.\\" + place[:2], 0, 3, None, 3, 0, None)
            if handle in (None, ctypes.c_void_p(-1).value):
                continue
            row, done = (ctypes.c_uint32 * 3)(), ctypes.c_uint32()
            if kernel.DeviceIoControl(handle, 0x2D1080, None, 0, row, 12, ctypes.byref(done), None) and row[0] == 7:       # IOCTL_STORAGE_GET_DEVICE_NUMBER ; 7 : disque
                out[place] = [f"PhysicalDrive{row[1]}"]
            kernel.CloseHandle(handle)
    elif psutil:
        for p in psutil.disk_partitions(all=False):
            if p.mountpoint in places and p.device.startswith("/dev/"):
                name = p.device.rsplit("/", 1)[1]
                out[p.mountpoint] = [re.sub(r"p\d+$", "", name) if re.search(r"\d(p\d+)?$", name) and name.startswith(("nvme", "mmcblk")) else re.sub(r"\d+$", "", name)]
    return out


def interfaces():
    """Cartes réseau actives : octets reçus et envoyés depuis le démarrage, vitesse en Mbit/s."""
    if not psutil:
        return {}
    up = {n: s.speed for n, s in psutil.net_if_stats().items() if s.isup}
    return {n: (c.bytes_recv, c.bytes_sent, up[n]) for n, c in psutil.net_io_counters(pernic=True).items() if n in up and c.bytes_recv + c.bytes_sent and "loopback" not in n.lower() and n != "lo"}


def connections(pids):
    """Connexions TCP des processus d'Atlas : [(pid, port local, adresse distante ou None si en écoute, port distant)]."""
    if not psutil:
        return []
    try:
        rows = psutil.net_connections(kind="tcp")
    except (psutil.Error, OSError):
        return []
    return [(c.pid, c.laddr.port, c.raddr.ip if c.raddr else None, c.raddr.port if c.raddr else 0) for c in rows if c.pid in pids and c.laddr and c.status in ("LISTEN", "ESTABLISHED")]
