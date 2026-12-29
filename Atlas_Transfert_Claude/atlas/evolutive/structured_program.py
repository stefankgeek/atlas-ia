"""Programmes de traitement de données typés et bornés, sans LLM.

Le langage d'entrée est un AST d'expressions restreint et un plan de parcours.
Aucun import, appel de fonction arbitraire, attribut, accès disque ou réseau.
L'interprète vérifie les cas avant émission de Python, puis un deuxième moteur
(l'artefact compilé) confirme ces mêmes résultats. Pas de preuve universelle.
"""
import ast
import json
import operator
import re

PREFIX = re.compile(r"^\s*(?:programme natif|native program)\s*:\s*", re.I)
MAX_INPUT = 12000
MAX_ITEMS = 64
MAX_INT = 1000000
MAX_STR = 256
BIN = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod}
CMP = {ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt,
       ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge}
REDUCE = {"sum": sum, "min": min, "max": max, "count": len}
FUN = {"abs": abs, "len": len}


def scalar(x):
    return type(x) is bool or (type(x) is int and abs(x)<=MAX_INT) or (type(x) is str and len(x)<=MAX_STR)


def item(x):
    return scalar(x) or (type(x) is dict and len(x)<=12 and all(
        type(k) is str and 0<len(k)<=64 and scalar(v) for k,v in x.items()))


def data(x):
    return type(x) is list and len(x)<=MAX_ITEMS and all(item(v) for v in x)


def expression(text):
    if type(text) is not str or not 1<=len(text)<=160:
        raise ValueError("Expression trop longue ou absente.")
    tree = ast.parse(text, mode="eval").body
    if sum(1 for _ in ast.walk(tree))>48:
        raise ValueError("Expression trop complexe.")

    def check(n, depth=0):
        if depth>8:
            raise ValueError("Expression trop profonde.")
        children=[]
        if type(n) is ast.Constant and scalar(n.value):
            pass
        elif type(n) is ast.Name and n.id=="x":
            pass
        elif type(n) is ast.Subscript and isinstance(n.value,ast.Name) and n.value.id=="x" and (
                isinstance(n.slice,ast.Constant) and type(n.slice.value) is str and 0<len(n.slice.value)<=64):
            pass
        elif type(n) is ast.BinOp and type(n.op) in BIN:
            children=[n.left,n.right]
        elif type(n) is ast.Compare and len(n.ops)==1 and type(n.ops[0]) in CMP:
            children=[n.left,n.comparators[0]]
        elif type(n) is ast.UnaryOp and type(n.op) in (ast.USub,ast.Not):
            children=[n.operand]
        elif type(n) is ast.IfExp:
            children=[n.test,n.body,n.orelse]
        elif type(n) is ast.Call and isinstance(n.func,ast.Name) and n.func.id in FUN and len(n.args)==1 and not n.keywords:
            children=n.args
        elif type(n) is ast.BoolOp and type(n.op) in (ast.And,ast.Or) and 2<=len(n.values)<=4:
            children=n.values
        else:
            raise ValueError("Expression hors du langage natif.")
        for child in children:
            check(child,depth+1)
    check(tree)
    return tree


def evaluate(n,x):
    def val(a):
        return evaluate(a,x)
    def require(v,kind):
        if type(v) is not kind:
            raise ValueError("Type incompatible dans l’expression.")
        return v
    if type(n) is ast.Constant:
        result=n.value
    elif type(n) is ast.Name:
        result=x
    elif type(n) is ast.Subscript:
        result=require(x,dict)[n.slice.value]
    elif type(n) is ast.BinOp:
        a,b=val(n.left),val(n.right)
        if type(n.op) is ast.Add and type(a) is type(b) is str:
            result=a+b
        else:
            result=BIN[type(n.op)](require(a,int),require(b,int))
    elif type(n) is ast.Compare:
        a,b=val(n.left),val(n.comparators[0])
        if not scalar(a) or not scalar(b) or type(a) is not type(b):
            raise ValueError("Comparaison de types différents.")
        result=CMP[type(n.ops[0])](a,b)
    elif type(n) is ast.UnaryOp:
        a=val(n.operand)
        result=-require(a,int) if isinstance(n.op,ast.USub) else not require(a,bool)
    elif type(n) is ast.IfExp:
        result=val(n.body if require(val(n.test),bool) else n.orelse)
    elif type(n) is ast.Call:
        a=val(n.args[0])
        result=abs(require(a,int)) if n.func.id=="abs" else len(require(a,str))
    elif type(n) is ast.BoolOp:
        # Court-circuit identique à Python, mais valeurs booléennes exigées.
        result=isinstance(n.op,ast.And)
        for child in n.values:
            result=require(val(child),bool)
            if result!=isinstance(n.op,ast.And):
                break
    else:
        raise ValueError("Expression non autorisée.")
    if not item(result):
        raise ValueError("Résultat hors limites.")
    return result


def plan(spec):
    if type(spec) is not list or not 1<=len(spec)<=8:
        raise ValueError("Une à huit étapes attendues.")
    phases=[]
    for i,stage in enumerate(spec):
        if type(stage) is not dict or len(stage)!=1:
            raise ValueError("Une opération par étape.")
        op,v=next(iter(stage.items()))
        if op in ("map","filter"):
            phases.append((op,expression(v)))
        elif op=="sort" and v in ("asc","desc"):
            phases.append((op,v))
        elif op=="take" and type(v) is int and 0<=v<=MAX_ITEMS:
            phases.append((op,v))
        elif op=="group-count" and type(v) is str and 0<len(v)<=64:
            phases.append((op,v))
        elif op=="reduce" and type(v) is str and v in REDUCE and i==len(spec)-1:
            phases.append((op,v))
        else:
            raise ValueError("Opérations map, filter, sort, take, group-count et reduce terminal uniquement.")
    return phases


def interpret(phases, values):
    if not data(values):
        raise ValueError("Liste de 64 valeurs ou enregistrements bornés maximum.")
    result=list(values)
    for op,arg in phases:
        if op=="map":
            result=[evaluate(arg,x) for x in result]
        elif op=="filter":
            keep=[]
            for x in result:
                ok=evaluate(arg,x)
                if type(ok) is not bool:
                    raise ValueError("Le filtre doit renvoyer un booléen.")
                if ok:
                    keep.append(x)
            result=keep
        elif op=="sort":
            if any(type(x) is not int for x in result):
                raise ValueError("Tri numérique sur entiers uniquement.")
            result=sorted(result,reverse=arg=="desc")
        elif op=="take":
            result=result[:arg]
        elif op=="group-count":
            counts={}
            for x in result:
                if type(x) is not dict or type(x.get(arg)) is not str:
                    raise ValueError("Le groupe doit être un champ texte.")
                key=x[arg]
                counts[key]=counts.get(key,0)+1
            result=[{"clé":k,"nombre":counts[k]} for k in sorted(counts)]
        else:
            if arg!="count" and any(type(x) is not int for x in result):
                raise ValueError("Agrégation sur entiers uniquement.")
            result=REDUCE[arg](result)
            if not scalar(result):
                raise ValueError("Agrégation hors limites.")
    return result


def build(phases):
    lines=["def traiter(donnees):","    resultat = list(donnees)"]
    for op,arg in phases:
        if op=="map":
            lines.append("    resultat = ["+ast.unparse(arg)+" for x in resultat]")
        elif op=="filter":
            lines.append("    resultat = [x for x in resultat if "+ast.unparse(arg)+"]")
        elif op=="sort":
            lines.append("    resultat = sorted(resultat, reverse="+repr(arg=="desc")+")")
        elif op=="take":
            lines.append("    resultat = resultat[:"+str(arg)+"]")
        elif op=="group-count":
            lines.extend(["    groupes = {}","    for x in resultat:",
                          "        cle = x["+repr(arg)+"]","        groupes[cle] = groupes.get(cle, 0) + 1",
                          "    resultat = [{"+repr("clé")+": k, "+repr("nombre")+": groupes[k]} for k in sorted(groupes)]"])
        else:
            name="len" if arg=="count" else arg
            lines.append("    resultat = "+name+"(resultat)")
    return "\n".join(lines+["    return resultat",""])


def equal(a,b):
    # La comparaison Python simple confond 1 et True.
    if type(a) is not type(b):
        return False
    if isinstance(a,list):
        return len(a)==len(b) and all(equal(x,y) for x,y in zip(a,b))
    if isinstance(a,dict):
        return a.keys()==b.keys() and all(equal(a[k],b[k]) for k in a)
    return a==b


def validate(payload):
    if type(payload) is not dict or set(payload)!={"etapes","validation"}:
        raise ValueError("Objet JSON avec etapes et validation attendu.")
    phases=plan(payload["etapes"])
    rows=payload["validation"]
    if type(rows) is not list or not 3<=len(rows)<=16:
        raise ValueError("Trois à seize cas de validation attendus.")
    seen=set()
    results=[]
    for row in rows:
        if type(row) is not list or len(row)!=2 or not data(row[0]) or not (scalar(row[1]) or data(row[1])):
            raise ValueError("Chaque contrôle contient [liste d’entrée, résultat attendu].")
        key=json.dumps(row[0],sort_keys=True,ensure_ascii=False)
        if key in seen:
            raise ValueError("Les contrôles doivent être distincts.")
        seen.add(key)
        try:
            actual=interpret(phases,row[0])
            results.append(equal(actual,row[1]))
        except (ValueError,TypeError,ArithmeticError,KeyError):
            results.append(False)
    report={"correct":sum(results),"total":len(results),"validé":False,"étapes":len(phases)}
    if not all(results):
        return None,report
    source=build(phases)
    env={"__builtins__":{"list":list,"sorted":sorted,**FUN,**{k:v for k,v in REDUCE.items() if k!="count"}}}
    exec(compile(source,"<atlas-programme-natif>","exec"),env)
    for values, expected in rows:
        try:
            actual=env["traiter"](values)
        except (ValueError,TypeError,ArithmeticError,KeyError):
            return None,report
        if not equal(actual,expected):
            return None,report
    report["validé"]=True
    return source,report


def recognizes(text):
    return PREFIX.match(text) is not None


def answer(text,mode):
    if not recognizes(text):
        return None
    meta={"acee":True,"mode":mode,"llm":False,"route":"programme structuré natif",
          "model":"Interpréteur et compilateur local","sources":[],"memory":[],"unknown":True}
    try:
        if len(text)>MAX_INPUT:
            raise ValueError("Projet trop long.")
        source,report=validate(json.loads(text[PREFIX.match(text).end():]))
    except (ValueError,TypeError,SyntaxError,RecursionError) as exc:
        return "Spécification non admissible : "+str(exc),meta
    meta["programme_structuré"]=report
    if not source:
        return "Le programme ne passe pas tous les contrôles ; aucun code validé remis.",meta
    meta["unknown"]=False
    return ("Programme Python composé et contrôlé localement :\n\n```python\n"+source+
            "```\n\n"+str(report["correct"])+"/"+str(report["total"])+
            " contrôles réussis avec deux moteurs. Le code est destiné aux types et valeurs testés ; "
            "aucune garantie universelle. Aucun projet ou fichier modifié.",meta)


def benchmark(store,day):
    # Quatre mini-applications à partir de spécifications (aucun fichier réel).
    # Résultats de contrôle fournis indépendamment du moteur de traitement.
    projects=[
        ("stocks", [{"filter":'x["stock"]>0'},{"map":'x["stock"]*x["prix"]'},{"reduce":"sum"}],
         [[[],0],[[{"stock":2,"prix":3},{"stock":0,"prix":8}],6],[[{"stock":4,"prix":5}],20]]),
        ("capteurs",[{"map":"x if x>=0 else 0"},{"reduce":"max"}],
         [[[1,-2,3],3],[[-4,-3],0],[[6,0],6]]),
        ("documents",[{"filter":"len(x)>2"},{"map":"x+x"}],
         [[["a","abc"],["abcabc"]],[["XY","abcd"],["abcdabcd"]],[[],[]]]),
        ("scolarité",[{"filter":"x>=10"},{"reduce":"count"}],
         [[[0,10,20],2],[[9,8],0],[[12,14,16],3]]),
    ]
    results={}
    for name,stages,rows in projects:
        _,r=validate({"etapes":stages,"validation":rows})
        results[name]=r
    result={"jour":day,"correct":sum(r["validé"] for r in results.values()),"total":len(results),
            "cas":sum(r["total"] for r in results.values()),"projets":results}
    store.set_meta("benchmark_projets_nat",result)
    return result
