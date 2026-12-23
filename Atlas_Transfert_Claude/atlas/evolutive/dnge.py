"""DNGE — Atlas Dynamic Neural Growth Engine : usine et croissance des réseaux neuronaux.

- Neural Network Factory : conçoit plusieurs architectures ADL candidates pour une tâche,
  les entraîne, sélectionne sur la validation, vérifie sur le test scellé, contrôle la
  non-régression puis intègre le meilleur réseau (avec point de sauvegarde).
- Neural Growth Engine : élargit une couche (Net2Net), ajoute une couche résiduelle initialisée
  à l'identité (la fonction est conservée), élague les neurones peu utiles. Chaque croissance
  est ré-entraînée et n'est gardée que si le bénéfice est mesuré.
- Aucun plafond logiciel : la taille dépend du budget mémoire accordé par Guardian.
"""
import copy
import json
import math
import random
import time
from pathlib import Path

from . import adl, tasks_data
from .store import dumps


def torch_available():
    try:
        import torch  # noqa: F401
        return True
    except ImportError:
        return False


def tensors(rows, device="cpu"):
    import torch
    x = torch.tensor([r[0] for r in rows], dtype=torch.long, device=device)
    y = torch.tensor([r[1] for r in rows], dtype=torch.long, device=device)
    return x, y


def exact_accuracy(model, rows, device="cpu"):
    import torch
    if not rows:
        return 0.0
    model.eval()
    x, y = tensors(rows, device)
    with torch.no_grad():
        pred = model(x).argmax(-1)
    model.train()
    return float((pred == y).all(-1).float().mean())


def templates(task):
    """Architectures candidates de départ (l'usine en propose plusieurs, distinctes)."""
    L, P, C = task["length"], task["positions"], task["classes"]
    base = {"adl": 1, "entrée": {"type": "octets", "longueur": L}, "sortie": {"positions": P, "classes": C},
            "entraînement": {"lr": 0.003, "pas": 800, "lot": 128}}
    return [
        {**base, "nom": "dense-gelu", "couches": [{"op": "embed_octets", "dim": 12}, {"op": "aplatir"},
                                                  {"op": "dense", "dim": 128}, {"op": "activation", "f": "gelu"}]},
        {**base, "nom": "récurrent", "couches": [{"op": "embed_octets", "dim": 16}, {"op": "gru", "dim": 64}]},
        {**base, "nom": "convolution", "couches": [{"op": "embed_octets", "dim": 16}, {"op": "conv1d", "dim": 32, "noyau": 3},
                                                   {"op": "activation", "f": "relu"}, {"op": "aplatir"},
                                                   {"op": "dense", "dim": 64}, {"op": "activation", "f": "relu"}]},
    ]


class DNGE:
    def __init__(self, store, root, stop_check=None):
        self.store = store
        self.root = Path(root) / "reseaux"
        self.root.mkdir(parents=True, exist_ok=True)
        self.stop_check = stop_check or (lambda: False)

    def known_ops(self):
        return {r["name"]: json.loads(r["formula"]) for r in self.store.rows("SELECT name, formula FROM ops")}

    # ------------------------------------------------------------------ entraînement
    def train(self, spec, task, seed=0, steps=None, model=None, device="cpu"):
        import torch
        torch.manual_seed(seed)
        random.seed(seed)
        ops = self.known_ops()
        spec = adl.validate(spec, ops)
        model = model or adl.compile(spec, ops)
        model.to(device)
        tr = spec["entraînement"]
        steps = int(steps or tr["pas"])
        opt = torch.optim.Adam(model.parameters(), lr=float(tr["lr"]))
        x, y = tensors(task["train"], device)
        n = x.shape[0]
        loss_fn = torch.nn.CrossEntropyLoss()
        t0 = time.time()
        last = float("nan")
        g = torch.Generator().manual_seed(seed)
        for step in range(steps):
            if step % 50 == 0 and self.stop_check():
                raise InterruptedError("Entraînement interrompu.")
            idx = torch.randint(0, n, (min(int(tr["lot"]), n),), generator=g)
            out = model(x[idx])
            loss = loss_fn(out.reshape(-1, out.shape[-1]), y[idx].reshape(-1))
            if not torch.isfinite(loss):
                raise FloatingPointError("Perte non finie : architecture instable.")
            opt.zero_grad()
            loss.backward()
            opt.step()
            last = float(loss.detach())
        dur = time.time() - t0
        params = adl.count_params(model)
        metrics = {"perte_finale": round(last, 4), "validation": exact_accuracy(model, task["valid"], device),
                   "paramètres": params, "durée_s": round(dur, 2), "pas": steps, "graine": seed,
                   "ram_estimée_mib": round(params * 16 / 1024 ** 2, 3), "appareil": device}
        return model, spec, metrics

    # ------------------------------------------------------------------ sauvegarde / restauration
    def save(self, model, spec, task_name, metrics, origin, parent=None, state="candidat"):
        import torch
        h = adl.digest(spec)
        version = (self.store.one("SELECT MAX(version) v FROM networks WHERE domain=?", (task_name,)) or {}).get("v") or 0
        version += 1
        folder = self.root / task_name / f"v{version:04d}-{h}"
        folder.mkdir(parents=True, exist_ok=True)
        torch.save(model.state_dict(), folder / "model.pt")
        (folder / "spec.adl.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
        (folder / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
        nid = self.store.execute("""INSERT INTO networks(name,domain,hash,version,spec,params,state,metrics,path,parent,origin,created)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""", (spec.get("nom", h), task_name, h, version, dumps(spec), metrics["paramètres"], state,
                                                 dumps(metrics), str(folder), parent, origin, time.time()))
        return nid

    def load(self, nid):
        import torch
        r = self.store.one("SELECT * FROM networks WHERE id=?", (int(nid),))
        if not r:
            raise ValueError("Réseau introuvable.")
        spec = json.loads(r["spec"])
        model = adl.compile(spec, self.known_ops())
        model.load_state_dict(torch.load(Path(r["path"]) / "model.pt", weights_only=True))
        return model, spec, r

    def active(self, task_name):
        return self.store.one("SELECT * FROM networks WHERE domain=? AND state='actif' ORDER BY id DESC LIMIT 1", (task_name,))

    def activate(self, nid, reason):
        r = self.store.one("SELECT * FROM networks WHERE id=?", (int(nid),))
        if not r:
            raise ValueError("Réseau introuvable.")
        if not (Path(r["path"]) / "model.pt").is_file():
            raise ValueError("Fichier du réseau absent : restauration impossible.")
        with self.store.connect() as c:
            c.execute("UPDATE networks SET state='archivé' WHERE domain=? AND state='actif'", (r["domain"],))
            c.execute("UPDATE networks SET state='actif' WHERE id=?", (int(nid),))
        self.store.log("dnge", f"Réseau {r['name']} v{r['version']} activé pour « {r['domain']} » : {reason}.")
        return r

    # ------------------------------------------------------------------ usine neuronale
    def create_for(self, task_name, reason="compétence insuffisante", candidates=None, steps=None):
        task = tasks_data.get(task_name)
        t0 = time.time()
        results = []
        for spec in candidates or templates(task):
            try:
                model, spec, m = self.train(spec, task, seed=0, steps=steps)
            except (adl.ADLError, FloatingPointError) as exc:
                results.append({"nom": spec.get("nom"), "erreur": str(exc)})
                continue
            results.append({"nom": spec["nom"], "model": model, "spec": spec, "metrics": m})
        ok = [r for r in results if "metrics" in r]
        if not ok:
            raise RuntimeError("Aucune architecture candidate n'a pu être entraînée.")
        best = max(ok, key=lambda r: (r["metrics"]["validation"], -r["metrics"]["paramètres"]))
        best["metrics"]["test_scellé"] = exact_accuracy(best["model"], task["sealed"])
        cur = self.active(task_name)
        prev = json.loads(cur["metrics"]).get("test_scellé", 0) if cur else None
        accepted = prev is None or best["metrics"]["test_scellé"] >= prev
        nid = self.save(best["model"], best["spec"], task_name, best["metrics"], "usine", cur["id"] if cur else None,
                        state="candidat")
        for r in ok:
            if r is not best:
                self.save(r["model"], r["spec"], task_name, r["metrics"], "usine (non retenu)", state="rejeté")
        if accepted:
            self.activate(nid, "meilleure architecture candidate, sans régression")
        verdict = "intégré" if accepted else "rejeté (régression)"
        table = [{"nom": r["nom"], **({k: r["metrics"][k] for k in ("validation", "paramètres", "durée_s")} if "metrics" in r else {"erreur": r["erreur"]})} for r in results]
        self.store.experiment("dnge", f"Création d'un réseau pour « {task['titre']} »",
                              f"Une des {len(results)} architectures candidates résout la tâche ({reason}).",
                              f"Construction et entraînement de {len(results)} architectures ADL distinctes.",
                              {"candidats": table, "retenu": best["nom"], "test_scellé": best["metrics"]["test_scellé"], "précédent": prev},
                              verdict, {"durée_s": round(time.time() - t0, 2)},
                              f"J'ai construit {len(results)} réseaux différents à partir d'octets bruts. Le meilleur sur la validation est « {best['nom']} » "
                              f"({best['metrics']['validation']:.0%} en validation, {best['metrics']['test_scellé']:.0%} sur le test scellé jamais vu, "
                              f"{best['metrics']['paramètres']} paramètres). Description : {adl.explain(best['spec'], self.known_ops())}")
        return {"id": nid, "accepted": accepted, "candidates": table, "best": best["nom"], "sealed": best["metrics"]["test_scellé"]}

    # ------------------------------------------------------------------ croissance
    def _top_dense(self, spec):
        """Indices de couches denses élargissables : suivies seulement d'éléments par élément puis d'une dense ou de la tête."""
        layers = spec["couches"]
        out = []
        for i, L in enumerate(layers):
            if L["op"] != "dense":
                continue
            j = i + 1
            while j < len(layers) and layers[j]["op"] in ("activation", "abandon"):
                j += 1
            if j == len(layers) or layers[j]["op"] == "dense":
                out.append((i, j if j < len(layers) else None))
        return out

    def widen(self, model, spec, factor=2.0, noise=1e-4):
        import torch
        cands = self._top_dense(spec)
        if not cands:
            raise ValueError("Aucune couche dense élargissable.")
        i, j = cands[-1]
        new_spec = copy.deepcopy(spec)
        d = spec["couches"][i]["dim"]
        d2 = int(math.ceil(d * factor))
        new_spec["couches"][i]["dim"] = d2
        new_spec["nom"] = spec.get("nom", "réseau") + f"+élargi{d2}"
        new = adl.compile(new_spec, self.known_ops())
        old_sd, new_sd = model.state_dict(), new.state_dict()
        for k in new_sd:
            if k in old_sd and old_sd[k].shape == new_sd[k].shape:
                new_sd[k] = old_sd[k].clone()
        g = torch.Generator().manual_seed(1)
        mapping = list(range(d)) + [int(torch.randint(0, d, (1,), generator=g)) for _ in range(d2 - d)]
        counts = torch.zeros(d)
        for m in mapping:
            counts[m] += 1
        W1, b1 = old_sd[f"body.{i}.weight"], old_sd[f"body.{i}.bias"]
        new_sd[f"body.{i}.weight"] = W1[mapping].clone() + noise * torch.randn(d2, W1.shape[1], generator=g) * (torch.arange(d2) >= d).float()[:, None]
        new_sd[f"body.{i}.bias"] = b1[mapping].clone()
        consumer = f"body.{j}" if j is not None else "head"
        W2 = old_sd[f"{consumer}.weight"]
        new_sd[f"{consumer}.weight"] = W2[:, mapping] / counts[mapping][None, :]
        new_sd[f"{consumer}.bias"] = old_sd[f"{consumer}.bias"].clone()
        new.load_state_dict(new_sd)
        return new, adl.validate(new_spec, self.known_ops()), {"couche": i, "avant": d, "après": d2}

    def deepen(self, model, spec):
        cands = self._top_dense(spec)
        if not cands:
            raise ValueError("Aucune couche dense où insérer un bloc.")
        i, _ = cands[-1]
        layers = spec["couches"]
        k = i + 1
        while k < len(layers) and layers[k]["op"] in ("activation", "abandon"):
            k += 1
        d = layers[i]["dim"]
        new_spec = copy.deepcopy(spec)
        block = {"op": "résiduel", "corps": [{"op": "dense", "dim": d}, {"op": "activation", "f": "relu"}, {"op": "dense", "dim": d, "init": "zéro"}]}
        new_spec["couches"].insert(k, block)
        new_spec["nom"] = spec.get("nom", "réseau") + "+profond"
        new = adl.compile(new_spec, self.known_ops())
        old_sd, new_sd = model.state_dict(), new.state_dict()
        for key, v in old_sd.items():
            if key.startswith("body."):
                idx = int(key.split(".")[1])
                nk = "body." + str(idx + 1 if idx >= k else idx) + key[len("body." + str(idx)):]
            else:
                nk = key
            if nk in new_sd and new_sd[nk].shape == v.shape:
                new_sd[nk] = v.clone()
        new.load_state_dict(new_sd)
        return new, adl.validate(new_spec, self.known_ops()), {"position": k, "dim": d}

    def prune(self, model, spec, keep_ratio=0.6):
        import torch
        cands = self._top_dense(spec)
        if not cands:
            raise ValueError("Aucune couche dense à élaguer.")
        i, j = cands[-1]
        sd = model.state_dict()
        consumer = f"body.{j}" if j is not None else "head"
        W1, W2 = sd[f"body.{i}.weight"], sd[f"{consumer}.weight"]
        d = W1.shape[0]
        k = max(1, int(round(d * keep_ratio)))
        importance = W1.norm(dim=1) * W2.norm(dim=0)
        keep = torch.topk(importance, k).indices.sort().values
        new_spec = copy.deepcopy(spec)
        new_spec["couches"][i]["dim"] = k
        new_spec["nom"] = spec.get("nom", "réseau") + f"+élagué{k}"
        new = adl.compile(new_spec, self.known_ops())
        nsd = new.state_dict()
        for key in nsd:
            if key in sd and sd[key].shape == nsd[key].shape:
                nsd[key] = sd[key].clone()
        nsd[f"body.{i}.weight"] = W1[keep].clone()
        nsd[f"body.{i}.bias"] = sd[f"body.{i}.bias"][keep].clone()
        nsd[f"{consumer}.weight"] = W2[:, keep].clone()
        new.load_state_dict(nsd)
        return new, adl.validate(new_spec, self.known_ops()), {"couche": i, "avant": d, "après": k}

    def grow(self, task_name, how="élargir", steps=300):
        """Croissance d'un réseau actif ; gardée seulement si le bénéfice est mesuré sans régression."""
        import torch
        cur = self.active(task_name)
        if not cur:
            raise ValueError("Aucun réseau actif pour cette tâche : l'usine doit d'abord en créer un.")
        task = tasks_data.get(task_name)
        model, spec, row = self.load(cur["id"])
        before = json.loads(row["metrics"])
        fn = {"élargir": self.widen, "approfondir": self.deepen, "élaguer": self.prune}[how]
        new, new_spec, detail = fn(model, spec)
        x, _ = tensors(task["valid"][:256])
        with torch.no_grad():
            model.eval()
            new.eval()
            drift = float((model(x) - new(x)).abs().max())
            new.train()
        new, new_spec, m = self.train(new_spec, task, seed=1, steps=steps, model=new)
        m["test_scellé"] = exact_accuracy(new, task["sealed"])
        m["écart_fonction_après_transformation"] = round(drift, 6)
        if how == "élaguer":
            ok = m["test_scellé"] >= before.get("test_scellé", 0) - 0.01 and m["paramètres"] < before["paramètres"]
        else:
            ok = m["test_scellé"] >= before.get("test_scellé", 0) and (m["validation"] > before["validation"] or m["test_scellé"] > before.get("test_scellé", 0))
        nid = self.save(new, new_spec, task_name, m, f"croissance : {how}", cur["id"])
        if ok:
            self.activate(nid, f"{how} validé")
        else:
            self.store.execute("UPDATE networks SET state='rejeté' WHERE id=?", (nid,))
        verdict = "validé" if ok else "rejeté (pas de bénéfice mesuré)"
        self.store.experiment("dnge", f"Croissance « {how} » du réseau {row['name']}", f"{how.capitalize()} le réseau améliore la tâche « {task['titre']} ».",
                              f"{how} {detail} ; écart de fonction juste après la transformation : {drift:.2e}.",
                              {"avant": {k: before.get(k) for k in ("validation", "test_scellé", "paramètres")},
                               "après": {k: m.get(k) for k in ("validation", "test_scellé", "paramètres")}}, verdict,
                              {"durée_s": m["durée_s"]},
                              f"J'ai {'élargi' if how == 'élargir' else 'approfondi' if how == 'approfondir' else 'élagué'} le réseau ({detail}). "
                              f"Juste après la transformation, sa réponse a changé d'au plus {drift:.1e} (la croissance conserve ce qu'il savait). "
                              f"Après ré-entraînement : validation {before['validation']:.0%} → {m['validation']:.0%}, test scellé "
                              f"{before.get('test_scellé', 0):.0%} → {m['test_scellé']:.0%}, paramètres {before['paramètres']} → {m['paramètres']}. Verdict : {verdict}.")
        return {"id": nid, "accepted": ok, "detail": detail, "drift": drift, "before": before, "after": m}

    # ------------------------------------------------------------------ tableau de bord
    def summary(self, capacity=None):
        nets = self.store.rows("SELECT id,name,domain,hash,version,params,state,metrics,parent,origin,created FROM networks ORDER BY id DESC")
        for n in nets:
            n["metrics"] = json.loads(n["metrics"])
        active = [n for n in nets if n["state"] == "actif"]
        for n in active:
            try:
                spec = json.loads(self.store.one("SELECT spec FROM networks WHERE id=?", (n["id"],))["spec"])
                n["explication"] = adl.explain(spec, self.known_ops())
            except Exception as exc:
                n["explication"] = f"(explication indisponible : {exc})"
        total = sum(n["params"] for n in nets)
        act = sum(n["params"] for n in active)
        out = {"réseaux": len(nets), "paramètres_total": total, "experts_actifs": len(active), "paramètres_actifs": act,
               "répartition": [{"appareil": "ce PC (cpu)", "rôle": "entraînement et inférence", "paramètres": act}],
               "actifs": active, "historique": nets[:200], "pytorch": torch_available()}
        if capacity:
            out["capacité"] = capacity
            out["agrandissement_possible"] = capacity.get("trainable_params", 0) > act * 4
        return out
