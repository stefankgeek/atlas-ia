"""Programme à part : charge la bibliothèque ngspice de KiCad, calcule, écrit le résultat en JSON.

    python ngspice.py <ngspice.dll> <circuit.cir> <durée>
Séparé d'Atlas, car ngspice peut s'arrêter brutalement sur un circuit impossible.
"""
import ctypes as c
import json
import os
import sys
import threading
from pathlib import Path

LOG = []


class Vector(c.Structure):
    _fields_ = [("name", c.c_char_p), ("type", c.c_int), ("flags", c.c_short), ("real", c.POINTER(c.c_double)), ("comp", c.c_void_p), ("length", c.c_int)]


TEXT = c.CFUNCTYPE(c.c_int, c.c_char_p, c.c_int, c.c_void_p)
EXIT = c.CFUNCTYPE(c.c_int, c.c_int, c.c_bool, c.c_bool, c.c_int, c.c_void_p)
DATA = c.CFUNCTYPE(c.c_int, c.c_void_p, c.c_int, c.c_int, c.c_void_p)
INIT = c.CFUNCTYPE(c.c_int, c.c_void_p, c.c_int, c.c_void_p)
BACK = c.CFUNCTYPE(c.c_int, c.c_bool, c.c_int, c.c_void_p)


def say(answer):
    sys.stdout.write("\n" + json.dumps(answer) + "\n")
    sys.stdout.flush()
    os._exit(0)                                     # ngspice garde des fils ouverts : sortie immédiate


def main(library, source, duration):
    if os.name == "nt":
        os.add_dll_directory(str(Path(library).parent))
    lib = c.CDLL(library)
    lib.ngGet_Vec_Info.restype = c.POINTER(Vector)
    lib.ngSpice_CurPlot.restype = c.c_char_p
    lib.ngSpice_AllVecs.restype = c.POINTER(c.c_char_p)
    keep = (TEXT(lambda text, *_: LOG.append((text or b"").decode("latin-1")) or 0), TEXT(lambda *_: 0),
            EXIT(lambda *_: say({"erreur": errors() or "ngspice s'est arrêté."}) or 0), DATA(lambda *_: 0), INIT(lambda *_: 0), BACK(lambda *_: 0))
    lib.ngSpice_Init(*keep, None)
    rows = Path(source).read_text(encoding="ascii").splitlines()
    lib.ngSpice_Circ((c.c_char_p * (len(rows) + 1))(*(r.encode() for r in rows), None))
    threading.Timer(120, lambda: say({"erreur": "Le calcul prend trop de temps."})).start()
    lib.ngSpice_Command(b"run")
    plot = lib.ngSpice_CurPlot()
    names, i, every = lib.ngSpice_AllVecs(plot), 0, {}
    while names[i]:
        info = lib.ngGet_Vec_Info(plot + b"." + names[i]).contents
        if info.real and info.length:
            every[names[i].decode().lower()] = info.real[:info.length]
        i += 1
    time = every.pop("time", [])
    if len(time) < 10 or time[-1] < duration * 0.98:
        say({"erreur": errors() or "Le calcul n'est pas allé au bout."})
    count = 800                                     # même pas de temps pour toutes les courbes
    grid = [time[-1] * k / (count - 1) for k in range(count)]
    out = {"temps": [round(t, 9) for t in grid], "tensions": {}, "courants": {}, "pics": {}}
    for name, values in every.items():
        kind = "courants" if "#branch" in name or "[" in name else "tensions"
        if kind == "tensions" and not name.startswith("n_"):
            continue
        if name.startswith("n_pic_"):                # un coup de tension dure quelques microsecondes : il se lit sur tous les points du calcul
            out["pics"][name] = max(abs(v) for t, v in zip(time, values) if t > time[-1] / 50)
            continue
        j, row = 0, []
        for t in grid:
            while j < len(time) - 2 and time[j + 1] < t:
                j += 1
            span = time[j + 1] - time[j]
            row.append(round(values[j] + (values[j + 1] - values[j]) * ((t - time[j]) / span if span else 0), 7))
        out[kind][name.replace("#branch", "")] = row
    say(out)


def errors():
    return " | ".join(x.replace("stderr ", "").strip()[:160] for x in LOG if any(w in x.lower() for w in ("error", "singular", "timestep", "unknown", "no such")))[:600]


if __name__ == "__main__":
    try:
        main(sys.argv[1], sys.argv[2], float(sys.argv[3]))
    except Exception as exc:
        say({"erreur": f"{type(exc).__name__} : {exc}"})
