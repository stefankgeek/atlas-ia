"""Contrôle multi-moteurs fourni par l'utilisateur, sans entraînement.
Le corpus n'est jamais enregistré dans la base évolutive.
"""
import hashlib
import json
import re
from . import causal, cooperation, learned_router, program_graph, structured_program as sp, synthesis, document_question

PREFIX=re.compile(r"^\s*(?:examen d.autonomie natif|native autonomy exam)\s*:\s*",re.I)
ENGINES=("chaîne","langage","causal","programme","fonction","document")


def recognizes(text):
    return bool(PREFIX.match(text))


def solve(store,engine,entry):
    if engine=="chaîne":
        return cooperation.execute(entry)[-1]["valeur"]
    if engine=="langage":
        if type(entry) is not str or len(entry)>1900:
            raise ValueError("Texte invalide.")
        _,meta=learned_router.answer(store,"Plan appris : "+entry,"strict")
        if meta["unknown"]:
            return None
        return meta["chaîne_native"][-1]["valeur"]
    if engine=="causal":
        value,_=causal.infer(entry)
        return str(value) if value is not None else None
    if engine=="document":
        # Même analyseur et sélection de phrases que le chat, mais corpus
        # transitoire fourni par l'examinateur ; aucun accès à la mémoire.
        if type(entry) is not dict or set(entry)!={"question","extraits"} or type(entry["extraits"]) is not list:
            raise ValueError("Question et extraits d'examen attendus.")
        excerpts=entry["extraits"]
        if not 1<=len(excerpts)<=12 or any(type(x) is not str or len(x)>600 for x in excerpts):
            raise ValueError("Extraits d'examen bornés attendus.")
        parsed=document_question.parse(entry["question"])
        if parsed is None:
            return None
        lang,topic=parsed
        wanted=document_question.subject(topic)
        matched=[p for x in excerpts if (p:=document_question.sentence(x,wanted))]
        return {"langue":lang,"sujet":topic,"extraits":matched} if matched else None
    if engine=="fonction":
        if type(entry) is not dict or set(entry)!={"exemples","entree"}:
            raise ValueError("Exemples et entrée inédite attendus.")
        train,check,types=synthesis.parse(entry["exemples"])
        args=entry["entree"]
        if type(args) is not list or tuple(map(type,args))!=types[0] or not all(synthesis.bounded(x,type(x)) for x in args):
            raise ValueError("Entrée de fonction invalide.")
        if any(args==row[0] for row in train+check):
            raise ValueError("Le contrôle externe doit être inédit.")
        source,_=synthesis.synthesize(entry["exemples"])
        if source is None:
            return None
        env={"__builtins__":{"abs":abs,"min":min,"max":max,"len":len}}
        exec(compile(source,"<atlas-examen-fonction>","exec"),env)
        result=env["fonction"](*args)
        return result if synthesis.bounded(result,types[1]) else None
    if type(entry) is not dict or set(entry)!={"noeuds","sortie","entree"}:
        raise ValueError("Entrée de programme invalide.")
    parsed,out,_=program_graph.compile_graph({"noeuds":entry["noeuds"],"sortie":entry["sortie"],"validation":[]})
    return program_graph.interpret(parsed,out,entry["entree"])


def evaluate(store,rows):
    if type(rows) is not list or not 4<=len(rows)<=32:
        raise ValueError("Quatre à 32 contrôles externes attendus.")
    model=store.get_meta(learned_router.KEY) or {}
    seen=set()
    results=[]
    # Validation préalable : pas de comptage partiel d'un fichier mal formé.
    for row in rows:
        if type(row) is not dict or set(row)!={"moteur","entree","attendu"} or row["moteur"] not in ENGINES:
            raise ValueError("Chaque contrôle contient moteur, entree, attendu.")
        key=json.dumps([row["moteur"],row["entree"]],sort_keys=True,ensure_ascii=True)
        if key in seen:
            raise ValueError("Contrôles dupliqués.")
        seen.add(key)
    counts={k:{"total":0,"correct":0,"réponses":0,"abstentions":0,"indisponibles":0,"rejets_attendus":0,"rejets_corrects":0,"réponses_attendues":0,"réponses_correctes":0} for k in ENGINES}
    for row in rows:
        engine=row["moteur"]
        count=counts[engine]
        count["total"]+=1
        unavailable=engine=="langage" and not model.get("active")
        if unavailable:
            count["indisponibles"]+=1
            actual=None
        else:
            try:
                actual=solve(store,engine,row["entree"])
            except (ValueError,TypeError,KeyError,ArithmeticError,SyntaxError,RecursionError):
                actual=None
        count["réponses"]+=actual is not None
        count["abstentions"]+=actual is None and not unavailable
        count["rejets_attendus"]+=row["attendu"] is None
        correct=not unavailable and sp.equal(actual,row["attendu"])
        count["correct"]+=correct
        if row["attendu"] is None:
            count["rejets_corrects"]+=correct
        else:
            count["réponses_attendues"]+=1
            count["réponses_correctes"]+=correct
        results.append({"moteur":engine,"correct":correct,"réponse":actual is not None,"indisponible":unavailable})
    stable=(store.get_meta(learned_router.KEY) or {})==model
    return {"moteurs":counts,"correct":sum(c["correct"] for c in counts.values()),"total":len(rows),
            "moteurs_couverts":sum(c["total"]>0 for c in counts.values()),
            "moteurs_total":len(ENGINES),"modèle_stable":stable,
            "réponses_correctes":sum(c["réponses_correctes"] for c in counts.values()),
            "réponses_attendues":sum(c["réponses_attendues"] for c in counts.values()),
            "rejets_corrects":sum(c["rejets_corrects"] for c in counts.values()),
            "rejets_attendus":sum(c["rejets_attendus"] for c in counts.values()),
            "cas":results,"empreinte":hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest(),
            "llm":False,"provenance":"fournie par l'utilisateur, indépendance du corpus non vérifiée"}


def answer(store,text,mode):
    if not recognizes(text):
        return None
    meta={"acee":True,"mode":mode,"llm":False,"route":"examen multimoteur natif","unknown":True,"sources":[],"memory":[]}
    try:
        if len(text)>24000:
            raise ValueError("Examen trop grand.")
        report=evaluate(store,json.loads(text[PREFIX.match(text).end():]))
    except (ValueError,TypeError,RecursionError,SyntaxError) as exc:
        return "Examen invalide : "+str(exc),meta
    meta["examen_autonomie"]=report
    meta["unknown"]=report["correct"]!=report["total"] or not report["modèle_stable"]
    lines=[f"- {k} : {v['correct']}/{v['total']} corrects, {v['abstentions']} abstentions, {v['indisponibles']} indisponibles" for k,v in report["moteurs"].items() if v["total"]]
    return "Examen externe multimoteur, sans LLM ni entraînement :\n"+"\n".join(lines)+f"\n\nMoteurs couverts : {report['moteurs_couverts']}/{report['moteurs_total']}. Réponses correctes : {report['réponses_correctes']}/{report['réponses_attendues']}. Rejets corrects : {report['rejets_corrects']}/{report['rejets_attendus']}. Modèle de langage stable : {'oui' if report['modèle_stable'] else 'non (contrôle à refaire)'}.\n\nCe contrôle porte uniquement sur les cas fournis ; il ne démontre pas une intelligence universelle.",meta


def daily(store,day):
    """Petit contrôle de fonctionnement intégré, pas un examen externe."""
    graph={"noeuds":[{"nom":"retenus","source":"entree","etapes":[{"filter":"x>=10"}]},
                    {"nom":"somme","source":"retenus","etapes":[{"reduce":"sum"}]},
                    {"nom":"nombre","source":"retenus","etapes":[{"reduce":"count"}]}],
           "sortie":["somme","nombre"]}
    rows=[
        {"moteur":"chaîne","entree":[{"operation":"addition","arguments":[714,203]}],"attendu":917},
        {"moteur":"chaîne","entree":[{"operation":"hex","arguments":["0x97"]},{"operation":"parite","arguments":["$1"]}],"attendu":1},
        {"moteur":"langage","entree":"convertis 0x7d en décimal puis ajoute 13 au résultat","attendu":138},
        {"moteur":"langage","entree":"écris une histoire sur les nuages","attendu":None},
        {"moteur":"causal","entree":{"variables":[{"nom":"Z","parents":[],"p":["2/7"]}],"requete":"Z","observation":{},"intervention":{}},"attendu":"2/7"},
        {"moteur":"causal","entree":{"variables":[{"nom":"Z","parents":[],"p":["2/7"]}],"requete":"Z","observation":{},"intervention":{"Z":0}},"attendu":"0"},
        {"moteur":"programme","entree":{**graph,"entree":[1,11,15,0]},"attendu":{"somme":26,"nombre":2}},
        {"moteur":"programme","entree":{**graph,"entree":[-1,4]},"attendu":{"somme":0,"nombre":0}},
    ]
    report=evaluate(store,rows)
    report.update(jour=day,provenance="contrôle interne synthétique, non indépendant")
    store.set_meta("autonomy_067_report",report)
    return report
