#!/usr/bin/env python3
"""Client léger du mini-datacenter d'Atlas (v0.48.0). Un seul fichier, sans dépendance : Python 3.7 ou plus récent suffit.

Il tourne sur Windows, Linux, macOS, Raspberry Pi, NAS (Python 3) et Android (application Termux).

- L'appareil appelle le PC, jamais l'inverse : aucun port n'est ouvert sur l'appareil.
- Tout passe en TLS. L'empreinte du certificat du PC, reçue avec l'invitation, est vérifiée avant d'envoyer quoi que ce soit.
- L'appareil ne reçoit que des données et des noms de tâches connues. Les seuls programmes qu'il télécharge sont ce client
  (depuis ton PC) et le moteur officiel llama.cpp, dont la version et l'empreinte sont écrites ci-dessous.
- Les limites choisies sur l'appareil l'emportent toujours sur celles du PC : cœurs, mémoire, batterie, chaleur, secteur.
"""
import argparse
import array
import hashlib
import hmac
import http.client
import json
import math
import os
import platform
import random
import queue
import re
import select
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import tarfile
import threading
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

VERSION = "1"
HOME = Path(os.environ.get("ATLAS_APPAREIL") or Path.home() / ".atlas-appareil")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
GIB = 1024 ** 3
WINDOWS, MAC = os.name == "nt", sys.platform == "darwin"
ANDROID = "ANDROID_ROOT" in os.environ or "com.termux" in os.environ.get("PREFIX", "")
MAX_ANSWER = 64 << 20

# Même version que le moteur d'Atlas sur le PC : le partage de calcul exige des versions identiques (un test le vérifie).
LLAMA = "b13638"
LLAMA_URL = "https://github.com/ggml-org/llama.cpp/releases/download/%s/llama-%s-bin-" % (LLAMA, LLAMA)
ENGINES = {}            # rempli plus bas : (système, puce) -> (archive, taille, empreinte SHA-256)


class Stop(Exception):
    """La tâche doit s'arrêter : ordre du PC, batterie, chaleur ou fermeture."""


# ====================================================================== matériel
def run(args, timeout=6):
    try:
        p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, timeout=timeout, creationflags=NO_WINDOW)
        return p.stdout.decode("utf-8", "replace") if p.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def text(path):
    try:
        with open(str(path), encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except OSError:
        return ""


def number(value, scale=1.0):
    try:
        return float(value) * scale
    except (TypeError, ValueError):
        return None


def machine():
    m = platform.machine().lower()
    return {"amd64": "x64", "x86_64": "x64", "aarch64": "arm64", "arm64": "arm64"}.get(m, "arm" if m.startswith("arm") else "x86" if m in ("i386", "i586", "i686", "x86") else m or "inconnu")


def system():
    return "android" if ANDROID else "windows" if WINDOWS else "macos" if MAC else "linux"


def memory():
    """(RAM totale, RAM disponible) en Gio, ou (0, 0) si le système ne le dit pas."""
    if WINDOWS:
        import ctypes

        class Status(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ("total", "free", "a", "b", "c", "d", "e")]
        s = Status()
        s.length = ctypes.sizeof(s)
        return (s.total / GIB, s.free / GIB) if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)) else (0.0, 0.0)
    if MAC:
        total = number(run(["sysctl", "-n", "hw.memsize"])) or 0
        pages = {k: int(v) for k, v in re.findall(r"Pages (free|inactive|speculative|purgeable):\s+(\d+)", run(["vm_stat"]))}
        size = re.search(r"page size of (\d+)", run(["vm_stat"]))
        return total / GIB, sum(pages.values()) * int(size.group(1) if size else 4096) / GIB
    info = dict(re.findall(r"(\w+):\s+(\d+) kB", text("/proc/meminfo")))
    return int(info.get("MemTotal", 0)) / 1024 ** 2, int(info.get("MemAvailable", info.get("MemFree", 0))) / 1024 ** 2


def cpu_name():
    if WINDOWS:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
                return str(winreg.QueryValueEx(k, "ProcessorNameString")[0]).strip()
        except OSError:
            return platform.processor()
    if MAC:
        return run(["sysctl", "-n", "machdep.cpu.brand_string"]).strip() or platform.processor()
    if ANDROID:
        soc = " ".join(x for x in (run(["getprop", "ro.soc.manufacturer"]).strip(), run(["getprop", "ro.soc.model"]).strip()) if x)
        if soc:
            return soc
    cpu = text("/proc/cpuinfo")
    found = re.search(r"(?im)^(?:model name|hardware|cpu model)\s*:\s*(.+)$", cpu)
    return (found.group(1).strip() if found else "") or text("/proc/device-tree/model").strip("\0") or platform.machine()


def cpu_features():
    """Instructions utiles aux réseaux de neurones. Liste vide si le système ne les annonce pas."""
    flags = set(re.findall(r"\w+", " ".join(re.findall(r"(?im)^(?:flags|features)\s*:\s*(.+)$", text("/proc/cpuinfo"))[:1]).lower()))
    names = (("avx2", "AVX2"), ("avx512f", "AVX-512"), ("avx512_vnni", "VNNI"), ("amx_int8", "AMX"), ("asimd", "NEON"), ("neon", "NEON"), ("asimddp", "DOTPROD"), ("i8mm", "I8MM"), ("sve", "SVE"))
    return sorted({label for key, label in names if key in flags})


def model_name():
    if ANDROID:
        return " ".join(x for x in (run(["getprop", "ro.product.manufacturer"]).strip().capitalize(), run(["getprop", "ro.product.model"]).strip()) if x)
    return text("/proc/device-tree/model").strip("\0") or (run(["sysctl", "-n", "hw.model"]).strip() if MAC else "") or text("/sys/class/dmi/id/product_name")


def kind(battery=None):
    """Famille de l'appareil : sert à l'icône et, faute de mesure, à estimer les watts."""
    if ANDROID:
        size = re.search(r"(\d+)x(\d+)", run(["wm", "size"])) if shutil.which("wm") else None
        dense = number(run(["getprop", "ro.sf.lcd_density"]).strip())
        if size and dense:
            return "tablette" if min(int(size.group(1)), int(size.group(2))) * 160 / dense >= 600 else "telephone"
        return "tablette" if "tablet" in run(["getprop", "ro.build.characteristics"]) else "telephone"
    name = model_name().lower()
    if "raspberry" in name or (machine() in ("arm", "arm64") and not MAC and not WINDOWS and "server" not in name):
        return "mini"
    if Path("/etc.defaults/synoinfo.conf").exists() or "synology" in name:
        return "nas"
    if (battery or {}).get("present"):
        return "portable"
    return "serveur" if "server" in platform.release().lower() or "server" in name else "pc"


def nvidia():
    out = run(["nvidia-smi", "--query-gpu=name,memory.total,memory.free,utilization.gpu,temperature.gpu,power.draw", "--format=csv,noheader,nounits"])
    rows = []
    for line in out.splitlines():
        p = [x.strip() for x in line.rsplit(",", 5)]
        if len(p) == 6:
            rows.append({"name": p[0], "vendor": "nvidia", "vram": round((number(p[1]) or 0) / 1024, 1), "vram_free": round((number(p[2]) or 0) / 1024, 1), "load": number(p[3]), "temp": number(p[4]), "watts": number(p[5])})
    return rows


def other_gpus():
    """Cartes AMD, Intel, Apple, Adreno et Mali. Une valeur que le système ne donne pas reste vide."""
    rows = []
    if WINDOWS:
        try:
            import winreg
            root = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, root) as cls:
                for i in range(winreg.QueryInfoKey(cls)[0]):
                    sub = winreg.EnumKey(cls, i)
                    if not sub.isdigit():
                        continue
                    try:
                        with winreg.OpenKey(cls, sub) as k:
                            name, size = str(winreg.QueryValueEx(k, "DriverDesc")[0]), 0
                            try:
                                size = int(winreg.QueryValueEx(k, "HardwareInformation.qwMemorySize")[0])
                            except (OSError, TypeError, ValueError):
                                pass
                    except OSError:
                        continue
                    low = name.lower()
                    if "nvidia" not in low and not re.search(r"basic|remote|virtual|mirror", low):
                        rows.append({"name": name, "vendor": "amd" if re.search(r"amd|radeon", low) else "intel" if "intel" in low else "autre", "vram": round(size / GIB, 1)})
        except OSError:
            pass
        return rows
    if MAC:
        if machine() == "arm64":
            rows.append({"name": cpu_name() + " (GPU)", "vendor": "apple", "vram": 0, "unified": True})
        return rows
    if ANDROID:
        egl = (run(["getprop", "ro.hardware.egl"]) + " " + run(["getprop", "ro.hardware.vulkan"])).lower()
        if "adreno" in egl or Path("/dev/kgsl-3d0").exists():
            rows.append({"name": "Adreno", "vendor": "adreno", "vram": 0, "unified": True})
        elif "mali" in egl or Path("/dev/mali0").exists():
            rows.append({"name": "Mali", "vendor": "mali", "vram": 0, "unified": True})
        return rows
    for card in sorted(Path("/sys/class/drm").glob("card[0-9]*/device")):
        vendor = {"0x1002": "amd", "0x8086": "intel"}.get(text(card / "vendor"))
        if vendor:
            total = number(text(card / "mem_info_vram_total")) or 0
            used = number(text(card / "mem_info_vram_used")) or 0
            heat = [number(text(p), 0.001) for p in card.glob("hwmon/hwmon*/temp1_input")]
            power = [number(text(p), 1e-6) for p in list(card.glob("hwmon/hwmon*/power1_average")) + list(card.glob("hwmon/hwmon*/power1_input"))]
            rows.append({"name": "AMD Radeon" if vendor == "amd" else "Intel Graphics", "vendor": vendor, "vram": round(total / GIB, 1), "vram_free": round((total - used) / GIB, 1) if total else None,
                         "load": number(text(card / "gpu_busy_percent")), "temp": heat[0] if heat else None, "watts": power[0] if power else None})
    return rows


def npus():
    """Puces neuronales annoncées par le système. Atlas les signale, sans s'en servir pour l'instant."""
    if MAC and machine() == "arm64":
        return ["Neural Engine d'Apple"]
    if Path("/dev/accel/accel0").exists():
        return ["Accélérateur " + (text("/sys/class/accel/accel0/device/vendor") or "Linux")]
    if ANDROID and any(Path(p).exists() for p in ("/dev/adsprpc-smd", "/dev/fastrpc-cdsp", "/dev/vha0", "/dev/edgetpu-soc", "/dev/apusys")):
        return ["Puce neuronale du téléphone"]
    return []


def temperature():
    """Température du processeur en °C, ou None. Windows ne la donne pas sans droits d'administrateur."""
    values = []
    for zone in Path("/sys/class/thermal").glob("thermal_zone*") if Path("/sys/class/thermal").exists() else ():
        t = number(text(zone / "temp"))
        t = t / 1000 if t is not None and t > 200 else t
        if t is not None and 5 < t < 125 and not re.search(r"battery|charger|usb|skin", text(zone / "type").lower()):
            values.append(t)
    if not values:
        for p in Path("/sys/class/hwmon").glob("hwmon*/temp1_input") if Path("/sys/class/hwmon").exists() else ():
            t = number(text(p), 0.001)
            if t is not None and 5 < t < 125 and re.search(r"coretemp|k10temp|cpu|soc", text(p.parent / "name").lower()):
                values.append(t)
    return round(max(values), 1) if values else None


class Battery:
    """Batterie, relue au plus toutes les 20 secondes. ``present`` est faux sur un appareil qui n'en a pas."""

    def __init__(self):
        self.at, self.last = 0.0, {"present": False}

    def read(self):
        if time.monotonic() - self.at > 20 or not self.at:
            self.at, self.last = time.monotonic(), self._read()
        return self.last

    @staticmethod
    def _read():
        if ANDROID and shutil.which("termux-battery-status"):
            try:
                d = json.loads(run(["termux-battery-status"], 8) or "{}")
                if "percentage" in d:
                    return {"present": True, "percent": number(d["percentage"]), "plugged": str(d.get("plugged", "")).upper() not in ("", "UNPLUGGED"), "temp": number(d.get("temperature"))}
            except ValueError:
                pass
        if WINDOWS:
            import ctypes

            class Power(ctypes.Structure):
                _fields_ = [("ac", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("percent", ctypes.c_ubyte), ("saver", ctypes.c_ubyte), ("life", ctypes.c_ulong), ("full", ctypes.c_ulong)]
            p = Power()
            if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(p)) and not p.flag & 128 and p.percent <= 100:
                return {"present": True, "percent": float(p.percent), "plugged": p.ac == 1, "temp": None}
            return {"present": False}
        if MAC:
            out = run(["pmset", "-g", "batt"])
            m = re.search(r"(\d+)%", out)
            return {"present": True, "percent": float(m.group(1)), "plugged": "AC Power" in out, "temp": None} if m else {"present": False}
        for b in Path("/sys/class/power_supply").glob("*") if Path("/sys/class/power_supply").exists() else ():
            try:
                level = text(b / "capacity")
                if text(b / "type") != "Battery" or not level or text(b / "scope") == "Device":        # souris ou manette sans fil
                    continue
            except OSError:
                continue
            volts, amps, watts = number(text(b / "voltage_now"), 1e-6), number(text(b / "current_now"), 1e-6), number(text(b / "power_now"), 1e-6)
            out = text(b / "status") == "Discharging"
            return {"present": True, "percent": number(level), "plugged": not out, "temp": number(text(b / "temp"), 0.1),
                    "watts": round(abs(watts if watts is not None else volts * amps), 1) if out and (watts is not None or None not in (volts, amps)) else None}
        return {"present": False, **({"unknown": True} if ANDROID else {})}


class Meter:
    """Occupation du processeur entre deux lectures, et watts du processeur quand le noyau les donne."""

    def __init__(self):
        self.before, self.energy, self.battery = self.times(), self.joules(), Battery()

    @staticmethod
    def times():
        if WINDOWS:
            import ctypes
            a, b, c = ctypes.c_ulonglong(), ctypes.c_ulonglong(), ctypes.c_ulonglong()
            return (a.value, b.value + c.value) if ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(a), ctypes.byref(b), ctypes.byref(c)) else None
        first = text("/proc/stat").splitlines()[:1]
        v = [int(x) for x in first[0].split()[1:9]] if first else []
        return (v[3] + v[4], sum(v)) if len(v) > 4 else None

    @staticmethod
    def joules():
        v = number(text("/sys/class/powercap/intel-rapl:0/energy_uj"), 1e-6)
        return None if v is None else (time.monotonic(), v)

    def cpu(self):
        now = self.times()
        if now is None:
            try:
                return round(min(100.0, os.getloadavg()[0] * 100 / (os.cpu_count() or 1)), 1)
            except (OSError, AttributeError):
                return None
        old, self.before = self.before, now
        if not old or now[1] <= old[1]:
            return None
        return round(max(0.0, min(100.0, 100 - (now[0] - old[0]) * 100 / (now[1] - old[1]))), 1)

    def watts(self):
        now, old = self.joules(), self.energy
        self.energy = now
        if now and old and now[0] - old[0] > 0.5 and now[1] > old[1]:
            return round((now[1] - old[1]) / (now[0] - old[0]), 1)
        return None

    def read(self):
        total, free = memory()
        cards, battery, cpu = nvidia() + [g for g in other_gpus() if g.get("load") is not None or g.get("vram_free") is not None], self.battery.read(), self.watts()
        parts = [w for w in [cpu, *(g.get("watts") for g in cards)] if w]
        heat = temperature()
        return {"cpu": self.cpu(), "ram": round(total, 1), "ram_free": round(free, 1), "gpus": cards, "temp": heat, "battery": battery,
                "watts": battery.get("watts") or (round(sum(parts), 1) if parts else None), "disk_free": round(shutil.disk_usage(str(HOME.parent)).free / GIB, 1)}


def describe():
    total, _ = memory()
    cards = nvidia() + other_gpus()
    return {"client": VERSION, "system": system(), "release": platform.release()[:60], "machine": machine(), "model": model_name()[:80], "kind": kind(Battery().read()), "cpu": cpu_name()[:100], "cores": os.cpu_count() or 1,
            "features": cpu_features(), "ram": round(total, 1), "unified": bool(cards) and all(g.get("unified") for g in cards), "gpus": [{k: g.get(k) for k in ("name", "vendor", "vram", "unified")} for g in cards], "npus": npus(),
            "python": platform.python_version(), "numpy": numpy() is not None, "atelier": True, "engine": engine_archive() is not None, "engine_version": LLAMA, "engine_ready": engine_ready()}


# ====================================================================== petits réseaux de neurones
# Même calcul que dans static/telephone-calcul.js et que le compilateur ADL d'Atlas (couches embed_octets, aplatir, dense, activation).
_numpy = [False]


def numpy():
    if _numpy[0] is False:
        try:
            import numpy as np
            _numpy[0] = np
        except Exception:
            _numpy[0] = None
    return _numpy[0]


ACTIVATIONS = ("relu", "tanh", "silu")


def check_plan(plan):
    """Réseau dense : {"longueur", "dim", "couches": [n…], "f", "positions", "classes", "lr", "pas", "lot", "graine"}."""
    bounds = {"longueur": (1, 256), "dim": (1, 64), "positions": (1, 32), "classes": (2, 256), "pas": (1, 20000), "lot": (1, 1024)}
    for k, (low, high) in bounds.items():
        if not isinstance(plan.get(k), int) or not low <= plan[k] <= high:
            raise ValueError("Réseau demandé invalide : " + k)
    if plan.get("f") not in ACTIVATIONS or not isinstance(plan.get("couches"), list) or not 1 <= len(plan["couches"]) <= 6 or any(not isinstance(n, int) or not 1 <= n <= 1024 for n in plan["couches"]):
        raise ValueError("Réseau demandé invalide : couches")
    if not 1e-6 <= float(plan.get("lr", 0)) <= 1:
        raise ValueError("Réseau demandé invalide : lr")
    return plan


def shapes(plan):
    """[(nom, lignes, colonnes)] dans l'ordre des poids envoyés au PC, tous dans une seule liste."""
    out, size = [("e", 256, plan["dim"])], plan["longueur"] * plan["dim"]
    for i, n in enumerate([*plan["couches"], plan["positions"] * plan["classes"]]):
        out += [("w%d" % i, n, size), ("b%d" % i, n, 1)]
        size = n
    return out


def count(plan):
    return sum(a * b for _, a, b in shapes(plan))


def start_weights(plan):
    rng = random.Random(plan.get("graine", 0))
    out, out_cols = [], 1
    for name, rows, cols in shapes(plan):
        if name == "e":
            out += [rng.gauss(0, 1) for _ in range(rows * cols)]
        else:
            size = cols if name[0] == "w" else out_cols
            limit = 1 / math.sqrt(size)
            out += [rng.uniform(-limit, limit) for _ in range(rows * cols)]
        out_cols = cols
    return out


def train(plan, rows, steps=None, weights=None, check=lambda done: None, keep=None, torch=None):
    """Entraîne le réseau (Adam, entropie croisée) et rend (poids, perte moyenne des derniers pas, exemples traités).

    ``keep(pas faits, lire les poids)`` : appelé de temps en temps, pour qu'une autre machine puisse reprendre si celle-ci s'éteint."""
    check_plan(plan)
    steps = int(steps or plan["pas"])
    weights = list(weights) if weights is not None else start_weights(plan)
    if len(weights) != count(plan) or not rows:
        raise ValueError("Poids ou exemples incomplets.")
    if torch:
        try:
            return _train_torch(torch, plan, rows, steps, weights, check, keep)
        except RuntimeError:                    # mémoire de la carte pleine : le processeur prend la suite
            torch.cuda.empty_cache()
    return (_train_numpy if numpy() else _train_plain)(plan, rows, steps, weights, check, keep)


def _train_numpy(plan, rows, steps, weights, check, keep):
    np = numpy()
    L, D, P, C, f = plan["longueur"], plan["dim"], plan["positions"], plan["classes"], plan["f"]
    X, Y = np.array([r[0] for r in rows], dtype=np.int64), np.array([r[1] for r in rows], dtype=np.int64)
    params, at = [], 0
    flat = np.array(weights, dtype=np.float32)
    for name, a, b in shapes(plan):
        params.append(flat[at:at + a * b].reshape((a, b) if name[0] != "b" else (a,)).copy())
        at += a * b
    m, v = [np.zeros_like(p) for p in params], [np.zeros_like(p) for p in params]
    rng, batch, losses, lr = np.random.RandomState(plan.get("graine", 0) + 1), min(plan["lot"], len(rows)), [], float(plan["lr"])
    layers = len(plan["couches"])
    for step in range(1, steps + 1):
        if step % 10 == 1:
            check(step / steps)
            if keep and step > 1:
                keep(step - 1, lambda: np.concatenate([p.ravel() for p in params]).tolist())
        pick = rng.randint(0, len(rows), batch)
        x, y = X[pick], Y[pick]
        h = params[0][x].reshape(batch, L * D)
        kept = [h]
        for i in range(layers):
            z = h @ params[1 + 2 * i].T + params[2 + 2 * i]
            if f == "relu":
                h, d = np.maximum(z, 0), (z > 0).astype(np.float32)
            elif f == "tanh":
                h = np.tanh(z)
                d = 1 - h * h
            else:
                s = 1 / (1 + np.exp(-np.clip(z, -60, 60)))
                h = z * s
                d = s + z * s * (1 - s)
            kept += [d, h]
        out = (h @ params[-2].T + params[-1]).reshape(batch, P, C)
        out = out - out.max(-1, keepdims=True)
        p = np.exp(out)
        p /= p.sum(-1, keepdims=True)
        rowsi, cols = np.arange(batch)[:, None], np.arange(P)[None, :]
        losses.append(float(-np.log(np.maximum(p[rowsi, cols, y], 1e-12)).mean()))
        if not math.isfinite(losses[-1]):
            raise ValueError("Ce réseau diverge.")
        p[rowsi, cols, y] -= 1
        g = (p / (batch * P)).reshape(batch, P * C).astype(np.float32)
        grads = [None] * len(params)
        for i in range(layers, -1, -1):
            if i < layers:
                g = g * kept[1 + 2 * i]
            grads[1 + 2 * i], grads[2 + 2 * i] = g.T @ kept[2 * i], g.sum(0)
            g = g @ params[1 + 2 * i]
        grads[0] = np.zeros_like(params[0])
        np.add.at(grads[0], x, g.reshape(batch, L, D))
        for i, gr in enumerate(grads):
            m[i] = 0.9 * m[i] + 0.1 * gr
            v[i] = 0.999 * v[i] + 0.001 * gr * gr
            params[i] -= lr * (m[i] / (1 - 0.9 ** step)) / (np.sqrt(v[i] / (1 - 0.999 ** step)) + 1e-8)
    return np.concatenate([p.ravel() for p in params]).tolist(), sum(losses[-20:]) / len(losses[-20:]), steps * batch


def card_python():
    """Le Python des moteurs d'un Atlas installé, où se trouve PyTorch. None ailleurs, ou sans carte graphique NVIDIA ou AMD."""
    path = Path(__file__).resolve().parents[2] / ".venv_neural" / ("Scripts/python.exe" if WINDOWS else "bin/python") if len(Path(__file__).resolve().parents) > 2 else None
    return str(path) if path and path.is_file() and any(g["vendor"] in ("nvidia", "amd") for g in nvidia() + other_gpus()) else None


def cuda():
    """PyTorch, s'il voit une carte graphique avec assez de mémoire libre. None sinon."""
    try:
        import torch
        if torch.cuda.is_available():
            best = max(range(torch.cuda.device_count()), key=lambda i: torch.cuda.mem_get_info(i)[0])
            if torch.cuda.mem_get_info(best)[0] >= CARD_FREE * GIB:
                torch.cuda.set_device(best)
                return torch
    except Exception:
        pass
    return None


def _train_torch(torch, plan, rows, steps, weights, check, keep, device="cuda"):
    """Le même calcul sur la carte graphique."""
    F, P, C = torch.nn.functional, plan["positions"], plan["classes"]
    X, Y = (torch.tensor([r[k] for r in rows], dtype=torch.long, device=device) for k in (0, 1))
    flat, params, at = torch.tensor(weights, dtype=torch.float32, device=device), [], 0
    for name, a, b in shapes(plan):
        params.append(flat[at:at + a * b].reshape((a, b) if name[0] != "b" else (a,)).clone().requires_grad_())
        at += a * b
    read = lambda: torch.cat([p.detach().reshape(-1) for p in params]).tolist()
    act, optim = {"relu": F.relu, "tanh": torch.tanh, "silu": F.silu}[plan["f"]], torch.optim.Adam(params, lr=float(plan["lr"]), eps=1e-8)
    rng, batch, losses = torch.Generator(device=device).manual_seed(plan.get("graine", 0) + 1), min(plan["lot"], len(rows)), []
    for step in range(1, steps + 1):
        if step % 10 == 1:
            if losses and not math.isfinite(float(losses[-1])):          # cette lecture attend aussi la fin du calcul : le temps mesuré est vrai
                raise ValueError("Ce réseau diverge.")
            check(step / steps)
            if keep and step > 1:
                keep(step - 1, read)
        pick = torch.randint(0, len(rows), (batch,), generator=rng, device=device)
        h = params[0][X[pick]].reshape(batch, -1)
        for i in range(len(plan["couches"])):
            h = act(F.linear(h, params[1 + 2 * i], params[2 + 2 * i]))
        loss = F.cross_entropy(F.linear(h, params[-2], params[-1]).reshape(-1, C), Y[pick].reshape(-1))
        optim.zero_grad(set_to_none=True)
        loss.backward()
        optim.step()
        losses = [*losses[-19:], loss.detach()]
    end = sum(float(x) for x in losses) / len(losses)
    if not math.isfinite(end):
        raise ValueError("Ce réseau diverge.")
    return read(), end, steps * batch


def _act(f, z):
    if f == "relu":
        return (z, 1.0) if z > 0 else (0.0, 0.0)
    if f == "tanh":
        h = math.tanh(z)
        return h, 1 - h * h
    s = 1 / (1 + math.exp(-max(-60.0, min(60.0, z))))
    return z * s, s + z * s * (1 - s)


def _split(plan, weights):
    out, at = [], 0
    for name, a, b in shapes(plan):
        block = [weights[at + i * b:at + (i + 1) * b] for i in range(a)]
        out.append([r[0] for r in block] if name[0] == "b" else block)
        at += a * b
    return out


def _forward(plan, params, x, keep=False):
    """Passage d'un exemple, en Python seul. ``keep`` garde ce qu'il faut pour le retour."""
    h = [w for byte in x for w in params[0][byte]]
    trace = [h]
    last = len(plan["couches"])
    for i in range(last + 1):
        z = [sum(map(float.__mul__, row, h)) + b for row, b in zip(params[1 + 2 * i], params[2 + 2 * i])]
        if i == last:
            return z, trace
        pairs = [_act(plan["f"], q) for q in z]
        h = [a for a, _ in pairs]
        if keep:
            trace += [[d for _, d in pairs], h]
    return z, trace


def _train_plain(plan, rows, steps, weights, check, keep):
    """Sans numpy : lent mais sans rien à installer, pour les vieux appareils."""
    params = _split(plan, [float(w) for w in weights])
    P, C, D, layers, lr = plan["positions"], plan["classes"], plan["dim"], len(plan["couches"]), float(plan["lr"])
    flat = lambda ps: [x for p in ps for r in p for x in (r if isinstance(r, list) else [r])]
    m, v = [0.0] * len(weights), [0.0] * len(weights)
    rng, batch, losses = random.Random(plan.get("graine", 0) + 1), min(plan["lot"], len(rows)), []
    for step in range(1, steps + 1):
        check(step / steps)
        if keep and step > 1:
            keep(step - 1, lambda: flat(params))
        grads = [[[0.0] * len(r) for r in p] if isinstance(p[0], list) else [0.0] * len(p) for p in params]
        loss = 0.0
        for _ in range(batch):
            x, y = rows[rng.randrange(len(rows))]
            out, trace = _forward(plan, params, x, True)
            g = []
            for p in range(P):
                part = out[p * C:(p + 1) * C]
                top = max(part)
                e = [math.exp(q - top) for q in part]
                s = sum(e)
                loss -= math.log(max(e[y[p]] / s, 1e-12))
                g += [(q / s - (1.0 if c == y[p] else 0.0)) / (batch * P) for c, q in enumerate(e)]
            for i in range(layers, -1, -1):
                if i < layers:
                    g = [a * b for a, b in zip(g, trace[1 + 2 * i])]
                h, W, GW, GB = trace[2 * i], params[1 + 2 * i], grads[1 + 2 * i], grads[2 + 2 * i]
                back = [0.0] * len(h)
                for j, gj in enumerate(g):
                    if gj:
                        GB[j] += gj
                        GW[j] = [a + gj * b for a, b in zip(GW[j], h)]
                        back = [a + gj * b for a, b in zip(back, W[j])]
                g = back
            for i, byte in enumerate(x):
                grads[0][byte] = [a + b for a, b in zip(grads[0][byte], g[i * D:(i + 1) * D])]
        losses.append(loss / (batch * P))
        if not math.isfinite(losses[-1]):
            raise ValueError("Ce réseau diverge.")
        now, c1, c2 = flat(params), 1 - 0.9 ** step, 1 - 0.999 ** step
        for i, g in enumerate(flat(grads)):
            if g or m[i]:
                m[i] = 0.9 * m[i] + 0.1 * g
                v[i] = 0.999 * v[i] + 0.001 * g * g
                now[i] -= lr * (m[i] / c1) / (math.sqrt(v[i] / c2) + 1e-8)
        params = _split(plan, now)
    return flat(params), sum(losses[-20:]) / len(losses[-20:]), steps * batch


def score(plan, weights, rows):
    """Part des exemples entièrement justes. Le PC s'en sert pour refaire lui-même la note d'un appareil."""
    if len(weights) != count(plan) or any(not math.isfinite(w) for w in weights):
        raise ValueError("Poids reçus invalides.")
    np = numpy()
    if np:
        at, params = 0, []
        for name, a, b in shapes(plan):
            params.append(np.array(weights[at:at + a * b], dtype=np.float32).reshape((a, b) if name[0] != "b" else (a,)))
            at += a * b
        h = params[0][np.array([r[0] for r in rows])].reshape(len(rows), -1)
        for i in range(len(plan["couches"])):
            z = h @ params[1 + 2 * i].T + params[2 + 2 * i]
            h = np.maximum(z, 0) if plan["f"] == "relu" else np.tanh(z) if plan["f"] == "tanh" else z / (1 + np.exp(-np.clip(z, -60, 60)))
        guess = (h @ params[-2].T + params[-1]).reshape(len(rows), plan["positions"], plan["classes"]).argmax(-1)
        return float((guess == np.array([r[1] for r in rows])).all(-1).mean())
    params, good, C = _split(plan, [float(w) for w in weights]), 0, plan["classes"]
    for x, y in rows:
        out, _ = _forward(plan, params, x)
        good += all(max(range(C), key=lambda c: out[p * C + c]) == y[p] for p in range(plan["positions"]))
    return good / len(rows)


class Keeper:
    """Point de reprise d'un entraînement, au plus toutes les 10 secondes, et moins souvent pour un grand réseau : il voyage sur le réseau."""
    PAUSE = 10

    def __init__(self, write):
        self.write, self.next = write, time.monotonic() + self.PAUSE

    def __call__(self, steps, read):
        if time.monotonic() < self.next:
            return
        weights = [round(w, 6) for w in read()]
        self.write({"pas": steps, "poids": weights})
        self.next = time.monotonic() + max(self.PAUSE, len(weights) / 10000)


def reseau(data, check=lambda done: None, keep=None, torch=None):
    """Tâche « reseau » : entraîne et rend les poids."""
    begin = time.perf_counter()
    weights, loss, done = train(data["plan"], data["exemples"], data.get("pas"), data.get("poids"), check, keep, torch)
    return {"poids": [round(w, 6) for w in weights], "perte": round(loss, 5), "exemples": done, "secondes": round(time.perf_counter() - begin, 2)}


# ====================================================================== mesures
def bench(threads, check=lambda done: None):
    """Trois mesures faites maintenant sur cet appareil : calcul sur tous les cœurs permis, mémoire, petit réseau de neurones."""
    block, totals, end = os.urandom(1 << 20), [0] * threads, time.perf_counter() + 1.5

    def work(i):
        while time.perf_counter() < end:
            hashlib.sha256(block).digest()           # hors du verrou de Python : tous les cœurs travaillent
            totals[i] += 1
    begin = time.perf_counter()
    team = [threading.Thread(target=work, args=(i,)) for i in range(threads)]
    for t in team:
        t.start()
    for t in team:
        t.join()
    sha = sum(totals) / (time.perf_counter() - begin)
    check(0.4)
    size = 64 << 20 if memory()[1] > 1 else 16 << 20
    source, best = bytearray(size), 0.0
    target = bytearray(size)
    for _ in range(5):
        begin = time.perf_counter()
        target[:] = source
        best = max(best, size / (time.perf_counter() - begin) / 1e9)
    del source, target
    check(0.6)
    plan = {"longueur": 8, "dim": 8, "couches": [64], "f": "relu", "positions": 3, "classes": 10, "lr": 0.003, "pas": 1, "lot": 64, "graine": 1}
    rows = [([(i * 7 + j * 13) % 256 for j in range(8)], [i % 10, i // 10 % 10, i // 100]) for i in range(256)]
    steps, begin = 2 if not numpy() else 100, time.perf_counter()
    _, _, done = train(plan, rows, steps)
    return {"sha": round(sha, 1), "memoire": round(best, 1), "reseau": round(done / (time.perf_counter() - begin)), "threads": threads, "numpy": numpy() is not None}


# ====================================================================== moteur llama.cpp
ENGINES.update({
    ("windows", "x64"): ("win-vulkan-x64.zip", 31158109, "3fcf65cb3fcf67e4d8f5aef195891af0b5f789bd2da34deddda16f36cd773b05"),
    ("windows", "arm64"): ("win-cpu-arm64.zip", 15588352, "a37e3b9df05caec71085e59698283aa54d7b49f259bb102e7d9a6fbad6ae1c5e"),
    ("linux", "x64"): ("ubuntu-vulkan-x64.tar.gz", 29499624, "e5cccb60b9e434a8a45cd838684c584ea2aa761d6d855e194241283645d9095d"),
    ("linux", "arm64"): ("ubuntu-arm64.tar.gz", 20244285, "1dac5aace75d467695e7ce18b34a3e49c1b9fe6c2900bff3f03841aefdc7098a"),
    ("macos", "arm64"): ("macos-arm64.tar.gz", 17904633, "39eb218b6bc096a6697427407d19c45969eb9e2f7eb4e1d1bb767f7807746c0a"),
    ("android", "arm64"): ("android-arm64.tar.gz", 88962291, "84f62c8d6ff7a8c3431c2d61f17a0556246de9184261fdda1d55b7770abb3dc9"),
})
# Petites IA pour les appareils : la plus grande qui tient. (nom, dépôt officiel, fichier, taille, empreinte, RAM libre conseillée en Gio, version)
MODELS = [
    ("qwen3-0.6b", "ggml-org/Qwen3-0.6B-GGUF", "Qwen3-0.6B-Q4_0.gguf", 428970080, "da2572f16c06133561ce56accaa822216f2391ef4d37fba427801cd6736417d4", 1.0, "afe8ad3577aa22500b3cd1c880f153b3b0e1cae8"),
    ("qwen3-1.7b", "ggml-org/Qwen3-1.7B-GGUF", "Qwen3-1.7B-Q4_K_M.gguf", 1282439264, "d2387ca2dbfee2ffabce7120d3770dadca0b293052bc2f0e138fdc940d9bc7b5", 2.2, "daeb8e2d528a760970442092f6bf1e55c3b659eb"),
    ("qwen3-4b", "Qwen/Qwen3-4B-GGUF", "Qwen3-4B-Q4_K_M.gguf", 2497280256, "7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5", 4.0, "bc640142c66e1fdd12af0bd68f40445458f3869b"),
    ("qwen3-8b", "Qwen/Qwen3-8B-GGUF", "Qwen3-8B-Q4_K_M.gguf", 5027783488, "d98cdcbd03e17ce47681435b5150e34c1417f50b5c0019dd560e4882c5745785", 7.0, "7c41481f57cb95916b40956ab2f0b139b296d974"),
]
CACHE = 12 << 30        # copie des morceaux d'IA déjà reçus du PC, pour ne pas les renvoyer à chaque chargement


def engine_archive():
    return ENGINES.get((system(), machine()))


def engine_folder():
    return HOME / ("moteur-" + LLAMA)


def program(name):
    exe = engine_folder() / (name + (".exe" if WINDOWS else ""))
    return exe if exe.is_file() else None


def engine_ready():
    return bool(program("ggml-rpc-server") and program("llama-server"))


def download(url, target, size, sha, check, label):
    """Télécharge un fichier dont la taille et l'empreinte sont connues d'avance. Reprend un téléchargement coupé."""
    part = target.with_name(target.name + ".part")
    target.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(str(target.parent)).free < size * 1.2 + (300 << 20):
        raise ValueError("Pas assez de place sur cet appareil pour " + label + ".")
    digest, got = hashlib.sha256(), 0
    if part.exists() and part.stat().st_size < size:
        with part.open("rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                digest.update(chunk)
                got += len(chunk)
    headers = {"User-Agent": "Atlas-IA"}
    if got:
        headers["Range"] = "bytes=%d-" % got
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:
        if got and r.status != 206:
            digest, got = hashlib.sha256(), 0
        with part.open("ab" if got else "wb") as out:
            while got <= size:
                chunk = r.read(1 << 18)
                if not chunk:
                    break
                got += len(chunk)
                digest.update(chunk)
                out.write(chunk)
                check(got / size)
    if got != size or digest.hexdigest() != sha:
        part.unlink()
        raise ValueError(label + " : fichier incomplet ou modifié, non utilisé.")
    os.replace(str(part), str(target))


def install_engine(check=lambda done: None):
    """Moteur officiel llama.cpp. N'extrait que des fichiers ordinaires, à plat, sous leur seul nom."""
    if engine_ready():
        return
    chosen = engine_archive()
    if not chosen:
        raise ValueError("llama.cpp ne publie pas de moteur pour cet appareil. Il peut faire les autres tâches.")
    name, size, sha = chosen
    work, archive = HOME / "moteur-nouveau", HOME / name
    download(LLAMA_URL + name, archive, size, sha, check, "le moteur llama.cpp")
    shutil.rmtree(str(work), ignore_errors=True)
    work.mkdir(parents=True)
    plain = lambda n: n.replace("\\", "/").rsplit("/", 1)[-1]
    if name.endswith(".zip"):
        with zipfile.ZipFile(str(archive)) as z:
            for info in z.infolist():
                if not info.is_dir() and plain(info.filename) not in ("", ".", ".."):
                    with z.open(info) as a, open(str(work / plain(info.filename)), "wb") as b:
                        shutil.copyfileobj(a, b)
    else:
        links = []
        with tarfile.open(str(archive)) as t:
            for m in t:
                n = plain(m.name)
                if m.isfile() and n not in ("", ".", ".."):
                    with t.extractfile(m) as a, open(str(work / n), "wb") as b:
                        shutil.copyfileobj(a, b)
                    os.chmod(str(work / n), 0o755)
                elif m.issym() and n not in ("", ".", "..") and plain(m.linkname) not in ("", ".", ".."):
                    links.append((n, plain(m.linkname)))
        for n, source in links:
            if not (work / n).exists():
                os.symlink(source, str(work / n))
    archive.unlink()
    shutil.rmtree(str(engine_folder()), ignore_errors=True)
    os.replace(str(work), str(engine_folder()))
    for old in HOME.glob("moteur-b*"):
        if old != engine_folder():
            shutil.rmtree(str(old), ignore_errors=True)
    if not engine_ready():
        raise ValueError("Moteur incomplet : le programme de partage est absent.")


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def tidy_cache():
    """Garde la copie des morceaux d'IA sous 12 Gio et sous le tiers de la place libre : les plus anciens partent d'abord."""
    files = sorted((f for f in (HOME / "cache").rglob("*") if f.is_file()), key=lambda f: f.stat().st_mtime) if (HOME / "cache").exists() else []
    total, room = sum(f.stat().st_size for f in files), min(CACHE, shutil.disk_usage(str(HOME)).free // 3)
    for f in files:
        if total <= room:
            return
        total -= f.stat().st_size
        f.unlink()


def keep_with_me(proc):
    """Un programme de llama.cpp ne doit pas survivre à ce client, même tué net. Windows le garantit ; ailleurs, le prochain départ fait le ménage."""
    if WINDOWS:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateJobObjectW.restype = k32.OpenProcess.restype = wintypes.HANDLE
        if not keep_with_me.job:
            keep_with_me.job = k32.CreateJobObjectW(None, None)
            limits = (ctypes.c_uint64 * 18)()                # JOBOBJECT_EXTENDED_LIMIT_INFORMATION : 144 octets en 64 bits
            limits[2] = 0x2000                               # LimitFlags = fermer les programmes avec le client
            k32.SetInformationJobObject(wintypes.HANDLE(keep_with_me.job), 9, ctypes.byref(limits), 144)
        k32.AssignProcessToJobObject(wintypes.HANDLE(keep_with_me.job), wintypes.HANDLE(int(proc._handle)))
        return
    with open(str(HOME / "programmes"), "a") as f:
        f.write("%d\n" % proc.pid)


keep_with_me.job = None


def sweep():
    """Arrête les programmes laissés par un client précédent, seulement s'ils viennent bien de notre dossier."""
    for pid in re.findall(r"\d+", text(HOME / "programmes")) if not WINDOWS else ():
        if str(engine_folder()) in run(["ps", "-p", pid, "-o", "args="]):
            try:
                os.kill(int(pid), 15)
            except OSError:
                pass
    if (HOME / "programmes").exists():
        (HOME / "programmes").unlink()


class Program:
    """Un programme de llama.cpp, sur 127.0.0.1 seulement, avec une priorité basse."""

    def __init__(self):
        self.proc, self.port, self.key, self.args = None, 0, "", None
        self.lock = threading.Lock()

    def alive(self):
        return bool(self.proc and self.proc.poll() is None)

    def start(self, name, args, env=None, wait=None):
        with self.lock:
            if self.alive() and self.args == (name, args):
                return self.port
            self._stop()
            exe = program(name)
            if not exe:
                raise ValueError("Moteur absent.")
            self.port = free_port()
            settings = dict(os.environ, GGML_RPC_NO_RDMA="1", LLAMA_CACHE=str(HOME / "cache"), **(env or {}))
            if ANDROID or system() == "linux":
                settings["LD_LIBRARY_PATH"] = str(engine_folder())
            flags = NO_WINDOW | (getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))
            command = [str(exe), *[a.replace("{port}", str(self.port)) for a in args]]
            if not WINDOWS and shutil.which("nice"):
                command = ["nice", "-n", "10", *command]
            with open(str(HOME / (name + ".log")), "wb") as log:
                self.proc = subprocess.Popen(command, stdout=log, stderr=log, stdin=subprocess.DEVNULL, cwd=str(engine_folder()), env=settings, creationflags=flags)
            self.args = (name, args)
            keep_with_me(self.proc)
            end = time.monotonic() + (wait or 30)
            while time.monotonic() < end:
                if not self.alive():
                    raise ValueError("Le moteur n'a pas démarré : " + text(HOME / (name + ".log"))[-200:])
                try:
                    socket.create_connection(("127.0.0.1", self.port), 1).close()
                    return self.port
                except OSError:
                    time.sleep(0.2)
            self._stop()
            raise ValueError("Le moteur met trop de temps à démarrer.")

    def _stop(self):
        p, self.proc, self.args = self.proc, None, None
        if p and p.poll() is None:
            p.terminate()
            try:
                p.wait(5)
            except subprocess.TimeoutExpired:
                p.kill()

    def stop(self):
        with self.lock:
            self._stop()


# ====================================================================== liaison avec le PC
def pipe(secure, plain):
    """Relie les deux prises jusqu'à la fermeture de l'une. Un seul fil : une prise TLS ne supporte pas deux fils à la fois."""
    for s in (secure, plain):
        s.setblocking(False)
        try:
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass
    waiting = {secure: bytearray(), plain: bytearray()}         # octets à écrire vers chaque prise
    other, limit = {secure: plain, plain: secure}, 4 << 20
    busy = (ssl.SSLWantReadError, ssl.SSLWantWriteError, BlockingIOError, InterruptedError)
    try:
        while True:
            moved = False
            for s in (secure, plain):
                if len(waiting[other[s]]) < limit:
                    try:
                        data = s.recv(1 << 18)
                        if not data:
                            for left in (secure, plain):        # vide ce qui reste avant de fermer
                                left.settimeout(5)
                                if left is not s and waiting[left]:
                                    left.sendall(bytes(waiting[left]))
                            return
                        waiting[other[s]] += data
                        moved = True
                    except busy:
                        pass
                if waiting[s]:
                    try:
                        sent = s.send(bytes(waiting[s][:1 << 17]) if s is secure else waiting[s])
                        del waiting[s][:sent]
                        moved = moved or sent > 0
                    except busy:
                        pass
            if not moved:
                read = [s for s in (secure, plain) if len(waiting[other[s]]) < limit]
                select.select(read, [s for s in (secure, plain) if waiting[s]], [], 30)
    except (OSError, ValueError):
        pass
    finally:
        for s in (secure, plain):
            try:
                s.close()
            except OSError:
                pass


class Link:
    """Appels au PC. L'empreinte du certificat est comparée avant d'envoyer le moindre secret."""

    def __init__(self, hosts, port, fingerprint, ident="", token=""):
        self.hosts, self.port, self.fingerprint, self.ident, self.token = list(hosts), int(port), fingerprint, ident, token

    def connect(self, timeout):
        error = None
        for host in list(self.hosts):
            try:
                raw = socket.create_connection((host, self.port), min(timeout, 8))
            except OSError as exc:
                error = exc
                continue
            raw.settimeout(timeout)
            raw.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE       # certificat créé par Atlas : c'est l'empreinte qui fait foi
            ctx.minimum_version = ssl.TLSVersion.TLSv1_2
            try:
                s = ctx.wrap_socket(raw)
            except OSError as exc:
                raw.close()
                error = exc
                continue
            if not hmac.compare_digest(hashlib.sha256(s.getpeercert(binary_form=True) or b"").hexdigest(), self.fingerprint):
                s.close()
                error = ConnectionError("Ce PC n'a pas l'empreinte attendue : rien ne lui a été envoyé.")
                continue
            if host != self.hosts[0]:                       # l'adresse qui répond passe en premier la prochaine fois
                self.hosts.remove(host)
                self.hosts.insert(0, host)
            return s
        raise error or OSError("Aucune adresse.")

    def headers(self):
        return {"X-Atlas-Id": self.ident, "Authorization": "Bearer " + self.token}

    def call(self, path, data=None, timeout=20, raw=None):
        s = self.connect(timeout)
        c = http.client.HTTPConnection("atlas")
        c.sock = s
        try:
            body = raw if raw is not None else json.dumps(data or {}).encode()
            c.request("POST", path, body, dict(self.headers(), **{"Content-Type": "application/octet-stream" if raw is not None else "application/json"}))
            r = c.getresponse()
            answer = r.read(MAX_ANSWER)
            if r.getheader("Content-Type", "").startswith("application/octet-stream"):
                return answer
            answer = json.loads(answer.decode())
            if r.status == 401:
                raise PermissionError(answer.get("error", "Appareil refusé."))
            if r.status != 200:
                raise ValueError(answer.get("error", "Refus du PC."))
            return answer
        finally:
            c.close()

    def tunnel(self):
        """Prise chiffrée laissée ouverte : le PC l'utilise quand il a besoin du moteur de cet appareil."""
        s = self.connect(20)
        head = "POST /tunnel HTTP/1.1\r\nHost: atlas\r\nContent-Length: 0\r\n" + "".join("%s: %s\r\n" % kv for kv in self.headers().items()) + "\r\n"
        s.sendall(head.encode())
        got = b""
        while not got.endswith(b"\r\n\r\n"):
            b = s.recv(1)
            if not b or len(got) > 2000:
                s.close()
                raise OSError("Tunnel refusé.")
            got += b
        if b" 200 " not in got.split(b"\r\n")[0]:
            s.close()
            raise OSError("Tunnel refusé.")
        s.settimeout(60)
        return s


def certificate(host, port, timeout=8):
    """Empreinte du certificat présenté à cette adresse. Rien n'est envoyé."""
    with socket.create_connection((host, port), timeout) as raw:
        raw.settimeout(timeout)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        with ctx.wrap_socket(raw) as s:
            return hashlib.sha256(s.getpeercert(binary_form=True) or b"").hexdigest()


def parse_invite(value):
    if re.match(r"\s*https?://", value):
        raise ValueError("C'est une adresse de page, pas une invitation. Copie la ligne qui commence par « atlas: », sous « Un autre PC Windows ».")
    if re.match(r"\s*curl\b", value):
        raise ValueError("Cette ligne est pour Linux, Mac ou un Raspberry Pi. Entre deux PC Windows, copie celle qui commence par « atlas: ».")
    m = re.match(r"^atlas:([0-9.,]+):(\d{2,5}):(\d{8}):([0-9a-f]{64})$", re.sub(r"\s+", "", value))
    if not m:
        raise ValueError("Invitation illisible. Copie-la en entier depuis Atlas, « Mini-datacenter », « Ajouter un appareil ».")
    return m.group(1).split(","), int(m.group(2)), m.group(3), m.group(4)


def secure_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    os.replace(str(tmp), str(path))


# v0.63.0 : « puissance », la part de l'appareil prêtée au plus, en % ; « libre », seulement quand personne ne s'en sert.
LIMITS = {"coeurs": 0, "ram": 0.0, "puissance": 0, "libre": False, "rythme": "", "secteur": False, "batterie": 30, "chaleur": 0, "taches": True, "ia": True, "partage": True}
# « rythme » : ce que fait l'appareil quand la personne s'en sert. "" : pas choisi, donc « malin ». « libre » reste écrit pour les clients plus anciens.
RHYTHMS = ("fond", "malin", "absent")
CARD_FREE = 1.5         # Gio libres sur la carte graphique avant d'y entraîner un réseau
QUIET = 120             # secondes sans souris ni clavier avant de considérer que personne ne se sert de l'appareil


def merge(remote, local):
    """La plus prudente des deux limites gagne, réglage par réglage. 0 veut dire « automatique »."""
    r, l = {**LIMITS, **{k: v for k, v in (remote or {}).items() if k in LIMITS}}, {**LIMITS, **{k: v for k, v in (local or {}).items() if k in LIMITS}}
    least = lambda a, b: min(x for x in (a, b) if x) if a or b else 0
    chosen = ["absent" if x["libre"] else x["rythme"] for x in (r, l) if x["libre"] or x["rythme"] in RHYTHMS]
    rhythm = max(chosen, key=RHYTHMS.index) if chosen else "malin"
    return {"rythme": rhythm, "coeurs": int(least(r["coeurs"], l["coeurs"])), "ram": float(least(r["ram"], l["ram"])), "puissance": int(least(r["puissance"], l["puissance"])), "libre": rhythm == "absent", "secteur": bool(r["secteur"] or l["secteur"]), "batterie": max(r["batterie"], l["batterie"] if "batterie" in (local or {}) else 0),
            "chaleur": least(r["chaleur"], l["chaleur"]), **{k: bool(r[k] and l[k]) for k in ("taches", "ia", "partage")}}


def cores_for(limits, cores=None):
    """Cœurs prêtés au plus. Sans réglage, la moitié : l'appareil reste utilisable."""
    cores = cores or os.cpu_count() or 1
    auto = max(1, round(cores * limits["puissance"] / 100)) if limits.get("puissance") else max(1, cores // 2 if cores > 2 else cores)
    return max(1, min(limits.get("coeurs") or auto, auto if limits.get("puissance") else cores, cores))


def idle_seconds():
    """Secondes depuis la dernière action à la souris ou au clavier. None quand le système ne le dit pas."""
    try:
        if WINDOWS:
            import ctypes

            class Info(ctypes.Structure):
                _fields_ = [("size", ctypes.c_uint32), ("time", ctypes.c_uint32)]
            info = Info(ctypes.sizeof(Info), 0)
            if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
                return None
            return ((ctypes.windll.kernel32.GetTickCount() - info.time) & 0xFFFFFFFF) / 1000
        if MAC:
            found = re.search(r'"HIDIdleTime"\s*=\s*(\d+)', run(["ioreg", "-c", "IOHIDSystem", "-d", "4"]))
            return int(found.group(1)) / 1e9 if found else None
    except (OSError, AttributeError, ValueError):
        pass
    return None


def paused(s, L):
    """Pourquoi une machine dans cet état, avec ces limites, ne doit pas calculer maintenant. Chaîne vide : elle peut."""
    b, heat = s.get("battery") or {}, s.get("temp")
    limit = L["chaleur"] or (70 if ANDROID else 90)
    if b.get("present"):
        if L["secteur"] and not b.get("plugged"):
            return "attend d'être branché"
        if not b.get("plugged") and (b.get("percent") or 0) < L["batterie"]:
            return "batterie trop basse"
        if (b.get("temp") or 0) >= 42:
            return "batterie trop chaude"
    elif L["secteur"] and b.get("unknown"):
        return "batterie inconnue : installe Termux:API"
    if heat and heat >= limit:
        return "trop chaud (%d °C)" % heat
    if any((g.get("temp") or 0) >= (L["chaleur"] or 88) for g in s.get("gpus") or ()):
        return "carte graphique trop chaude"
    if s.get("ram") and s.get("ram_free") is not None and s["ram_free"] < min(1.0, s["ram"] * 0.06):
        return "mémoire presque pleine"
    if L["libre"]:
        idle = idle_seconds()
        if idle is not None and idle < QUIET:
            return "attend que personne ne s'en serve"
    return ""


def gaming():
    """Vrai pendant un jeu en plein écran. Windows seulement ; ailleurs, l'occupation du processeur et le ralentissement suffisent."""
    if not WINDOWS:
        return False
    try:
        import ctypes
        state = ctypes.c_int()
        return ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state)) == 0 and state.value == 3
    except (OSError, AttributeError):
        return False


class Pace:
    """Allure d'un entraînement : la part du temps où il calcule vraiment.

    En « malin », elle baisse vite quand d'autres programmes ont besoin de la machine, et remonte doucement. Bouger la souris n'y change rien.
    Deux signes, valables pour toute marque : ce que les autres prennent au processeur, et un pas de calcul devenu bien plus lent."""
    BUSY, SLOW, LOW = 40, 1.6, 0.1

    def __init__(self):
        self.part, self.best, self.seen = 1.0, None, 0

    def fresh(self):
        """Un autre réseau commence : sa vitesse normale est à remesurer."""
        self.best, self.seen = None, 0

    def rest(self, worked, steps, others=0, game=False, rhythm="malin", cap=1.0):
        """Secondes de repos après ``worked`` secondes de calcul."""
        each, self.seen = worked / max(1, steps), self.seen + 1
        slow = self.best is not None and self.seen > 3 and each > self.best * self.SLOW
        if self.seen > 1:                                   # la première mesure compte la mise en route
            self.best = each if self.best is None else min(self.best * 1.002, each)
        if rhythm != "malin":
            self.part = 1.0
        elif game or others > self.BUSY or slow:
            self.part = max(self.LOW, self.part * 0.7)
        else:
            self.part = min(1.0, self.part + 0.02)
        part = min(self.part, cap)
        return min(20.0, worked * (1 - part) / part)


class Workshop:
    """Programme à part qui entraîne les réseaux. Il reste ouvert entre deux travaux, et rend toute sa mémoire après une minute sans rien faire."""
    IDLE = 60

    def __init__(self):
        self.proc, self.key, self.lines, self.used, self.lock = None, None, None, 0.0, threading.RLock()

    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def start(self, threads, python):
        key = (threads, python)
        if self.alive() and self.key == key:
            return
        self.stop()
        env = dict(os.environ, PYTHONUTF8="1", **{k: str(threads) for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")})
        command = [python or sys.executable, str(Path(__file__).resolve()), "atelier", *(["--carte"] if python else [])]
        if not WINDOWS and shutil.which("nice"):
            command = ["nice", "-n", "15", *command]
        self.proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env, creationflags=NO_WINDOW | getattr(subprocess, "IDLE_PRIORITY_CLASS", 0))
        self.key, self.lines = key, queue.Queue()
        if WINDOWS:
            keep_with_me(self.proc)                          # ailleurs, il s'arrête dès que son entrée se ferme

        def read(out, lines):
            for line in out:
                lines.put(line)
            lines.put(b"")
        threading.Thread(target=read, args=(self.proc.stdout, self.lines), daemon=True).start()

    def send(self, data):
        self.proc.stdin.write(json.dumps(data).encode() + b"\n")
        self.proc.stdin.flush()

    def run(self, data, threads, python, check, rest, keep):
        """Entraîne ce réseau. ``check`` peut lever une exception : le programme est alors arrêté net."""
        with self.lock:
            try:
                self.start(threads, python)
                self.send(data)
                while True:
                    try:
                        line = self.lines.get(timeout=0.5)
                    except queue.Empty:
                        check()
                        continue
                    if not line:
                        raise ValueError("Le calcul s'est arrêté tout seul.")
                    d = json.loads(line.decode())
                    if "point" in d:
                        keep(d["point"])
                    elif "fait" in d:
                        check(d["fait"])
                        self.send({"repos": rest(d)})
                    elif "erreur" in d:
                        self.used = time.monotonic()
                        raise ArithmeticError(d["erreur"])
                    else:
                        self.used = time.monotonic()
                        return d["resultat"]
            except ArithmeticError as exc:                   # ce réseau-là a échoué, le programme va bien
                raise ValueError(str(exc)) from None
            except BaseException:
                self.stop()
                raise

    def tidy(self):
        if self.alive() and self.lock.acquire(blocking=False):
            try:
                if time.monotonic() - self.used > self.IDLE:
                    self.stop()
            finally:
                self.lock.release()

    def stop(self):
        p, self.proc = self.proc, None
        if p:
            if p.poll() is None:
                p.kill()
            p.wait()
            for f in (p.stdin, p.stdout):
                try:
                    f.close()
                except OSError:
                    pass


def workshop(card=False):
    """Côté programme : un travail par ligne sur l'entrée. Entre deux tranches de calcul, il attend la réponse, qui dit combien se reposer."""
    out, sys.stdout = os.fdopen(os.dup(1), "wb"), sys.stderr
    torch, source = cuda() if card else None, sys.stdin.buffer

    def write(data):
        out.write(json.dumps(data).encode() + b"\n")
        out.flush()

    for line in iter(source.readline, b""):
        data = json.loads(line.decode())
        steps, mark = data.get("pas") or data["plan"]["pas"], [time.perf_counter(), time.process_time(), 0.0]

        def check(part):
            now = time.perf_counter()
            if now - mark[0] < 0.2:
                return
            write({"fait": part, "s": now - mark[0], "cpu": time.process_time() - mark[1], "pas": max(1, (part - mark[2]) * steps)})
            answer = source.readline()
            if not answer:
                os._exit(0)
            time.sleep(max(0.0, min(20.0, json.loads(answer.decode())["repos"])))
            mark[:] = [time.perf_counter(), time.process_time(), part]
        try:
            write({"resultat": dict(reseau(data, check, Keeper(lambda point: write({"point": point})), torch), carte=torch is not None)})
        except Exception as exc:
            write({"erreur": (str(exc) or type(exc).__name__)[:300]})
    return 0


class Client:
    def __init__(self, config):
        self.config = config
        self.link = Link(config["hosts"], config["port"], config["fingerprint"], config["id"], config["token"])
        self.meter, self.limits = Meter(), merge({}, config.get("limits"))
        self.share, self.brain = Program(), Program()
        self.workshop, self.pace, self.card, self.own, self.game = Workshop(), Pace(), None, 0.0, (0.0, False)
        self.task, self.cancelled, self.closing, self.progress = None, threading.Event(), threading.Event(), 0.0
        self.state, self.error, self.wanted, self.tunnels = {}, "", False, 0
        self.lock, self.awake = threading.RLock(), False
        self.saved = None                       # dernier point de reprise, pas encore envoyé au PC

    # ------------------------------------------------------------------ limites
    def threads(self):
        return cores_for(self.limits)

    def ram(self):
        """RAM prêtable maintenant, en Gio : la part choisie de la RAM libre. Sans réglage, la moitié sur un téléphone et 70 % ailleurs."""
        _, free = memory()
        room = free * (min(0.9, self.limits["puissance"] / 100) if self.limits["puissance"] else 0.5 if ANDROID else 0.7)
        return round(max(0.0, min(room, self.limits["ram"] or room)), 1)

    def blocked(self):
        """Pourquoi l'appareil ne doit pas calculer maintenant, ou une chaîne vide."""
        why = paused(self.state, self.limits)
        if why:
            return why
        if not self.share.alive() and self.host_busy():
            return "son propre Atlas répond en ce moment"
        return ""

    def card_ready(self):
        """Le Python qui entraîne sur la carte graphique, si elle est là et assez libre."""
        if self.card is None:
            self.card = card_python() or ""
        free = [g["vram_free"] for g in self.state.get("gpus") or () if g.get("vram_free") is not None]
        return self.card if self.card and (self.workshop.alive() or not free or max(free) >= CARD_FREE) else ""

    def rest_between(self, d, card):
        """Repos après une tranche de calcul, selon ce que la personne a choisi et ce que font ses autres programmes."""
        now = time.monotonic()
        if now - self.game[0] > 2:
            self.game = (now, gaming())
        self.own += 0.2 * (min(100.0, 100 * d["cpu"] / max(0.01, d["s"]) / (os.cpu_count() or 1)) * self.pace.part - self.own)
        others = max(0.0, (self.state.get("cpu") or 0) - self.own)
        return self.pace.rest(d["s"], d["pas"], others, self.game[1], self.limits["rythme"], (self.limits["puissance"] or 100) / 100 if card else 1.0)

    def train(self, task):
        """Entraîne un petit réseau dans un programme à part. La carte graphique ne sert que si le PC le demande."""
        data, card = task["data"], self.card_ready() if (task["data"] or {}).get("carte") else ""
        check_plan(data["plan"])
        point = lambda p: setattr(self, "saved", dict(p, id=task["id"]))
        if getattr(sys, "frozen", False):
            return reseau(data, self.check, Keeper(point))
        self.pace.fresh()
        out = self.workshop.run(data, self.threads(), card, self.check, lambda d: self.rest_between(d, card), point)
        if card and not out.get("carte"):                    # PyTorch ne voit pas cette carte : inutile de la proposer encore
            self.card = ""
        return out

    def host_busy(self):
        """L'Atlas de ce PC répond à la personne : il l'écrit dans un petit fichier, rafraîchi tant que la réponse dure."""
        try:
            return self.config.get("fixe", False) and time.time() - (HOME / "occupe").stat().st_mtime < 5
        except OSError:
            return False

    def local(self):
        """Relit les limites et la date de fin choisies sur cet appareil : le curseur agit sans rien redémarrer."""
        fresh = load() or {}
        for k in ("limits", "fin", "ia_pc"):
            if k in fresh:
                self.config[k] = fresh[k]
        if self.config.get("fin") and time.time() > self.config["fin"]:       # invitation éphémère terminée
            say("Le temps choisi pour ce prêt est écoulé.")
            self.closing.set()

    def check(self, done=None):
        if done is not None:
            self.progress = round(done, 3)
        if self.cancelled.is_set() or self.closing.is_set() or not self.share.alive() and self.host_busy():
            raise Stop()

    # ------------------------------------------------------------------ battement
    def report(self):
        self.local()
        self.state = self.meter.read()
        why = self.blocked()
        if why:
            if self.task:
                self.cancelled.set()
            self.share.stop()
            self.brain.stop()
        with self.lock:
            return {**self.state, "blocked": why, "threads": self.threads(), "lend": self.ram(), "task": self.task, "progress": self.progress if self.task else 0,
                    "share": self.share.alive(), "engine_ready": engine_ready(), "carte": bool(self.card_ready()), "allure": round(self.pace.part * 100) if self.task and self.workshop.alive() else None, "brain": self.brain_name if self.brain.alive() else "", "error": self.error, "local": self.config.get("limits") or {}, "ia_pc": self.config.get("ia_pc") or {}}

    brain_name, refused, described = "", False, False

    def beat(self):
        """Donne des nouvelles au PC et applique sa réponse."""
        first = {} if self.described else {"info": describe()}         # v0.63.0 : carte ajoutée ou mémoire changée depuis la dernière fois
        saved, self.saved = self.saved, None
        d = self.link.call("/battement", dict(self.report(), **first, **({"reprise": saved} if saved else {})))
        self.described = True
        self.met(d)
        self.limits = merge(d.get("limits"), self.config.get("limits"))
        if self.task and d.get("cancel") == self.task:
            self.cancelled.set()
        self.serve(bool(d.get("share")) and self.limits["partage"] and not self.blocked())
        if d.get("hosts") and sorted(d["hosts"]) != sorted(self.config["hosts"]):       # le PC a changé d'adresse : gardé pour la prochaine fois
            self.link.hosts = [h for h in self.link.hosts if h in d["hosts"]] + [h for h in d["hosts"] if h not in self.link.hosts]
            self.config["hosts"] = list(self.link.hosts)
            save({**self.config, **(load() or {}), "hosts": self.config["hosts"]})     # Atlas a pu y noter d'autres choix entre-temps
        return d

    def met(self, d):
        """L'autre PC a répondu : cet Atlas le lit pour savoir quand prendre sa relève. « arret » : il a été arrêté exprès, personne ne le remplace."""
        if not self.config.get("fixe"):
            return
        try:
            (HOME / "vu").touch()
            if d.get("arret"):
                (HOME / "arret").touch()
            elif (HOME / "arret").exists():
                (HOME / "arret").unlink()
        except OSError:
            pass

    def beating(self):
        wait = 5
        while not self.closing.wait(wait):
            try:
                d = self.beat()
                self.workshop.tidy()
                wait = max(2, min(60, d.get("wait", 5)))
            except PermissionError:
                self.refused = True
                self.closing.set()
            except (OSError, ValueError, http.client.HTTPException):
                wait = 5

    # ------------------------------------------------------------------ partage de calcul (llama.cpp RPC)
    def serve(self, wanted):
        """Démarre ou arrête le programme de partage. Il n'écoute que sur cet appareil ; seul le PC l'atteint, par le tunnel."""
        self.wanted = wanted
        if not wanted:
            self.share.stop()
            return
        if not self.share.alive() and engine_ready():
            self.brain.stop()
            self.workshop.stop()
            try:
                tidy_cache()
                self.share.start("ggml-rpc-server", ["-H", "127.0.0.1", "-p", "{port}", "-t", str(self.threads()), "-c"])
                self.error = ""
            except (ValueError, OSError) as exc:
                self.error = str(exc)[:200]
        with self.lock:
            while self.tunnels < 3 and self.share.alive():
                self.tunnels += 1
                threading.Thread(target=self._tunnel, daemon=True).start()

    def _tunnel(self):
        opened = False
        try:
            while self.wanted and not self.closing.is_set():
                try:
                    s = self.link.tunnel()
                except (OSError, http.client.HTTPException):
                    if self.closing.wait(3):
                        return
                    continue
                try:
                    first = b"\0"
                    while first == b"\0":                  # le PC envoie un octet nul de temps en temps : la prise sert encore
                        first = s.recv(1)
                    if first != b"\1" or not self.share.alive():
                        s.close()
                        continue
                    with self.lock:
                        self.tunnels -= 1
                    opened = True
                    self.serve(self.wanted)                # une autre prise attend déjà la prochaine demande
                    pipe(s, socket.create_connection(("127.0.0.1", self.share.port), 5))
                    return
                except OSError:
                    s.close()
        finally:
            if not opened:
                with self.lock:
                    self.tunnels -= 1

    # ------------------------------------------------------------------ tâches
    def perform(self, task):
        data, name = task.get("data") or {}, task.get("kind")
        if name != "reseau":
            self.workshop.stop()                             # sa mémoire sert maintenant à autre chose
        if name == "vecteurs":
            return self.vectors(data)
        if name == "mesure":
            return dict(bench(self.threads(), self.check), reseau_pc=self.network())
        if name == "reseau":
            return self.train(task)
        if name == "moteur":
            install_engine(self.check)
            return {"ok": True}
        if name == "ia":
            return self.install_model(data)
        if name == "texte":
            return self.write(data)
        raise ValueError("Tâche inconnue de ce client.")

    def network(self):
        times = []
        for _ in range(8):
            s = self.link.connect(10)               # une seule liaison ouverte, puis des allers-retours
            try:
                c = http.client.HTTPConnection("atlas")
                c.sock = s
                for _ in range(4):
                    begin = time.perf_counter()
                    c.request("POST", "/echo", b"{}", dict(self.headers_json()))
                    c.getresponse().read()
                    times.append((time.perf_counter() - begin) * 1000)
                break
            finally:
                s.close()
        size = 4 << 20
        begin = time.perf_counter()
        self.link.call("/debit", raw=os.urandom(size), timeout=60)
        up = size * 8 / (time.perf_counter() - begin) / 1e6
        begin = time.perf_counter()
        got = len(self.link.call("/debit", raw=b"", timeout=60))
        return {"latence": round(sorted(times)[len(times) // 2], 2), "envoi": round(up, 1), "reception": round(got * 8 / (time.perf_counter() - begin) / 1e6, 1)}

    def headers_json(self):
        return dict(self.link.headers(), **{"Content-Type": "application/json"})

    def install_model(self, data):
        name = str(data.get("nom"))
        model = next((m for m in MODELS if m[0] == name), None)
        if not model:
            raise ValueError("Cette IA n'est pas proposée pour les appareils.")
        install_engine(self.check)
        target = HOME / "ia" / model[2]
        if not target.is_file():
            download("https://huggingface.co/%s/resolve/%s/%s" % (model[1], model[6], model[2]), target, model[3], model[4], self.check, "l'IA " + name)
        self.config["model"] = name
        save(self.config)
        return {"nom": name}

    def write(self, data):
        """Fait répondre la petite IA installée sur cet appareil, ou l'IA de l'Atlas de ce PC si le travail le demande."""
        if data.get("ia_pc"):
            return self.write_big(data)
        model = next((m for m in MODELS if m[0] == self.config.get("model")), None)
        target = HOME / "ia" / model[2] if model else None
        if not target or not target.is_file():
            raise ValueError("Aucune IA installée sur cet appareil.")
        if self.share.alive():
            raise ValueError("Cet appareil prête déjà sa mémoire à une IA répartie.")
        self.brain_name = model[0]
        key = hashlib.sha256(self.config["token"].encode() + b"ia").hexdigest()
        port = self.brain.start("llama-server", ["-m", str(target), "--host", "127.0.0.1", "--port", "{port}", "-c", "8192", "-np", "1", "-t", str(self.threads()), "--sleep-idle-seconds", "300"], {"LLAMA_API_KEY": key})
        opener, end = urllib.request.build_opener(urllib.request.ProxyHandler({})), time.monotonic() + 180
        ask = lambda path, body=None, wait=5: opener.open(urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), None if body is None else json.dumps(body).encode(), {"Content-Type": "application/json", "Authorization": "Bearer " + key}), timeout=wait)
        while True:
            self.check()
            try:
                ask("/health").close()
                break
            except OSError:
                if time.monotonic() > end or not self.brain.alive():
                    self.brain.stop()
                    raise ValueError("L'IA de cet appareil n'a pas pu se charger.")
                time.sleep(0.5)
        body = {"messages": [{"role": "system", "content": str(data.get("system", ""))}, {"role": "user", "content": str(data.get("user", ""))}], "max_tokens": max(16, min(4096, int(data.get("predict", 700)))), "stream": True,
                "temperature": 0.3, "chat_template_kwargs": {"enable_thinking": False}, **({"response_format": {"type": "json_object"}} if data.get("json") else {})}
        out, timing = [], {}
        with ask("/v1/chat/completions", body, 600) as r:
            for line in r:
                self.check()
                if line.startswith(b"data: {"):
                    d = json.loads(line[6:].decode())
                    timing = d.get("timings") or timing
                    for c in d.get("choices") or []:
                        out.append((c.get("delta") or {}).get("content") or "")
        return {"texte": "".join(out), "ia": model[0], "tokens": timing.get("predicted_n"), "vitesse": round(timing.get("predicted_per_second") or 0, 2), "lecture": round(timing.get("prompt_per_second") or 0, 2)}

    def vectors(self, data):
        """v0.82.0 : sens de quelques textes, par le même petit modèle que l'autre PC. Rien n'est gardé ici."""
        own, texts = self.config.get("ia_pc") or {}, data.get("textes")
        if not own.get("sens") or data.get("empreinte") not in own["sens"] or not re.match(r"^http://127\.0\.0\.1:\d+$", str(own.get("url"))):
            raise ValueError("Ce PC n'a pas le même modèle de sens.")
        if not isinstance(texts, list) or not 1 <= len(texts) <= 64 or not all(isinstance(t, str) for t in texts):
            raise ValueError("Textes invalides.")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        body = json.dumps({"model": str(data.get("modele")), "input": texts, "options": {"num_thread": self.threads()}}).encode()
        with opener.open(urllib.request.Request(own["url"] + "/api/embed", body, {"Content-Type": "application/json"}), timeout=300) as r:
            rows = json.loads(r.read().decode()).get("embeddings") or []
        return {"vecteurs": [[round(x, 6) for x in row] for row in rows]}

    def write_big(self, data):
        """v0.63.0 : l'IA principale d'un PC qui a son propre Atlas. Seul Ollama, sur ce PC, est appelé ; l'IA n'est jamais modifiée."""
        own = self.config.get("ia_pc") or {}
        if not own.get("nom") or not re.match(r"^http://127\.0\.0\.1:\d+$", str(own.get("url"))):
            raise ValueError("Ce PC n'a pas d'IA à prêter.")
        if self.share.alive():
            raise ValueError("Cet appareil prête déjà sa mémoire à une IA répartie.")
        body = {"model": own["nom"], "stream": True, "think": False, "messages": [{"role": "system", "content": str(data.get("system", ""))}, {"role": "user", "content": str(data.get("user", ""))}],
                "options": {"num_ctx": 8192, "num_predict": max(16, min(4096, int(data.get("predict", 700)))), "num_thread": self.threads(), "temperature": 0.3}, **({"format": "json"} if data.get("json") else {})}
        opener, out, last = urllib.request.build_opener(urllib.request.ProxyHandler({})), [], {}

        def ask(body):
            return opener.open(urllib.request.Request(own["url"] + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=300)
        try:
            r = ask(body)
        except urllib.error.HTTPError as exc:
            if exc.code != 400:
                raise ValueError("L'IA de ce PC a refusé.") from None
            body.pop("think")                               # une IA qui ne sait pas réfléchir refuse ce réglage
            r = ask(body)
        with r:                                             # fermer la prise arrête Ollama aussitôt
            for line in r:
                self.check()
                last = json.loads(line.decode())
                if last.get("error"):
                    raise ValueError(str(last["error"])[:200])
                out.append((last.get("message") or {}).get("content") or "")
        speed = lambda n, t: round((last.get(n) or 0) * 1e9 / last[t], 2) if last.get(t) else 0
        return {"texte": "".join(out), "ia": own["nom"], "tokens": last.get("eval_count"), "vitesse": speed("eval_count", "eval_duration"), "lecture": speed("prompt_eval_count", "prompt_eval_duration")}

    def rest(self, kind, seconds):
        """Une carte graphique ne se bride pas : après un texte, l'appareil se repose pour respecter la part choisie en moyenne."""
        part = self.limits["puissance"]
        return min(120, seconds * (100 - part) / part) if kind == "texte" and 0 < part < 100 else 0

    def work(self, task):
        begin = time.monotonic()
        with self.lock:
            self.task, self.progress, self.saved = task["id"], 0.0, None
            self.cancelled.clear()
        if ANDROID and not self.awake and shutil.which("termux-wake-lock"):
            self.awake = True
            run(["termux-wake-lock"])
        try:
            answer = {"id": task["id"], "result": self.perform(task)}
        except Stop:
            answer = {"id": task["id"], "stopped": self.blocked() or "arrêt demandé", "reprise": self.saved}
        except Exception as exc:
            answer = {"id": task["id"], "error": (str(exc) or type(exc).__name__)[:300]}
        finally:
            with self.lock:
                self.task = None
        for pause in (0, 2, 5, 10):
            if self.closing.wait(pause):
                return
            try:
                self.link.call("/resultat", answer, 60)
                self.closing.wait(self.rest(task.get("kind"), time.monotonic() - begin))
                return
            except PermissionError:
                self.refused = True
                self.closing.set()
            except (OSError, ValueError, http.client.HTTPException):
                continue

    def update(self, d):
        """Nouvelle version du client, prise sur le PC par la même liaison. L'ancienne est gardée à côté."""
        here = Path(__file__).resolve()
        raw = self.link.call("/client", timeout=60)
        if hashlib.sha256(raw).hexdigest() != d["client"]:
            raise ValueError("Mise à jour incomplète.")
        compile(raw, "appareil.py", "exec")
        shutil.copyfile(str(here), str(here) + ".ancien")
        secure_write(here, raw)
        self.close()
        say("Client mis à jour : redémarrage.")
        if WINDOWS:
            subprocess.Popen([sys.executable, str(here), "travailler"], creationflags=NO_WINDOW)
            os._exit(0)
        os.execv(sys.executable, [sys.executable, str(here), "travailler"])

    def run(self):
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))       # arrêt demandé par le système : le moteur s'arrête aussi
        say("Appareil « %s » au service d'Atlas. Ctrl+C pour arrêter." % self.config["name"])
        sweep()
        threading.Thread(target=self.beating, daemon=True).start()
        wait, mine, down, heard = 1, hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), False, None
        try:
            while not self.closing.is_set():
                try:
                    d = self.beat() if heard is None else {}
                    heard = heard or d
                    d = self.link.call("/tache", self.report(), 60)
                    wait = 1
                    self.met(d)
                    if down:
                        down = False
                        say("Atlas répond de nouveau.")
                    if d.get("client") and d["client"] != mine and not getattr(sys, "frozen", False) and not self.config.get("fixe"):
                        self.update(d)
                    if d.get("task"):
                        self.work(d["task"])
                    elif self.awake and shutil.which("termux-wake-unlock"):
                        self.awake = False
                        run(["termux-wake-unlock"])
                    if d.get("rest"):
                        self.closing.wait(min(60, d["rest"]))
                except PermissionError:
                    say("Atlas ne reconnaît plus cet appareil. Demande une nouvelle invitation.")
                    return 2
                except (OSError, ValueError, http.client.HTTPException) as exc:
                    if not down:
                        down = True
                        say("Atlas ne répond pas (%s). Nouvel essai automatique." % (str(exc)[:80] or type(exc).__name__))
                    self.closing.wait(wait + random.random())
                    wait = min(60, wait * 2)
        except KeyboardInterrupt:
            pass
        finally:
            self.close()
        return 2 if self.refused else 0

    def close(self):
        self.closing.set()
        self.wanted = False
        self.share.stop()
        self.brain.stop()
        self.workshop.stop()


# ====================================================================== commandes
def say(message):
    try:
        print(time.strftime("%H:%M:%S ") + message, flush=True)
    except (OSError, ValueError, AttributeError):        # pas de fenêtre
        pass


def save(config):
    secure_write(HOME / "appareil.json", json.dumps(config, ensure_ascii=False, indent=2).encode())


def load():
    try:
        return json.loads((HOME / "appareil.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def pair(invite, name=""):
    hosts, port, code, fingerprint = parse_invite(invite)
    link = Link(hosts, port, fingerprint)
    info = describe()
    name = " ".join((name or info["model"] or platform.node() or "Appareil").split())[:40]
    d = link.call("/relier", {"code": code, "name": name, "info": info})
    config = {"hosts": link.hosts, "port": port, "fingerprint": fingerprint, "id": d["id"], "token": d["token"], "name": name, "limits": (load() or {}).get("limits") or {}, "model": (load() or {}).get("model") or ""}
    save(config)
    say("Appareil relié à Atlas sous le nom « %s »." % name)
    return config


def autostart(on):
    """Démarrage avec l'appareil, sans droits d'administrateur. Rend le fichier concerné."""
    me, py = Path(__file__).resolve(), sys.executable
    if ANDROID:
        f, body = Path.home() / ".termux/boot/atlas-appareil", "#!/data/data/com.termux/files/usr/bin/sh\nexec \"%s\" \"%s\" travailler >/dev/null 2>&1\n" % (py, me)
    elif WINDOWS:
        quiet = Path(py).with_name("pythonw.exe")
        f = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Startup/Atlas appareil.vbs"
        body = 'CreateObject("WScript.Shell").Run """%s"" ""%s"" travailler", 0, False\r\n' % (quiet if quiet.exists() else py, me)
    elif MAC:
        f = Path.home() / "Library/LaunchAgents/fr.atlas.ia.appareil.plist"
        body = '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n<plist version="1.0"><dict><key>Label</key><string>fr.atlas.ia.appareil</string><key>ProgramArguments</key><array><string>%s</string><string>%s</string><string>travailler</string></array><key>RunAtLoad</key><true/></dict></plist>\n' % (py, me)
    else:
        f = Path.home() / ".config/systemd/user/atlas-appareil.service"
        body = "[Unit]\nDescription=Atlas : appareil du mini-datacenter\n[Service]\nExecStart=\"%s\" \"%s\" travailler\nRestart=on-failure\nRestartSec=20\n[Install]\nWantedBy=default.target\n" % (py, me)
    if on:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(body, encoding="utf-16" if WINDOWS else "utf-8")
        if ANDROID:
            f.chmod(0o700)
    elif f.exists():
        f.unlink()
    if system() == "linux":
        run(["systemctl", "--user", "enable" if on else "disable", "atlas-appareil.service"])
    return f


def main(argv=None):
    p = argparse.ArgumentParser(description="Atlas : prêter la puissance de cet appareil à ton mini-datacenter.")
    sub = p.add_subparsers(dest="command")
    a = sub.add_parser("relier", help="relier cet appareil avec l'invitation affichée par Atlas")
    a.add_argument("invitation")
    a.add_argument("--nom", default="")
    a.add_argument("--fixe", action="store_true", help=argparse.SUPPRESS)       # client livré avec Atlas : il est mis à jour avec lui
    a.add_argument("--sans-demarrer", action="store_true", help="relier sans commencer à travailler")
    sub.add_parser("travailler", help="commencer (choix par défaut)")
    sub.add_parser("etat", help="montrer ce que cet appareil sait faire")
    l = sub.add_parser("limites", help="limites de cet appareil, prioritaires sur celles d'Atlas")
    l.add_argument("--coeurs", type=int, help="0 : automatique")
    l.add_argument("--ram", type=float, help="Gio prêtés au plus, 0 : automatique")
    l.add_argument("--puissance", type=int, help="pour cent de l'appareil prêtés au plus, de 10 à 100, 0 : automatique")
    l.add_argument("--libre", choices=["oui", "non"], help="seulement quand personne ne s'en sert")
    l.add_argument("--rythme", choices=RHYTHMS, help="quand tu t'en sers : fond (ne ralentit pas), malin (s'adapte), absent (attend que tu partes)")
    l.add_argument("--secteur", choices=["oui", "non"], help="seulement pendant la charge")
    l.add_argument("--batterie", type=int, help="pour cent en dessous desquels l'appareil s'arrête")
    l.add_argument("--chaleur", type=int, help="°C à ne pas dépasser, 0 : automatique")
    d = sub.add_parser("demarrage", help="travailler dès que l'appareil s'allume")
    d.add_argument("choix", choices=["oui", "non"])
    sub.add_parser("retirer", help="tout effacer de cet appareil")
    c = sub.add_parser("calcul", help="utilisé par Atlas sur le PC : une tâche sur l'entrée, son résultat sur la sortie")
    c.add_argument("--reprise", default="", help=argparse.SUPPRESS)
    w = sub.add_parser("atelier", help=argparse.SUPPRESS)       # lancé par le client lui-même
    w.add_argument("--carte", action="store_true")
    args = p.parse_args(argv)
    if args.command == "atelier":
        return workshop(args.carte)
    if args.command == "relier":
        config = pair(args.invitation, args.nom)
        if args.fixe:
            config["fixe"] = True
            save(config)
        return 0 if args.sans_demarrer else Client(config).run()
    if args.command == "calcul":
        task = json.loads(sys.stdin.buffer.read().decode())
        data, cores = task.get("data") or {}, os.cpu_count() or 1
        out = bench(cores_for({"puissance": int(data.get("puissance") or 0)}, cores)) if task["kind"] == "mesure" else reseau(data, keep=Keeper(lambda point: secure_write(Path(args.reprise), json.dumps(point).encode())) if args.reprise else None)
        sys.stdout.write(json.dumps(out))
        return 0
    if args.command == "etat":
        print(json.dumps({**describe(), "mesures": Meter().read()}, ensure_ascii=False, indent=2))
        return 0
    config = load()
    if args.command == "retirer":
        autostart(False)
        shutil.rmtree(str(HOME), ignore_errors=True)
        say("Tout est effacé. Retire aussi cet appareil dans Atlas.")
        return 0
    if not config:
        raise ValueError("Cet appareil n'est pas encore relié. Dans Atlas : « Mini-datacenter », puis « Ajouter un appareil ».")
    if args.command == "limites":
        L = dict(config.get("limits") or {})
        L.update({k: v for k, v in (("puissance", args.puissance), ("coeurs", args.coeurs), ("ram", args.ram), ("batterie", args.batterie), ("chaleur", args.chaleur)) if v is not None})
        if args.secteur:
            L["secteur"] = args.secteur == "oui"
        if args.libre or args.rythme:
            L["rythme"] = args.rythme or ("absent" if args.libre == "oui" else "")
            L["libre"] = L["rythme"] == "absent"
        if L.get("puissance") and not 10 <= L["puissance"] <= 100:
            raise ValueError("Puissance : choisis entre 10 et 100, ou 0 pour automatique.")
        if any(isinstance(v, (int, float)) and not 0 <= v <= 4096 for v in L.values()):
            raise ValueError("Limite invalide.")
        config["limits"] = L
        save(config)
        say("Limites de cet appareil : " + json.dumps(merge({}, L), ensure_ascii=False))
        return 0
    if args.command == "demarrage":
        say(("Démarrage automatique : " if args.choix == "oui" else "Retiré : ") + str(autostart(args.choix == "oui")) + (" (il faut l'application Termux:Boot)" if ANDROID and args.choix == "oui" else ""))
        return 0
    return Client(config).run()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError) as exc:
        sys.exit("Atlas : " + str(exc))
