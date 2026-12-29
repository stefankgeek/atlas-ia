"""Transfert entre architectures différentes sur une tâche DNGE commune.

Le réseau donneur est gelé. Une branche témoin utilise les mêmes données,
l'initialisation et le budget, sans imitation. Aucun apprentissage sur le test.
"""
import json
import math
import time
from pathlib import Path

from . import adl, eteint, tasks_data
from .dnge import exact_accuracy, tensors
from .fusion import MAX_PARAMS, WEEK

KEY = "distillation_067_carnet"
STEPS = 200
TEMPERATURE = 2.0


def architecture(row):
    spec = json.loads(row["spec"])
    return spec["entrée"], spec["sortie"], spec["couches"]


def eligible(current, donor):
    return (current and donor and current["state"] == "actif"
            and donor["state"] == "archivé"
            and current["domain"] == donor["domain"] != "machines"
            and current["hash"] != donor["hash"]
            and architecture(current) != architecture(donor)
            and max(current["params"], donor["params"]) <= MAX_PARAMS
            and all((Path(row["path"]) / "model.pt").is_file() for row in (current, donor)))


def candidates(store):
    book = store.get_meta(KEY, {}) or {}
    for current in store.rows("SELECT * FROM networks WHERE state='actif' AND params<=? ORDER BY id", (MAX_PARAMS,)):
        task = current["domain"]
        if time.time() - book.get(task, 0) < WEEK or any(eteint.off(store, k + task) for k in ("réseau:", "exercice:")):
            continue
        donors = store.rows("SELECT * FROM networks WHERE state='archivé' AND domain=? AND hash!=? AND params<=? ORDER BY id DESC LIMIT 10",
                            (task, current["hash"], MAX_PARAMS))
        donors = [row for row in donors if eligible(current, row)]
        if donors:
            donor = max(donors, key=lambda row: json.loads(row["metrics"] or "{}").get("validation", 0) or 0)
            return {"task": task, "active": current["id"], "donor": donor["id"]}
    return None


def train_pair(dnge, model, donor, spec, data, steps=STEPS):
    import torch
    from torch.nn import functional as F
    if not 1 <= steps <= STEPS:
        raise ValueError("Budget de distillation invalide.")
    x, y = tensors(data["train"], "cpu")
    batch = min(64, len(x), int(spec["entraînement"]["lot"]))
    donor.eval()
    outputs = []
    for imitate in (False, True):
        # Même initialisation, lot et aléa pour les deux branches.
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(671)
            student = adl.compile(spec, dnge.known_ops())
            student.load_state_dict(model.state_dict())
            student.train()
            opt = torch.optim.Adam(student.parameters(), lr=float(spec["entraînement"]["lr"]))
            gen = torch.Generator().manual_seed(671)
            for _ in range(steps):
                if dnge.stop_check():
                    raise InterruptedError("Distillation interrompue.")
                idx = torch.randint(len(x), (batch,), generator=gen)
                pred = student(x[idx])
                loss = F.cross_entropy(pred.flatten(0, -2), y[idx].flatten())
                if imitate:
                    with torch.no_grad():
                        target = donor(x[idx])
                    if pred.shape != target.shape or not torch.isfinite(target).all():
                        raise ValueError("Sortie donneur incompatible.")
                    soft = F.kl_div(F.log_softmax(pred / TEMPERATURE, -1),
                                    F.softmax(target / TEMPERATURE, -1),
                                    reduction="batchmean") / pred.shape[1]
                    loss = .5 * loss + .5 * TEMPERATURE ** 2 * soft
                if not torch.isfinite(loss):
                    raise FloatingPointError("Perte de distillation non finie.")
                opt.zero_grad()
                loss.backward()
                opt.step()
            outputs.append(student)
    return tuple(outputs)


def improves(before, control, candidate):
    return all(math.isfinite(x) and 0 <= x <= 1 for x in (before, control, candidate)) and candidate > max(before, control)


def run(dnge, task, active, donor):
    started = time.monotonic()
    store = dnge.store
    current = dnge.active(task)
    other = store.one("SELECT * FROM networks WHERE id=?", (donor,))
    if not eligible(current, other) or current["id"] != active:
        return {"non_applicable": "réseaux non compatibles ou changés"}
    if any(eteint.off(store, k + task) for k in ("réseau:", "exercice:")):
        return {"non_applicable": "réseau éteint"}
    if time.time() - (store.get_meta(KEY, {}) or {}).get(task, 0) < WEEK:
        return {"non_applicable": "repos hebdomadaire"}
    model, spec, _ = dnge.load(active)
    source, _, _ = dnge.load(donor)
    data = tasks_data.get(task)
    control, student = train_pair(dnge, model, source, spec, data)
    before, baseline, score = (exact_accuracy(net, data["valid"]) for net in (model, control, student))
    report = {"actif": active, "donneur": donor, "avant_validation": before,
              "témoin_validation": baseline, "validation": score, "accepted": False}
    verdict = "rejeté (aucun gain propre à la distillation)"
    if improves(before, baseline, score):
        if dnge.stop_check():
            raise InterruptedError("Distillation interrompue.")
        oldsealed = exact_accuracy(model, data["sealed"])
        sealed = exact_accuracy(student, data["sealed"])
        previous = json.loads(current["metrics"] or "{}")
        floor = max(oldsealed, previous.get("test_scellé") or 0, previous.get("meilleur") or 0)
        report.update(test_scellé=sealed, avant_scellé=oldsealed)
        verdict = "rejeté (régression scellée)"
        if sealed >= floor and not dnge.stop_check():
            metrics = {**previous, "validation": score, "test_scellé": sealed,
                       "meilleur": max(floor, sealed), "paramètres": current["params"],
                       "distillation_donneur": donor, "distillation_témoin": baseline,
                       "pas": STEPS, "appareil": "cpu", "avant": oldsealed,
                       "durée_s": round(time.monotonic() - started, 3)}
            nid = dnge.save(student, spec, task, metrics, "distillation inter-architectures", active)
            if dnge.stop_check():
                raise InterruptedError("Distillation interrompue.")
            row = dnge.activate(nid, "distillation validée", expected_active=active)
            report.update(id=nid, accepted=row["state"] == "actif")
            verdict = "intégré" if report["accepted"] else "gardé sans activation"
    if dnge.stop_check() and not report["accepted"]:
        raise InterruptedError("Distillation interrompue.")
    store.experiment("dnge", "Distillation inter-architectures",
                     "L'imitation d'un réseau distinct apporte un gain propre.",
                     "Deux branches à budget égal, même tâche, sélection sur validation puis test scellé.",
                     report, verdict, {"durée_s": round(time.monotonic() - started, 3)},
                     "Le donneur reste intact ; le témoin évite de confondre distillation et entraînement supplémentaire.")
    store.set_meta(KEY, {**(store.get_meta(KEY, {}) or {}), task: time.time()})
    return report


COMPRESSION_KEY = "compression_distillee_067_carnet"


def compression_candidate(dnge,task):
    """Propose une compression de la topologie déjà éligible à l'élagage."""
    row=dnge.active(task)
    if not row or task=="machines" or row["params"]>MAX_PARAMS or not (Path(row["path"])/"model.pt").is_file():
        return None
    if any(eteint.off(dnge.store,k+task) for k in ("réseau:","exercice:")) or time.time()-(dnge.store.get_meta(COMPRESSION_KEY,{}) or {}).get(task,0)<WEEK:
        return None
    metrics=json.loads(row["metrics"] or "{}")
    if (metrics.get("test_scellé") or 0)<.999:
        return None
    spec=json.loads(row["spec"])
    if not any(dnge._layer(spec,path)["dim"]>=16 for path,_ in dnge._top_dense(spec)):
        return None
    return {"task":task,"active":row["id"]}


def compression_choice(parent,control,distilled):
    if not all(math.isfinite(x) and 0<=x<=1 for x in (parent,control,distilled)):
        return None
    choice=1 if distilled>control else 0
    return choice if max(control,distilled)>=parent else None


def compress(dnge,task,active):
    """Élagage existant suivi d'une comparaison avec et sans distillation.

    Un réseau réellement plus petit ne peut être activé qu'à précision
    égale ou supérieure (validation et test). Le parent n'est pas modifié.
    """
    if (compression_candidate(dnge,task) or {}).get("active")!=active:
        return {"non_applicable":"réseau éteint, changé, en repos ou pas assez maîtrisé"}
    start=time.monotonic()
    store=dnge.store
    model,spec,row=dnge.load(active)
    data=tasks_data.get(task)
    if dnge.stop_check():
        raise InterruptedError("Compression interrompue.")
    reduced,new_spec,detail=dnge.prune(model,spec,keep_ratio=.75)
    new_count=adl.count_params(reduced)
    before_count=adl.count_params(model)
    if not 0<new_count<before_count:
        return {"non_applicable":"aucune économie de paramètres"}
    control,student=train_pair(dnge,reduced,model,new_spec,data)
    parent_score=exact_accuracy(model,data["valid"])
    scores=[exact_accuracy(net,data["valid"]) for net in (control,student)]
    decision=compression_choice(parent_score,*scores)
    index=decision if decision is not None else 0
    chosen=(control,student)[index]
    report={"actif":active,"paramètres_avant":before_count,"paramètres_après":new_count,
            "réduction":detail,"avant_validation":parent_score,"témoin_validation":scores[0],
            "distillation_validation":scores[1],"méthode":("distillation" if index else "supervisée") if decision is not None else "aucune",
            "validation":scores[index],"accepted":False}
    verdict="rejeté (régression en validation)"
    if decision is not None and not dnge.stop_check():
        previous=json.loads(row["metrics"] or "{}")
        oldsealed=exact_accuracy(model,data["sealed"])
        sealed=exact_accuracy(chosen,data["sealed"])
        floor=max(oldsealed,previous.get("test_scellé") or 0,previous.get("meilleur") or 0)
        report.update(test_scellé=sealed,avant_scellé=oldsealed)
        verdict="rejeté (régression scellée)"
        if sealed>=floor and not dnge.stop_check():
            metrics={**previous,"validation":scores[index],"test_scellé":sealed,"meilleur":max(floor,sealed),
                     "paramètres":new_count,"compression":report["méthode"],"neurones_ajoutés":detail["neurones"],
                     "ram_estimée_mib":round(new_count*16/1024**2,3),"pas":STEPS,"appareil":"cpu",
                     "avant":oldsealed,"durée_s":round(time.monotonic()-start,3)}
            nid=dnge.save(chosen,new_spec,task,metrics,"compression contrôlée",active)
            if dnge.stop_check():
                raise InterruptedError("Compression interrompue.")
            report.update(id=nid,accepted=dnge.activate(nid,"compression sans régression",expected_active=active)["state"]=="actif")
            verdict="intégré" if report["accepted"] else "gardé sans activation"
    if dnge.stop_check() and not report["accepted"]:
        raise InterruptedError("Compression interrompue.")
    store.experiment("dnge","Compression de réseau avec transfert de connaissances",
                     "Une architecture plus petite peut conserver la précision.",
                     "Élagage de 25 % d'une couche ; deux entraînements à budget égal, comparaison sur validation avant test scellé.",
                     report,verdict,{"durée_s":round(time.monotonic()-start,3)},
                     "Le parent et la topologie précédente restent archivés ; le gain de mémoire réelle n'est pas mesuré.")
    store.set_meta(COMPRESSION_KEY,{**(store.get_meta(COMPRESSION_KEY,{}) or {}),task:time.time()})
    return report
