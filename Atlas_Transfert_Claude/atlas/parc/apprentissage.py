"""Petits réseaux de neurones entraînés à plusieurs (v0.48.0), pour l'usine neuronale DNGE.

- « concours » : plusieurs architectures partent en même temps sur les appareils. Les moins bonnes sont éliminées, les autres continuent.
- « commun » : chaque appareil s'entraîne sur sa part des exemples, puis Atlas fait la moyenne des réseaux (apprentissage fédéré).

Un appareil ne note jamais son propre travail : ce PC recalcule chaque note, puis passe le test scellé une seule fois, à la fin.
Le réseau n'est intégré à DNGE que s'il ne fait pas moins bien que celui en service.
"""
import json
import random
import threading
import time

from ..background import Stopped
from ..evolutive import tasks_data
from ..worker import secure_write
from . import appareil

HOWS = {"concours": "Concours d'architectures", "commun": "Entraînement en commun"}
EVERY = 3600            # mode « Apprentissage continu » : une expérience par heure au plus
SIZES = ([48], [96], [160], [64, 64], [128, 64], [96, 96], [192, 96], [64, 64, 64])


def plan(task, layers, dim, f, lr, steps, seed):
    return appareil.check_plan({"longueur": task["length"], "dim": dim, "couches": list(layers), "f": f, "positions": task["positions"], "classes": task["classes"], "lr": lr, "pas": steps, "lot": 128, "graine": seed})


def label(p):
    return "octets " + str(p["dim"]) + ", " + " puis ".join(map(str, p["couches"])) + ", " + p["f"]


def spec_of(p):
    """Le même réseau dans le langage ADL de DNGE."""
    layers = [{"op": "embed_octets", "dim": p["dim"]}, {"op": "aplatir"}]
    for n in p["couches"]:
        layers += [{"op": "dense", "dim": n}, {"op": "activation", "f": p["f"]}]
    return {"adl": 1, "nom": "réparti-" + "x".join(map(str, p["couches"])), "entrée": {"type": "octets", "longueur": p["longueur"]}, "sortie": {"positions": p["positions"], "classes": p["classes"]},
            "entraînement": {"lr": p["lr"], "pas": min(p["pas"], 5000), "lot": p["lot"]}, "couches": layers}


def to_torch(p, weights, ops):
    """Réseau PyTorch identique, avec les poids reçus."""
    import torch
    from ..evolutive import adl
    spec = adl.validate(spec_of(p), ops)
    model, at, state = adl.compile(spec, ops), 0, {}
    last = len(p["couches"])
    for name, a, b in appareil.shapes(p):
        k = 0 if name == "e" else int(name[1:])
        key = "body.0.e.weight" if name == "e" else ("head" if k == last else f"body.{2 + 2 * k}") + (".weight" if name[0] == "w" else ".bias")
        t = torch.tensor(weights[at:at + a * b], dtype=torch.float32).reshape((a, b) if name[0] != "b" else (a,))
        if name == "w0":                                # ADL range l'entrée par dimension puis par position ; ici c'est l'inverse
            t = t.reshape(a, p["longueur"], p["dim"]).transpose(1, 2).reshape(a, b)
        state[key] = t
        at += a * b
    model.load_state_dict(state)
    return model, spec


def average(rows):
    """Moyenne des réseaux, chacun compté selon son nombre d'exemples."""
    total = sum(n for _, n in rows)
    return [sum(w * n for w, (_, n) in zip(ws, rows)) / total for ws in zip(*(w for w, _ in rows))]


class Learning:
    def __init__(self, parc):
        self.parc, self.folder = parc, parc.file.parent / "parc-reseaux"
        self.cancel, self.lock = threading.Event(), threading.Lock()
        self.running, self.message, self.progress, self.error, self.report, self.last_run = False, "", 0.0, "", None, 0.0
        self.alone = False                      # vrai : les appareils travaillent sans ce PC, tant qu'il en reste un
        try:
            self.report = json.loads((self.folder / "dernier.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass

    def check(self):
        if self.cancel.is_set() or self.parc.closing.is_set():
            raise Stopped()

    def view(self):
        return {"running": self.running, "message": self.message, "progress": round(self.progress, 2), "error": self.error, "report": self.report, "tasks": {k: tasks_data.get(k)["titre"] for k in self._names()}, "hows": HOWS}

    def _names(self):
        """Tous les exercices, y compris ceux qu'Atlas s'est inventés."""
        store = getattr(getattr(self.parc.state, "evolutive", None), "store", None)
        return tasks_data.names(store) if store else list(tasks_data.TASKS)

    def due(self):
        """Une expérience lancée toute seule, au plus une par heure. Les appareils la font ; ce PC ne la reprend que s'il n'en reste aucun."""
        if self.running or time.time() - self.last_run < EVERY:
            return
        turn = int(time.time() // EVERY)
        names = self._names()
        self.launch(names[turn % len(names)], "commun" if turn % 4 == 3 else "concours", seed=turn % 10 ** 6, alone=True)

    def launch(self, name, how, seed=None, alone=False):
        task = tasks_data.get(name)
        if how not in HOWS:
            raise ValueError("Méthode inconnue.")
        with self.lock:
            if self.running:
                raise ValueError("Une expérience est déjà en cours.")
            self.running, self.error, self.progress, self.message = True, "", 0.0, "Préparation…"
            self.alone = alone
            self.cancel.clear()
        threading.Thread(target=self._work, args=(name, task, how, random.randrange(10 ** 6) if seed is None else seed), daemon=True).start()

    def _work(self, name, task, how, seed):
        begin = time.time()
        try:
            best = (self.contest if how == "concours" else self.together)(name, task, seed)
            best["test_scelle"] = round(appareil.score(best["plan"], best["poids"], task["sealed"]), 4)
            verdict, kept = self.integrate(name, best)
            spent = sum(d["secondes"] for d in best["travail"].values())
            real = round(time.time() - begin, 1)
            self.report = {"at": time.time(), "task": name, "title": task["titre"], "how": how, "network": label(best["plan"]), "params": appareil.count(best["plan"]), "valid": best["validation"], "sealed": best["test_scelle"], "verdict": verdict, "kept": kept,
                           "seconds": real, "compute": round(spent, 1), "table": best["table"], "work": [{"name": self.parc.name(i), **w} for i, w in best["travail"].items()]}
            self.folder.mkdir(parents=True, exist_ok=True)
            secure_write(self.folder / "dernier.json", json.dumps(self.report, ensure_ascii=False).encode())
            self.message = f"« {task['titre']} » : {best['test_scelle']:.0%} au test scellé. {verdict}"
            self.parc.say(self.message)
        except Stopped:
            self.message = "Expérience arrêtée."
        except Exception as exc:
            self.error = str(exc)[:300] or type(exc).__name__
            self.message = "Expérience interrompue."
        finally:
            self.running, self.last_run, self.progress = False, time.time(), 1.0

    def _send(self, jobs, work, share, start, size):
        """Envoie ces entraînements et attend les réponses. Une réponse invalide est refusée, l'appareil ne fait pas foi."""
        done = [0]

        def each(_):
            done[0] += 1
            self.progress = start + size * done[0] / len(jobs)
        ids = [self.parc.queue.add("reseau", j, share + " : " + label(j["plan"])) for j in jobs]
        rows = []
        for j, t in zip(jobs, self.parc.queue.gather(ids, self.check, 3600, each)):
            r = t.get("result") or {}
            good = isinstance(r.get("poids"), list) and len(r["poids"]) == appareil.count(j["plan"]) and all(isinstance(w, (int, float)) for w in r["poids"])
            if good:
                w = work.setdefault(t["device"], {"taches": 0, "exemples": 0, "secondes": 0.0})
                w["taches"] += 1
                w["exemples"] += j["pas"] * min(j["plan"]["lot"], len(j["exemples"]))
                w["secondes"] = round(w["secondes"] + t["seconds"], 1)
            rows.append((r["poids"] if good else None, t))
        return rows

    def contest(self, name, task, seed):
        """Huit architectures, trois manches : la moitié est éliminée à chaque fois."""
        rng = random.Random(seed)
        plans = [plan(task, layers, rng.choice((8, 12, 16)), rng.choice(("relu", "tanh", "silu")), rng.choice((0.002, 0.003, 0.005)), 1500, seed + k) for k, layers in enumerate(SIZES)]
        rows, work, table = [{"plan": p, "poids": None} for p in plans], {}, {}
        rounds = ((400, 4), (700, 2), (1500, 1))
        for k, (steps, keep) in enumerate(rounds):
            self.message = f"Manche {k + 1} sur {len(rounds)} : {len(rows)} réseaux en course."
            answers = self._send([{"plan": r["plan"], "exemples": task["train"], "pas": steps, **({"poids": r["poids"]} if r["poids"] else {})} for r in rows], work, f"Manche {k + 1}", k / len(rounds), 1 / len(rounds))
            for r, (weights, t) in zip(rows, answers):
                if weights:
                    r.update(poids=weights, validation=round(appareil.score(r["plan"], weights, task["valid"]), 4))
                    table[label(r["plan"])] = {"network": label(r["plan"]), "params": appareil.count(r["plan"]), "valid": r["validation"], "round": k + 1, "device": self.parc.name(t["device"])}
            rows = sorted([r for r in rows if r.get("validation") is not None], key=lambda r: (-r["validation"], appareil.count(r["plan"])))[:keep]
            if not rows:
                raise ValueError("Aucun réseau n'a pu être entraîné : vérifie que les appareils acceptent les petits calculs.")
            self.checkpoint(name, rows[0])
        return {**rows[0], "travail": work, "table": sorted(table.values(), key=lambda r: (-r["round"], -r["valid"]))}

    def together(self, name, task, seed):
        """Entraînement fédéré : chaque appareil garde sa part des exemples du début à la fin."""
        p, work, table = plan(task, [128, 64], 12, "relu", 0.003, 3000, seed), {}, []
        saved = self.resume(name)
        weights = saved["poids"] if saved and saved["plan"] == p else appareil.start_weights(p)
        rows = list(task["train"])
        random.Random(seed).shuffle(rows)
        ready = 1 + sum(self.parc.usable(d["id"], "taches") and d["id"] not in self.parc.sharing for d in self.parc.config["devices"])
        parts = [rows[k::ready] for k in range(ready)]
        best, rounds = None, 10
        for k in range(rounds):
            self.message = f"Tour {k + 1} sur {rounds} : {ready} part{'s' if ready > 1 else ''} des exemples."
            answers = self._send([{"plan": {**p, "graine": seed + k * 100 + j}, "exemples": part, "pas": 300, "poids": weights} for j, part in enumerate(parts)], work, f"Tour {k + 1}", k / rounds, 1 / rounds)
            good = [(w, len(part)) for (w, _), part in zip(answers, parts) if w]
            if not good:
                raise ValueError("Aucun appareil n'a rendu son travail.")
            weights = average(good)
            note = round(appareil.score(p, weights, task["valid"]), 4)
            table.append({"network": f"Tour {k + 1}", "params": appareil.count(p), "valid": note, "round": k + 1, "device": f"{len(good)} part{'s' if len(good) > 1 else ''}"})
            if best is None or note >= best["validation"]:
                best = {"plan": p, "poids": weights, "validation": note}
                self.checkpoint(name, best)
            if note == 1:                               # plus rien à gagner
                break
        return {**best, "travail": work, "table": table[::-1]}

    def checkpoint(self, name, row):
        """Point de sauvegarde du meilleur réseau du moment."""
        self.folder.mkdir(parents=True, exist_ok=True)
        secure_write(self.folder / (name + ".json"), json.dumps({k: row[k] for k in ("plan", "poids", "validation")}).encode())

    def resume(self, name):
        try:
            return json.loads((self.folder / (name + ".json")).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def integrate(self, name, best):
        """Remet le réseau à DNGE. (phrase, intégré ?)"""
        from ..evolutive.dnge import DNGE, exact_accuracy, torch_available
        if not torch_available():
            return "Gardé dans le dossier des données : PyTorch est nécessaire pour l'intégrer à l'usine neuronale.", False
        evo = self.parc.state.evolutive
        dnge = DNGE(evo.store, evo.dir)
        task = tasks_data.get(name)
        model, spec = to_torch(best["plan"], best["poids"], dnge.known_ops())
        again = exact_accuracy(model, task["sealed"])
        if abs(again - best["test_scelle"]) > 0.005:
            return "Refusé : la note recalculée par l'usine neuronale est différente.", False
        before = dnge.active(name)
        old = json.loads(before["metrics"]).get("test_scellé", 0) if before else None
        metrics = {"validation": best["validation"], "test_scellé": again, "paramètres": appareil.count(best["plan"]), "durée_s": round(sum(w["secondes"] for w in best["travail"].values()), 1), "appareil": "mini-datacenter", "machines": [self.parc.name(i) for i in best["travail"]]}
        kept = old is None or again >= old
        nid = dnge.save(model, spec, name, metrics, "mini-datacenter", before["id"] if before else None, state="candidat" if kept else "rejeté")
        if kept:
            dnge.activate(nid, "entraîné par le mini-datacenter, sans régression")
            return "Intégré à l'usine neuronale." if old is None else f"Intégré : il remplace un réseau à {old:.0%}.", True
        return f"Non intégré : le réseau en service fait mieux ({old:.0%}).", False
