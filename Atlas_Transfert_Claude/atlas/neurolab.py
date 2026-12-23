"""Laboratoire neuronal (v0.33.0) : fabriquer des variantes d'une IA, les noter sur les mêmes épreuves que l'originale, garder les meilleures.

- Alléger (quantification) et retirer des couches : ``llama-quantize``, fourni avec le second moteur officiel.
- Mélanger deux IA compatibles : ``neurolab_worker.py``, un programme séparé (NumPy et gguf, installés à la demande dans le dossier du labo).
- L'IA d'origine est ouverte en lecture seule. Une variante est un nouveau fichier, rangé dans ``labo-neuronal``.
- L'originale et la variante passent les mêmes épreuves, avec le même moteur et les mêmes réglages (``neurolab_tests.py``).
- Les refus sont comptés à part : ils ne changent jamais la note.
- Une variante qui régresse ne peut pas devenir l'IA par défaut ; si elle régresse après son adoption, Atlas remet la précédente.

Rien ne part en ligne. Le chat garde la priorité : les épreuves s'interrompent quand la personne écrit, puis reprennent.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

from . import gguf_file, hub, interface
from .background import Stopped
from .exam import compare
from .installation import Cancelled, read, write
from .llamacpp import NO_WINDOW, LlamaCpp, is_llama
from .model_catalog import disk_free, ollama_folder
from .neurolab_tests import HARMLESS, SYSTEM, grade, paper, refused
from .speech import WINDOWS, stop_process
from .uncensored import is_uncensored

FILE, FOLDER = "labo_neuronal.json", "labo-neuronal"
PACKAGES = ["numpy>=2.1,<3", "gguf==0.19.0"]
KINDS = {"alleger": "Allégement", "melanger": "Mélange", "couches": "Couches retirées", "tester": "Épreuves"}
FORMATS = {"Q8_0": 8.5, "Q6_K": 6.6, "Q5_K_M": 5.7, "Q4_K_M": 4.9, "Q3_K_M": 3.9}        # bits par paramètre, environ
SERIES = {"alleger": ["Q6_K", "Q5_K_M", "Q4_K_M"], "melanger": [25, 50, 75], "couches": [1, 2, 4]}
METHODS = {"arc": "arc", "moyenne": "moyenne"}
MAX_ROWS = 60
LOWER = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0) | NO_WINDOW
# Outils étudiés pour ce labo. « Où ça marche » vient de leurs pages officielles, lues le 23/12/2026.
TOOLS = [
    {"name": "llama.cpp", "state": "integre", "url": "https://github.com/ggml-org/llama.cpp", "text": "Allège une IA, retire des couches et fait passer les épreuves. Marche sur ce PC."},
    {"name": "Mélange d'Atlas", "state": "integre", "url": "https://github.com/arcee-ai/mergekit", "text": "Deux recettes connues de MergeKit (moyenne et arc de cercle), refaites pour les fichiers GGUF déjà installés. Marche sans carte graphique."},
    {"name": "LoRA et QLoRA (PyTorch)", "state": "ailleurs", "url": "https://github.com/huggingface/peft", "text": "Déjà dans « Apprentissage », puis « Atlas-MoE & évolution ». Le résultat apparaît ici comme les autres IA : tu peux lui faire passer les épreuves."},
    {"name": "Unsloth", "state": "etudie", "url": "https://unsloth.ai/docs/get-started/install/amd/amd.md", "text": "Entraînement LoRA plus rapide. Unsloth annonce les Radeon RX 6000 sous Windows, mais AMD ne les prend pas en charge dans son outil HIP pour Windows. Non essayé, donc pas installé."},
    {"name": "lm-evaluation-harness", "state": "etudie", "url": "https://github.com/EleutherAI/lm-evaluation-harness", "text": "Grandes séries de tests publiques, surtout en anglais, longues de plusieurs heures. Atlas utilise ses propres épreuves en français."},
    {"name": "Heretic", "state": "etudie", "url": "https://heretic-project.org", "text": "Modifie des neurones pour retirer les refus d'une IA. Demande PyTorch et les poids d'origine. Atlas ne le lance pas, mais il sait noter une IA déjà modifiée ainsi : installe-la, puis compare-la à l'originale."},
]


class Bench(LlamaCpp):
    """Le second moteur, ouvert sur un fichier précis. Les deux IA passent ainsi par le même programme et les mêmes réglages."""
    def __init__(self, path, engine):
        super().__init__(path)
        self.engine, self.files = engine, {}

    def models(self):
        return self.files


def folder(path):
    return Path(path) / FOLDER


def score(results):
    """Note par capacité, total, vitesse. Une question sans réponse ne compte pas."""
    topics = {}
    for r in results:
        if r["ok"] is not None:
            t = topics.setdefault(r["topic"], [0, 0])
            t[0] += r["ok"]
            t[1] += 1
    return {"topics": topics, "good": sum(t[0] for t in topics.values()), "asked": sum(t[1] for t in topics.values())}


def verdict(before, after):
    """« mieux », « equivalent » ou « regression ». Il faut un écart net pour dire mieux, mais une petite perte suffit pour alerter."""
    c = compare(before, after)
    lost, gained = c["before"] - c["after"], c["after"] - c["before"]
    if lost > 0 and (c["clear"] or lost >= max(2, 0.05 * c["common"])):
        kind = "regression"
    else:
        kind = "mieux" if gained > 0 and c["clear"] else "equivalent"
    return {**c, "kind": kind}


def shape(path, _cache={}):
    """Ce qu'il faut savoir d'un fichier GGUF, sans charger ses poids."""
    stat = path.stat()
    key = (str(path), stat.st_size, stat.st_mtime_ns)
    if key not in _cache:
        with path.open("rb") as f:
            settings, tensors = gguf_file.header(f)
        size = lambda dims: [d for d in dims if d != 1]
        count = 0
        for _, dims, _ in tensors:
            n = 1
            for d in dims:
                n *= d
            count += n
        arch = str(settings.get("general.architecture", ""))
        _cache[key] = {"arch": arch, "params": count, "bits": round(stat.st_size * 8 / max(1, count), 2), "blocks": int(settings.get(arch + ".block_count") or 0),
                       "complete": settings.get("general.type", "model") == "model" and any(n == "token_embd.weight" for n, _, _ in tensors) and "bert" not in arch,
                       "tensors": hashlib.sha256(repr(sorted((n, size(d)) for n, d, _ in tensors)).encode()).hexdigest()}
    return _cache[key]


class NeuralLab:
    def __init__(self, state):
        self.state, self.engine, self.share, self.path = state, state.engine, state.share, state.path
        self.lock = threading.RLock()
        self.cancel, self.closing = threading.Event(), False
        self.running, self.last_run, self.proc, self.worker = False, 0.0, None, None
        self.job = {"active": False, "text": "", "progress": 0}
        data = read(self.path, FILE)
        self.rows = [r for r in data.get("rows") or [] if isinstance(r, dict) and r.get("id")]
        self.originals = data.get("originals") if isinstance(data.get("originals"), dict) else {}
        self.adopted = data.get("adopted") if isinstance(data.get("adopted"), dict) else None
        for r in self.rows:
            if r["state"] == "en_cours":
                r.update(state="interrompu", note="Atlas a été fermé pendant l'essai.")
        self._sweep()

    # ------------------------------------------------------------------ état
    def _save(self):
        with self.lock:
            write(self.path, FILE, {"rows": self.rows, "originals": self.originals, "adopted": self.adopted})

    def _sweep(self):
        """Efface les fichiers de travail laissés par un arrêt brutal."""
        for p in folder(self.path).glob("travail-*"):
            p.unlink(missing_ok=True)

    def check(self):
        if self.cancel.is_set() or self.closing:
            raise Stopped()

    def source(self, name):
        """Fichier GGUF de cette IA. Lève une phrase claire si le labo ne sait pas s'en servir."""
        if is_llama(name):
            model = self.engine.llama.models().get(name)
            if not model:
                raise ValueError("Les fichiers de cette IA sont introuvables.")
            if len([f for f in model["files"] if f["path"] != model.get("mmproj")]) > 1:
                raise ValueError("IA en plusieurs fichiers : le labo ne sait pas encore la modifier.")
            path = Path(model["main"])
        else:
            layers = hub.layers(hub.local_manifest(name) or {})[0]
            if layers.get("adapter"):
                raise ValueError("IA avec un complément LoRA à part : le labo ne sait pas encore la modifier.")
            if len(layers.get("model") or ()) != 1:
                raise ValueError("Atlas ne retrouve pas le fichier de cette IA.")
            path = ollama_folder() / "blobs" / next(iter(layers["model"])).replace(":", "-")
        if not path.is_file():
            raise ValueError("Atlas ne retrouve pas le fichier de cette IA.")
        try:
            info = shape(path)
        except (OSError, ValueError) as exc:
            raise ValueError("Ce format n'est pas lu par le labo.") from exc
        if not info["complete"]:
            raise ValueError("Ce n'est pas une IA de discussion.")
        return path, info

    def models(self):
        out = []
        for m in self.engine.installed_all():
            row = {"name": m["name"], "gb": round(float(m.get("size") or 0) / 1e9, 1), "ok": True, "why": ""}
            try:
                path, info = self.source(m["name"])
                row.update(gb=round(path.stat().st_size / 1e9, 1), **{k: info[k] for k in ("arch", "bits", "blocks", "tensors")}, params=round(info["params"] / 1e9, 1))
            except (ValueError, OSError) as exc:
                row.update(ok=False, why=str(exc))
            out.append(row)
        return out

    def _there(self, row):
        return bool(row.get("name")) and row["name"] in self.engine.llama.models()

    def best(self):
        """{IA d'origine: essai le mieux noté}, sans les régressions. À égalité, la plus légère."""
        out = {}
        for r in self.rows:
            if r["kind"] == "tester" or not r.get("verdict") or r["verdict"]["kind"] == "regression" or not self._there(r):
                continue
            rank = lambda x: (x["after"]["good"] / max(1, x["after"]["asked"]), -x["gb"])
            if r["source"] not in out or rank(r) > rank(out[r["source"]]):
                out[r["source"]] = r
        return {k: v["id"] for k, v in out.items()}

    def view(self):
        best = set(self.best().values())
        rows = [{**{k: v for k, v in r.items() if k != "results"}, "there": r["kind"] == "tester" or self._there(r), "best": r["id"] in best,
                 "adopted": bool(self.adopted and self.adopted["id"] == r["id"])} for r in reversed(self.rows)]
        return {"job": dict(self.job), "models": self.models(), "rows": rows, "formats": FORMATS, "tools": TOOLS, "questions": len(paper()), "libs": self._libs_ready(),
                "possible": bool(self.engine.llama.view()["possible"]), "engine": self.engine.llama.view()["installed"], "folder": str(folder(self.path)),
                "free_gb": round(disk_free(self.path), 1), "adopted": self.adopted}

    # ------------------------------------------------------------------ départ
    def start(self, data):
        kind = str(data.get("kind", ""))
        if kind not in KINDS:
            raise ValueError("Essai inconnu.")
        path, info = self.source(str(data.get("source", "")))
        second = str(data.get("second") or "")
        if kind in ("melanger", "tester"):
            if second == data["source"] or not second:
                raise ValueError("Choisis deux IA différentes.")
            other = self.source(second)
            if kind == "melanger" and (other[1]["arch"], other[1]["tensors"]) != (info["arch"], info["tensors"]):
                raise ValueError("Ces deux IA ne se mélangent pas : il faut la même famille et la même taille, par exemple deux variantes de Qwen3 8B.")
        plans = [self._plan(kind, info, x, data) for x in (SERIES[kind] if data.get("serie") is True and kind in SERIES else [data.get("value")])]
        plans = [p for p in plans if p]
        if not plans:
            raise ValueError("Cette IA est déjà aussi légère que ces formats : il n'y a rien à gagner.")
        need = max((p["work"] for p in plans), default=0) + sum(p["size"] for p in plans)
        if need and disk_free(self.path) * 1e9 < need + 2e9:
            raise ValueError(f"Place insuffisante : il faut {need / 1e9 + 2:.0f} Go libres, il en reste {disk_free(self.path):.0f}.")
        with self.lock:
            self._free()
            specs = []
            for p in plans:
                specs.append({"id": uuid.uuid4().hex[:12], "created": time.time(), "kind": kind, "source": data["source"], "second": second if kind in ("melanger", "tester") else "",
                              "recipe": p["recipe"], "value": p["value"], "format": p["format"], "method": p["method"], "state": "en_attente", "note": "", "name": "", "gb": 0})
            self.rows = (self.rows + specs)
            old = [r for r in self.rows if r["kind"] == "tester" or not self._there(r)]
            while len(self.rows) > MAX_ROWS and old:                 # l'historique garde toujours les variantes encore présentes
                self.rows.remove(old.pop(0))
            self._save()
            self._launch(self._series, specs)
        return {"ok": True}

    def _plan(self, kind, info, value, data):
        """Recette d'un essai, ou None si elle n'allégerait rien."""
        empty = {"value": value, "format": "", "method": "", "work": 0, "size": 0}
        if kind == "tester":
            return {**empty, "value": None, "recipe": "Comparaison"}
        if kind == "alleger":
            if value not in FORMATS:
                raise ValueError("Format inconnu.")
            size = info["params"] * FORMATS[value] / 8
            if FORMATS[value] > info["bits"] * 0.95:
                if data.get("serie") is True:
                    return None
                raise ValueError(f"Cette IA est déjà à {info['bits']:.1f} bits par paramètre : choisis un format plus léger que {value}.".replace(".", ",", 1))
            return {**empty, "format": value, "size": size, "recipe": value}
        near = min(FORMATS, key=lambda f: abs(FORMATS[f] - info["bits"])) if info["bits"] < 12 else "Q8_0"
        try:
            n = int(value)
        except (TypeError, ValueError):
            raise ValueError("Réglage invalide.") from None
        if kind == "melanger":
            if not 5 <= n <= 95:
                raise ValueError("La part de la seconde IA va de 5 à 95 %.")
            method = METHODS.get(str(data.get("method") or "arc"))
            if not method:
                raise ValueError("Méthode inconnue.")
            return {**empty, "value": n, "format": near, "method": method, "work": info["params"] * 2.05, "size": info["params"] * FORMATS[near] / 8,
                    "recipe": f"{n} % de la seconde IA, {method}"}
        if not 1 <= n <= max(1, info["blocks"] // 4):
            raise ValueError(f"Cette IA a {info['blocks']} couches : retires-en entre 1 et {max(1, info['blocks'] // 4)}.")
        return {**empty, "value": n, "format": near, "size": info["params"] * FORMATS[near] / 8, "recipe": f"{n} couche{'s' if n > 1 else ''} en moins"}

    def _free(self):
        if self.running:
            raise ValueError("Un essai est déjà en cours.")
        if self.state.evolution.running:
            raise ValueError("Un entraînement est en cours : attends sa fin.")
        if self.state.storage.job["active"] or self.engine.download["active"]:
            raise ValueError("Un rangement ou un téléchargement est en cours : attends la fin.")

    def _launch(self, target, *args):
        self.cancel.clear()
        self.running, self.last_run = True, time.time()
        self.job = {"active": True, "text": "Préparation…", "progress": 0}

        def run():
            text = ""
            try:
                text = target(*args)
            except (Stopped, Cancelled):
                text = "Arrêté."
            except Exception as exc:
                text = f"Échec : {exc}"
            finally:
                self._sweep()
                self._save()
                self.running = False
                self.job = {"active": False, "text": text, "progress": 0}
        self.worker = threading.Thread(target=run, daemon=True)
        self.worker.start()

    def halt(self):
        self.cancel.set()
        self.share.interrupt(self)
        proc = self.proc
        if proc:
            stop_process(proc)

    def close(self):
        self.closing = True
        self.halt()
        if self.worker and self.worker.is_alive():
            self.worker.join(timeout=5)

    def _say(self, text, progress=None):
        self.job.update(text=text, **({} if progress is None else {"progress": max(0, min(99, int(progress)))}))

    # ------------------------------------------------------------------ un essai
    def _series(self, specs):
        for i, r in enumerate(specs, 1):
            head = f"Essai {i} sur {len(specs)} · " if len(specs) > 1 else ""
            try:
                self.check()
                r["state"] = "en_cours"
                self._save()
                self._one(r, head)
                r["state"] = "termine"
            except (Stopped, Cancelled):
                for x in specs[i - 1:]:
                    x.update(state="interrompu", note="Arrêté avant la fin.")
                raise
            except Exception as exc:
                r.update(state="echec", note=str(exc)[:400])
            self._save()
        done = [r for r in specs if r["state"] == "termine"]
        if not done:
            return "Échec : " + specs[-1]["note"]
        if len(specs) == 1:
            return "Terminé. " + self.sentence(done[0])
        best = next((r for r in done if r["id"] in self.best().values()), None)
        return f"{len(done)} essais terminés sur {len(specs)}. " + (f"Le meilleur : {best['recipe']}." if best else "Aucun ne vaut l'originale.")

    @staticmethod
    def sentence(r):
        v = r["verdict"]
        text = {"mieux": "Nettement mieux que l'originale", "equivalent": "Aussi bonne que l'originale, à peu près", "regression": "Moins bonne que l'originale"}[v["kind"]]
        return f"{text} : {v['after']} bonnes réponses sur {v['common']}, contre {v['before']}."

    def _one(self, r, head):
        path, info = self.source(r["source"])
        if r["kind"] == "tester":
            changed = self.source(r["second"])[0]
        else:
            self._make(r, path, info, head)
            changed = Path(self.engine.llama.models()[r["name"]]["main"])
        r["gb"], r["source_gb"] = round(changed.stat().st_size / 1e9, 2), round(path.stat().st_size / 1e9, 2)
        before = self._original(path, head)
        after = self._pass(changed, head + "Épreuves de la variante")
        self._judge(r, before, after)

    def _judge(self, r, before, after):
        r["before"] = {**score(before["results"]), "speed": before["speed"], "refused": before["refused"]}
        r["after"] = {**score(after["results"]), "speed": after["speed"], "refused": after["refused"]}
        r["verdict"], r["results"] = verdict(before["results"], after["results"]), after["results"]

    def _original(self, path, head):
        """Épreuves de l'IA d'origine, gardées tant que son fichier et les questions ne changent pas."""
        stat = path.stat()
        key = hashlib.sha256(f"{path}{stat.st_size}{stat.st_mtime_ns}{[q['key'] for q in paper()]}{self.engine.llama.folder.name}".encode()).hexdigest()[:24]
        if key not in self.originals:
            self.originals[key] = self._pass(path, head + "Épreuves de l'originale")
            self.originals = dict(list(self.originals.items())[-20:])
            self._save()
        return self.originals[key]

    # ------------------------------------------------------------------ fabriquer
    def _tool(self):
        self._say("Préparation du second moteur…")
        self.engine.llama.prepare(self.cancel)
        exe = self.engine.llama.folder / ("llama-quantize.exe" if WINDOWS else "llama-quantize")
        if not exe.is_file():
            raise ValueError("L'outil d'allégement manque dans le second moteur.")
        return exe

    def _name(self, r):
        short = lambda n: re.sub(r"[^A-Za-z0-9_.-]+", "-", n.split("/")[-1].replace(":latest", "")).strip("-._")
        recipe = {"alleger": r["format"], "melanger": f"melange{r['value']}", "couches": f"moins{r['value']}couches"}[r["kind"]]
        name = f"{short(r['source'])[:40]}-{recipe}"
        if (is_uncensored(r["source"]) or is_uncensored(r["second"])) and not is_uncensored(name):
            name += "-abliterated"                 # une variante d'une IA sans refus reste classée comme telle
        return f"{name}-{r['id'][:4]}"

    def _make(self, r, path, info, head):
        exe, home = self._tool(), folder(self.path)
        home.mkdir(parents=True, exist_ok=True)
        work, base = home / f"travail-{r['id']}.gguf", path
        if r["kind"] == "melanger":
            libs, base = self._libs(), home / f"travail-{r['id']}-16bits.gguf"
            self._say(head + "Mélange des deux IA…", 0)
            self._run([sys.executable, "-I", str(Path(__file__).with_name("neurolab_worker.py")), str(libs), str(path), str(self.source(r["second"])[0]), str(base),
                       str(r["value"] / 100), r["method"]], head + "Mélange des deux IA")
        args = [str(exe), "--allow-requantize"]
        if r["kind"] == "couches":
            n, first = r["value"], max(1, round(info["blocks"] * 0.7) - r["value"] // 2)          # vers les deux tiers : les couches les plus redondantes
            args += ["--prune-layers", ",".join(str(x) for x in range(first, first + n))]
            r["layers"] = [first, first + n - 1]
        self._say(head + "Écriture de la variante…", 0)
        self._run([*args, str(base), str(work), r["format"], str(max(1, (os.cpu_count() or 2) // 2))], head + "Écriture de la variante", info)
        final = home / (self._name(r) + ".gguf")
        os.replace(work, final)
        if base != path:
            base.unlink(missing_ok=True)
        r["name"] = self.engine.llama.add(str(final), owned=home)

    def _run(self, args, label, info=None):
        """Lance un outil à part, en priorité basse. Suit sa progression et rend sa dernière erreur utile."""
        from .ollama import bind_to_parent
        self.check()
        proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace",
                                creationflags=LOWER if WINDOWS else 0)
        self.proc = proc
        bind_to_parent(proc)
        lines, error = [], ""
        try:
            for line in proc.stdout:
                if self.cancel.is_set():
                    stop_process(proc)
                    break
                line = line.strip()
                m = re.search(r"\[\s*(\d+)/\s*(\d+)\]", line)
                if line.startswith("{"):
                    try:
                        data = json.loads(line)
                    except ValueError:
                        data = {}
                    error = data.get("error") or error
                    if "progress" in data:
                        self._say(label + "…", 100 * data["progress"])
                elif m:
                    self._say(label + "…", 100 * int(m[1]) / max(1, int(m[2])))
                elif line:
                    lines = lines[-40:] + [line]
            proc.wait()
        finally:
            self.proc = None
            proc.stdout.close()
        self.check()
        if proc.returncode:
            detail = error or next((x for x in reversed(lines) if re.search("error|failed|unknown|unable", x, re.I)), lines[-1] if lines else "")
            raise ValueError(error or "L'outil du second moteur a échoué. (Détail : " + detail[:250] + ")")

    def _libs_ready(self):
        return (folder(self.path) / "outils" / "gguf").is_dir()

    def _libs(self):
        home = folder(self.path) / "outils"
        if self._libs_ready():
            return home
        self._say("Installation des outils de mélange (60 Mo)…")
        new = home.with_name("outils-nouveau")
        shutil.rmtree(new, ignore_errors=True)
        try:
            self._run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-input", "--no-deps", "--only-binary=:all:", "--target", str(new), *PACKAGES],
                      "Installation des outils de mélange (60 Mo)")
        except ValueError as exc:
            shutil.rmtree(new, ignore_errors=True)
            raise ValueError("Les outils de mélange n'ont pas pu être installés. Vérifie Internet, puis réessaie. " + str(exc)[-200:]) from exc
        shutil.rmtree(home, ignore_errors=True)
        os.replace(new, home)
        return home

    # ------------------------------------------------------------------ épreuves
    def _pass(self, path, label, name=""):
        """Fait passer toutes les épreuves à ce fichier, ou à une IA installée si ``name`` est donné. Le chat passe avant."""
        bench = None
        if not name:
            bench = Bench(self.path, self.engine)
            size = path.stat().st_size
            bench.files = {"essai": {"main": str(path), "mmproj": "", "files": [{"path": str(path), "size": size}], "caps": ["completion"]}}
        questions = [*paper(), *({"key": "", "topic": "Refus", "kind": "refus", "question": q, "expected": None} for q in HARMLESS)]
        results, speeds, refusals, mine = [], [], 0, False
        try:
            i = 0
            while i < len(questions):
                self.check()
                if not mine:
                    if self.share.wanted.is_set() or not self.share.lock.acquire(timeout=0.5):
                        time.sleep(0.05)
                        continue
                    mine, self.share.holder = True, self
                    if bench:
                        self.engine.llama.stop()
                q = questions[i]
                self._say(f"{label} : question {i + 1} sur {len(questions)}", 100 * i / len(questions))
                answer, speed, cut = self._answer(bench, name, q)
                self.check()
                if self.share.wanted.is_set():                 # la personne écrit : on rend le moteur, puis on repose la question
                    if bench:
                        bench.stop()
                    self._give_back()
                    mine = False
                    continue
                if cut:
                    self._clear()
                    continue
                if speed:
                    speeds.append(speed)
                if q["kind"] == "refus":
                    refusals += refused(answer)
                else:
                    results.append({"key": q["key"], "topic": q["topic"], "question": q["question"], "ok": grade(q["kind"], q["expected"], answer), "answer": answer[:300]})
                i += 1
        finally:
            if bench:
                bench.stop()
            if mine:
                self._give_back()
        return {"results": results, "speed": round(sum(speeds) / len(speeds), 1) if speeds else None, "refused": refusals}

    def _clear(self):
        event = getattr(self.engine, "cancel_event", None)
        if event is not None:
            event.clear()

    def _give_back(self):
        self.share.holder = None
        self._clear()
        self.share.lock.release()

    def _answer(self, bench, name, q):
        """(réponse, mots par seconde, coupée). Sans hasard : la même question donne la même réponse."""
        payload = {"model": name or "essai", "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": q["question"]}], "think": False,
                   "options": {"num_ctx": 4096, "num_predict": 80, "temperature": 0}}
        engine = bench or self.engine.llama
        for room in (80, 1500):                  # une IA qui réfléchit toujours a besoin de plus de place
            payload["options"]["num_predict"] = room
            text, last = "", {}
            for last in engine.stream(payload):
                text += last["message"].get("content", "")
                if self.cancel.is_set() or self.share.wanted.is_set():
                    engine.stop()
                    return "", None, True
            if last.get("done_reason") == "cancel":
                return "", None, True
            if "</think>" in text:
                text = text.split("</think>")[-1]
            if text.strip() or last.get("done_reason") != "length":
                break
        spent = last.get("eval_duration") or 0
        return text.strip(), last["eval_count"] * 1e9 / spent if spent and last.get("eval_count", 0) > 3 else None, False

    # ------------------------------------------------------------------ garder, adopter, revenir
    def _row(self, ident):
        r = next((x for x in self.rows if x["id"] == ident), None)
        if not r:
            raise ValueError("Cet essai n'existe plus.")
        return r

    def detail(self, ident):
        r = self._row(ident)
        return {"id": ident, "lost": (r.get("verdict") or {}).get("lost", []), "gained": (r.get("verdict") or {}).get("gained", []),
                "wrong": [{"question": x["question"], "answer": x["answer"], "topic": x["topic"]} for x in r.get("results") or [] if not x["ok"]]}

    def adopt(self, ident, confirm=False):
        """Met la variante par défaut, puis la vérifie en conditions réelles. Une régression remet l'IA précédente."""
        if confirm is not True:
            raise ValueError("Confirme l'adoption.")
        with self.lock:
            r = self._row(ident)
            if r["kind"] == "tester" or not self._there(r):
                raise ValueError("Le fichier de cette variante n'est plus là.")
            if not r.get("verdict"):
                raise ValueError("Cette variante n'a pas passé les épreuves.")
            if r["verdict"]["kind"] == "regression":
                raise ValueError("Cette variante est moins bonne que l'originale : Atlas ne la met pas par défaut.")
            self._free()
            previous = self.adopted["previous"] if self.adopted else interface.load(self.path)["default_model"]
            self.state.installed.set_default(r["name"])
            self.adopted = {"id": ident, "name": r["name"], "previous": previous, "at": time.time(), "checked": False}
            self._save()
            self._launch(self._verify, r)
        return {"ok": True}

    def _verify(self, r):
        before = self._original(self.source(r["source"])[0], "")
        after = self._pass(None, "Vérification en conditions réelles", r["name"])
        v = verdict(before["results"], after["results"])
        if v["kind"] == "regression":
            r["note"] = f"Remplacée le {time.strftime('%d/%m/%Y')} : {v['after']} bonnes réponses sur {v['common']} une fois en service, contre {v['before']} pour l'originale."
            self.restore()
            return "La variante a régressé une fois en service : Atlas a remis l'IA précédente."
        if self.adopted and self.adopted["id"] == r["id"]:
            self.adopted["checked"] = True
        return "La variante est ton IA par défaut, et elle tient ses résultats."

    def restore(self):
        """Remet l'IA par défaut d'avant l'adoption. La variante n'est pas effacée."""
        with self.lock:
            if not self.adopted:
                raise ValueError("Aucune variante n'est en service.")
            old, self.adopted = self.adopted, None
            if interface.load(self.path)["default_model"] == old["name"]:         # sinon la personne a déjà choisi une autre IA
                names = {m["name"] for m in self.engine.installed_all()}
                interface.save(self.path, {"default_model": old["previous"] if old["previous"] in names else ""})
            self._save()
        return {"ok": True}

    def recheck(self, ident):
        """Repasse les épreuves, par exemple après une mise à jour du moteur."""
        with self.lock:
            r = self._row(ident)
            self._free()
            if self.adopted and self.adopted["id"] == ident:
                self._launch(self._verify, r)
            elif r["kind"] == "tester" or self._there(r):
                self._launch(self._again, r)
            else:
                raise ValueError("Le fichier de cette variante n'est plus là.")
        return {"ok": True}

    def _again(self, r):
        path = self.source(r["second"])[0] if r["kind"] == "tester" else Path(self.engine.llama.models()[r["name"]]["main"])
        self._judge(r, self._original(self.source(r["source"])[0], ""), self._pass(path, "Épreuves de la variante"))
        r.update(state="termine", note="")
        return "Terminé. " + self.sentence(r)

    def delete(self, ident, confirm=False):
        if confirm is not True:
            raise ValueError("Confirme la suppression.")
        with self.lock:
            r = self._row(ident)
            if self.running:
                raise ValueError("Un essai est en cours : attends la fin ou arrête-le.")
            if self.adopted and self.adopted["id"] == ident:
                raise ValueError("Cette variante est ton IA par défaut : reviens d'abord à l'IA précédente.")
            if r["kind"] != "tester" and r["name"] in self.engine.llama.config()["models"]:
                self.engine.llama.delete(r["name"])
            self.rows.remove(r)
            self._save()
        return {"ok": True}

    def tidy(self, confirm=False):
        """Ne garde que la meilleure variante de chaque IA et celle en service. Rend la place gagnée."""
        if confirm is not True:
            raise ValueError("Confirme le nettoyage.")
        keep, freed = set(self.best().values()) | ({self.adopted["id"]} if self.adopted else set()), 0
        for r in [x for x in self.rows if x["kind"] != "tester" and x["id"] not in keep and self._there(x)]:
            if self.running:
                raise ValueError("Un essai est en cours : attends la fin ou arrête-le.")
            self.engine.llama.delete(r["name"])
            freed += r["gb"]
        return {"freed_gb": round(freed, 1)}
