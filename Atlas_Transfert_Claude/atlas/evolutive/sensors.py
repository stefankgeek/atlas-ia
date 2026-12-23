"""Hardware Discovery Engine : mesures réelles de la machine (psutil, nvidia-smi).

Une valeur absente vaut None et s'affiche « non mesurable » : rien n'est inventé.
"""
import os
import platform
import shutil
import subprocess
import time

try:
    import psutil
except ImportError:  # Guardian refusera de lancer les moteurs sans psutil.
    psutil = None

GIB = 1024 ** 3


def _nvidia():
    exe = shutil.which("nvidia-smi")
    if not exe:
        return []
    try:
        out = subprocess.run([exe, "--query-gpu=index,name,memory.total,memory.used,temperature.gpu,power.draw,utilization.gpu",
                              "--format=csv,noheader,nounits"], capture_output=True, text=True, errors="replace", timeout=5,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    gpus = []
    for line in out.strip().splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) != 7:
            continue

        def num(x):
            try:
                return float(x)
            except ValueError:
                return None
        gpus.append({"index": int(parts[0]), "name": parts[1], "vram_total_gib": (num(parts[2]) or 0) / 1024,
                     "vram_used_gib": (num(parts[3]) or 0) / 1024, "temperature_c": num(parts[4]),
                     "power_w": num(parts[5]), "utilization_pct": num(parts[6])})
    return gpus


def cpu_temperature():
    if not psutil or not hasattr(psutil, "sensors_temperatures"):
        return None
    try:
        temps = psutil.sensors_temperatures() or {}
    except Exception:
        return None
    values = [t.current for name, rows in temps.items() if name.lower() in ("coretemp", "k10temp", "cpu_thermal", "zenpower", "acpitz", "cpu-thermal")
              for t in rows if t.current]
    return max(values) if values else None


def snapshot(data_dir="."):
    snap = {"time": time.time(), "platform": platform.platform(), "machine": platform.machine(),
            "cpu_logical": os.cpu_count() or 1, "cpu_physical": None, "cpu_percent": None, "cpu_freq_mhz": None,
            "ram_total_gib": None, "ram_available_gib": None, "disk_total_gib": None, "disk_free_gib": None,
            "cpu_temperature_c": cpu_temperature(), "battery": None, "gpus": _nvidia(), "net": None,
            "psutil": psutil is not None}
    try:
        du = shutil.disk_usage(data_dir)
        snap["disk_total_gib"], snap["disk_free_gib"] = du.total / GIB, du.free / GIB
    except OSError:
        pass
    if psutil:
        snap["cpu_physical"] = psutil.cpu_count(logical=False)
        snap["cpu_percent"] = psutil.cpu_percent(interval=None)
        try:
            f = psutil.cpu_freq()
            snap["cpu_freq_mhz"] = f.current if f else None
        except Exception:
            pass
        vm = psutil.virtual_memory()
        snap["ram_total_gib"], snap["ram_available_gib"] = vm.total / GIB, vm.available / GIB
        try:
            b = psutil.sensors_battery()
            if b:
                snap["battery"] = {"percent": b.percent, "plugged": b.power_plugged}
        except Exception:
            pass
        try:
            n = psutil.net_io_counters()
            snap["net"] = {"sent_mib": n.bytes_sent / 1024 ** 2, "recv_mib": n.bytes_recv / 1024 ** 2}
        except Exception:
            pass
    return snap


def neural_capacity(ram_budget_gib, vram_budget_gib=0.0):
    """Capacité neuronale exploitable estimée à partir des budgets autorisés par Guardian.

    Entraînement fp32 + Adam ≈ 16 octets par paramètre, marge x2 pour les activations.
    Inférence fp32 = 4 octets, int8 = 1 octet. Ce sont des estimations, signalées comme telles.
    """
    budget = max(float(ram_budget_gib), float(vram_budget_gib or 0)) * GIB
    return {"budget_gib": round(budget / GIB, 2), "trainable_params": int(budget / 32),
            "inference_params_fp32": int(budget / 4), "inference_params_int8": int(budget / 1),
            "method": "estimation : 32 octets/paramètre à l'entraînement (fp32 + Adam + activations)"}
