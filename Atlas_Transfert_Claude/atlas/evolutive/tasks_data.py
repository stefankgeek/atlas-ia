"""Problèmes neuronaux vérifiables pour DNGE et ANRE (données générées, vérité exacte).

Chaque tâche a trois parties disjointes : entraînement, validation et test scellé. Le test
scellé n'est jamais utilisé pour entraîner ni pour sélectionner pendant la recherche : il sert
uniquement à la décision finale et aux tests de non-régression.
"""
import hashlib
import random


def _bucket(*key):
    """Répartition pseudo-aléatoire stable (0–99), indépendante de la structure des nombres."""
    return int(hashlib.sha256(repr(key).encode()).hexdigest()[:8], 16) % 100


def _pad(s, n):
    return list(s.encode("ascii").ljust(n, b" "))


def addition():
    rows = {"train": [], "valid": [], "sealed": []}
    for a in range(100):
        for b in range(100):
            x = _pad(f"{a}+{b}=", 8)
            y = [int(c) for c in f"{a + b:03d}"]
            k = _bucket("addition", a, b)
            if k < 20:
                rows["sealed"].append((x, y))
            elif k < 30:
                rows["valid"].append((x, y))
            else:
                rows["train"].append((x, y))
    return {"name": "addition", "titre": "Addition de deux nombres écrits en octets",
            "length": 8, "positions": 3, "classes": 10, **rows}


def parity():
    rows = {"train": [], "valid": [], "sealed": []}
    for i in range(1 << 12):
        bits = format(i, "012b")
        x = list(bits.encode())
        y = [bits.count("1") % 2]
        k = _bucket("parité", i)
        rows["sealed" if k < 20 else "valid" if k < 30 else "train"].append((x, y))
    return {"name": "parité", "titre": "Parité d'une suite de 12 bits", "length": 12, "positions": 1, "classes": 2, **rows}


def reverse():
    rows = {"train": [], "valid": [], "sealed": []}
    rng = random.Random(7)
    seen = set()
    while len(seen) < 6000:
        seen.add("".join(rng.choice("0123456789") for _ in range(5)))
    for i, s in enumerate(sorted(seen)):
        x = list(s.encode())
        y = [int(c) for c in reversed(s)]
        rows["sealed" if i % 5 == 0 else "valid" if i % 5 == 1 else "train"].append((x, y))
    return {"name": "inversion", "titre": "Inverser une suite de 5 chiffres", "length": 5, "positions": 5, "classes": 10, **rows}


TASKS = {"addition": addition, "parité": parity, "inversion": reverse}
_cache = {}


def get(name):
    if name not in TASKS:
        raise ValueError(f"Tâche inconnue : {name}")
    if name not in _cache:
        _cache[name] = TASKS[name]()
    return _cache[name]
