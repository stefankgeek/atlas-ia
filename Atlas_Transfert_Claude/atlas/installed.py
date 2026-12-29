"""Page « Mes IA installées » (v0.22.0) : modèles présents sur le disque, celui qui est en mémoire, et leur suppression.

Deux noms peuvent utiliser le même fichier de poids : « atlas-dense:8b » est créé à partir de « qwen3:8b ». En supprimer un seul
ne libère alors aucune place. Atlas le lit dans la fiche du modèle (/api/show) et propose de supprimer les deux.
Les IA du second moteur (llama.cpp, v0.29.0) y sont aussi. Les poids d'entraînement et les versions entraînées ne sont jamais touchés."""
import contextlib
import json
import re
import time

from . import interface, model_learning
from .gpu import placement
from .llamacpp import MINE, PREFIX, is_llama
from .model_catalog import disk_free, local_rows, ollama_folder
from .ollama import OllamaError, request
from .resources import CATALOG, EXTRA
from .setup_auto import forget_installed
from .brain_config import BRAINS
from .uncensored import MODELS as UNCENSORED, is_uncensored

WEIGHTS = re.compile(r"^FROM\s+\S.*?sha256[-:]([0-9a-f]{64})\s*$", re.M | re.I)
BASES = {b["alias"]: b["ollama"] for b in BRAINS.values()}


class Installed:
    def __init__(self, state):
        self.state, self.engine = state, state.engine
        self.details = {}                       # (nom, empreinte) : (fichier de poids, capacités)

    # ------------------------------------------------------------------ lecture
    def _detail(self, item):
        key = (item["name"], item.get("digest", ""))
        if item.get("atlas_llama"):
            return "", self.engine.capabilities(item["name"]), ""
        if key not in self.details:
            try:
                with request("/api/show", {"model": item["name"]}, timeout=10) as r:
                    data = json.load(r)
            except (OllamaError, OSError, ValueError):
                return "", [], ""               # nouvel essai à la prochaine lecture
            found = WEIGHTS.search(str(data.get("modelfile", "")))
            self.details[key] = (found[1].lower() if found else "", [str(c) for c in data.get("capabilities") or []], str(data.get("modelfile") or ""))
        return self.details[key]

    def _loaded(self):
        second = self.engine.llama
        mine = {second.name: "second moteur"} if second and second.alive() else {}
        if not self.engine.ready():
            return mine
        try:
            with request("/api/ps", timeout=3) as r:
                return {**mine, **{m["name"]: m["text"] for m in placement(json.load(r))}}
        except (OllamaError, OSError, ValueError):
            return mine

    def _label(self, name):
        if name in CATALOG:
            return CATALOG[name]["label"]
        if name in EXTRA:
            return ("Sans refus • " if is_uncensored(name) else "") + EXTRA[name]["label"]
        if name.startswith(PREFIX + MINE + "/"):
            return "Fichier ajouté par toi"
        if is_uncensored(name):
            return "Sans refus • " + UNCENSORED[name]["label"] if name in UNCENSORED else "Sans refus"
        return "Modèle Atlas" if name in BASES else "Hugging Face" if name.startswith(("hf.co/", PREFIX)) else "Ajoutée hors du catalogue"

    def _uses(self, name):
        """Réglages qui citent cette IA : ils reviendront au choix habituel."""
        uses = [f"projet « {p['name']} »" for p in self.state.projects.list() if (p.get("settings") or {}).get("model") == name]
        embed = self.state.skill_select.config.get("embed_model") or ""
        if embed and name in (embed, embed + ":latest"):
            uses.append("choix des skills par le sens")
        return uses

    def _files(self, name):
        """Fichiers sous leur vrai nom. Le second moteur utilise directement les fichiers publiés."""
        if not is_llama(name):
            return self.state.originals.files(name)
        return [{"path": p, "gb": 0, "linked": True} for p in self.engine.llama.paths(name)]

    def model_learning(self, item, hw, detail=None):
        d = self._detail(item) if detail is None else detail
        return model_learning.installed(item["name"], d[2], d[1], bool(item.get("atlas_llama")), hw, self.state.evolution.root)

    def rows(self, include_learning=False):
        items = self.engine.installed_all()
        loaded = self._loaded() if items else {}
        details = {m["name"]: self._detail(m) for m in items}
        tests = self.engine.tests()

        def same(a, b):
            if details[a][0] and details[b][0]:
                return details[a][0] == details[b][0]
            return BASES.get(a) == b or BASES.get(b) == a
        rows = [{"name": n, "label": self._label(n), "gb": round(float(m.get("disk") or m.get("size", 0) or 0) / 1e9, 1), "second": is_llama(n), "mine": not n.startswith(PREFIX + MINE + "/"), "loaded": loaded.get(n, ""),
                 "uncensored": is_uncensored(n), "chat": "embedding" not in details[n][1], "uses": self._uses(n), "test": tests.get(n), "original": self._files(n),
                 "shares": [o for o in details if o != n and same(n, o)]} for m in items for n in [m["name"]]]
        if include_learning:
            hw = self.engine.refresh_hardware()
            for row, item in zip(rows, items):
                row["learning"] = self.model_learning(item, hw, details[item["name"]])
        return sorted(rows, key=lambda r: (-r["gb"], r["name"]))

    def status(self):
        rows = self.rows(include_learning=True)
        names = {r["name"] for r in rows}
        free = disk_free(ollama_folder())
        ready = self.engine.ready()
        # Un fichier partagé par deux noms n'est compté qu'une fois.
        total = sum(r["gb"] for r in rows if not any(o < r["name"] for o in r["shares"]))
        others = [r for r in local_rows(self.engine.refresh_hardware(), names, free) if not r["installed"]] if ready else []
        return {"ready": ready, "message": "" if ready else self.engine.status_message or "Le moteur local n'est pas démarré.",
                "models": rows, "default": interface.load(self.state.path)["default_model"], "total_gb": round(total, 1), "disk_free": free, "download": dict(self.engine.download),
                "second": self.engine.llama.view() if self.engine.llama else None, "available": sorted((r for r in others if r["fit"] and r["disk_ok"]), key=lambda r: (-r["rank"], r["gb"]))}

    def test(self, name):
        """Bouton « Tester » : une vraie question à cette IA."""
        with self._busy(name):
            return {"name": name, **self.engine.probe(name)}

    @contextlib.contextmanager
    def _busy(self, name):
        """Réserve le moteur pour cette IA, après avoir vérifié qu'elle est là et que rien d'autre ne travaille."""
        if self.state.evolution.running:
            raise ValueError("Entraînement en cours : attends la fin.")
        if self.engine.download["active"]:
            raise ValueError("Un téléchargement est en cours : attends la fin.")
        if not is_llama(name):
            self.engine.ensure()
        if name not in {m["name"] for m in self.engine.installed_all()}:
            raise ValueError("Cette IA n'est plus installée.")
        if not self.state.share.claim():
            raise ValueError("Atlas travaille avec une IA en ce moment : attends la fin ou arrête-le, puis réessaie.")
        try:
            self.engine.cancel_event.clear()
            yield
        finally:
            self.state.chat_lock.release()

    # ------------------------------------------------------------------ v0.30.0 : démarrer, arrêter, choisir, comparer
    def load(self, name):
        with self._busy(name):
            self.engine.warm(name)
        return {"name": name, "loaded": self._loaded().get(name, "")}

    def unload(self, name):
        with self._busy(name):
            if is_llama(name):
                if self.engine.llama.name == name:
                    self.engine.llama.stop()
            else:
                self._unload(name)
        return {"name": name}

    def set_default(self, name):
        """IA utilisée quand le chat est sur « Automatique ». Vide : Atlas choisit selon le matériel."""
        if name:
            if is_uncensored(name):
                raise ValueError("Une IA sans refus n'est jamais choisie d'office : elle sert aux niveaux « Non censuré » et « Extrême ».")
            if name not in {m["name"] for m in self.engine.installed_all()}:
                raise ValueError("Cette IA n'est plus installée.")
        return interface.save(self.state.path, {"default_model": name})

    def ask(self, name, question):
        """Une question à une IA précise, sans l'ajouter aux conversations : sert à comparer."""
        question = " ".join(str(question or "").split())
        if not 2 <= len(question) <= 2000:
            raise ValueError("Écris une question de 2 à 2 000 caractères.")
        with self._busy(name):
            answer = self.engine.chat(name, [{"role": "user", "content": question}], num_ctx=4096, num_predict=500)
            m = self.engine.last_metrics
        return {"name": name, "answer": answer, "speed": m.get("tokens_per_sec"), "seconds": round(float(m.get("total_sec") or 0) - float(m.get("load_sec") or 0), 1)}

    # ------------------------------------------------------------------ suppression
    def _unload(self, name):
        """Libère le fichier : Windows refuse d'effacer un modèle encore ouvert."""
        if name not in self._loaded():
            return
        with request("/api/generate", {"model": name, "keep_alive": 0, "stream": False}, timeout=30):
            pass
        end = time.monotonic() + 10
        while name in self._loaded() and time.monotonic() < end:
            time.sleep(0.25)

    def delete(self, data):
        """Supprime une IA et, si demandé, celles qui utilisent le même fichier. L'interface a déjà posé la question."""
        if data.get("confirm") is not True:
            raise ValueError("Confirme la suppression.")
        if self.state.evolution.running:
            raise ValueError("Entraînement en cours : attends la fin avant de supprimer une IA.")
        if not self.state.share.claim():
            raise ValueError("Atlas travaille avec une IA en ce moment : attends la fin ou arrête-le, puis réessaie.")
        try:
            with self.engine.lock:              # aucun téléchargement ne peut commencer pendant la suppression
                if self.engine.download["active"]:
                    raise ValueError("Un téléchargement est en cours : attends la fin avant de supprimer une IA.")
                return self._delete(str(data.get("name", "")), data.get("also") or [], data.get("original") is True)
        finally:
            self.state.chat_lock.release()

    def _delete(self, name, also, original=False):
        rows = {r["name"]: r for r in self.rows()}
        if name not in rows:
            raise ValueError("Cette IA n'est plus installée, ou le moteur local est arrêté.")
        if not isinstance(also, list) or any(n not in rows[name]["shares"] for n in also):
            raise ValueError("Seules les IA qui utilisent le même fichier peuvent être supprimées ensemble.")
        names = list(dict.fromkeys([name, *also]))
        done = []
        for n in names:
            if is_llama(n):
                mine = self.engine.llama.config()["models"][n]["mine"]
                self.engine.llama.delete(n)
                forget_installed(self.state.path, "modeles", n)
                return {"deleted": names, "freed_gb": rows[n]["gb"] if mine else 0}
            try:
                self._unload(n)
                with request("/api/delete", {"model": n, "name": n}, timeout=60, method="DELETE"):
                    pass
            except OllamaError as exc:
                raise OllamaError((f"{', '.join(done)} : supprimé. " if done else "") + f"{n} n'a pas pu être supprimé. {exc}") from exc
            done.append(n)
            forget_installed(self.state.path, "modeles", n)
            self.state.originals.forget(n, delete=original)
            self.details = {k: v for k, v in self.details.items() if k[0] != n}
            self.engine.arch_cache.pop(n, None)
            self.engine.__dict__.get("_caps", {}).pop(n, None)
        left = {m["name"] for m in self.engine.installed_ollama()} & set(names)
        if left:
            raise OllamaError(f"Le moteur indique encore : {', '.join(sorted(left))}. Redémarre-le dans « Diagnostics & modèles », puis réessaie.")
        # Un fichier d'origine gardé sur le même disque est le même fichier : il occupe toujours la place.
        kept = not original and any(f["linked"] for n in names for f in rows[n]["original"])
        return {"deleted": names, "freed_gb": 0 if kept or set(rows[name]["shares"]) - set(names) else rows[name]["gb"]}
