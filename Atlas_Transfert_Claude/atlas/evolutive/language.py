"""Language Engine d'ACEE : français ⇄ ACL, sans LLM.

Version 0 : grammaire adaptative à motifs (déclarations, règles générales, questions, calculs,
suites). Ce n'est pas encore une compréhension générale du français : ce qui n'est pas reconnu
est signalé comme tel, et le prototype de réseau par octets de DNGE sert à la recherche sur un
moteur de langage appris.
"""
import re
import unicodedata
from fractions import Fraction

from . import acl

ARTICLES = r"(?:un|une|des|le|la|les|l'|du|de la|de l'|d'|l’)"
NUM = r"-?\d+(?:[.,]\d+)?"


def norm(text):
    t = unicodedata.normalize("NFKC", str(text)).strip().lower()
    t = t.replace("’", "'").replace("×", "*").replace("÷", "/").replace("−", "-")
    return " ".join(t.split())


def concept(word):
    w = norm(word).strip(" .?!,;:")
    w = re.sub(r"^(?:(?:une|un|des|les|le|la|du|de la)\s+|(?:de l'|d'|l'))", "", w)
    return w.replace(" ", "_")


def singular(w):
    if len(w) > 3 and w.endswith("aux"):
        return w[:-3] + "al"
    if len(w) > 3 and w.endswith(("s", "x")) and not w.endswith("ss"):
        return w[:-1]
    return w


# ------------------------------------------------------------- expressions arithmétiques
WORD_OPS = [(r"\bmultipli[ée]e?s? par\b", "*"), (r"\bfois\b", "*"), (r"\bdivis[ée]e?s? par\b", "/"), (r"\bplus\b", "+"),
            (r"\bmoins\b", "-"), (r"\bpuissance\b", "^"), (r"\bau carr[ée]\b", "^ 2"), (r"\bmodulo\b", "mod"), (r"(?<=\d)\s*x\s*(?=\d)", "*"),
            (r"\*\*", "^"), (r"%", " mod ")]


HEXA = re.compile(r"\b0(?:x[0-9a-f]{1,16}|b[01]{1,64})\b", re.I)
# « le 12/06 à 15h » est une date. « 12/6 » seul, ou « combien font 12/6 », reste une division.
DATE = re.compile(r"\b\d{1,2}/\d{1,2}/\d{4}\b|\b(?:le|du|au|avant|apr[èe]s|depuis|d[èe]s|jusqu'au|rendez-vous|rdv)\s+\d{1,2}/\d{1,2}\b|\b\d{1,2}/\d{1,2}(?=\s+(?:[àa]\s+)?\d{1,2}\s?h)")
ASKED = re.compile(r"\b(?:combien|calcul\w*|divis\w*|r[ée]sultat|font|vaut)\b|=")


def arithmetic_text(t):
    if DATE.search(t) and not ASKED.search(t):
        return None
    s = HEXA.sub(lambda m: str(int(m[0], 0)), t)
    if s != t and re.fullmatch(r"[^\d+*/^]*\d+[^\d+*/^]*", s) and re.search(r"\b(?:combien|vaut|valeur|d[ée]cimal\w*|converti\w*|fait)\b", s):
        return re.search(r"\d+", s)[0]                      # « 0x1A3 sa fait combien » : le nombre écrit en décimal
    for rx, op in WORD_OPS:
        s = re.sub(rx, f" {op} ", s)
    s = re.sub(r"(\d),(\d)", r"\1.\2", s)
    m = re.search(r"[-(]*\s*\d[\d\s.+\-*/^()mod]*", s)
    if not m:
        return None
    expr = m.group(0).strip()
    if not re.search(r"[+\-*/^]|mod", expr[1:]):
        return None
    return expr


def expr_to_acl(expr):
    toks = re.findall(r"\d+(?:\.\d+)?|mod|[-+*/^()]", expr)
    if "".join(toks).replace("mod", "") != re.sub(r"\s+", "", expr).replace("mod", ""):
        raise acl.ACLError("Expression non reconnue.")
    pos = 0

    def peek():
        return toks[pos] if pos < len(toks) else None

    def take():
        nonlocal pos
        pos += 1
        return toks[pos - 1]

    def primary():
        t = peek()
        if t == "(":
            take()
            e = add()
            if take() != ")":
                raise acl.ACLError("Parenthèse manquante.")
            return e
        if t == "-":
            take()
            return ["-", primary()]
        if t is None or not re.fullmatch(r"\d+(?:\.\d+)?", t):
            raise acl.ACLError("Nombre attendu.")
        take()
        return int(t) if t.isdigit() else Fraction(t)

    def power():
        b = primary()
        if peek() == "^":
            take()
            return ["^", b, power()]
        return b

    def mul():
        e = power()
        while peek() in ("*", "/", "mod"):
            e = [take(), e, power()]
        return e

    def add():
        e = mul()
        while peek() in ("+", "-"):
            e = [take(), e, mul()]
        return e
    e = add()
    if pos != len(toks):
        raise acl.ACLError("Expression incomplète.")
    return e


def linear_equation(text):
    """« 3x + 5 = x - 7 » -> (a, b) tels que a*x + b = 0, ou None si ce n'est pas du premier degré en x."""
    def side(s):
        s = s.replace(" ", "").replace("−", "-")
        if not s or re.search(r"[^0-9x+\-.]", s):
            return None
        coef = const = Fraction(0)
        for sign, num, var in re.findall(r"([+-]?)(\d+(?:\.\d+)?)?(x?)", s):
            if not num and not var:
                continue
            v = Fraction(num) if num else Fraction(1)
            v = -v if sign == "-" else v
            if var:
                coef += v
            else:
                const += v
        return coef, const
    if text.count("=") != 1:
        return None
    left, right = (side(x) for x in text.split("="))
    if not left or not right or left[0] == right[0]:
        return None
    return left[0] - right[0], left[1] - right[1]


# ------------------------------------------------------------- analyse
def parse(text):
    """Retourne {"kind", "acl" (forme), "text"} ou {"kind": "inconnu"}."""
    t = norm(text)
    tq = t.rstrip(" ?!.")
    # Contexte fourni directement en ACL : « contexte : (fait ...) (fait ...). question »
    m = re.match(r"contexte\s*:\s*((?:\([^()]*\)\s*)+)\.?\s*(.*)", tq)
    if m:
        context = [acl.parse(x) for x in re.findall(r"\([^()]*\)", m.group(1))]
        inner = parse(m.group(2))
        inner["context"] = [c[1:] for c in context if isinstance(c, list) and len(c) == 4 and c[0] == "fait"]
        return inner
    m = re.search(r"plus (grand|petit) (?:nombre )?(?:parmi|de|entre)\s*:?\s*((?:" + NUM + r"\s*(?:,|et)\s*)+" + NUM + ")", tq)
    if m:
        nums = [Fraction(x.replace(",", ".")) for x in re.findall(r"-?\d+(?:[.]\d+)?", m.group(2).replace(", ", " ").replace(" et ", " "))]
        return {"kind": "extremum", "acl": ["calc-" + ("max" if m.group(1) == "grand" else "min"), *nums]}
    # v0.8.5 : pourcentages, équations du premier degré, tri, comptage de lettres
    m = re.search(r"(" + NUM + r")\s*%\s*(?:de|des|du)\s*(" + NUM + ")", tq)
    if m:
        p, n = (Fraction(x.replace(",", ".")) for x in m.groups())
        return {"kind": "pourcentage", "acl": ["calc", ["*", n, ["/", p, Fraction(100)]]]}
    m = re.search(r"(?:résous|résoudre|resous)\s*:?\s*(.+=.+)", tq)
    if m:
        eq = linear_equation(m.group(1))
        if eq:
            return {"kind": "équation", "acl": ["équation", *eq]}
    m = re.search(r"(?:trie|trier|range|ranger)(?: les nombres)?(?: dans l'ordre| par ordre)? (croissant|décroissant)\s*:?\s*((?:" + NUM + r"\s*[,;]\s*)+" + NUM + ")", tq)
    if m:
        nums = [Fraction(x) for x in re.findall(r"-?\d+(?:\.\d+)?", m.group(2).replace(", ", " ").replace(",", " ").replace(";", " "))]
        return {"kind": "tri", "acl": ["tri", m.group(1), *nums]}
    m = re.search(r"combien de fois (?:la lettre )?[«\"']\s*(\w)\s*[»\"'] (?:apparaît|apparait|y a-t-il|figure)(?:-t-elle|-elle)? dans [«\"']\s*(\w+)\s*[»\"']", tq)
    if m:
        return {"kind": "comptage", "acl": ["comptage", m.group(1), m.group(2)]}
    # Suites
    m = re.search(r"suite\s*:?\s*((?:" + NUM + r"\s*[,;]\s*){2,}" + NUM + ")", tq)
    if m:
        nums = [Fraction(x) for x in re.findall(r"-?\d+(?:\.\d+)?", m.group(1).replace(" ", "").replace(",", " ").replace(";", " "))]
        return {"kind": "suite", "acl": ["suite", *nums]}
    # Règles générales : « tous les X sont des Y », « tous les X ont des Y »
    m = re.fullmatch(r"(?:tous|toutes) les (.+?) (sont|ont) " + ARTICLES + r"\s*(.+)", tq)
    if m:
        x, verb, y = singular(concept(m.group(1))), m.group(2), concept(m.group(3))
        rel = "est-un" if verb == "sont" else "a"
        y = singular(y)
        return {"kind": "règle", "acl": ["règle", ["si", ["est-un", "?x", x]], ["alors", [rel, "?x", y]]]}
    # Questions oui/non
    m = re.fullmatch(r"(?:est-ce qu'|est-ce que )(.+?) (est|a) " + ARTICLES + r"\s*(.+)", tq) or \
        re.fullmatch(r"(.+?) (est|a)-(?:il|elle|t-il|t-elle) " + ARTICLES + r"\s*(.+)", tq)
    if m:
        rel = "est-un" if m.group(2) == "est" else "a"
        return {"kind": "question", "acl": ["question", [rel, concept(m.group(1)), singular(concept(m.group(3)))]]}
    m = re.fullmatch(r"qu'est-ce (?:que|qu') ?(?:c'est )?(?:qu'|que )?(?:un |une |le |la |l')?(.+)", tq)
    if m:
        return {"kind": "question", "acl": ["question", ["est-un", concept(m.group(1)), "?quoi"]]}
    m = re.fullmatch(r"(?:que|qu') ?a (?:un |une |le |la |l')?(.+)", tq)
    if m:
        return {"kind": "question", "acl": ["question", ["a", concept(m.group(1)), "?quoi"]]}
    # Calculs
    if re.search(r"\d", tq):
        expr = arithmetic_text(tq)
        if expr:
            try:
                return {"kind": "calc", "acl": ["calc", expr_to_acl(expr)]}
            except acl.ACLError:
                pass
    m = re.fullmatch(r"(.+?) n['’]est pas " + ARTICLES + r"\s*(.+)", tq)
    if m and "?" not in t:
        return {"kind": "fait", "acl": ["fait", "non-est-un", concept(m.group(1)), singular(concept(m.group(2)))]}
    m = re.fullmatch(r"(.+?) n['’]a pas (?:de |d['’])(.+)", tq)
    if m and "?" not in t:
        return {"kind": "fait", "acl": ["fait", "non-a", concept(m.group(1)), singular(concept(m.group(2)))]}
    # Déclarations : « le chat est un mammifère », « les chats sont des mammifères », « le chat a des poils »
    m = re.fullmatch(r"(.+?) (est|sont) " + ARTICLES + r"\s*(.+)", tq)
    if m and "?" not in t:
        s, o = concept(m.group(1)), concept(m.group(3))
        if m.group(2) == "sont":
            s, o = singular(s), singular(o)
        return {"kind": "fait", "acl": ["fait", "est-un", s, o]}
    m = re.fullmatch(r"(.+?) (a|ont) " + ARTICLES + r"\s*(.+)", tq)
    if m and "?" not in t:
        s, o = concept(m.group(1)), singular(concept(m.group(3)))
        if m.group(2) == "ont":
            s = singular(s)
        return {"kind": "fait", "acl": ["fait", "a", s, o]}
    return {"kind": "inconnu", "acl": None}


# ------------------------------------------------------------- génération
REL_FR = {"est-un": "est un(e)", "a": "a"}


def say_concept(c):
    return str(c).replace("_", " ")


def say_fact(rel, s, o):
    if rel.startswith("non-"):
        return f"{say_concept(s)} n'est pas en relation « {rel[4:]} » avec {say_concept(o)}"
    return f"{say_concept(s)} {REL_FR.get(rel, '« ' + rel + ' »')} {say_concept(o)}"


def generate(result):
    """Convertit un résultat de raisonnement en français."""
    k = result.get("kind")
    if k == "calc":
        return f"Le résultat exact est {acl.fmt_num(result['value'])}."
    if k == "extremum":
        return f"La réponse est {acl.fmt_num(result['value'])}."
    if k == "pourcentage":
        return f"Cela fait {acl.fmt_num(result['value'])}."
    if k == "équation":
        return f"La solution est x = {acl.fmt_num(result['value'])}."
    if k == "tri":
        return f"Dans l'ordre demandé : {result['value']}."
    if k == "comptage":
        return f"La lettre apparaît {result['value']} fois."
    if k == "suite":
        return f"Le terme suivant est {acl.fmt_num(result['value'])} (stratégie : suite {result['strategy']})."
    if k == "question":
        if result.get("conflict"):
            return "Les connaissances disponibles se contredisent ; je ne peux pas trancher."
        if result.get("negative_evidence"):
            return "Non, d'après : " + " ; ".join(result["negative_evidence"]) + "."
        if result.get("answers"):
            parts = []
            for env, fact, why in result["answers"][:5]:
                txt = say_fact(*fact)
                if why:
                    txt += " (déduit de : " + " ; ".join(say_fact(*f) for f in why[1]) + ")"
                parts.append(txt)
            return "Oui : " + " ; ".join(parts) + "." if result.get("closed") else " ; ".join(parts).capitalize() + "."
        return "Je ne peux pas l'établir avec mes connaissances actuelles."
    if k in ("fait", "règle"):
        return "C'est noté dans ma mémoire, comme affirmation à vérifier."
    return "Je ne dispose pas encore de la compétence nécessaire pour cette demande."
