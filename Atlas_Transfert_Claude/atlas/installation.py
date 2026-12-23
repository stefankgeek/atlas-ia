"""Installation d'une IA locale (v0.27.0) : télécharger, vérifier, puis poser une vraie question au modèle.

Une IA n'est annoncée installée que si elle a répondu. Le téléchargement en cours est noté sur le disque : si Atlas se ferme ou si la
connexion coupe, il reprend là où il en était. Ollama contrôle lui-même l'empreinte SHA-256 de chaque fichier reçu.

Au démarrage, Ollama efface les téléchargements incomplets, sauf avec OLLAMA_NOPRUNE. Atlas pose donc cette variable tant qu'un
téléchargement attend d'être repris (voir ``ollama.environment``).
"""
import hashlib
import json
import re
import threading
import time
from collections import deque
from pathlib import Path

PENDING = "telechargement_ia.json"      # téléchargement à reprendre
TESTS = "essais_ia.json"                # dernier essai de chaque IA
PAUSES = (2, 5, 10, 20, 30, 60)         # secondes d'attente avant chaque nouvel essai après une coupure
WINDOW = 10                             # secondes prises en compte pour le débit
QUESTION = "Réponds par un seul mot : bonjour."

# Message d'Ollama -> (explication, un nouvel essai peut réussir).
REASONS = (
    (r"requires a newer version|requires.*(newer|update).*ollama", "Cette IA demande une version plus récente d'Ollama. Mets Ollama à jour, puis réessaie.", False),
    (r"no space left|not enough space|espace insuffisant|disk full|there is not enough space", "Il n'y a plus assez de place sur le disque. Libère de la place, puis appuie sur « Reprendre ».", False),
    (r"more system memory|out of memory|insufficient memory|unable to allocate|cannot allocate|failed to allocate|erroroutofdevicememory",
     "Ce PC n'a pas assez de mémoire libre pour cette IA. Ferme des programmes ou choisis une IA plus petite.", False),
    (r"file does not exist|manifest unknown|not found|repository.*does not exist", "Cette IA est introuvable : elle a peut-être été renommée ou retirée.", False),
    (r"sharded gguf", "Cette IA est découpée en plusieurs fichiers : Ollama ne sait pas encore l'installer.", False),
    (r"access is denied|permission denied", "Windows refuse l'accès au dossier des IA. Un antivirus ou un autre programme bloque peut-être ce dossier.", False),
    (r"digest mismatch", "Le fichier reçu est abîmé : son empreinte ne correspond pas. Atlas doit le télécharger de nouveau.", True),
    (r"unknown model architecture|unsupported.*architecture", "Le moteur installé ne connaît pas encore ce type d'IA. Mets Ollama ou Atlas à jour.", False),
    (r"no such host|dial tcp|lookup |connection re|timed? ?out|timeout|deadline|tls|eof|max retries|network|unreachable|remote end closed|incompleteread|ne répond pas",
     "La connexion a coupé. Vérifie Internet.", True),
)


class Cancelled(Exception):
    """Arrêt demandé par la personne."""


def explain(exc):
    """(explication en français, un nouvel essai peut réussir). Le message d'origine suit toujours, pour le diagnostic."""
    raw = " ".join(str(exc).split())
    known = next((again for _, text, again in REASONS if raw.startswith(text)), None)
    if known is not None:
        return raw, known               # déjà expliqué
    for pattern, text, again in REASONS:
        if re.search(pattern, raw, re.I):
            return f"{text} (Détail : {raw[:300]})", again
    return raw[:500] or type(exc).__name__, False


def read(path, name):
    try:
        data = json.loads((Path(path) / name).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write(path, name, data):
    from .worker import secure_write
    Path(path).mkdir(parents=True, exist_ok=True)
    secure_write(Path(path) / name, json.dumps(data, ensure_ascii=False, indent=1).encode("utf-8"))


class Meter:
    """Additionne les fichiers d'une IA et mesure le débit sur les dernières secondes."""

    def __init__(self, clock=time.monotonic):
        self.files, self.samples, self.clock = {}, deque(), clock

    def add(self, digest, done, total):
        self.files[digest] = (min(done, total), total)
        now = self.clock()
        if not self.samples or now - self.samples[-1][0] >= 0.5:
            self.samples.append((now, self.done))
            while len(self.samples) > 2 and now - self.samples[0][0] > WINDOW:
                self.samples.popleft()

    @property
    def done(self):
        return sum(d for d, _ in self.files.values())

    @property
    def total(self):
        return sum(t for _, t in self.files.values())

    def view(self):
        speed = 0
        if len(self.samples) > 1:
            (t0, d0), (t1, d1) = self.samples[0], self.samples[-1]
            speed = max(0, (d1 - d0) / (t1 - t0)) if t1 > t0 else 0
        left = self.total - self.done
        return {"done": self.done, "total": self.total, "speed": round(speed), "eta": round(left / speed) if speed > 0 and left > 0 else None,
                "progress": min(100, self.done * 100 // self.total) if self.total else 0}


class Installer:
    """Partie « installation » du moteur. ``Engine`` fournit path, lock, download, start, ready et generation_lock."""

    closing = False
    pausing = False
    storage = None      # v0.32.0 : rangement des fichiers
    llama = None        # v0.29.0 : second moteur (llama.cpp), branché par le serveur

    @staticmethod
    def is_llama(name):
        from .llamacpp import is_llama
        return is_llama(name)

    def make_room(self, name):
        """Une seule IA à la fois : le second moteur rend sa mémoire avant qu'Ollama ne charge la sienne."""
        if self.llama is not None and not self.is_llama(name):
            self.llama.stop()

    # ------------------------------------------------------------------ état
    def _show(self, active, text, **more):
        self.download = {"active": active, "text": text, "progress": 0, **more}

    def pending(self):
        return read(self.path, PENDING)

    def _forget_pending(self):
        try:
            (Path(self.path) / PENDING).unlink()
        except OSError:
            pass

    # ------------------------------------------------------------------ moteur
    def ensure(self, wait=30):
        """Démarre le moteur si besoin et attend qu'il réponde vraiment. Lève une erreur claire sinon."""
        from .ollama import OllamaError, port_busy
        if not self.ready():
            self.start()
        end = time.monotonic() + wait
        while self.ready() and time.monotonic() < end:
            if port_busy():
                return
            time.sleep(0.3)
        reason = "Il est lancé, mais il ne répond pas." if self.ready() else self.status_message or "Il s'est arrêté aussitôt."
        raise OllamaError("Le moteur des IA n'a pas démarré. " + reason + " Ouvre « Vérifier & réparer », puis « Réparer automatiquement ».")

    # ------------------------------------------------------------------ téléchargement
    def launch(self, job, text):
        """Lance une installation en arrière-plan et la note sur le disque."""
        from .ollama import OllamaError
        with self.lock:
            if self.storage and self.storage.job["active"]:
                raise OllamaError("Atlas range tes IA en ce moment : attends la fin du déplacement.")
            if self.download["active"]:
                now = self.download.get("name")
                raise OllamaError("Un téléchargement est déjà en cours" + (f" : {now}. Attends la fin ou annule-le." if now else "."))
            self._show(True, text, name=job["name"], stage="preparation", can_cancel=True)
            self.stop_download, self.pausing = threading.Event(), False
            try:
                write(self.path, PENDING, job)
            except OSError:
                pass                        # disque plein ou protégé : l'installation continue, sans reprise possible
        threading.Thread(target=self.run_job, args=(job,), daemon=True).start()

    def cancel_download(self):
        if not self.download["active"]:
            raise ValueError("Aucun téléchargement en cours.")
        if not self.download.get("can_cancel"):
            raise ValueError("Le téléchargement est terminé : Atlas essaie l'IA. Attends quelques secondes.")
        self.stop_download.set()
        self.download = {**self.download, "text": "Annulation…"}

    def pause_download(self):
        """Arrête le téléchargement en gardant ce qui est reçu : « Reprendre » continuera."""
        if self.download["active"] and self.download.get("can_cancel"):
            self.pausing = True
            self.stop_download.set()

    def resume_download(self):
        """Reprend le téléchargement noté sur le disque. Renvoie son nom, ou "" s'il n'y en a pas."""
        job = self.pending()
        if not job.get("name") or self.download["active"]:
            return ""
        self.ensure()
        self.launch(job, f"Reprise du téléchargement de {job['name']}…")
        return job["name"]

    def start_and_resume(self):
        """Au démarrage d'Atlas : lance le moteur, puis reprend le téléchargement interrompu (déjà accepté par la personne)."""
        self.start()
        try:
            self.resume_download()
        except Exception as exc:
            self._show(False, "Échec : " + explain(exc)[0][:650], name=self.pending().get("name", ""), can_resume=bool(self.pending()))

    def fetch(self, name):
        """Télécharge une IA avec Ollama."""
        from .ollama import OllamaError, request

        def attempt(meter, show):
            self.ensure()
            with request("/api/pull", {"model": name, "stream": True}, timeout=180) as r:
                for line in r:
                    if self.stop_download.is_set():
                        raise Cancelled
                    if not line.strip():
                        continue
                    data = json.loads(line)
                    if data.get("error"):
                        raise OllamaError(str(data["error"]))
                    status = str(data.get("status", ""))
                    if data.get("total"):
                        meter.add(data.get("digest", ""), int(data.get("completed", 0) or 0), int(data["total"]))
                        show()
                    elif status.startswith(("verifying", "writing")):
                        show("Vérification du fichier…")
                    if status == "success":
                        return
            raise OllamaError("La connexion au moteur a été fermée avant la fin (EOF).")
        self.insist(name, attempt)

    def insist(self, name, attempt):
        """Répète ``attempt(meter, show)`` après une coupure : le téléchargement reprend là où il en était."""
        from .ollama import OllamaError
        stop, tries, best = self.stop_download, 0, 0
        while True:
            meter = Meter()

            def show(text=None):
                nonlocal tries, best
                if text:
                    self.download = {**self.download, "text": text, "stage": "verification", "speed": 0, "eta": None}
                    return
                if meter.done > best:
                    best, tries = meter.done, 0      # le téléchargement avance : les essais repartent de zéro
                self._show(True, f"Téléchargement de {name}", name=name, stage="telechargement", can_cancel=True)
                self.download = {**self.download, **meter.view()}
            try:
                return attempt(meter, show)
            except Cancelled:
                raise
            except Exception as exc:
                text, again = explain(exc)
                if stop.is_set():
                    raise Cancelled from exc
                if not again or tries >= len(PAUSES):
                    raise OllamaError(text) from exc
                self.download = {**self.download, "text": f"{text} Nouvel essai dans {PAUSES[tries]} s ({tries + 1}/{len(PAUSES)}).",
                                 "stage": "attente", "speed": 0, "eta": None}
                if stop.wait(PAUSES[tries]):
                    raise Cancelled from exc
                tries += 1
                if self.closing:
                    raise

    def _copy(self, source, target):
        from .ollama import request
        with request("/api/copy", {"source": source, "destination": target}, timeout=60):
            pass

    def _drop(self, name):
        from .ollama import request
        try:
            with request("/api/delete", {"model": name, "name": name}, timeout=60, method="DELETE"):
                pass
        except Exception:
            pass                            # une copie oubliée ne prend pas de place : elle partage les mêmes fichiers

    @staticmethod
    def backup_name(name):
        from .ollama import BACKUP
        return BACKUP + hashlib.sha256(name.encode()).hexdigest()[:16]

    def _exists(self, name):
        from .ollama import request
        with request("/api/tags", timeout=20) as r:
            return name in {m.get("name") for m in json.load(r).get("models", [])}

    def update_model(self, job):
        name = job["name"]
        """Mise à jour (v0.28.0) : l'ancienne version garde un second nom, donc ses fichiers, jusqu'à ce que la nouvelle ait répondu."""
        if job.get("files"):
            self.llama.fetch(job)
            return name, f"{name} est à jour."
        self.ensure()
        if not self._exists(self.backup_name(name)):
            self._copy(name, self.backup_name(name))
        self.fetch(name)
        return name, f"{name} est à jour."

    def end_update(self, name, ok):
        if self.is_llama(name):
            return self.llama.end_update(name, ok)
        if not ok:
            self._copy(self.backup_name(name), name)
        self._drop(self.backup_name(name))

    def work(self, job):
        """Étapes d'une installation simple. Renvoie le nom à essayer. ``AtlasBrain`` ajoute les variantes Atlas."""
        before = {m["name"] for m in self.installed()}
        if job.get("files"):
            self._show(True, "Préparation du second moteur…", name=job["name"], stage="preparation", can_cancel=True)
            self.llama.prepare(self.stop_download)
            self.llama.fetch(job)
        else:
            self.fetch(job["name"])
        if job["name"] not in before:
            from .setup_auto import record_installed
            record_installed(self.path, "modeles", item=job["name"])      # la désinstallation saura qu'il vient d'Atlas
        return job["name"], f"{job['name']} disponible."

    def installed(self):
        try:
            return self.model_items()
        except Exception:
            return []

    def run_job(self, job):
        received, update = False, job.get("kind") == "maj"
        try:
            name, text = self.update_model(job) if update else self.work(job)
            received = True
            if not update:
                self._forget_pending()
            self._show(True, f"Essai de {name} : Atlas lui pose une question…", name=name, stage="essai", progress=100)
            test = self.probe(name)
            if update:
                self.end_update(name, test["ok"])
                self._forget_pending()
            if test["ok"]:
                if self.originals is not None:
                    self.originals.after_install(name)
                speed = f" ({str(test['speed']).replace('.', ',')} tokens par seconde)" if test.get("speed") else ""
                self._show(False, f"{text} Essai réussi{speed}.", name=name, progress=100, test=test)
            elif update:
                self._show(False, f"Échec : la nouvelle version de {name} ne répond pas. Atlas a remis l'ancienne. {test['detail']}", name=name, test=test)
            else:
                self._show(False, f"Échec : {name} est téléchargée, mais elle ne répond pas. {test['detail']}", name=name, test=test)
        except Cancelled:
            if self.pausing:
                return self._show(False, f"Téléchargement de {job['name']} en pause. « Reprendre » continue là où il en est.", name=job["name"], can_resume=True)
            if job.get("files"):
                self.llama.drop_partial(job)
            elif update:
                self._drop(self.backup_name(job["name"]))
            self._forget_pending()
            self._show(False, f"Téléchargement de {job['name']} annulé.", name=job["name"], cancelled=True)
        except Exception as exc:
            if self.closing:
                return                      # Atlas se ferme : la reprise se fera au prochain démarrage
            self._show(False, "Échec : " + explain(exc)[0][:650], name=job["name"], can_resume=not received and bool(self.pending()))

    # ------------------------------------------------------------------ essai réel
    def probe(self, name):
        """Pose une vraie question à l'IA. Le résultat est gardé avec l'empreinte du modèle : une mise à jour le périme."""
        from .ollama import request
        test = {"ok": False, "detail": "", "speed": None, "date": time.time(), "digest": self._digest(name)}
        self.__dict__.setdefault("_caps", {}).pop(name, None)
        caps = self.capabilities(name)
        # Attendre la fin d'une réponse en cours évite de charger deux IA à la fois.
        if not self.generation_lock.acquire(timeout=900):
            return {**test, "detail": "Atlas répondait encore après 15 minutes : lance l'essai plus tard."}
        try:
            if "embedding" in caps and "completion" not in caps:
                with request("/api/embed", {"model": name, "input": "bonjour"}, timeout=300) as r:
                    test["ok"] = bool((json.load(r).get("embeddings") or [[]])[0])
            else:
                hushed = "thinking" in caps
                payload = {"model": name, "messages": [{"role": "user", "content": QUESTION}], "stream": False,
                           "options": {"num_ctx": 2048, "num_predict": 64, "temperature": 0}}
                if hushed:
                    payload["think"] = False
                if self.is_llama(name):
                    data = self.llama.answer(payload)
                else:
                    self.make_room(name)
                    with request("/api/chat", payload, timeout=600) as r:
                        data = json.load(r)
                msg = data.get("message") or {}
                answer = str(msg.get("content") or msg.get("thinking") or "").strip()
                duration, count = int(data.get("eval_duration") or 0), int(data.get("eval_count") or 0)
                # Un mot était demandé : si la réponse remplit toute la place, l'IA réfléchit à voix haute malgré « think: false ».
                test["loud"] = hushed and data.get("done_reason") == "length"
                test.update(ok=bool(answer), answer=answer[:120], speed=round(count * 1e9 / duration, 1) if duration and count > 1 else None)
            if not test["ok"]:
                test["detail"] = "Sa réponse est vide."
        except Exception as exc:
            test["detail"] = explain(exc)[0]
        finally:
            self.generation_lock.release()
        try:
            write(self.path, TESTS, {**read(self.path, TESTS), name: test})
        except OSError:
            pass
        return test

    def loud(self, name):
        """Vrai si cette IA écrit sa réflexion dans la réponse quand on lui demande de ne pas réfléchir : mieux vaut alors la laisser faire."""
        return bool(read(self.path, TESTS).get(name, {}).get("loud"))

    def _digest(self, name):
        return next((str(m.get("digest", "")) for m in self.installed() if m["name"] == name), "")

    def tests(self):
        """Derniers essais encore valables : {nom: essai}."""
        saved = read(self.path, TESTS)
        return {m["name"]: saved[m["name"]] for m in self.installed() if saved.get(m["name"], {}).get("digest", "?") == str(m.get("digest", ""))}
