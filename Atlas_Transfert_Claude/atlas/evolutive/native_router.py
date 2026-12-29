"""Orchestrateur central des compétences sans LLM.

Une demande normale conserve la priorité historique des moteurs. Un plan
multi-demandes n'est créé que sur demande explicite ; chaque sous-question
est résolue indépendamment et aucun ordre de système n'est exécuté.
"""
import re
import sys

from . import (native_answers,code_skill,code_pipeline,program_language,
               program_workbench,web_aliases,web_claims,understanding,synthesis,context_learning,structured_program,cooperation,learned_router,causal,native_skills,document_synthesis,program_graph,autonomy_exam,document_compare,document_question)

BATCH=re.compile(r"^\s*(?:réponds aux questions suivantes|reponds aux questions suivantes|"
                 r"réponds à ces demandes|reponds a ces demandes|"
                 r"traite ces demandes séparément|traite ces questions séparément)\s*:",re.I)
MAX_TASKS=5


def single(memory,evo,chat,text,allow_memory=True,context=True,library=None):
    """L'ordre des voies strictes du chat reste inchangé."""
    if autonomy_exam.recognizes(text):
        return autonomy_exam.answer(evo.store,text,"strict")
    comparison=document_compare.answer(memory,chat,text,"strict",allowed=allow_memory,context=context)
    if comparison is not None:
        return comparison
    if (document_question.parse(text) or (None,))[0]=="fr":
        return document_question.answer(memory,text,"strict",allowed=allow_memory)
    if document_synthesis.recognizes(text):
        return document_synthesis.answer(memory,text,"strict",allowed=allow_memory and context)
    if program_graph.recognizes(text):
        return program_graph.answer(text,"strict")
    if native_skills.recognizes(text):
        return native_skills.answer(library,text,"strict",allowed=allow_memory and context)
    if learned_router.recognizes(text):
        return learned_router.answer(evo.store,text,"strict")
    if causal.recognizes(text):
        return causal.answer(text,"strict")
    if cooperation.recognizes(text):
        if cooperation.AUDIT.match(text) and not allow_memory:
            return "Bilan personnel indisponible sans mémoire.", {"llm":False,"unknown":True,"route":"coopération native 067"}
        return cooperation.answer(evo.store,text,"strict")
    # Une spécification explicite ne doit pas être interprétée comme un calcul.
    if synthesis.recognizes(text):
        return context_learning.lesson(text,"strict",allow_memory and context)
    if structured_program.recognizes(text):
        return structured_program.answer(text,"strict")
    if context_learning.recognizes(text):
        return context_learning.answer(memory,chat,text,"strict",allow_memory and context)
    own=native_answers.answer(memory,text,"strict",allowed=allow_memory,explicit_only=True)
    if own is not None:
        return own
    own=evo.chat_answer(text,allow_memory=allow_memory)
    if not own or not own[1].get("unknown") or own[1].get("conflict"):
        return own
    fallback=code_skill.answer(text,"strict") or code_pipeline.answer(text,"strict") or program_language.answer(text,"strict")
    if fallback is None and allow_memory and context:
        fallback=program_workbench.answer(memory,chat,text,"strict")
    if fallback is None and allow_memory and evo.config.get("curriculum_web",True):
        fallback=web_aliases.answer(memory,text,"strict")
    if fallback is None:
        fallback=native_answers.answer(memory,text,"strict",allowed=allow_memory)
    if fallback is None and document_question.recognizes(text):
        fallback=document_question.answer(memory,text,"strict",allowed=allow_memory)
    if fallback is None and allow_memory and context:
        fallback=native_answers.followup(memory,chat,text,"strict")
    if fallback is None and allow_memory and evo.config.get("curriculum_web",True):
        fallback=web_claims.answer(memory,text,"strict")
    if fallback is None and allow_memory:
        try:
            fallback=native_answers.answer(memory,text,"strict",learned=understanding.active_model(evo.store))
        except Exception as exc:
            print("Compréhension native :",repr(exc),file=sys.stderr)
    return fallback or own


def split(text):
    """None = pas de demande de plan ; liste vide = plan mal formé."""
    match=BATCH.match(text)
    if not match:
        return None
    if len(text)>2000:
        return []
    raw=text[match.end():].strip()
    # Les séparateurs sont explicites, pas un « puis » qui pourrait
    # appartenir à un programme. Une ligne correspond à une demande.
    if "\n" in raw:
        items=raw.splitlines()
    else:
        items=re.split(r"\s*;\s*",raw)
    items=[re.sub(r"^\s*(?:[-*•]\s+|\d{1,2}[.)]\s+)","",x.strip()).strip()
           for x in items if x.strip()]
    if not 2<=len(items)<=MAX_TASKS or any(not x or len(x)>400 or BATCH.match(x) for x in items):
        return []
    return items


def answer(memory,evo,chat,text,allow_memory=True,library=None):
    tasks=split(text)
    if tasks is None:
        return single(memory,evo,chat,text,allow_memory,library=library)
    metadata={"acee":True,"mode":"strict","llm":False,"route":"plan natif multi-demandes",
              "model":"Compétences locales","sources":[],"memory":[],"sous_demandes":[]}
    if not tasks:
        return ("Indique de deux à cinq demandes indépendantes, une par ligne ou séparées par un point-virgule.",
                dict(metadata,unknown=True))
    lines=[]
    unanswered=0
    for i,task in enumerate(tasks,1):
        try:
            result=single(memory,evo,chat,task,allow_memory=allow_memory,context=False)
        except (ValueError,TypeError,ArithmeticError):
            result=None
        if not result:
            result=("Compétence non reconnue.",{"unknown":True,"llm":False})
        body,meta=result
        # Un résultat d'une sous-demande ne devient jamais une instruction
        # ou un fait pour les suivantes. Aucun contexte inter-demande.
        unknown=bool(meta.get("unknown"))
        unanswered+=unknown
        lines.append(f"### Demande {i}\n\n"+body)
        metadata["sous_demandes"].append({"numéro":i,"route":meta.get("route","ACEE"),
                                         "réponse_disponible":not unknown,
                                         "incertitude":unknown})
        # Identifiant global dans le panneau ; le corps de la section
        # conserve ses références locales et ses extraits exacts.
        for src in meta.get("sources",()):
            metadata["sources"].append(dict(src,id=f"{i}.{src['id']}"))
        for note in meta.get("memory",()):
            if not any(n.get("id")==note.get("id") for n in metadata["memory"]):
                metadata["memory"].append(note)
    metadata["unknown"]=bool(unanswered)
    metadata["traitées"]=len(tasks)-unanswered
    metadata["total"]=len(tasks)
    lead=f"{len(tasks)} demandes traitées séparément, sans LLM ; {unanswered} avec incertitude ou sans réponse."
    return lead+"\n\n"+"\n\n".join(lines),metadata
