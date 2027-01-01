"""Familles d'architectures (v0.87.0) : qui a des descendants, et avec qui, dans la recherche d'ANRE.

Trois idées connues, réécrites pour le langage ADL :
- familles (« speciation » de NEAT) : une architecture est d'abord comparée à celles qui lui ressemblent. Une idée neuve garde
  ses chances le temps de mûrir, une famille qui ne progresse plus laisse sa place ;
- croisement (NEAT) : deux architectures qui réussissent donnent un enfant ;
- choix des parents (Darwin Gödel Machine) : une bonne architecture qui a peu d'enfants passe avant une autre déjà très explorée.

Rien n'est enregistré en plus : les familles se recalculent depuis l'archive. Ce module n'utilise pas PyTorch.
"""
import copy
import json
import math
from difflib import SequenceMatcher
from functools import lru_cache

NEAR = 0.3          # distance au-delà de laquelle une architecture fonde sa propre famille
MOST = 24           # au-delà, cette distance augmente : trop de familles ne laisseraient qu'un enfant à chacune
YOUNG = 2           # générations pendant lesquelles une famille neuve est protégée
STALE = 4           # générations sans progrès avant de céder la place
MIX = 0.25          # part des enfants qui ont deux parents
READERS = ("aplatir", "moyenne", "gru")        # la couche qui transforme le texte lu en un seul vecteur


def genes(layers):
    """Les couches, à plat : [(opération, précision, taille)]."""
    out = []
    for x in layers:
        if x["op"] in ("résiduel", "liaison"):
            out += [(x["op"], "", 0), *genes(x.get("corps") or x.get("couches") or []), ("fin", "", 0)]
        else:
            f = x.get("f")
            out.append((x["op"], "formule" if isinstance(f, dict) else str(f or ""), int(x.get("dim", 0))))
    return out


def distance(a, b):
    """De 0 (même forme) à 1 (rien en commun). La structure compte le plus, puis les activations, puis les tailles."""
    return _distance(tuple(genes(a["couches"])), tuple(genes(b["couches"])))


@lru_cache(maxsize=100_000)
def _distance(a, b):
    same = [(a[m.a + i], b[m.b + i]) for m in SequenceMatcher(None, [g[0] for g in a], [g[0] for g in b], False).get_matching_blocks() for i in range(m.size)]
    if not same:
        return 1.0
    shape = 1 - 2 * len(same) / (len(a) + len(b))
    acts = [(x[1], y[1]) for x, y in same if x[0] == "activation"]           # une formule inventée change tout ; relu et gelu se ressemblent
    words = sum(0 if x == y else 1 if "formule" in (x, y) else .25 for x, y in acts) / max(1, len(acts))
    sizes = [min(1, abs(math.log2(x[2] / y[2])) / 4) for x, y in same if x[2] and y[2]]
    return min(1.0, shape + .4 * words + .2 * (sum(sizes) / len(sizes) if sizes else 0))


def score(fitness):
    """La note de recherche : la validation, moins un petit coût pour la taille. Jamais le test scellé."""
    return fitness["validation"] - 0.01 * math.log10(max(10, fitness["paramètres"])) if "validation" in fitness else -1


def group(rows):
    """Range les architectures notées, de la plus ancienne à la plus récente, autour de la fondatrice la plus proche."""
    near = NEAR
    while len(out := _group(rows, near)) > MOST and near < 1:
        near += .1
    return out


def _group(rows, limit):
    out, last = [], max((r["generation"] for r in rows), default=0)
    for r in sorted(rows, key=lambda r: (r["generation"], r["created"], r["hash"])):
        fitness = json.loads(r["fitness"])
        if "validation" not in fitness:
            continue
        one = {"hash": r["hash"], "spec": json.loads(r["spec"]), "génération": r["generation"], "score": score(fitness), "validation": fitness["validation"], "parent": r["parent"], "parent2": fitness.get("parent2")}
        near = min(((distance(one["spec"], f["membres"][0]["spec"]), i) for i, f in enumerate(out)), default=(1, -1))
        if near[0] <= limit:
            out[near[1]]["membres"].append(one)
        else:
            out.append({"id": one["hash"], "nom": one["spec"].get("nom") or one["hash"], "membres": [one], "née": one["génération"]})
    for f in out:
        best, since = -math.inf, f["née"]
        for m in f["membres"]:
            if m["score"] > best + 1e-9:
                best, since = m["score"], m["génération"]
        f.update(meilleure=max(f["membres"], key=lambda m: m["score"]), jeune=last - f["née"] < YOUNG, arrêtée=last - since >= STALE)
    if out:                     # la famille de la meilleure architecture ne s'arrête jamais
        max(out, key=lambda f: f["meilleure"]["score"])["arrêtée"] = False
    return out


def children(rows):
    """{architecture: nombre d'enfants}, essais ratés compris : eux aussi ont déjà été explorés."""
    out = {}
    for r in rows:
        for p in {r["parent"], json.loads(r["fitness"] or "{}").get("parent2")} - {None}:
            out[p] = out.get(p, 0) + 1
    return out


def worth(value, best, count):
    """Chances d'être parent : bonne note, et peu d'enfants. Un écart de dix points avec la meilleure divise ces chances par deux environ."""
    return 1 / (1 + math.exp(-10 * (value - best + .1))) / (1 + count / 3)


def parents(families, count, rng):
    """(parent, second parent ou None) du prochain enfant."""
    live = [f for f in families if not f["arrêtée"]]
    top = max(f["meilleure"]["score"] for f in live)
    chances = []
    for f in live:
        rows = [worth(m["score"], top, count.get(m["hash"], 0)) for m in f["membres"]]
        chances.append(sum(rows) / len(rows) ** .5)             # une grande famille ne prend pas toute la place
    mean = sum(chances) / len(chances)
    chances = [max(c, mean) if f["jeune"] else c for c, f in zip(chances, live)]

    def pick(f):
        best = f["meilleure"]["score"]
        return rng.choices(f["membres"], [worth(m["score"], best, count.get(m["hash"], 0)) for m in f["membres"]])[0]
    first = pick(rng.choices(live, chances)[0])
    others = [f for f in live if first not in f["membres"]]
    if not others or rng.random() >= MIX:
        return first, None
    return first, pick(rng.choices(others, [worth(f["meilleure"]["score"], top, 0) for f in others])[0])


def cross(a, b, rng):
    """L'enfant de deux architectures de la même tâche : la lecture du texte de l'une, le raisonnement de l'autre."""
    if rng.random() < .5:
        a, b = b, a
    cut = lambda s: next((i for i, x in enumerate(s["couches"]) if x["op"] in READERS), None)
    i, j = cut(a), cut(b)
    if i is None or j is None:
        return None
    child = copy.deepcopy(a)
    child.pop("_forme_finale", None)
    child["couches"] = child["couches"][:i + 1] + copy.deepcopy(b["couches"][j + 1:])
    child["entraînement"]["lr"] = rng.choice([a, b])["entraînement"]["lr"]
    return child


_seen = {}


def of_store(store):
    """Les familles de toutes les tâches, pour l'écran et la 3D. Recalculées seulement quand l'archive a changé."""
    mark = tuple(store.one("SELECT COUNT(*) n, MAX(created) at FROM archs").values())
    if _seen.get(store.path, (None,))[0] != mark:
        tasks = {}
        for r in store.rows("SELECT hash,spec,parent,generation,fitness,created,json_extract(fitness,'$.tâche') t FROM archs"):
            tasks.setdefault(r["t"], []).append(r)
        _seen[store.path] = (mark, [{"tâche": t, **f} for t in sorted(t for t in tasks if t) for f in view(tasks[t])])
    return _seen[store.path][1]


def view(rows):
    """Les familles d'une tâche."""
    found, where = group(rows), {}
    for f in found:
        where.update({m["hash"]: f["id"] for m in f["membres"]})
    out = []
    for f in found:
        mixed = sorted({where[p] for m in f["membres"] for p in (m["parent"], m["parent2"]) if m["parent2"] and where.get(p, f["id"]) != f["id"]})
        out.append({"id": f["id"], "nom": f["nom"], "membres": len(f["membres"]), "née": f["née"], "validation": f["meilleure"]["validation"], "meilleure": f["meilleure"]["hash"],
                    "croisées": sum(bool(m["parent2"]) for m in f["membres"]), "avec": mixed, "état": "arrêtée" if f["arrêtée"] else "jeune" if f["jeune"] else "active"})
    return sorted(out, key=lambda f: (f["état"] == "arrêtée", -f["validation"]))
