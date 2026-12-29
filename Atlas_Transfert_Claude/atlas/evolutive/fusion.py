"""Neuroplasticité inter-réseaux : tentative bornée de fusion de poids compatibles.

Les réseaux doivent traiter la même tâche et présenter la même architecture.
La sélection de l'interpolation ne consulte que la validation ; le test
scellé sert au contrôle final. Le donneur est conservé et l'activation est
atomique, avec le même mécanisme de retour arrière que DNGE.
"""
import json
import time
from pathlib import Path

from . import adl, eteint, tasks_data
from .dnge import exact_accuracy

KEY="fusion_067_carnet"
WEEK=7*86400
MAX_PARAMS=1000000
RATIOS=(.25,.5,.75)


def candidates(store):
    marks=eteint.marks(store)
    book=store.get_meta(KEY,{}) or {}
    now=time.time()
    for active in store.rows("SELECT * FROM networks WHERE state='actif' AND params<=? ORDER BY id",(MAX_PARAMS,)):
        domain=active["domain"]
        if any(k+domain in marks for k in ("réseau:","exercice:")) or domain=="machines" or now-book.get(domain,0)<WEEK:
            continue
        if not (Path(active["path"])/"model.pt").is_file():
            continue
        donors=store.rows("SELECT * FROM networks WHERE state='archivé' AND domain=? AND hash=? AND params=? ORDER BY id DESC LIMIT 10",
                          (domain,active["hash"],active["params"]))
        # Classement par validation uniquement. Le modèle scellé ne guide pas la recherche.
        donors=[d for d in donors if (Path(d["path"])/"model.pt").is_file()]
        if donors:
            donor=max(donors,key=lambda d: json.loads(d["metrics"] or "{}").get("validation",0))
            return {"task":domain,"active":active["id"],"donor":donor["id"]}
    return None


def mix(first,second,ratio):
    """Interpolation structurée sans toucher aux deux réseaux sources."""
    import torch
    a,b=first.state_dict(),second.state_dict()
    if a.keys()!=b.keys() or not 0<ratio<1:
        raise ValueError("Réseaux incompatibles.")
    out={}
    for k in a:
        x,y=a[k],b[k]
        if x.shape!=y.shape or x.dtype!=y.dtype:
            raise ValueError("Dimensions incompatibles.")
        if x.is_floating_point():
            if not torch.isfinite(x).all() or not torch.isfinite(y).all():
                raise ValueError("Poids non finis.")
            out[k]=torch.lerp(x,y,ratio)
            if not torch.isfinite(out[k]).all():
                raise ValueError("Fusion non finie.")
        elif torch.equal(x,y):
            out[k]=x.clone()
        else:
            raise ValueError("État non flottant différent.")
    return out


def run(dnge,task,active,donor):
    started=time.monotonic()
    store=dnge.store
    cur=dnge.active(task)
    other=store.one("SELECT * FROM networks WHERE id=?",(donor,))
    if not cur or cur["id"]!=active or not other or other["state"]!="archivé" or other["domain"]!=task or other["hash"]!=cur["hash"] or other["params"]!=cur["params"] or cur["params"]>MAX_PARAMS:
        return {"non_applicable":"réseaux non compatibles ou changés"}
    if any(eteint.off(store,k+task) for k in ("réseau:","exercice:")):
        return {"non_applicable":"réseau éteint"}
    model,spec,_=dnge.load(active)
    source,_,_=dnge.load(donor)
    data=tasks_data.get(task)
    before=exact_accuracy(model,data["valid"])
    best=None
    notes=[]
    for ratio in RATIOS:
        if dnge.stop_check():
            raise InterruptedError("Fusion interrompue.")
        try:
            candidate=adl.compile(spec,dnge.known_ops())
            candidate.load_state_dict(mix(model,source,ratio))
            score=exact_accuracy(candidate,data["valid"])
        except (ValueError,RuntimeError) as err:
            notes.append({"ratio":ratio,"erreur":str(err)[:160]})
            continue
        notes.append({"ratio":ratio,"validation":score})
        if score>before and (best is None or score>best[0]):
            best=(score,ratio,candidate)
    report={"actif":active,"donneur":donor,"avant_validation":before,"candidats":notes,"accepted":False}
    verdict="rejeté (aucun gain en validation)"
    if best:
        if dnge.stop_check():
            raise InterruptedError("Fusion interrompue.")
        score,ratio,candidate=best
        # Aucun choix alternatif en fonction du résultat scellé.
        oldsealed=exact_accuracy(model,data["sealed"])
        sealed=exact_accuracy(candidate,data["sealed"])
        previous=json.loads(cur["metrics"] or "{}")
        floor=max(oldsealed,previous.get("test_scellé") or 0,previous.get("meilleur") or 0)
        report.update(ratio=ratio,validation=score,test_scellé=sealed,avant_scellé=oldsealed)
        if sealed>=floor and not dnge.stop_check():
            metrics={**previous,"validation":score,"test_scellé":sealed,"meilleur":max(floor,sealed),
                     "paramètres":cur["params"],"fusion_donneur":donor,"fusion_ratio":ratio,
                     "durée_s":round(time.monotonic()-started,3),"avant":oldsealed,"pas":0}
            nid=dnge.save(candidate,spec,task,metrics,"fusion compatible",active)
            row=dnge.activate(nid,"fusion validée sans régression",expected_active=active)
            report.update(id=nid,accepted=row["state"]=="actif")
            verdict="intégré" if report["accepted"] else "gardé sans activation"
        else:
            verdict="rejeté (contrôle scellé ou interruption)"
    if dnge.stop_check() and not report["accepted"]:
        raise InterruptedError("Fusion interrompue.")
    store.experiment("dnge","Fusion de deux réseaux compatibles",
                     "Une interpolation de poids améliore la validation sans régression.",
                     "Trois ratios comparés sur validation ; seul le meilleur peut être contrôlé ensuite.",
                     report,verdict,{"durée_s":round(time.monotonic()-started,3)},
                     "Le donneur et l'ancien réseau sont conservés. Une fusion n'est pas nécessairement meilleure.")
    book=store.get_meta(KEY,{}) or {}
    store.set_meta(KEY,{**book,task:time.time()})
    return report
