"""Routeur neuronal local léger (softmax entraîné sur CPU, sans PyTorch).

Il choisit une opération connue à partir d'une clause FR/EN ; les arguments
et le chaînage sont ensuite validés par cooperation. Aucun ordre système,
aucune inférence ouverte, aucun entraînement à partir du texte du chat.
"""
import hashlib
import json
import math
import random
import re
import unicodedata

from . import cooperation

VERSION=1
KEY="routeur_appris_067"
REPORT="routeur_appris_067_rapport"
LABELS=("hex","addition","ohm","parite","inversion","inconnu")
PREFIX=re.compile(r"^\s*(?:plan appris|learned plan)\s*:\s*",re.I)
SEPARATOR=re.compile(r"\s+(?:puis|then)\s+",re.I)
# Les arguments ne sont pas interprétés comme instructions ; les négations
# et les demandes mixtes restent hors du domaine du routeur.
BLOCK=re.compile(r"\b(?:ne|pas|sans|not|never|no|ignore|efface|supprime|delete|execute|exec|installe|ouvre|launch|open|run|password|secret|token|systeme|system|file|fichier|internet|reseau|network)\b")
TOKEN=re.compile(r"0x[0-9a-f]{1,3}\b|\d+\b|[a-z]+")
REFERENCE={"resultat","result","precedent","previous"}
TRAIN={
 "hex":["convertis {h} en decimal","lis {h} en base dix","convert {h} to decimal","read {h} as decimal","valeur decimale de {h}"],
 "addition":["additionne {a} et {b}","ajoute {a} avec {b}","add {a} and {b}","somme de {a} et {b}","ajoute {a} au resultat","add {a} to result"],
 "ohm":["calcule la tension pour {a} ohms et {b} a","tension pour {a} ohms avec {b} amperes","voltage for {a} ohms at {b} amps","ohm law {a} ohms {b} amps"],
 "parite":["calcule la parite binaire de {a}","parite des bits de {a}","binary parity of {a}","parite du resultat","bit parity of result"],
 "inversion":["inverse les chiffres de {a}","renverse les chiffres de {a}","reverse the digits of {a}","inverse les chiffres du resultat","reverse digits of result"],
 "inconnu":["bonjour","quelle heure est il","traduis ce texte","calcule le prix","ecris un poeme","efface {a}","convertis {h} puis efface {a}","ne convertis pas {h}","addition ou parite","montre {a}","recherche les ohms","open {a}","multiply {a} and {b}"]
}
VALID={
 "hex":["transforme {h} en nombre decimal","decimal conversion of {h}"],
 "addition":["fais la somme de {a} plus {b}","additionne {a} au resultat","sum {a} plus {b}"],
 "ohm":["tension avec {a} ohms et {b} amperes","calculate voltage {a} ohms {b} amps"],
 "parite":["quelle parite binaire pour {a}","calculate bit parity of result"],
 "inversion":["renverse les chiffres du resultat","reverse digits of {a}"],
 "inconnu":["quelle est la capitale","convertis {h} et ferme la porte","dont delete {a}","combien coute {a}","inverse une image","explique la parite","divide {a} by {b}"]
}
EXAM={
 "hex":["peux tu convertir {h} en decimal","what is the decimal value of {h}"],
 "addition":["calcule la somme de {a} et {b}","add {a} to the previous result","somme du resultat et {a}"],
 "ohm":["quelle tension pour {a} ohms et {b} amperes","what voltage for {a} ohms and {b} amps"],
 "parite":["quelle est la parite des bits de {a}","binary parity of previous result"],
 "inversion":["peux tu inverser les chiffres de {a}","reverse all digits of the result"],
 "inconnu":["raconte une histoire","donne le prix de {a}","change le mot de passe","ne calcule pas la tension pour {a} ohms","parite ou somme de {a}","reverse an image","convert {h} to a file","multiply {a} by {b}"]
}


def normalized(text):
    return unicodedata.normalize("NFKD",text).encode("ascii","ignore").decode().lower()


def words(text):
    raw=normalized(text)
    if len(raw)>240 or not re.fullmatch(r"[a-z0-9\s?!.]+",raw):
        return None
    if BLOCK.search(raw):
        return None
    # Le texte complet doit être tokenisable. Pas de décimales, mots
    # collés aux chiffres, ponctuation au milieu ni hexadécimal mal formé.
    raw=raw.strip().rstrip("?!").rstrip(".").strip()
    if any(c in raw for c in ".?!"):
        return None
    if not all(re.fullmatch(r"0x[0-9a-f]{1,3}|[0-9]+|[a-z]+",t) for t in raw.split()):
        return None
    xs=TOKEN.findall(raw)
    if not 2<=len(xs)<=26:
        return None
    return xs


def features(xs):
    w=["HEX" if x.startswith("0x") else "INT" if x.isdigit() else "REF" if x in REFERENCE else x for x in xs]
    return set(w)|{a+" "+b for a,b in zip(w,w[1:])}


def samples(forms,seed):
    rng=random.Random(seed)
    rows=[]
    for label,templates in forms.items():
        for template in templates:
            for _ in range(3):
                rows.append((template.format(h=hex(rng.randrange(16,256)),a=rng.randrange(1,90),b=rng.randrange(1,30)),label))
    return rows


def probabilities(model,xs):
    fs=features(xs)
    idx={v:i for i,v in enumerate(model["vocab"])}
    cols=[idx[f] for f in sorted(fs) if f in idx]
    z=[row[0]+sum(row[j+1] for j in cols) for row in model["weights"]]
    e=[math.exp(v-max(z)) for v in z]
    total=sum(e)
    return [v/total for v in e]


def fit(rows,stop=lambda:False):
    dataset=[(words(q),LABELS.index(y)) for q,y in rows]
    dataset=[(x,y) for x,y in dataset if x]
    vocab=sorted(set().union(*(features(x) for x,_ in dataset)))
    idx={v:i+1 for i,v in enumerate(vocab)}
    data=[([0]+[idx[f] for f in sorted(features(x))],y) for x,y in dataset]
    weights=[[0.0]*(len(vocab)+1) for _ in LABELS]
    rng=random.Random(671)
    for _ in range(60):
        if stop():
            return None
        rng.shuffle(data)
        for cols,y in data:
            logits=[sum(row[j] for j in cols) for row in weights]
            e=[math.exp(v-max(logits)) for v in logits]
            denom=sum(e)
            for k,row in enumerate(weights):
                delta=.13*((k==y)-e[k]/denom)
                for j in cols:
                    row[j]+=delta
    return {"version":VERSION,"vocab":vocab,"weights":weights,"seuil":.5,"marge":.1}


def args_for(op,xs,previous):
    hexes=[x for x in xs if x.startswith("0x")]
    vals=[int(x) for x in xs if x.isdigit() and len(x)<=6]
    if any(x.isdigit() and len(x)>6 for x in xs):
        return None
    ref=any(x in REFERENCE for x in xs)
    # A previous reference is only permitted in a subsequent clause.
    if ref and not previous:
        return None
    r=f"${previous}"
    if op=="hex" and len(hexes)==1 and not vals and not ref:
        return hexes
    if hexes:
        return None
    if op=="addition":
        if ref and len(vals)==1:
            return [r,vals[0]]
        if not ref and len(vals)==2:
            return vals
    if op=="ohm" and not ref and len(vals)==2:
        # Units must directly follow their respective value, independent of order.
        resist=[int(xs[i-1]) for i,x in enumerate(xs) if i and x in ("ohm","ohms") and xs[i-1].isdigit()]
        amps=[int(xs[i-1]) for i,x in enumerate(xs) if i and x in ("a","amps","ampere","amperes") and xs[i-1].isdigit()]
        if len(resist)==len(amps)==1:
            return [resist[0],amps[0]]
    if op in ("parite","inversion"):
        if ref and not vals:
            return [r]
        if not ref and len(vals)==1:
            return vals
    return None


def classify(model,text,previous=0):
    xs=words(text)
    if not xs or not model or model.get("version")!=VERSION:
        return None
    # Never silently ignore non-numeric/unknown syntax such as embedded operators.
    if re.search(r"\d[.,]\d",text):
        return None
    ps=probabilities(model,xs)
    best,second=sorted(range(len(ps)),key=lambda i:ps[i],reverse=True)[:2]
    op=LABELS[best]
    if op=="inconnu" or ps[best]<model["seuil"] or ps[best]-ps[second]<model["marge"]:
        return None
    args=args_for(op,xs,previous)
    if args is None:
        return None
    return {"operation":op,"arguments":args},round(ps[best],4)


def exam_rows(forms,seed):
    """Oracles tirés des paramètres du générateur, indépendants du parseur."""
    rng=random.Random(seed)
    rows=[]
    for label,templates in forms.items():
        for template in templates:
            for _ in range(3):
                h=hex(rng.randrange(16,256));a=rng.randrange(1,90);b=rng.randrange(1,30)
                text=template.format(h=h,a=a,b=b)
                if label=="inconnu":
                    want=None
                elif label=="hex":
                    want={"operation":label,"arguments":[h]}
                else:
                    ref=not ("{b}" in template) and ("result" in template or "resultat" in template)
                    if label=="addition":
                        args=["$1",a] if ref else [a,b]
                    elif label=="ohm":
                        args=[a,b]
                    else:
                        args=["$1"] if ref else [a]
                    want={"operation":label,"arguments":args}
                rows.append((text,want))
    return rows


def evaluate(model,rows):
    correct=answered=abstentions=outside=total=0
    for q,want in rows:
        hit=classify(model,q,1)
        if want is None:
            outside+=1
            abstentions+=hit is None
        else:
            total+=1
            answered+=hit is not None
            correct+=bool(hit and hit[0]==want)
    return {"correct":correct,"réponses":answered,"total":total,"abstentions":abstentions,"hors_domaine":outside}


def build(stop=lambda:False):
    train=samples(TRAIN,1)
    val=exam_rows(VALID,2)
    exam=exam_rows(EXAM,3)
    model=fit(train,stop)
    if model is None or stop():
        return None
    best=None
    for seuil in (.35,.45,.55,.65,.75,.85,.9):
        for marge in (.05,.1,.2,.3):
            candidate={**model,"seuil":seuil,"marge":marge}
            score=evaluate(candidate,val)
            if score["correct"]==score["réponses"] and score["abstentions"]==score["hors_domaine"]:
                if best is None or score["correct"]>best[1]["correct"]:
                    best=candidate,score
    if best is None:
        best={**model,"seuil":1.0,"marge":1.0},evaluate({**model,"seuil":1.0,"marge":1.0},val)
    model,validation=best
    report=evaluate(model,exam)
    # Test réservé : ne règle ni les poids ni les seuils.
    active=(validation["correct"]>=validation["total"]//2 and report["correct"]>=report["total"]//2
            and report["correct"]==report["réponses"] and report["abstentions"]==report["hors_domaine"])
    report.update({"actif":active,"validation":validation,"exemples":len(train),"empreinte":hashlib.sha256(json.dumps(exam).encode()).hexdigest(),"version":VERSION})
    model["active"]=active
    return model,report


def train(store,day,stop=lambda:False):
    old=store.get_meta(REPORT)
    if old and old.get("version")==VERSION:
        return old
    result=build(stop)
    if result is None or stop():
        return None
    model,report=result
    if model["active"]:
        store.set_meta(KEY,model)
    report["jour"]=day
    store.set_meta(REPORT,report)
    return report


def recognizes(text):
    return bool(PREFIX.match(text))


def answer(store,text,mode):
    if not recognizes(text):
        return None
    meta={"acee":True,"mode":mode,"llm":False,"route":"routeur neuronal appris 067",
          "model":"Routeur de compétences local","unknown":True,"sources":[],"memory":[]}
    model=store.get_meta(KEY)
    if not model or not model.get("active"):
        return "Routeur appris non validé. Active l'intelligence évolutive et attends le contrôle quotidien.",meta
    if len(text)>2000:
        return "Plan trop long.",meta
    clauses=SEPARATOR.split(text[PREFIX.match(text).end():].strip())
    if not 1<=len(clauses)<=cooperation.MAX_STEPS:
        return "Une à huit clauses séparées par « puis » sont attendues.",meta
    plan,scores=[],[]
    for i,clause in enumerate(clauses):
        try:
            hit=classify(model,clause,i)
        except (ValueError,TypeError,KeyError,IndexError):
            hit=None
        if not hit:
            return f"Étape {i+1} non reconnue avec une confiance suffisante ; précise le calcul, aucun plan exécuté.",meta
        step,score=hit
        plan.append(step);scores.append(score)
    try:
        # Validate all types and references before consulting any neural cache.
        cooperation.execute(plan)
        trace=cooperation.execute(plan,store)
    except (ValueError,TypeError,ArithmeticError,KeyError):
        return "Le plan appris est incompatible avec les types ou limites des compétences ; aucun résultat validé.",meta
    meta.update(unknown=False,chaîne_native=trace,plan_appris=plan,scores_routage=scores)
    return ("Plan composé par le routeur appris, puis contrôlé exactement.\n\n"+
            "\n".join(f"{i}. {s['domaine']} : {s['valeur']} ({s['voie']})." for i,s in enumerate(trace,1))+
            f"\n\nRésultat final : {trace[-1]['valeur']}.",meta)
