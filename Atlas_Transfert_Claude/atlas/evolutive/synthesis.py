"""Synthèse inductive locale sur exemples, sans LLM ni exécution de texte libre.

Recherche déterministe dans une grammaire typée, par taille croissante.
Le contrôle réservé ne participe jamais à la recherche. Un résultat validé
sur des exemples ne constitue pas une preuve de correction universelle.
"""
import json
import operator
import re
from dataclasses import dataclass

PREFIX = re.compile(r"^\s*(?:apprends une fonction|synthétise une fonction|synthetise une fonction|"
                    r"crée une fonction à partir d'exemples|cree une fonction a partir d'exemples|"
                    r"learn a function|synthesize a function)\s*:\s*", re.I)
CHECK = re.compile(r"^\s*(?:vérifie|verifie|validation|verify)\s*:\s*$", re.I)
MAX_ATTEMPTS = 30000
MAX_SIZE = 5
MAX_TEXT = 6000
MAX_INT = 1000000
MAX_STRING = 256


@dataclass(frozen=True)
class Expr:
    code: str
    run: object
    kind: type
    values: tuple


# Grammaire de construction, pas un catalogue de solutions. Toutes les
# chaînes Python émises sont des patrons internes et des noms x0, x1.
OPS = (
    (int, (int,), "abs({0})", abs),
    (int, (int,), "(-{0})", operator.neg),
    (str, (str,), "({0}).strip()", str.strip),
    (str, (str,), "({0}).lower()", str.lower),
    (str, (str,), "({0}).upper()", str.upper),
    (str, (str,), "({0})[::-1]", lambda a: a[::-1]),
    (int, (str,), "len({0})", len),
    (int, (int, int), "({0}+{1})", operator.add),
    (int, (int, int), "({0}-{1})", operator.sub),
    (int, (int, int), "({0}*{1})", operator.mul),
    (int, (int, int), "({0}//{1})", operator.floordiv),
    (int, (int, int), "({0}%{1})", operator.mod),
    (int, (int, int), "min({0},{1})", min),
    (int, (int, int), "max({0},{1})", max),
    (str, (str, str), "({0}+{1})", operator.add),
    (bool, (int, int), "({0}=={1})", operator.eq),
    (bool, (int, int), "({0}<{1})", operator.lt),
    (bool, (int, int), "({0}<={1})", operator.le),
    (bool, (str, str), "({0}=={1})", operator.eq),
    (bool, (bool,), "(not {0})", operator.not_),
)


def bounded(value, kind):
    return type(value) is kind and (kind is bool or
           (kind is int and abs(value) <= MAX_INT) or
           (kind is str and len(value) <= MAX_STRING))


def parse(payload):
    if type(payload) is not dict or set(payload) != {"entrainement", "validation"}:
        raise ValueError("Indique les deux listes entrainement et validation.")
    train, check = payload["entrainement"], payload["validation"]
    if type(train) is not list or type(check) is not list or not 4 <= len(train) <= 16 or not 2 <= len(check) <= 16:
        raise ValueError("4 à 16 exemples d'entraînement et 2 à 16 exemples réservés sont nécessaires.")
    types = None
    seen = set()
    for row in train + check:
        if type(row) is not list or len(row) != 2 or type(row[0]) is not list or not 1 <= len(row[0]) <= 2:
            raise ValueError("Chaque exemple doit être [[entrée(s)], résultat], avec 1 ou 2 entrées.")
        args, result = row
        current = tuple(map(type, args)), type(result)
        if any(type(x) not in (int, str) or not bounded(x, type(x)) for x in args) or not bounded(result, type(result)):
            raise ValueError("Valeurs autorisées : entiers et chaînes bornés, booléens en sortie.")
        if types is None:
            types = current
        if current != types:
            raise ValueError("Les types et le nombre d'entrées doivent être constants.")
        key = tuple(args)
        if key in seen:
            raise ValueError("Toutes les entrées doivent être distinctes, y compris entre les deux jeux.")
        seen.add(key)
    return train, check, types


def search(train, types, budget=MAX_ATTEMPTS):
    """Ne reçoit que le jeu d'entraînement ; déduplication par sémantique observée."""
    inputs, output = types
    wanted = tuple(row[1] for row in train)
    pools = {n: [] for n in range(1, MAX_SIZE + 1)}
    seen = set()
    attempts = 0

    def add(expr, size):
        sig = (expr.kind, expr.values)
        if sig in seen:
            return False
        seen.add(sig)
        pools[size].append(expr)
        return expr.kind is output and expr.values == wanted

    for i, kind in enumerate(inputs):
        e = Expr(f"x{i}", lambda xs, i=i: xs[i], kind, tuple(row[0][i] for row in train))
        if add(e, 1):
            return e, attempts
    for value in (-2, -1, 0, 1, 2, 3, "", True, False):
        e = Expr(repr(value), lambda xs, v=value: v, type(value), (value,) * len(train))
        if add(e, 1):
            return e, attempts

    for size in range(2, MAX_SIZE + 1):
        for kind, argtypes, pattern, op in OPS:
            if len(argtypes) == 1:
                combos = ((a,) for a in pools[size-1] if a.kind is argtypes[0])
            else:
                combos = ((a,b) for n in range(1, size-1)
                          for a in pools[n] if a.kind is argtypes[0]
                          for b in pools[size-1-n] if b.kind is argtypes[1])
            for children in combos:
                if attempts >= budget:
                    return None, attempts
                attempts += 1
                try:
                    values = tuple(op(*vs) for vs in zip(*(c.values for c in children)))
                except (ArithmeticError, ValueError):
                    continue
                if not all(bounded(x, kind) for x in values):
                    continue
                e = Expr(pattern.format(*(c.code for c in children)),
                         lambda xs, op=op, cs=children: op(*(c.run(xs) for c in cs)), kind, values)
                if add(e, size):
                    return e, attempts
    return None, attempts


def piecewise(train, types, budget=16000):
    """Recherche d'une séparation numérique puis de deux expressions.

    L'ordre et la sélection dépendent exclusivement des exemples d'entraînement.
    Chaque branche doit être étayée par au moins deux exemples distincts.
    """
    import ast
    inputs, output = types
    used = 0
    best = None
    for i, kind in enumerate(inputs):
        if kind is not int:
            continue
        thresholds = sorted({row[0][i] for row in train})
        # Les seuils simples d'abord, puis les séparations observées.
        thresholds = list(dict.fromkeys([0, -1, 1] + thresholds))
        seen = set()
        for limit in thresholds:
            mask = tuple(row[0][i] < limit for row in train)
            if mask in seen or min(sum(mask),len(mask)-sum(mask)) < 2:
                continue
            seen.add(mask)
            if used >= budget:
                return (best[1] if best else None), used
            branches = []
            for group in (True,False):
                if used >= budget:
                    break
                rows = [r for r,m in zip(train,mask) if m is group]
                # Deux branches ont des budgets indépendants ; aucune donnée
                # réservée n'est transmise au chercheur.
                expr, attempts = search(rows,types,budget=min(1600,budget-used))
                used += max(1,attempts)
                if expr is None:
                    break
                branches.append(expr)
            if len(branches) != 2:
                continue
            a,b = branches
            code = f"({a.code} if x{i} < {limit} else {b.code})"
            run = lambda xs, a=a,b=b,i=i,limit=limit: (a if xs[i]<limit else b).run(xs)
            expr = Expr(code,run,output,tuple(run(r[0]) for r in train))
            score = sum(1 for _ in ast.walk(ast.parse(code,mode="eval")))
            rank = (score,abs(limit),i,limit)
            if best is None or rank < best[0]:
                best = (rank,expr)
    return (best[1] if best else None), used


def matches(expr, rows):
    count = 0
    for args, result in rows:
        try:
            actual = expr.run(args)
            count += bounded(actual, expr.kind) and actual == result
        except (ArithmeticError, ValueError):
            pass
    return count


def synthesize(payload, regression=()):
    train, check, types = parse(payload)
    expr, attempts = search(train, types)
    branch_attempts=0
    if expr is None:
        expr,branch_attempts=piecewise(train,types)
    report = {"entraînement_total": len(train), "validation_total": len(check),
              "tentatives": attempts+branch_attempts, "tentatives_conditionnelles": branch_attempts, "validation_correct": 0, "validé": False}
    if expr is None:
        return None, report
    report["validation_correct"] = matches(expr, check)
    if regression:
        report["régression_total"] = len(regression)
        report["régression_correct"] = matches(expr, regression)
    if report["validation_correct"] != len(check) or report.get("régression_correct",0)!=len(regression):
        # Ni sélection d'une autre hypothèse, ni ajustement sur le test réservé.
        return None, report
    source = "def fonction(" + ", ".join(f"x{i}" for i in range(len(types[0]))) + "):\n    return " + expr.code + "\n"
    # Contrôle de l'artefact compilé ; aucune chaîne provenant de l'utilisateur
    # n'entre dans le code. Les fonctions disponibles sont explicitement limitées.
    namespace = {"__builtins__": {"abs": abs, "min": min, "max": max, "len": len}}
    exec(compile(source, "<synthèse Atlas>", "exec"), namespace)
    for args, expected in train + check + list(regression):
        try:
            actual = namespace["fonction"](*args)
        except (ArithmeticError, ValueError):
            return None, report
        if not bounded(actual, types[1]) or actual != expected:
            return None, report
    report["validé"] = True
    return source, report


def read_payload(raw):
    """Accepte également des lignes « 2 -> 5 », sans interpréter de code."""
    if raw.lstrip().startswith("{"):
        return json.loads(raw)
    result = {"entrainement": [], "validation": []}
    section = "entrainement"
    decoder = json.JSONDecoder()
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        if CHECK.fullmatch(line):
            if section == "validation":
                raise ValueError("Un seul bloc de validation est accepté.")
            section = "validation"
            continue
        args, end = decoder.raw_decode(line)
        tail = line[end:].lstrip()
        if not tail.startswith(("->", "→")):
            raise ValueError("Chaque ligne doit avoir la forme entrée -> résultat.")
        expected = json.loads(tail[2 if tail.startswith("->") else 1:].strip())
        result[section].append([args if isinstance(args,list) else [args], expected])
    return result


def recognizes(text):
    return isinstance(text, str) and PREFIX.match(text) is not None


def answer(text, mode, regression=()):
    if not recognizes(text):
        return None
    meta = {"acee": True, "mode": mode, "llm": False, "route": "synthèse inductive locale",
            "model": "Synthèse locale", "sources": [], "memory": [], "unknown": True}
    try:
        if len(text) > MAX_TEXT:
            raise ValueError("Demande trop longue.")
        payload = read_payload(text[PREFIX.match(text).end():])
        source, report = synthesize(payload, regression)
    except (ValueError, RecursionError, TypeError) as exc:
        return ("Format invalide : " + str(exc) + '\nExemple : Apprends une fonction : {"entrainement":[[[1],2],[[2],3],[[3],4],[[4],5]],"validation":[[[5],6],[[6],7]]}', meta)
    meta["synthèse"] = report
    if source is None:
        return ("Aucune fonction validée dans la grammaire et le budget actuels. "
                "La validation réservée n’est jamais utilisée pour choisir une autre fonction.", meta)
    meta["unknown"] = False
    regression_text = (f" Contrôles précédents non corrigés : {report['régression_correct']}/{report['régression_total']}."
                       if regression else "")
    return ("Fonction inférée localement à partir des exemples, sans LLM :\n\n"
            "```python\n" + source + "```\n\n"
            f"Contrôle réservé : {report['validation_correct']}/{report['validation_total']}." + regression_text + " "
            "Cette validation porte uniquement sur les exemples, pas sur tous les cas possibles. "
            "Aucun fichier ni projet modifié.", meta)


def benchmark(store, day):
    # Cas synthétiques : fonctions inconnues du chercheur, contrôle séparé.
    cases = [
        ([[-4], [-1], [2], [5]], [[-7], [8]], lambda x: x*x+1),
        ([[2, 8], [5, 4], [-3, 5], [6, -2]], [[-4,-6],[8,1]], lambda x,y: x-y),
        ([["  Ab "], ["DE "], [" fG"], ["H I "]], [[" Jk "], [" LM"]], lambda x: x.strip().lower()),
        ([[2],[3],[-4],[7]], [[0],[-9]], lambda x: x%2==0),
    ]
    total = correct = 0
    for train, check, oracle in cases:
        _, report = synthesize({"entrainement": [[x, oracle(*x)] for x in train],
                                "validation": [[x, oracle(*x)] for x in check]})
        total += 1
        correct += report["validé"]
    result = {"jour": day, "correct": correct, "total": total}
    store.set_meta("benchmark_synthese_natif", result)
    return result
