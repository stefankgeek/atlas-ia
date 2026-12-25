"""Format de texte des fichiers KiCad (listes entre parenthèses) : lire, écrire, et sortir un symbole complet d'une bibliothèque."""
import re

TOKEN = re.compile(r'\s*(?:(\()|(\))|"((?:[^"\\]|\\.)*)"|([^\s()"]+))')
UNESCAPE = {"n": "\n", "t": "\t", "r": "\r"}


class Q(str):
    """Texte entre guillemets : KiCad distingue « yes » de yes."""


def loads(text):
    stack, out, i, end = [], None, 0, len(text.rstrip())
    while i < end:
        m = TOKEN.match(text, i)
        if not m:
            raise ValueError("Fichier KiCad illisible.")
        i = m.end()
        if m[1]:
            stack.append([])
            continue
        if m[2]:
            if not stack:
                raise ValueError("Fichier KiCad illisible.")
            item = stack.pop()
            if not stack:
                out = item
                break
        else:
            item = m[4] if m[4] is not None else Q(re.sub(r"\\(.)", lambda e: UNESCAPE.get(e[1], e[1]), m[3]))
        if not stack:
            raise ValueError("Fichier KiCad illisible.")
        stack[-1].append(item)
    if out is None or stack:
        raise ValueError("Fichier KiCad incomplet.")
    return out


def quote(text):
    return '"' + str(text).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "").replace("\t", " ") + '"'


def dumps(node, level=0):
    if isinstance(node, list):
        if any(isinstance(x, list) for x in node):
            pad = "\n" + "\t" * (level + 1)
            return "(" + "".join((pad if isinstance(x, list) else " " if i else "") + dumps(x, level + 1) for i, x in enumerate(node)) + "\n" + "\t" * level + ")"
        return "(" + " ".join(dumps(x) for x in node) + ")"
    if isinstance(node, Q):
        return quote(node)
    if isinstance(node, float):
        return f"{node:.4f}".rstrip("0").rstrip(".")
    return str(node)


def children(node, key):
    return [x for x in node if isinstance(x, list) and x and x[0] == key]


def child(node, key):
    return next(iter(children(node, key)), None)


def symbol(library, lib, name):
    """Symbole autonome « lib:name » : un symbole dérivé (« extends ») reçoit le dessin et les broches de son parent."""
    table = {s[1]: s for s in children(library, "symbol")}
    if name not in table:
        raise ValueError(f"Le symbole {lib}:{name} n'existe pas dans cette version de KiCad.")
    own = table[name]
    ext = child(own, "extends")
    if not ext:
        base = own
    else:
        parent = symbol(library, lib, ext[1])
        props = {p[1]: p for p in children(own, "property")}
        base, seen = [], set()
        for x in parent:
            if isinstance(x, list) and x and x[0] == "property":
                seen.add(x[1])
                x = props.get(x[1], x)
            base.append(x)
        at = max((i for i, x in enumerate(base) if isinstance(x, list) and x[0] == "property"), default=1) + 1
        base[at:at] = [p for k, p in props.items() if k not in seen]
        old = ext[1]
        base = [[x[0], Q(name + x[1][len(old):]), *x[2:]] if isinstance(x, list) and x[0] == "symbol" else x for x in base]
    return [base[0], Q(f"{lib}:{name}"), *base[2:]]


def pins(sym):
    """Broches d'un symbole : numéro, nom, rôle électrique, unité, position et direction vers l'extérieur."""
    out = []
    for unit in children(sym, "symbol"):
        number, style = (int(x) for x in unit[1].rsplit("_", 2)[1:])
        if style > 1:                       # second dessin (style De Morgan) : mêmes broches
            continue
        for p in children(unit, "pin"):
            x, y, *angle = (float(v) for v in child(p, "at")[1:])
            out.append({"num": str(child(p, "number")[1]), "name": str(child(p, "name")[1]), "role": p[1], "unit": number,
                        "x": x, "y": y, "angle": int(angle[0]) if angle else 0})
    return out


def units(sym):
    return sorted({int(u[1].rsplit("_", 2)[1]) for u in children(sym, "symbol")} - {0}) or [1]
