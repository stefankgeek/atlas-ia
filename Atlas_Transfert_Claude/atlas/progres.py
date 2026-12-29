"""« Ses progrès » (v0.63.0) : ce que ton IA a gagné, d'où elle partait, et ce que chaque matériel débloque.

Rien n'est estimé ici : les scores viennent des examens déjà passés, les dates de la base, le matériel de ce PC.
"""
import json
import time

from .evolutive import cognitive, curriculum, eteint, expertise, tasks_data
from .evolutive.dnge import neurons
from .resources import CATALOG, context_for, model_profile


def number(n):
    return f"{n:,.10g}".replace(",", " ").replace(".", ",")


def title(store, name):
    if name.startswith("inv-"):
        from .evolutive.inventer import matter_title
        _, matter, level = name.split("-")
        return f"{matter_title(matter)}, inventé par Atlas, niveau {level}"
    return {"machines": "Quelle machine pour quelle tâche", "demandes": "Tes questions : reconnaître le calcul demandé"}.get(name) or (tasks_data.get(name)["titre"] if name in tasks_data.TASKS else name)


def machine(net):
    m = net["metrics"]
    names = m.get("machines")
    return (", ".join(map(str, names)) if isinstance(names, list) else names) or m.get("machine") or ("les appareils reliés" if net["origin"] == "mini-datacenter" else "ce PC")


def networks(store):
    """Un réseau par matière : son premier score, son score d'aujourd'hui et ce qui s'est passé entre les deux."""
    rows = store.rows("SELECT id,name,domain,version,params,state,origin,created,parent,spec,metrics FROM networks WHERE state!='rejeté' ORDER BY id")
    out = {}
    for n in rows:
        n["metrics"] = json.loads(n["metrics"] or "{}")
        try:
            n["neurones"] = neurons(json.loads(n.pop("spec"))["couches"])
        except (ValueError, KeyError, TypeError):
            n["neurones"] = None
        out.setdefault(n["domain"], []).append(n)
    result = []
    for name, steps in out.items():
        now = next((n for n in reversed(steps) if n["state"] == "actif"), None)
        if not now:
            continue
        first, score = steps[0], lambda n: n["metrics"].get("test_scellé")
        result.append({"id": now["id"], "matière": name, "titre": title(store, name), "avant": score(first), "après": score(now), "neurones_avant": first["neurones"], "neurones": now["neurones"],
                       "étapes": len(steps), "né_le": first["created"], "changé_le": now["created"], "machine": machine(now), "inventé": name.startswith("inv-")})
    return sorted(result, key=lambda r: -r["changé_le"])


def assessment(store):
    """Compare des examens COMPLETS et de même difficulté/empreinte, sans inventer de notes."""
    groups = {}
    for row in store.rows("SELECT ts,data FROM events WHERE engine='acee' AND message='Examen autonome terminé' ORDER BY id"):
        try:
            e = json.loads(row["data"])["evaluation"]
            correct,total = int(e["correct"]),int(e["total"])
            if not 0 <= correct <= total or total <= 0 or not e["seal"]:
                continue
            key = e["domain"],int(e["level"]),e["seal"]
        except (ValueError,TypeError,KeyError):
            continue
        entry = {"ts":row["ts"],"correct":correct,"total":total,"score":correct/total}
        g = groups.setdefault(key,{"domain":key[0],"level":key[1],"seal":key[2],"first":entry,"latest":entry,"exams":0})
        g["latest"] = entry
        g["exams"] += 1
    return sorted(groups.values(),key=lambda g:(g["domain"],g["level"],g["latest"]["ts"]))


def levels(hw, helpers=0, current=None, training=None, trainers=0):
    """Ce qui marche maintenant et ce que le prochain matériel débloque. Tout vient du matériel mesuré à l'instant : rien n'est lié à un modèle de carte."""
    cards = [*hw.get("gpu", []), *hw.get("gpu_other", [])]
    vram = max((float(g.get("vram") or g.get("free") or 0) for g in cards), default=0)
    total = {**hw, "ram_free": hw.get("ram", 0), "gpu": [{**g, "free": g.get("vram") or g.get("free", 0)} for g in hw.get("gpu", [])]}
    rows = []
    fits = [(v["rank"], k, v["gb"]) for k, v in CATALOG.items() if "coder" not in k and not v.get("vision") and model_profile(total, v["gb"])["fit"]]
    best = max(fits, default=None)
    if best:
        rows.append({"nom": "Taille de l'IA qui te parle", "actif": True, "détail": f"Jusqu'à {best[1]} ({number(best[2])} Go) sur ce PC."})
    if current or best:
        name, size = current[:2] if current else best[1:]
        ctx = model_profile(total, size)["ctx"]
        rows.append({"nom": "Longueur de discussion relue", "actif": True, "détail": f"{number(ctx)} tokens avec {name}, environ {round(ctx * .55 / 500)} pages. Elle s'allonge seule quand la carte a plus de mémoire."})
    bigger = min(((v["gb"], v["rank"], k) for k, v in CATALOG.items() if "coder" not in k and not v.get("vision") and best and v["rank"] > best[0] and not model_profile(total, v["gb"])["fit"]), default=None)
    if bigger:
        rows.append({"nom": f"IA plus grande : {bigger[2]}", "actif": False, "détail": f"Demande environ {round(bigger[0] / .85 + 1)} Go de mémoire sur la carte graphique, ou {round(bigger[0] / .72 + 2)} Go de mémoire vive libre, plus lentement."})
    if current:
        from .hub import better_bits, precision
        name, size, quant = current
        better, bits = better_bits(total, size, quant), precision(quant)
        rows.append({"nom": "Précision de l'IA (bits)", "actif": True, "détail": f"{name} est gardée en {bits} bits. " + (
            f"Ta carte a la place pour {better[1]} bits (environ {number(better[2])} Go) : cherche cette IA dans « Catalogue IA », Atlas propose la bonne version." if better
            else "C'est le meilleur réglage pour ce PC : plus de bits raccourciraient la discussion relue ou déborderaient de la carte.")})
        if vram >= 4 and not hw.get("kv8"):
            now, then = context_for(vram, size), context_for(vram, size, True)
            if then > now:
                rows.append({"nom": f"Discussion relue jusqu'à {number(then)} tokens", "actif": False, "détail": "Coche « Économiser la mémoire du contexte » dans « Carte graphique » : le contexte passe de 16 à 8 bits, il peut donc être deux fois plus long."})
    if training:
        rows.append({"nom": f"Entraîner {training.get('base') or 'ton IA'}", "actif": training["eligible"], "détail": "Son fichier est lu morceau par morceau, sans grosse carte graphique. " + (
            f"La dernière séance a duré {training['estimated_minutes']} minutes." if training.get("estimated_minutes") else "La durée est mesurée au début de la première séance.") if training["eligible"] else " ".join(training["reasons"])})
        rows.append({"nom": "Entraîner une IA encore plus grande", "actif": training["eligible"], "détail": "Possible dès qu'elle est installée et que le disque a la place d'une copie. Plus elle est grande, plus la séance est longue."})
    rows.append({"nom": "Entraîner sur une machine NVIDIA reliée", "actif": bool(trainers), "détail": f"{trainers} machine{'s' if trainers > 1 else ''} dans « Réseau de calcul ». Elle calcule plus vite, et ce PC fait passer l'examen avant de garder le résultat." if trainers
                 else "Relie-la dans « Réseau de calcul » en autorisant l'entraînement, avec la même IA installée. Ce PC fera passer l'examen avant de garder le résultat."})
    rows.append({"nom": "Faire grandir ses petits réseaux", "actif": True, "détail": "Sur ce PC, en permanence quand l'intelligence évolutive est active."})
    rows.append({"nom": "Faire travailler les machines reliées", "actif": helpers > 0, "détail": f"{helpers} appareil{'s' if helpers > 1 else ''} relié{'s' if helpers > 1 else ''} au mini-datacenter en ce moment." if helpers else "Relie un appareil dans « Appareils connectés » : il entraînera des petits réseaux."})
    return {"carte_go": round(vram, 1), "ram_go": round(float(hw.get("ram", 0) or 0), 1), "lignes": rows}


def current(engine):
    """(nom, taille en Go, compression) de l'IA qui répond, ou None."""
    try:
        name = engine.resolve("auto")[0]
        row = next(m for m in engine.model_items() if m["name"] == name)
        return name, round(row["size"] / 1e9, 1), str((row.get("details") or {}).get("quantization_level") or "")
    except Exception:
        return None


def view(state):
    store = state.evolutive.store
    nets = networks(store)
    known, marks = store.get_meta("exercices_inventés", []) or [], eteint.marks(store)
    lessons = state.evolution.experience.stats()
    try:
        helpers = sum(state.parc.seen(d["id"]) for d in state.parc.config["devices"])
    except Exception:
        helpers = 0
    steps = store.rows("SELECT ts,engine,title,verdict,explanation FROM experiments WHERE engine!='anre' OR verdict='amélioration confirmée' ORDER BY id DESC LIMIT 25")
    versions = [r for r in state.evolution.revisions() if r.get("state") == "accepted"]
    program = curriculum.view(store)
    return {"cognitif":cognitive.view(store, program),"routes_chat":cognitive.chat_usage(state.memory,state.evolutive.config.get("excluded_chats",[])),"bilan_acee":assessment(store),"experts":list(expertise.stats(store).values()), "programme":program, "config_experts":bool(state.evolutive.config.get("expert_chat")), "config_mémoire":bool(state.evolutive.config.get("curriculum_memory")), "config_web":bool(state.evolutive.config.get("curriculum_web",True)), "actif": state.evolutive.config["active"] and state.evolutive.mode in ("strict", "recherche", "évolution"), "réseaux": nets, "inventés": sum("exercice:" + r["name"] not in marks for r in known), "étapes": steps,
            "réglage": store.get_meta("réglage"), "machines": store.get_meta("machines_bilan"), "mesures": store.one("SELECT COUNT(*) n FROM machine_runs")["n"], "à_vide": store.get_meta("tâches_à_vide", 0),
            "compréhension": state.journal.view(), "corrections": {"total": lessons["total"], "besoin": 25, "prêt": lessons["ready"]}, "versions": len(versions),
            "paliers": levels(state.engine.hw or {}, helpers, current(state.engine), state.evolution._slice_option(), len(state.cluster.list())), "ts": time.time()}
