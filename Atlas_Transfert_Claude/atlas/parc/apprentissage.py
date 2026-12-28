"""Petits réseaux de neurones entraînés à plusieurs (v0.48.0), pour l'usine neuronale DNGE.

- « concours » : plusieurs architectures partent en même temps sur les appareils. Les moins bonnes sont éliminées, les autres continuent.
- « agrandir » (v0.64.0) : le réseau en service gagne des neurones ou une couche, sans rien oublier, puis continue à apprendre.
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

HOWS = {"concours": "Concours d'architectures", "commun": "Entraînement en commun", "agrandir": "Agrandir le réseau en service"}
EVERY = 900             # une expérience par quart d'heure au plus, sur les appareils libres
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


def valid_weights(weights, expected):
    """Des poids reçus doivent être numériques, finis et représentables en float32."""
    return isinstance(weights, list) and len(weights) == expected and all(
        type(w) in (int, float) and -3.4028234663852886e38 <= w <= 3.4028234663852886e38
        for w in weights
    )


def average(rows):
    """Moyenne des réseaux, chacun compté selon son nombre d'exemples."""
    total = sum(n for _, n in rows)
    return [sum(w * n for w, (_, n) in zip(ws, rows)) / total for ws in zip(*(w for w, _ in rows))]


def grow(p, weights, add, rng):
    """Élargit les couches : ``add[k]`` neurones de plus dans la couche k. Chaque nouveau neurone copie un ancien et partage son travail : la réponse ne change presque pas."""
    parts, at = {}, 0
    for name, a, b in appareil.shapes(p):
        parts[name] = [list(weights[at + r * b:at + (r + 1) * b]) for r in range(a)]
        at += a * b
    for k, more in enumerate(add):
        rows, biases, after = parts["w%d" % k], parts["b%d" % k], parts["w%d" % (k + 1)]
        size = sum(abs(w) for r in rows for w in r) / (len(rows) * len(rows[0]))
        for source in [rng.randrange(len(rows)) for _ in range(more)]:
            rows.append([w + rng.gauss(0, 0.05 * size) for w in rows[source]])        # un léger écart, sinon les deux apprendraient la même chose
            biases.append(list(biases[source]))
            for r in after:
                r[source] /= 2
                r.append(r[source])
    q = {**p, "couches": [n + more for n, more in zip(p["couches"], add)]}
    return appareil.check_plan(q), [w for name, _, _ in appareil.shapes(q) for r in parts[name] for w in r]


def deepen(p, weights):
    """Ajoute une couche qui, au départ, recopie ce qu'elle reçoit. Exact avec « relu » seulement."""
    n, out = p["couches"][-1], p["positions"] * p["classes"]
    cut = len(weights) - out * n - out
    q = {**p, "couches": [*p["couches"], n]}
    return appareil.check_plan(q), [*weights[:cut], *(1.0 if i == j else 0.0 for i in range(n) for j in range(n)), *[0.0] * n, *weights[cut:]]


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
        """Une expérience lancée toute seule, au plus une par quart d’heure. Les appareils la font ; ce PC ne la reprend que s'il n'en reste aucun."""
        if self.running or time.time() - self.last_run < EVERY:
            return
        turn = int(time.time() // EVERY)
        names = self._names()
        if not names:
            return                            # tout a été éteint par le propriétaire
        name, how = names[turn % len(names)], "commun" if turn % 4 == 3 else "concours"
        weak = [n for n in names if (self._score(n) or 0) < 1]                      # rien à gagner sur un réseau parfait
        if weak:                                            # v0.64.0 : grandir d'abord. Un exercice sans réseau commence par un concours
            name = weak[turn % len(weak)]
            if self._score(name) is not None and turn % 4 != 3:
                how = "agrandir"
        self.launch(name, how, seed=random.randrange(10 ** 6), alone=True)          # au hasard : deux PC reliés ne refont pas le même essai

    def _score(self, name):
        """Note scellée du réseau en service, ou None."""
        store = getattr(getattr(self.parc.state, "evolutive", None), "store", None)
        r = store and store.one("SELECT metrics FROM networks WHERE domain=? AND state='actif' ORDER BY id DESC LIMIT 1", (name,))
        return json.loads(r["metrics"]).get("test_scellé", 0) if r else None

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
            best = {"concours": self.contest, "commun": self.together, "agrandir": self.bigger}[how](name, task, seed)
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
            r = t.get("result")
            good = (t["state"] == "fait" and isinstance(r, dict)
                    and valid_weights(r.get("poids"), appareil.count(j["plan"])))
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
        return self.race(name, task, [{"plan": p, "poids": None} for p in plans], ((400, 4), (700, 2), (1500, 1)))

    def bigger(self, name, task, seed):
        """Le réseau en service, agrandi de plusieurs façons à la fois : chaque version continue sur un appareil, la meilleure reste."""
        from ..evolutive import usine
        found = usine.dense_plan(self.parc.state.evolutive.store, name)
        if not found or max(found[0]["couches"]) > 680:         # une forme que les appareils ne savent pas entraîner : l'intelligence évolutive l'agrandit sur ce PC
            if self.alone:
                return self.contest(name, task, seed)
            raise ValueError("Le réseau en service ne peut pas grandir sur les appareils. L'intelligence évolutive l'agrandit sur ce PC.")
        p, weights, _ = found
        rng, n = random.Random(seed), len(p["couches"])
        p = {**p, "graine": seed}
        ways = [("élargir", [max(4, w // 2) if k == j else 0 for j, w in enumerate(p["couches"])]) for k in range(n)] + ([("élargir", [max(4, w // 4) for w in p["couches"]])] if n > 1 else [])
        rows = [{"origine": how, "ajoutés": sum(add), **dict(zip(("plan", "poids"), grow(p, weights, add, rng)))} for how, add in ways]
        if p["f"] == "relu" and n < 6:
            rows.append({"origine": "approfondir", "ajoutés": p["couches"][-1], **dict(zip(("plan", "poids"), deepen(p, weights)))})
        best = self.race(name, task, rows, ((800, 2), (1500, 1)))
        return {**best, "origine": f"croissance : {best['origine']}, mini-datacenter"}

    def race(self, name, task, rows, rounds):
        work, table = {}, {}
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
        from ..evolutive import usine
        evo = self.parc.state.evolutive
        return usine.integrate(evo.store, evo.dir, name, best, [self.parc.name(i) for i in best["travail"]])
