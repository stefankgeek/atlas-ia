"""Images et fonds dessinés par Atlas (v0.45.0) : du SVG calculé, aux couleurs de la page. Le même titre donne toujours le même dessin."""
import math
import random

W, H = 800, 600
C = {k: f"var(--{k})" for k in ("ciel", "astre", "sol", "sujet", "ombre")}


def _path(points, close=""):
    """Courbe douce qui passe par les points."""
    d = f"M{points[0][0]:.0f} {points[0][1]:.0f}"
    for i in range(len(points) - 1):
        p0, p1, p2, p3 = points[max(0, i - 1)], points[i], points[i + 1], points[min(len(points) - 1, i + 2)]
        d += "C" + " ".join(f"{v:.0f}" for v in (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6, p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6, *p2))
    return d + close


def _ridge(r, y, swing, steps, sharp=False):
    pts = [(i * W / steps, y + r.uniform(-swing, swing)) for i in range(steps + 1)]
    end = f"L{W} {H}L0 {H}Z"
    return "M" + "L".join(f"{x:.0f} {v:.0f}" for x, v in pts) + end if sharp else _path(pts, end)


def _p(d, color, extra=""):
    return f'<path d="{d}" fill="{color}"{extra}/>'


def _c(x, y, radius, color, extra=""):
    return f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{radius:.0f}" fill="{color}"{extra}/>'


def soleil(r):
    x = r.randint(300, 520)
    return _c(x, 280, 190, C["astre"]) + _p(_ridge(r, 420, 24, 4), C["sujet"]) + _p(_ridge(r, 500, 20, 3), C["sol"])


def collines(r):
    trees = ""
    for _ in range(5):
        x, y, s = r.randint(40, 760), r.randint(420, 470), r.uniform(.7, 1.3)
        trees += f'<g transform="translate({x} {y}) scale({s:.2f})"><rect x="-4" y="-10" width="8" height="40" fill="{C["sol"]}"/><ellipse cy="-42" rx="24" ry="40" fill="{C["ombre"]}"/><path d="M0-82a24 40 0 0 0-24 40 24 40 0 0 0 24 40z" fill="{C["sujet"]}"/></g>'
    return (_c(r.randint(500, 660), 170, 80, C["astre"]) + _p(_ridge(r, 330, 40, 4), C["sujet"], ' opacity=".55"') + _p(_ridge(r, 410, 34, 4), C["ombre"]) + trees + _p(_ridge(r, 505, 26, 3), C["sol"]))


def montagnes(r):
    out = _c(r.randint(200, 600), 200, 95, C["astre"])
    for y, size, color, light in ((470, 270, C["sujet"], .35), (560, 330, C["ombre"], .22)):
        x = -80
        while x < W:
            w, h = size * r.uniform(1, 1.5), size * r.uniform(.7, 1.1)
            top = x + w * r.uniform(.42, .58)
            out += _p(f"M{x:.0f} {y + 60}L{top:.0f} {y - h:.0f}L{x + w:.0f} {y + 60}Z", color)
            out += _p(f"M{top:.0f} {y - h:.0f}L{top - w * .12:.0f} {y - h * .62:.0f}L{top:.0f} {y - h * .7:.0f}L{top + w * .05:.0f} {y - h * .55:.0f}L{x + w:.0f} {y + 60}L{top + w * .1:.0f} {y + 60}Z", C["ciel"], f' opacity="{light}"')
            x += w * .62
        out += f'<rect y="{y + 40}" width="{W}" height="{H}" fill="{color}"/>'
    return out + _p(_ridge(r, 540, 14, 5), C["sol"])


def vagues(r):
    out = _c(r.randint(240, 560), 230, 110, C["astre"])
    for i, (color, op) in enumerate(((C["sujet"], .9), (C["ombre"], 1), (C["sol"], .75), (C["sol"], 1))):
        y, a, shift = 330 + i * 62, 22 + i * 4, r.uniform(0, 6)
        pts = [(x, y + a * math.sin(x / (95 + 14 * i) + shift)) for x in range(-40, W + 81, 40)]
        out += _p(_path(pts, f"L{W + 40} {H}L-40 {H}Z"), color, f' opacity="{op}"')
    return out


def nuages(r):
    out = _c(r.randint(480, 640), 190, 100, C["astre"])
    for i in range(5):
        x, y, s = r.randint(-20, 640), 130 + i * 95, r.uniform(.8, 1.5)
        color = C["sol"] if i % 2 else C["sujet"]
        out += f'<g transform="translate({x} {y}) scale({s:.2f})" fill="{color}"><circle cx="50" cy="20" r="42"/><circle cx="104" cy="0" r="56"/><circle cx="160" cy="22" r="40"/><rect x="8" y="18" width="192" height="46" rx="23"/></g>'
    return out


def feuilles(r):
    out = _c(420, 290, 210, C["astre"])
    for i in range(11):
        a = -168 + i * 15.6 + r.uniform(-4, 4)
        length, wide = r.randint(250, 400), r.randint(38, 62)
        color = (C["sujet"], C["ombre"], C["sol"])[i % 3]
        x = 400 + (i - 5) * 26
        out += (f'<g transform="translate({x} 620) rotate({a + 90:.0f})"><path d="M0 0C{-wide * 1.6:.0f} {-length * .35:.0f} {-wide:.0f} {-length * .8:.0f} 0 {-length}C{wide:.0f} {-length * .8:.0f} {wide * 1.6:.0f} {-length * .35:.0f} 0 0Z" fill="{color}"/>'
                f'<path d="M0 0V{-length * .92:.0f}" stroke="{C["ciel"]}" stroke-width="3" opacity=".6"/></g>')
    return out


def formes(r):
    out, colors = "", [C["astre"], C["sujet"], C["sol"], C["ombre"]]
    for row in range(3):
        for col in range(4):
            x, y, c = col * 200, row * 200, r.sample(colors, 2)
            out += r.choice((
                f'<rect x="{x}" y="{y}" width="200" height="200" fill="{c[0]}"/><circle cx="{x + 100}" cy="{y + 100}" r="66" fill="{c[1]}"/>',
                f'<path d="M{x} {y}h200a200 200 0 0 1-200 200z" fill="{c[0]}"/>',
                f'<path d="M{x} {y + 200}a100 100 0 0 1 200 0z" fill="{c[0]}"/><path d="M{x} {y + 100}a100 100 0 0 1 200 0z" fill="{c[1]}"/>',
                f'<path d="M{x} {y}h200v200z" fill="{c[0]}"/>',
                f'<circle cx="{x + 100}" cy="{y + 100}" r="100" fill="{c[0]}"/><path d="M{x + 100} {y}a100 100 0 0 1 0 200z" fill="{c[1]}"/>',
                f'<rect x="{x}" y="{y}" width="200" height="200" fill="{c[0]}"/><path d="M{x} {y + 200}a200 200 0 0 1 200-200v200z" fill="{c[1]}"/>'))
    return out


def arcs(r):
    x, y = r.choice(((400, 600), (180, 600), (620, 600)))
    return "".join(_c(x, y, 520 - i * 82, c) for i, c in enumerate((C["astre"], C["sujet"], C["ombre"], C["sol"], C["ciel"]))) + _c(x, y - 420, 62, C["sujet"])


def rayons(r):
    x, y, n = r.randint(260, 540), 430, 18
    rays = ""
    for i in range(0, n * 2, 2):
        a, b = math.pi * i / n, math.pi * (i + 1) / n
        rays += f"M{x} {y}L{x + 1000 * math.cos(a):.0f} {y + 1000 * math.sin(a):.0f}L{x + 1000 * math.cos(b):.0f} {y + 1000 * math.sin(b):.0f}Z"
    return _p(rays, C["sol"]) + _c(x, y, 190, C["ciel"]) + _c(x, y, 165, C["astre"])


def grille(r):
    lines = "".join(f"M400 330L{x} 600" for x in range(-1600, 2401, 160)) + "".join(f"M0 {330 + 270 * (i / 8) ** 2:.0f}H800" for i in range(1, 9))
    bars = "".join(f'<rect x="180" y="{y}" width="440" height="{h}" fill="{C["ciel"]}"/>' for y, h in ((232, 7), (258, 11), (288, 16)))
    stars = "".join(_c(r.randint(0, 800), r.randint(0, 270), r.uniform(1, 3), C["sujet"]) for _ in range(46))
    city = "".join(f'<rect x="{x}" y="{330 - h}" width="{w}" height="{h}" fill="{C["ombre"]}"/>' for x, w, h in ((r.randint(0, 760), r.randint(26, 60), r.randint(20, 90)) for _ in range(20)))
    return stars + _c(400, 210, 140, C["astre"]) + bars + city + f'<rect y="330" width="800" height="270" fill="{C["sol"]}"/><path d="{lines}" stroke="{C["sujet"]}" stroke-width="2.5" fill="none"/>'


def orbites(r):
    out = "".join(f'<ellipse cx="400" cy="300" rx="{a}" ry="{a * .42:.0f}" transform="rotate(-18 400 300)" fill="none" stroke="{C["ombre"]}" stroke-width="2"/>' for a in (210, 290, 380, 480))
    for a in (210, 290, 380, 480):
        t = r.uniform(0, 2 * math.pi)
        x, y = a * math.cos(t), a * .42 * math.sin(t)
        s = math.radians(-18)
        out += _c(400 + x * math.cos(s) - y * math.sin(s), 300 + x * math.sin(s) + y * math.cos(s), r.randint(9, 24), r.choice((C["sujet"], C["sol"], C["astre"])))
    return out + _c(400, 300, 118, C["astre"]) + _p("M400 182a118 118 0 0 1 0 236 150 150 0 0 0 0-236z", C["sol"], ' opacity=".35"')


def drape(r):
    out = ""
    for i in range(9):
        x, s = -120 + i * 110, r.uniform(-40, 40)
        color = (C["sujet"], C["ombre"], C["sol"])[i % 3]
        out += _p(f"M{x} 0C{x + 90 + s:.0f} 180 {x - 60 - s:.0f} 380 {x + 70} 600L{x + 210} 600C{x + 80 - s:.0f} 380 {x + 230 + s:.0f} 180 {x + 130} 0Z", color, ' opacity=".85"')
    return out + _c(r.randint(300, 500), 270, 92, C["astre"])


def hachures(r):
    d = "".join(f"M{x} 600L{x + 360} 0" for x in range(-360, 801, 14))
    y = r.randint(250, 330)
    return (f'<path d="{d}" stroke="{C["sujet"]}" stroke-width="2.5"/>' + _c(r.randint(300, 520), y, 170, C["astre"]) + _p(_ridge(r, 440, 30, 5, True), C["ombre"]) + _p(_ridge(r, 520, 18, 4, True), C["sol"]))


def blocs(r):
    out, x = "", 0
    while x < W:
        w, h = r.randint(70, 150), r.randint(200, 520)
        color = r.choice((C["sol"], C["ombre"], C["sujet"], C["astre"]))
        out += f'<rect x="{x}" y="{H - h}" width="{w}" height="{h}" fill="{color}"/>'
        if h > 260:
            out += "".join(f'<rect x="{x + 14 + (i % 3) * (w - 28) / 3:.0f}" y="{H - h + 24 + i // 3 * 40}" width="{(w - 28) / 3 - 8:.0f}" height="20" fill="{C["ciel"]}" opacity=".7"/>' for i in range(12))
        x += w
    return out


def points(r):
    cx, cy = r.randint(250, 550), r.randint(200, 400)
    out = ""
    for i in range(20):
        for j in range(15):
            x, y = 20 + i * 40, 20 + j * 40
            size = max(3, 19 - math.hypot(x - cx, y - cy) / 19)
            out += _c(x, y, size, C["astre"] if size < 9 else C["sujet"])
    return out


MOTIFS = {f.__name__: (label, f) for label, f in (
    ("Soleil", soleil), ("Collines", collines), ("Montagnes", montagnes), ("Vagues", vagues), ("Nuages", nuages), ("Feuilles", feuilles), ("Formes", formes), ("Arcs", arcs),
    ("Rayons", rayons), ("Grille", grille), ("Orbites", orbites), ("Drapé", drape), ("Hachures", hachures), ("Ville", blocs), ("Points", points))}


def draw(name, seed, icon="", label=""):
    """SVG complet. ``icon`` : tracé d'une icône posée en grand au centre, pour montrer le sujet."""
    body = MOTIFS[name if name in MOTIFS else "soleil"][1](random.Random(f"{name}|{seed}"))
    if icon:
        body += (f'<g class="embleme"><circle cx="400" cy="300" r="136" fill="{C["ciel"]}"/><circle cx="400" cy="300" r="120" fill="{C["sujet"]}"/>'
                 f'<g transform="translate(310 210) scale(7.5)" fill="none" stroke="{C["ciel"]}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">{icon}</g></g>')
    role = f'role="img" aria-label="{label}"' if label else 'aria-hidden="true"'
    return f'<svg viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMid slice" {role}><rect width="{W}" height="{H}" fill="{C["ciel"]}"/>{body}</svg>'
