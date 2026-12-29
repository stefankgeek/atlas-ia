"""PyTorch vu depuis Atlas (v0.63.1).

PyTorch est rangé dans ``.venv_neural``, l'environnement des moteurs. Le serveur, lui, tourne dans ``.venv`` et ne peut pas
l'importer : il ne doit donc jamais conclure que PyTorch manque parce que ``import torch`` échoue chez lui.

- ``state`` : ce que la page « Croissance neuronale » affiche, sans lancer PyTorch.
- ``pack`` et ``receive`` (v0.64.0) : le réseau en service voyage d'un PC à l'autre dans un fichier de nombres, sans aucun code.
- ``integrate`` : remet à DNGE un réseau entraîné par le mini-datacenter, dans l'environnement qui a PyTorch.
"""
import array
import base64
import hashlib
import json
import math
import os
import re
import struct
import subprocess
import sys
import time
from pathlib import Path

from . import adl, eteint, guardian, inventer, tasks_data
from .dnge import DNGE, exact_accuracy, torch_available
from .store import Store
from ..worker import secure_write

ERROR = "pytorch_erreur"        # écrit par les moteurs à leur démarrage : pourquoi PyTorch, présent, refuse de démarrer
ABSENT = "Gardé dans le dossier des données : PyTorch est nécessaire pour l'intégrer à l'usine neuronale."


def version():
    """Version de PyTorch dans l'environnement des moteurs, « » s'il n'y est pas. Lue dans ses fichiers : l'importer prend plusieurs secondes."""
    executable_dir = Path(guardian.worker_python()).parent
    # Un Python Windows standard place python.exe à la racine, contrairement à un venv (Scripts/python.exe).
    # Sous Unix, le Python est normalement dans bin/. Dans tous les cas, ne lire que son propre environnement.
    home = executable_dir.parent if executable_dir.name.lower() in ("scripts", "bin") else executable_dir
    for file in (home / "Lib/site-packages/torch/version.py", *home.glob("lib/python*/site-packages/torch/version.py")):
        try:
            found = re.search(r"__version__\s*=\s*['\"]([^'\"]+)", file.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        if found:
            return found[1]
    if torch_available():               # Atlas lancé à la main dans un environnement qui a PyTorch
        import torch
        return str(torch.__version__)
    return ""


def state(store):
    found = version()
    error = (store.get_meta(ERROR) or "") if found else ""
    return {"pytorch": bool(found) and not error, "pytorch_version": found, "pytorch_erreur": error}


def archive_donor(dnge,task,name,best,active,machines):
    """Garder un autre réseau distribué pour une distillation ultérieure.
    Le donneur ne prend jamais la place du réseau actif.
    """
    from ..parc import appareil
    from ..parc.apprentissage import to_torch,valid_weights,label
    donor=best.get("donneur")
    if not isinstance(donor,dict) or set(donor)!={"plan","poids","validation"} or not active:
        return None
    store=dnge.store
    book=store.get_meta("donneurs_distribues_067",{}) or {}
    if time.time()-book.get(name,0)<7*86400 or any(eteint.off(store,k+name) for k in ("réseau:","exercice:")):
        return None
    p=appareil.check_plan(donor["plan"])
    if label(p)==label(best["plan"]) or appareil.count(p)>200000 or not valid_weights(donor["poids"],appareil.count(p)):
        return None
    if any(p[k]!=task[t] for k,t in (("longueur","length"),("positions","positions"),("classes","classes"))):
        return None
    model,spec=to_torch(p,donor["poids"],dnge.known_ops())
    digest=adl.digest(spec)
    if store.one("SELECT id FROM networks WHERE domain=? AND hash=? AND state IN ('actif','archivé')",(name,digest)):
        return None
    validation=exact_accuracy(model,task["valid"])
    if not .75<=validation<=1 or abs(validation-donor["validation"])>.005:
        return None
    sealed=exact_accuracy(model,task["sealed"])
    if not .75<=sealed<=1:
        return None
    nid=dnge.save(model,spec,name,{"validation":validation,"test_scellé":sealed,"meilleur":sealed,
               "paramètres":appareil.count(p),"appareil":"mini-datacenter","machines":machines},
               "donneur distribué vérifié",active,state="archivé")
    store.set_meta("donneurs_distribues_067",{**book,name:time.time()})
    store.log("dnge","Architecture distribuée alternative archivée pour une future distillation.")
    return nid


def add(store, folder, name, best, machines):
    """Vérifie le réseau reçu, puis le met en service s'il ne fait pas moins bien. (phrase, intégré ?)"""
    from ..parc import appareil
    from ..parc.apprentissage import to_torch
    # Le processus d'intégration peut être distinct du serveur qui a choisi le module.
    # Il recharge le registre persistant avant de retrouver les exemples identiques.
    if name not in tasks_data.names(store):
        return "Non intégré : exercice inconnu ou désactivé.", False
    dnge, task = DNGE(store, folder), tasks_data.get(name)
    model, spec = to_torch(best["plan"], best["poids"], dnge.known_ops())
    again = exact_accuracy(model, task["sealed"])
    if abs(again - best["test_scelle"]) > 0.005:
        return "Refusé : la note recalculée par l'usine neuronale est différente.", False
    before = dnge.active(name)
    old = json.loads(before["metrics"]).get("test_scellé", 0) if before else None
    metrics = {"validation": exact_accuracy(model,task["valid"]), "validation_annoncée":best["validation"], "test_scellé": again, "paramètres": appareil.count(best["plan"]),
               "durée_s": round(sum(w["secondes"] for w in best["travail"].values()), 1), "appareil": "mini-datacenter", "machines": machines}
    grown = best.get("origine", "")                 # v0.64.0 : un réseau agrandi doit faire mieux, pas seulement aussi bien
    if grown:
        metrics["neurones_ajoutés"] = best.get("ajoutés", 0)
    kept = old is None or (again > old if grown else again >= old)
    nid = dnge.save(model, spec, name, metrics, grown or "mini-datacenter", before["id"] if before else None, state="candidat" if kept else "rejeté")
    if kept:
        row = dnge.activate(nid, "entraîné par le mini-datacenter, sans régression", expected_active=before["id"] if before else None)
        if row["state"] != "actif":
            return "Gardé sans activation : le réseau a changé ou a été éteint.", False
        try:
            archive_donor(dnge,task,name,best,nid,machines)
        except (ValueError,TypeError,KeyError,RuntimeError,OSError) as exc:
            store.log("dnge","Donneur distribué non archivé : "+str(exc)[:160],"alerte")
        return "Intégré à l'usine neuronale." if old is None else f"Intégré : il remplace un réseau à {old:.0%}.", True
    return f"Non intégré : le réseau en service fait mieux ({old:.0%}).", False


def integrate(store, folder, name, best, machines):
    """Comme ``add``, depuis le serveur : passe par le Python des moteurs quand celui d'Atlas n'a pas PyTorch."""
    if torch_available():
        return add(store, folder, name, best, machines)
    if not version():
        return ABSENT, False
    job = json.dumps({"base": str(Path(store.path).resolve()), "dossier": str(Path(folder).resolve()), "nom": name, "machines": machines,
                      "best": {k: best[k] for k in ("plan", "poids", "validation", "test_scelle", "travail", "origine", "ajoutés", "donneur") if k in best}})
    try:
        verdict, kept = _apart(job)
        return verdict, kept
    except RuntimeError as exc:
        return f"Gardé dans le dossier des données : PyTorch n'a pas pu l'intégrer ({str(exc)[:200]}).", False


def _apart(job):
    """Fait ce travail dans le Python des moteurs. RuntimeError, avec la raison, s'il échoue."""
    try:
        out = subprocess.run([guardian.worker_python(), "-m", "atlas.evolutive.usine"], input=job, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=300, cwd=str(guardian.PROJECT), env={**os.environ, "PYTHONUTF8": "1"},
                             creationflags=0x00004000 | 0x08000000 if os.name == "nt" else 0)          # priorité basse, sans fenêtre
        if out.returncode == 0:
            return json.loads(out.stdout.strip().splitlines()[-1])
        why = (out.stderr.strip().splitlines() or ["arrêt inattendu"])[-1]
    except subprocess.TimeoutExpired:
        why = "aucune réponse en 5 minutes"
    except (OSError, ValueError, IndexError) as exc:
        why = str(exc) or type(exc).__name__
    raise RuntimeError(why)


# ---------------------------------------------------------------------- réseaux échangés entre PC (v0.64.0)
PACK, MAGIC = "echange.bin", b"ATLASNET1"
MAX_NUMBERS = 8_000_000


def split(raw):
    """(description, nombres) d'un fichier d'échange. Sa forme est vérifiée, rien n'y est exécuté."""
    if raw[:9] != MAGIC or len(raw) < 13:
        raise ValueError("Fichier de réseau illisible.")
    size = struct.unpack("<I", raw[9:13])[0]
    head, body = json.loads(raw[13:13 + size].decode()), raw[13 + size:]
    if not isinstance(head, dict) or sum(math.prod(shape) for _, shape in head["tenseurs"]) * 4 != len(body) or len(body) > MAX_NUMBERS * 4:
        raise ValueError("Fichier de réseau incomplet.")
    return head, body


def mark(raw):
    """Empreinte des nombres d'un réseau : deux copies du même réseau ont la même, quel que soit le PC."""
    head, body = split(raw if isinstance(raw, bytes) else Path(raw).read_bytes())
    return hashlib.sha256(json.dumps(head["tenseurs"]).encode() + body).hexdigest()[:32]


def _pack(store, folder, ids):
    import torch
    done, formulas = [], {r["name"]: json.loads(r["formula"]) for r in store.rows("SELECT name, formula FROM ops")}
    for nid in ids:
        r = store.one("SELECT spec,path FROM networks WHERE id=?", (int(nid),))
        try:
            tensors = torch.load(Path(r["path"]) / "model.pt", weights_only=True, map_location="cpu")
            if any(t.dtype != torch.float32 for t in tensors.values()) or sum(t.numel() for t in tensors.values()) > MAX_NUMBERS:
                continue
            head = json.dumps({"spec": json.loads(r["spec"]), "ops": {k: f for k, f in formulas.items() if json.dumps(k, ensure_ascii=False) in r["spec"]},
                               "tenseurs": [[k, list(t.shape)] for k, t in tensors.items()]}, ensure_ascii=False).encode()
            body = b"".join(t.contiguous().numpy().astype("<f4").tobytes() for t in tensors.values())
            secure_write(Path(r["path"]) / PACK, MAGIC + struct.pack("<I", len(head)) + head + body)
            done.append(nid)
        except (OSError, RuntimeError, TypeError):
            continue
    return done


def pack(store, folder, ids):
    """Prépare le fichier d'échange de ces réseaux, à côté de leur ``model.pt``. Une seule fois par réseau : ses poids ne changent plus."""
    if torch_available():
        return _pack(store, folder, ids)
    try:
        return _apart(json.dumps({"base": str(Path(store.path).resolve()), "dossier": str(Path(folder).resolve()), "emballer": ids}))
    except RuntimeError:
        return []


def _receive(store, folder, name, raw, metrics, origin, who):
    """Le réseau d'un autre PC repasse l'examen ici. Il n'entre en service que s'il fait mieux. (phrase, gardé ?)"""
    import torch
    inventer.load(store)
    if name not in tasks_data.names(store):
        return "Refusé : cette matière est éteinte ou inconnue sur ce PC.", False
    head, body = split(raw)
    dnge, task = DNGE(store, folder), tasks_data.get(name)
    ops = dnge.known_ops()
    fresh = {k: f for k, f in head["ops"].items() if ops.get(k) != f}
    for k, f in fresh.items():
        adl.check_formula(f)
        if k in ops or k in adl.ACTIVATIONS or not re.fullmatch(r"[\w-]{1,60}", k):
            return "Refusé : il utilise une fonction qui porte le même nom qu'une autre ici.", False
    ops.update(fresh)
    spec = adl.validate(head["spec"], ops)
    if (spec["entrée"]["longueur"], spec["sortie"]["positions"], spec["sortie"]["classes"]) != (task["length"], task["positions"], task["classes"]):
        return "Refusé : il n'est pas fait pour cet exercice.", False
    with torch.device("meta"):                      # la forme d'abord, sans réserver de mémoire
        shapes = [[k, list(t.shape)] for k, t in adl.compile(spec, ops).state_dict().items()]
    if shapes != head["tenseurs"]:
        return "Refusé : ses nombres ne correspondent pas à sa description.", False
    numbers, at, tensors = torch.frombuffer(bytearray(body), dtype=torch.float32), 0, {}
    if not torch.isfinite(numbers).all():
        return "Refusé : ses nombres ne sont pas valides.", False
    for k, shape in shapes:
        tensors[k] = numbers[at:at + math.prod(shape)].reshape(shape).clone()
        at += math.prod(shape)
    model = adl.compile(spec, ops)
    model.load_state_dict(tensors)
    model.eval()
    score, params, before = exact_accuracy(model, task["sealed"]), adl.count_params(model), dnge.active(name)
    old = json.loads(before["metrics"]).get("test_scellé", 0) if before else None
    if old is not None and (score, -params) <= (old, -before["params"]):
        return f"Pas gardé : {score:.0%} à l'examen de ce PC, le réseau d'ici fait {old:.0%}.", False
    if eteint.off(store, "réseau:" + name):
        return "Refusé : cette matière est éteinte sur ce PC.", False
    for k, f in fresh.items():
        store.execute("INSERT OR IGNORE INTO ops(name,formula,created,explanation) VALUES(?,?,strftime('%s','now'),?)", (k, json.dumps(f), f"Fonction inventée par {who}."))
    clean = {k: v for k, v in (metrics if isinstance(metrics, dict) else {}).items() if k in ("validation", "durée_s", "neurones_ajoutés") and isinstance(v, (int, float))}
    nid = dnge.save(model, spec, name, {**clean, "test_scellé": score, "paramètres": params, "avant": old, "machines": [who], "origine": origin}, "autre PC", before["id"] if before else None)
    activated = dnge.activate(nid, f"reçu de {who}, meilleur à l'examen de ce PC", expected_active=before["id"] if before else None)
    if activated["state"] != "actif":
        return "Gardé comme candidat : la matière a été éteinte ou le réseau en service a changé pendant la vérification.", False
    said = f"{score:.0%} à l'examen de ce PC" + ("." if old is None else f", contre {old:.0%} pour le réseau d'avant.")
    store.experiment("dnge", f"Réseau reçu de {who} : « {task['titre']} »", "Ce qu'un autre PC a appris peut servir ici.", "Examen scellé refait sur ce PC, avec des questions jamais vues à l'entraînement.",
                     {"test_scellé": score, "précédent": old}, "intégré", {"durée_s": 0}, f"J'ai repris le réseau de {who} : {said}")
    return "Gardé : " + said, True


def receive(store, folder, name, raw, metrics, origin, who):
    try:
        if torch_available():
            return _receive(store, folder, name, raw, metrics, origin, who)
        verdict, kept = _apart(json.dumps({"base": str(Path(store.path).resolve()), "dossier": str(Path(folder).resolve()), "nom": name, "recu": base64.b64encode(raw).decode(), "mesures": metrics, "origine": origin, "de": who}))
        return verdict, kept
    except (ValueError, RuntimeError, KeyError, TypeError) as exc:
        return f"Refusé : {str(exc)[:200] or type(exc).__name__}", False


def dense_plan(store, name):
    """(plan, poids, paramètres) du réseau en service, dans la forme que les appareils savent entraîner. None s'il contient autre chose que des couches denses."""
    from ..parc import appareil
    from ..parc.apprentissage import spec_of
    r = store.one("SELECT id,spec,path FROM networks WHERE domain=? AND state='actif' ORDER BY id DESC LIMIT 1", (name,))
    if not r:
        return None
    spec, file = json.loads(r["spec"]), Path(r["path"]) / PACK
    layers = spec["couches"]
    sizes, functions = [x.get("dim") for x in layers[2::2]], {x.get("f") for x in layers[3::2]}
    if len(layers) < 4 or len(functions) != 1:
        return None
    plan = {"longueur": spec["entrée"]["longueur"], "dim": layers[0].get("dim"), "couches": sizes, "f": functions.pop(), "positions": spec["sortie"]["positions"], "classes": spec["sortie"]["classes"], "lr": 0.002, "pas": 1500, "lot": 128, "graine": 0}
    try:
        if [{k: v for k, v in x.items() if k in ("op", "dim", "f")} for x in layers] != spec_of(appareil.check_plan(plan))["couches"]:
            return None
        if not file.is_file():
            pack(store, store.path.parent, [r["id"]])
        head, body = split(file.read_bytes())
    except (ValueError, OSError, TypeError):
        return None
    numbers = array.array("f")
    numbers.frombytes(body)
    if sys.byteorder == "big":
        numbers.byteswap()
    tensors, at = {}, 0
    for key, shape in head["tenseurs"]:
        tensors[key] = numbers[at:at + math.prod(shape)]
        at += math.prod(shape)
    out, last, L, D = [], len(sizes), plan["longueur"], plan["dim"]
    for key, a, b in appareil.shapes(plan):
        k = 0 if key == "e" else int(key[1:])
        t = tensors["body.0.e.weight" if key == "e" else ("head" if k == last else f"body.{2 + 2 * k}") + (".weight" if key[0] == "w" else ".bias")]
        if key == "w0":                             # l'inverse de to_torch : par position, puis par dimension
            t = [t[row * b + d * L + p] for row in range(a) for p in range(L) for d in range(D)]
        out += t
    return plan, out, r["id"]


def main():
    job = json.loads(sys.stdin.read())
    store = Store(job["base"])
    if "emballer" in job:
        out = _pack(store, job["dossier"], job["emballer"])
    elif "recu" in job:
        out = _receive(store, job["dossier"], job["nom"], base64.b64decode(job["recu"]), job["mesures"], job["origine"], job["de"])
    else:
        out = add(store, job["dossier"], job["nom"], job["best"], job["machines"])
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
