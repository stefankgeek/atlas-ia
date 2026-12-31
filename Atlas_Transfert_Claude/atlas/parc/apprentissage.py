"""Petits réseaux de neurones entraînés à plusieurs (v0.48.0), pour l'usine neuronale DNGE.

- « concours » : plusieurs architectures partent en même temps sur les appareils. Les moins bonnes sont éliminées, les autres continuent.
- « agrandir » (v0.64.0) : le réseau en service gagne des neurones ou une couche, sans rien oublier, puis continue à apprendre.
- « commun » : chaque appareil s'entraîne sur sa part des exemples, puis Atlas fait la moyenne des réseaux (apprentissage fédéré).

Un appareil ne note jamais son propre travail : ce PC recalcule chaque note, puis passe le test scellé une seule fois, à la fin.
L'expérience est gardée après chaque manche (v0.71.0) : elle reprend là après un arrêt, sur ce PC ou sur un PC relié (``releve.py``).
Le réseau n'est intégré à DNGE que s'il ne fait pas moins bien que celui en service.
"""
import json
import random
import statistics
import threading
import time
import uuid

from ..background import Stopped
from ..evolutive import eteint, inventer, tasks_data
from ..worker import secure_write
from . import appareil

HOWS = {"concours": "Concours d'architectures", "commun": "Entraînement en commun", "agrandir": "Agrandir le réseau en service", "continuer": "Perfectionner un réseau existant", "intensif": "Entraînement intensif"}
def budget(cycles=1, multiplier=1):
    if type(cycles) is not int or not 1 <= cycles <= 1000 or type(multiplier) is not int or not 1 <= multiplier <= 10:
        raise ValueError("Choisis 1 à 1 000 cycles et un multiplicateur de ×1 à ×10.")
    return cycles, multiplier


EVERY = 900             # une expérience par quart d'heure au plus, sur les appareils libres
GRACE, OLD = 60, 7 * 86400     # au démarrage, laisse à un PC relié le temps de rendre ce qu'il a continué ; une expérience d'une semaine ne reprend plus
# Mode « Intensif » (v0.82.0) : par taille d'appareil, les couches possibles, les exemples lus à chaque pas, et une première idée de la vitesse (nombres × exemples par seconde).
FORCES = {"petit": (([48], [96], [160], [64, 64], [128, 64], [192, 96]), 128, 2e7), "moyen": (([256], [192, 192], [384, 192], [512, 256], [256, 256, 256]), 256, 4e8),
          "grand": (([512, 512], [640, 384], [512, 384, 256], [512, 256, 256, 256]), 1024, 1e10)}
TURN, PIECE, LEFT = 600, 60, 90     # secondes : une expérience intensive, un travail confié, l'attente des derniers résultats
HUGE = 900000                       # nombres d'un réseau au plus : au-delà, il voyagerait plus longtemps qu'il ne s'entraîne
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


def validated_merge(p, previous, rows, validation):
    """Sélection locale uniquement sur la validation, jamais sur le test scellé.
    Si la moyenne fédérée régresse, comparer les mises à jour individuelles
    puis conserver l'ancienne version si aucune ne fait mieux.
    """
    n = appareil.count(p)
    if not valid_weights(previous,n) or not validation:
        raise ValueError("État fédéré ou jeu de validation invalide.")
    rows = [(w,count) for w,count in rows if type(count) is int and count>0 and valid_weights(w,n)]
    if not rows:
        raise ValueError("Aucune mise à jour fédérée admissible.")
    old = appareil.score(p,previous,validation)
    merged = average(rows)
    score = appareil.score(p,merged,validation) if valid_weights(merged,n) else -1
    if 0 <= score <= 1 and score >= old:
        return merged,score,"moyenne"
    best, note, chosen = previous,old,"conservé"
    # Si les contributions se contredisent, tester la médiane (au moins trois appareils).
    # La médiane donne une voix par contribution, sans supposer la qualité des mesures locales.
    if len(rows)>=3:
        robust=[statistics.median(ws) for ws in zip(*(w for w,_ in rows))]
        candidate=appareil.score(p,robust,validation) if valid_weights(robust,n) else -1
        if 0 <= candidate <= 1 and candidate > note:
            best,note,chosen=robust,candidate,"médiane"
    for weights,_ in rows:
        candidate = appareil.score(p,weights,validation)
        if 0 <= candidate <= 1 and candidate > note:
            best,note,chosen = weights,candidate,"individuel"
    # Sur données hétérogènes, une mise à jour trop forte peut être nuisible
    # alors qu'une fraction de la direction fédérée améliore le réseau.
    # N'essayer ce secours que si aucune des méthodes historiques n'améliore
    # le parent ; ne jamais regarder le test scellé pour choisir le ratio.
    if chosen=="conservé" and len(rows)>=2 and valid_weights(merged,n):
        for ratio in (.25,.5,.75):
            trial=[a+(b-a)*ratio for a,b in zip(previous,merged)]
            if not valid_weights(trial,n):
                continue
            candidate=appareil.score(p,trial,validation)
            if 0 <= candidate <= 1 and candidate > note:
                best,note,chosen=trial,candidate,"pas fédéré "+str(ratio)
    return best,note,chosen


def alternative_network(best, candidates):
    """Un seul donneur distinct, choisi sur validation, pas sur le test scellé."""
    if not best:
        return None
    options=[r for r in candidates if label(r["plan"])!=label(best["plan"])
             and .75<=r.get("validation",0)<=1
             and appareil.count(r["plan"])<=200000
             and valid_weights(r.get("poids"),appareil.count(r["plan"]))]
    if not options:
        return None
    chosen=max(options,key=lambda r:(r["validation"],-appareil.count(r["plan"])))
    return {k:chosen[k] for k in ("plan","poids","validation")}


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


def clean_state(data, remote=False):
    """Vérifie une expérience gardée, ou reçue d'un autre PC. ValueError si elle ne tient pas debout."""
    try:
        s = data["etat"]
        cycles, multiplier = budget(data["cycles"], data["multiplier"])
        out = {"id": str(data["id"])[:40], "name": str(data["name"])[:80], "how": data["how"], "seed": int(data["seed"]) % 2 ** 31, "alone": data["alone"] is True, "cycles": cycles, "multiplier": multiplier, "at": float(data["at"])}
        rounds = [[int(a), int(b)] for a, b in s.get("rounds") or []]
        free = out["how"] in ("commun", "intensif")
        if out["how"] not in HOWS or len(rounds) > 3 or any(not 1 <= a <= 5000 or not 1 <= b <= 8 for a, b in rounds) or type(s["k"]) is not int or s["k"] < 1:
            raise ValueError
        units = 10 * cycles * multiplier if out["how"] == "commun" else (len(rounds) + cycles - 1) * multiplier
        if s["k"] > units and out["how"] != "intensif" or not rounds and not free:
            raise ValueError

        def row(r):
            p = appareil.check_plan(r["plan"])
            if not valid_weights(r["poids"], appareil.count(p)) or not 0 <= r["validation"] <= 1:
                raise ValueError
            return {"plan": p, "poids": r["poids"], "validation": r["validation"], **({"origine": str(r["origine"])[:40], "ajoutés": int(r["ajoutés"])} if "origine" in r else {})}
        state = {"k": s["k"], "rounds": rounds, "rows": [row(r) for r in s["rows"][:8]], "best": row(s["best"]), "donor": row(s["donor"]) if s.get("donor") else None,
                 "work": {} if remote else dict(s.get("work") or {}), "table": [] if remote else list(s.get("table") or [])}
        if not state["rows"]:
            raise ValueError
        return {**out, "etat": state}
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
        raise ValueError("Expérience gardée illisible.") from None


class Learning:
    run = saved = current = None                # l'expérience en cours, celle à reprendre, et où en est la première
    relayed = False                             # expérience d'un autre PC, faite pendant son absence

    def __init__(self, parc):
        self.parc, self.folder = parc, parc.file.parent / "parc-reseaux"
        self.cancel, self.lock = threading.Event(), threading.Lock()
        self.running, self.message, self.progress, self.error, self.report, self.last_run = False, "", 0.0, "", None, 0.0
        self.cycles, self.multiplier = 1, 1
        self.completed, self.units, self.started, self.elapsed, self.outcome = 0, 0, 0., 0., ""
        self.ready, self.pending, self.last_connect = set(), set(), 0.
        self.alone = False                      # vrai : les appareils travaillent sans ce PC, tant qu'il en reste un
        self.born = time.monotonic()
        try:
            self.saved = clean_state(json.loads((self.folder / "encours.json").read_text(encoding="utf-8")))
        except (OSError, ValueError):
            self.saved = None
        try:
            self.report = json.loads((self.folder / "dernier.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass

    def check(self):
        if self.cancel.is_set() or self.parc.closing.is_set():
            raise Stopped()

    def _store(self):
        return getattr(getattr(self.parc.state, "evolutive", None), "store", None)

    def settings(self):
        c = self.parc.config
        try:
            cycles, multiplier = budget(c.get("learn_cycles", 1), c.get("learn_multiplier", 1))
        except ValueError:
            cycles, multiplier = 1, 1
        return {"cycles": cycles, "multiplier": multiplier, "on_connect": c.get("learn_on_connect", True) is True}

    def view(self):
        elapsed = time.monotonic() - self.started if self.running else self.elapsed
        remaining = max(0, elapsed * (self.units - self.completed) / self.completed) if self.running and self.completed else None
        return {"running": self.running, "message": self.message, "progress": round(self.progress, 4), "error": self.error, "report": self.report,
                "tasks": self.catalogue(), "hows": HOWS, "settings": self.settings(), "cycles": self.cycles, "multiplier": self.multiplier,
                "completed": self.completed, "units": self.units, "elapsed": round(elapsed, 1), "remaining": round(remaining) if remaining is not None else None,
                "outcome": self.outcome}

    def _names(self):
        store = self._store()
        marks = eteint.marks(store) if store else {}
        return [n for n in tasks_data.names(store) if "exercice:" + n not in marks] if store else list(tasks_data.TASKS)

    def catalogue(self):
        """Les modules de niveau 1 sont proposés sans remplir la mémoire de réseaux inutilisés."""
        from ..progres import title
        store = self._store()
        marks = eteint.marks(store) if store else {}
        names = self._names()
        if store:
            names = list(dict.fromkeys(names + [f"inv-{m}-1" for m in inventer.MAKERS]))
        return {n: title(store, n) for n in names if "exercice:" + n not in marks and "réseau:" + n not in marks}

    def _task(self, name):
        if name not in self.catalogue():
            raise ValueError("Exercice inconnu ou désactivé.")
        store = self._store()
        if store and name.startswith("inv-"):
            _, matter, level = name.split("-")
            inventer.register(store, matter, int(level), "Module choisi dans le mini-datacenter")
            if name not in self._names():
                raise ValueError("Exercice désactivé.")
        return tasks_data.get(name)

    def connected(self, helpers, allowed, busy):
        """Déclenche à la première disponibilité réelle, pas à chaque battement réseau."""
        current = set(helpers)
        new, self.ready = current - self.ready, current
        self.pending.intersection_update(current)
        if not allowed or self.running:
            self.pending.clear()
            return False
        self.pending.update(new)
        if busy or not self.pending or (self.last_connect and time.monotonic() - self.last_connect < 60):
            return False
        if self.due(force=True):
            self.pending.clear()
            self.last_connect = time.monotonic()
            self.parc.say("Nouvel appareil disponible : entraînement automatique lancé.")
            return True
        self.pending.clear()
        return False

    def due(self, force=False):
        """Une expérience périodique, ou dès qu'un appareil compatible devient disponible."""
        if self.running or self.saved:
            return False
        if getattr(self, "parc", None) and self.parc.config.get("mode") == "intensif":
            if self.outcome == "stopped" and time.time() - self.last_run < EVERY or time.time() - self.halted < EVERY:
                return False                    # arrêtée par la personne : elle ne repart pas aussitôt
            return time.time() - self.last_run > 3 and self.next_intensive()
        if not force and time.time() - self.last_run < EVERY:
            return False
        turn = int(time.time() // EVERY)
        names = self._names()
        if not names:
            return False
        # Préserver le curriculum : inventer ouvre progressivement les niveaux suivants.
        name, how = names[turn % len(names)], "commun" if turn % 4 == 3 else "concours"
        weak = [n for n in names if (self._score(n) or 0) < 1]
        if weak:
            name = weak[turn % len(weak)]
            if self._score(name) is not None and turn % 4 != 3:
                how = "agrandir"
        settings = self.settings()
        self.launch(name, how, seed=random.randrange(10 ** 6), alone=True,
                    cycles=settings["cycles"], multiplier=settings["multiplier"])
        return True

    turn = 0

    def next_intensive(self):
        """Mode « Intensif » : dès qu'une expérience finit, une autre commence, sur un exercice pas encore réussi à 100 %."""
        if not self.parc.helpers():
            return False
        store = self._store()
        if store:
            new = inventer.next_one(store, self._score)        # quand tout est maîtrisé, le niveau suivant s'ouvre
            if new:
                inventer.register(store, new["matière"], new["niveau"], new["pourquoi"])
        names = self._names()
        weak = [n for n in names if (self._score(n) or 0) < 1] or names
        if not weak:
            return False
        self.turn += 1
        settings = self.settings()
        self.launch(weak[self.turn % len(weak)], "intensif", alone=True, cycles=settings["cycles"], multiplier=settings["multiplier"])
        return True

    def _score(self, name):
        """Note scellée du réseau en service, ou None."""
        store = getattr(getattr(self.parc.state, "evolutive", None), "store", None)
        r = store and store.one("SELECT metrics FROM networks WHERE domain=? AND state='actif' ORDER BY id DESC LIMIT 1", (name,))
        return json.loads(r["metrics"]).get("test_scellé", 0) if r else None

    # ------------------------------------------------------------------ reprise après un arrêt
    def remember(self, k, **state):
        """Après chaque manche : de quoi repartir d'ici si ce PC s'éteint."""
        if not self.run:
            return
        self.current = {**self.run, "at": time.time(), "etat": {"k": k, "rounds": [], "rows": [], "donor": None, **state}}
        if not self.relayed:
            self.folder.mkdir(parents=True, exist_ok=True)
            secure_write(self.folder / "encours.json", json.dumps(self.current, ensure_ascii=False).encode())

    def forget(self):
        self.saved = None
        try:
            (self.folder / "encours.json").unlink()
        except OSError:
            pass

    def recover(self):
        """Reprend l'expérience que l'arrêt d'Atlas avait coupée. Vrai si elle est repartie."""
        s = self.saved
        if not s or self.running or self.parc.mates() and time.monotonic() - self.born < GRACE:
            return False
        if time.time() - s["at"] > OLD or not self.resume_from(s):
            self.forget()
            return False
        self.saved = None
        self.parc.say(f"L'expérience interrompue reprend à la manche {s['etat']['k'] + 1}.")
        return True

    def resume_from(self, s, relayed=False):
        """Relance une expérience gardée. Faux si son exercice n'existe pas ici, ou s'il est éteint."""
        try:
            task = self._task(s["name"])
            plans = [r["plan"] for r in (*s["etat"]["rows"], s["etat"]["best"])]
            if any(p[k] != task[t] for p in plans for k, t in (("longueur", "length"), ("positions", "positions"), ("classes", "classes"))):
                return False
            self.launch(s["name"], s["how"], s["seed"], s["alone"], s["cycles"], s["multiplier"], s, relayed)
            return True
        except ValueError:
            return False

    def hand_over(self):
        """L'autre PC est revenu : on s'arrête, et ce qui est fait lui sera rendu."""
        if self.running and self.relayed:
            self.cancel.set()

    def launch(self, name, how, seed=None, alone=False, cycles=1, multiplier=1, state=None, relayed=False):
        cycles, multiplier = budget(cycles, multiplier)
        if how not in HOWS:
            raise ValueError("Méthode inconnue.")
        with self.lock:
            if self.running:
                raise ValueError("Une expérience est déjà en cours.")
            task = self._task(name)
            self.running, self.error, self.progress, self.message = True, "", 0.0, "Préparation…"
            self.cycles, self.multiplier = cycles, multiplier
            self.completed, self.units, self.started, self.elapsed, self.outcome = 0, 0, time.monotonic(), 0., ""
            self.alone, self.relayed, self.current = alone, relayed, None
            if not state:
                self.forget()                   # une nouvelle expérience remplace celle qui attendait
            seed = random.randrange(10 ** 6) if seed is None else seed
            self.run = {"id": state["id"] if state else uuid.uuid4().hex, "name": name, "how": how, "seed": seed, "alone": alone, "cycles": cycles, "multiplier": multiplier}
            self.cancel.clear()
        threading.Thread(target=self._work, args=(name, task, how, seed, state and state["etat"]), daemon=True).start()

    halted = 0.     # dernier arrêt demandé, même entre deux expériences ou pendant l'examen final

    def stop(self):
        self.halted = time.time()
        if self.running:
            self.cancel.set()
            self.message = "Arrêt demandé…"

    def _work(self, name, task, how, seed, state=None):
        begin, kept = time.monotonic(), None
        try:
            if state:
                # Les notes sont refaites ici : celles d'un autre PC ne font jamais foi.
                for r in (*state["rows"], state["best"], *([state["donor"]] if state["donor"] else [])):
                    r["validation"] = round(appareil.score(r["plan"], r["poids"], task["valid"]), 4)
                self.completed = state["k"]
                best = self.together(name, task, seed, state) if how == "commun" else self.intensive(name, task, seed, state) if how == "intensif" else self.race(name, task, state["rows"], state["rounds"], state)
                if best.get("origine"):
                    best["origine"] = f"croissance : {best['origine']}, mini-datacenter"
            else:
                best = {"concours": self.contest, "commun": self.together, "agrandir": self.bigger, "continuer": self.continue_training, "intensif": self.intensive}[how](name, task, seed)
            self.check()
            self.message = "Examen scellé et comparaison avec le réseau en service…"
            best["test_scelle"] = round(appareil.score(best["plan"], best["poids"], task["sealed"]), 4)
            self.check()
            verdict, kept = self.integrate(name, best)
            spent = sum(d["secondes"] for d in best["travail"].values())
            real = round(time.monotonic() - begin, 1)
            self.report = {"at": time.time(), "task": name, "title": task["titre"], "how": how, "network": label(best["plan"]), "params": appareil.count(best["plan"]), "valid": best["validation"], "sealed": best["test_scelle"], "verdict": verdict, "kept": kept,
                           "seconds": real, "compute": round(spent, 1), "table": best["table"], "work": [{"name": self.parc.name(i), **w} for i, w in best["travail"].items()],
                           "cycles": self.cycles, "multiplier": self.multiplier, "completed": self.completed, "units": self.units}
            self.folder.mkdir(parents=True, exist_ok=True)
            secure_write(self.folder / "dernier.json", json.dumps(self.report, ensure_ascii=False).encode())
            self.message = f"« {task['titre']} » : {best['test_scelle']:.0%} au test scellé. {verdict}"
            self.parc.say(self.message)
            self.outcome, self.progress = "finished", 1.0
        except Stopped:
            self.message, self.outcome = "Expérience arrêtée. Dernier point de sauvegarde conservé.", "stopped"
        except Exception as exc:
            self.error = str(exc)[:300] or type(exc).__name__
            self.message, self.outcome = "Expérience interrompue.", "failed"
        finally:
            self.elapsed = time.monotonic() - begin
            if self.relayed:
                self.parc.relay.finished(self.run["id"], self.current, kept, self.outcome)
            elif not self.parc.closing.is_set():
                self.forget()                   # finie, ratée ou arrêtée par la personne : rien à reprendre
            self.current = None
            self.running, self.last_run = False, time.time()

    def _send(self, jobs, work, share, start, size):
        """Envoie ces entraînements et attend les réponses. Une réponse invalide est refusée, l'appareil ne fait pas foi."""
        self.check()
        done = [0]

        def each(_):
            done[0] += 1
            self.progress = min(.99, start + size * done[0] / len(jobs))
        ids = [self.parc.queue.add("reseau", j, share + " : " + label(j["plan"])) for j in jobs]
        rows = []
        for j, t in zip(jobs, self.parc.queue.gather(ids, self.check, None if self.relayed else 3600, each)):
            r = t.get("result")
            good = (t["state"] == "fait" and isinstance(r, dict)
                    and valid_weights(r.get("poids"), appareil.count(j["plan"])))
            if good:
                self.credit(work, j, t)
            rows.append((r["poids"] if good else None, t))
        return rows

    @staticmethod
    def credit(work, j, t):
        """Chacun est crédité de ce qu'il a fait, même celui qui s'est éteint avant la fin."""
        before = t.get("parts", [])
        for part in [*before, {"device": t["device"], "pas": j["pas"] - sum(p["pas"] for p in before), "secondes": t["seconds"]}]:
            w = work.setdefault(part["device"], {"taches": 0, "exemples": 0, "secondes": 0.0})
            w["exemples"] += part["pas"] * min(j["plan"]["lot"], len(j["exemples"]))
            w["secondes"] = round(w["secondes"] + part["secondes"], 1)
        work[t["device"]]["taches"] += 1

    def _propose(self, task, force, pop, rng, speed):
        """Le prochain réseau à entraîner pour cette taille d'appareil : un nouveau, le meilleur qui continue, ou un meilleur agrandi."""
        shapes_, lot, _ = FORCES[force]
        rows, how = pop.get(force) or [], rng.random()
        fresh = lambda: (plan(task, rng.choice(shapes_), rng.choice((8, 12, 16)), rng.choice(("relu", "tanh", "silu")), rng.choice((0.001, 0.002, 0.003, 0.005)), 1000, 0), None)
        p, weights = fresh()
        if len(rows) >= 3 and how > 0.3:
            parent = rows[0] if how > 0.6 else rng.choice(rows)
            p, weights = parent["plan"], parent["poids"]
            if how < 0.5 and max(p["couches"]) <= 680:
                p, weights = grow(p, weights, [max(4, n // 4) for n in p["couches"]], rng)
            p = {**p, "lr": max(1e-4, p["lr"] * rng.choice((0.3, 0.6, 1)))}
        while appareil.count(p) > HUGE:                     # un exercice aux longues réponses donne vite un réseau trop lourd
            p, weights = {**p, "couches": [max(8, n // 2) for n in p["couches"]]}, None
        steps = int(max(100, min(20000, PIECE * speed[force] / appareil.count(p) / min(lot, len(task["train"])))))
        return {"plan": {**p, "lot": lot, "graine": rng.randrange(2 ** 31), "pas": steps}, "exemples": task["train"], "pas": steps, "carte": force == "grand", **({"poids": weights} if weights else {})}

    def intensive(self, name, task, seed, state=None):
        """Personne n'attend personne : chaque appareil reçoit un nouveau réseau à sa taille dès qu'il a rendu le précédent."""
        rng, speed, jobs = random.Random(seed + (state["k"] if state else 0)), {k: v[2] for k, v in FORCES.items()}, {}
        pop, work, table, best, donor = {}, {}, {}, None, None
        if state:
            work, table, best, donor, self.completed = state["work"], {r["network"]: r for r in state["table"]}, state["best"], state["donor"], state["k"]
            for r in state["rows"]:
                pop.setdefault("petit" if appareil.count(r["plan"]) < 60000 else "moyen" if r["plan"]["lot"] <= 256 else "grand", []).append(r)
        begin, queue = time.monotonic(), self.parc.queue
        length = min(86400, TURN * self.cycles * self.multiplier)
        alone_since, saved = None, begin
        try:
            while True:
                self.check()
                spent = time.monotonic() - begin
                over = spent > length or best and best["validation"] >= 1
                present = {}
                for i in self.parc.helpers():
                    present[self.parc.force(i)] = present.get(self.parc.force(i), 0) + 1
                waiting = {}
                for tid, (force, _) in list(jobs.items()):
                    if (queue.rows.get(tid) or {}).get("state") == "attente":
                        waiting[force] = waiting.get(force, 0) + 1
                        if over or force not in present:
                            queue.cancel([tid])
                if not over:
                    for force in present:
                        for _ in range(2 - waiting.get(force, 0)):
                            j = self._propose(task, force, pop, rng, speed)
                            jobs[queue.add("reseau", j, "Intensif : " + label(j["plan"]), fits=lambda i, force=force: i != "pc" and self.parc.force(i) == force)] = (force, j)
                for tid, (force, j) in list(jobs.items()):
                    t = queue.collect(tid)
                    if not t:
                        continue
                    del jobs[tid]
                    r = t.get("result")
                    if t["state"] != "fait" or not isinstance(r, dict) or not valid_weights(r.get("poids"), appareil.count(j["plan"])):
                        continue
                    self.credit(work, j, t)
                    if not t.get("parts") and t["seconds"] > 0:
                        speed[force] += (appareil.count(j["plan"]) * min(j["plan"]["lot"], len(j["exemples"])) * j["pas"] / t["seconds"] - speed[force]) / 2
                    row = {"plan": j["plan"], "poids": r["poids"], "validation": round(appareil.score(j["plan"], r["poids"], task["valid"]), 4)}
                    order = lambda r: (-r["validation"], appareil.count(r["plan"]))
                    pop[force] = sorted([*pop.get(force, []), row], key=order)[:4]
                    self.completed += 1
                    k = label(row["plan"])
                    if k not in table or row["validation"] >= table[k]["valid"]:
                        table[k] = {"network": k, "params": appareil.count(row["plan"]), "valid": row["validation"], "round": self.completed, "device": self.parc.name(t["device"])}
                        table = dict(sorted(table.items(), key=lambda x: -x[1]["valid"])[:40])
                    if best is None or order(row) < order(best):
                        best = row
                        self.checkpoint(name, best)
                    donor = alternative_network(best, [r for rows in pop.values() for r in rows] + ([donor] if donor else []))
                    if self.completed == 1 or time.monotonic() - saved > 60:
                        saved = time.monotonic()
                        self.remember(self.completed, rows=[rows[0] for rows in pop.values()], best=best, donor=donor, work=work, table=list(table.values()))
                running = sum(1 for tid in jobs if (queue.rows.get(tid) or {}).get("state") == "encours")
                self.progress = min(.99, spent / length)
                self.units = max(self.completed + 1, round(self.completed / max(.01, self.progress)))
                self.message = f"Intensif : {running} réseau{'x' if running > 1 else ''} en même temps, {self.completed} terminé{'s' if self.completed > 1 else ''}" + (f", le meilleur à {best['validation']:.0%}." if best else ".")
                if over and (not running or best["validation"] >= 1 or spent > length + LEFT if best else spent > length + LEFT):
                    break
                alone_since = None if present else alone_since or time.monotonic()
                if alone_since and time.monotonic() - alone_since > (60 if best else 20):
                    break                                   # plus aucun appareil : ce qui est fait est examiné, ce PC ne continue pas à leur place
                with queue.changed:
                    queue.changed.wait(0.5)
        finally:
            queue.cancel(list(jobs))
            for tid in jobs:
                queue.collect(tid)
        if not best:
            raise ValueError("Aucun réseau n'a pu être entraîné : vérifie qu'un appareil est connecté et accepte les petits calculs.")
        self.units = self.completed
        return {**best, **({"donneur": donor} if donor else {}), "travail": work, "table": sorted(table.values(), key=lambda r: -r["valid"])}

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

    def continue_training(self, name, task, seed):
        from ..evolutive import usine
        saved = self.resume(name)
        if not saved:
            found = usine.dense_plan(self._store(), name)
            saved = {"plan": found[0], "poids": found[1]} if found else None
        if not saved:
            raise ValueError("Entraîne d'abord un réseau pour cet exercice.")
        p = appareil.check_plan(saved["plan"])
        if any(p[k] != task[t] for k, t in (("longueur", "length"), ("positions", "positions"), ("classes", "classes"))) or not valid_weights(saved["poids"], appareil.count(p)):
            raise ValueError("Le réseau sauvegardé ne correspond pas à cet exercice.")
        p = {**p, "graine": seed}
        return self.race(name, task, [{"plan": p, "poids": saved["poids"]}], ((1500, 1),))

    def race(self, name, task, rows, rounds, state=None):
        state = state or {"k": 0, "best": None, "donor": None, "work": {}, "table": []}
        work, table = state["work"], {r["network"]: r for r in state["table"]}
        # Conserver les manches d'origine pour 1 ×1. Les répétitions poursuivent
        # le même réseau, en tranches courtes, et non un seul calcul démesuré.
        stages = [(steps, keep if j == self.multiplier - 1 else None)
                  for steps, keep in rounds for j in range(self.multiplier)]
        initial = len(stages)
        stages += [(rounds[-1][0], 1)] * ((self.cycles - 1) * self.multiplier)
        self.units = len(stages)
        best, donor = state["best"], state["donor"]
        for k, (steps, keep) in list(enumerate(stages))[state["k"]:]:
            self.check()
            self.message = f"Manche {k + 1} sur {self.units} : {len(rows)} réseaux en course."
            extra = self.multiplier > 1 or k >= initial
            jobs = [{"plan": {**r["plan"], "graine": r["plan"]["graine"] + k * 1009} if extra else r["plan"],
                     "exemples": task["train"], "pas": steps, **({"poids": r["poids"]} if r["poids"] else {})} for r in rows]
            answers = self._send(jobs, work, f"Manche {k + 1}", k / self.units, 1 / self.units)
            self.check()
            successful = []
            for r, (weights, t) in zip(rows, answers):
                if weights:
                    r = {**r, "poids": weights, "validation": round(appareil.score(r["plan"], weights, task["valid"]), 4)}
                    successful.append(r)
                    table[label(r["plan"])] = {"network": label(r["plan"]), "params": appareil.count(r["plan"]), "valid": r["validation"], "round": k + 1, "device": self.parc.name(t["device"])}
            rows = sorted(successful, key=lambda r: (-r["validation"], appareil.count(r["plan"])))[:keep]
            if not rows:
                raise ValueError("Aucun réseau n'a pu être entraîné : vérifie que les appareils acceptent les petits calculs.")
            if k < initial or best is None or rows[0]["validation"] >= best["validation"]:
                best = rows[0].copy()
                self.checkpoint(name, best)
            donor=alternative_network(best,successful+([donor] if donor else []))
            self.completed = k + 1
            self.remember(k + 1, rounds=rounds, rows=rows, best=best, donor=donor, work=work, table=list(table.values()))
        return {**best, **({"donneur":donor} if donor else {}), "travail": work, "table": sorted(table.values(), key=lambda r: (-r["round"], -r["valid"]))}

    def together(self, name, task, seed, state=None):
        """Entraînement fédéré : redistribution entre les appareils au début de chaque tour."""
        p, work, table = plan(task, [128, 64], 12, "relu", 0.003, 3000, seed), {}, []
        saved = self.resume(name)
        weights = saved["poids"] if saved and saved["plan"] == p else appareil.start_weights(p)
        if state:
            p, weights, work, table = state["rows"][0]["plan"], state["rows"][0]["poids"], state["work"], state["table"]
        rows = list(task["train"])
        random.Random(seed).shuffle(rows)
        best, rounds = state and state["best"], 10 * self.cycles * self.multiplier
        self.units = rounds
        for k in range(state["k"] if state else 0, rounds):
            self.check()
            if k:
                random.Random(seed+k).shuffle(rows)
            ready = max(1, min(len(rows), 1 + len(self.parc.helpers())))
            parts = [rows[j::ready] for j in range(ready)]
            self.message = f"Tour {k + 1} sur {rounds} : {ready} part{'s' if ready > 1 else ''} des exemples."
            answers = self._send([{"plan": {**p, "graine": seed + k * 100 + j}, "exemples": part, "pas": 300, "poids": weights} for j, part in enumerate(parts)], work, f"Tour {k + 1}", k / rounds, 1 / rounds)
            self.check()
            good = [(w, len(part)) for (w, _), part in zip(answers, parts) if w]
            if not good:
                raise ValueError("Aucun appareil n'a rendu son travail.")
            weights, note, decision = validated_merge(p, weights, good, task["valid"])
            note = round(note, 4)
            table.append({"network": f"Tour {k + 1}", "params": appareil.count(p), "valid": note, "round": k + 1, "device": f"{len(good)} part{'s' if len(good) > 1 else ''} · {decision}"})
            if len(table) > 100:
                table.pop(0)
            if best is None or note >= best["validation"]:
                best = {"plan": p, "poids": weights, "validation": note}
                self.checkpoint(name, best)
            self.completed = k + 1
            self.remember(rounds if note == 1 and self.cycles == self.multiplier == 1 else k + 1, rows=[{"plan": p, "poids": weights, "validation": note}], best=best, work=work, table=table)
            if note == 1 and self.cycles == self.multiplier == 1:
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
