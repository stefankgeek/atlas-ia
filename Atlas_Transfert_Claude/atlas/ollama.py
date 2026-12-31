"""Moteur de génération local, avec serveur séparé et cloud désactivé."""
import atexit
import contextlib
import json
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
from collections import deque
from pathlib import Path

from . import place, suites
from .installation import PENDING, Installer
from .neural_live import paquets
from .resources import CATALOG as MODELS, hardware, select_installed, model_profile, generation_metrics
from .uncensored import MODELS as UNCENSORED, is_uncensored

PORT = 11435
BASE = f"http://127.0.0.1:{PORT}"
TINY = 1.6e9                   # v0.71.0 : paramètres au plus d'une « toute petite IA » (gemma3:1b, qwen3:0.6b, llama3.2:1b)
# Ne jamais envoyer une requête locale à un proxy système.
LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class OllamaError(RuntimeError):
    pass


def executable():
    path = shutil.which("ollama")
    if path:
        return path
    for root in (os.getenv("LOCALAPPDATA"), os.getenv("ProgramFiles")):
        if root:
            for rel in ("Programs/Ollama/ollama.exe", "Ollama/ollama.exe"):
                p = Path(root) / rel
                if p.is_file():
                    return str(p)
    return None


CACHE_MIB = "1024"      # v0.57.0 : mémoire vive gardée pour d'anciennes demandes ; llama-server en prend 8 Go sinon


def environment(path=None):
    """Environnement du moteur d'Atlas. Avec ``path`` (dossier de données), v0.9.9 ajoute le choix de carte
    graphique enregistré dans gpu.json (carte précise, processeur seul, moteur AMD Vulkan ou ROCm)."""
    env = dict(os.environ)
    if path is not None:
        from . import gpu
        env = gpu.apply(env, gpu.load(path))
        if (Path(path) / PENDING).is_file():
            env["OLLAMA_NOPRUNE"] = "1"      # v0.27.0 : sinon Ollama efface le téléchargement à reprendre
    env.update(OLLAMA_HOST=f"127.0.0.1:{PORT}", OLLAMA_NO_CLOUD="1")
    env.setdefault("LLAMA_ARG_CACHE_RAM", CACHE_MIB)     # Ollama transmet son environnement à llama-server
    return env


MAPPED = {"off": False}  # v0.75.1 : posé au démarrage du moteur (voir ``unmapped``)


def unmapped(path, data):
    """Sous Windows, llama.cpp garde tout le fichier de l'IA ouvert en mémoire, même quand elle est entière sur la carte graphique : une IA de
    12 Go prend alors 12 Go de mémoire vive pour rien. ``use_mmap`` à faux le fait lire puis fermer. Toutes les demandes doivent le dire : un
    réglage différent recharge l'IA. Sans carte graphique, le fichier ouvert reste le meilleur choix : Windows peut le relire du disque."""
    if not MAPPED["off"] or path not in ("/api/chat", "/api/generate") or not data or data.get("keep_alive") == 0 or (data.get("options") or {}).get("num_gpu") == 0:
        return data
    return {**data, "options": {"use_mmap": False, **(data.get("options") or {})}}


def request(path, data=None, timeout=10, method=None):
    data = unmapped(path, data)
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(BASE + path, data=body, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        return paquets.engine_call(lambda: LOCAL.open(req, timeout=timeout), path, body, data, "ollama")
    except urllib.error.HTTPError as exc:
        detail = exc.read(2000).decode("utf-8", "replace")
        raise OllamaError(f"Ollama : erreur HTTP {exc.code}. {detail}") from exc
    except (OSError, urllib.error.URLError) as exc:
        raise OllamaError("Ollama ne répond pas sur le port local 11435. "
                          "Ouvre Diagnostics et clique sur Démarrer le moteur. "
                          "Si Ollama manque, installe-le puis relance Atlas.") from exc


PIDFILE = "ollama.pid"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def port_busy():
    try:
        with request("/api/version", timeout=1):
            return True
    except OllamaError:
        return False


def _output(cmd, timeout=15):
    """Sortie d'une commande système en texte, quel que soit l'encodage de la console Windows (cp850, cp1252…)."""
    try:
        raw = subprocess.run(cmd, capture_output=True, timeout=timeout, creationflags=NO_WINDOW).stdout or b""
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return ""
    for enc in ("utf-8", "oem" if os.name == "nt" else "latin-1", "cp850", "latin-1"):
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("latin-1", "replace")


def _image_name(pid):
    """Nom de l'exécutable d'un processus, en minuscules ('' si inconnu)."""
    try:
        if os.name == "nt":
            out = _output(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"], timeout=10)
            row = out.strip().splitlines()[0] if out.strip() else ""
            return row.split(",")[0].strip('"').lower() if row.startswith('"') else ""
        return Path(f"/proc/{pid}/comm").read_text().strip().lower()
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return ""


def listening_pids(port=PORT):
    """PID des processus qui écoutent sur le port local (Windows : netstat, ailleurs : vide)."""
    if os.name != "nt":
        return []
    out = _output(["netstat", "-ano", "-p", "TCP"])
    pids = []
    for line in out.splitlines():
        cols = line.split()
        # Une ligne en écoute a une adresse distante vide (0.0.0.0:0 ou [::]:0), quelle que soit la langue de Windows.
        if len(cols) >= 5 and cols[1].endswith(f":{port}") and cols[2].endswith(":0") and cols[-1].isdigit():
            if int(cols[-1]) not in pids:
                pids.append(int(cols[-1]))
    return pids


def _kill(pid):
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True,
                           timeout=15, creationflags=NO_WINDOW)
        else:
            import signal
            os.kill(pid, signal.SIGTERM)
    except (OSError, subprocess.TimeoutExpired):
        pass


def reclaim_orphan(path, wait=15):
    """Arrête un moteur Ollama laissé par une session Atlas précédente sur le port 11435.

    Seul un processus dont l'exécutable s'appelle ollama est arrêté : jamais un programme inconnu.
    Renvoie True si le port est libre ensuite."""
    # Windows : seul le processus qui écoute vraiment sur 11435 est visé (jamais l'Ollama de l'utilisateur sur 11434).
    # Ailleurs : le PID que nous avons nous-mêmes enregistré au lancement.
    candidates = listening_pids()
    if os.name != "nt":
        try:
            candidates.append(int((Path(path) / PIDFILE).read_text().strip()))
        except (OSError, ValueError):
            pass
    killed = False
    for pid in dict.fromkeys(candidates):
        if pid != os.getpid() and _image_name(pid).startswith("ollama"):
            _kill(pid); killed = True
    if not killed:
        return False
    end = time.monotonic()+wait
    while time.monotonic() < end:
        if not port_busy():
            return True
        time.sleep(0.5)
    return False


def bind_to_parent(proc):
    """Windows : place le moteur dans un « job » fermé avec Atlas, pour qu'il ne survive pas à sa fermeture.

    v0.57.0 : le job impose aussi une priorité sous la normale, enfants compris. Sans cela, Ollama lance llama-server
    au-dessus de la normale et il passe avant la barre des tâches."""
    if os.name != "nt" or proc is None:
        return False
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateJobObjectW.restype = wintypes.HANDLE
        k32.OpenProcess.restype = wintypes.HANDLE

        class Basic(ctypes.Structure):
            _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("LimitFlags", wintypes.DWORD),
                        ("c", ctypes.c_size_t), ("d", ctypes.c_size_t), ("e", wintypes.DWORD),
                        ("f", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("h", wintypes.DWORD)]

        class Io(ctypes.Structure):
            _fields_ = [(n, ctypes.c_uint64) for n in ("r", "w", "o", "rb", "wb", "ob")]

        class Extended(ctypes.Structure):
            _fields_ = [("Basic", Basic), ("Io", Io), ("ProcessMemoryLimit", ctypes.c_size_t),
                        ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                        ("PeakJobMemoryUsed", ctypes.c_size_t)]

        job = k32.CreateJobObjectW(None, None)
        if not job:
            return False
        info = Extended()
        info.Basic.LimitFlags = 0x2000 | 0x20  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | JOB_OBJECT_LIMIT_PRIORITY_CLASS
        info.Basic.PriorityClass = 0x4000      # BELOW_NORMAL_PRIORITY_CLASS
        if not k32.SetInformationJobObject(wintypes.HANDLE(job), 9, ctypes.byref(info), ctypes.sizeof(info)):
            return False
        handle = k32.OpenProcess(0x0001 | 0x0100, False, proc.pid)  # TERMINATE | SET_QUOTA
        if not handle:
            return False
        ok = bool(k32.AssignProcessToJobObject(wintypes.HANDLE(job), wintypes.HANDLE(handle)))
        k32.CloseHandle(wintypes.HANDLE(handle))
        _JOBS.append(job)  # le handle reste ouvert tant qu'Atlas vit ; sa fermeture arrête le moteur
        return ok
    except Exception:
        return False


_JOBS = []
BACKUP = "atlas-secours:"        # v0.28.0 : ancienne version gardée pendant une mise à jour, jamais montrée


def model_is_local(model):
    name = str(model.get("name", model.get("model", ""))).lower()
    return bool(name) and not any(x in name for x in ("-cloud", ":cloud", "cloud/")) and not (
        model.get("remote_host") or model.get("remote_model") or model.get("details", {}).get("remote_host")
    )


class Engine(Installer):
    hub = None          # v0.28.0 : catalogue ouvert, branché par le serveur
    originals = None    # v0.28.0 : fichiers d'origine
    tight = place.Tight()                  # v0.71.0 : réglages réduits quand la mémoire est pleine
    memory_note = ""
    loading = False                        # une demande est partie, rien n'est encore écrit
    card_space = staticmethod(lambda: None)      # {"free": Go libres sur la carte, "holders" et "ram": [(programme, Go)]}, branché par le serveur
    tell = staticmethod(lambda _: None)    # v0.71.0 : dit à la personne ce qui se passe pendant un chargement difficile
    threads = staticmethod(lambda: 0)      # v0.68.0 : fils du processeur, selon « Configuration ». 0 : Ollama choisit

    def __init__(self, path):
        self.path = Path(path)
        self.child = None
        self.lock = threading.Lock()
        self.status_message = ""
        self.download = {"active": False, "text": "", "progress": 0}
        self.hw = hardware()
        self.hw_at = time.monotonic()
        self.last_metrics, self.calls = {}, deque(maxlen=20)
        self.tight = place.Tight()
        self.benchmark_result = {}
        self.generation_lock = threading.Lock()
        # v0.9 : bouton « Arrêter » du chat et affichage de la réponse pendant qu'elle s'écrit.
        self.cancel_event = threading.Event()
        self.partial = ""
        self.partial_thinking = ""

    def start(self):
        with self.lock:
            if self.child and self.child.poll() is None:
                return
            self.closing = False
            # Refus de faire confiance à un autre serveur sur ce port :
            # notre propre processus hérite impérativement d'OLLAMA_NO_CLOUD.
            if port_busy():
                # Cas fréquent sous Windows : un moteur lancé par une session Atlas précédente
                # (mise à jour, fermeture brutale) reste ouvert. On l'arrête puis on relance le nôtre.
                try:
                    freed = reclaim_orphan(self.path)
                except Exception:  # ne jamais faire échouer le démarrage ou l'installation sur ce nettoyage
                    freed = False
                if not freed:
                    self.status_message = ("Le port 11435 est occupé par un autre programme que le moteur Atlas. "
                                           "Ferme l'autre instance Atlas (ou ollama.exe dans le Gestionnaire des tâches) et réessaie.")
                    return
            from .stockage import missing
            gone = missing(self.path)
            if gone:                    # v0.32.0 : disque débranché, ne pas laisser le moteur créer un dossier vide
                self.status_message = gone
                return
            from . import gpu
            cards = [*(self.hw.get("gpu") or []), *(self.hw.get("gpu_other") or [])]
            MAPPED["off"] = os.name == "nt" and bool(cards) and gpu.load(self.path)["device"] != "cpu"
            exe = executable()
            if not exe:
                self.status_message = "Ollama non détecté. Installe Ollama pour Windows, puis clique sur Démarrer le moteur."
                return
            self.path.mkdir(parents=True, exist_ok=True)
            with (self.path / "ollama.log").open("ab") as log:
                try:
                    self.child = subprocess.Popen([exe, "serve"], env=environment(self.path),
                        stdout=log, stderr=log, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                    self.status_message = "Démarrage du moteur local…"
                except OSError as exc:
                    self.status_message = f"Démarrage impossible : {exc}"
                    return
            bind_to_parent(self.child)
            try:
                (self.path / PIDFILE).write_text(str(self.child.pid), encoding="ascii")
            except OSError:
                pass
            atexit.register(self.close)

    def ready(self):
        return bool(self.child and self.child.poll() is None)

    # ------------------------------------------------------------------ v0.9.9 : carte graphique
    def gpu_status(self):
        """Choix enregistré, cartes vues par Ollama, répartition GPU/processeur des modèles chargés et conseils."""
        from . import gpu
        cfg = gpu.load(self.path)
        seen = gpu.read_log_devices(self.path) if self.ready() else []
        if seen:
            before = [d.get("key") for d in cfg["known"]]
            gpu.remember(cfg, seen)
            if [d.get("key") for d in cfg["known"]] != before:
                gpu.save(self.path, cfg)
        loaded, ps_error = [], ""
        if self.ready():
            try:
                with request("/api/ps", timeout=3) as r:
                    loaded = gpu.placement(json.load(r))
            except (OllamaError, OSError, ValueError) as exc:
                ps_error = str(exc)[:200]
        hw = self.refresh_hardware()
        amd = [{"name": g["name"], "vram": g.get("vram", 0), **g.get("support", {})}
               for g in hw.get("gpu_other", []) if g.get("vendor") == "amd"]
        return {"config": {k: v for k, v in cfg.items() if k != "known"}, "devices": cfg["known"], "active": seen,
                "loaded": loaded, "ps_error": ps_error, "amd": amd, "nvidia": hw.get("gpu", []),
                "torch_profile": gpu.torch_profile(hw), "env": gpu.ollama_env(cfg), "running": self.ready()}

    def configure_gpu(self, data):
        """Enregistre le choix puis redémarre le moteur pour l'appliquer (refusé pendant une génération)."""
        from . import gpu
        if not self.generation_lock.acquire(False):
            raise ValueError("Atlas est en train de répondre : réessaie après la réponse.")
        try:
            gpu.configure(self.path, data)
            was = self.ready()
            if was or data.get("restart") is True:
                self.restart()   # moteur Ollama seulement : le processus neuronal éventuel continue
        finally:
            self.generation_lock.release()
        return self.gpu_status()

    def refresh_hardware(self, force=False):
        if force or time.monotonic()-self.hw_at>30:
            from . import gpu
            self.hw=hardware();self.hw_at=time.monotonic()
            self.hw["kv8"]=bool(gpu.load(self.path).get("memory_saver"))      # v0.63.0 : contexte en 8 bits, donc deux fois plus long à place égale
        return self.hw

    def model_items(self):
        if not self.ready():
            raise OllamaError(self.status_message or "Le moteur local n’est pas démarré.")
        # Juste après un téléchargement, Ollama relit le gros fichier du modèle avant de répondre (vu sous Windows : plus de 3 s).
        # Sans cette patience, Atlas croirait un instant qu'aucune IA n'est installée.
        with request("/api/tags", timeout=20) as r:
            return [m for m in json.load(r).get("models", []) if model_is_local(m) and not m["name"].startswith(BACKUP)]

    def tags(self):
        return [m["name"] for m in self.model_items()]

    def tiny(self, name):
        """v0.71.0 : une toute petite IA perd le fil sous de longues consignes ; Atlas lui en donne de courtes. Au moindre doute, non."""
        try:
            row = next((m for m in self.model_items() if m["name"] == name), None)
        except (OllamaError, OSError, ValueError):
            return False
        if not row:
            return False
        said = re.fullmatch(r"([\d.]+) ?([MB])", str((row.get("details") or {}).get("parameter_size") or ""))
        if said:
            return float(said[1]) * (1e6 if said[2] == "M" else 1e9) <= TINY
        return 0 < float(row.get("size", 0) or 0) <= TINY * 0.6      # poids en 4 bits : un peu plus d'un demi-octet par paramètre

    def resolve(self, requested, ctx=0, predict=0):
        items=self.model_items();hw=self.refresh_hardware()
        if requested in ("", "auto"):
            model,prof=select_installed(items,hw)
        else:
            row=next((x for x in items if x["name"]==requested),None)
            if row is None:raise OllamaError("Modèle absent ou non local.")
            model=requested;size=float(row.get("size",0) or 0)/1e9 or MODELS.get(model,{}).get("gb",0)
            prof=model_profile(hw,size)
        chosen_ctx=ctx or prof["ctx"]; chosen_pred=predict or prof["predict"]
        chosen_ctx=self.tight.cap(model,chosen_ctx)
        chosen_pred=min(chosen_pred,max(512,chosen_ctx//2))
        return model,chosen_ctx,chosen_pred,prof

    def status(self):
        self.refresh_hardware()
        common={"hardware":self.hw,"download":dict(self.download),"catalog":MODELS,
                "metrics":self.last_metrics,"benchmark":self.benchmark_result,"auto":{}}
        try:
            items=self.model_items();models=[x["name"] for x in items]
            if items:
                name,profile=select_installed(items,self.hw)
                common["auto"]={"model":name,**profile}
            return {**common,"connected":True,"models":models,"message":"Moteur local connecté, cloud désactivé"}
        except (OllamaError,OSError,ValueError) as exc:
            return {**common,"connected":False,"models":[],"message":str(exc)}

    MAX_CONTINUATIONS = 4        # demandes internes d'Atlas (examens, fiches…)
    restarts = set()             # v0.72.0 : IA qui ne savent pas allonger leur propre message, retenues jusqu'au redémarrage
    leads = {}                  # v0.72.0 : réflexion vide à remettre devant la suite, vérifiée par le compte de tokens du moteur
    ENDLESS = 400                # v0.63.1 : réponses du chat ; on s'arrête quand l'IA a fini, ce plafond n'est qu'une sécurité
    FULL = ("Le contexte de l'IA est plein : la discussion, les consignes et les fichiers dépassent {ctx} tokens. "
            "Commence une nouvelle conversation, joins moins de texte, ou choisis un « Contexte maximal » plus grand dans "
            "« Diagnostics & modèles » > « Réglages avancés » > « Capacité de génération ».")

    @staticmethod
    def _overflow(exc):
        low = str(exc).lower()
        return "context" in low and ("exceed" in low or "too long" in low)

    def _continue(self, payload, messages, content, final, num_ctx, num_predict, rounds_max, lead="", finish=False):
        """Suites d'une réponse coupée : (texte, dernier état, nombre de suites, raison d'un arrêt anormal).
        v0.72.0 : l'IA allonge son propre message (``suites.resume``). ``lead`` : réflexion vide à remettre devant.
        ``finish`` : une IA qui s'arrête au milieu d'un bloc de code est relancée, trois fois au plus sans progrès."""
        model, rounds, tries, revived = payload["model"], 0, 0, 0
        base, start, whole, spent = messages, 0, True, dict(final)
        taken, fallback = suites.used(final, messages, content), None
        exact = model not in self.restarts
        def result(reason=""):
            return content, {**final, **{k: spent.get(k, 0) for k in self.SPENT}}, rounds, reason
        while rounds < rounds_max:
            cut = final.get("done_reason") == "length"
            if not cut and not (finish and exact and final.get("done_reason") == "stop" and suites.open_fence(content)):
                break
            if not cut:
                tries, revived = tries + 1, revived + 1
                if tries > 3 or revived > 12:
                    content = fallback if fallback is not None and len(fallback) > len(content) else content
                    complete = suites.balanced(content)
                    self._cut = "" if complete else suites.cut(content)
                    content = suites.close(content)
                    return result("" if complete else suites.OPEN)
                if tries == 2 and "\n" in content and not content.endswith("\n"):
                    fallback, content = content, content[:content.rfind("\n") + 1]        # l'IA réécrit sa ligne coupée
            self.last_activity = time.monotonic()          # une longue réponse n'est pas un PC au repos
            num_ctx = self.tight.cap(model, num_ctx)
            reread = False
            if exact:
                if num_ctx - taken < min(suites.TIGHT, num_predict):
                    (base, start), whole, reread = suites.anchor(messages, content, num_ctx), False, True
                ask = {**payload, "messages": suites.resume(base, content, start, lead)}
                if "think" in ask:
                    ask["think"] = False
            else:
                whole = whole and suites.fits(max(0, taken - int(final.get("eval_count", 0) or 0)), content, num_ctx, num_predict)
                ask = {**payload, "messages": suites.follow(messages, content, num_ctx, num_predict, whole)}
            if not whole:
                ask.pop("tools", None)
            self.tell("Longue réponse : Atlas relit la fin du texte, puis écrit la suite…" if reread or not exact
                      else "Longue réponse : Atlas écrit la suite…")
            try:
                more, after = self._generate(ask, prefix=content)
            except OllamaError as exc:
                if whole and self._overflow(exc):
                    whole, taken = False, num_ctx          # estimation trop optimiste : on relit moins
                    continue
                return result(self.FULL.format(ctx=num_ctx) if self._overflow(exc) else str(exc))
            rounds, final = rounds + 1, after
            for key in self.SPENT:
                spent[key] = int(spent.get(key, 0) or 0) + int(after.get(key, 0) or 0)
            if exact and rounds == 1 and suites.restarted(content, more):
                self.restarts.add(model)                   # cette IA ne sait pas allonger son message : ancienne méthode
                self.partial = content
                exact, whole, base, start = False, True, messages, 0
                if after.get("done_reason") != "cancel":
                    final = {**after, "done_reason": "length"}
                continue
            if exact and whole and "think" in payload and final.get("prompt_eval_count"):
                lead = self.leads[model] = suites.checked(lead, int(after.get("context_used") or after["prompt_eval_count"]) - taken)
            taken = suites.used(after, ask["messages"], more)
            if exact:
                kept = suites.tidy(content, more)
                if kept != more:
                    more, final = kept, {**after, "done_reason": "stop"}
            if not more.strip():
                if cut:
                    break
                continue
            if after.get("done_reason") == "length":
                at = suites.repeated(content, more)
                if at >= 0:
                    content = content + more[:at] if exact else suites.join(content, more[:at])
                    return result("L'IA se répétait : Atlas l'a arrêtée et a enlevé la répétition.")
            content = content + more if exact else suites.join(content, more)
            if len(more) >= 200:
                tries, fallback = 0, None
        return result()

    calls = deque(maxlen=20)          # v0.81.0 : durées des derniers appels, voir chat()
    SPENT = ("eval_count", "eval_duration", "total_duration", "load_duration")

    STOPPED = "[Réponse arrêtée par l'utilisateur.]"

    @contextlib.contextmanager
    def _answers(self, payload, timeout):
        """Morceaux de réponse, au format d'Ollama, venus du moteur de cette IA. Sortir du bloc arrête la génération."""
        if self.is_llama(payload["model"]):
            with contextlib.closing(self.llama.stream(payload, timeout)) as parts:
                yield parts
            return
        self.make_room(payload["model"])
        with request("/api/chat", {**payload, "stream": True}, timeout=timeout) as r:
            yield (json.loads(line) for line in r if line.strip())

    def _generate(self, payload, timeout=900, prefix=""):
        """Écrit un morceau. v0.71.0 : si l'IA ne trouve pas sa place en mémoire, Atlas la recharge autrement (``place``)."""
        model, options, said = payload["model"], self.tight.get(payload["model"]), ""
        if options:
            if options["num_ctx"] < place.needed(payload):         # cette demande est plus longue que la précédente
                options = {**options, "num_ctx": payload["options"]["num_ctx"]}
            options = {**options, "num_ctx": min(options["num_ctx"], payload["options"]["num_ctx"])}
        else:
            try:
                options, said = self._fit(payload)
            except place.NoRoom as exc:
                raise OllamaError(self._full(model, "n'a pas été chargée")) from exc
        first = {**payload, "options": {**payload["options"], **options}}
        cancel, gone = getattr(self, "cancel_event", None), ("", {"done_reason": "cancel"})
        stopped = lambda: cancel is not None and cancel.is_set()
        if said:
            self.tell(f"Carte graphique presque pleine : {said}…")
        try:
            result = self._stream(first, timeout, prefix)
            if said:
                self._keep(model, options, said)
            return result
        except OllamaError as exc:
            if stopped():
                return gone                                        # chargement coupé par « Tout arrêter » ou la protection du PC
            if self._wrote or not place.is_full(exc):
                raise
            error = exc
        self.tight.forget(model)
        self.tell("Mémoire pleine : Atlas libère la carte graphique…")
        others = [n for n in self.loaded_names() if n and n != model]
        self.release_ollama()
        if self.llama is not None and not self.is_llama(model):
            self.llama.stop()
        rows = [({}, "")] if others else []
        layers, size = (0, 0) if self.is_llama(model) else self._layers(model)
        free = float(self.refresh_hardware(force=True).get("ram_free", 0) or 0)
        # 2 Go restent à Windows : mieux vaut un message clair qu'un PC figé.
        rows += place.attempts(first, layers if options.get("num_gpu") != 0 else 0, free >= size / 2 + 2, free >= size + 2)
        for more, said in rows:
            if stopped():
                return gone
            self.tell("Mémoire pleine : nouvel essai" + (f", {said}…" if said else "…"))
            now = {**options, **more}
            try:
                result = self._stream({**payload, "options": {**payload["options"], **now}}, timeout, prefix)
            except OllamaError as exc:
                if stopped():
                    return gone
                if self._wrote or not place.is_full(exc):
                    raise
                error = exc
                continue
            if more:
                self._keep(model, {"num_ctx": payload["options"]["num_ctx"], **now}, said)
            return result
        raise OllamaError(self._full(model, "n'a pas pu se charger, même après avoir libéré les IA d'Atlas"
                                     + (" et réduit ses réglages" if any(o for o, _ in rows) else ""))) from error

    def _full(self, model, what):
        free = float(self.refresh_hardware(force=True).get("ram_free", 0) or 0)
        return (f"La mémoire est pleine : {model} {what}. Il reste {place.go(free)} Go de mémoire vive." + place.culprits(self.card_space())
                + " Ferme les programmes lourds, puis réessaie, ou choisis une IA plus petite dans « Mes IA installées ».")

    def _keep(self, model, options, said):
        self.tight.keep(model, options)
        self.memory_note = f"La carte graphique manque de place : {said}.{place.culprits(self.card_space())} Ferme les jeux et les programmes lourds pour retrouver la vitesse normale."

    def _fit(self, payload):
        """Avant un chargement : (réglages réduits, phrase) si d'autres programmes occupent trop la carte, sinon ({}, "").
        Sans cela, le chargement déborde dans la mémoire vive, la remplit, puis échoue après une minute et demie."""
        model, ctx = payload["model"], int(payload["options"].get("num_ctx", 8192))
        if self.is_llama(model):
            return {}, ""
        space = self.card_space()
        if not space:
            return {}, ""
        try:
            with request("/api/ps", timeout=5) as r:
                loaded = json.load(r).get("models") or []
        except (OllamaError, OSError, ValueError):
            return {}, ""
        if any(m.get("name") == model and int(m.get("context_length") or ctx) >= ctx for m in loaded):
            return {}, ""                                          # déjà en mémoire
        ours = sum(float(m.get("size_vram") or 0) for m in loaded) / 2 ** 30       # Ollama les retire si la place manque
        if self.llama is not None and self.llama.alive():
            return {}, ""                                          # il rend sa place juste avant, sans qu'on sache combien
        layers, size = self._layers(model)
        ram = float(self.refresh_hardware(force=True).get("ram_free", 0) or 0)
        return place.fit(payload, layers, size, space["free"] + ours, ram, bool(getattr(self, "hw", {}).get("kv8")))

    def abort_load(self):
        """Coupe un chargement que la demande d'arrêt ne peut pas interrompre : le moteur est fermé avec ses enfants, puis relancé."""
        if not self.loading or not self.ready():
            return False
        _kill(self.child.pid)
        self.restart()
        return True

    def _layers(self, model):
        """(couches, taille en Go) d'une IA d'Ollama ; (0, 0) si le moteur ne les donne pas."""
        try:
            with request("/api/show", {"model": model}, timeout=10) as r:
                info = json.load(r).get("model_info") or {}
            layers = next((int(v) for k, v in info.items() if k.endswith(".block_count")), 0)
            return layers, next((float(m.get("size", 0) or 0) / 1e9 for m in self.model_items() if m["name"] == model), 0)
        except (OllamaError, OSError, ValueError, TypeError):
            return 0, 0

    def _stream(self, payload, timeout=900, prefix=""):
        """Génération en flux : le délai s'applique entre deux morceaux, pas à toute la réponse,
        donc une longue réponse sur CPU ne « plante » plus au bout de 10 minutes.
        `prefix` (texte déjà écrit) n'est donné que pour la réponse visible : elle est alors
        recopiée au fil de l'eau dans self.partial. Si cancel_event est posé, le flux est fermé
        et le morceau déjà reçu est rendu avec done_reason="cancel"."""
        parts, thinks, calls, final = [], [], [], {}
        cancel = getattr(self, "cancel_event", None)
        show = prefix is not None and not payload.get("format")
        self.gen_thinking = ""
        if self.hub is not None and self.hub.mode != "equilibre":
            payload = {**payload, "keep_alive": "2m" if self.hub.mode == "eco" else "30m"}     # v0.28.0 : modes Économique et Performance
        self._wrote, self.loading = False, True
        try:
            with self._answers(payload, timeout) as r:
                for data in r:
                    if cancel is not None and cancel.is_set():
                        final = {"done_reason": "cancel"}
                        break
                    if data.get("error"):
                        raise OllamaError(str(data["error"]))
                    msg = data.get("message", {})
                    self._wrote, self.loading = True, False
                    parts.append(msg.get("content", ""))
                    if msg.get("tool_calls"):
                        calls.extend(msg["tool_calls"])   # v0.9.7 : appels d'outils (connecteurs MCP)
                    if msg.get("thinking"):
                        thinks.append(msg["thinking"])   # v0.9.3 : mode réflexion (champ séparé d'Ollama)
                    if show:
                        self.partial = (prefix or "") + "".join(parts)
                        if thinks:
                            self.partial_thinking = "".join(thinks)
                    if data.get("done"):
                        final = data
        finally:
            self.loading = False
        self.gen_thinking = "".join(thinks)
        self.gen_tool_calls = calls
        return "".join(parts), final

    def chat(self, model, messages, *, json_mode=False, num_ctx=8192, num_predict=2048, think=False, tools=None, endless=False):
        """think=True (v0.9.3, mode réflexion) : le modèle réfléchit avant de répondre ; la réflexion est
        rangée dans self.last_thinking. Si le modèle ne sait pas réfléchir, Atlas répond sans réflexion
        et le signale dans self.think_note. endless=True (v0.63.1, réponses du chat) : la suite est demandée jusqu'à la fin."""
        think = bool(think) and not json_mode
        self.last_thinking, self.think_note, self.last_tool_calls, self.tools_note = "", "", [], ""
        self.memory_note = ""
        if model not in self.tags():
            raise OllamaError("Modèle absent ou non local. Télécharge un modèle dans Diagnostics.")
        payload = {"model": model, "messages": messages,
                   "options": {"num_ctx": num_ctx, "temperature": 0.1 if json_mode else 0.5,
                               "num_predict": num_predict}}
        if self.threads():
            payload["options"]["num_thread"] = self.threads()      # v0.68.0 : part du processeur choisie dans « Configuration »
        if json_mode:
            payload["format"] = "json"
        if tools and not json_mode:
            payload["tools"] = list(tools)
        # Les modèles Atlas sont des Qwen3 : sans cela, la « réflexion » cachée consomme les tokens de la réponse.
        qwen3 = model.startswith(("qwen3", "atlas-dense", "atlas-moe")) or model in UNCENSORED or (
            "/" in model and "thinking" in self.capabilities(model))      # v0.28.0 : IA du catalogue ouvert
        if qwen3:
            payload["think"] = False
        if think or (qwen3 and "/" in model and not json_mode and self.loud(model)):
            payload["think"] = True
            # La réflexion consomme aussi des tokens : on lui laisse de la place sans dépasser le contexte.
            payload["options"]["num_predict"] = min(max(num_predict * 2, 4096), max(num_predict, num_ctx - 1024))
        cancel = getattr(self, "cancel_event", None)
        if cancel is not None and cancel.is_set():
            if json_mode:
                raise OllamaError("Génération arrêtée par l'utilisateur.")
            return self.STOPPED
        with self.generation_lock:
            if not json_mode:
                self.partial = ""
                self.partial_thinking = ""
            content = final = None
            for _ in range(3):
                try:
                    content, final = self._generate(payload, prefix=None if json_mode else "")
                    break
                except OllamaError as exc:
                    low = str(exc).lower()
                    if payload.get("tools") and "tools" in low:
                        # « does not support tools » : réponse sans connecteurs, signalée (v0.9.7).
                        self.tools_note = "Ce modèle ne sait pas utiliser les outils des connecteurs : réponse sans connecteur."
                        payload = {k: v for k, v in payload.items() if k != "tools"}
                    elif payload.get("think") and "think" in low:
                        # « does not support thinking » : on répond quand même, sans réflexion.
                        self.think_note = "Ce modèle ne sait pas réfléchir avant de répondre : réponse directe."
                        payload = {k: v for k, v in payload.items() if k != "think"}
                        payload["options"] = {**payload["options"], "num_predict": num_predict}
                    elif self._overflow(exc):
                        raise OllamaError(self.FULL.format(ctx=num_ctx)) from exc
                    else:
                        raise
            if final is None:
                raise OllamaError("Le modèle a refusé la requête.")
            # v0.81.0 : chaque appel d'une réponse, pour le chronomètre des routes. Les suites d'une longue réponse n'y sont pas.
            self.calls.append({"json": bool(json_mode), "load": int(final.get("load_duration", 0) or 0) / 1e9, "read": int(final.get("prompt_eval_duration", 0) or 0) / 1e9})
            self.last_thinking = getattr(self, "gen_thinking", "") if think else ""
            self.last_tool_calls = list(getattr(self, "gen_tool_calls", []) or [])
            if self.last_tool_calls:
                final = {**final, "done_reason": final.get("done_reason") if final.get("done_reason") == "cancel" else "tool_calls"}
            starved = (payload.get("think") and not json_mode and not self.last_tool_calls and not content.strip()
                       and final.get("done_reason") == "length")
            if think:
                payload = {k: v for k, v in payload.items() if k != "think"}   # les suites ne réfléchissent plus
                if qwen3:
                    payload["think"] = False
            lead = self.leads.get(model, suites.lead(model)) if qwen3 else ""
            if starved:
                # v0.72.0 : la réflexion a pris toute la place. Atlas demande la réponse sans elle, au lieu de « Réponse vide ».
                self.tell("La réflexion a pris toute la place : Atlas écrit la réponse directement…")
                self.think_note = "La réflexion a pris toute la place : Atlas a écrit la réponse sans la terminer."
                first = final
                ask = {**payload, "think": False, "options": {**payload["options"], "num_predict": num_predict}}
                if lead:
                    ask["messages"] = suites.resume(messages, "", 0, lead)
                content, final = self._generate(ask, prefix="")
                content = suites.tidy("", content)
                final = {**final, **{k: int(first.get(k, 0) or 0) + int(final.get(k, 0) or 0) for k in self.SPENT if k != "eval_count"}}
            rounds, broken, self._cut = 0, "", ""
            if not json_mode and content:
                content, final, rounds, broken = self._continue(payload, messages, content, final, num_ctx, num_predict,
                                                                self.ENDLESS if endless else self.MAX_CONTINUATIONS, lead, endless)
            tokens = int(final.get("eval_count", 0) or 0)
            self.last_metrics = {**generation_metrics(final, model), "continuations": rounds, "tokens": tokens,
                                 "truncated": final.get("done_reason") == "length",
                                 "cancelled": final.get("done_reason") == "cancel"}
        if self.last_metrics["cancelled"]:
            if json_mode:
                raise OllamaError("Génération arrêtée par l'utilisateur.")
            return (suites.close(content).rstrip() + "\n\n" if content.strip() else "") + self.STOPPED + suites.cut(content)
        if not content and not self.last_tool_calls:
            raise OllamaError(final.get("error", "Réponse vide du modèle."))
        if broken:
            content = suites.close(content) + "\n\n[Réponse incomplète. " + broken + "]" + (self._cut or suites.cut(content))
        elif self.last_metrics["truncated"] and not json_mode:
            content = suites.close(content) + "\n\n[Réponse encore incomplète après plusieurs suites : écris « continue » pour obtenir la fin.]" + suites.cut(content)
        return content

    def capabilities(self, model):
        """Capacités annoncées par le moteur (/api/show pour Ollama) : « vision », « thinking », « tools »… (v0.9.4).
        Liste vide si le moteur ne répond pas ; résultat gardé en cache par modèle."""
        if self.is_llama(model):
            return self.llama.capabilities(model) if self.llama else []
        cache = self.__dict__.setdefault("_caps", {})
        if model in cache:
            return cache[model]
        try:
            with request("/api/show", {"model": model}, timeout=10) as r:
                caps = [str(c) for c in json.load(r).get("capabilities", []) or []]
        except Exception:
            return []
        cache[model] = caps
        return caps

    def vision_models(self):
        """Modèles installés qui voient, du plus léger au plus lourd."""
        try:
            items = self.model_items()
        except Exception:
            return []
        rows = [x for x in items if not is_uncensored(x.get("name")) and "vision" in self.capabilities(x.get("name", ""))]
        return [x["name"] for x in sorted(rows, key=lambda x: float(x.get("size", 0) or 0))]

    def embed(self, model, texts, timeout=120):
        """Vecteurs d'embeddings locaux (modèle Ollama installé). Sur le processeur : la carte graphique garde l'IA du chat en mémoire."""
        model = next((t for t in self.tags() if t in (model, model + ":latest")), "")      # Ollama ajoute « :latest » au nom demandé
        if not model:
            raise OllamaError("Modèle d'embeddings absent : « Indexer les skills et agents » le télécharge.")
        out = []
        for i in range(0, len(texts), 32):
            with request("/api/embed", {"model": model, "input": texts[i:i+32], "options": {"num_gpu": 0}}, timeout=timeout) as r:
                out.extend(json.load(r).get("embeddings", []))
        return out

    def benchmark(self,model="auto"):
        model,ctx,pred,profile=self.resolve(model)
        text=self.chat(model,[{"role":"user","content":"Explique en français, en 120 mots environ, comment une fonction de tri compare des éléments. Donne un exemple simple."}],num_ctx=min(ctx,4096),num_predict=192)
        self.benchmark_result={**self.last_metrics,"estimated_fit":profile["fit"],"test":"génération courte, 192 tokens maximum","preview":text[:300]}
        return self.benchmark_result

    def pull(self, name):
        if name not in MODELS and name not in UNCENSORED:
            raise OllamaError("Choisis un modèle dans le catalogue local.")
        self.ensure()
        self.launch({"kind": "modele", "name": name}, f"Téléchargement de {name}…")

    def restart(self):
        """Arrête le moteur (même s'il ne répond plus) puis le relance. Un téléchargement en cours reprend tout seul."""
        Engine.close(self)
        self.child = None
        self.start()

    def loaded_names(self):
        """IA en mémoire en ce moment, tous moteurs confondus."""
        names = []
        try:
            with request("/api/ps", timeout=3) as r:
                names = [m.get("name", "") for m in json.load(r).get("models", [])]
        except (OllamaError, OSError, ValueError):
            pass
        return names + ([self.llama.name] if self.llama and self.llama.alive() and self.llama.name else [])

    def warm(self, name):
        """Charge une IA en mémoire sans lui poser de question : la première réponse sera plus rapide."""
        with self.generation_lock:
            if self.is_llama(name):
                self.cancel_event.clear()
                self.llama.load(name, 0)
                return
            self.make_room(name)
            with request("/api/generate", {"model": name, "stream": False, "keep_alive": "30m"}, timeout=600):
                pass

    def holds(self, name, ctx):
        """L'IA est déjà en mémoire avec assez de contexte : il n'y a rien à préparer. En cas de doute, vrai."""
        if self.is_llama(name):
            return True
        try:
            with request("/api/ps", timeout=3) as r:
                return any(m.get("name") == name and int(m.get("context_length") or ctx) >= ctx for m in json.load(r).get("models") or [])
        except (OllamaError, OSError, ValueError):
            return True

    def prepare(self, name, ctx):
        """v0.81.0 : charge l'IA avec les réglages exacts de la réponse qui va suivre ; avec d'autres, le moteur la rechargerait."""
        with self.generation_lock:
            payload = {"model": name, "messages": [], "options": {"num_ctx": ctx, **({"num_thread": self.threads()} if self.threads() else {})}}
            options = self.tight.get(name) or self._fit(payload)[0]
            self.make_room(name)
            keep = {} if self.hub is None or self.hub.mode == "equilibre" else {"keep_alive": "2m" if self.hub.mode == "eco" else "30m"}
            with request("/api/generate", {"model": name, "stream": False, "options": {**payload["options"], **options}, **keep}, timeout=300):
                pass

    def release_ollama(self):
        """Demande à Ollama de rendre la mémoire des IA chargées."""
        if self.ready():
            try:
                with request("/api/ps", timeout=5) as r:
                    names = [m.get("name") or m.get("model") for m in json.load(r).get("models", [])]
                for name in filter(None, names):
                    with request("/api/generate", {"model": name, "keep_alive": 0, "stream": False}, timeout=30):
                        pass
            except (OllamaError, OSError, ValueError):
                pass

    def close(self):
        self.closing = True
        if self.llama is not None:
            self.llama.stop()
        if self.ready():
            self.child.terminate()
            try:
                self.child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.child.kill()
        try:
            (self.path / PIDFILE).unlink()
        except OSError:
            pass
