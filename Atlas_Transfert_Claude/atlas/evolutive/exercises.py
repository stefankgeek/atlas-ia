"""Générateurs d'exercices vérifiables : la vérité ne dépend d'aucun LLM.

Chaque domaine a des niveaux de difficulté croissants. Pour chaque (domaine, niveau), un jeu de
test scellé est tiré d'une plage de graines réservée ; son empreinte est figée, et les exercices
d'entraînement qui tomberaient dessus sont rejetés. ACEE ne peut donc pas progresser en
apprenant les réponses de ses propres tests.
"""
import hashlib
import random
import string

from . import recipes, technical, cooperation

SEALED_BASE = 10 ** 12
SEALED_SIZE = 50


def _nonsense(rng, n=2):
    # Concepts inventés : empêche de réussir par simple mémorisation de faits réels.
    return "".join(rng.choice("bcdfgklmnprstvz") + rng.choice("aeiou") for _ in range(n + rng.randint(0, 1)))


def arithmetic(rng, level):
    if level <= 1:
        a, b = rng.randint(0, 9), rng.randint(0, 9)
        return f"Combien font {a} plus {b} ?", str(a + b)
    if level == 2:
        a, b = rng.randint(10, 99), rng.randint(10, 99)
        if rng.random() < .5:
            return f"Calcule {a} + {b}", str(a + b)
        a, b = max(a, b), min(a, b)
        return f"Calcule {a} - {b}", str(a - b)
    if level == 3:
        a, b = rng.randint(11, 99), rng.randint(11, 99)
        return f"Combien font {a} fois {b} ?", str(a * b)
    if level == 4:
        a, b, c = rng.randint(2, 50), rng.randint(2, 30), rng.randint(2, 30)
        return f"Calcule {a} + {b} * {c}", str(a + b * c)
    a, b, m = rng.randint(2, 12), rng.randint(2, 6), rng.randint(3, 17)
    return f"Calcule ({a} ^ {b}) mod {m}", str(pow(a, b) % m)


def sequences(rng, level):
    if level <= 1:
        a, d = rng.randint(0, 20), rng.randint(1, 9)
        s = [a + d * i for i in range(4)]
        nxt = a + 4 * d
    elif level == 2:
        a, r, k = rng.randint(1, 20), rng.randint(2, 5), rng.randint(0, 3)
        s = [a * r ** (i + k) for i in range(4)]
        nxt = a * r ** (4 + k)
    elif level == 3:
        a, b = rng.randint(1, 9), rng.randint(1, 9)
        s = [a, b]
        while len(s) < 6:
            s.append(s[-1] + s[-2])
        nxt = s[-1] + s[-2]
    elif level == 4:
        a, b, c = rng.randint(1, 4), rng.randint(-5, 5), rng.randint(0, 9)
        f = lambda n: a * n * n + b * n + c
        s = [f(n) for n in range(5)]
        nxt = f(5)
    else:
        p, r, x = rng.randint(2, 3), rng.randint(-3, 5), rng.randint(1, 6)
        s = [x]
        while len(s) < 6:
            s.append(p * s[-1] + r)
        nxt = p * s[-1] + r
    return "Complète la suite " + ", ".join(map(str, s)), str(nxt)


def logic(rng, level):
    """Syllogismes sur des concepts inventés ; contexte fourni en ACL, réponse oui/non."""
    depth = 1 + level
    chain = [_nonsense(rng) for _ in range(depth + 1)]
    facts = [f"(fait est-un {chain[i]} {chain[i + 1]})" for i in range(depth)]
    if rng.random() < .5:
        target, truth = chain[-1], "oui"
    else:
        other = _nonsense(rng, 3)
        facts.append(f"(fait est-un {other} {chain[1]})")
        target, truth = (other, "non") if other not in chain else (chain[-1], "oui")
    rng.shuffle(facts)
    q = f"Contexte : {' '.join(facts)}. Est-ce que {chain[0]} est un {target} ?"
    return q, truth


def comparison(rng, level):
    n = 2 + level
    xs = rng.sample(range(-50 * level, 50 * level + 1), n)
    return "Quel est le plus grand nombre parmi " + ", ".join(map(str, xs)) + " ?", str(max(xs))


def percent(rng, level):
    from fractions import Fraction
    if level <= 1:
        p, n = rng.choice(range(10, 100, 10)), rng.randint(1, 50) * 10
    elif level == 2:
        p, n = rng.randint(1, 99), rng.randint(1, 30) * 100
    elif level == 3:
        p, n = rng.randint(1, 99), rng.randint(10, 999)
    else:
        p, n = rng.randint(1, 250), rng.randint(10, 9999)
    v = Fraction(p * n, 100)
    return f"Combien font {p} % de {n} ?", (str(v.numerator) if v.denominator == 1 else f"{float(v):.6f}".rstrip("0").rstrip("."))


def equations(rng, level):
    """Équations du premier degré à solution entière : « Résous 3x + 5 = 20 »."""
    def term(c, first=False):
        sign = "-" if c < 0 else ("" if first else "+")
        return (f"{sign} " if not first or c < 0 else "") + str(abs(c))
    x = rng.randint(-9, 12) if level >= 2 else rng.randint(0, 12)
    a = rng.randint(2, 9)
    if level <= 2:
        b = rng.randint(-20, 20) if level == 2 else rng.randint(0, 20)
        return f"Résous {a}x {term(b) if b else '+ 0'} = {a * x + b}", str(x)
    c = rng.randint(1, a - 1) if a > 1 else 1
    b = rng.randint(-20, 20)
    d = (a - c) * x + b
    return f"Résous {a}x {term(b)} = {c}x {term(d)}", str(x)


def sorting(rng, level):
    n = 2 + level
    xs = rng.sample(range(-20 * level, 30 * level + 1), n)
    order = "croissant" if level < 3 or rng.random() < .5 else "décroissant"
    ys = sorted(xs, reverse=order == "décroissant")
    return f"Trie dans l'ordre {order} : " + ", ".join(map(str, xs)), ", ".join(map(str, ys))


def counting(rng, level):
    word = "".join(rng.choice("abcdeilmnorstu") for _ in range(3 + 3 * level))
    letter = rng.choice(word) if rng.random() < .85 else rng.choice("fghjkvwxyz")
    return f"Combien de fois la lettre « {letter} » apparaît-elle dans « {word} » ?", str(word.count(letter))


def ml_math(rng, level):
    n = 8 * level
    a, b, c, d = (rng.randint(0, n) for _ in range(4))
    kind = rng.randrange(4)
    if kind == 0:
        return f"Produit scalaire [{a},{b}] et [{c},{d}]", str(a*c+b*d)
    if kind == 1:
        x = rng.randint(-n, n)
        return f"ReLU({x})", str(x if x > 0 else 0)
    if kind == 2:
        return f"Erreur quadratique somme [{a},{b}] et [{c},{d}]", str((a-c)**2+(b-d)**2)
    return f"Classifications correctes VP={a} VN={b} FP={c} FN={d}", str(a+b)


DOMAINS = {"arithmétique": (arithmetic, 5), "suites": (sequences, 5), "logique": (logic, 4), "comparaison": (comparison, 4),
           # v0.8.5 : nouveaux domaines ouverts à ACEE (chacun doit être validé sur son propre jeu scellé).
           "pourcentages": (percent, 4), "équations": (equations, 3), "tri": (sorting, 4), "comptage": (counting, 4), "mathématiques IA": (ml_math, 5), technical.DOMAIN: (technical.exercise, 5), recipes.DOMAIN: (recipes.exercise,5), cooperation.DOMAIN:(cooperation.exercise,3)}


def make(domain, level, seed):
    fn, maxlvl = DOMAINS[domain]
    rng = random.Random(f"{domain}:{level}:{seed}")
    q, a = fn(rng, min(level, maxlvl))
    return {"domain": domain, "level": level, "question": q, "answer": a, "seed": seed}


def digest(q):
    return hashlib.sha256(q.strip().lower().encode()).hexdigest()


_SEALED = {}


def sealed(domain, level):
    key = (domain, level)
    if key not in _SEALED:
        items = [make(domain, level, SEALED_BASE + i) for i in range(SEALED_SIZE)]
        _SEALED[key] = (items, {digest(x["question"]) for x in items},
                        hashlib.sha256("|".join(x["question"] + "=" + x["answer"] for x in items).encode()).hexdigest())
    return _SEALED[key]


def training(domain, level, n, rng=None):
    rng = rng or random.Random()
    _, hashes, _ = sealed(domain, level)
    out, seen = [], set(hashes)
    if domain == recipes.DOMAIN:
        from .benchmark import all_hashes
        seen.update(all_hashes())
    tries = 0
    while len(out) < n and tries < n * 200:   # espace d'exercices épuisé : on rend ce qu'on a
        tries += 1
        x = make(domain, level, rng.randrange(0, SEALED_BASE))
        key = digest(x["question"])
        if key not in seen:
            seen.add(key)
            out.append(x)
    return out


def max_level(domain):
    return DOMAINS[domain][1]
