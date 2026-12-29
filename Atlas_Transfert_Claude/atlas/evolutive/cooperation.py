"""Composition typée de compétences locales. Pas de LLM, de code libre ni de réseau.
Les experts neuronaux sont consultés uniquement via leur précalcul vérifié ; sinon
le calcul exact est clairement indiqué. Aucun résultat de chat ne sert d'examen.
"""
import hashlib
import json
import random
import re

from . import expertise, structured_program, synthesis

PREFIX = re.compile(r"^\s*(?:chaîne native|chaine native|native chain)\s*:\s*", re.I)
PROJECT = re.compile(r"^\s*(?:projet natif|native project)\s*:\s*", re.I)
EXTERNAL = re.compile(r"^\s*(?:examen externe natif|native external exam)\s*:\s*", re.I)
AUDIT = re.compile(r"^\s*(?:bilan autonomie native|native autonomy report)\s*[?!.]?\s*$", re.I)
# Formulation bornée, pas de compréhension linguistique générale.
NATURAL = re.compile(r"^\s*(?:convertis|convertir) (0x[0-9a-f]{1,3}) en décimal puis ajoute ([0-9]{1,2})\s*[?!.]?\s*$", re.I)
ENGLISH = re.compile(r"^\s*convert (0x[0-9a-f]{1,3}) to decimal then add ([0-9]{1,2})\s*[?!.]?\s*$", re.I)
MAX_STEPS = 8
MAX_TEXT = 12000
KEY = "cooperation_067_benchmark"
DOMAIN = "composition de compétences"


def recognizes(text):
    return any(p.match(text) for p in (PREFIX, PROJECT, AUDIT, EXTERNAL, NATURAL, ENGLISH))


def parse(text):
    match = NATURAL.match(text) or ENGLISH.match(text)
    if match:
        return [{"operation":"hex","arguments":[match[1].lower()]},
                {"operation":"addition","arguments":["$1",int(match[2])]}]
    if len(text) > MAX_TEXT:
        raise ValueError("Demande trop longue.")
    return json.loads(text[PREFIX.match(text).end():])


def number(x, low, high):
    if type(x) is not int or not low <= x <= high:
        raise ValueError(f"Entier attendu entre {low} et {high}.")
    return x


def operation(name, args):
    """Entrées vérifiées ; résultat exact séparé du cache neuronal."""
    if name == "hex" and len(args) == 1 and type(args[0]) is str and re.fullmatch(r"0x[0-9a-fA-F]{1,3}", args[0]):
        return int(args[0],16), f"convertis {args[0]} en décimal", "hexadécimal"
    if name == "addition" and len(args) == 2:
        a,b = (number(v,0,999999) for v in args)
        return a+b, f"{a}+{b}" if max(a,b)<=99 else None, "addition"
    if name == "ohm" and len(args) == 2:
        r,i = number(args[0],1,199),number(args[1],1,30)
        return r*i, f"calcule la tension pour {r} ohms et {i} A", "ohm"
    if name == "parite" and len(args) == 1:
        n = number(args[0],0,4095)
        bits = format(n,"012b")
        return n.bit_count()%2, f"parité de {bits}", "parité"
    if name == "inversion" and len(args) == 1:
        n = number(args[0],0,99999)
        s = f"{n:05d}"
        return int(s[::-1]), f"inverse les chiffres de {s}", "inversion"
    raise ValueError("Opération ou arguments non reconnus (hex, addition, ohm, parite, inversion).")


def execute(plan, store=None, stop=lambda:False):
    if type(plan) is not list or not 1<=len(plan)<=MAX_STEPS:
        raise ValueError("Une à huit étapes attendues.")
    trace = []
    # Valider et calculer la totalité avant toute consultation neuronale.
    prepared = []
    for step in plan:
        if stop():
            raise InterruptedError("Calcul interrompu.")
        if type(step) is not dict or set(step)!={"operation","arguments"} or type(step["arguments"]) is not list or len(step["arguments"])>2:
            raise ValueError("Étape attendue : operation et arguments.")
        args = []
        for v in step["arguments"]:
            if type(v) is str and v.startswith("$"):
                if not re.fullmatch(r"\$[1-8]",v) or int(v[1:])>len(prepared):
                    raise ValueError("Référence uniquement vers une étape antérieure.")
                v=prepared[int(v[1:])-1][0]
            args.append(v)
        prepared.append(operation(step["operation"],args))
    for value,query,domain in prepared:
        if stop():
            raise InterruptedError("Calcul interrompu.")
        engine = "calcul exact"
        network = None
        if store is not None and query:
            # Aucun comptage ni trace persistante : le texte peut être éphémère.
            try:
                hit = expertise.answer(store,query,record=False)
            except (OSError,ValueError,TypeError):
                hit = None
            if hit:
                info=hit[1].get("expert_neuronal",{})
                # expertise vérifie le cache et son empreinte en transaction.
                if info.get("domain")==domain and info.get("network") is not None:
                    engine="expert neuronal précalculé et vérifié"
                    network=info["network"]
        trace.append({"domaine":domain,"valeur":value,"voie":engine,"réseau":network})
    return trace


def solve(text):
    """Voie ACEE pure, sans consulter les poids ou la mémoire."""
    if not any(p.match(text) for p in (PREFIX,NATURAL,ENGLISH)):
        return None
    try:
        if len(text)>MAX_TEXT:
            return None
        return execute(parse(text))[-1]["valeur"]
    except (ValueError,TypeError,KeyError,RecursionError,ArithmeticError):
        return None


def exercise(rng, level):
    # Oracle indépendant des fonctions d'exécution. Niveaux 1-3 :
    # composition à deux étapes, puis trois, puis transfert électronique.
    a,b=rng.randrange(1,1000),rng.randrange(1,100)
    if level==1:
        return f"Convertis {hex(a)} en décimal puis ajoute {b}",str(a+b)
    if level==2:
        plan=[{"operation":"hex","arguments":[hex(a)]},
              {"operation":"addition","arguments":["$1",b]},
              {"operation":"parite","arguments":["$2"]}]
        value=bin(a+b).count("1")%2
    else:
        r,i=rng.randrange(1,200),rng.randrange(1,31)
        plan=[{"operation":"ohm","arguments":[r,i]},
              {"operation":"addition","arguments":["$1",a]},
              {"operation":"inversion","arguments":["$2"]}]
        value=int(str(r*i+a).zfill(5)[::-1])
    return "Chaîne native : "+json.dumps(plan,ensure_ascii=True),str(value)


def project(payload):
    """Trois fichiers proposés, jamais écrits : traitement, CLI JSON, tests.
    Seul le générateur fermé de la 0.66 produit le code ; les entrées ne sont pas
    exécutées comme du Python libre. Les tests générés réutilisent les contrôles
    fournis, ils ne sont pas des preuves indépendantes supplémentaires.
    """
    if type(payload) is dict and set(payload)=={"entrainement","validation"}:
        source,report=synthesis.synthesize(payload)
        report.update(correct=report["validation_correct"],total=report["validation_total"])
        if source:
            source += "\ndef traiter(donnees):\n    return fonction(*donnees)\n"
    else:
        source, report = structured_program.validate(payload)
    if not source:
        return None,report
    rows = json.dumps(payload["validation"],ensure_ascii=True)
    files = {"traitement.py":source,
             "main.py":'import json, sys\nfrom traitement import traiter\n\nif __name__ == "__main__":\n    print(json.dumps(traiter(json.load(sys.stdin)), ensure_ascii=True))\n',
             "test_traitement.py":'import json, unittest\nfrom traitement import traiter\n\nCAS = json.loads('+repr(rows)+')\n\nclass Tests(unittest.TestCase):\n    def test_controles(self):\n        for entree, attendu in CAS:\n            with self.subTest(entree=entree):\n                self.assertEqual(json.dumps(traiter(entree), sort_keys=True), json.dumps(attendu, sort_keys=True))\n\nif __name__ == "__main__":\n    unittest.main()\n'}
    for name,code in files.items():
        compile(code,name,"exec")
    return files,report


def external_exam(rows):
    """Contrôles fournis séparément par le propriétaire ; aucun apprentissage
    ni modification du corpus, même si les réponses sont fausses."""
    if type(rows) is not list or not 3<=len(rows)<=32:
        raise ValueError("Trois à 32 contrôles externes sont attendus.")
    verdicts,seen=[],set()
    for row in rows:
        if type(row) is not dict or set(row)!={"etapes","attendu"} or type(row["attendu"]) is not int:
            raise ValueError("Chaque contrôle contient etapes et attendu entier.")
        key=json.dumps(row["etapes"],sort_keys=True,ensure_ascii=True)
        if key in seen:
            raise ValueError("Les contrôles doivent être distincts.")
        seen.add(key)
        try:
            actual=execute(row["etapes"])[-1]["valeur"]
        except (ValueError,TypeError,ArithmeticError,KeyError):
            actual=None
        verdicts.append({"correct":actual==row["attendu"],"réponse":actual is not None})
    return {"correct":sum(x["correct"] for x in verdicts),
            "réponses":sum(x["réponse"] for x in verdicts),"total":len(verdicts),
            "empreinte":hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest(),"cas":verdicts}


def audit(store):
    result = store.get_meta(KEY)
    if not result:
        return "Aucun bilan des chaînes natives enregistré. Active l'intelligence évolutive et attends le contrôle quotidien.",True
    return (f"Contrôle borné du {result['jour']} : {result['correct']}/{result['total']} chaînes exactes, "
            f"{result['abstentions']}/{result['hors_domaine']} demandes invalides rejetées. "
            "Ce diagnostic ne mesure pas l'intelligence générale. Les contrôles ne sont pas des données d'entraînement."),False


def answer(store,text,mode):
    if not recognizes(text):
        return None
    meta={"acee":True,"mode":mode,"llm":False,"route":"coopération native 067",
          "model":"Compétences composées Atlas","sources":[],"memory":[],"unknown":True}
    try:
        if len(text)>MAX_TEXT:
            raise ValueError("Demande trop longue.")
        if AUDIT.match(text):
            body,meta["unknown"]=audit(store)
            return body,meta
        if EXTERNAL.match(text):
            rep=external_exam(json.loads(text[EXTERNAL.match(text).end():]))
            meta["examen_externe"]=rep
            meta["unknown"]=rep["correct"]!=rep["total"]
            return (f"Contrôles fournis : {rep['correct']}/{rep['total']} corrects, "
                    f"{rep['réponses']}/{rep['total']} réponses. Aucun entraînement ni sélection de modèle ; "
                    "l'indépendance du jeu dépend de sa provenance.",meta)
        if PROJECT.match(text):
            files,rep=project(json.loads(text[PROJECT.match(text).end():]))
            meta["contrôles_projet"]=rep
            if files is None:
                return "Les contrôles ont échoué ; aucun projet proposé.",meta
            meta["unknown"]=False
            return ("Projet Python local proposé (aucun fichier écrit). Contrôles de traitement : "
                    f"{rep['correct']}/{rep['total']}.\n\n"+"\n\n".join(f"### {name}\n\n```python\n{code}```" for name,code in files.items()),meta)
        trace=execute(parse(text),store)
    except (ValueError,TypeError,SyntaxError,RecursionError,ArithmeticError,KeyError) as exc:
        return "Demande non admissible : "+str(exc),meta
    meta["unknown"]=False
    meta["chaîne_native"]=trace
    meta["experts_distincts"]=len({s["réseau"] for s in trace if s["réseau"] is not None})
    lines=[f"{i}. {s['domaine']} : {s['valeur']} ({s['voie']})." for i,s in enumerate(trace,1)]
    return "Résultat final : "+str(trace[-1]["valeur"])+".\n\n"+"\n".join(lines),meta


def benchmark(store,day,stop=lambda:False):
    # Corpus réservé : combinaisons jamais utilisées pour entraîner DNGE ou
    # régler la structure. Oracle écrit séparément du mécanisme de composition.
    rng=random.Random(67019)
    cases=[]
    for _ in range(32):
        a,b=rng.randrange(1000,3990),rng.randrange(100)
        p=[{"operation":"hex","arguments":[hex(a)]},
           {"operation":"addition","arguments":["$1",b]},
           {"operation":"parite","arguments":["$2"]}]
        if a+b<=4095:
            cases.append((p,bin(a+b).count("1")%2))
    for _ in range(16):
        r,i=rng.randrange(1,200),rng.randrange(1,31)
        p=[{"operation":"ohm","arguments":[r,i]},
           {"operation":"inversion","arguments":["$1"]}]
        cases.append((p,int(str(r*i).zfill(5)[::-1])))
    invalid=[[],[{"operation":"addition","arguments":["$2",1]}],
             [{"operation":"ohm","arguments":[0,1]}],[{"operation":"exec","arguments":[]}],
             [{"operation":"addition","arguments":[True,1]}]]
    correct=abstentions=0
    by_domain={}
    for p,want in cases:
        if stop():
            return None
        got=execute(p)[-1]["valeur"]
        correct+=got==want
        key=p[-1]["operation"]
        row=by_domain.setdefault(key,{"correct":0,"total":0})
        row["correct"]+=got==want
        row["total"]+=1
    for p in invalid:
        try:
            execute(p)
        except ValueError:
            abstentions+=1
    if stop():
        return None
    result={"jour":day,"correct":correct,"total":len(cases),"abstentions":abstentions,"hors_domaine":len(invalid),
            "domaines":by_domain,"empreinte":hashlib.sha256(repr((cases,invalid)).encode()).hexdigest(),
            "llm":False,"type":"composition symbolique, pas examen neuronal"}
    store.set_meta(KEY,result)
    return result
