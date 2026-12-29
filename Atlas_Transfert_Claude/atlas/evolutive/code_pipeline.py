"""Synthèse bornée de fonctions Python par composition typée.

La demande choisit seulement des identifiants dans un registre. Le code est
assemblé avec des fragments statiques, puis contrôlé par un oracle distinct.
Aucun texte du demandeur n'est inséré dans le programme compilé.
"""
import random
from . import code_skill, language

PHRASES={
    "filtrer les nombres premiers":"premiers",
    "garder les nombres premiers":"premiers",
    "garder les nombres positifs":"positifs",
    "garder les nombres négatifs":"negatifs",
    "garder les nombres pairs":"pairs",
    "garder les nombres impairs":"impairs",
    "trier en ordre décroissant":"tri_desc",
    "supprimer les doublons":"unique",
    "trier la liste":"tri",
    "trier les nombres":"tri",
    "inverser la liste":"inverse",
    "calculer la somme":"somme",
    "compter les éléments":"compte",
}
# Type de sortie ; toutes les entrées sont des listes d'entiers.
STAGES={
    "premiers":("liste","    resultat = [x for x in resultat if est_premier(x)]"),
    "positifs":("liste","    resultat = [x for x in resultat if x > 0]"),
    "negatifs":("liste","    resultat = [x for x in resultat if x < 0]"),
    "pairs":("liste","    resultat = [x for x in resultat if x % 2 == 0]"),
    "impairs":("liste","    resultat = [x for x in resultat if x % 2 != 0]"),
    "unique":("liste","    uniques = []\n    for x in resultat:\n        if x not in uniques:\n            uniques.append(x)\n    resultat = uniques"),
    "tri":("liste","    resultat = tri_croissant(resultat)"),
    "tri_desc":("liste","    resultat = tri_croissant(resultat)[::-1]"),
    "inverse":("liste","    resultat = resultat[::-1]"),
    "somme":("entier","    total = 0\n    for x in resultat:\n        total += x\n    resultat = total"),
    "compte":("entier","    resultat = len(resultat)"),
}
# Variantes écrites indépendamment du premier algorithme. Elles ne
# remplacent jamais le registre sur disque et doivent réussir l'oracle.
ALT_STAGES={
    "unique":"    vus = set()\n    uniques = []\n    for x in resultat:\n        if x not in vus:\n            vus.add(x)\n            uniques.append(x)\n    resultat = uniques",
}
ALT_PRIME="""def est_premier(n):
    if n < 2:
        return False
    if n == 2:
        return True
    if n % 2 == 0:
        return False
    d = 3
    while d * d <= n:
        if n % d == 0:
            return False
        d += 2
    return True
"""
ALT_SORT="""def tri_croissant(valeurs):
    resultat = list(valeurs)
    for i in range(len(resultat)):
        p = i
        for j in range(i + 1, len(resultat)):
            if resultat[j] < resultat[p]:
                p = j
        resultat[i], resultat[p] = resultat[p], resultat[i]
    return resultat
"""
REPAIRABLE={"unique","premiers","tri","tri_desc"}
VARIANTS={"base","alternative"}

MAX_STAGES=4


def valid(stages):
    return (2<=len(stages)<=MAX_STAGES and all(s in STAGES for s in stages)
            and all(STAGES[s][0]=="liste" for s in stages[:-1]))


def recognize(text):
    if not isinstance(text,str) or len(text)>200 or "\n" in text:
        return None
    match=code_skill.PREFIX.fullmatch(language.norm(text).rstrip(" .?"))
    if not match:
        return None
    parts=match[1].split(" puis ")
    stages=tuple(PHRASES.get(p) for p in parts)
    return stages if valid(stages) else None


def build(stages,variant="base"):
    if not valid(stages) or variant not in VARIANTS:
        raise ValueError("Composition hors du registre ou incompatibilité de types.")
    helpers=[]
    if "premiers" in stages:
        helpers.append(ALT_PRIME if variant=="alternative" else code_skill.TASKS["primalite"][1])
    if "tri" in stages or "tri_desc" in stages:
        helpers.append(ALT_SORT if variant=="alternative" else code_skill.TASKS["tri"][1])
    body=["def traiter(valeurs):",
          "    if not isinstance(valeurs, list) or len(valeurs) > 1000:",
          '        raise ValueError("liste de 1000 entiers au maximum attendue")',
          "    if any(not isinstance(x, int) or abs(x) > 1000000 for x in valeurs):",
          '        raise ValueError("entiers entre -1000000 et 1000000 attendus")',
          "    resultat = list(valeurs)"]
    body.extend(ALT_STAGES.get(s,STAGES[s][1]) if variant=="alternative" else STAGES[s][1] for s in stages)
    body.append("    return resultat")
    return "\n\n".join(helpers+["\n".join(body)])+"\n"


def oracle(stages,items):
    """Référence indépendante des fragments générés."""
    value=items[:]
    for stage in stages:
        if stage=="premiers":
            value=list(filter(lambda x:x>1 and all(x%d for d in range(2,x)),value))
        elif stage=="positifs":
            value=list(filter(lambda x:x>0,value))
        elif stage=="negatifs":
            value=list(filter(lambda x:x<0,value))
        elif stage=="pairs":
            value=list(filter(lambda x:(x & 1)==0,value))
        elif stage=="impairs":
            value=list(filter(lambda x:(x & 1)==1,value))
        elif stage=="unique":
            value=list(dict.fromkeys(value))
        elif stage=="tri":
            value=sorted(value)
        elif stage=="tri_desc":
            value=sorted(value,reverse=True)
        elif stage=="inverse":
            value=list(reversed(value))
        elif stage=="somme":
            value=sum(value)
        elif stage=="compte":
            value=sum(1 for _ in value)
    return value


def verify(stages,variant="base",second=False):
    if not valid(stages) or variant not in VARIANTS:
        return {"correct":0,"total":0}
    rng=random.Random(66014 if second else 66010)
    cases=([[-1],[-5,-5,-5],[97,97,101,0,-2],[42,41,40,39,38,37]] if second
           else [[],[0],[2,2,3,-4,1,1,5],[9,0,-1,2,3,7,5,4,1]])
    cases += [[rng.randint(-1000,1000) if second else rng.randint(-30,100)
               for _ in range(rng.randint(1,40) if second else rng.randint(0,40))] for _ in range(36)]
    env={"__builtins__":{"any":any,"isinstance":isinstance,"int":int,"ValueError":ValueError,
                         "range":range,"abs":abs,"list":list,"len":len,"set":set}}
    count=0
    try:
        exec(compile(build(stages,variant),"<atlas-composition>","exec"),env)
        fn=env["traiter"]
        for case in cases:
            copy=case[:]
            actual=fn(copy)
            expected=oracle(stages,case)
            count+=type(actual) is type(expected) and actual==expected and copy==case
    except Exception:
        pass
    return {"correct":count,"total":len(cases)}


def answer(text,mode):
    stages=recognize(text)
    if not stages:
        return None
    return answer_plan(stages,mode)


def answer_plan(stages,mode):
    if not valid(stages):
        return None
    stats=verify(stages)
    first=dict(stats)
    variant="base"
    second=None
    if (not stats["total"] or stats["correct"]!=stats["total"]) and REPAIRABLE.intersection(stages):
        candidate=verify(stages,variant="alternative")
        if candidate["total"] and candidate["correct"]==candidate["total"]:
            second=verify(stages,variant="alternative",second=True)
            if second["total"] and second["correct"]==second["total"]:
                stats,variant=candidate,"alternative"
    meta={"acee":True,"llm":False,"mode":mode,"route":"composition Python native",
          "model":"Registre Python local","composition_python":{"étapes":list(stages),**stats,
              "variante":variant,"premier_contrôle":first,"réparé":variant=="alternative","second_contrôle":second},"sources":[],"memory":[]}
    if not stats["total"] or stats["correct"]!=stats["total"]:
        return "Contrôle de la composition échoué. Atlas ne propose pas ce programme.",dict(meta,unknown=True)
    repair=(f"La première variante a échoué ; le repli a réussi deux séries de contrôles, dont {second['correct']}/{second['total']} cas supplémentaires.\n\n" if variant=="alternative" else "")
    return ("Fonction composée localement : "+ " → ".join(stages)+".\n\n"+repair+
            "Entrée : liste de 1000 entiers au maximum, bornés à ±1 000 000.\n\n"
            "```python\n"+build(stages,variant)+"```\n\n"
            f"Contrôle : {stats['correct']}/{stats['total']} cas, résultat et non-modification de l'entrée. "
            "Composition du registre fermé, sans génération arbitraire ni preuve générale.",meta)


EXAM=(
    ("positifs","tri"), ("unique","inverse"), ("premiers","tri","compte"),
    ("positifs","unique","somme"), ("tri","inverse","unique"), ("unique","premiers","somme"),
    ("premiers","inverse","tri","compte"), ("positifs","tri","inverse","somme"),
    ("pairs","unique","tri_desc"), ("impairs","tri","compte"),
    ("negatifs","tri_desc","somme"), ("tri_desc","unique","inverse"),
)


def benchmark(store,day):
    scores=[verify(s) for s in EXAM]
    alternatives=[verify(s,"alternative") for s in EXAM if REPAIRABLE.intersection(s)]
    result={"jour":day,"compositions":len(EXAM),"correct":sum(x["correct"] for x in scores),
            "total":sum(x["total"] for x in scores),"llm":False,
            "alternatives_correct":sum(x["correct"] for x in alternatives),
            "alternatives_total":sum(x["total"] for x in alternatives)}
    store.set_meta("benchmark_pipeline_natif",result)
    return result
