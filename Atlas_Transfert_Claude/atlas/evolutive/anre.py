"""ANRE — Atlas Neural Research Engine : laboratoire autonome de recherche neuronale.

Cycle : faiblesse → hypothèse → population d'architectures ADL (mutations, dont des fonctions
d'activation inventées sous forme de formules) → vérification de validité → coût estimé →
entraînement → évaluation multiobjectif (précision, paramètres, temps) → sélection → nouvelles
variantes. Les meilleures sont confirmées sur plusieurs graines et sur le test scellé, contre des
architectures de référence. Tout est archivé (succès et échecs) : une architecture déjà testée
n'est jamais refaite, et les mutations qui réussissent sont tirées plus souvent ensuite.

ANRE ne prétend jamais qu'une architecture est nouvelle au sens de la littérature : il n'a pas
fait de recherche bibliographique automatique à ce stade, et le dit.
"""
import copy
import json
import math
import random
import statistics
import time

from . import adl, familles, tasks_data
from .dnge import templates, exact_accuracy
from .store import dumps

MUTATIONS = ["largeur", "ajout_dense", "retrait_couche", "activation", "activation_inventée", "résiduel", "porte", "norme",
             "encodeur", "taux_apprentissage"]
BY_FAMILY = False        # recherche par familles (familles.py) ; coupée au départ : 60 comparaisons à budget égal n'ont pas prouvé de gain


def random_formula(rng, depth=0):
    if depth >= 3 or (depth > 0 and rng.random() < 0.35):
        return "x" if rng.random() < 0.8 else round(rng.choice([0.5, 1.0, 2.0, -1.0, 0.1]), 2)
    if rng.random() < 0.55:
        return [rng.choice(sorted(adl.F_UNARY)), random_formula(rng, depth + 1)]
    return [rng.choice(sorted(adl.F_BINARY)), random_formula(rng, depth + 1), random_formula(rng, depth + 1)]


def formula_ok(f):
    """Rejette les formules dégénérées : non finies, constantes ou sans gradient."""
    import torch
    x = torch.linspace(-6, 6, 241, requires_grad=True)
    try:
        y = adl.eval_formula(f, x)
        if y.shape != x.shape or not torch.isfinite(y).all() or float(y.detach().std()) < 1e-3:
            return False
        y.sum().backward()
        return bool(torch.isfinite(x.grad).all()) and float(x.grad.abs().mean()) > 1e-3
    except Exception:
        return False


class ANRE:
    def __init__(self, store, dnge):
        self.store = store
        self.dnge = dnge
        self.op_stats = store.get_meta("anre_mutations", {m: [1, 2] for m in MUTATIONS})
        self.task_stats = store.get_meta("anre_mutations_par_tâche", {}) or {}

    # ------------------------------------------------------------------ mutations
    def pick_mutation(self, rng, task=None):
        # La réussite en validation sur une tâche similaire compte davantage,
        # sans éliminer l’exploration ni utiliser le score scellé pour la sélection.
        local = self.task_stats.get(task,{})
        def weight(m):
            g = self.op_stats.get(m,[1,2]); l = local.get(m,[0,0])
            prior = (g[0]+1)/(g[1]+2)
            return .1 + (l[0]+4*prior)/(l[1]+4)
        weights = [weight(m) for m in MUTATIONS]
        return rng.choices(MUTATIONS, weights=weights)[0]

    def mutate(self, spec, rng, op=None):
        op = op or self.pick_mutation(rng)
        s = copy.deepcopy(spec)
        s.pop("_forme_finale", None)
        L = s["couches"]
        dense = [i for i, x in enumerate(L) if x["op"] in ("dense", "gru", "conv1d", "embed_octets")]
        vec_start = next((i for i, x in enumerate(L) if x["op"] in ("aplatir", "moyenne", "gru")), None)
        if op == "largeur" and dense:
            i = rng.choice(dense)
            L[i]["dim"] = max(2, int(L[i]["dim"] * rng.choice([0.5, 0.75, 1.5, 2])))
        elif op == "ajout_dense" and vec_start is not None:
            pos = rng.randint(vec_start + 1, len(L))
            L.insert(pos, {"op": "dense", "dim": rng.choice([32, 64, 128])})
            L.insert(pos + 1, {"op": "activation", "f": rng.choice(["relu", "gelu", "silu"])})
        elif op == "retrait_couche" and len(L) > 3:
            i = rng.randint(1, len(L) - 1)
            if L[i]["op"] not in ("aplatir", "moyenne", "gru"):
                L.pop(i)
        elif op == "activation":
            acts = [x for x in L if x["op"] == "activation"]
            ops = list(adl.ACTIVATIONS - {"identité"}) + list(self.dnge.known_ops())
            if acts:
                rng.choice(acts)["f"] = rng.choice(sorted(ops))
        elif op == "activation_inventée":
            for _ in range(50):
                f = random_formula(rng)
                if formula_ok(f):
                    break
            else:
                f = ["mul", "x", ["sigmoid", "x"]]
            acts = [x for x in L if x["op"] == "activation"]
            if acts:
                rng.choice(acts)["f"] = {"formule": f}
            elif vec_start is not None:
                L.append({"op": "activation", "f": {"formule": f}})
        elif op == "résiduel":
            d = self._vec_dim(s)
            if d:
                L.append({"op": "résiduel", "corps": [{"op": "dense", "dim": d}, {"op": "activation", "f": rng.choice(["relu", "gelu"])},
                                                    {"op": "dense", "dim": d}]})
        elif op == "porte":
            L.insert(rng.randint(1, len(L)), {"op": "porte"})
        elif op == "norme":
            L.insert(rng.randint(1, len(L)), {"op": "norme"})
        elif op == "encodeur":
            first = L[0]
            rest = [x for x in L[1:] if x["op"] not in ("aplatir", "moyenne", "gru", "conv1d", "attention")]
            rest = [x for x in rest if not (x["op"] in ("porte", "norme") and rest.index(x) == 0)]
            enc = rng.choice([[{"op": "aplatir"}], [{"op": "gru", "dim": rng.choice([32, 64])}],
                              [{"op": "conv1d", "dim": 32, "noyau": 3}, {"op": "activation", "f": "relu"}, {"op": "aplatir"}],
                              [{"op": "attention", "têtes": 1}, {"op": "aplatir"}]])
            s["couches"] = [first] + enc + [x for x in rest if x["op"] in ("dense", "activation", "abandon")]
        elif op == "taux_apprentissage":
            s["entraînement"]["lr"] = float(min(0.05, max(1e-4, s["entraînement"]["lr"] * rng.choice([0.5, 2.0]))))
        return s, op

    def _vec_dim(self, spec):
        try:
            return adl.validate(spec, self.dnge.known_ops())["_forme_finale"]
        except adl.ADLError:
            return None

    # ------------------------------------------------------------------ archive
    def tested(self, h):
        return self.store.one("SELECT hash FROM archs WHERE hash=?", (h,)) is not None

    def archive(self, spec, h, parent, gen, run, mutation, fitness, status):
        self.store.execute("""INSERT OR REPLACE INTO archs(hash,spec,parent,generation,run,mutation,fitness,status,created) VALUES(?,?,?,?,?,?,?,?,?)""",
                           (h, dumps(spec), parent, gen, run, mutation, dumps(fitness), status, time.time()))

    def population(self, task_name, k=4):
        rows = self.store.rows("SELECT * FROM archs WHERE json_extract(fitness,'$.tâche')=? AND status IN ('évaluée','prometteuse','référence')", (task_name,))
        rows.sort(key=lambda r: -self.score(json.loads(r["fitness"])))
        return rows[:k]

    score = staticmethod(familles.score)

    def rows_of(self, task_name):
        """Toute l'archive de cette tâche, essais ratés compris."""
        return self.store.rows("SELECT * FROM archs WHERE json_extract(fitness,'$.tâche')=?", (task_name,))

    def by_family(self):
        return bool(self.store.get_meta("anre_familles", BY_FAMILY))

    @staticmethod
    def pareto(items):
        front = []
        for a in items:
            if not any(b["validation"] >= a["validation"] and b["paramètres"] <= a["paramètres"] and
                       (b["validation"] > a["validation"] or b["paramètres"] < a["paramètres"]) for b in items):
                front.append(a)
        return front

    # ------------------------------------------------------------------ une génération
    def generation(self, task_name="addition", size=6, steps=300, seed=None):
        task = tasks_data.get(task_name)
        rng = random.Random(seed if seed is not None else time.time())
        run = int(self.store.get_meta("anre_run", 0)) + 1
        self.store.set_meta("anre_run", run)
        gen = (self.store.one("SELECT MAX(generation) g FROM archs WHERE json_extract(fitness,'$.tâche')=?", (task_name,)) or {}).get("g")
        gen = 0 if gen is None else gen + 1
        t0 = time.time()
        parents = self.population(task_name)
        evaluated = []
        if not parents:       # génération 0 : références connues, à battre
            for spec in templates(task):
                spec = {**spec, "entraînement": {**spec["entraînement"], "pas": steps}}
                evaluated.append(self._evaluate(spec, None, gen, run, "référence", task, task_name, status="référence"))
            hypothesis = "Établir les performances des architectures de référence avant d'inventer des variantes."
        else:
            hypothesis = None
            tries = 0
            archive = self.rows_of(task_name) if self.by_family() else []
            groups, count = familles.group(archive), familles.children(archive)
            while len(evaluated) < size and tries < size * 20:
                tries += 1
                second = None
                if groups:
                    p, second = familles.parents(groups, count, rng)
                    pspec, level = p["spec"], p["validation"]
                else:
                    p = rng.choice(parents)
                    pspec, level = json.loads(p["spec"]), json.loads(p["fitness"]).get("validation", 0)
                child = familles.cross(pspec, second["spec"], rng) if second else None
                if child:
                    op, level = "croisement", max(level, second["validation"])
                else:
                    second = None
                    child, op = self.mutate(pspec, rng, self.pick_mutation(rng, task_name))
                child["nom"] = f"g{gen}-{op}"
                child["entraînement"]["pas"] = steps
                try:
                    child = adl.validate(child, self.dnge.known_ops())
                except adl.ADLError:
                    self._bump(op, False, task_name)
                    continue
                h = adl.digest(child)
                if self.tested(h):     # ne refait jamais une expérience connue
                    continue
                hypothesis = hypothesis or ("Le croisement de deux familles peut dépasser ses deux parents." if second else f"La mutation « {op} » peut améliorer la meilleure architecture actuelle.")
                e = self._evaluate(child, p["hash"], gen, run, op, task, task_name, second=second and second["hash"])
                self._bump(op, e.get("validation", -1) > level, task_name)
                for h in (p["hash"], second and second["hash"]):
                    count[h] = count.get(h, 0) + 1
                evaluated.append(e)
        self.store.set_meta("anre_mutations", self.op_stats)
        self.store.set_meta("anre_mutations_par_tâche", self.task_stats)
        ok = [e for e in evaluated if "validation" in e]
        front = self.pareto(ok) if ok else []
        best = max(ok, key=self.score) if ok else None
        cost = {"durée_s": round(time.time() - t0, 2), "entraînements": len(evaluated)}
        rejected = [e for e in evaluated if "erreur" in e]
        self.store.experiment("anre", f"Génération {gen} sur « {task['titre']} »", hypothesis or "Aucune variante nouvelle trouvée.",
                              f"{len(evaluated)} architectures entraînées ({steps} pas chacune).",
                              {"évaluées": [{k: e.get(k) for k in ("hash", "nom", "mutation", "validation", "paramètres", "durée_s", "erreur")} for e in evaluated],
                               "front_pareto": [e["hash"] for e in front]},
                              f"meilleure : {best['nom']} ({best['validation']:.0%})" if best else "aucune", cost,
                              f"J'ai testé {len(evaluated)} architectures ({len(rejected)} instables ou invalides). "
                              + (f"La meilleure de la génération est « {best['nom']} » avec {best['validation']:.0%} en validation et {best['paramètres']} paramètres. "
                                 f"Description : {best['explication']} " if best else "")
                              + "Ce sont des résultats d'une seule graine : seule l'étape de confirmation (plusieurs graines, test scellé) peut valider une amélioration.")
        return {"generation": gen, "evaluated": evaluated, "pareto": [e["hash"] for e in front], "best": best and best["hash"], "cost": cost}

    def _bump(self, op, success, task=None):
        st = self.op_stats.setdefault(op, [1, 2])
        st[0] += int(success)
        st[1] += 1
        if task is not None:
            local=self.task_stats.setdefault(task,{}).setdefault(op,[0,0])
            local[0]+=int(success); local[1]+=1

    def _evaluate(self, spec, parent, gen, run, mutation, task, task_name, status="évaluée", second=None):
        h, more = adl.digest(spec), {"parent2": second} if second else {}
        try:
            model, spec, m = self.dnge.train(spec, task, seed=0)
            fit = {"tâche": task_name, "validation": m["validation"], "paramètres": m["paramètres"], "durée_s": m["durée_s"], **more}
            self.archive(spec, h, parent, gen, run, mutation, fit, status)
            return {"hash": h, "nom": spec.get("nom"), "mutation": mutation, **fit, "explication": adl.explain(spec, self.dnge.known_ops())}
        except (adl.ADLError, FloatingPointError, RuntimeError, ValueError) as exc:
            self.archive(spec, h, parent, gen, run, mutation, {"tâche": task_name, "erreur": str(exc)[:300], **more}, "rejetée")
            return {"hash": h, "nom": spec.get("nom"), "mutation": mutation, "erreur": str(exc)[:300]}

    # ------------------------------------------------------------------ confirmation scientifique
    def confirm(self, task_name="addition", seeds=3, steps=None):
        """Répète la meilleure candidate et les références sur plusieurs graines, mesure sur le test scellé."""
        if not isinstance(seeds, int) or seeds < 2:
            raise ValueError("Il faut au moins deux graines pour confirmer une architecture.")
        task = tasks_data.get(task_name)
        done = set(self.store.get_meta("anre_confirmées", []))
        cands = [r for r in self.population(task_name, 10 ** 6) if r["status"] == "évaluée" and r["hash"] not in done]   # pas de re-confirmation
        refs = self.store.rows("SELECT * FROM archs WHERE status='référence' AND json_extract(fitness,'$.tâche')=?", (task_name,))
        if not cands or not refs:
            raise ValueError("Pas encore de candidate ou de référence à comparer.")
        t0 = time.time()
        cand = cands[0]

        def runs(row):
            spec = json.loads(row["spec"])
            out = []
            for s in range(seeds):
                model, spec2, m = self.dnge.train(spec, task, seed=100 + s, steps=steps)
                out.append(exact_accuracy(model, task["sealed"]))
            return out
        c = runs(cand)
        ref_scores = {r["hash"]: runs(r) for r in refs}
        best_ref_hash = max(ref_scores, key=lambda k: statistics.mean(ref_scores[k]))
        rb = ref_scores[best_ref_hash]
        mc, sc = statistics.mean(c), statistics.pstdev(c)
        mr, sr = statistics.mean(rb), statistics.pstdev(rb)
        better = mc - sc > mr + sr          # écart supérieur à la dispersion des graines
        status = "prometteuse" if better else "évaluée"
        self.store.execute("UPDATE archs SET status=? WHERE hash=?", (status, cand["hash"]))
        spec = json.loads(cand["spec"])
        new_ops = []
        if better:
            for L in spec["couches"]:
                if L["op"] == "activation" and isinstance(L["f"], dict):
                    f = L["f"]["formule"]
                    name = "atlas_act_" + adl.digest({"adl": 1, "f": f})[:6]
                    self.store.execute("INSERT OR IGNORE INTO ops(name,formula,created,explanation,score) VALUES(?,?,?,?,?)",
                                       (name, json.dumps(f), time.time(), f"f(x) = {adl.formula_text(f)}, inventée par ANRE, validée sur « {task['titre']} »", mc))
                    new_ops.append(name)
        verdict = "amélioration confirmée" if better else "pas d'amélioration significative"
        res = {"candidate": {"hash": cand["hash"], "scellé": c, "moyenne": mc, "écart_type": sc},
               "meilleure_référence": {"hash": best_ref_hash, "scellé": rb, "moyenne": mr, "écart_type": sr},
               "nouveaux_mots_ADL": new_ops}
        self.store.experiment("anre", f"Confirmation sur {seeds} graines : {cand['hash']}",
                              "La meilleure candidate bat les références au-delà du hasard des graines.",
                              f"{seeds} entraînements par architecture, mesure sur le test scellé jamais utilisé pour la sélection.",
                              res, verdict, {"durée_s": round(time.time() - t0, 2)},
                              f"Candidate : {mc:.1%} ± {sc:.1%} ; meilleure référence : {mr:.1%} ± {sr:.1%}. Verdict : {verdict}. "
                              + (f"Nouveaux mots ajoutés au langage ADL : {', '.join(new_ops)}. " if new_ops else "")
                              + "Je n'ai pas fait de recherche bibliographique : je ne déclare pas cette architecture nouvelle.")
        # Une confirmation interrompue (arrêt, changement de mode, panne GPU) reste à refaire.
        self.store.set_meta("anre_confirmées", sorted(done | {cand["hash"]}))
        return {"verdict": verdict, **res}

    # ------------------------------------------------------------------ tableau de bord
    def summary(self):
        archs = self.store.rows("SELECT hash,parent,generation,mutation,fitness,status,created FROM archs ORDER BY created DESC")
        for a in archs:
            a["fitness"] = json.loads(a["fitness"] or "{}")
        by = lambda st: [a for a in archs if a["status"] == st]
        return {"architectures": len(archs), "rejetées": len(by("rejetée")), "prometteuses": by("prometteuse"),
                "références": by("référence"), "généalogie": [{"hash": a["hash"], "parent": a["parent"], "génération": a["generation"],
                                                               "mutation": a["mutation"], "parent2": a["fitness"].get("parent2"), "statut": a["status"],
                                                               "validation": a["fitness"].get("validation")} for a in archs[:500]],
                "stratégie_de_recherche": {m: {"succès": v[0] - 1, "essais": v[1] - 2} for m, v in self.op_stats.items()},
                "familles": familles.of_store(self.store), "par_familles": self.by_family(),
                "mots_inventés": self.store.rows("SELECT * FROM ops ORDER BY created DESC")}


# ---------------------------------------------------------------------- octets contre tokenizer
def bytes_vs_tokenizer(texts, steps=400, context=16, dim=64, seed=0, stop_check=None):
    """Compare un modèle de langage par octets et un modèle à tokenizer (mots + repli caractères).

    Même architecture (embedding → GRU → sortie), même budget d'entraînement. La mesure commune
    est le nombre de bits par octet sur un texte de test jamais vu (plus bas = meilleur).
    """
    import re
    import torch
    from torch import nn
    torch.manual_seed(seed)
    text = "\n".join(texts)
    cut = int(len(text) * 0.9)
    train_txt, test_txt = text[:cut], text[cut:]

    words = re.findall(r" ?\w+| ?[^\w\s]|\s", train_txt)
    from collections import Counter
    common = [w for w, _ in Counter(words).most_common(1500)]
    chars = sorted(set(text))
    vocab = {t: i for i, t in enumerate(dict.fromkeys(common + chars))}

    def tok(s):
        out = []
        for w in re.findall(r" ?\w+| ?[^\w\s]|\s", s):
            if w in vocab:
                out.append(vocab[w])
            else:
                out += [vocab[c] for c in w if c in vocab]
        return out

    def run(seq_train, seq_test, V, nbytes):
        class LM(nn.Module):
            def __init__(self):
                super().__init__()
                self.e = nn.Embedding(V, dim)
                self.g = nn.GRU(dim, dim, batch_first=True)
                self.o = nn.Linear(dim, V)

            def forward(self, x):
                return self.o(self.g(self.e(x))[0])
        m = LM()
        opt = torch.optim.Adam(m.parameters(), lr=0.003)
        data = torch.tensor(seq_train)
        t0 = time.time()
        for step in range(steps):
            if stop_check and step % 50 == 0 and stop_check():
                raise InterruptedError()
            idx = torch.randint(0, len(data) - context - 1, (32,))
            x = torch.stack([data[i:i + context] for i in idx])
            y = torch.stack([data[i + 1:i + context + 1] for i in idx])
            loss = nn.functional.cross_entropy(m(x).reshape(-1, V), y.reshape(-1))
            opt.zero_grad()
            loss.backward()
            opt.step()
        test = torch.tensor(seq_test)
        with torch.no_grad():
            total = 0.0
            for i in range(0, len(test) - 1, context):
                x = test[i:i + context]
                y = test[i + 1:i + context + 1]
                if len(y) < len(x):
                    x = x[:len(y)]
                if len(x) == 0:
                    break
                total += float(nn.functional.cross_entropy(m(x[None])[0], y, reduction="sum"))
        return {"bits_par_octet": round(total / math.log(2) / nbytes, 4), "paramètres": sum(p.numel() for p in m.parameters()),
                "vocabulaire": V, "durée_s": round(time.time() - t0, 2)}
    nb = len(test_txt.encode("utf-8"))
    b = run(list(train_txt.encode("utf-8")), list(test_txt.encode("utf-8")), 256, nb)
    t = run(tok(train_txt), tok(test_txt), len(vocab), nb)
    return {"octets": b, "tokenizer": t, "octets_de_test": nb}
