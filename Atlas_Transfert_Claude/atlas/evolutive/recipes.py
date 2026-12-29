"""Programmes de savoir-faire composés à partir de primitives typées et vérifiables.

Aucun code externe, eval, import dynamique ou formule de page. Les identifiants
sont déterministes sur tous les appareils. Les opérations utilisent des unités
explicites, des entiers bornés et une chaîne de longueur au plus quatre.
"""
import re
from fractions import Fraction

# (type attendu, type produit, paramètres externes, facteur de multiplication)
OPS = {
    "stockage": ("", "Mo", ("fichiers","Mo/fichier"), 1),
    "series": ("", "ohms", ("ohms","ohms"), 1),
    "tension": ("ohms", "mV", ("mA",), 1),
    "puissance": ("mV", "uW", ("mA",), 1),
    "energie": ("uW", "uJ", ("s",), 1),
    "transfert": ("Mo", "ms", ("Mo/s",), 1000),
}
DOMAIN = "procédures composées"
MAX = 4


def catalogue():
    chains = {}
    def expand(path, unit):
        if len(path)>=2:
            chains["mix"+"x".join(path)] = tuple(path)
        if len(path) >= MAX:
            return
        for key,(source,target,_,_) in OPS.items():
            if source == unit and key not in path:
                expand(path+[key],target)
    expand([], "")
    return chains

CHAINS = catalogue()


def title(name):
    return "Savoir-faire : " + " → ".join(CHAINS[name])


def domains(name):
    return CHAINS.get(name, ())


def arity(chain):
    return sum(len(OPS[op][2]) for op in chain)


def execute(name, values):
    chain = CHAINS.get(name)
    if not chain or len(values)!=arity(chain) or any(type(x) is not int or not 1<=x<=100000 for x in values):
        return None
    it=iter(values)
    value=0
    for op in chain:
        if op=="series":
            value=next(it)+next(it)
        elif op=="stockage":
            value=next(it)*next(it)
        elif op=="transfert":
            rate=next(it)
            value=value*1000
            if value%rate:
                return None
            value//=rate
        else:
            value*=next(it)
    return value, OPS[chain[-1]][1]


def verify(name, values):
    # Oracle indépendant : formules fermées en unités, sans appeler execute.
    chain=CHAINS[name]
    if chain[0]=="stockage":
        a,b,c=values
        result=Fraction(a*b*1000,c)
    else:
        a,b,*tail=values
        result=Fraction(a+b)
        for x in tail:
            result*=x
    if result.denominator != 1:
        return None
    return int(result), OPS[chain[-1]][1]


def question(name, values):
    return "PROC "+name+" : "+",".join(map(str,values))


def parse(text):
    """Recette typée, valeurs explicites ; aucun texte de programme libre."""
    if len(text)>200:
        return None
    t=text.strip().lower().replace("µ","u").replace("μ","u").rstrip(" ?.")
    m=re.fullmatch(r"proc (mix[a-z]{2,70}) : ([0-9]{1,6}(?:,[0-9]{1,6}){2,4})",t)
    if m:
        return m[1], [int(x) for x in m[2].split(",")]
    n=r"(\d{1,6})"
    series=rf"(?:deux )?résistances en série de {n} et {n} ohms avec {n} ma"
    forms=(
        ("mixstockagextransfert",rf"combien de millisecondes pour transférer {n} fichiers de {n} mo à {n} mo/s"),
        ("mixseriesxtension",rf"quelle tension en mv pour {series}"),
        ("mixseriesxtensionxpuissance",rf"quelle puissance en uw pour {series}"),
        ("mixseriesxtensionxpuissancexenergie",rf"quelle énergie en uj pour {series} pendant {n} secondes"),
    )
    for name,pattern in forms:
        match=re.fullmatch(pattern,t)
        if match:
            values = [int(x) for x in match.groups()]
            # Dans le circuit série idéal, le courant est le même aux deux étapes U et P.
            if name in ("mixseriesxtensionxpuissance","mixseriesxtensionxpuissancexenergie"):
                values.insert(3,values[2])
            return name,values
    return None


def solve(text):
    request = parse(text)
    return execute(*request) if request is not None else None


def make(name,rng,level):
    chain=CHAINS[name]
    values=[rng.randint(1,30*level) for _ in range(arity(chain))]
    if chain[-1]=="transfert":
        values[-1]=rng.choice((1,2,4,5,8,10,20,25,40,50,100))
    expected=verify(name,values)
    if expected is None:
        raise ValueError("Recette non entière.")
    if execute(name,values)!=expected:
        raise RuntimeError("Désaccord entre le calcul et son oracle.")
    return question(name,values), expected[0]


def exercise(rng,level):
    q,a=make(rng.choice(sorted(CHAINS)),rng,level)
    return q,str(a)
