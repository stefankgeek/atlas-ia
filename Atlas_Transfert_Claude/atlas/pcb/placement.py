"""Place les composants sur la carte : connecteurs au bord, puis recherche de liaisons courtes sans chevauchement.

Sans dépendance : ce fichier est lu aussi par le Python de KiCad.
"""
import math
import random

GAP, EDGE, HOLES = 1.0, 1.5, 7.5            # mm : entre composants, au bord, et coin réservé à un trou de fixation


class Part:
    """Empreinte vue comme un rectangle. ``box`` et ``pads`` sont relatifs à son origine, sans rotation."""

    def __init__(self, ref, box, pads, edge=False):
        self.ref, self.box0, self.pads0, self.edge = ref, box, pads, edge      # box : (x0, y0, x1, y1) ; pads : [(liaison, x, y)]
        self.x = self.y = 0.0
        self.turn(0)

    def turn(self, angle):
        """Quart de tour dans le sens de KiCad (Y vers le bas)."""
        self.angle = angle % 360
        c, s = {0: (1, 0), 90: (0, -1), 180: (-1, 0), 270: (0, 1)}[self.angle]
        spin = lambda x, y: (x * c - y * s, x * s + y * c)
        (ax, ay), (bx, by) = spin(*self.box0[:2]), spin(*self.box0[2:])
        self.box = (min(ax, bx), min(ay, by), max(ax, bx), max(ay, by))
        self.pads = [(n, *spin(x, y)) for n, x, y in self.pads0]

    def rect(self, gap=0.0):
        return self.x + self.box[0] - gap, self.y + self.box[1] - gap, self.x + self.box[2] + gap, self.y + self.box[3] + gap

    @property
    def w(self):
        return self.box[2] - self.box[0]

    @property
    def h(self):
        return self.box[3] - self.box[1]


def overlap(a, b):
    return max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


def size(parts, factor, holes=True):
    """Largeur et hauteur de la carte pour ces composants, arrondies au millimètre."""
    area = sum((p.w + 2 * GAP) * (p.h + 2 * GAP) for p in parts) * factor + (4 * HOLES ** 2 if holes else 0)
    widest = max(max(p.w, p.h) for p in parts) + 2 * EDGE + 1
    w = max(math.sqrt(area * 1.3), widest)
    rim = sum(p.w + 2 * GAP for p in parts if p.edge)                          # les connecteurs tiennent sur les deux grands côtés
    w = max(w, rim / 2 * 1.15 + (2 * HOLES if holes else 0), 22)
    tall = max((min(p.w, p.h) for p in parts), default=0) + 2 * EDGE + 1
    return math.ceil(w), math.ceil(max(area / w, tall, 18))


def corners(w, h, holes=True):
    if not holes:
        return []
    return [(0, 0, HOLES, HOLES), (w - HOLES, 0, w, HOLES), (0, h - HOLES, HOLES, h), (w - HOLES, h - HOLES, w, h)]


def _length(nets):
    """Demi-périmètre du rectangle qui contient chaque liaison. La masse compte peu : un plan de cuivre la relie."""
    total = 0.0
    for name, pads in nets.items():
        xs, ys = [p.x + x for p, x, _ in pads], [p.y + y for p, _, y in pads]
        total += (max(xs) - min(xs) + max(ys) - min(ys)) * (0.15 if name == "GND" else 1.0)
    return total


def place(parts, w, h, holes=True, seed=1, steps=14000, near=()):
    """Pose les composants dans ``w`` x ``h``. Vrai si rien ne se chevauche.

    ``near`` : [(condensateur, puce, liaison)] à garder côte à côte."""
    rnd, zones = random.Random(seed), corners(w, h, holes)
    rim, free = [p for p in parts if p.edge], [p for p in parts if not p.edge]
    sides = {"bas": [], "haut": []}
    room = dict.fromkeys(sides, w - (2 * HOLES if holes else 2 * EDGE))
    for p in sorted(rim, key=lambda p: -p.w):
        side = max(room, key=room.get)
        sides[side].append(p)
        room[side] -= p.w + 2 * GAP
    for side, row in sides.items():
        x = (HOLES if holes else EDGE) + max(0, room[side]) / 2
        for p in row:
            p.turn(p.angle if side == "bas" else p.angle + 180)                # la face d'entrée d'un connecteur regarde dehors
            p.x = x + GAP - p.box[0]
            p.y = h - 0.5 - p.box[3] if side == "bas" else 0.5 - p.box[1]
            x += p.w + 2 * GAP
    nets = {}
    for p in parts:
        for i, (n, _, _) in enumerate(p.pads0):
            if n:
                nets.setdefault(n, []).append((p, i))
    nets = {n: v for n, v in nets.items() if len(v) > 1}
    for i, (a, b, net) in enumerate(near):
        ends = [(p, next((k for k, x in enumerate(p.pads0) if x[0] == net), None)) for p in parts if p.ref in (a, b)]
        if len(ends) == 2 and all(k is not None for _, k in ends):
            nets[f"~{i}"] = ends
            nets[f"~{i}bis"] = ends                                             # compte double : c'est la distance qui importe le plus
    of = {p.ref: {n for n, v in nets.items() if any(q is p for q, _ in v)} for p in parts}

    def wire(names):
        return _length({n: [(p, *p.pads[i][1:]) for p, i in nets[n]] for n in names})

    def clash(p):
        r = p.rect(GAP / 2)
        bad = sum(overlap(r, q.rect(GAP / 2)) for q in parts if q is not p) + 3 * sum(overlap(p.rect(), z) for z in zones)
        out = max(0, EDGE - (p.x + p.box[0])) + max(0, EDGE - (p.y + p.box[1])) + max(0, p.x + p.box[2] - w + EDGE) + max(0, p.y + p.box[3] - h + EDGE)
        return bad + out * 10

    def inside(p, x, y):
        p.x = min(max(x, EDGE - p.box[0]), max(EDGE - p.box[0], w - EDGE - p.box[2]))
        p.y = min(max(y, EDGE - p.box[1]), max(EDGE - p.box[1], h - EDGE - p.box[3]))
        p.x, p.y = round(p.x * 2) / 2, round(p.y * 2) / 2                       # grille de 0,5 mm

    for p in sorted(free, key=lambda p: -p.w * p.h):
        inside(p, w / 2 - (p.box[0] + p.box[2]) / 2 + rnd.uniform(-w / 5, w / 5), h / 2 - (p.box[1] + p.box[3]) / 2 + rnd.uniform(-h / 5, h / 5))
    if free:
        steps = max(steps, 500 * len(free))
        for i in range(steps):
            heat = 1 - i / steps
            p = rnd.choice(free)
            mates = [q for q in free if q is not p] if rnd.random() < 0.15 else []
            q = rnd.choice(mates) if mates else None
            names = of[p.ref] | (of[q.ref] if q else set())
            weight = 0.5 + 6 * (1 - heat)
            before = wire(names) + weight * (clash(p) + (clash(q) if q else 0))
            old = [(o, o.x, o.y, o.angle) for o in (p, q) if o]
            if q:
                px, py = p.x, p.y
                inside(p, q.x, q.y)
                inside(q, px, py)
            else:
                if rnd.random() < 0.3:
                    p.turn(p.angle + rnd.choice((90, 180, 270)))
                reach = 1 + heat * max(w, h) / 2
                inside(p, p.x + rnd.uniform(-reach, reach), p.y + rnd.uniform(-reach, reach))
            delta = wire(names) + weight * (clash(p) + (clash(q) if q else 0)) - before
            if delta > 0 and rnd.random() >= math.exp(-delta / (0.05 + 12 * heat ** 2)):
                for o, x, y, a in old:
                    o.turn(a)
                    o.x, o.y = x, y
    return all(clash(p) < 1e-6 for p in free) and not any(overlap(a.rect(), b.rect()) > 1e-6 for i, a in enumerate(rim) for b in rim[i + 1:])
