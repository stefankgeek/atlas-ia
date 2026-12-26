"""Lecture de l'en-tête d'un fichier GGUF : ses réglages et la liste de ses tableaux, sans charger les poids."""
import struct

SIMPLE = {0: "B", 1: "b", 2: "H", 3: "h", 4: "I", 5: "i", 6: "f", 7: "?", 10: "Q", 11: "q", 12: "d"}
TEXT, ARRAY = 8, 9
KEPT = 8                # premiers éléments gardés d'une longue liste : le vocabulaire n'a pas d'intérêt ici
TABLES = ("per_layer_token_embd.weight",)       # tables consultées ligne par ligne : llama.cpp les laisse sur le disque


def header(stream):
    settings, rows = _header(stream)
    return settings, [r[:3] for r in rows]


def _header(stream):
    """(réglages, [(nom, dimensions, type, position)]). ``stream`` est un fichier ouvert en binaire. Lève ValueError si ce n'est pas un GGUF complet."""
    def take(n):
        data = stream.read(n)
        if len(data) != n:
            raise ValueError("Fichier GGUF incomplet.")
        return data

    def number(code):
        return struct.unpack("<" + code, take(struct.calcsize("<" + code)))[0]

    def text():
        n = number("Q")
        if n > 50_000_000:
            raise ValueError("Fichier GGUF abîmé.")
        return take(n).decode("utf-8", "replace")

    def value(kind):
        if kind == TEXT:
            return text()
        if kind == ARRAY:
            inner, n = number("I"), number("Q")
            if n > 50_000_000:
                raise ValueError("Fichier GGUF abîmé.")
            if inner in SIMPLE:
                raw, code = take(n * struct.calcsize("<" + SIMPLE[inner])), "<" + SIMPLE[inner]
                return [x[0] for x in struct.iter_unpack(code, raw[:KEPT * struct.calcsize(code)])]
            return [x for i, x in ((i, value(inner)) for i in range(n)) if i < KEPT]
        if kind not in SIMPLE:
            raise ValueError("Fichier GGUF abîmé.")
        return number(SIMPLE[kind])

    if take(4) != b"GGUF":
        raise ValueError("Ce n'est pas un fichier GGUF.")
    if number("I") < 2:
        raise ValueError("Ce fichier GGUF est trop ancien.")
    tensors, keys = number("Q"), number("Q")
    if tensors > 1_000_000 or keys > 100_000:
        raise ValueError("Fichier GGUF abîmé.")
    settings = {}
    for _ in range(keys):
        name = text()
        settings[name] = value(number("I"))
    rows = []
    for _ in range(tensors):
        name = text()
        dims = [number("Q") for _ in range(min(number("I"), 8))]
        rows.append((name, dims, number("I"), number("Q")))
    return settings, rows


def sizes(path):
    """(réglages, {nom du tableau: octets}) : la place que prend chaque tableau, d'après sa position dans le fichier."""
    with open(path, "rb") as f:
        settings, rows = _header(f)
        begin, align = f.tell(), max(1, int(settings.get("general.alignment") or 32))
        data = f.seek(0, 2) - -(-begin // align) * align
    order = sorted(rows, key=lambda r: r[3])
    ends = [r[3] for r in order[1:]] + [data]
    return settings, {r[0]: max(0, e - r[3]) for r, e in zip(order, ends)}


def only_tables(stream):
    """Vrai si ce fichier ne contient que des tables laissées sur le disque : il ne compte pas dans la mémoire nécessaire."""
    try:
        rows = header(stream)[1]
    except ValueError:
        return False
    return bool(rows) and all(name in TABLES for name, _, _ in rows)
