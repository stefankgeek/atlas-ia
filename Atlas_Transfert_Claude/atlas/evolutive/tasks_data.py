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


def _rows(name, items):
    rows = {"train": [], "valid": [], "sealed": []}
    for key, x, y in items:
        k = _bucket(name, key)
        rows["sealed" if k < 20 else "valid" if k < 30 else "train"].append((x, y))
    return rows


# v0.63.0 : exercices de code et d'électronique, avec une réponse que le calcul donne exactement.
def brackets():
    """Le code est-il bien refermé ? Autant de oui que de non, et beaucoup de « non » ont le bon nombre de chaque signe."""
    rng, pairs, seen = random.Random(11), {"(": ")", "[": "]", "{": "}"}, {}

    def good(n):
        out, stack = "", []
        while len(out) < n:
            if stack and (len(stack) == n - len(out) or rng.random() < .5):
                out += pairs[stack.pop()]
            else:
                stack.append(rng.choice("([{"))
                out += stack[-1]
        return out

    def closed(s):
        stack = []
        for c in s:
            if c in pairs:
                stack.append(pairs[c])
            elif not stack or stack.pop() != c:
                return False
        return not stack
    while len(seen) < 12000:
        s = good(rng.choice((4, 6, 8)))
        if rng.random() < .5:
            x = list(s)
            i, j = rng.sample(range(len(x)), 2)
            if rng.random() < .6:
                x[i], x[j] = x[j], x[i]
            else:
                x[i] = rng.choice("()[]{}")
            s = "".join(x)
        seen[s] = closed(s)
    yes, no = (sorted(s for s, ok in seen.items() if ok is want) for want in (True, False))
    rng.shuffle(no)
    seen = {**dict.fromkeys(yes, True), **dict.fromkeys(no[:len(yes)], False)}         # autant de oui que de non : 50 % est le hasard
    return {"name": "parenthèses", "titre": "Code : les parenthèses et accolades sont-elles bien refermées ?", "length": 8, "positions": 1, "classes": 2,
            **_rows("parenthèses", ((s, _pad(s, 8), [int(ok)]) for s, ok in sorted(seen.items())))}


def hexadecimal():
    """Octets d'un registre écrits en hexadécimal, à lire en décimal."""
    return {"name": "hexadécimal", "titre": "Code : lire un nombre hexadécimal (0x000 à 0xFFF)", "length": 5, "positions": 4, "classes": 10,
            **_rows("hexadécimal", ((i, list(f"0x{i:03X}".encode()), [int(c) for c in f"{i:04d}"]) for i in range(4096)))}


COLORS = "NMROJVBLGW"           # noir, marron, rouge, orange, jaune, vert, bleu, violet (L), gris, blanc (W)


def resistors():
    """Anneaux de couleur d'une résistance : trois chiffres et un multiplicateur (série à cinq anneaux)."""
    def items():
        for n in range(1000):
            for p in range(6):
                rings = "".join(COLORS[int(c)] for c in f"{n:03d}") + COLORS[p]
                yield (n, p), list(rings.encode()), [int(c) for c in f"{n:03d}"] + [p]
    return {"name": "résistances", "titre": "Électronique : lire les anneaux de couleur d'une résistance", "length": 4, "positions": 4, "classes": 10, **_rows("résistances", items())}


def ohm():
    """Loi d'Ohm : la tension aux bornes d'une résistance (U = R × I)."""
    return {"name": "ohm", "titre": "Électronique : la loi d'Ohm, tension d'après la résistance et le courant", "length": 8, "positions": 4, "classes": 10,
            **_rows("ohm", (((r, i), _pad(f"{r}R{i}A", 8), [int(c) for c in f"{r * i:04d}"]) for r in range(1, 200) for i in range(1, 31)))}


def parity_hex_sum():
    """Compétence composée : addition hexadécimale puis parité du nombre de bits.
    Les entrées sont distinctes des exercices isolés hexadécimal et parité.
    Les trois partitions sont dérivées de l'entrée, jamais du résultat.
    """
    pairs = ((a,b) for a in range(64) for b in range(64))
    return {"name":"parité-hex-somme","titre":"Composition : parité binaire d'une somme hexadécimale",
            "length":9,"positions":1,"classes":2,
            **_rows("parité-hex-somme",(((a,b),list(f"0x{a:02X}+0x{b:02X}".encode()),
                                        [(a+b).bit_count()%2]) for a,b in pairs))}


TASKS = {"addition": addition, "parité": parity, "inversion": reverse, "parenthèses": brackets, "hexadécimal": hexadecimal, "résistances": resistors, "ohm": ohm, "parité-hex-somme": parity_hex_sum}
INVENTED = {}               # exercices qu'Atlas s'est inventés : {nom: fabrique}, remplis par inventer.load
_cache = {}


def names(store):
    """Tous les exercices que l'on peut entraîner n'importe où : ceux livrés avec Atlas et ceux qu'il s'est inventés."""
    from . import eteint, inventer
    marks = eteint.marks(store)                 # éteint par la personne : ni entraîné, ni agrandi, ni recréé
    return [n for n in list(TASKS) + inventer.load(store) if "réseau:" + n not in marks]


def register(task):
    """Tâche dont les exemples viennent de mesures (voir machines.py), et non d'un calcul. Elle n'est pas distribuée aux appareils."""
    _cache[task["name"]] = task


def get(name):
    if name in _cache:
        return _cache[name]
    make = TASKS.get(name) or INVENTED.get(name)
    if not make:
        raise ValueError(f"Tâche inconnue : {name}")
    _cache[name] = make()
    return _cache[name]
