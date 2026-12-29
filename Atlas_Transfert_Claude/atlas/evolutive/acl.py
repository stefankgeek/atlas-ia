"""ACL — Atlas Concept Language : la langue interne de pensée d'ACEE.

Une forme ACL est une expression parenthésée (S-expression) qui manipule directement des
concepts, des relations, des règles et des quantités, indépendamment du français.

    (fait est-un chat mammifère)                       un fait : sujet, relation, objet
    (règle (si (est-un ?x mammifère)) (alors (a ?x poils)))   une règle avec variables ?x
    (calc (* 17 23))                                    un calcul exact
    (question (est-un chat ?quoi))                      une question (variables = inconnues)
    (suite 2 4 8 16)                                    une suite à prolonger

Les mots (relations, concepts) ne sont pas figés : tout nouveau mot rencontré entre dans le
vocabulaire d'ACEE (table vocab) et devient un concept de sa mémoire.
"""
from collections import defaultdict
from fractions import Fraction

MAX_INFER = 20000   # garde-fou de calcul par question (évite l'explosion combinatoire), pas une limite de mémoire


class ACLError(ValueError):
    pass


# ---------------------------------------------------------------- lecture / écriture
def tokenize(text):
    out, i, s = [], 0, str(text)
    while i < len(s):
        ch = s[i]
        if ch.isspace():
            i += 1
        elif ch in "()":
            out.append(ch)
            i += 1
        elif ch == '"':
            j = i + 1
            buf = []
            while j < len(s) and s[j] != '"':
                if s[j] == "\\" and j + 1 < len(s):
                    j += 1
                buf.append(s[j])
                j += 1
            if j >= len(s):
                raise ACLError("Chaîne ACL non terminée.")
            out.append(("str", "".join(buf)))
            i = j + 1
        else:
            j = i
            while j < len(s) and not s[j].isspace() and s[j] not in '()"':
                j += 1
            out.append(s[i:j])
            i = j
    return out


def _atom(tok):
    if isinstance(tok, tuple):
        return tok[1]
    try:
        if "/" in tok and tok.count("/") == 1 and all(p.lstrip("-").isdigit() for p in tok.split("/")):
            return Fraction(tok)
        if tok.lstrip("-").isdigit():
            return int(tok)
        if tok.replace(".", "", 1).lstrip("-").isdigit():
            return Fraction(tok)
    except (ValueError, ZeroDivisionError):
        pass
    return tok


def parse(text):
    toks = tokenize(text)
    if not toks:
        raise ACLError("Forme ACL vide.")
    pos = 0

    def read():
        nonlocal pos
        if pos >= len(toks):
            raise ACLError("Parenthèse fermante manquante.")
        t = toks[pos]
        pos += 1
        if t == "(":
            lst = []
            while pos < len(toks) and toks[pos] != ")":
                lst.append(read())
            if pos >= len(toks):
                raise ACLError("Parenthèse fermante manquante.")
            pos += 1
            return lst
        if t == ")":
            raise ACLError("Parenthèse fermante inattendue.")
        return _atom(t)
    form = read()
    if pos != len(toks):
        raise ACLError("Texte en trop après la forme ACL.")
    return form


def fmt_num(x):
    if isinstance(x, Fraction):
        if x.denominator == 1:
            return str(x.numerator)
        f = float(x)
        return (f"{f:.6f}".rstrip("0").rstrip(".")) if abs(f) < 1e15 else str(x)
    return str(x)


def dumps(form):
    if isinstance(form, list):
        return "(" + " ".join(dumps(x) for x in form) + ")"
    if isinstance(form, (int, Fraction)):
        return fmt_num(form)
    s = str(form)
    if not s or any(c.isspace() or c in '()"' for c in s):
        return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return s


def is_var(x):
    return isinstance(x, str) and x.startswith("?")


def words(form):
    """Mots (concepts et relations) d'une forme, pour le vocabulaire."""
    if isinstance(form, list):
        for x in form:
            yield from words(x)
    elif isinstance(form, str) and not is_var(form) and form not in ("fait", "règle", "si", "alors", "calc", "question", "suite"):
        yield form


# ---------------------------------------------------------------- calcul exact
OPS = {"+", "-", "*", "/", "^", "mod"}


def calc(expr):
    if isinstance(expr, (int, Fraction)):
        return Fraction(expr)
    if not isinstance(expr, list) or not expr or expr[0] not in OPS:
        raise ACLError("Expression de calcul invalide.")
    op, args = expr[0], [calc(a) for a in expr[1:]]
    if op == "-" and len(args) == 1:
        return -args[0]
    if len(args) < 2:
        raise ACLError("Un opérateur demande deux opérandes.")
    acc = args[0]
    for b in args[1:]:
        if op == "+":
            acc += b
        elif op == "-":
            acc -= b
        elif op == "*":
            acc *= b
        elif op == "/":
            if b == 0:
                raise ACLError("Division par zéro.")
            acc /= b
        elif op == "mod":
            if b == 0 or acc.denominator != 1 or b.denominator != 1:
                raise ACLError("Modulo entier non nul attendu.")
            acc = Fraction(int(acc) % int(b))
        elif op == "^":
            if b.denominator != 1 or abs(b) > 4096 or (abs(acc) > 1 and abs(b) * max(1, abs(acc.numerator).bit_length()) > 200000):
                raise ACLError("Puissance trop grande pour un calcul exact.")
            acc = acc ** int(b)
    return acc


# ---------------------------------------------------------------- inférence par chaînage avant
def unify(pattern, fact, env):
    if len(pattern) != len(fact):
        return None
    env = dict(env)
    for p, f in zip(pattern, fact):
        if is_var(p):
            if p in env and env[p] != f:
                return None
            env[p] = f
        elif p != f:
            return None
    return env


def substitute(pattern, env):
    return tuple(env.get(x, x) if is_var(x) else x for x in pattern)


def parse_rule(form):
    """(règle (si C1 C2...) (alors C)) → (conditions, conclusion)."""
    if not (isinstance(form, list) and len(form) == 3 and form[0] == "règle"):
        raise ACLError("Règle attendue : (règle (si ...) (alors ...)).")
    si, alors = form[1], form[2]
    if not (isinstance(si, list) and si and si[0] == "si" and isinstance(alors, list) and len(alors) == 2 and alors[0] == "alors"):
        raise ACLError("Règle attendue : (règle (si ...) (alors ...)).")
    conds = [tuple(c) for c in si[1:]]
    concl = tuple(alors[1])
    if not conds or any(len(c) != 3 for c in conds) or len(concl) != 3:
        raise ACLError("Conditions et conclusion : (relation sujet objet).")
    cvars = {x for c in conds for x in c if is_var(x)}
    if any(is_var(x) and x not in cvars for x in concl):
        raise ACLError("Chaque variable de la conclusion doit apparaître dans les conditions.")
    return conds, concl


def infer(facts, rules, max_work=None):
    """Calcule la fermeture des faits (relation, sujet, objet). Retourne (faits, dérivations)."""
    known = set(tuple(f) for f in facts)
    why = {}
    work = 0
    if max_work is not None and len(known) >= MAX_INFER:
        raise ACLError("Trop de faits pour vérifier cette demande dans le budget de calcul.")
    index = defaultdict(set)
    if max_work is not None:
        for fact in known:
            for i, val in enumerate(fact):
                index[i,val].add(fact)

    def candidates(pattern, env):
        # Les jointures exploitent les constantes et les variables déjà liées,
        # au lieu de rescanner toute la mémoire pour chaque environnement.
        options = [index[i, env.get(term, term)] for i,term in enumerate(pattern)
                   if not is_var(term) or term in env]
        return min(options,key=len) if options else known

    changed = True
    while changed and len(known) < MAX_INFER:
        changed = False
        for idx, (conds, concl) in enumerate(rules):
            envs = [{}]
            for c in conds:
                if max_work is None:
                    envs = [e2 for e in envs for f in known if (e2 := unify(c, f, e)) is not None]
                    if not envs:
                        break
                    continue
                next_envs = []
                for e in envs:
                    for f in candidates(c,e):
                        work += 1
                        if max_work is not None and work > max_work:
                            raise ACLError("Budget d'inférence atteint ; résultat incomplet.")
                        e2 = unify(c, f, e)
                        if e2 is not None:
                            next_envs.append(e2)
                envs = next_envs
                if not envs:
                    break
            for e in envs:
                new = substitute(concl, e)
                if new not in known:
                    known.add(new)
                    if max_work is not None:
                        for i,val in enumerate(new):
                            index[i,val].add(new)
                    why[new] = (idx, [substitute(c, e) for c in conds])
                    changed = True
                    if len(known) >= MAX_INFER:
                        break
    if max_work is not None and len(known) >= MAX_INFER:
        raise ACLError("Fermeture logique incomplète dans le budget de calcul.")
    return known, why


def ask(query, facts, rules):
    """query = (relation sujet objet) avec variables éventuelles. Retourne la liste des réponses."""
    known, why = infer(facts, rules)
    q = tuple(query)
    answers = []
    for f in known:
        env = unify(q, f, {})
        if env is not None:
            answers.append((env, f, why.get(f)))
    return answers


# ---------------------------------------------------------------- suites
def next_in_sequence(seq, strategies=None):
    """Essaie plusieurs stratégies ; l'ordre est appris (mémoire procédurale des stratégies réussies)."""
    seq = [Fraction(x) for x in seq]
    if len(seq) < 3:
        raise ACLError("Il faut au moins trois termes.")
    order = list(strategies or ["arithmétique", "géométrique", "fibonacci", "différences"])
    if "récurrence" not in order:
        order.append("récurrence")
    for name in order:
        r = _strategy(name, seq)
        if r is not None:
            return r, name
    return None, None


def _strategy(name, s):
    if name == "arithmétique":
        d = s[1] - s[0]
        if all(s[i + 1] - s[i] == d for i in range(len(s) - 1)):
            return s[-1] + d
    elif name == "géométrique":
        if s[0] != 0 and all(x != 0 for x in s):
            r = s[1] / s[0]
            if all(s[i + 1] == s[i] * r for i in range(len(s) - 1)):
                return s[-1] * r
    elif name == "fibonacci":
        if len(s) >= 4 and all(s[i] == s[i - 1] + s[i - 2] for i in range(2, len(s))):
            return s[-1] + s[-2]
    elif name == "différences":
        rows = [s]
        while len(rows[-1]) > 1 and len(set(rows[-1])) > 1:
            r = rows[-1]
            rows.append([r[i + 1] - r[i] for i in range(len(r) - 1)])
        if len(rows[-1]) >= 2 and len(set(rows[-1])) == 1 and len(rows) <= len(s) - 1:
            nxt = rows[-1][-1]
            for r in reversed(rows[:-1]):
                nxt = r[-1] + nxt
            return nxt
    elif name == "récurrence":
        # Recherche d'hypothèses : a(n) = p·a(n-1) + q·a(n-2) + r + t·n, vérifiée sur tous les termes connus.
        if len(s) >= 5 and all(x.denominator == 1 for x in s):
            for p in range(-3, 4):
                for q in range(-3, 4):
                    for t in range(-3, 4):
                        r = s[2] - p * s[1] - q * s[0] - t * 2
                        if abs(r) > 50:
                            continue
                        if all(s[i] == p * s[i - 1] + q * s[i - 2] + r + t * i for i in range(2, len(s))):
                            n = len(s)
                            return p * s[-1] + q * s[-2] + r + t * n
    return None
