"""Un réseau qui sert dans le chat (v0.70.0) : il reconnaît une demande de calcul, même mal écrite, et un calcul exact répond.

Le réseau ne donne jamais le résultat : il dit seulement quel calcul est demandé. Le calcul relit ensuite la phrase et refuse au
moindre doute (un nombre en trop, une unité absente, une couleur inconnue). Dans ce cas rien ne change : l'IA répond comme avant.

Il n'entre en service que s'il réussit un examen de phrases écrites à la main, sans une seule réponse fausse, et s'il en reconnaît
plus que de simples mots-clés. Les moteurs l'entraînent avec PyTorch ; le chat le lit avec numpy, sans PyTorch.
"""
import difflib
import json
import random
import re
import sqlite3
import time
import unicodedata
from pathlib import Path

from . import eteint, tasks_data

NAME, LENGTH = "demandes", 80
LEVELS = (0.9, 0.95, 0.98, 0.995)         # certitude exigée : la plus basse qui ne laisse passer aucune erreur à l'examen
TITLE = "Tes questions : reconnaître le calcul demandé, même mal écrit"
KINDS = ("autre", "couleurs", "tension", "courant", "résistance", "puissance", "led", "décimal", "hexadécimal", "binaire", "pourcentage", "calcul")
COLORS = {"noir": 0, "marron": 1, "rouge": 2, "orange": 3, "jaune": 4, "vert": 5, "bleu": 6, "violet": 7, "gris": 8, "blanc": 9}
TOLERANCE = {"or": "5 %", "dore": "5 %", "argent": "10 %", "marron": "1 %", "rouge": "2 %", "vert": "0,5 %", "bleu": "0,25 %", "violet": "0,1 %"}


def clean(text):
    """Minuscules, sans accents, sur une ligne : ce que lit le réseau."""
    text = str(text).replace("Ω", "ohm").replace("Ω", "ohm").replace("µ", "u").replace("×", "x").replace("÷", "/").replace("−", "-").replace("’", "'")
    text = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if c.isascii() and (c.isprintable() or c.isspace()))
    return " ".join(text.split())


def encode(text):
    return tasks_data._pad(text[:LENGTH], LENGTH)


# ------------------------------------------------------------------ le calcul exact, qui refuse au moindre doute
def number(v, digits=4):
    """Nombre lisible en français, avec ses chiffres utiles."""
    v = float(f"{v:.{digits}g}") if abs(v) < 10 ** digits else round(v, 2)
    return (f"{v:,.6f}".rstrip("0").rstrip(".")).replace(",", "\u202f").replace(".", ",")


def scaled(v, unit):
    for size, name in ((1e6, "M"), (1e3, "k"), (1, ""), (1e-3, "m"), (1e-6, "µ")):
        if abs(v) >= size:
            return f"{number(v / size)} {name}{unit}"
    return f"{number(v)} {unit}"


UNIT = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:(milli|mili|kilo|mega|micro|k|m|u)\s*-?)?(ohms?|homs?|volts?|voltes?|amperes?|amper|amps?|watts?|v|a|w)\b")
SIZES = {"milli": 1e-3, "mili": 1e-3, "m": 1e-3, "k": 1e3, "kilo": 1e3, "mega": 1e6, "micro": 1e-6, "u": 1e-6}


def quantities(q):
    """{"ohm": [...], "v": [...], "a": [...]} ou None si un nombre reste sans unité."""
    found = {"o": [], "v": [], "a": [], "w": []}
    left = q
    for m in UNIT.finditer(q):
        kind = m[3][0].replace("h", "o")
        size = 1e6 if m[2] == "m" and kind == "o" else SIZES.get(m[2], 1)
        found[kind].append(float(m[1].replace(",", ".")) * size)
        left = left.replace(m[0], " ", 1)
    return None if re.search(r"\d", left) else found


def _bands(q):
    """Couleurs citées, dans l'ordre, fautes de frappe comprises. None si un mot ressemble à deux couleurs."""
    names, out = [*COLORS, "or", "dore", "argent"], []
    for w in re.findall(r"[a-z]+", q):
        w = {"brun": "marron", "gold": "or", "silver": "argent"}.get(w, w)
        near = [w] if w in names else difflib.get_close_matches(w.rstrip("es") if len(w) > 5 else w, [n for n in names if len(n) > 3], 2, .8) if len(w) > 3 else []
        if near:
            out.append(near[0])
    return out


def _couleurs(q):
    bands = _bands(q)
    if re.search(r"\d", q) or not 3 <= len(bands) <= 5:
        return None
    tail = bands.pop() if len(bands) > 3 else None
    *digits, power = bands
    about = any(difflib.get_close_matches(w, ("resistance", "resistances", "anneau", "anneaux", "bande", "bandes", "ohm", "ohms"), 1, .75) for w in re.findall(r"[a-z]+", q))
    if not about and tail not in ("or", "dore", "argent"):
        return None                                     # « bleu blanc rouge » n'est pas forcément une résistance
    if any(c not in COLORS for c in digits) or tail is not None and tail not in TOLERANCE:
        return None
    if power in COLORS and COLORS[power] <= 7:
        scale = 10 ** COLORS[power]
    elif power in ("or", "dore", "argent"):
        scale = .01 if power == "argent" else .1
    else:
        return None
    value = int("".join(str(COLORS[c]) for c in digits)) * scale
    return f"**{scaled(value, 'Ω')}**" + (f", à {TOLERANCE[tail]} près" if tail else "") + ".", " puis ".join(map(str, (COLORS[c] for c in digits))) + f", multiplié par {number(scale)}"


def _pair(q, *want):
    """Une seule valeur de chaque unité voulue, et rien d'autre."""
    found = quantities(q)
    if not found or any(len(found[k]) != (k in want) for k in found) or not all(found[k][0] > 0 for k in want):
        return None
    return [found[k][0] for k in want]


def _tension(q):
    got = _pair(q, "o", "a")
    return got and (f"**{scaled(got[0] * got[1], 'V')}**.", f"U = R × I = {scaled(got[0], 'Ω')} × {scaled(got[1], 'A')}")


def _courant(q):
    got = _pair(q, "v", "o")
    return got and (f"**{scaled(got[0] / got[1], 'A')}**.", f"I = U ÷ R = {scaled(got[0], 'V')} ÷ {scaled(got[1], 'Ω')}")


def _resistance(q):
    got = _pair(q, "v", "a")
    return got and (f"**{scaled(got[0] / got[1], 'Ω')}**.", f"R = U ÷ I = {scaled(got[0], 'V')} ÷ {scaled(got[1], 'A')}")


def _puissance(q):
    got = _pair(q, "v", "a")
    return got and (f"**{scaled(got[0] * got[1], 'W')}**.", f"P = U × I = {scaled(got[0], 'V')} × {scaled(got[1], 'A')}")


E12 = (10, 12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 82, 100)


def _led(q):
    found = quantities(q)
    if not found or len(found["v"]) != 2 or len(found["a"]) != 1 or found["o"] or found["w"] or not 0 < found["a"][0] <= 1:
        return None
    (small, big), i = sorted(found["v"]), found["a"][0]
    if not 1.2 <= small <= 4 or big <= small:
        return None
    r, unit = (big - small) / i, 1
    while r / unit >= 100:
        unit *= 10
    shop = next((e * unit for e in E12 if e * unit >= r * .999), None) if r >= 10 else None
    return f"**{scaled(r, 'Ω')}**" + (f" au minimum. En magasin, prends {scaled(shop, 'Ω')}" if shop else "") + ".", f"R = (U − U de la LED) ÷ I = ({number(big)} − {number(small)}) V ÷ {scaled(i, 'A')}"


def _based(q):
    """Le seul nombre de la phrase et sa base, ou None."""
    marked = re.findall(r"\b0x([0-9a-f]+)\b|\b0b([01]+)\b", q)
    left = re.sub(r"\b0x[0-9a-f]+\b|\b0b[01]+\b", " ", q)
    if len(marked) == 1 and not re.search(r"\d", left):
        return (int(marked[0][0], 16), 16) if marked[0][0] else (int(marked[0][1], 2), 2)
    if marked:
        return None
    rows = re.findall(r"\b(?=[0-9a-f]*\d)[0-9a-f]+\b", re.sub(r"\bbase\s*(?:2|10|16)\b", " ", q))
    if len(rows) != 1:
        return None
    if re.search(r"\bhexa?\w*", q) and not re.search(r"\b(?:en|vers|to)\s+(?:l')?hex", q):
        return int(rows[0], 16), 16
    if re.search(r"\bbin\w*", q) and not re.search(r"\b(?:en|vers|to)\s+bin", q) and set(rows[0]) <= {"0", "1"}:
        return int(rows[0], 2), 2
    return (int(rows[0]), 10) if rows[0].isdigit() else None


def _base(q, target):
    got = _based(q)
    if not got or got[1] == target or got[0] >= 1 << 64:
        return None
    n, base = got
    show = {10: str, 16: lambda v: f"0x{v:X}", 2: lambda v: f"0b{v:b}"}
    return f"**{show[target](n)}**.", f"{show[base](n)} écrit en base {target}"


def _pourcentage(q):
    m = re.findall(r"(\d+(?:[.,]\d+)?)\s*(?:%|pour\s*cents?|pourcents?)\s*(?:de|d'|sur|des|du)?\s*(\d+(?:[.,]\d+)?)(?!\s*(?:%|pour))", q)
    if len(m) != 1 or len(re.findall(r"\d+(?:[.,]\d+)?", q)) != 2 or re.search(r"\b(?:remise|reduction|solde|tva|ttc|ht|augment|baisse|moins|plus|hausse|rabais|enlev|ajout)", q):
        return None                                     # « 20 % de remise sur 50 » demande un autre calcul : l'IA répond
    p, v = (float(x.replace(",", ".")) for x in m[0])
    return f"**{number(p * v / 100, 10)}**.", f"{number(v, 10)} × {number(p, 10)} ÷ 100"


def _calcul(q):
    from ..assistant import calculate
    text = re.sub(r"\b(?:fois|multiplie par|x)\b", "*", re.sub(r"(?<=\d)\s*x\s*(?=\d)", "*", q))
    text = re.sub(r"\bdivise par\b", "/", re.sub(r"\bplus\b", "+", re.sub(r"\bmoins\b", "-", text)))
    m = re.findall(r"[\d(][\d\s.,()+*/-]*[\d)]", text)
    if re.fullmatch(r"\D*\d{1,2}/\d{1,2}\D*", q) and not re.search(r"combien|calcul|fait|=", q):
        return None                                     # « 24/7 », « 1/2 finale »
    if len(m) != 1 or not re.search(r"[+*/-]", m[0]) or len(re.findall(r"\d", m[0])) != len(re.findall(r"\d", text)) or re.search(r"\d\s+\d|\*\*|//|\d-\d+-\d", m[0]) or "%" in q:
        return None
    try:
        value = calculate(m[0].replace(",", "."))
    except (ValueError, SyntaxError, OverflowError, ZeroDivisionError):
        return None
    return f"**{number(value, 12)}**.", " ".join(re.sub(r"([+*/-])", r" \1 ", m[0]).replace("*", "×").replace("/", "÷").replace("-", "−").replace(".", ",").split())


SOLVE = {"couleurs": _couleurs, "tension": _tension, "courant": _courant, "résistance": _resistance, "puissance": _puissance, "led": _led, "pourcentage": _pourcentage, "calcul": _calcul,
         "décimal": lambda q: _base(q, 10), "hexadécimal": lambda q: _base(q, 16), "binaire": lambda q: _base(q, 2)}


# ------------------------------------------------------------------ les mots-clés simples, que le réseau doit battre
def rule(q):
    """Ce qu'on reconnaîtrait sans réseau, avec des mots bien écrits."""
    if re.search(r"programme|code|script|pourquoi|explique|circuit|page|image|liste|cours|difference", q):
        return "autre"
    for kind, pattern in (("couleurs", r"\bresistance.*(?:noir|marron|rouge|orange|jaune|vert|bleu|violet|gris|blanc)"), ("led", r"\bresistance.*\bled\b|\bled\b.*\bresistance"), ("puissance", r"\bpuissance\b"),
                          ("tension", r"\btension\b"), ("courant", r"\b(?:courant|intensite)\b"), ("résistance", r"\bresistance\b"), ("hexadécimal", r"\ben hexa"), ("binaire", r"\ben binaire"),
                          ("décimal", r"\ben decimal|0x|0b"), ("pourcentage", r"%|pourcent"), ("calcul", r"\d\s*[+*/x-]\s*\d")):
        if re.search(pattern, q):
            return kind
    return "autre"


# ------------------------------------------------------------------ les phrases d'entraînement, fabriquées
ASK = ("combien fait", "ca fait combien", "calcule", "quelle est", "donne moi", "c'est quoi", "combien", "dis moi", "je veux", "quel est", "trouve", "j'ai besoin de", "tu peux me donner", "peux tu calculer", "")
END = ("", "", "", " ?", "?", " stp", " merci", " s'il te plait", " svp")
COMMON = ("bonjour", "salut ca va", "merci beaucoup", "raconte moi une histoire", "ecris un poeme sur la mer", "quel temps fait il demain", "comment installer atlas", "traduis ce texte en anglais",
          "resume ce document", "corrige mon texte", "cree une page web pour mon restaurant", "fais moi une image de chat", "quelle ia choisir pour coder", "ouvre le dossier photos", "qui est victor hugo", "explique moi la photosynthese",
          "pourquoi mon pc est lent", "donne moi une recette de crepes", "comment relier mon telephone", "non c'est pas ce que je demande", "continue", "recommence", "ok", "oui", "quelle est la capitale du portugal", "range mes fichiers",
          "ecris une lettre pour mon proprietaire", "qu'est ce que tu sais faire", "lance un entrainement", "comment on fait un reseau de neurones", "aide moi a apprendre l'anglais", "cherche sur internet les horaires de train")
ABOUT = ("ecris un programme arduino qui {}", "fais un programme python qui {}", "cree un circuit qui {}", "explique moi comment on {}", "pourquoi on {}", "fais une page qui {}", "dessine un schema qui {}", "corrige mon code qui {}", "cours sur comment on {}")
TOPICS = ("allume une led avec une resistance de {a} ohm", "lit les couleurs d'une resistance", "calcule la tension aux bornes d'une resistance", "mesure un courant de {a} ma", "convertit un nombre en hexadecimal",
          "affiche {a} en binaire", "calcule un pourcentage", "additionne deux nombres", "fait clignoter {a} led en {b} v", "mesure la puissance d'un moteur {b}v", "compte jusqu'a {a}", "branche une led rouge et une led verte",
          "alimente une carte en {b} v", "lit 0x{h}", "multiplie {a} par {b}")
LOOSE = ("quelle resistance choisir pour un moteur", "c'est quoi une resistance", "a quoi sert une resistance de {a} ohm", "quelle est la difference entre tension et courant", "un moteur de {b}v consomme combien", "j'ai une led rouge et une led verte",
         "ma led ne s'allume pas en {b}v", "achete {a} resistances de {b} ohm", "le chat rouge et noir est sur le canape bleu", "quelle couleur choisir entre rouge et bleu", "il est {b}h{a}", "rendez vous le {b} a {a}h", "j'ai {a} ans",
         "quelle alimentation pour {a} led en {b}v", "que veut dire hexadecimal", "comment compter en binaire", "le {b}/12/2026", "version {b}.{a}", "mon numero est {a}", "{a} idees de cadeaux", "remise de {b} pourcent sur {a} euros",
         "une resistance de {a} ohm chauffe", "pourquoi {a} ohm et pas {b} ohm", "les {a} meilleurs films", "peins le mur en vert et la porte en marron", "il y a {a} personnes et {b} chaises", "prix ttc avec {b}% de tva sur {a}",
         "un moteur de {b}v {a}ma est il fiable", "pourquoi un chargeur de {b}v et {a}ma chauffe", "crois tu que {b}v et {a} ohm c'est dangereux", "la loi d'ohm avec {b}v et {a} ohm explique", "explique le calcul de {b}v {a}ma", "une pile {b}v {a}mah tient combien de temps",
         "{b}v {a}ma ca suffit pour un telephone", "quel fil pour {b}v {a}a", "quel transformateur pour {b}v {a}a", "un ecran {a}x{b}", "photo {a} x {b} cm", "de {b}h a {a}h", "a {b}% de batterie", "{b}/{a} en maths", "note de {b}/20", "erreur 0x{h}", "code erreur 0x{h} windows", "vis {b}x{a}", "planche {a}x{b}", "{b}/{a} finale", "tableau noir blanc et bleu", "traduis jaune vert rouge en anglais", "un tapis gris noir orange",
         "drapeau vert blanc rouge", "score {b}-{a}", "{b} x {a} min de sport", "mets {a}% de volume")


THINGS = ("une resistance", "un appareil", "une lampe", "un moteur", "un chargeur", "une alimentation", "un fil", "un radiateur", "une pile", "un composant", "une ampoule")


def _amount(rng, unit):
    n = rng.choice((1, 2, 3, 5, 9, 10, 12, 20, 24, 47, 100, 220, 330, 470, rng.randint(1, 999), round(rng.random() * 20, 1)))
    space = rng.choice(("", " "))
    if unit == "o":
        return f"{n}{space}" + rng.choice(("ohm", "ohms", "ohm", "kohm", "k ohm", "kilo ohm"))
    if unit == "v":
        return f"{rng.choice((3, 5, 9, 12, 24, 230, 1.5, 3.3, n))}{space}" + rng.choice(("v", "v", "volt", "volts"))
    return f"{n}{space}" + rng.choice(("ma", "ma", "a", "milliampere", "milli amp", "ampere", "amperes", "amp"))


def _phrase(rng):
    """(phrase bien écrite, genre)."""
    kind = rng.choice(KINDS[1:]) if rng.random() < .62 else "autre"
    ask, end = rng.choice(ASK), rng.choice(END)
    n, join = rng.randint(1, 4999), rng.choice((" ", ", ", " et ", " avec "))
    if kind == "autre":
        fill = lambda t: t.replace("{a}", str(rng.randint(2, 500))).replace("{b}", str(rng.choice((5, 9, 12, 24, rng.randint(1, 60))))).replace("{h}", f"{n:x}")
        pick = rng.random()
        text = rng.choice(COMMON) if pick < .3 else fill(rng.choice(ABOUT).format("{x}").replace("{x}", rng.choice(TOPICS))) if pick < .65 else fill(rng.choice(LOOSE))
        return text + end, kind
    if kind == "couleurs":
        bands = [rng.choice(list(COLORS)) for _ in range(rng.choice((3, 3, 4)))] + ([rng.choice(("or", "argent", "dore"))] if rng.random() < .6 else [])
        text = rng.choice(("resistance {}", "la valeur d'une resistance {}", "une resistance avec les couleurs {}", "resistance couleurs {}", "code couleur {}", "la resistance {} vaut combien", "{} c'est quelle resistance", "les anneaux {} ca vaut combien d'ohm"))
        return " ".join(f"{ask} {text.format(rng.choice((' ', ', ', '-')).join(bands))}{end}".split()), kind
    if kind in ("tension", "courant", "résistance", "puissance"):
        a, b = {"tension": "oa", "courant": "vo", "résistance": "va", "puissance": "va"}[kind]
        words = {"tension": ("la tension", "tension", "combien de volts", "les volts", "la tension aux bornes"), "courant": ("le courant", "courant", "l'intensite", "combien d'amperes", "le courant qui passe", "intensite"),
                 "résistance": ("la resistance", "quelle resistance", "combien d'ohm", "la valeur de la resistance", "resistance"), "puissance": ("la puissance", "puissance", "combien de watts", "les watts", "combien ca consomme")}[kind]
        pair = [_amount(rng, a), _amount(rng, b)]
        rng.shuffle(pair)
        what, letter = rng.choice(words), {"tension": "u", "courant": "i", "résistance": "r", "puissance": "p"}[kind]
        body = rng.choice((f"{what} pour {pair[0]}{join}{pair[1]}", f"{what} avec {pair[0]}{join}{pair[1]}", f"{pair[0]}{join}{pair[1]} {what}", f"{what} {pair[0]}{join}{pair[1]}", f"si j'ai {pair[0]}{join}{pair[1]} {what}", f"{what} sous {pair[0]}{join}{pair[1]}", f"{what} dans {pair[0]} sous {pair[1]}", f"{what} dans {rng.choice(THINGS)} de {pair[0]} en {pair[1]}", f"{what} {rng.choice(('d', 'de l', 'pour '))}{rng.choice(THINGS)} de {pair[0]}{join}{pair[1]}", f"{letter} pour {pair[0]}{join}{pair[1]}", f"{letter} = ? {pair[0]}{join}{pair[1]}", f"{what} : {pair[0]}{join}{pair[1]}", f"il faut {what} pour avoir {pair[0]} sous {pair[1]}"))
        return " ".join(f"{ask} {body}{end}".split()), kind
    if kind == "led":
        led, supply, i = rng.choice(("2v", "2 v", "1.8v", "3v", "3.2 volts", "2,1v")), rng.choice(("5v", "9v", "12 v", "24v", "9 volts", "3.3v")), rng.choice(("20ma", "10 ma", "15ma", "20 ma"))
        body = rng.choice((f"resistance pour une led {led} {i} en {supply}", f"quelle resistance pour led {led} {i} alimentee en {supply}", f"une led de {led} et {i} sur {supply} quelle resistance", f"resistance led {supply} {led} {i}", f"je branche une led {led} {i} sur une pile {supply} il faut quelle resistance"))
        return " ".join(f"{ask if rng.random() < .4 else ''} {body}{end}".split()), kind
    if kind == "décimal":
        body = rng.choice((f"0x{n:x} en decimal", f"0b{n % 512:b} en decimal", f"convertis 0x{n:x}", f"{n % 256:b} binaire en decimal", f"le nombre hexa {n:x} en decimal", f"0x{n:x} vaut combien", f"0x{n:x}", f"0b{n % 512:b} ca fait combien", f"converti le binaire {n % 256:b} en decimal"))
    elif kind in ("hexadécimal", "binaire"):
        base = rng.choice(("hexa", "hexadecimal", "hexadecimal")) if kind == "hexadécimal" else "binaire"
        body = rng.choice((f"{n} en {base}", f"convertis {n} en {base}", f"{n} vers {base}", f"ecris {n} en {base}", f"le nombre {n} en {base}", f"transforme {n} en {base}"))
    elif kind == "pourcentage":
        p = rng.choice((5, 10, 15, 20, 25, 30, 50, 75, rng.randint(1, 99), 5.5))
        body = rng.choice((f"{p}% de {n}", f"{p} % de {n}", f"{p} pourcent de {n}", f"{p} pour cent de {n}", f"{p}% sur {n}"))
    else:
        m, n = rng.randint(2, 999), rng.choice((n, rng.randint(1, 99), rng.randint(1, 99) + .5))
        body = rng.choice((f"{n}{{}}{m}", f"{n} {{}} {m}", f"{n}{{}}{m}{{}}{rng.randint(2, 99)}", f"({n}{{}}{m})*{rng.randint(2, 20)}", f"{n} {{}} {m} =")).replace("{}", rng.choice(("+", "-", "*", "/", "x"))) if rng.random() < .8 else f"{n} {rng.choice(('plus', 'moins', 'fois', 'divise par'))} {m}"
    return " ".join(f"{ask} {body}{end}".split()), kind


def _slip(rng, text):
    """Fautes ordinaires : lettre oubliée, doublée, inversée, ou écrite comme elle s'entend. Les nombres et unités restent."""
    for a, b in (("qu", "k"), ("ai", "e"), ("ph", "f"), ("ss", "s"), ("z", "s"), ("s'il", "sil"), ("d'", "d "), ("est", "e"), ("combien", "conbien"), ("quelle", "quel"), ("resistance", "rezistance"), ("tt", "t"), ("mm", "m"), ("ll", "l")):
        if a in text and rng.random() < .12:
            text = text.replace(a, b)
    words = text.split(" ")
    for _ in range(rng.choice((0, 0, 1, 1, 2, 3))):
        i = rng.randrange(len(words))
        w = words[i]
        if len(w) < 4 or re.search(r"\d", w):
            continue
        j = rng.randrange(1, len(w) - 1)
        words[i] = rng.choice((w[:j] + w[j + 1:], w[:j] + w[j] + w[j:], w[:j] + w[j + 1] + w[j] + w[j + 2:], w[:-1], w + "s"))
    return " ".join(words)


_task = {}


def task():
    """Toujours les mêmes phrases : même graine sur toutes les machines."""
    if not _task:
        rng, rows = random.Random("demandes:1"), {}
        while len(rows) < 24000:
            text, kind = _phrase(rng)
            text = _slip(rng, text)
            if len(text) <= LENGTH:
                rows[text] = KINDS.index(kind)
        _task.update({"name": NAME, "titre": TITLE, "length": LENGTH, "positions": 1, "classes": len(KINDS), **tasks_data._rows(NAME, ((q, encode(q), [k]) for q, k in sorted(rows.items())))})
        _task["valid"], _task["sealed"] = _task["valid"][:1500], _task["sealed"][:2000]
        tasks_data.register(_task)
    return _task


def templates():
    """Le sens d'une phrase ne dépend pas de la place des mots : ces modèles lisent des morceaux de mots, puis en font la moyenne."""
    base = {"adl": 1, "entrée": {"type": "octets", "longueur": LENGTH}, "sortie": {"positions": 1, "classes": len(KINDS)}, "entraînement": {"lr": 0.003, "pas": 1200, "lot": 96}}
    conv = lambda d, k: [{"op": "conv1d", "dim": d, "noyau": k}, {"op": "activation", "f": "relu"}]
    return [{**base, "nom": "morceaux-de-mots", "couches": [{"op": "embed_octets", "dim": 16}, *conv(96, 5), *conv(96, 3), {"op": "moyenne"}, {"op": "dense", "dim": 64}, {"op": "activation", "f": "relu"}]},
            {**base, "nom": "mots-courts", "couches": [{"op": "embed_octets", "dim": 16}, *conv(128, 7), {"op": "moyenne"}, {"op": "dense", "dim": 64}, {"op": "activation", "f": "relu"}]}]


# ------------------------------------------------------------------ l'examen : des phrases écrites à la main, jamais apprises
EXAM = {
    "couleurs": ("resistance marron noir rouge or", "c koi la valeur de la rezistance rouge rouge marron", "j'ai une résistance jaune violet orange, elle fait combien ?",
        "marron vert noir or ca vaut combien en ohm", "valeur resistence bleu gris rouge argent svp", "resistance avec anneau orange orange brun",
        "Quelle est la valeur d'une résistance vert, bleu, jaune, or ?", "rezistance roug roug maron conbien", "ma resistance a les bandes brun noir orange",
        "bleu gris marron dorée, ça donne quoi comme résistance", "lire résistance : rouge violet jaune or"),
    "tension": ("tension aux bornes d'une resistance de 220 ohm avec 20mA", "quel est la tention si jai 1kohm et 5 ma", "combien de volt dans 470 ohm avec 0.01 A", "U pour 100ohm et 0,5A ?",
        "calcule moi la tension : 330 ohms, 15 mA", "j'ai 2 A dans 6 ohm ça fait combien de volts", "tension avec 4,7 kohm et 2 ma stp", "si le courant est de 30 mA dans 150 ohm quelle tension"),
    "courant": ("quel courant passe dans 220 ohm sous 5V", "courant avec 12v et 1 kohm", "intensité dans une résistance de 470 ohms branchée en 9 V ?", "conbien d'ampere pour 230v et 46 ohm",
        "le couran qui pase dans 100 ohm en 5v", "une ampoule de 24 ohm sur du 12v tire combien d'amperes", "I pour 3.3V et 330 ohm", "courant 5v 250ohm"),
    "résistance": ("quelle résistance faut-il pour avoir 20 mA sous 5V ?", "resistance si jai 12v et 0.5a", "conbien d'ohm pour 9v et 30ma", "R avec 24 V et 2 A",
        "il me fau quelle rezistance pour 5v 10ma", "je veux limiter a 100ma sous 12v quelle resistance", "valeur de resistance pour 3,3 V et 1 mA", "quelle resistence pour 24v 40 ma"),
    "puissance": ("puissance pour 12V et 2A", "sa fait combien de watt 230v 10a", "quelle est la puisance d'un chargeur 5v 3a", "combien de watts consomme un truc de 24 volts et 500 mA ?",
        "watt pour 19.5v 3.34a", "un pc portable 20v 3.25a ca fait combien de watts", "puissance sous 48 volts 2.5 amperes", "radiateur 230v 8.7a conbien de watt"),
    "led": ("quelle résistance pour une LED rouge 2V 20mA sur du 12V ?", "resistance pour led 3v 20ma en 5v", "je veu branché une led 2.1v 15ma sur 9v quelle resistance il fau",
        "led 2v 10 mA alim 24v resistance ?", "resistance led bleue 3.2v 20ma pile 9v", "pour une led de 1,9 volts a 15 ma sur 5 volts je met quelle resistance"),
    "décimal": ("0xFF en décimal", "convertis 0b101101 en decimal", "0x1A3 sa fait combien", "le nombre hexadécimal 7F en décimal", "conbien vaut 0b1111", "traduis 0xBEEF en décimal",
        "que vaut 0b11001100", "hexa 2F en decimal"),
    "hexadécimal": ("255 en hexadécimal", "converti 4096 en hexa stp", "écris 48879 en hexadecimal", "sa donne quoi 1000 en hexa", "met 500 en hexadecimal", "65535 en hexa ca donne"),
    "binaire": ("42 en binaire", "converti moi 255 en binère", "écris le nombre 19 en binaire s'il te plaît", "sa fait quoi 128 en binaire", "10 en binaire c'est quoi", "passe 77 en binaire"),
    "pourcentage": ("15% de 240", "sa fait combien 20 % de 85", "7,5 pour cent de 1200 ?", "combien font 30% de 59.90", "conbien fait 12 pourcent de 340", "35% de 80 ca fait",
        "c'est combien 8 % de 1250", "10 pourcents de 89,90"),
    "calcul": ("combien font 12 x 8", "12,5*4", "1500/12 ca fait combien", "sa fait combien 128 + 256", "245 - 78 = ?", "conbien fait 17 fois 23", "(12+8)*3", "48 divisé par 6", "99 + 1",
        "3 fois 4,5 ?", "1024-256 egal combien", "combien 7 x 9"),
    "autre": ("crée un circuit avec une led 2v et une résistance de 220 ohm", "écris un programme Arduino qui lit les couleurs d'une résistance",
        "pourquoi ma resistance de 220 ohm chauffe sous 12v 2a ?", "explique moi la loi d'ohm avec 5v et 100 ohm", "20% de remise sur 50 euros", "j'ai 12 pommes et 8 poires",
        "quelle alimentation pour 3 led en 5v", "il fait 25 degrés", "rendez-vous le 12/06 à 15h", "mon pc a 32 go de ram et 16 go de vram", "le drapeau est bleu blanc rouge",
        "une robe rouge noir et or", "2+2=5 est ce vrai", "atlas version 0.63.1", "raconte l'histoire de 1984", "convertis ce fichier en pdf", "convertis 100 euros en dollars",
        "convertis 30 km en miles", "2 ohm c'est beaucoup ?", "fais une page web avec un fond noir, orange et rouge", "quelle est la capitale du portugal", "3 led qui imite un feu rouge",
        "donne moi 10 idées de prénoms", "quel est le plus grand entre 9.11 et 9.9", "4 fois par jour c'est trop ?", "resistance au froid d'un pneu", "la résistance pendant la guerre de 39-45",
        "tension 12/8 c'est bien ?", "ma tension est de 14 9 est ce grave", "un moteur 12v 2a peut il tourner en 24v", "crée un pcb 5v 2a", "puissance de la france en 1914",
        "écris un script qui convertit 255 en hexa", "le port 8080 est utilisé", "code 1234", "ouvre le port 11434", "ajoute 5 minutes", "le 06 12 34 56 78", "calcule la tva a 20% sur 150 ht",
        "il reste 20% de batterie sur mon pc", "de 9h à 17h", "resistance rouge", "traduis three hundred fifty", "met le volume a 30%", "prends 220 ohm plutot que 330 ohm", "led 5v 20ma",
        "une batterie de 12v 7ah dure combien avec 2a", "quel fusible pour 230v 10a", "mon écran fait 1920x1080", "un format 16/9", "remplace 3*4 par 5*6 dans mon code",
        "la prise 230v 16a est grillée", "mon chargeur 5v 2a est lent", "achete moi un fusible 250v 3a", "un moteur 12v fait du bruit avec 220 ohm", "le rouge et le noir, stendhal",
        "tableau rouge vert bleu en rgb", "traduis bleu blanc rouge en anglais", "0x comme prefixe ca veut dire quoi", "error 0x80070005 windows", "j'ai l'erreur 0x0000007b", "10 en anglais",
        "75% des gens dorment mal", "50% de chance de pluie sur 3 jours", "un match 3-2", "psg 4 - 1 om", "24/7 c'est quoi", "iphone 15 ou 16", "le 1/2 finale",
        "resistance 4 ohm haut parleur 50w", "la led rouge du boitier clignote en 5v 20ma", "batterie 3.7v 2000ma pour quel telephone", "prends 2 cafés et 3 thés", "5 x 20 min de sport",
        "vis 4x40", "planche 200x60"),
}


# ------------------------------------------------------------------ lecture du réseau sans PyTorch
def _forward(layers, w, prefix, x):
    """Le même calcul que PyTorch, avec numpy, pour les couches de ``templates`` et de leurs croissances."""
    import numpy as np
    for i, L in enumerate(layers):
        op, key = L["op"], f"{prefix}.{i}"
        if op == "embed_octets":
            x = w[key + ".e.weight"][x].T
        elif op == "conv1d":
            k = int(L.get("noyau", 3))
            seen = np.lib.stride_tricks.sliding_window_view(np.pad(x, ((0, 0), (k // 2, k // 2))), k, axis=1)
            x = np.einsum("oik,ilk->ol", w[key + ".weight"], seen, optimize=True) + w[key + ".bias"][:, None]
        elif op == "moyenne":
            x = x.mean(1)
        elif op == "dense":
            x = w[key + ".weight"] @ x + w[key + ".bias"]
        elif op == "activation" and L["f"] == "relu":
            x = np.maximum(x, 0)
        elif op == "résiduel":
            x = x + _forward(L["corps"], w, key + ".body", x)
        else:
            raise ValueError(f"Couche « {op} » pas encore lisible dans le chat.")
    return x


def recognize(net, q):
    """(genre, certitude) pour une phrase déjà passée par ``clean``."""
    import numpy as np
    x = _forward(net["spec"]["couches"], net["poids"], "body", np.array(encode(q)))
    x = net["poids"]["head.weight"] @ x + net["poids"]["head.bias"]
    p = np.exp(x - x.max())
    # Un calcul impossible avec cette phrase est écarté d'office : sans ampères, elle ne demande pas une tension.
    p = p * np.array([k == "autre" or solve(k, q) is not None for k in KINDS])
    i = int(p.argmax())
    return KINDS[i], float(p[i] / max(p.sum(), 1e-12))


# Des mots qui annoncent un autre travail qu'un calcul : quoi qu'en dise le réseau, l'IA répond.
OTHER_WORK = re.compile(r"\b(?:natif|native|proc|ecri[st]?\s+(?:un|une|moi)|programme|script|code(?!\s+(?:couleur|des))|arduino|python|pourquoi|expliqu\w*|circuit|pcb|page|image|photo|ecran|format|pixels?|dessin\w*|cours|fichier|version|port|euros?|dollars?|heures?)\b")


# Autour d'un calcul, d'un pourcentage ou d'une conversion, seuls ces mots sont attendus. « vis 4x40 » ou « erreur 0x7b » n'en sont pas.
ASKING = ("combien", "fait", "font", "donne", "donnes", "moi", "calcule", "calculer", "calcul", "quel", "quelle", "est", "sont", "egal", "egale", "resultat", "valeur", "vaut", "valent", "convertis", "convertir", "converti", "conversion", "transforme",
          "ecris", "ecrit", "ecrire", "passe", "met", "mets", "mettre", "traduis", "trouve", "nombre", "chiffre", "decimal", "hexa", "hexadecimal", "binaire", "base", "pourcent", "pourcents", "cent", "pour", "fois", "divise", "multiplie", "plus", "moins",
          "quoi", "peux", "veux", "savoir", "dire", "besoin", "plait", "merci", "bonjour", "salut", "stp", "svp", "vers", "dans", "avec", "comme", "aide", "dis", "sur", "par", "que", "qui", "ca", "cela", "representation", "equivalent")


def _only_asks(q):
    for w in re.findall(r"[a-z]{4,}", re.sub(r"\b0x[0-9a-f]+\b|\b0b[01]+\b|\b(?=[a-f]*\d)[0-9a-f]+\b", " ", q)):
        if w not in ASKING and not difflib.get_close_matches(w, ASKING, 1, .72):
            return False
    return not re.search(r"\b(?:vis|bus|psg|om|km|kg|cm|mm|rue|min|ans|go|mo|cl|ip|age)\b", q)


def solve(kind, q):
    """(résultat, calcul posé) ou None."""
    if kind not in SOLVE or OTHER_WORK.search(q) or kind in ("calcul", "pourcentage", "décimal", "hexadécimal", "binaire") and not _only_asks(q):
        return None
    return SOLVE[kind](q)


def exam(guess):
    """Passe les phrases écrites à la main. ``guess(q)`` rend un genre, ou « autre » s'il doute."""
    good = wrong = total = 0
    for kind, rows in EXAM.items():
        for text in rows:
            q = clean(text)
            said = guess(q)
            got = solve(said, q)
            total += kind != "autre"
            if got and said == kind:
                good += 1
            elif got:
                wrong += 1
    return {"bonnes": good, "fausses": wrong, "sur": total}


# ------------------------------------------------------------------ mise en service
def _file(store):
    """À côté de la base : le moteur de fond, qui écrit, et le chat, qui lit, trouvent toujours le même fichier."""
    return Path(store.path).parent / "demandes.npz"


def publish(store, dnge):
    """Prépare le réseau pour le chat s'il réussit l'examen. Un échec laisse en place celui d'avant."""
    import numpy as np
    row = dnge.active(NAME)
    if not row:
        return None
    model, spec, _ = dnge.load(row["id"])
    net = {"spec": {"couches": spec["couches"]}, "poids": {k: v.numpy() for k, v in model.state_dict().items()}}
    before = store.get_meta("demandes_bilan", {}) or {}

    def at(level):
        def guess(q):
            kind, sure = recognize(net, q)
            return kind if sure >= level else "autre"
        return exam(guess)
    try:
        for level in LEVELS:
            mine = at(level)
            if not mine["fausses"]:
                break
    except ValueError as exc:
        store.log("dnge", f"« {TITLE} » : {exc} Le réseau précédent continue.")
        return None
    plain = exam(rule)
    ok = not mine["fausses"] and mine["bonnes"] > plain["bonnes"] and (not before.get("utilisé") or mine["bonnes"] > before["réseau"]["bonnes"])
    if ok:
        path = _file(store)
        tmp = path.with_suffix(".tmp.npz")
        np.savez(tmp, spec=json.dumps(net["spec"]), id=row["id"], seuil=level, **{"w:" + k: v for k, v in net["poids"].items()})
        tmp.replace(path)
        store.set_meta("demandes_bilan", {"ts": time.time(), "id": row["id"], "réseau": mine, "mots": plain, "utilisé": True})
        store.log("dnge", f"« {TITLE} » en service dans le chat : {mine['bonnes']} phrases reconnues sur {mine['sur']} à l'examen écrit à la main, aucune réponse fausse. Avec de simples mots-clés : {plain['bonnes']}, et {plain['fausses']} réponses fausses.")
    elif not before.get("utilisé"):
        store.set_meta("demandes_bilan", {"ts": time.time(), "id": row["id"], "réseau": mine, "mots": plain, "utilisé": False})
        store.log("dnge", f"« {TITLE} » pas encore en service : {mine['bonnes']} phrases reconnues sur {mine['sur']}, {mine['fausses']} réponses fausses. Il doit n'en faire aucune.")
    return {**mine, "utilisé": ok}


def build(store, dnge):
    task()
    r = dnge.create_for(NAME, "servir dans le chat", candidates=templates())
    return {**r, "examen": publish(store, dnge)}


def keep_better(store, dnge, nid, accepted):
    """Après une croissance : ce réseau-ci se juge sur les phrases écrites à la main, pas sur ses phrases d'entraînement."""
    was = store.get_meta("demandes_bilan", {}) or {}
    if not was.get("utilisé"):                              # pas encore dans le chat : la règle habituelle décide, et il retente l'examen
        publish(store, dnge)
        return accepted
    now = dnge.active(NAME)
    if not now or now["id"] not in (nid, was["id"]):         # changé ou éteint par la personne pendant l'entraînement : son choix reste
        return False
    dnge.activate(nid, "essai à l'examen écrit à la main")
    if (publish(store, dnge) or {}).get("utilisé"):
        return True
    dnge.activate(was["id"], "il reconnaît mieux les phrases écrites à la main")
    store.execute("UPDATE networks SET state='rejeté' WHERE id=?", (nid,))
    return False


def repair(store, dnge):
    """Base reprise d'une sauvegarde sans ce fichier : il est refait à partir du réseau en service, sans nouvel entraînement."""
    if (store.get_meta("demandes_bilan", {}) or {}).get("utilisé") and not _file(store).is_file() and dnge.active(NAME):
        store.set_meta("demandes_bilan", {})
        return publish(store, dnge)


def score(store):
    """Part des phrases de l'examen reconnues par le réseau en service : c'est elle qui dit s'il faut encore l'agrandir."""
    r = (store.get_meta("demandes_bilan", {}) or {}).get("réseau")
    return r["bonnes"] / r["sur"] if r else 0


class Reader:
    """Côté chat : garde le réseau en mémoire et répond quand il est sûr."""

    def __init__(self, store):
        self.store, self.path, self.stamp, self.net = store, _file(store), None, None

    def load(self):
        import numpy as np
        try:
            stamp = self.path.stat().st_mtime_ns
            if stamp != self.stamp:
                with np.load(self.path, allow_pickle=False) as z:
                    self.net = {"id": int(z["id"]), "seuil": float(z["seuil"]), "spec": json.loads(str(z["spec"])), "poids": {k[2:]: z[k] for k in z.files if k.startswith("w:")}}
                self.stamp = stamp
        except (OSError, ValueError, KeyError):
            self.net = None
        return self.net

    def answer(self, text):
        """(réponse, informations) ou None : l'IA répond alors comme d'habitude."""
        q = clean(text)
        if not q or len(q) > LENGTH or "\n" in str(text).strip() or not re.search(r"\d|" + "|".join(n[:4] for n in COLORS), q) or eteint.off(self.store, "réseau:" + NAME) or not self.load():
            return None
        try:
            kind, sure = recognize(self.net, q)
        except (ValueError, KeyError, IndexError):          # fichier d'une autre version : on s'en passe
            return None
        got = solve(kind, q) if sure >= self.net["seuil"] else None
        if not got:
            return None
        try:
            self.store.set_meta("demandes_servi", int(self.store.get_meta("demandes_servi", 0) or 0) + 1)     # un compte, jamais la phrase
        except sqlite3.Error:                               # base occupée par un entraînement : la réponse passe avant le compteur
            pass
        return f"{got[0]}\n\n{got[1]}", {"réseau": self.net["id"], "genre": kind, "certitude": round(sure, 3)}
