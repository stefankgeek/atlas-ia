"""Guide « Premiers pas » (v0.18.0) : six étapes pour prendre Atlas en main, de l'IA du PC à la première séance du Professeur.

Le guide ne fait rien de lui-même : chaque action part d'un bouton et passe par les mêmes fonctions que les écrans habituels.
L'état des étapes est lu dans Atlas. Seules les étapes passées ou déjà réussies, et le choix de masquer le guide, sont enregistrés."""
import json
import threading
from pathlib import Path

from .explorer import topic_text
from .model_catalog import disk_free, local_rows, ollama_folder, select
from .online import find_secret
from .worker import secure_write

STEPS = ("modele", "niveau", "enligne", "objectif", "examen", "professeur")
HOST = "ovh"                                    # gratuit, sans compte ni clé
LEARNED = ("deja_su", "apprise", "examen", "a_trancher")
DEFAULT = {"hidden": False, "skipped": [], "reached": []}


def clean(data):
    if not isinstance(data, dict):
        return json.loads(json.dumps(DEFAULT))
    rows = {k: data.get(k) if isinstance(data.get(k), list) else [] for k in ("skipped", "reached")}
    return {"hidden": data.get("hidden") is True, **{k: [s for s in STEPS if s in v] for k, v in rows.items()}}


class Guide:
    def __init__(self, path, state):
        self.path, self.state = Path(path) / "guide.json", state
        self.lock = threading.RLock()
        try:
            self.config = clean(json.loads(self.path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            self.config = clean(None)

    def _save(self, **changes):
        with self.lock:
            new = clean({**self.config, **changes})
            if new != self.config:
                secure_write(self.path, json.dumps(new, ensure_ascii=False, indent=2).encode())
                self.config = new

    def _reach(self, step):
        with self.lock:
            self._save(reached=self.config["reached"] + [step])

    # ------------------------------------------------------------------ état des étapes
    def _model(self, s):
        engine = self.state.engine
        row = None
        if s["connected"] and not s["models"]:
            row = select(local_rows(engine.refresh_hardware(), set(), disk_free(ollama_folder())), "general")
        job = self.state.setup.status()["job"]
        return {"done": bool(s["models"]), "connected": s["connected"], "message": s["message"], "name": s["auto"].get("model", ""),
                "suggested": {"id": row["id"], "gb": row["gb"]} if row else None, "download": s["download"],
                "repair": job["text"] if job["active"] else ""}

    def _level(self, s):
        """Niveaux du chat (v0.22.0). Le niveau actif vit dans l'interface : il revient à « Normal » à chaque ouverture."""
        view = self.state.uncensored_view(s["models"])
        return {"done": "niveau" in self.config["reached"], "connected": s["connected"], "model": view["model"], "recommended": view["recommended"], "stronger": view["stronger"],
                "download": s["download"]}

    def _online(self):
        o = self.state.online
        if o.config["enabled"] and "enligne" not in self.config["reached"] and any(x["source"] == "chat" for x in self.state.lessons.list()["items"]):
            self._reach("enligne")              # une IA en ligne a déjà répondu dans le chat
        return {"done": "enligne" in self.config["reached"], "enabled": o.config["enabled"]}

    def _objective(self):
        goals = self.state.teacher.wanted()     # objectifs non atteints et sujets du Professeur, si la direction est appliquée
        return {"done": bool(goals), "goals": goals[:3]}

    def _exam(self):
        ex = self.state.exam
        runs = ex.runs(5)
        last = next((r for r in runs if r["state"] == "termine"), None)
        if last:
            self._reach("examen")
        failed = runs[0] if runs and runs[0]["state"] in ("echec", "interrompu") else None
        return {"done": "examen" in self.config["reached"], "running": ex.running, "message": ex.message, "questions": len(ex.paper()),
                "good": last["good"] if last else 0, "asked": last["asked"] if last else 0, "why": failed["why"] if failed else ""}

    def _teacher(self):
        t = self.state.teacher
        rows = [r for r in t.items(40) if r["created"] >= t.last_run] if t.last_run else []
        counts = {k: sum(r["state"] == k for r in rows) for k in LEARNED}
        if any(counts.values()):
            self._reach("professeur")
        failed = next((r["why"] for r in rows if r["state"] == "echec" and r["why"]), "")
        return {"done": "professeur" in self.config["reached"], "running": t.running, "message": t.message, "obstacle": t.obstacle(),
                "local": t.config["local_only"], "counts": counts, "why": failed}

    def status(self):
        engine = self.state.engine.status()
        found = {"modele": self._model(engine), "niveau": self._level(engine), "enligne": self._online(), "objectif": self._objective(), "examen": self._exam(),
                 "professeur": self._teacher()}
        skipped = self.config["skipped"]
        steps = [{"id": k, **found[k], "skipped": k in skipped and not found[k]["done"]} for k in STEPS]
        return {"steps": steps, "done": sum(s["done"] for s in steps), "hidden": self.config["hidden"],
                "finished": all(s["done"] or s["skipped"] for s in steps)}

    # ------------------------------------------------------------------ actions
    def update(self, data):
        with self.lock:
            changes = {"hidden": data["hidden"] is True} if "hidden" in data else {}
            if "skip" in data:
                if data["skip"] not in STEPS:
                    raise ValueError("Étape inconnue.")
                changes["skipped"] = self.config["skipped"] + [data["skip"]]
            if data.get("choice") == "niveau":
                changes["reached"] = self.config["reached"] + ["niveau"]      # niveau choisi, « Normal » compris
            self._save(**changes)
        return self.status()

    def online_works(self):
        """Appelé aussi quand l'essai est lancé depuis « IA en ligne »."""
        if self.state.online.config["enabled"]:
            self._reach("enligne")

    def try_online(self):
        """Essaie l'hébergeur sans compte, puis autorise les IA en ligne. Si l'essai rate, l'autorisation ne change pas."""
        if self.state.evolutive.mode == "strict":
            raise ValueError("Mode indépendance stricte : les IA en ligne sont coupées.")
        tested = self.state.online.test(HOST)["tested"]
        self.state.online.configure({"enabled": True})
        self.online_works()
        return {**self.status(), "tested": tested}

    def add_objective(self, text):
        text = " ".join(str(text).split())
        if len(text) < 3:
            raise ValueError("Écris ton objectif en quelques mots.")
        if not topic_text(text) or find_secret(text):
            raise ValueError("Ce texte ressemble à une donnée personnelle (adresse e-mail, mot de passe…). Écris ton objectif sans elle.")
        direction = self.state.direction
        data = direction.get()
        known = next((o for o in data["objectives"] if o["text"] == text), None)
        if known is None:
            data["objectives"].append({"text": text, "state": "a_faire"})
        elif known["state"] == "atteint":
            known["state"] = "a_faire"
        direction.save({**data, "enabled": True})
        return self.status()
