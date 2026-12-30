"""Second moteur des IA (v0.29.0) : le ``llama-server`` officiel de llama.cpp, pour les IA qu'Ollama ne sait pas installer.

- Atlas le choisit tout seul : IA découpée en plusieurs fichiers, rangée dans un sous-dossier, ou fichier GGUF déjà sur le PC ou un autre disque.
- Le moteur (30 Mo) vient de la page officielle de llama.cpp, version et empreinte SHA-256 figées. Il marche avec Vulkan (AMD, NVIDIA, Intel).
- Les IA sont gardées telles que publiées, sous leur vrai nom, dans le dossier « Fichiers d'origine ». Chaque fichier est vérifié par son empreinte.
- Une seule IA à la fois : Ollama rend sa mémoire avant, et ce moteur s'arrête quand une IA d'Ollama doit répondre.
- Il n'écoute que sur 127.0.0.1, avec une clé tirée au hasard.

``stream`` rend les réponses dans le format d'Ollama : le reste d'Atlas n'a pas à savoir quel moteur répond.
"""
import base64
import binascii
import hashlib
import http.client
import json
import os
import platform
import re
import secrets
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from . import gguf_file, gpu
from .installation import Cancelled, read, write
from .neural_live import paquets
from .speech import LLAMA, LLAMA_URL, WINDOWS, free_port, stop_process, unpack

PREFIX = "llama.cpp/"
MINE = "sur-ce-pc"                      # « éditeur » des fichiers ajoutés à la main
CONFIG, LOG = "moteur_llama.json", "llama.log"
HF = "https://huggingface.co"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
CHUNK = 4 << 20
MIN_CTX = 8192                          # évite de recharger l'IA quand une question un peu plus longue arrive
LOADING = 1200                          # secondes : une grande IA sur un disque dur est longue à lire
IDLE = {"eco": 120, "equilibre": 300, "performance": 1800}
LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))        # jamais par un proxy

BUILDS = {
    "windows": ("win-vulkan-x64.zip", 31158109, "3fcf65cb3fcf67e4d8f5aef195891af0b5f789bd2da34deddda16f36cd773b05"),
    "linux": ("ubuntu-vulkan-x64.tar.gz", 29499624, "e5cccb60b9e434a8a45cd838684c584ea2aa761d6d855e194241283645d9095d"),
    "darwin": ("macos-arm64.tar.gz", 17904633, "39eb218b6bc096a6697427407d19c45969eb9e2f7eb4e1d1bb767f7807746c0a"),
}


def is_llama(name):
    return str(name or "").startswith(PREFIX)


def build():
    """Archive officielle pour ce PC, ou None si llama.cpp n'en publie pas."""
    system, machine = platform.system().lower(), platform.machine().lower()
    arm = machine in ("arm64", "aarch64")
    return None if (system == "darwin") != arm else BUILDS.get(system)


def safe_path(name):
    """Chemin publié dans un dépôt, refusé s'il pourrait sortir du dossier de l'IA."""
    parts = str(name).split("/")
    if any(p in ("", ".", "..") or re.search(r'[<>:"\\|?*\x00-\x1f]', p) or p.endswith((" ", ".")) for p in parts):
        raise ValueError("Nom de fichier refusé : " + str(name)[:120])
    return Path(*parts)


def digest_of(path, stop=None, seen=None):
    check = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(CHUNK):
            if stop is not None and stop.is_set():
                raise Cancelled
            check.update(chunk)
            if seen:
                seen(len(chunk))
    return check


def describe(path):
    """Ce que sait faire une IA d'après son en-tête : discuter, réfléchir, utiliser des outils."""
    with open(path, "rb") as f:
        settings, _ = gguf_file.header(f)
    if settings.get("general.type", "model") != "model":
        raise ValueError("Ce fichier n'est pas une IA complète : c'est un complément (vision ou adaptation).")
    template = str(settings.get("tokenizer.chat_template", ""))
    caps = ["completion"]
    if "enable_thinking" in template or "<think>" in template:
        caps.append("thinking")
    if "tools" in template:
        caps.append("tools")
    return str(settings.get("general.architecture", "")), caps


# -------------------------------------------------------------------------------- traduction Ollama <-> llama.cpp
def image_url(data):
    try:
        head = base64.b64decode(str(data)[:32] + "=" * (-len(str(data)[:32]) % 4))
    except (binascii.Error, ValueError):
        head = b""
    kind = "jpeg" if head.startswith(b"\xff\xd8") else "webp" if head[8:12] == b"WEBP" else "gif" if head.startswith(b"GIF8") else "png"
    return {"type": "image_url", "image_url": {"url": f"data:image/{kind};base64,{data}"}}


def messages_for(messages):
    out, waiting, count = [], [], 0
    for m in messages:
        row = {"role": m["role"], "content": m.get("content") or ""}
        if m.get("images"):
            row["content"] = [{"type": "text", "text": row["content"]}, *(image_url(x) for x in m["images"])]
        if m.get("tool_calls"):
            row["tool_calls"], waiting = [], []
            for call in m["tool_calls"]:
                f, count = call.get("function") or {}, count + 1
                args = f.get("arguments")
                waiting.append(f"appel_{count}")
                row["tool_calls"].append({"id": waiting[-1], "type": "function",
                                          "function": {"name": f.get("name", ""), "arguments": args if isinstance(args, str) else json.dumps(args or {}, ensure_ascii=False)}})
        if m["role"] == "tool":
            row["tool_call_id"] = waiting.pop(0) if waiting else "appel_0"
        out.append(row)
    return out


def body_for(payload):
    options = payload.get("options") or {}
    body = {"messages": messages_for(payload["messages"]), "stream": True, "stream_options": {"include_usage": True},
            "max_tokens": int(options.get("num_predict", 1024)), "temperature": options.get("temperature", 0.5)}
    if "think" in payload:
        body["chat_template_kwargs"] = {"enable_thinking": bool(payload["think"])}
    if payload.get("format") == "json":
        body["response_format"] = {"type": "json_object"}
    if payload.get("tools"):
        body["tools"] = payload["tools"]
    return body


def tool_calls(parts):
    """Appels d'outils reçus par morceaux -> forme d'Ollama."""
    out = []
    for _, p in sorted(parts.items()):
        try:
            args = json.loads(p["arguments"] or "{}")
        except ValueError:
            args = {}
        out.append({"function": {"name": p["name"], "arguments": args if isinstance(args, dict) else {}}})
    return out


class LlamaCpp:
    def __init__(self, path, engine=None):
        self.path, self.engine = Path(path), engine
        self.lock = threading.RLock()
        self.proc, self.name, self.ctx, self.key, self.port, self.options = None, "", 0, "", 0, None
        self.shared = None              # v0.48.0 : IA répartie entre plusieurs appareils (atlas/parc)
        if engine is not None:
            engine.llama = self

    # ------------------------------------------------------------------ état
    def config(self):
        c = read(self.path, CONFIG)
        return {"models": c.get("models") if isinstance(c.get("models"), dict) else {}, "old": c.get("old") if isinstance(c.get("old"), dict) else {}}

    def _save(self, **changes):
        with self.lock:
            write(self.path, CONFIG, {**self.config(), **changes})

    def models(self):
        """IA de ce moteur dont tous les fichiers sont là. Un disque débranché les cache sans les oublier."""
        out = {}
        for n, m in self.config()["models"].items():
            if all(f.get("fast") and Path(f["fast"]).is_file() for f in m["files"]):        # v0.32.0 : copie rapide sur ce PC
                out[n] = {**m, "files": [{**f, "path": f["fast"]} for f in m["files"]]}
            elif all(Path(f["path"]).is_file() for f in m["files"]):
                out[n] = m
        return {**out, **(self.shared.models() if self.shared else {})}

    def set_fast(self, name, paths):
        c = self.config()["models"]
        if name not in c:
            raise ValueError("Cette IA n'est plus installée.")
        for f, p in zip(c[name]["files"], paths):
            f["fast"] = p
        self._save(models=c)

    def drop_fast(self, name):
        """Efface la copie rapide. Les fichiers rangés ailleurs ne sont pas touchés."""
        c = self.config()["models"]
        for f in c.get(name, {}).get("files", []):
            p = Path(f.pop("fast", "") or "")
            if p.name and self.path / "copies-rapides" in p.parents:
                p.unlink(missing_ok=True)
                self._tidy(p.parent, self.path)
        self._save(models=c)

    def items(self, shared=True):
        """Mêmes champs que la liste d'Ollama. ``size`` est la place en mémoire, ``disk`` celle sur le disque. ``shared`` : avec l'IA répartie du mini-datacenter."""
        return [{"name": n, "size": sum(f["size"] for f in m["files"] if not f.get("table")), "disk": sum(f["size"] for f in m["files"]),
                 "digest": m["digest"], "atlas_llama": True, **({"reparti": True} if n.startswith(PREFIX + "reparti/") else {})} for n, m in self.models().items() if shared or not n.startswith(PREFIX + "reparti/")]

    def missing(self):
        here = self.models()
        return [n for n in self.config()["models"] if n not in here]

    def capabilities(self, name):
        return list((self.models() if self.shared else self.config()["models"]).get(name, {}).get("caps") or [])

    def paths(self, name):
        return [f["path"] for f in self.config()["models"].get(name, {}).get("files") or []]

    @property
    def folder(self):
        return self.path / "moteur-llama" / LLAMA

    def binary(self):
        exe = self.folder / ("llama-server.exe" if WINDOWS else "llama-server")
        return exe if exe.is_file() else None

    def view(self):
        return {"version": LLAMA, "installed": bool(self.binary()), "possible": bool(build()), "loaded": self.name if self.alive() else "",
                "missing": self.missing(), "count": len(self.config()["models"])}

    # ------------------------------------------------------------------ programme
    def prepare(self, stop=None):
        """Installe le moteur s'il manque. L'ancienne version n'est retirée qu'une fois la nouvelle en place."""
        if self.binary():
            return
        chosen = build()
        if not chosen:
            raise ValueError("Le second moteur (llama.cpp) n'existe pas pour ce type d'ordinateur.")
        name, size, sha = chosen
        root = self.path / "moteur-llama"
        work = root / "nouveau"
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        archive = work / name
        got = 0
        with urllib.request.urlopen(urllib.request.Request(LLAMA_URL + name, headers={"User-Agent": "Atlas-IA"}), timeout=60) as r, archive.open("wb") as out:
            while chunk := r.read(CHUNK // 4):
                if stop is not None and stop.is_set():
                    raise Cancelled
                got += len(chunk)
                if got > size:
                    break
                out.write(chunk)
        if got != size or digest_of(archive).hexdigest() != sha:
            shutil.rmtree(work, ignore_errors=True)
            raise ValueError("Le second moteur reçu est incomplet ou modifié : Atlas ne l'a pas utilisé. Réessaie.")
        unpack(archive, work, name)
        archive.unlink()
        self.stop()
        os.replace(work, self.folder)
        for old in root.iterdir():
            if old != self.folder:
                shutil.rmtree(old, ignore_errors=True)
        if not self.binary():
            raise ValueError("Le second moteur est incomplet : llama-server est absent.")

    def _tail(self):
        """Dernière erreur utile du journal."""
        try:
            lines = (self.path / LOG).read_text(encoding="utf-8", errors="replace").splitlines()[-200:]
        except OSError:
            return ""
        return " | ".join(x.strip()[:200] for x in lines if re.search(r"error|failed|unknown|unable|exception", x, re.I))[:600]

    def alive(self):
        return bool(self.proc and self.proc.poll() is None)

    def stop(self):
        with self.lock:
            proc, self.proc, self.name = self.proc, None, ""
            if proc:
                stop_process(proc)

    def command(self, model, ctx):
        from .ollama import CACHE_MIB
        cfg = gpu.load(self.path)
        args = [str(self.binary()), "-m", model["main"], "--host", "127.0.0.1", "--port", str(self.port), "-np", "1", "-c", str(ctx),
                "--sleep-idle-seconds", str(IDLE.get(self._settings()[1], 300))]
        if model.get("mmproj"):
            args += ["--mmproj", model["mmproj"]]
        threads = getattr(self.engine, "threads", int)()
        if threads:
            args += ["-t", str(threads)]
        env = gpu.apply(os.environ, cfg)
        env.setdefault("LLAMA_ARG_CACHE_RAM", CACHE_MIB)
        if WINDOWS and cfg.get("device") != "cpu":
            env.setdefault("LLAMA_ARG_LOAD_MODE", "none")        # v0.75.1 : ne garde pas l'IA en double en mémoire vive (voir ollama.unmapped)
            env.setdefault("LLAMA_ARG_MMAP", "0")                # la même chose pour une version plus ancienne
        args += model.get("args") or []
        if model.get("args"):
            env["GGML_RPC_NO_RDMA"] = "1"
        if cfg.get("device") == "cpu" and "--device" not in args:
            args += ["--device", "none"]
            env.pop("GGML_VK_VISIBLE_DEVICES", None)
        if cfg.get("memory_saver"):
            args += ["-ctk", "q8_0", "-ctv", "q8_0"]
        return args, env

    def _settings(self):
        """Réglages qui demandent de relancer le moteur quand ils changent."""
        return {k: v for k, v in gpu.load(self.path).items() if k != "known"}, self.engine.hub.mode if self.engine.hub else "", getattr(self.engine, "threads", int)()

    def load(self, name, ctx):
        """Charge cette IA. Sans effet si elle est déjà là avec un contexte suffisant."""
        from .ollama import OllamaError, bind_to_parent
        with self.lock:
            model = self.models().get(name)
            if not model:
                raise OllamaError("Les fichiers de cette IA sont introuvables. Si elle est sur un disque externe ou un NAS, rebranche-le.")
            ctx = max(ctx, MIN_CTX)
            options = (*self._settings(), model.get("args"))
            if self.alive() and self.name == name and self.ctx >= ctx and self.options == options:
                return
            self.stop()
            try:
                self.prepare(getattr(self.engine, "cancel_event", None))
            except (OSError, urllib.error.URLError) as exc:
                raise OllamaError("Le second moteur (llama.cpp) n'a pas pu être installé. Vérifie Internet et la place libre. (Détail : " + str(exc)[:200] + ")") from exc
            self.engine.release_ollama()
            self.key, self.port = secrets.token_hex(16), free_port()
            args, env = self.command(model, ctx)
            with (self.path / LOG).open("wb") as log:
                self.proc = subprocess.Popen(args, stdout=log, stderr=log, stdin=subprocess.DEVNULL, cwd=self.folder, creationflags=NO_WINDOW,
                                             env={**env, "LLAMA_API_KEY": self.key})
            bind_to_parent(self.proc)
            self.name, self.ctx, self.options = name, ctx, options
            end, cancel = time.monotonic() + LOADING, getattr(self.engine, "cancel_event", None)
            while time.monotonic() < end:
                if not self.alive():
                    detail = self._tail()
                    self.stop()
                    raise OllamaError("Le second moteur n'a pas réussi à charger cette IA. " + (detail or "Consulte llama.log."))
                if cancel is not None and cancel.is_set():
                    self.stop()
                    raise Cancelled
                try:
                    with self._open("/health", timeout=3):
                        return
                except OSError:             # 503 tant que l'IA se charge
                    time.sleep(0.4)
            self.stop()
            raise OllamaError("Cette IA met trop de temps à se charger.")

    def _open(self, path, body=None, timeout=900):
        data = None if body is None else json.dumps(body).encode()
        ask = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data, {"Content-Type": "application/json", "Authorization": "Bearer " + self.key})
        return paquets.engine_call(lambda: LOCAL.open(ask, timeout=timeout), path, data, {"model": self.name}, "llama")

    # ------------------------------------------------------------------ réponses
    def stream(self, payload, timeout=900):
        """Réponse à la question, morceau par morceau, comme ``/api/chat`` d'Ollama. Une IA répartie qui perd un appareil reprend là où elle en était."""
        from .ollama import OllamaError
        said = ""
        for left in (2, 1, 0):
            try:
                for piece in self._stream(payload, timeout):
                    said += piece["message"].get("content") or ""
                    yield piece
                return
            except OllamaError:
                if not left or not self.shared or not self.shared.recover(payload["model"]):
                    raise
                if said:
                    before = [m for m in payload["messages"] if not m.get("_debut")]
                    payload = {**payload, "think": False, "messages": [*before, {"role": "assistant", "content": said, "_debut": True}]}

    def _stream(self, payload, timeout=900):
        from .ollama import OllamaError
        begin = time.monotonic()
        try:
            self.load(payload["model"], int((payload.get("options") or {}).get("num_ctx", MIN_CTX)))
        except Cancelled:
            yield {"message": {}, "done": True, "done_reason": "cancel"}
            return
        loading, reason, calls, timing, ended = time.monotonic() - begin, "stop", {}, {}, False
        try:
            with self._open("/v1/chat/completions", body_for(payload), timeout) as r:
                for line in r:
                    if not line.startswith(b"data: ") or line.strip() == b"data: [DONE]":
                        continue
                    data = json.loads(line[6:])
                    if data.get("error"):
                        raise OllamaError(str((data["error"] or {}).get("message", data["error"]))[:500])
                    timing = data.get("timings") or timing
                    for choice in data.get("choices") or []:
                        reason, delta = choice.get("finish_reason") or reason, choice.get("delta") or {}
                        ended = ended or bool(choice.get("finish_reason"))
                        for c in delta.get("tool_calls") or []:
                            part = calls.setdefault(c.get("index", 0), {"name": "", "arguments": ""})
                            part["name"] += (c.get("function") or {}).get("name") or ""
                            part["arguments"] += (c.get("function") or {}).get("arguments") or ""
                        if delta.get("content") or delta.get("reasoning_content"):
                            yield {"message": {"content": delta.get("content") or "", "thinking": delta.get("reasoning_content") or ""}}
            if self.shared and not ended and payload["model"].startswith(PREFIX + "reparti/"):
                raise ConnectionError("moteur arrêté")           # un appareil a disparu : llama-server s'est arrêté au milieu de la réponse
        except urllib.error.HTTPError as exc:
            detail = exc.read(2000).decode("utf-8", "replace")
            raise OllamaError(f"Le second moteur a refusé la question ({exc.code}). {detail}") from exc
        except (OSError, http.client.HTTPException) as exc:
            raise OllamaError("Le second moteur ne répond plus. " + self._tail()) from exc
        ns = lambda key: int(float(timing.get(key) or 0) * 1e6)
        yield {"message": {"tool_calls": tool_calls(calls)} if calls else {}, "done": True, "done_reason": "length" if reason == "length" else "stop",
               "eval_count": int(timing.get("predicted_n") or 0), "eval_duration": ns("predicted_ms"),
               "prompt_eval_count": int(timing.get("prompt_n") or 0), "prompt_eval_duration": ns("prompt_ms"),
               "context_used": int(timing.get("prompt_n") or 0) + int(timing.get("cache_n") or 0),      # v0.72.0 : avec la partie déjà en mémoire
               "load_duration": int(loading * 1e9), "total_duration": int((time.monotonic() - begin) * 1e9)}

    def answer(self, payload):
        """Réponse entière, comme ``/api/chat`` d'Ollama sans flux."""
        content, thinking, last = "", "", {}
        for last in self.stream(payload):
            content += last["message"].get("content", "")
            thinking += last["message"].get("thinking", "")
        return {**last, "message": {"content": content, "thinking": thinking}}

    # ------------------------------------------------------------------ installation
    def fetch(self, job):
        """Télécharge les fichiers de cette IA, vérifie leur empreinte, puis l'ajoute à la liste. Reprend un fichier commencé."""
        name, repo, stop = job["name"], job["repo"], self.engine.stop_download
        with self.lock:
            known = self.config()
        base = Path(job["folder"]) / safe_path(repo)
        taken = {f["path"]: f["sha256"] for m in [*known["models"].values(), *known["old"].values()] for f in m["files"]}
        if any(taken.get(str(base / safe_path(f["file"])), f["sha256"]) != f["sha256"] for f in job["files"]):
            base /= "version-" + job["revision"][:8]        # une autre version du même fichier est déjà là : les deux cohabitent
        targets = [{**f, "path": base / safe_path(f["file"])} for f in job["files"]]
        self.engine.insist(name, lambda meter, show: self._files(repo, job["revision"], targets, meter, show, stop))
        first = next(f for f in targets if not f.get("eyes"))
        eyes = next((f for f in targets if f.get("eyes")), None)
        arch, caps = describe(first["path"])
        entry = {"repo": repo, "folder": job["folder"], "revision": job["revision"], "arch": arch, "caps": caps + (["vision"] if eyes else []), "main": str(first["path"]), "mmproj": str(eyes["path"]) if eyes else "",
                 "digest": hashlib.sha256("".join(sorted(f["sha256"] for f in targets)).encode()).hexdigest(), "mine": True,
                 "files": [{"path": str(f["path"]), "file": f["file"], "size": f["size"], "sha256": f["sha256"], "table": bool(f.get("table"))} for f in targets]}
        old = known["models"].get(name)
        self._save(models={**known["models"], name: entry}, old={**known["old"], name: old} if old and old["digest"] != entry["digest"] else known["old"])

    def _files(self, repo, revision, targets, meter, show, stop):
        for f in targets:
            meter.add(f["sha256"], f["size"] if f["path"].is_file() and f["path"].stat().st_size == f["size"] else 0, f["size"])
        for f in targets:
            if f["path"].is_file() and f["path"].stat().st_size == f["size"] and f.get("checked"):
                continue
            f["path"].parent.mkdir(parents=True, exist_ok=True)
            part = f["path"].with_name(f["path"].name + ".partiel")
            twin = self._twin(f)
            if twin and not f["path"].is_file():
                self._borrow(twin, part)
            elif f["path"].is_file():
                os.replace(f["path"], part)         # déjà là : son empreinte est contrôlée comme celle d'un téléchargement
            have = part.stat().st_size if part.is_file() else 0
            if have > f["size"]:
                part.unlink()
                have = 0
            show("Vérification du fichier…" if have else None)
            check = digest_of(part, stop) if have else hashlib.sha256()
            meter.add(f["sha256"], have, f["size"])
            show(None)
            if have < f["size"]:
                url = f"{HF}/{repo}/resolve/{revision}/{urllib.parse.quote(f['file'])}"
                ask = urllib.request.Request(url, headers={"User-Agent": "Atlas-IA", **({"Range": f"bytes={have}-"} if have else {})})
                with urllib.request.urlopen(ask, timeout=60) as r, part.open("ab" if have else "wb") as out:
                    if have and r.status != 206:
                        raise ValueError("Le serveur ne sait pas reprendre ce fichier (EOF).")
                    while chunk := r.read(CHUNK // 4):
                        if stop.is_set():
                            raise Cancelled
                        out.write(chunk)
                        check.update(chunk)
                        have += len(chunk)
                        meter.add(f["sha256"], have, f["size"])
                        show(None)
            if have < f["size"]:
                raise ValueError("Le fichier est arrivé incomplet (EOF).")
            if check.hexdigest() != f["sha256"]:
                part.unlink()
                raise ValueError("digest mismatch : " + f["file"])
            os.replace(part, f["path"])
            f["checked"] = True

    def _twin(self, f):
        """Le même fichier, déjà téléchargé pour une autre IA de ce moteur (la table de Qwen4 est commune à toutes ses versions)."""
        for m in self.config()["models"].values():
            for x in m["files"]:
                if x.get("sha256") == f["sha256"] and x["path"] != str(f["path"]) and Path(x["path"]).is_file():
                    return x["path"]
        return ""

    @staticmethod
    def _borrow(source, part):
        part.unlink(missing_ok=True)
        try:
            os.link(source, part)
        except OSError:
            shutil.copyfile(source, part)

    def drop_partial(self, job):
        """Téléchargement annulé : efface les morceaux, jamais un fichier utilisé par une IA installée."""
        kept = {f["path"] for m in self.config()["models"].values() for f in m["files"]}
        base = Path(job["folder"]) / safe_path(job["repo"])
        for root in (base, base / ("version-" + job["revision"][:8])):
            for f in job["files"]:
                p = root / safe_path(f["file"])
                p.with_name(p.name + ".partiel").unlink(missing_ok=True)
                if str(p) not in kept:
                    p.unlink(missing_ok=True)
                self._tidy(p.parent, Path(job["folder"]))

    def end_update(self, name, ok):
        """Mise à jour essayée : garde la nouvelle version, ou remet l'ancienne si la nouvelle est muette."""
        c = self.config()
        old = c["old"].pop(name, None)
        if not old:
            return
        gone = old
        if not ok:
            self.stop()
            gone, c["models"][name] = c["models"][name], old
        self._save(models=c["models"], old=c["old"])
        self._erase(gone)

    # ------------------------------------------------------------------ fichier déjà présent
    def add(self, value, owned=None):
        """Ajoute un fichier GGUF déjà présent (autre disque, NAS, LM Studio…). Il reste où il est : rien n'est copié.
        ``owned`` : dossier d'Atlas qui le contient ; « Supprimer » effacera alors aussi le fichier (Laboratoire neuronal)."""
        path = Path(str(value or "").strip().strip('"')).expanduser()
        if not path.is_absolute():
            raise ValueError("Écris le chemin complet du fichier, par exemple D:\\IA\\mon-ia.gguf.")
        if path.suffix.lower() != ".gguf" or not path.is_file():
            raise ValueError("Atlas ne trouve pas de fichier .gguf à cet endroit.")
        files, shard = [path], re.search(r"(?i)-(\d{5})-of-(\d{5})\.gguf$", path.name)
        if shard:
            files = [path.with_name(f"{path.name[:shard.start()]}-{i:05d}-of-{shard[2]}.gguf") for i in range(1, int(shard[2]) + 1)]
            lost = [f.name for f in files if not f.is_file()]
            if lost:
                raise ValueError("Il manque une partie de cette IA dans le même dossier : " + ", ".join(lost[:3]) + ".")
        arch, caps = describe(files[0])
        eyes = [f for f in path.parent.glob("*.gguf") if "mmproj" in f.name.lower()]
        eyes = eyes if len(eyes) == 1 and "mmproj" not in path.name.lower() else []
        stem = re.sub(r"[^A-Za-z0-9_.-]+", "-", path.name[:shard.start()] if shard else path.stem).strip("-._")[:70] or "ia"
        config = self.config()["models"]
        name, n = f"{PREFIX}{MINE}/{stem}", 2
        while name in config and config[name]["main"] != str(files[0]):
            name, n = f"{PREFIX}{MINE}/{stem}-{n}", n + 1
        rows = []
        for f in [*files, *eyes]:
            with f.open("rb") as s:
                rows.append({"path": str(f), "file": f.name, "size": f.stat().st_size, "sha256": "", "table": len(files) > 1 and f == files[-1] and gguf_file.only_tables(s)})
        stamp = "".join(f"{f}{f.stat().st_size}{f.stat().st_mtime_ns}" for f in [*files, *eyes])
        self._save(models={**config, name: {"repo": "", "folder": str(owned or ""), "revision": "", "arch": arch, "caps": caps + (["vision"] if eyes else []), "main": str(files[0]), "mmproj": str(eyes[0]) if eyes else "",
                                            "digest": hashlib.sha256(stamp.encode()).hexdigest(), "mine": bool(owned), "files": rows}})
        return name

    # ------------------------------------------------------------------ suppression
    @staticmethod
    def _tidy(folder, top):
        """Retire les dossiers devenus vides, sans remonter au-dessus de ``top``."""
        while folder != top and top in folder.parents:
            try:
                folder.rmdir()
            except OSError:
                return
            folder = folder.parent

    def _erase(self, entry):
        """Efface les fichiers qu'Atlas a téléchargés et qu'aucune autre IA n'utilise."""
        if not entry.get("mine"):
            return
        c = self.config()
        used = {f["path"] for m in [*c["models"].values(), *c["old"].values()] for f in m["files"]}
        for f in entry["files"]:
            p = Path(f["path"])
            if f["path"] not in used:
                p.unlink(missing_ok=True)
                self._tidy(p.parent, Path(entry["folder"]))

    def forget(self, name):
        """Oublie une IA dont les fichiers ont disparu. Rien n'est effacé : le disque est peut-être seulement débranché."""
        if name not in self.missing():
            raise ValueError("Cette IA est encore là : utilise « Supprimer ».")
        self._save(models={n: m for n, m in self.config()["models"].items() if n != name})

    def delete(self, name):
        c = self.config()
        if name not in c["models"]:
            raise ValueError("Cette IA n'est plus installée.")
        if self.name == name:
            self.stop()
        self.drop_fast(name)
        c = self.config()
        entry = c["models"].pop(name)
        self._save(models=c["models"])
        self._erase(entry)
