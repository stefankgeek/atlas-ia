"""Activité d'Atlas en direct : ce qu'il fait et ce qu'il garde en mémoire, en français simple.

Le serveur observe son propre état (rien n'est ajouté aux moteurs) et en tire des lignes courtes, montrées à trois endroits :
l'écran « Activité en direct », la fenêtre noire (``python -m atlas.activity``) et la console de ``DEMARRER.bat /console``.
Le texte des conversations et des souvenirs n'y figure jamais ; ce qui ressemble à une clé est masqué.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path

from .evolutive.privacy import PATTERNS
from .neural_live import paquets
from .worker import secure_write

FILE, CONFIG = "activite.log", "activite.json"
MAX_FILE = 1_000_000                 # au-delà, le fichier repart de zéro
KINDS = {"atlas": "ATLAS", "ia": "IA", "memoire": "MÉMOIRE", "question": "QUESTION", "souvenir": "SOUVENIR",
         "telechargement": "TÉLÉCHARG.", "apprentissage": "APPREND", "erreur": "ERREUR"}
COLORS = {"IA": 96, "MÉMOIRE": 94, "QUESTION": 97, "SOUVENIR": 95, "TÉLÉCHARG.": 93, "APPREND": 92, "ERREUR": 91}
SECRETS = [rx for name, rx in PATTERNS if name not in ("ip", "téléphone")] + [
    re.compile(r"\b(?:gsk|hf|nvapi|glpat)[-_][\w-]{12,}|\bBearer\s+\S+", re.I),
    re.compile(r"\b[A-Za-z0-9_-]{40,}\b")]
TASKS = {"acee.observe": "relit un échange autorisé", "acee.study": "étudie", "acee.evaluate": "se teste", "dnge.create": "crée un petit réseau",
         "dnge.grow": "fait grandir un petit réseau", "anre.generation": "compare des architectures", "anre.confirm": "revérifie la meilleure architecture",
         "anre.tokenizer": "compare deux façons de lire le texte", "report.daily": "écrit le rapport du jour"}


def clean(text):
    text = " ".join(str(text).split())
    for rx in SECRETS:
        text = rx.sub("[masqué]", text)
    # Les caractères de contrôle pourraient piloter la fenêtre noire.
    return "".join(c for c in text if c.isprintable())[:400]


def line(row):
    return f"{time.strftime('%H:%M:%S', time.localtime(row['time']))}  {KINDS[row['kind']]:<10}  {row['text']}"


def go(n):
    return f"{n:.1f}".replace(".", ",")


class Activity:
    """Les dernières lignes, gardées en mémoire vive et dans ``activite.log``."""

    def __init__(self, path, echo=False):
        self.folder, self.echo = Path(path), echo
        self.lock = threading.Lock()
        self.rows, self.count, self.recent = deque(maxlen=500), 0, {}
        self.window = None
        self.on_error = lambda text: None    # v0.86.0 : les lignes rouges vont aussi dans « Journaux »
        try:
            self.at_start = json.loads((self.folder / CONFIG).read_text(encoding="utf-8")).get("at_start") is not False
        except (OSError, ValueError, AttributeError):
            self.at_start = True

    def say(self, kind, text, repeat=60):
        """Ajoute une ligne. La même phrase n'est pas redite avant ``repeat`` secondes."""
        text, now = clean(text), time.time()
        if not text:
            return
        with self.lock:
            if now - self.recent.get(text, 0) < repeat:
                return
            self.recent = {k: t for k, t in self.recent.items() if now - t < 60}
            self.recent[text] = now
            self.count += 1
            row = {"n": self.count, "time": now, "kind": kind, "text": text}
            self.rows.append(row)
            paquets.emit("APP" if kind == "apprentissage" else "MEM" if kind in ("memoire", "souvenir") else "ETAT", *paquets.FROM.get(kind, paquets.FROM["atlas"]), text, state="erreur" if kind == "erreur" else "ok")
            try:
                file = self.folder / FILE
                fresh = not file.is_file() or file.stat().st_size > MAX_FILE
                with file.open("w" if fresh else "a", encoding="utf-8", newline="\n") as f:
                    f.write(line(row) + "\n")
            except OSError:
                pass                 # disque plein ou fichier occupé : l'activité ne doit jamais gêner Atlas
        if kind == "erreur":
            self.on_error(text)
        if self.echo:
            try:
                print(line(row), flush=True)
            except (OSError, ValueError):
                self.echo = False

    def since(self, n=0):
        with self.lock:
            return [dict(r) for r in self.rows if r["n"] > n]

    # --- fenêtre noire (Windows) -------------------------------------------------------------
    def window_open(self):
        return self.window is not None and self.window.poll() is None

    def open_window(self, focus=True):
        if os.name != "nt":
            raise ValueError("La fenêtre noire n'existe que sous Windows : l'activité s'affiche ici.")
        with self.lock:
            if self.window_open():
                return
            python = Path(sys.executable).with_name("python.exe")   # pythonw n'a pas de console
            info = subprocess.STARTUPINFO()
            info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            info.wShowWindow = 1 if focus else 4                    # 4 : visible, sans passer devant Atlas
            self.window = subprocess.Popen([str(python if python.is_file() else sys.executable), "-m", "atlas.activity", "--data-dir", str(self.folder),
                                            "--pid", str(os.getpid())], cwd=str(Path(__file__).parents[1]), startupinfo=info,
                                           creationflags=subprocess.CREATE_NEW_CONSOLE)

    def configure(self, data):
        if "at_start" in data:
            self.at_start = data["at_start"] is True
            secure_write(self.folder / CONFIG, json.dumps({"at_start": self.at_start}).encode())

    def view(self, after=0):
        return {"rows": self.since(after), "last": self.count, "kinds": KINDS,
                "window": {"available": os.name == "nt", "open": self.window_open(), "at_start": self.at_start}}

    def close(self):
        if self.window_open():
            try:
                import psutil        # le python.exe d'un environnement virtuel lance le vrai Python : fermer les deux
                for child in psutil.Process(self.window.pid).children(recursive=True):
                    child.kill()
            except Exception:
                pass
            self.window.kill()


class Watcher:
    """Compare l'état d'Atlas à celui d'il y a un instant et raconte ce qui a changé."""

    def __init__(self, state, activity, tick=1.0):
        self.state, self.say, self.tick = state, activity.say, tick
        self.stop, self.old, self.turn = threading.Event(), {}, 0
        self.measured, self.measured_at = None, 0.0

    def start(self):
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while not self.stop.is_set():
            self.look()
            self.stop.wait(self.tick)

    def look(self):
        """Un passage. Une observation impossible n'empêche pas les autres."""
        slow = self.turn % 3 == 0
        self.turn += 1
        for check in (self.engine, self.work, self.download, self.tasks, self.readings) + ((self.models, self.memories, self.evolutive, self.load) if slow else ()):
            try:
                check()
            except Exception:
                pass

    def changed(self, key, value):
        """(nouveau ?, ancienne valeur) ; la première valeur vue n'est pas un changement."""
        first, before = key not in self.old, self.old.get(key)
        self.old[key] = value
        return not first and before != value, before

    def engine(self):
        ready = self.state.engine.ready()
        new, _ = self.changed("ready", ready)
        if new or (ready and "said" not in self.old):
            self.say("ia", "Le moteur local est démarré." if ready else "Le moteur local s'est arrêté.")
        if ready:
            self.old["said"] = True
        elif self.old.get("status") != self.state.engine.status_message:
            self.old["status"] = self.state.engine.status_message
            self.say("ia", self.state.engine.status_message)

    def work(self):
        text = self.state.progress
        if self.changed("progress", text)[0] and text:
            self.say("question", re.sub(r"^(Recherche approfondie \d+/\d+) :.*", r"\1…", text), repeat=2)   # la recherche reprend la question
        m = self.state.engine.last_metrics or {}
        if self.changed("metrics", id(m))[0] and m.get("tokens"):
            speed = m.get("tokens_per_sec")
            self.say("ia", f"{m.get('model') or 'Le modèle'} a écrit {m['tokens']} tokens" + (f", {go(speed)} par seconde." if speed else "."), repeat=0)

    def download(self):
        d = self.state.engine.download
        active, percent, text = bool(d.get("active")), int(d.get("progress") or 0) // 10 * 10, str(d.get("text", ""))
        new, before = self.changed("download", (active, percent))
        if active and (new or before is None):
            self.say("telechargement", f"Téléchargement de l'IA : {percent} %." if percent else "Téléchargement d'une IA commencé.")
        elif new and before[0]:
            self.say("erreur" if text.startswith("Échec") else "telechargement", text)

    def tasks(self):
        s = self.state
        for key, label, job in (("explorer", "Explorateur web", s.explorer), ("sites", "Apprendre un site", s.sites), ("topics", "Apprentissage web", s.topics), ("teacher", "Professeur", s.teacher), ("exam", "Examen", s.exam), ("mistakes", "Erreurs corrigées", s.mistakes), ("tableau", "Tableau de notes", s.tableau), ("lab", "Labo sécurité", s.lab)):
            message = str(job.message)
            if self.changed(key + ".message", message)[0] and message and job.running:
                self.say("apprentissage", f"{label} : {message}")
            new, _ = self.changed(key, bool(job.running))
            if new and not job.running:
                self.say("apprentissage", f"{label} : terminé.", repeat=2)
        new, _ = self.changed("learner", bool(s.learner.running))
        if new:
            self.say("apprentissage", "Veille web : recherche des pages." if s.learner.running else "Veille web : recherche terminée.", repeat=2)
        new, _ = self.changed("training", bool(s.evolution.running))
        if self.changed("training.message", s.evolution.message)[0] or new:
            self.say("apprentissage", "Entraînement : " + str(s.evolution.message))
        job = s.studio.active
        new, before = self.changed("studio", job)
        if job:
            message = s.studio._load(job)["message"]
            if self.changed("studio.message", message)[0] or new:
                self.say("question", "Studio : " + str(message))
        elif new and before:
            self.say("question", "Studio : projet terminé.", repeat=2)

    def readings(self):
        """v0.75.1 : relecture et index, avec leur avancement une fois par minute. Le titre d'un texte n'est jamais écrit."""
        for key, label, r in (("relecture", "Relecture", self.state.reviewer.status()), ("index", "Index de la mémoire", self.state.sense.progress())):
            state, now = r["state"], time.monotonic()
            new, before = self.changed(key + ".state", state)
            if key == "index" and state != "telechargement" and r["left"] < 20 and not self.old.get(key + ".shown"):
                continue                 # un texte ajouté met l'index à jour tout seul : rien à raconter
            active = state in ("telechargement", "bloquee", "pause", "travail", "attente")
            if not active:
                if new and before:
                    self.say("apprentissage", f"{label} : " + (r["message"] or "terminé."), repeat=2)
                self.old[key + ".shown"] = False
                continue
            count = f"{r['done']} / {r['total']} textes" + (f" ({go(100 * r['done'] / r['total'])} %)" if r["total"] else "")
            if new or not self.old.get(key + ".shown"):
                why = r["message"].removeprefix("En pause").lstrip(" .:")
                text = {"telechargement": "téléchargement du petit modèle, l'index suivra tout seul.", "pause": f"en pause, {count}. {why[:1].upper() + why[1:]}",
                        "bloquee": f"bloqué par « Tout arrêter », {count}. Appuie sur « Reprendre »." if r["blocked"] == "arret" else f"en attente, {count}. « Indépendance stricte » coupe l'IA locale.",
                        "travail": f"en cours, {count}.", "attente": f"démarre dans quelques secondes, {count}."}[state]
                self.say("apprentissage", f"{label} : {text}", repeat=2)
            elif state != "travail" or now - self.old.get(key + ".at", 0) < 60:
                continue
            else:
                left = r["eta"] and (f", encore environ {max(1, round(r['eta'] / 60))} min" if r["eta"] < 5400 else f", encore environ {round(r['eta'] / 3600)} h")
                self.say("apprentissage", f"{label} : {count}{left or ''}." + (f" {r['message']}" if r["message"] else ""), repeat=2)
            self.old[key + ".shown"], self.old[key + ".at"] = True, now

    def models(self):
        """Modèles réellement présents dans la RAM ou la VRAM."""
        from .gpu import placement
        from .ollama import request
        now = {}
        if self.state.engine.ready():
            with request("/api/ps", timeout=3) as r:
                now = {m["name"]: m for m in placement(json.load(r))}
        second = getattr(self.state.engine, "llama", None)
        if second and second.alive():
            now[second.name] = None
        neural = getattr(getattr(self.state.engine, "neural", None), "name", None)
        if neural:
            now[neural] = None
        before = self.old.get("models", {})
        self.old["models"] = now
        for name, m in now.items():
            if name not in before:
                ram = max(0.0, m["size_gb"] - m["vram_gb"]) if m else 0
                self.say("memoire", f"{name} chargé en mémoire" + (f" : {go(m['vram_gb'])} Go sur la carte graphique, {go(ram)} Go en mémoire vive." if m else "."), repeat=2)
        for name in before:
            if name not in now:
                self.say("memoire", f"{name} retiré de la mémoire : la place est libérée.", repeat=2)

    def memories(self):
        with self.state.memory.connect() as c:
            count = lambda table: c.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            lessons = count("lessons")
            now = {"souvenir personnel": count("personal_facts"), "leçon": lessons, "note": count("notes") - lessons}
        for name, n in now.items():
            new, before = self.changed("mem." + name, n)
            if new:
                many = abs(n - before)
                feminine = "" if name.startswith("souvenir") else "e"
                words = " ".join(w + "s" for w in name.split()) if many > 1 else name
                done = ("enregistré" if n > before else "effacé") + feminine + ("s" if many > 1 else "")
                self.say("souvenir", f"{many} {words} {done} ({n} en tout).", repeat=0)

    def evolutive(self):
        evo = self.state.evolutive
        if "evo.last" not in self.old:
            self.old["evo.last"] = (evo.store.one("SELECT MAX(id) AS n FROM events") or {}).get("n") or 0
        for e in evo.store.rows("SELECT * FROM events WHERE id>? ORDER BY id LIMIT 30", (self.old["evo.last"],)):
            self.old["evo.last"] = e["id"]
            text = "désaccord avec une réponse du chat, à voir dans ACEE." if e["message"].startswith("Désaccord") else e["message"]
            self.say("apprentissage", f"{e['engine'].upper() if len(e['engine']) == 4 else e['engine'].capitalize()} : {text}")
        if evo.mode == "classique":
            return
        task = evo.store.one("SELECT id, kind, payload FROM tasks WHERE state='running' ORDER BY updated DESC LIMIT 1")
        if task and task["kind"] in TASKS and self.old.get("evo.task") != task["id"]:
            self.old["evo.task"] = task["id"]
            subject = json.loads(task["payload"] or "{}").get("domain")
            self.say("apprentissage", "L'intelligence évolutive " + TASKS[task["kind"]] + (f" : {subject}." if subject else "."))

    def load(self):
        """Mémoire du PC : dès qu'elle bouge nettement, sinon une fois par minute."""
        r = self.state.load.read()
        card = next(iter(r["gpus"]), None)
        now = (r["ram"]["percent"], card and card["vram_used"])
        since = time.monotonic() - self.measured_at
        moved = self.measured is None or abs((now[0] or 0) - (self.measured[0] or 0)) >= 3 or abs((now[1] or 0) - (self.measured[1] or 0)) >= 0.3
        if not (since >= 60 or moved and (self.measured is None or since >= 5)):
            return
        self.measured, self.measured_at = now, time.monotonic()
        parts = [f"mémoire vive {go(r['ram']['used'])} / {go(r['ram']['total'])} Go"]
        if card and card["vram_used"] is not None:
            parts.append(f"carte graphique {go(card['vram_used'])} / {go(card['vram_total'])} Go")
        if r["cpu"]["percent"] is not None:
            parts.append(f"processeur {r['cpu']['percent']:.0f} %")
        self.say("memoire", "PC : " + ", ".join(parts) + ".", repeat=30)


# --- Fenêtre noire ---------------------------------------------------------------------------
def alive(pid):
    try:
        import psutil
        return psutil.pid_exists(pid)
    except ImportError:
        return True


def colored(text):
    for label, code in COLORS.items():
        if text[10:].startswith(label):
            return f"\x1b[90m{text[:10]}\x1b[{code}m{text[10:]}\x1b[0m"
    return text


def follow(file, write, running, wait=lambda: time.sleep(0.5), last=8000):
    """Affiche la fin du fichier, puis chaque nouvelle ligne, tant que ``running()`` est vrai."""
    pos, rest, first = None, b"", True
    while True:
        go_on = running()
        try:
            size = file.stat().st_size
            if pos is None:
                pos = max(0, size - last)
                first = pos > 0            # la première ligne est alors coupée
            elif size < pos:
                pos, rest = 0, b""         # fichier reparti de zéro
            if size > pos:
                with file.open("rb") as f:
                    f.seek(pos)
                    data = f.read()
                pos += len(data)
                *lines, rest = (rest + data).split(b"\n")
                for raw in lines[1:] if first else lines:
                    write(raw.decode("utf-8", "replace"))
            first = False
        except OSError:
            pass
        if not go_on:
            return
        wait()


def main(argv=None):
    from .server import DATA
    p = argparse.ArgumentParser(description="Activité d'Atlas en direct")
    p.add_argument("--data-dir", type=Path, default=DATA)
    p.add_argument("--pid", type=int, default=0, help="S'arrêter avec ce processus")
    args = p.parse_args(argv)
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetConsoleTitleW("Atlas IA : activité en direct")
        os.system("")                      # active les couleurs de la console
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print("Atlas IA : activité en direct\nTu peux fermer cette fenêtre : Atlas continue de marcher.\n", flush=True)
    try:
        follow(args.data_dir / FILE, lambda text: print(colored(text) if sys.stdout.isatty() else text, flush=True),
               lambda: not args.pid or alive(args.pid))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
