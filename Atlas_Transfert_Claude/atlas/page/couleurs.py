"""Couleurs des pages web (v0.45.0) : contraste lisible et palettes tirées d'une couleur choisie. Aucun modèle, aucun réseau.

Les calculs passent par OKLCH (clarté, vivacité, teinte) : changer la teinte garde la même impression de clair et de foncé."""
import math
import re

HEX = re.compile(r"#(?:[0-9a-f]{3}|[0-9a-f]{6})", re.I)


def valid(color):
    """« #ABC » -> « #aabbcc », sinon une chaîne vide."""
    c = str(color or "").strip().lower()
    if not HEX.fullmatch(c):
        return ""
    return c if len(c) == 7 else "#" + "".join(x * 2 for x in c[1:])


def rgb(color):
    return tuple(int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))


def linear(v):
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def gamma(v):
    v = min(1, max(0, v))
    return 12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055


def luminance(color):
    r, g, b = map(linear, rgb(color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    """Rapport WCAG, de 1 (invisible) à 21. Il faut 4,5 pour lire un texte."""
    x, y = sorted((luminance(a), luminance(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def to_lch(color):
    r, g, b = map(linear, rgb(color))
    cube = [max(0, v) ** (1 / 3) for v in (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b,
                                            0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b,
                                            0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)]
    x, m, s = cube
    light = 0.2104542553 * x + 0.7936177850 * m - 0.0040720468 * s
    a = 1.9779984951 * x - 2.4285922050 * m + 0.4505937099 * s
    b2 = 0.0259040371 * x + 0.7827717662 * m - 0.8086757660 * s
    return light, math.hypot(a, b2), math.atan2(b2, a)


def _channels(light, chroma, hue):
    a, b = chroma * math.cos(hue), chroma * math.sin(hue)
    x = (light + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (light - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (light - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (4.0767416621 * x - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * x + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * x - 0.7034186147 * m + 1.7076147010 * s)


def from_lch(light, chroma, hue):
    """Couleur affichable la plus proche : la vivacité baisse jusqu'à entrer dans ce qu'un écran sait montrer."""
    light = min(1, max(0, light))
    for _ in range(40):
        c = _channels(light, chroma, hue)
        if all(-0.0005 <= v <= 1.0005 for v in c):
            break
        chroma *= 0.93
    return "#" + "".join(f"{round(gamma(v) * 255):02x}" for v in c)


def mix(a, b, part):
    """``part`` de b dans a, comme color-mix(in srgb)."""
    return "#" + "".join(f"{round((x * (1 - part) + y * part) * 255):02x}" for x, y in zip(rgb(a), rgb(b)))


def readable(color, ground, wanted=4.5):
    """La même couleur, éclaircie ou foncée juste assez pour se lire sur ``ground``."""
    if contrast(color, ground) >= wanted:
        return color
    light, chroma, hue = to_lch(color)
    best = max(("#000000", "#ffffff"), key=lambda c: contrast(c, ground))
    step = 0.02 if best == "#ffffff" else -0.02
    while 0 < light < 1:
        light += step
        c = from_lch(light, chroma, hue)
        if contrast(c, ground) >= wanted:
            return c
    return best


def ink_on(ground, dark="#14161a", light="#ffffff"):
    """Texte à poser sur un fond : le foncé ou le clair, celui qui se lit le mieux."""
    best = max((dark, light), key=lambda c: contrast(c, ground))
    return best if contrast(best, ground) >= 4.5 else max(("#000000", "#ffffff"), key=lambda c: contrast(c, ground))
