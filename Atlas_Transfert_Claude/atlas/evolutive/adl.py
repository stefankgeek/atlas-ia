"""ADL — Atlas Design Language : le langage dans lequel ATLAS décrit et invente ses réseaux.

Une architecture ADL est un document JSON validé, jamais du code exécuté :

    {"adl": 1, "nom": "additionneur",
     "entrée": {"type": "octets", "longueur": 8},
     "sortie": {"positions": 3, "classes": 10},
     "couches": [{"op": "embed_octets", "dim": 16}, {"op": "aplatir"},
                 {"op": "dense", "dim": 64}, {"op": "activation", "f": "gelu"}],
     "entraînement": {"lr": 0.003, "pas": 600, "lot": 128}}

Les opérations sont prises dans une liste autorisée. ANRE peut inventer de nouvelles fonctions
d'activation sous forme de formules (arbres d'opérations mathématiques autorisées, inspiration
AutoML-Zero). Une formule validée et victorieuse devient un nouveau mot du langage (table ops).
"""
import copy
import hashlib
import json
import math

OPS = {"embed_octets", "aplatir", "moyenne", "gru", "conv1d", "dense", "activation", "norme", "résiduel", "porte", "attention", "abandon", "liaison"}
ACTIVATIONS = {"relu", "gelu", "tanh", "silu", "sigmoid", "identité"}
F_UNARY = {"neg", "abs", "sin", "cos", "tanh", "sigmoid", "exp", "log1p_abs", "carré", "relu"}
F_BINARY = {"add", "sub", "mul", "max", "min"}
MAX_FORMULA_DEPTH = 6     # garde-fou de validité numérique, pas de plafond de taille de réseau
MAX_LINK_DEPTH = 3        # un réseau relié à un réseau lui-même relié… : au-delà, la copie grossirait sans fin
WINDOWS = 6               # endroits du texte, au plus, où un réseau relié est appliqué


class ADLError(ValueError):
    pass


# ------------------------------------------------------------------ formules d'activation
def check_formula(f, depth=0):
    if depth > MAX_FORMULA_DEPTH:
        raise ADLError("Formule trop profonde.")
    if f == "x":
        return
    if isinstance(f, (int, float)) and not isinstance(f, bool):
        if not math.isfinite(f) or abs(f) > 100:
            raise ADLError("Constante de formule invalide.")
        return
    if not isinstance(f, list) or not f:
        raise ADLError("Formule invalide.")
    op, args = f[0], f[1:]
    if op in F_UNARY and len(args) == 1:
        check_formula(args[0], depth + 1)
    elif op in F_BINARY and len(args) == 2:
        for a in args:
            check_formula(a, depth + 1)
    else:
        raise ADLError(f"Opération de formule non autorisée : {op}")


def formula_text(f):
    if f == "x":
        return "x"
    if isinstance(f, (int, float)):
        return f"{f:g}"
    op, args = f[0], [formula_text(a) for a in f[1:]]
    sym = {"add": "+", "sub": "−", "mul": "×"}
    if op in sym:
        return f"({args[0]} {sym[op]} {args[1]})"
    return f"{op}({', '.join(args)})"


def eval_formula(f, x):
    import torch
    if f == "x":
        return x
    if isinstance(f, (int, float)):
        return torch.full_like(x, float(f))
    op, a = f[0], [eval_formula(g, x) for g in f[1:]]
    if op == "neg": return -a[0]
    if op == "abs": return a[0].abs()
    if op == "sin": return torch.sin(a[0])
    if op == "cos": return torch.cos(a[0])
    if op == "tanh": return torch.tanh(a[0])
    if op == "sigmoid": return torch.sigmoid(a[0])
    if op == "exp": return torch.exp(a[0].clamp(-20, 20))
    if op == "log1p_abs": return torch.log1p(a[0].abs())
    if op == "carré": return a[0] * a[0]
    if op == "relu": return torch.relu(a[0])
    if op == "add": return a[0] + a[1]
    if op == "sub": return a[0] - a[1]
    if op == "mul": return a[0] * a[1]
    if op == "max": return torch.maximum(a[0], a[1])
    if op == "min": return torch.minimum(a[0], a[1])
    raise ADLError(op)


# ------------------------------------------------------------------ validation et inférence de forme
def validate(spec, known_ops=None):
    """Vérifie la structure et calcule les formes. Retourne la spécification normalisée."""
    known_ops = known_ops or {}
    if not isinstance(spec, dict) or spec.get("adl") != 1:
        raise ADLError("Document ADL version 1 attendu.")
    spec = copy.deepcopy(spec)
    ent = spec.get("entrée") or {}
    if ent.get("type") != "octets" or not 1 <= int(ent.get("longueur", 0)) <= 65536:
        raise ADLError("Entrée : {type: octets, longueur} attendue.")
    out = spec.get("sortie") or {}
    if not 1 <= int(out.get("positions", 0)) <= 4096 or not 2 <= int(out.get("classes", 0)) <= 65536:
        raise ADLError("Sortie : positions et classes attendues.")
    layers = spec.get("couches")
    if not isinstance(layers, list) or not layers:
        raise ADLError("Au moins une couche.")
    shape = ("octets", int(ent["longueur"]))
    shape = _walk(layers, shape, known_ops)
    if shape[0] == "seq":
        raise ADLError("La dernière couche doit produire un vecteur (aplatir, moyenne ou gru).")
    tr = spec.setdefault("entraînement", {})
    tr.setdefault("lr", 0.003)
    tr.setdefault("pas", 600)
    tr.setdefault("lot", 128)
    if not (1e-5 <= float(tr["lr"]) <= 1 and 1 <= int(tr["pas"]) and 1 <= int(tr["lot"]) <= 65536):
        raise ADLError("Paramètres d'entraînement invalides.")
    spec["_forme_finale"] = shape[1]
    return spec


def link_depth(layers):
    """Liaisons emboîtées : 0 sans liaison, 1 pour un réseau relié à un réseau simple."""
    return max([0] + [link_depth(x["corps"]) if x["op"] == "résiduel" else 1 + link_depth(x["couches"]) if x["op"] == "liaison" else 0 for x in layers])


def links(layers):
    """Liaisons de ce réseau, sans celles que ses réseaux reliés ont eux-mêmes."""
    return [y for x in layers for y in ([x] if x["op"] == "liaison" else links(x["corps"]) if x["op"] == "résiduel" else [])]


def windows(length, own):
    """Combien de fois appliquer un réseau qui lit ``own`` octets sur un texte de ``length`` octets."""
    return min(WINDOWS, max(1, length - own + 1))


def _walk(layers, shape, known_ops, depth=0):
    for L in layers:
        if not isinstance(L, dict) or L.get("op") not in OPS:
            raise ADLError(f"Opération non autorisée : {L.get('op') if isinstance(L, dict) else L}")
        op = L["op"]
        kind, dim = shape[0], shape[1]
        if op == "embed_octets":
            if kind != "octets":
                raise ADLError("embed_octets doit être la première couche.")
            d = _dim(L)
            shape = ("seq", d, dim)       # (seq, canaux, longueur)
        elif kind == "octets":
            raise ADLError("La première couche doit être embed_octets.")
        elif op == "aplatir":
            _need(kind, "seq", op)
            shape = ("vec", shape[1] * shape[2])
        elif op == "moyenne":
            _need(kind, "seq", op)
            shape = ("vec", shape[1])
        elif op == "gru":
            _need(kind, "seq", op)
            shape = ("vec", _dim(L))
        elif op == "conv1d":
            _need(kind, "seq", op)
            k = int(L.get("noyau", 3))
            if not 1 <= k <= 31 or k % 2 == 0:
                raise ADLError("Noyau de convolution impair entre 1 et 31.")
            shape = ("seq", _dim(L), shape[2])
        elif op == "attention":
            _need(kind, "seq", op)
            h = int(L.get("têtes", 1))
            if h < 1 or shape[1] % h:
                raise ADLError("Le nombre de têtes doit diviser la dimension.")
        elif op == "dense":
            _need(kind, "vec", op)
            shape = ("vec", _dim(L))
        elif op == "porte":
            pass
        elif op == "activation":
            f = L.get("f")
            if isinstance(f, dict):
                check_formula(f.get("formule"))
            elif f not in ACTIVATIONS and f not in known_ops:
                raise ADLError(f"Activation inconnue : {f}")
        elif op in ("norme", "abandon"):
            if op == "abandon" and not 0 <= float(L.get("p", 0.1)) < 1:
                raise ADLError("Taux d'abandon entre 0 et 1.")
        elif op == "résiduel":
            inner = _walk(L.get("corps") or [], shape, known_ops, depth)
            if inner[:2] != shape[:2]:
                raise ADLError("Le corps d'un bloc résiduel doit conserver la forme.")
        elif op == "liaison":
            _need(kind, "vec", op)
            if depth >= MAX_LINK_DEPTH:
                raise ADLError("Trop de liaisons emboîtées.")
            if not 1 <= int(L.get("longueur", 0)) <= 65536 or not 1 <= int(L.get("fenêtres", 0)) <= WINDOWS:
                raise ADLError("Liaison : longueur et fenêtres attendues.")
            inner = _walk(L.get("couches") or [], ("octets", int(L["longueur"])), known_ops, depth + 1)
            _need(inner[0], "vec", op)
            shape = ("vec", inner[1] * int(L["fenêtres"]))
    return shape


def _need(kind, want, op):
    if kind != want:
        raise ADLError(f"{op} demande une entrée {'séquence' if want == 'seq' else 'vecteur'}.")


def _dim(L):
    d = int(L.get("dim", 0))
    if d < 1:
        raise ADLError("Dimension positive attendue.")
    return d


def canonical(spec):
    s = {k: v for k, v in spec.items() if k not in ("nom", "_forme_finale")}
    return json.dumps(s, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def digest(spec):
    return hashlib.sha256(canonical(spec).encode()).hexdigest()[:16]


# ------------------------------------------------------------------ compilation PyTorch
def compile(spec, known_ops=None):
    import torch
    from torch import nn
    known_ops = known_ops or {}
    spec = validate(spec, known_ops)

    class Act(nn.Module):
        def __init__(self, f):
            super().__init__()
            self.f = f

        def forward(self, x):
            f = self.f
            if isinstance(f, dict):
                return eval_formula(f["formule"], x)
            if f in known_ops:
                return eval_formula(known_ops[f], x)
            return {"relu": torch.relu, "gelu": nn.functional.gelu, "tanh": torch.tanh, "silu": nn.functional.silu,
                    "sigmoid": torch.sigmoid, "identité": lambda v: v}[f](x)

    class Embed(nn.Module):
        def __init__(self, d):
            super().__init__()
            self.e = nn.Embedding(256, d)

        def forward(self, x):          # (B, L) octets -> (B, d, L)
            return self.e(x).transpose(1, 2)

    class Flatten(nn.Module):
        def forward(self, x):
            return x.flatten(1)

    class Mean(nn.Module):
        def forward(self, x):
            return x.mean(2)

    class GRU(nn.Module):
        def __init__(self, i, d):
            super().__init__()
            self.g = nn.GRU(i, d, batch_first=True)

        def forward(self, x):
            return self.g(x.transpose(1, 2))[1][-1]

    class Attn(nn.Module):
        def __init__(self, d, h):
            super().__init__()
            self.a = nn.MultiheadAttention(d, h, batch_first=True)

        def forward(self, x):
            t = x.transpose(1, 2)
            return (t + self.a(t, t, t, need_weights=False)[0]).transpose(1, 2)

    class SeqNorm(nn.Module):
        def __init__(self, d):
            super().__init__()
            self.n = nn.LayerNorm(d)

        def forward(self, x):
            return self.n(x.transpose(1, 2)).transpose(1, 2)

    class Gate(nn.Module):
        def __init__(self, d, seq):
            super().__init__()
            self.seq = seq
            self.l = nn.Linear(d, d)

        def forward(self, x):
            if self.seq:
                t = x.transpose(1, 2)
                return (t * torch.sigmoid(self.l(t))).transpose(1, 2)
            return x * torch.sigmoid(self.l(x))

    class Residual(nn.Module):
        def __init__(self, body):
            super().__init__()
            self.body = body

        def forward(self, x):
            return x + self.body(x)

    class Link(nn.Module):
        """La copie d'un autre réseau, qui lit le même texte. Elle s'adapte pendant l'entraînement ; l'original n'est jamais touché."""

        def __init__(self, body, own, count):
            super().__init__()
            self.body, self.own, self.count, self.raw = body, own, count, None

        def forward(self, _):
            x = self.raw
            if x.shape[1] < self.own:
                x = nn.functional.pad(x, (0, self.own - x.shape[1]), value=32)          # espaces, comme dans les exercices
            room = x.shape[1] - self.own
            starts = [round(i * room / max(1, self.count - 1)) for i in range(self.count)]
            cut = torch.stack([x[:, s:s + self.own] for s in starts], 1).flatten(0, 1)
            return read(self.body, cut).reshape(x.shape[0], -1)

    def read(body, x):
        """Passe le texte d'origine aux liaisons de ce réseau, puis le calcule."""
        todo = [body]
        while todo:
            for m in todo.pop().children():
                if isinstance(m, Link):
                    m.raw = x
                else:
                    todo.append(m)
        return body(x)

    def build(layers, shape):
        mods = []
        for L in layers:
            op = L["op"]
            if op == "embed_octets":
                mods.append(Embed(L["dim"]))
                shape = ("seq", L["dim"], shape[1])
            elif op == "aplatir":
                mods.append(Flatten())
                shape = ("vec", shape[1] * shape[2])
            elif op == "moyenne":
                mods.append(Mean())
                shape = ("vec", shape[1])
            elif op == "gru":
                mods.append(GRU(shape[1], L["dim"]))
                shape = ("vec", L["dim"])
            elif op == "conv1d":
                k = int(L.get("noyau", 3))
                mods.append(nn.Conv1d(shape[1], L["dim"], k, padding=k // 2))
                shape = ("seq", L["dim"], shape[2])
            elif op == "attention":
                mods.append(Attn(shape[1], int(L.get("têtes", 1))))
            elif op == "dense":
                lin = nn.Linear(shape[1], L["dim"])
                if L.get("init") == "zéro":
                    nn.init.zeros_(lin.weight)
                    nn.init.zeros_(lin.bias)
                mods.append(lin)
                shape = ("vec", L["dim"])
            elif op == "activation":
                mods.append(Act(L["f"]))
            elif op == "norme":
                mods.append(SeqNorm(shape[1]) if shape[0] == "seq" else nn.LayerNorm(shape[1]))
            elif op == "abandon":
                mods.append(nn.Dropout(float(L.get("p", 0.1))))
            elif op == "porte":
                mods.append(Gate(shape[1], shape[0] == "seq"))
            elif op == "résiduel":
                body, _ = build(L["corps"], shape)
                mods.append(Residual(body))
            elif op == "liaison":
                body, inner = build(L["couches"], ("octets", int(L["longueur"])))
                mods.append(Link(body, int(L["longueur"]), int(L["fenêtres"])))
                shape = ("vec", inner[1] * int(L["fenêtres"]))
        return nn.Sequential(*mods), shape

    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.body, shape = build(spec["couches"], ("octets", spec["entrée"]["longueur"]))
            self.P, self.C = spec["sortie"]["positions"], spec["sortie"]["classes"]
            self.head = nn.Linear(shape[1], self.P * self.C)

        def forward(self, x):
            return self.head(read(self.body, x)).view(x.shape[0], self.P, self.C)
    return Net()


def count_params(model):
    return sum(p.numel() for p in model.parameters())


# ------------------------------------------------------------------ explication en français
def explain(spec, known_ops=None):
    spec = validate(spec, known_ops)
    parts = []
    for L in spec["couches"]:
        parts.append(_explain_layer(L, known_ops or {}))
    tr = spec.get("entraînement", {})
    return (f"Entrée : {spec['entrée']['longueur']} octets bruts (aucun tokenizer). "
            + " → ".join(parts)
            + f" → sortie de {spec['sortie']['positions']} position(s) à {spec['sortie']['classes']} classes. "
            + f"Entraînement : {tr.get('pas')} pas, lots de {tr.get('lot')}, taux d'apprentissage {tr.get('lr')}.")


def _explain_layer(L, known_ops):
    op = L["op"]
    if op == "embed_octets": return f"chaque octet devient un vecteur de {L['dim']} nombres"
    if op == "aplatir": return "les vecteurs sont mis bout à bout"
    if op == "moyenne": return "moyenne sur la séquence"
    if op == "gru": return f"lecture séquentielle récurrente (GRU, mémoire de {L['dim']})"
    if op == "conv1d": return f"convolution sur {L.get('noyau', 3)} octets voisins ({L['dim']} filtres)"
    if op == "attention": return f"attention entre positions ({L.get('têtes', 1)} tête(s))"
    if op == "dense": return f"couche dense de {L['dim']} neurones" + (" initialisée à zéro" if L.get("init") == "zéro" else "")
    if op == "activation":
        f = L["f"]
        if isinstance(f, dict): return f"activation inventée f(x) = {formula_text(f['formule'])}"
        if f in known_ops: return f"activation {f} (inventée par ANRE) f(x) = {formula_text(known_ops[f])}"
        return f"activation {f}"
    if op == "norme": return "normalisation"
    if op == "abandon": return f"abandon aléatoire {L.get('p', 0.1)}"
    if op == "porte": return "porte multiplicative (le réseau choisit ce qu'il laisse passer)"
    if op == "liaison": return f"liaison avec le réseau « {L.get('domaine', '?')} » : sa copie lit le même texte"
    if op == "résiduel": return "bloc résiduel [" + " → ".join(_explain_layer(x, known_ops) for x in L["corps"]) + "] ajouté à son entrée"
    return op
