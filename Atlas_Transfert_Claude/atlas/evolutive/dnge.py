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
import shutil
import tempfile
import time
from pathlib import Path

from . import adl, eteint, tasks_data
from .store import dumps

_UNCONDITIONAL = object()
CONFIRM = 3             # entraînements d'un même agrandissement ; la majorité doit tenir


def torch_available():
    try:
        import torch  # noqa: F401
        return True
    except (ImportError, OSError):          # OSError : PyTorch est là, mais Windows refuse un de ses fichiers
        return False


def tensors(rows, device="cpu"):
    import torch
    x = torch.tensor([r[0] for r in rows], dtype=torch.long, device=device)
    y = torch.tensor([r[1] for r in rows], dtype=torch.long, device=device)
    return x, y


def neurons(layers):
    """Neurones d'un réseau, couche par couche, blocs résiduels compris."""
    return sum(neurons(x["corps"]) if x["op"] == "résiduel" else x.get("dim", 0) if x["op"] in ("dense", "gru", "conv1d") else 0 for x in layers)


def leaves(layers, path=()):
    """Neurones de chaque couche, d'après sa place : {(3,): 256, (5, 0): 128…}. Un bloc résiduel est ouvert."""
    out = {}
    for i, x in enumerate(layers):
        if x["op"] == "résiduel":
            out.update(leaves(x["corps"], path + (i,)))
        elif n := neurons([x]):
            out[path + (i,)] = n
    return out


def newborn(store, net, since):
    """Neurones de ``net`` nés après ``since``, couche par couche du premier niveau : {3: 128}.

    Un réseau sorti de l'usine part de zéro : tous ses neurones sont nés avec lui. Une croissance garde ceux de son parent :
    seuls les neurones ajoutés sont neufs, à la fin de leur couche."""
    chain = [net]
    while chain[-1]["created"] >= since and chain[-1]["origin"].startswith("croissance") and chain[-1]["parent"] and len(chain) < 200:
        parent = store.one("SELECT id,spec,origin,created,parent FROM networks WHERE id=?", (chain[-1]["parent"],))
        if not parent:                                          # ancêtre supprimé : on ne sait plus ce qui est neuf
            return {}
        chain.append(parent)
    young, before = {}, {}
    for n in reversed(chain):
        now = leaves(json.loads(n["spec"])["couches"])
        if n["created"] >= since:
            young = {k: min(size, young.get(k, 0) + max(0, size - before.get(k, 0))) for k, size in now.items()}
        before = now
    out = {}
    for path, n in young.items():
        out[path[0]] = out.get(path[0], 0) + n
    return {k: n for k, n in out.items() if n}


def grown_name(spec, step):
    """Nom d'un réseau qui a grandi : le nom de départ et les trois dernières étapes, pour rester lisible."""
    first, *steps = (spec.get("nom") or "réseau").split("+")
    return first + "".join("+" + x for x in steps[-2:]) + step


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
        # v0.63.0 : une activation périodique. Les problèmes de « pair ou impair » restaient au hasard avec les trois autres.
        {**base, "nom": "périodique", "couches": [{"op": "embed_octets", "dim": 8}, {"op": "aplatir"},
                                                  {"op": "dense", "dim": 64}, {"op": "activation", "f": {"formule": ["sin", "x"]}}]},
    ]


class DNGE:
    def __init__(self, store, root, stop_check=None):
        self.store = store
        self.root = Path(root) / "reseaux"
        self.root.mkdir(parents=True, exist_ok=True)
        self.device = "cpu"                 # reglage.py le change si une carte permise se montre plus rapide
        self.stop_check = stop_check or (lambda: False)

    def known_ops(self):
        return {r["name"]: json.loads(r["formula"]) for r in self.store.rows("SELECT name, formula FROM ops")}

    # ------------------------------------------------------------------ entraînement
    def train(self, spec, task, seed=0, steps=None, model=None, device=None):
        import torch
        device = device or self.device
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
        model.to("cpu")                     # la suite (examen, sauvegarde, croissance) se fait toujours au même endroit
        return model, spec, metrics

    # ------------------------------------------------------------------ sauvegarde / restauration
    def save(self, model, spec, task_name, metrics, origin, parent=None, state="candidat"):
        import torch
        h = adl.digest(spec)
        parent_folder = self.root / task_name
        parent_folder.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix=".en-cours-", dir=parent_folder))
        try:
            # La copie coûteuse se fait avant le verrou SQLite.
            torch.save(model.state_dict(), staging / "model.pt")
            (staging / "spec.adl.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
            (staging / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
            with self.store.connect() as c:
                c.execute("BEGIN IMMEDIATE")
                version = c.execute("SELECT COALESCE(MAX(version), 0) FROM networks WHERE domain=?", (task_name,)).fetchone()[0] + 1
                folder = parent_folder / f"v{version:04d}-{h}"
                # Un arrêt brutal peut avoir laissé un fichier sans ligne SQLite : ne jamais l'écraser.
                while folder.exists():
                    version += 1
                    folder = parent_folder / f"v{version:04d}-{h}"
                staging.rename(folder)
                nid = c.execute("""INSERT INTO networks(name,domain,hash,version,spec,params,state,metrics,path,parent,origin,created)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""", (spec.get("nom", h), task_name, h, version, dumps(spec), metrics["paramètres"], state,
                                                         dumps(metrics), str(folder), parent, origin, time.time())).lastrowid
                c.execute("COMMIT")
            return nid
        finally:
            shutil.rmtree(staging, ignore_errors=True)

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

    def activate(self, nid, reason, expected_active=_UNCONDITIONAL):
        """Activation atomique. Un candidat automatique ne remplace pas un réseau changé entre-temps."""
        with self.store.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            row = c.execute("SELECT * FROM networks WHERE id=?", (int(nid),)).fetchone()
            if not row:
                raise ValueError("Réseau introuvable.")
            r = dict(row)
            if not (Path(r["path"]) / "model.pt").is_file():
                raise ValueError("Fichier du réseau absent : restauration impossible.")
            marks = c.execute("SELECT value FROM meta WHERE key=?", (eteint.KEY,)).fetchone()
            marks = json.loads(marks["value"]) if marks else {}
            active = c.execute("SELECT id FROM networks WHERE domain=? AND state='actif' ORDER BY id DESC LIMIT 1", (r["domain"],)).fetchone()
            active_id = active["id"] if active else None
            if any(k + r["domain"] in marks for k in ("réseau:", "exercice:")):
                message = f"Réseau {r['name']} non activé : « {r['domain']} » est éteint dans « Créations d'Atlas »."
            elif expected_active is not _UNCONDITIONAL and active_id != expected_active:
                message = f"Réseau {r['name']} gardé comme candidat : le réseau en service a changé pendant l'entraînement."
            else:
                c.execute("UPDATE networks SET state='archivé' WHERE domain=? AND state='actif'", (r["domain"],))
                c.execute("UPDATE networks SET state='actif' WHERE id=?", (int(nid),))
                r["state"] = "actif"
                message = f"Réseau {r['name']} v{r['version']} activé pour « {r['domain']} » : {reason}."
            c.execute("COMMIT")
        self.store.log("dnge", message)
        return r

    # ------------------------------------------------------------------ usine neuronale
    def transfer_encoder(self, task_name, spec, seed=0):
        """Amorce d'un encodeur d'octets depuis une autre tâche validée.
        Le réseau source reste intact. Pas de tête, de sortie ni d'exemple
        transféré ; le nouveau problème conserve ses propres partitions.
        """
        if task_name != "parité-hex-somme":
            return None
        source = self.active("hexadécimal")
        if not source or any(eteint.off(self.store,k+"hexadécimal") for k in ("réseau:","exercice:")):
            return None
        if (json.loads(source["metrics"]).get("test_scellé") or 0) < .90:
            return None
        import torch
        try:
            donor,_,_ = self.load(source["id"])
            torch.manual_seed(seed)
            model=adl.compile(adl.validate(spec,self.known_ops()), self.known_ops())
            key="body.0.e.weight"
            sd, target=donor.state_dict(), model.state_dict()
            if key not in sd or key not in target or sd[key].shape != target[key].shape or not torch.isfinite(sd[key]).all():
                return None
            target[key]=sd[key].detach().clone()
            model.load_state_dict(target)
            return model,source["id"]
        except (OSError,ValueError,RuntimeError,KeyError):
            return None

    def create_for(self, task_name, reason="compétence insuffisante", candidates=None, steps=None, origin="usine"):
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
            # Comparaison à budget égal avec le candidat frais. La validation
            # seule décide de l'intérêt du transfert ; le test scellé n'est
            # consulté qu'après sélection, comme pour les autres candidats.
            if candidates is None and (transfer := self.transfer_encoder(task_name,spec)):
                initial,source_id=transfer
                try:
                    other,other_spec,other_m=self.train(spec,task,seed=0,steps=steps,model=initial)
                except (adl.ADLError,FloatingPointError,RuntimeError) as exc:
                    results.append({"nom":spec["nom"]+" (transfert)", "erreur":str(exc)})
                else:
                    other_m["encodeur_source"]=source_id
                    other_m["validation_sans_transfert"]=m["validation"]
                    results.append({"nom":spec["nom"]+" (transfert)", "model":other,"spec":other_spec,"metrics":other_m})

        ok = [r for r in results if "metrics" in r]
        if not ok:
            raise RuntimeError("Aucune architecture candidate n'a pu être entraînée.")
        best = max(ok, key=lambda r: (r["metrics"]["validation"], -r["metrics"]["paramètres"]))
        best["metrics"]["test_scellé"] = exact_accuracy(best["model"], task["sealed"])
        cur = self.active(task_name)
        prev = json.loads(cur["metrics"]).get("test_scellé", 0) if cur else None
        accepted = prev is None or best["metrics"]["test_scellé"] > prev or (best["metrics"]["test_scellé"] == prev and best["metrics"]["paramètres"] <= cur["params"])
        best["metrics"]["avant"] = prev
        nid = self.save(best["model"], best["spec"], task_name, best["metrics"], origin + " (encodeur transféré)" if "encodeur_source" in best["metrics"] else origin, cur["id"] if cur else None,
                        state="candidat")
        for r in ok:
            if r is not best:
                self.save(r["model"], r["spec"], task_name, r["metrics"], "usine (non retenu)", state="rejeté")
        verdict = "rejeté (régression)"
        if accepted:
            r = self.activate(nid, "meilleure architecture candidate, sans régression", expected_active=cur["id"] if cur else None)
            accepted = r["state"] == "actif"
            verdict = "intégré" if accepted else "gardé sans activation"
        table = [{"nom": r["nom"], **({k: r["metrics"][k] for k in ("validation", "paramètres", "durée_s", "encodeur_source", "validation_sans_transfert") if k in r["metrics"]} if "metrics" in r else {"erreur": r["erreur"]})} for r in results]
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
        """Couches denses élargissables : [(clé, clé de la couche qui lit sa sortie ou « head »)].

        Une clé est un chemin dans les couches : ``(3,)`` ou ``(5, 0)`` pour la première couche du corps d'un bloc résiduel.
        Avant la v0.63.0, seules les couches du premier niveau comptaient : après une croissance « approfondir », plus rien
        n'était élargissable et le réseau ne grandissait plus jamais."""
        out = []

        def walk(layers, path, end):
            for i, L in enumerate(layers):
                if L["op"] == "résiduel":
                    walk(L["corps"], path + (i,), None)         # la sortie d'un corps garde sa taille : elle s'ajoute à l'entrée
                if L["op"] != "dense":
                    continue
                j = i + 1
                while j < len(layers) and layers[j]["op"] in ("activation", "abandon"):
                    j += 1
                if j < len(layers) and layers[j]["op"] == "dense":
                    out.append((path + (i,), path + (j,)))
                elif j == len(layers) and end:
                    out.append((path + (i,), end))
        walk(spec["couches"], (), "head")
        return out

    @staticmethod
    def _key(path):
        return "head" if path == "head" else "body." + ".body.".join(map(str, path))

    @staticmethod
    def _layer(spec, path):
        layers = spec["couches"]
        for i in path[:-1]:
            layers = layers[i]["corps"]
        return layers[path[-1]]

    def widen(self, model, spec, factor=2.0, noise=1e-4):
        import torch
        cands = self._top_dense(spec)
        if not cands:
            raise ValueError("Aucune couche dense élargissable.")
        # La plus étroite d'abord : c'est elle qui limite. À égalité, la plus proche de la sortie.
        i, j = min(reversed(cands), key=lambda c: self._layer(spec, c[0])["dim"])
        new_spec = copy.deepcopy(spec)
        d = self._layer(spec, i)["dim"]
        d2 = int(math.ceil(d * factor))
        self._layer(new_spec, i)["dim"] = d2
        new_spec["nom"] = grown_name(spec, f"+élargi{d2}")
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
        layer, consumer = self._key(i), self._key(j)
        W1, b1 = old_sd[f"{layer}.weight"], old_sd[f"{layer}.bias"]
        new_sd[f"{layer}.weight"] = W1[mapping].clone() + noise * torch.randn(d2, W1.shape[1], generator=g) * (torch.arange(d2) >= d).float()[:, None]
        new_sd[f"{layer}.bias"] = b1[mapping].clone()
        W2 = old_sd[f"{consumer}.weight"]
        new_sd[f"{consumer}.weight"] = W2[:, mapping] / counts[mapping][None, :]
        new_sd[f"{consumer}.bias"] = old_sd[f"{consumer}.bias"].clone()
        new.load_state_dict(new_sd)
        return new, adl.validate(new_spec, self.known_ops()), {"couche": ".".join(map(str, i)), "avant": d, "après": d2, "neurones": d2 - d}

    def deepen(self, model, spec):
        """Ajoute un bloc résiduel juste avant la sortie. Il part de zéro : la réponse du réseau ne change pas."""
        d, k = adl.validate(spec, self.known_ops())["_forme_finale"], len(spec["couches"])
        new_spec = copy.deepcopy(spec)
        new_spec["couches"].append({"op": "résiduel", "corps": [{"op": "dense", "dim": d}, {"op": "activation", "f": "relu"}, {"op": "dense", "dim": d, "init": "zéro"}]})
        new_spec["nom"] = grown_name(spec, "+profond")
        new = adl.compile(new_spec, self.known_ops())
        new_sd = new.state_dict()
        new_sd.update({key: v.clone() for key, v in model.state_dict().items()})
        new.load_state_dict(new_sd)
        return new, adl.validate(new_spec, self.known_ops()), {"position": k, "dim": d, "neurones": 2 * d}

    def link(self, model, spec, donor):
        """Relie un autre réseau : sa copie lit le même texte, et de nouveaux neurones apprennent à se servir de ce qu'elle y voit.

        La copie s'adapte avec le reste. L'original n'est jamais modifié, et le supprimer plus tard ne casse rien.
        La liaison part de zéro : la réponse ne change pas avant l'entraînement."""
        other, theirs, row = self.load(donor)
        d, own, length = adl.validate(spec, self.known_ops())["_forme_finale"], theirs["entrée"]["longueur"], spec["entrée"]["longueur"]
        width = max(32, d // 4)
        new_spec, k = copy.deepcopy(spec), len(spec["couches"])
        new_spec["couches"].append({"op": "résiduel", "corps": [
            {"op": "liaison", "domaine": row["domain"], "réseau": row["id"], "longueur": own, "fenêtres": adl.windows(length, own), "couches": copy.deepcopy(theirs["couches"])},
            {"op": "dense", "dim": width}, {"op": "activation", "f": "gelu"}, {"op": "dense", "dim": d, "init": "zéro"}]})
        new_spec["nom"] = grown_name(spec, "+relié")
        new_spec = adl.validate(new_spec, self.known_ops())
        new = adl.compile(new_spec, self.known_ops())
        sd = new.state_dict()
        sd.update({key: v.clone() for key, v in model.state_dict().items()})
        sd.update({f"body.{k}.body.0.{key}": v.clone() for key, v in other.state_dict().items() if key.startswith("body.")})
        new.load_state_dict(sd)
        return new, new_spec, {"position": k, "relié_à": row["domain"], "réseau": row["id"], "neurones": width + d}

    def prune(self, model, spec, keep_ratio=0.6):
        import torch
        cands = self._top_dense(spec)
        if not cands:
            raise ValueError("Aucune couche dense à élaguer.")
        i, j = max(cands, key=lambda c: self._layer(spec, c[0])["dim"])        # la plus large : c'est là qu'il y a du superflu
        sd = model.state_dict()
        layer, consumer = self._key(i), self._key(j)
        W1, W2 = sd[f"{layer}.weight"], sd[f"{consumer}.weight"]
        d = W1.shape[0]
        k = max(1, int(round(d * keep_ratio)))
        if k == d:
            raise ValueError("Couche déjà réduite au minimum.")
        importance = W1.norm(dim=1) * W2.norm(dim=0)
        keep = torch.topk(importance, k).indices.sort().values
        new_spec = copy.deepcopy(spec)
        self._layer(new_spec, i)["dim"] = k
        new_spec["nom"] = grown_name(spec, f"+élagué{k}")
        new = adl.compile(new_spec, self.known_ops())
        nsd = new.state_dict()
        for key in nsd:
            if key in sd and sd[key].shape == nsd[key].shape:
                nsd[key] = sd[key].clone()
        nsd[f"{layer}.weight"] = W1[keep].clone()
        nsd[f"{layer}.bias"] = sd[f"{layer}.bias"][keep].clone()
        nsd[f"{consumer}.weight"] = W2[:, keep].clone()
        new.load_state_dict(nsd)
        return new, adl.validate(new_spec, self.known_ops()), {"couche": ".".join(map(str, i)), "avant": d, "après": k, "neurones": k - d}

    def grow(self, task_name, how="élargir", steps=300, seed=1, donor=None):
        """Croissance d'un réseau actif ; gardée seulement si le bénéfice est mesuré sans régression. ``donor`` : le réseau à relier."""
        import torch
        cur = self.active(task_name)
        if not cur:
            raise ValueError("Aucun réseau actif pour cette tâche : l'usine doit d'abord en créer un.")
        task = tasks_data.get(task_name)
        model, spec, row = self.load(cur["id"])
        before = json.loads(row["metrics"])
        fn = {"élargir": self.widen, "approfondir": self.deepen, "relier": self.link, "élaguer": self.prune}[how]
        if how == "relier" and donor is None:
            raise ValueError("Aucun réseau à relier.")
        new, new_spec, detail = fn(model, spec, donor) if how == "relier" else fn(model, spec)
        x, _ = tensors(task["valid"][:256])
        with torch.no_grad():
            model.eval()
            new.eval()
            drift = float((model(x) - new(x)).abs().max())
            new.train()
        start = copy.deepcopy(new)          # le même départ pour les essais de confirmation
        new, new_spec, m = self.train(new_spec, task, seed=seed, steps=steps, model=new)
        m["test_scellé"] = exact_accuracy(new, task["sealed"])
        m["écart_fonction_après_transformation"] = round(drift, 6)
        m["avant"] = before.get("test_scellé")
        m["neurones_ajoutés"] = detail["neurones"]
        if how == "relier":
            m["relié_à"] = detail["relié_à"]
        best = max(before.get("meilleur") or 0, before.get("test_scellé", 0))
        m["meilleur"] = max(best, m["test_scellé"])
        if how == "élaguer":        # la perte tolérée se compte depuis le meilleur score atteint : elle ne s'additionne pas d'un élagage à l'autre
            ok = m["test_scellé"] >= best - 0.01 and m["paramètres"] < before["paramètres"]
        else:
            ok = m["test_scellé"] >= before.get("test_scellé", 0) and (m["validation"] > before["validation"] or m["test_scellé"] > before.get("test_scellé", 0))
        tries = ""
        if ok and how != "élaguer":     # v0.87.0 : un coup de chance ne suffit plus. Le même agrandissement est réentraîné deux fois, autrement.
            good = 1
            for n in range(1, CONFIRM):
                twin, _, again = self.train(new_spec, task, seed=seed + 7919 * n, steps=steps, model=copy.deepcopy(start))
                good += exact_accuracy(twin, task["sealed"]) >= before.get("test_scellé", 0) and again["validation"] >= before["validation"]
            m["confirmation"], ok = [good, CONFIRM], good * 2 > CONFIRM
            tries = f" Confirmation : {good} entraînements sur {CONFIRM} font au moins aussi bien qu'avant."
        nid = self.save(new, new_spec, task_name, m, f"croissance : {how}", cur["id"])
        if ok:
            r = self.activate(nid, f"{how} validé", expected_active=cur["id"])
            ok = r["state"] == "actif"
            verdict = "validé" if ok else "gardé sans activation"
        else:
            self.store.execute("UPDATE networks SET state='rejeté' WHERE id=?", (nid,))
            verdict = "rejeté (progrès non confirmé)" if tries else "rejeté (pas de bénéfice mesuré)"
        with_whom = f" au réseau « {tasks_data.get(detail['relié_à'])['titre']} »" if how == "relier" else ""
        self.store.experiment("dnge", f"Croissance « {how} » du réseau {row['name']}{with_whom}", f"{how.capitalize()} le réseau améliore la tâche « {task['titre']} ».",
                              f"{how} {detail} ; écart de fonction juste après la transformation : {drift:.2e}.",
                              {"avant": {k: before.get(k) for k in ("validation", "test_scellé", "paramètres")},
                               "après": {k: m.get(k) for k in ("validation", "test_scellé", "paramètres")}}, verdict,
                              {"durée_s": m["durée_s"]},
                              f"J'ai {dict(élargir='élargi', approfondir='approfondi', relier='relié', élaguer='élagué')[how]} le réseau{with_whom} ({detail}). "
                              f"Juste après la transformation, sa réponse a changé d'au plus {drift:.1e} (la croissance conserve ce qu'il savait). "
                              f"Après ré-entraînement : validation {before['validation']:.0%} → {m['validation']:.0%}, test scellé "
                              f"{before.get('test_scellé', 0):.0%} → {m['test_scellé']:.0%}, paramètres {before['paramètres']} → {m['paramètres']}.{tries} Verdict : {verdict}.")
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
               "actifs": active, "historique": nets[:200]}
        if capacity:
            out["capacité"] = capacity
            out["agrandissement_possible"] = capacity.get("trainable_params", 0) > act * 4
        return out
