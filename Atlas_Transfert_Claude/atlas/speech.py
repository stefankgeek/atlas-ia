"""Belles voix (v0.22.0) : Kokoro ou Qwen3-TTS lisent les réponses sur ce PC, sans Internet une fois installés.

- Une seule voix installée à la fois. Installer l'autre remplace la première, mais l'ancienne n'est supprimée qu'après le
  téléchargement ET l'essai de la nouvelle : un échec ne laisse jamais Atlas sans sa voix. Les voix de Windows restent en secours.
- Chaque voix tient dans un seul dossier (``voix/kokoro`` ou ``voix/qwen``), bibliothèques comprises : la supprimer ne laisse rien.
- Kokoro tourne sur le processeur (``speech_worker.py``). Qwen3-TTS tourne sur la carte graphique avec le ``llama-server``
  officiel de llama.cpp (Vulkan : AMD, NVIDIA, Intel), et rend sa mémoire vidéo après quelques minutes sans lecture.
- Téléchargements : adresses et versions figées, empreinte SHA-256 vérifiée avant toute utilisation.
- « Ma voix » : enregistrement de l'utilisateur, avec son accord, gardé sur ce PC et effaçable. Il n'est jamais supprimé par un remplacement.
"""
import base64
import hashlib
import io
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tarfile
import threading
import time
import urllib.error
import urllib.request
import wave
import zipfile
from pathlib import Path

from .worker import secure_write

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
WINDOWS = os.name == "nt"
MAX_TEXT = 700                      # une lecture est découpée en morceaux par l'interface
MAX_CLIP = 6 * 1024 * 1024
IDLE = 180                          # secondes sans lecture avant de rendre la mémoire
GB = 1024 ** 3
STATIC = Path(__file__).parent / "static" / "voix"
TEST = "Bonjour, je suis la nouvelle voix d'Atlas."
READ_ME = ("Bonjour, je prête ma voix à Atlas sur mon ordinateur. Ce matin, le soleil se lève doucement sur la ville, "
           "et je prends le temps de lire cette phrase avec un ton naturel.")

# -------------------------------------------------------------------------------- voix proposées
LLAMA = "b13638"
LLAMA_URL = f"https://github.com/ggml-org/llama.cpp/releases/download/{LLAMA}/llama-{LLAMA}-bin-"
QWEN_URL = "https://huggingface.co/ggml-org/Qwen3-TTS-12Hz-1.7B-Base-GGUF/resolve/ca27d74bc954b73dadab5b71ca265d87fc861a7c/"
KOKORO_URL = "https://huggingface.co/csukuangfj/kokoro-multi-lang-v1_0/resolve/f7b96bb6bef5c5da4d3aa4f4e0498fbbf62dc78b/"
ENGINES = {
    "kokoro": {
        "name": "Kokoro", "gb": 0.4, "disk": 1.3, "vram": 0,
        "summary": "Légère. Elle tourne sur le processeur : ta carte graphique reste libre pour l'IA.",
        "licence": "Kokoro-82M, licence Apache 2.0. Voix française Siwis : corpus SIWIS, licence CC BY 4.0.",
        "pip": ["sherpa-onnx==2.0.4", "sherpa-onnx-core==2.0.4", "espeakng-loader==0.2.4"],
        # v0.47.1 : version figée. L'archive publiée sur GitHub est refaite sous le même nom (26/12/2026), son empreinte changeait donc.
        "files": [{"url": KOKORO_URL + "model.onnx", "size": 325560556, "folder": "modele", "name": "model.onnx",
                   "sha256": "b40f62b166ac8164b0627ef48a0b358eda0985e272fb03ef5252e7206305da11"},
                  {"url": KOKORO_URL + "voices.bin", "size": 28200960, "folder": "modele", "name": "voices.bin",
                   "sha256": "1c5a5b983d3d50d8586d437a51f3faa2da7919ce76a013c081e65671a3447c29"},
                  {"url": KOKORO_URL + "tokens.txt", "size": 687, "folder": "modele", "name": "tokens.txt",
                   "sha256": "6ebb6bb288f20f3ae8d004d3c2ca27697da27c037d75e81a60e2a6a663f95425"},
                  {"url": KOKORO_URL + "LICENSE", "size": 11358, "folder": "modele", "name": "LICENSE",
                   "sha256": "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"}],
        "voices": {"siwis": {"label": "Siwis", "note": "voix de femme, française", "speaker": 30},
                   "nicola": {"label": "Nicola", "note": "voix d'homme, accent italien", "speaker": 36}},
    },
    "qwen": {
        "name": "Qwen3-TTS", "gb": 2.3, "disk": 3, "vram": 4,
        "summary": "Plus expressive, et peut imiter ta voix. Elle a besoin d'une carte graphique, qu'elle partage avec l'IA pendant la lecture.",
        "licence": "Qwen3-TTS 1.7B (Alibaba), licence Apache 2.0. Moteur llama.cpp, licence MIT. Voix de référence : Kyutai, domaine public (CC0).",
        "files": [{"os": "nt", "url": LLAMA_URL + "win-vulkan-x64.zip", "size": 31158109, "folder": "moteur",
                   "sha256": "3fcf65cb3fcf67e4d8f5aef195891af0b5f789bd2da34deddda16f36cd773b05"},
                  {"os": "posix", "url": LLAMA_URL + "ubuntu-x64.tar.gz", "size": 24813799, "folder": "moteur",
                   "sha256": "62c807f09f4450e346cbd288115e13950ff49f4ff8ad6bf86650ed4eb7aa09e4"},
                  {"url": QWEN_URL + "Qwen3-TTS-12Hz-1.7B-Base-Q8_0.gguf", "size": 1847874400, "folder": "modele", "name": "modele.gguf",
                   "sha256": "ac7931aeb2e7aad1a6ed6602d353a5679c9d096b18ce8204ac730a8408d572e1"},
                  {"url": QWEN_URL + "mmproj-Qwen3-TTS-12Hz-1.7B-Base-Q8_0.gguf", "size": 446422912, "folder": "modele", "name": "son.gguf",
                   "sha256": "6fd65188839bcd6ecc91b277ad471e22a0edfada4699a0fe82f1165c18cfcce2"}],
        "voices": {"claire": {"label": "Claire", "note": "voix de femme, française", "clip": "ref-claire.mp3", "text": ""},
                   "fabien": {"label": "Fabien", "note": "voix d'homme, française", "clip": "ref-fabien.mp3",
                              "text": "Bonjour à tous, ravi d'être avec vous aujourd'hui pour pouvoir discuter de nouveaux sujets, au programme "
                                      "du divertissement mais aussi de la pédagogie."}},
    },
}


def wav_seconds(data):
    try:
        with wave.open(io.BytesIO(data)) as f:
            return f.getnframes() / f.getframerate()
    except (wave.Error, EOFError, ZeroDivisionError):
        return 0.0


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Cancelled(Exception):
    pass


# -------------------------------------------------------------------------------- moteurs
class Kokoro:
    """Un processus par voix chargée, une phrase à la fois."""

    def __init__(self, folder, log):
        self.proc = subprocess.Popen([sys.executable, str(Path(__file__).with_name("speech_worker.py")), str(folder)],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, creationflags=NO_WINDOW)

    def say(self, text, voice):
        try:
            self.proc.stdin.write(json.dumps({"text": text, "speaker": voice["speaker"]}).encode() + b"\n")
            self.proc.stdin.flush()
            line = self.proc.stdout.readline()
        except OSError:
            line = b""
        if not line:
            raise RuntimeError("La voix Kokoro s'est arrêtée. Réessaie, ou réinstalle-la.")
        head = json.loads(line)
        if "error" in head:
            raise RuntimeError(head["error"])
        return self.proc.stdout.read(head["bytes"])

    def alive(self):
        return self.proc.poll() is None

    def stop(self):
        stop_process(self.proc)


class Qwen:
    """llama-server officiel, sur 127.0.0.1 avec une clé tirée au hasard."""

    def __init__(self, folder, log):
        self.key, self.port = secrets.token_hex(16), free_port()
        exe = next((folder / "moteur").rglob("llama-server.exe" if WINDOWS else "llama-server"))
        self.proc = subprocess.Popen(
            [str(exe), "-m", str(folder / "modele" / "modele.gguf"), "--mmproj", str(folder / "modele" / "son.gguf"),
             "--host", "127.0.0.1", "--port", str(self.port), "-np", "1", "-c", "4096", "-ngl", "99",
             "--sleep-idle-seconds", str(IDLE)],
            stdout=log, stderr=log, cwd=exe.parent, creationflags=NO_WINDOW, env={**os.environ, "LLAMA_API_KEY": self.key})
        end = time.monotonic() + 180
        while time.monotonic() < end:
            if not self.alive():
                raise RuntimeError("La voix Qwen3-TTS ne démarre pas sur ce PC (détail dans voix.log).")
            try:
                self._call("/health", timeout=3)
                return
            except OSError:
                time.sleep(0.4)
        self.stop()
        raise RuntimeError("La voix Qwen3-TTS met trop de temps à démarrer.")

    def _call(self, path, body=None, timeout=240):
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))      # jamais par un proxy
        ask = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", None if body is None else json.dumps(body).encode(),
                                     {"Content-Type": "application/json", "Authorization": "Bearer " + self.key})
        with opener.open(ask, timeout=timeout) as r:
            return r.read()

    def say(self, text, voice):
        body = {"input": text, "lang": "fr", "seed": 7, "response_format": "wav", "n_predict": 900,
                "speaker_ref_b64": base64.b64encode(Path(voice["clip"]).read_bytes()).decode(), "speaker_ref_text": voice["text"]}
        try:
            return self._call("/tts", body)
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"Qwen3-TTS a refusé la lecture ({exc.code}).") from exc
        except OSError as exc:
            raise RuntimeError("La voix Qwen3-TTS ne répond plus. Réessaie.") from exc

    def alive(self):
        return self.proc.poll() is None

    def stop(self):
        stop_process(self.proc)


def stop_process(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(5)
    for pipe in (proc.stdin, proc.stdout):
        if pipe:
            try:
                pipe.close()
            except OSError:
                pass


CLASSES = {"kokoro": Kokoro, "qwen": Qwen}


# -------------------------------------------------------------------------------- gestion
class Speech:
    def __init__(self, path, load=None):
        self.root = Path(path) / "voix"
        self.load = load                                    # mesure de la mémoire vidéo libre
        self.lock = threading.RLock()                       # réglages et travail en cours
        self.talk = threading.Lock()                        # une phrase à la fois
        self.running, self.used, self.timer = None, 0.0, None
        self.cancel_event = threading.Event()
        self.job = {"active": False, "engine": "", "text": "", "percent": 0, "error": ""}
        try:
            data = json.loads((self.root / "voix.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        engine = data.get("engine") if data.get("engine") in ENGINES and (self.root / str(data.get("engine"))).is_dir() else ""
        self.config = {"engine": engine, "voice": str(data.get("voice", "")),
                       "fidelity": data.get("fidelity") is True, "reference_text": str(data.get("reference_text", READ_ME))[:1500]}
        self._sweep()

    # ---------------------------------------------------------------- état
    def _save(self, **changes):
        with self.lock:
            self.config = {**self.config, **changes}
            secure_write(self.root / "voix.json", json.dumps(self.config, ensure_ascii=False, indent=2).encode())

    def _sweep(self):
        """Supprime les restes : installation interrompue ou ancienne voix encore occupée au moment du remplacement."""
        if self.root.is_dir():
            for d in self.root.iterdir():
                if d.is_dir() and d.name != self.config["engine"] and (d.name in ENGINES or d.name.startswith("en-cours-")):
                    shutil.rmtree(d, ignore_errors=True)

    @property
    def clip(self):
        return self.root / "ma-voix.wav"

    def voices(self, engine):
        rows = {k: {**v, **({"clip": STATIC / v["clip"]} if "clip" in v else {})} for k, v in ENGINES[engine]["voices"].items()}
        if engine == "qwen" and self.clip.is_file():
            rows["moi"] = {"label": "Ma voix", "note": "imitée depuis ton enregistrement"+(" (référence fidèle)" if self.config["fidelity"] else ""), "clip": self.clip,
                           "text": self.config["reference_text"] if self.config["fidelity"] else READ_ME}
        return rows

    def voice(self):
        rows = self.voices(self.config["engine"])
        return self.config["voice"] if self.config["voice"] in rows else next(iter(rows))

    def status(self):
        with self.lock:
            engine, job = self.config["engine"], dict(self.job)
        rows = []
        for eid, e in ENGINES.items():
            rows.append({"id": eid, "name": e["name"], "summary": e["summary"], "gb": e["gb"], "vram": e["vram"], "licence": e["licence"],
                         "installed": eid == engine,
                         "voices": [{"id": k, "label": v["label"], "note": v["note"],
                                     "sample": f"/voix/{eid}-{k}.mp3" if (STATIC / f"{eid}-{k}.mp3").is_file() else ""}
                                    for k, v in self.voices(eid).items()]})
        return {"engine": engine, "voice": self.voice() if engine else "", "engines": rows, "job": job,
                "personal": self.clip.is_file(), "personal_text": READ_ME, "fidelity":self.config["fidelity"],
                "reference_text":self.config["reference_text"]}

    def configure(self, data):
        if not self.config["engine"]:
            raise ValueError("Installe d'abord une voix.")
        if data.get("voice") not in self.voices(self.config["engine"]):
            raise ValueError("Voix inconnue.")
        self._save(voice=data["voice"])
        return self.status()

    # ---------------------------------------------------------------- lecture
    def say(self, text, voice=None):
        """Son WAV du texte, avec la voix choisie."""
        text = " ".join(str(text).split())
        if not text:
            raise ValueError("Rien à lire.")
        if len(text) > MAX_TEXT:
            raise ValueError(f"Texte trop long ({MAX_TEXT} caractères au maximum par lecture).")
        with self.talk:
            engine = self.config["engine"]
            if not engine:
                raise ValueError("Aucune voix n'est installée.")
            rows = self.voices(engine)
            if voice is not None and voice not in rows:
                raise ValueError("Voix inconnue.")
            if not (self.running and self.running.alive()):
                self._stop()
                self._room(engine)
                self.running = self._start(engine, self.root / engine)
            data = self.running.say(text, rows[voice or self.voice()])
            self.used = time.monotonic()
            self._watch()
        if wav_seconds(data) <= 0:
            raise RuntimeError("La voix n'a produit aucun son.")
        return data

    def _start(self, engine, folder):
        self.root.mkdir(parents=True, exist_ok=True)
        with open(self.root / "voix.log", "wb") as log:     # le dernier démarrage seulement ; les textes lus n'y sont pas écrits par Atlas
            return CLASSES[engine](folder, log)

    def _room(self, engine):
        """Refuse de démarrer si la carte est déjà pleine : l'IA serait repoussée sur le processeur et deviendrait très lente."""
        need = ENGINES[engine]["vram"]
        cards = self.load().get("gpus", []) if need and self.load else []
        if cards and cards[0]["vram_used"] is not None and cards[0]["vram_total"] - cards[0]["vram_used"] < need:
            raise RuntimeError(f"La carte graphique n'a plus assez de mémoire libre pour cette voix (il faut environ {need} Go). "
                               "Réessaie quand l'IA est au repos, choisis une IA plus petite, ou installe Kokoro.")

    def _watch(self):
        if self.timer is None:
            self.timer = threading.Timer(IDLE + 5, self._idle)
            self.timer.daemon = True
            self.timer.start()

    def _idle(self):
        with self.talk:
            self.timer = None
            if self.running and time.monotonic() - self.used >= IDLE:
                self._stop()
            elif self.running:
                self._watch()

    def _stop(self):
        if self.running:
            self.running.stop()
            self.running = None

    # ---------------------------------------------------------------- installation et remplacement
    def install(self, engine, confirm=False):
        if engine not in ENGINES:
            raise ValueError("Voix inconnue.")
        if not confirm:
            raise ValueError("Confirme le téléchargement.")
        with self.lock:
            if self.job["active"]:
                raise ValueError("Une voix est déjà en cours d'installation.")
            if self.config["engine"] == engine:
                raise ValueError("Cette voix est déjà installée.")
            self.root.mkdir(parents=True, exist_ok=True)
            need = ENGINES[engine]["disk"]
            if shutil.disk_usage(self.root).free < need * GB:
                raise ValueError(f"Pas assez de place sur le disque : il faut {str(need).replace('.', ',')} Go libres pendant l'installation.")
            self.cancel_event.clear()
            self.job = {"active": True, "engine": engine, "text": "Préparation…", "percent": 0, "error": ""}
        self.worker = threading.Thread(target=self._install, args=(engine,), daemon=True)
        self.worker.start()
        return self.status()

    def _step(self, text, percent=None):
        if self.cancel_event.is_set():
            raise Cancelled
        with self.lock:
            self.job.update(text=text, **({} if percent is None else {"percent": int(percent)}))

    def _install(self, engine):
        e, name = ENGINES[engine], ENGINES[engine]["name"]
        work, error, text = self.root / ("en-cours-" + engine), "", ""
        try:
            shutil.rmtree(work, ignore_errors=True)
            work.mkdir(parents=True)
            files = [f for f in e["files"] if f.get("os", os.name) == os.name]
            total, done = sum(f["size"] for f in files), 0
            for f in files:
                self._fetch(f, work, name, done, total)
                done += f["size"]
            if e.get("pip"):
                self._step("Installation des bibliothèques…", 90)
                self._pip(e["pip"], work / "libs")
            self._step(f"Essai de {name}…", 95)
            test = self._start(engine, work)
            try:
                if wav_seconds(test.say(TEST, next(iter(self.voices(engine).values())))) < 0.5:
                    raise RuntimeError("l'essai n'a produit aucun son")
            finally:
                test.stop()
            self._step("Remplacement de l'ancienne voix…" if self.config["engine"] else "Dernière étape…", 99)
            old = self.config["engine"]
            with self.talk:                                 # attend la fin de la phrase en cours
                self._stop()
                move(work, self.root / engine)
                self._save(engine=engine, voice="")
            if old:
                shutil.rmtree(self.root / old, ignore_errors=True)       # un reste occupé part au prochain démarrage
            text = f"{name} est installée." + (f" {ENGINES[old]['name']} a été désinstallée." if old else "")
        except Cancelled:
            text = "Installation annulée. " + self._kept()
        except Exception as exc:
            text = error = f"{name} n'a pas pu être installée : {exc}. ".replace("..", ".") + self._kept()
        finally:
            shutil.rmtree(work, ignore_errors=True)
            with self.lock:
                self.job.update(active=False, text=text, error=error, percent=100 if self.config["engine"] == engine else 0)

    def _kept(self):
        old = self.config["engine"]
        return f"{ENGINES[old]['name']} est toujours là." if old else "Les voix de Windows restent utilisées."

    def _fetch(self, f, work, name, done, total):
        target = work / "telechargement"
        digest, got = hashlib.sha256(), 0
        ask = urllib.request.Request(f["url"], headers={"User-Agent": "Atlas-IA"})
        with urllib.request.urlopen(ask, timeout=60) as r, open(target, "wb") as out:
            while chunk := r.read(1 << 20):
                got += len(chunk)
                if got > f["size"]:
                    break
                digest.update(chunk)
                out.write(chunk)
                size = lambda n: f"{n / 1e9:.1f}".replace(".", ",")
                self._step(f"Téléchargement de {name} : {size(done + got)} sur {size(total)} Go", 88 * (done + got) / total)
        if got != f["size"] or digest.hexdigest() != f["sha256"]:
            raise RuntimeError("fichier téléchargé incomplet ou modifié, il n'a pas été utilisé")
        folder = work / f["folder"]
        folder.mkdir(exist_ok=True)
        if "name" in f:
            os.replace(target, folder / f["name"])
        else:
            self._step(f"Décompression de {name}…")
            unpack(target, folder, f["url"], f.get("keep"))
            target.unlink()

    def _pip(self, packages, folder):
        r = subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-input", "--no-deps",
                            "--only-binary=:all:", "--target", str(folder), *packages],
                           capture_output=True, text=True, errors="replace", timeout=900, creationflags=NO_WINDOW)
        if r.returncode:
            raise RuntimeError("bibliothèques indisponibles (" + ((r.stderr or r.stdout).strip().splitlines() or ["pip"])[-1][:200] + ")")

    def cancel(self):
        self.cancel_event.set()
        return self.status()

    def speaking(self):
        """Vrai si la voix est chargée en mémoire."""
        running = self.running
        return bool(running and running.alive())

    def silence(self):
        """Coupe la lecture tout de suite et rend la mémoire. La voix reviendra à la prochaine lecture."""
        running = self.running
        if running:
            running.stop()

    def remove(self):
        with self.lock:
            if self.job["active"]:
                raise ValueError("Attends la fin de l'installation, ou annule-la.")
        with self.talk:
            old = self.config["engine"]
            if not old:
                raise ValueError("Aucune voix n'est installée.")
            self._stop()
            self._save(engine="", voice="")
            shutil.rmtree(self.root / old, ignore_errors=True)
        with self.lock:
            self.job.update(text=f"{ENGINES[old]['name']} a été désinstallée. Les voix de Windows prennent le relais.", error="", percent=0)
        return self.status()

    # ---------------------------------------------------------------- « Ma voix »
    def record(self, raw, consent=False, fidelity=False, reference_text=None):
        if consent is not True:
            raise ValueError("Confirme que c'est ta voix, ou celle d'une personne qui est d'accord.")
        if len(raw) > MAX_CLIP or not 4 <= wav_seconds(raw) <= 30:
            raise ValueError("L'enregistrement doit durer entre 4 et 30 secondes.")
        reference = self._reference(fidelity,reference_text)
        secure_write(self.clip, raw)
        self._save(fidelity=fidelity is True,reference_text=reference)
        return self.status()

    @staticmethod
    def _reference(fidelity,text):
        if fidelity is not True:
            return READ_ME
        if not isinstance(text,str) or not 1 <= len(text.strip()) <= 1500:
            raise ValueError("Écris exactement les mots prononcés, sans corriger ton accent ni tes formulations.")
        return text.strip()

    def reference(self, fidelity, text):
        if not self.clip.is_file():
            raise ValueError("Enregistre d'abord ta voix.")
        self._save(fidelity=fidelity is True,reference_text=self._reference(fidelity,text))
        return self.status()

    def original(self):
        if not self.clip.is_file():
            raise ValueError("Aucun enregistrement.")
        raw = self.clip.read_bytes()
        if len(raw)>MAX_CLIP or not 4<=wav_seconds(raw)<=30:
            raise ValueError("Enregistrement invalide.")
        return raw

    def forget(self):
        self.clip.unlink(missing_ok=True)
        self._save(voice="" if self.config["voice"]=="moi" else self.config["voice"],fidelity=False,reference_text=READ_ME)
        return self.status()

    def close(self):
        self.cancel_event.set()
        if self.timer:
            self.timer.cancel()
        self._stop()


def move(source, target):
    """Renomme un dossier. Sous Windows, l'antivirus peut le retenir quelques secondes après l'essai."""
    shutil.rmtree(target, ignore_errors=True)
    for left in range(20, -1, -1):
        try:
            return os.replace(source, target)
        except PermissionError:
            if not left:
                raise RuntimeError("Windows garde les fichiers occupés, réessaie dans un instant")
            time.sleep(0.5)


def unpack(archive, folder, url, keep=None):
    """N'extrait que des fichiers ordinaires, à plat, sous leur seul nom : une archive ne peut rien écrire ailleurs."""
    def wanted(path):
        name = path.replace("\\", "/").rsplit("/", 1)[-1]
        return name if name and name not in (".", "..") and ":" not in name and (keep is None or name in keep) else ""
    if url.endswith(".zip"):
        with zipfile.ZipFile(archive) as z:
            for info in z.infolist():
                if not info.is_dir() and wanted(info.filename):
                    with z.open(info) as src, open(folder / wanted(info.filename), "wb") as out:
                        shutil.copyfileobj(src, out, 1 << 20)
        return
    links = []
    with tarfile.open(archive) as t:
        for m in t:
            name = wanted(m.name)
            if m.isfile() and name:
                with t.extractfile(m) as src, open(folder / name, "wb") as out:
                    shutil.copyfileobj(src, out, 1 << 20)
                if m.mode & 0o100:
                    os.chmod(folder / name, 0o755)
            elif m.issym() and name and wanted(m.linkname):
                links.append((name, wanted(m.linkname)))
    for name, source in links:                              # bibliothèques Linux : libx.so -> libx.so.1
        if not (folder / name).exists():
            os.symlink(source, folder / name)


def main():
    """Essai réel : python -m atlas.speech kokoro|qwen [dossier]. Installe la voix dans un dossier, à la place de l'autre, et lit une phrase."""
    import tempfile
    engine = sys.argv[1]
    folder = Path(sys.argv[2] if len(sys.argv) > 2 else tempfile.mkdtemp())
    s = Speech(folder)
    if s.config["engine"] != engine:
        s.install(engine, True)
        said = ""
        while s.worker.is_alive():
            s.worker.join(1)
            if s.job["text"] != said and "Go" not in s.job["text"]:
                print(said := s.job["text"], flush=True)
    if s.config["engine"] != engine:
        raise SystemExit(s.job["error"])
    print(s.job["text"])
    for vid in s.voices(engine):
        start = time.monotonic()
        data = s.say("Voici une phrase un peu plus longue, lue sur ton ordinateur, sans rien envoyer sur Internet.", vid)
        (folder / f"essai-{engine}-{vid}.wav").write_bytes(data)
        print(f"{vid} : {wav_seconds(data):.1f} s de son en {time.monotonic() - start:.1f} s")
    s.close()
    print("Dossiers :", ", ".join(d.name for d in s.root.iterdir() if d.is_dir()))


if __name__ == "__main__":
    main()
