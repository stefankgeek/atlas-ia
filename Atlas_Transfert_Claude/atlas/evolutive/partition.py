"""Neuroplasticité : séparer les paramètres d'une couche en deux groupes,
entraîner chaque groupe depuis le même parent, recomposer puis comparer.
Le format ADL et la topologie sont conservés. Pas de partage de VRAM.
"""
import json
import random
import time
from pathlib import Path

from . import adl, eteint, tasks_data
from .dnge import exact_accuracy, tensors

KEY="partition_067_carnet"
WEEK=7*86400
MAX_PARAMS=1000000


def candidates(dnge,task):
    row=dnge.active(task)
    if not row or task=="machines" or row["params"]>MAX_PARAMS or not (Path(row["path"])/"model.pt").is_file():
        return None
    if any(eteint.off(dnge.store,k+task) for k in ("réseau:","exercice:")) or time.time()-(dnge.store.get_meta(KEY,{}) or {}).get(task,0)<WEEK:
        return None
    spec=json.loads(row["spec"])
    if not any(dnge._layer(spec,path)["dim"]>=4 for path,_ in dnge._top_dense(spec)):
        return None
    return {"task":task,"active":row["id"]}


def split_train(dnge,model,spec,task,steps=40,seed=1):
    """Deux clones indépendants, seuls les neurones assignés sont modifiables.
    Chaque groupe voit son propre sous-ensemble des exemples d'entraînement.
    Les autres poids restent bit à bit identiques au parent.
    """
    import torch
    if not 1<=steps<=100:
        raise ValueError("Nombre de pas hors limites.")
    pairs=[p for p in dnge._top_dense(spec) if dnge._layer(spec,p[0])["dim"]>=4]
    if not pairs or len(task["train"])<2 or adl.count_params(model)>MAX_PARAMS:
        raise ValueError("Réseau ou corpus non partitionnable.")
    path,_=max(pairs,key=lambda p:dnge._layer(spec,p[0])["dim"])
    key=dnge._key(path)
    original={k:v.detach().cpu().clone() for k,v in model.state_dict().items()}
    keys=(key+".weight",key+".bias")
    dim=original[keys[0]].shape[0]
    groups=(list(range(0,dim,2)),list(range(1,dim,2)))
    recomposed={k:v.clone() for k,v in original.items()}
    rows=list(task["train"])
    random.Random(seed).shuffle(rows)
    for i,group in enumerate(groups):
        if dnge.stop_check():
            raise InterruptedError("Division interrompue.")
        branch=adl.compile(spec,dnge.known_ops())
        branch.load_state_dict(original)
        # Eval évite le bruit de Dropout ; le gradient reste actif.
        branch.eval()
        params=dict(branch.named_parameters())
        for name,p in params.items():
            p.requires_grad_(name in keys)
        hooks=[]
        for name in keys:
            param=params[name]
            mask=torch.zeros_like(param)
            mask[group]=1
            hooks.append(param.register_hook(lambda grad,m=mask: grad*m))
        optimizer=torch.optim.Adam([params[k] for k in keys],lr=float(spec["entraînement"]["lr"]))
        x,y=tensors(rows[i::2])
        rng=torch.Generator().manual_seed(seed+i)
        for _ in range(steps):
            if dnge.stop_check():
                raise InterruptedError("Division interrompue.")
            batch=torch.randint(0,len(x),(min(64,len(x)),),generator=rng)
            out=branch(x[batch])
            loss=torch.nn.functional.cross_entropy(out.reshape(-1,out.shape[-1]),y[batch].reshape(-1))
            if not torch.isfinite(loss):
                raise ValueError("Perte non finie.")
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
        for hook in hooks:
            hook.remove()
        for name in keys:
            result=params[name].detach()
            if not torch.isfinite(result).all():
                raise ValueError("Poids non finis.")
            recomposed[name][group]=result[group]
    result=adl.compile(spec,dnge.known_ops())
    result.load_state_dict(recomposed)
    return result,{"couche":key,"groupes":[len(g) for g in groups],"exemples":[len(rows[i::2]) for i in range(2)],"pas":2*steps}


def run(dnge,task,active):
    if (candidates(dnge,task) or {}).get("active")!=active:
        return {"non_applicable":"réseau éteint, changé ou en repos"}
    started=time.monotonic()
    store=dnge.store
    model,spec,row=dnge.load(active)
    data=tasks_data.get(task)
    before=exact_accuracy(model,data["valid"])
    candidate,detail=split_train(dnge,model,spec,data)
    score=exact_accuracy(candidate,data["valid"])
    report={"actif":active,"avant_validation":before,"validation":score,"division":detail,"accepted":False}
    verdict="rejeté (aucun gain en validation)"
    if score>before and not dnge.stop_check():
        previous=json.loads(row["metrics"] or "{}")
        old=exact_accuracy(model,data["sealed"])
        final=exact_accuracy(candidate,data["sealed"])
        floor=max(old,previous.get("meilleur") or 0,previous.get("test_scellé") or 0)
        report.update(test_scellé=final,avant_scellé=old)
        verdict="rejeté (régression scellée)"
        if final>=floor and not dnge.stop_check():
            metrics={**previous,"validation":score,"test_scellé":final,"meilleur":max(floor,final),
                     "paramètres":row["params"],"division":detail,"pas":detail["pas"],"durée_s":round(time.monotonic()-started,3)}
            nid=dnge.save(candidate,spec,task,metrics,"croissance : recomposition",active)
            report.update(id=nid,accepted=dnge.activate(nid,"recomposition validée",expected_active=active)["state"]=="actif")
            verdict="intégré" if report["accepted"] else "gardé sans activation"
    if dnge.stop_check() and not report["accepted"]:
        raise InterruptedError("Division interrompue.")
    store.experiment("dnge","Division et recomposition d'une couche","Deux groupes entraînés séparément peuvent enrichir la compétence.",
                     "Chaque groupe part du même réseau et ne modifie que ses neurones. La validation sélectionne, le test scellé contrôle.",
                     report,verdict,{"durée_s":round(time.monotonic()-started,3)},
                     "Le parent est conservé ; la topologie reste identique, la division ne crée pas de nouveaux neurones.")
    store.set_meta(KEY,{**(store.get_meta(KEY,{}) or {}),task:time.time()})
    return report
