"""v0.10.0 : entraînement LoRA délégué à une machine connectée (nœud Atlas de confiance).

Le PC maître envoie uniquement des DONNÉES (paires question/réponse issues de sa mémoire), le nom de la base
et le nombre d'étapes. Le nœud n'exécute aucun code reçu : il lance son propre moteur neuronal local
(`atlas.neural_runtime train`) sur son propre checkpoint, puis renvoie l'adaptateur LoRA et le rapport
d'évaluation. Le maître refait ses contrôles avant d'activer quoi que ce soit.

Opt-in explicite : le nœud doit être lancé avec `--allow-training`. Le canal reste celui du nœud
(HTTPS à empreinte épinglée + identifiant + secret). La copie des données est supprimée dès la fin du
cycle ; le dossier du cycle est effacé après récupération par le maître.
"""
import base64
import json
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

from .brain_config import BRAINS, base_revision, cpu_training_profile, free_disk, prepared_base, training_profile
from .experience import MIN_TRAIN, MIN_VALID, valid_pair
from .worker import secure_write

GGUF = "gguf"           # v0.63.0 : la base est l'IA d'Ollama elle-même, reconnue par l'empreinte de son fichier
JOB = re.compile(r"[a-f0-9]{32}")
DIGEST = re.compile(r"[a-f0-9]{64}")
MAX_BODY = 8 * 1024 * 1024
ADAPTER_FILES = ("adapter_model.safetensors", "adapter_config.json")
MAX_ADAPTER = 64 * 1024 * 1024


def device_for(hw, key, root):
    """Carte compatible d'abord, sinon processeur pour les petits modèles ; None si rien ne convient."""
    gpu = training_profile(hw, key, free_disk(root), total=True)
    if gpu["eligible"]:
        return {"device": "gpu", "gpu_index": gpu["gpu_index"], "label": gpu.get("gpu_name") or "carte graphique",
                "backend": gpu["backend"]}
    cpu = cpu_training_profile(hw, key, free_disk(root))
    if cpu["eligible"]:
        return {"device": "cpu", "gpu_index": -1, "label": cpu["gpu_name"], "backend": "cpu",
                "estimated_minutes": cpu["estimated_minutes"]}
    return None


def validate_job(data):
    if not isinstance(data, dict):
        raise ValueError("Objet attendu.")
    job = str(data.get("job", ""))
    if not JOB.fullmatch(job):
        raise ValueError("Identifiant de cycle invalide.")
    key = data.get("base")
    if key not in BRAINS and key != GGUF or key == GGUF and not DIGEST.fullmatch(str(data.get("base_revision", ""))):
        raise ValueError("Base inconnue.")
    steps = int(data.get("steps", 40))
    if not 10 <= steps <= 200:
        raise ValueError("Nombre d'étapes invalide.")
    if not DIGEST.fullmatch(str(data.get("digest", ""))):
        raise ValueError("Empreinte du jeu invalide.")
    rows = {}
    for split, limit in (("train", 256), ("valid", 64)):
        values = data.get(split)
        if not isinstance(values, list) or len(values) > limit:
            raise ValueError("Jeu de données invalide.")
        rows[split] = []
        for r in values:
            if not isinstance(r, dict):
                raise ValueError("Exemple invalide.")
            q, a = valid_pair(r.get("question", ""), r.get("answer", ""))
            rows[split].append({"question": q, "answer": a})
    if len(rows["train"]) < MIN_TRAIN or len(rows["valid"]) < MIN_VALID:
        raise ValueError(f"Au moins {MIN_TRAIN} exemples d'entraînement et {MIN_VALID} de validation.")
    return {"job": job, "base": key, "base_revision": str(data.get("base_revision", "")), "steps": steps,
            "digest": data["digest"], **rows}


def slices(hw):
    """{empreinte: {"name", "path", "label"}} : les IA installées ici que ce PC peut entraîner morceau par morceau, avec sa mémoire libre actuelle."""
    from . import greffe, morceaux
    rows, free = {}, float(hw.get("ram_free", 0) or 0)
    card = max((g for g in hw.get("gpu", [])), key=lambda g: float(g.get("free", 0) or 0), default=None)
    try:
        names = sorted(n for n in greffe.names() if ":rev-" not in n)
    except Exception:
        return {}
    for name in names:
        try:
            origin = greffe.source(name)
            if not origin or not origin["digest"] or origin["digest"] in rows:
                continue
            reason, shape = greffe.facts(origin["path"])
            if reason or free and free < morceaux.need_gb(shape, 1, 2) / .75:
                continue
            rows[origin["digest"]] = {"name": name, "path": origin["path"], "label": card["name"] if card and float(card.get("free", 0) or 0) * .75 > morceaux.need_gb(shape, 1, 2) else "processeur, lent"}
        except Exception:
            continue                                # une IA illisible n'empêche pas de proposer les autres
    return rows


class TrainingNode:
    def __init__(self, root, python=None, project=None, env=None, hardware=None):
        from .brain import PROJECT, neural_python, offline_env
        from .resources import hardware as hw
        self.root = Path(root)
        self.jobs = self.root / "remote_jobs"
        self.python = python or neural_python
        self.project = project or PROJECT
        self.env = env or offline_env
        self.hardware = hardware or hw
        self.lock = threading.Lock()
        self.proc = None
        self.cancelled = False
        self.state = {"job": None, "state": "idle", "message": "Prêt à entraîner pour le PC maître."}

    def busy(self):
        return self.state["state"] in ("queued", "running")

    def _log_tail(self):
        job = self.state.get("job")
        if not job:
            return ""
        p = self.jobs / job / "training.log"
        try:
            with p.open("rb") as f:
                f.seek(max(0, p.stat().st_size - 600))
                lines = f.read().decode("utf-8", "replace").strip().splitlines()
                return lines[-1][:200] if lines else ""
        except OSError:
            return ""

    def status(self):
        hw = self.hardware()
        prepared = {k: base_revision(self.root, k) for k in BRAINS if prepared_base(self.root, k)}
        devices = {}
        for k in prepared:
            d = device_for(hw, k, self.root)
            devices[k] = d or {"device": None}
        found = {} if self.busy() else slices(hw)
        with self.lock:
            return {"enabled": True, "slices": {d: {"name": v["name"], "label": v["label"]} for d, v in found.items()}, "runtime": Path(self.python()).is_file(), "prepared": prepared, "devices": devices,
                    **self.state, "progress": self._log_tail()}

    def start(self, data):
        spec = validate_job(data)
        key = spec["base"]
        if not Path(self.python()).is_file():
            raise ValueError("Environnement neuronal absent sur ce nœud.")
        found = slices(self.hardware()).get(spec["base_revision"]) if key == GGUF else None
        if key == GGUF:
            if not found:
                raise ValueError("Ce nœud n'a pas la même IA que le PC maître, ou pas assez de mémoire libre.")
        elif not prepared_base(self.root, key) or base_revision(self.root, key) != spec["base_revision"]:
            raise ValueError("Ce nœud n'a pas le même checkpoint préparé que le PC maître.")
        device = {"device": "auto", "label": found["label"]} if found else device_for(self.hardware(), key, self.root)
        if not device:
            raise ValueError("Ce nœud n'a ni carte compatible ni assez de RAM pour cette base.")
        with self.lock:
            if self.busy():
                raise ValueError("Nœud déjà en cours d'entraînement.")
            folder = self.jobs / spec["job"]
            if folder.exists():
                shutil.rmtree(folder, ignore_errors=True)
            folder.mkdir(parents=True)
            from .brain_config import CPU_MAX_LENGTH
            if found:
                import os
                from .brain_config import IDENTITY
                run = {"gguf": found["path"], "job": str(folder), "base": key, "base_revision": spec["base_revision"], "train": spec["train"], "valid": spec["valid"], "digest": spec["digest"], "system": IDENTITY,
                       "steps": spec["steps"], "max_length": 768, "hours": 3, "calm": True, "threads": max(1, (os.cpu_count() or 2) // 2), "seed": 734}
            else:
                run = {"root": str(self.root), "job": str(folder), "base": key, "base_revision": spec["base_revision"],
                   "parent": None, "parent_adapter": None, "gpu_index": device["gpu_index"],
                   "device": "cpu" if device["device"] == "cpu" else "gpu",
                   "train": spec["train"], "valid": spec["valid"], "digest": spec["digest"], "steps": spec["steps"],
                   "max_length": CPU_MAX_LENGTH if device["device"] == "cpu" else (1024 if BRAINS[key]["train_vram"] <= 12 else 1536),
                   "seed": 734}
            specfile = folder / "training_spec.json"
            secure_write(specfile, json.dumps(run, ensure_ascii=False).encode())
            self.cancelled = False
            self.state = {"job": spec["job"], "state": "running", "device": device["label"], "started": time.time(),
                          "message": "Entraînement LoRA sur " + device["label"] + "."}
            log = (folder / "training.log").open("wb")
            self.proc = subprocess.Popen([str(self.python()), "-m", "atlas.morceaux" if found else "atlas.neural_runtime", "train", "--spec", str(specfile)],
                                         cwd=self.project, stdout=log, stderr=log, env=self.env(),
                                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            threading.Thread(target=self._wait, args=(self.proc, log, folder), daemon=True).start()
        return self.status()

    def _wait(self, proc, log, folder):
        code = proc.wait()
        log.close()
        (folder / "training_spec.json").unlink(missing_ok=True)   # données de mémoire : pas de copie durable
        with self.lock:
            if self.cancelled:
                self.state.update(state="cancelled", message="Cycle annulé par le PC maître.")
            elif code == 0 and all((folder / "adapter" / f).is_file() for f in ADAPTER_FILES) and (folder / "neural_report.json").is_file():
                self.state.update(state="done", message="Adaptateur prêt à être récupéré.")
            else:
                self.state.update(state="error", message="Le moteur neuronal du nœud a échoué : " + self._log_tail())
            self.proc = None

    def cancel(self):
        with self.lock:
            self.cancelled = True
            if self.proc and self.proc.poll() is None:
                self.proc.terminate()
        return {"ok": True}

    def result(self, data):
        job = str((data or {}).get("job", ""))
        with self.lock:
            if not JOB.fullmatch(job) or self.state.get("job") != job or self.state["state"] != "done":
                raise ValueError("Aucun résultat pour ce cycle.")
        folder = self.jobs / job
        files = {}
        for name in ADAPTER_FILES:
            p = folder / "adapter" / name
            if p.stat().st_size > MAX_ADAPTER:
                raise ValueError("Adaptateur trop volumineux.")
            files[name] = base64.b64encode(p.read_bytes()).decode("ascii")
        report = json.loads((folder / "neural_report.json").read_text(encoding="utf-8"))
        return {"job": job, "report": report, "adapter": files, "log": self._log_tail()}

    def cleanup(self, data):
        job = str((data or {}).get("job", ""))
        if not JOB.fullmatch(job):
            raise ValueError("Identifiant de cycle invalide.")
        with self.lock:
            if self.state.get("job") == job and self.busy():
                raise ValueError("Cycle en cours.")
            shutil.rmtree(self.jobs / job, ignore_errors=True)
            if self.state.get("job") == job:
                self.state = {"job": None, "state": "idle", "message": "Prêt à entraîner pour le PC maître."}
        return {"ok": True}
