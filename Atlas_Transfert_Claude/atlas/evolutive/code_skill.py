"""Petits programmes Python issus d'un registre de compétences fermé.

Le texte du chat ne devient jamais du code exécutable. Seuls les programmes
littéraux de ce module sont compilés et testés avec des oracles indépendants.
Ce n'est pas un générateur de code général ni un apprentissage de poids.
"""
import math
import random
import re
from .language import norm

TASKS = {
    "factorielle": (
        "Calcule la factorielle d'un entier de 0 à 1000.",
        """def factorielle(n):
    if not isinstance(n, int) or not 0 <= n <= 1000:
        raise ValueError("entier de 0 à 1000 attendu")
    resultat = 1
    for i in range(2, n + 1):
        resultat *= i
    return resultat
""", "factorielle"),
    "pgcd": (
        "Calcule le plus grand commun diviseur de deux entiers (signés).",
        """def pgcd(a, b):
    a, b = abs(a), abs(b)
    while b:
        a, b = b, a % b
    return a
""", "pgcd"),
    "tri": (
        "Trie une liste d'entiers en ordre croissant sans modifier l'original.",
        """def tri_croissant(valeurs):
    resultat = list(valeurs)
    for i in range(1, len(resultat)):
        x = resultat[i]
        j = i
        while j > 0 and resultat[j - 1] > x:
            resultat[j] = resultat[j - 1]
            j -= 1
        resultat[j] = x
    return resultat
""", "tri_croissant"),
    "primalite": (
        "Indique si un entier est premier, par division jusqu'à sa racine carrée.",
        """def est_premier(n):
    if n < 2:
        return False
    d = 2
    while d * d <= n:
        if n % d == 0:
            return False
        d += 1
    return True
""", "est_premier"),
}
PREFIX = re.compile(r"(?:écris|ecris|crée|cree|génère|genere|donne(?:-moi)?) (?:une|la) fonction python (?:pour |qui )(.+)")
INTENT = {
    "factorielle": {"calculer la factorielle", "calcule la factorielle", "calculer une factorielle"},
    "pgcd": {"calculer le pgcd", "calcule le pgcd", "calculer le plus grand commun diviseur"},
    "tri": {"trier une liste", "trier une liste d'entiers", "trie une liste d'entiers"},
    "primalite": {"tester la primalité", "tester si un nombre est premier", "vérifier si un nombre est premier"},
}


def recognize(text):
    if not isinstance(text,str) or len(text)>200 or "\n" in text:
        return None
    match=PREFIX.fullmatch(norm(text).rstrip(" .?"))
    if not match:
        return None
    return next((key for key,phrases in INTENT.items() if match[1] in phrases),None)


def cases(key):
    rng=random.Random(66007)
    if key=="factorielle":
        for n in [0,1,2,1000]+[rng.randint(0,100) for _ in range(36)]:
            yield (n,),math.factorial(n)
    elif key=="pgcd":
        for a,b in [(0,0),(0,40),(-42,14),(1,-1)]+[(rng.randint(-10000,10000),rng.randint(-10000,10000)) for _ in range(36)]:
            yield (a,b),math.gcd(a,b)
    elif key=="tri":
        for xs in [[],[1],[2,1],[-1,0,-1]]+[[rng.randint(-20,20) for _ in range(rng.randint(0,40))] for _ in range(36)]:
            yield (xs,),sorted(xs)
    elif key=="primalite":
        for n in [-1,0,1,2,3,4,49,97]+[rng.randint(2,1000) for _ in range(32)]:
            # Oracle naïf distinct du programme généré.
            yield (n,), n>1 and all(n%d for d in range(2,n))


def verify(key):
    """Compile uniquement le code statique du registre, jamais de texte reçu."""
    import copy
    if key not in TASKS:
        return {"correct":0,"total":0}
    _,source,name=TASKS[key]
    env={"__builtins__":{"isinstance":isinstance,"int":int,"ValueError":ValueError,
                         "range":range,"abs":abs,"list":list,"len":len}}
    checked=list(cases(key))
    correct=0
    try:
        exec(compile(source,"<atlas-registre>","exec"),env)
        fn=env[name]
        for args,expected in checked:
            local_args=copy.deepcopy(args)
            actual=fn(*local_args)
            correct+=type(actual) is type(expected) and actual==expected and args==local_args
    except Exception:
        pass
    return {"correct":correct,"total":len(checked)}


def answer(text,mode):
    key=recognize(text)
    if key is None:
        return None
    count=verify(key)
    if not count["total"] or count["correct"]!=count["total"]:
        return ("Le contrôle interne du programme a échoué. Atlas ne propose pas ce code.",
                {"acee":True,"llm":False,"mode":mode,"unknown":True,"route":"code natif"})
    intro,source,_=TASKS[key]
    return (f"{intro}\n\n```python\n{source}```\n\n"
            f"Contrôle local : {count['correct']}/{count['total']} cas réussis ; "
            "exemple issu d'un registre interne, sans LLM. Ce contrôle n'est pas une preuve générale de correction.",
            {"acee":True,"llm":False,"mode":mode,"route":"code natif","model":"Registre Python local",
             "code_skill":{"tâche":key,**count},"sources":[],"memory":[]})


def benchmark(store,day):
    results={key:verify(key) for key in TASKS}
    report={"jour":day,"compétences":results,"correct":sum(x["correct"] for x in results.values()),
            "total":sum(x["total"] for x in results.values()),"llm":False}
    store.set_meta("benchmark_code_natif",report)
    return report
