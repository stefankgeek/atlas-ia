"""Catalogue d'IA ouvert (v0.28.0) : sources, recherche, choix selon le PC et mises à jour des IA installées.

- La sélection d'Atlas (``catalogue_ia.json``) est relue sur le dépôt public d'Atlas : une nouvelle IA y apparaît sans mettre Atlas à jour.
- Une source est un éditeur ou un dépôt Hugging Face, ou une IA d'Ollama. On peut en ajouter depuis l'écran.
- Atlas ne télécharge que des poids GGUF, dont l'empreinte est vérifiée. Aucun programme d'un dépôt n'est exécuté.
- Ollama installe les IA qu'il sait installer ; les autres passent par le second moteur (``llamacpp.py``, v0.29.0).
- Une mise à jour garde l'ancienne version jusqu'à ce que la nouvelle ait répondu. Rien n'est installé sans un clic.

Seuls les noms des IA cherchées ou installées partent vers Hugging Face, Ollama et GitHub.
"""
import hashlib
import io
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import __version__, gguf_file, resources, uncensored
from .brain_config import BRAINS
from .installation import read, write
from .llamacpp import PREFIX, is_llama
from .model_catalog import disk_free, ollama_folder

HF = "https://huggingface.co"
OLLAMA = "https://registry.ollama.ai"
SELECTION = "https://raw.githubusercontent.com/stefankgeek/atlas-ia/main/Atlas_Transfert_Claude/atlas/catalogue_ia.json"
BUNDLED = Path(__file__).with_name("catalogue_ia.json")
CONFIG, UPDATES, CACHE = "hub_ia.json", "maj_ia.json", "catalogue_ia.json"
DAY = 24 * 3600
MANIFEST_TYPES = "application/vnd.docker.distribution.manifest.v2+json"
WEIGHTS = ("model", "projector", "adapter")

PART = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}"
NAME = re.compile(rf"(?:(hf\.co|huggingface\.co|llama\.cpp)/)?(?:({PART})/)?({PART})(?::({PART}))?")
QUANT = re.compile(r"(?i)(?:^|[-_.])((?:UD-)?(?:I?Q\d+(?:_[A-Z0-9]+)*|BF16|F16|F32))(?=\.gguf$)")
SHARD = re.compile(r"(?i)-(\d{5})-of-(\d{5})\.gguf$")
SIDE = re.compile(r"(?i)(?:^|/)(?:mtp|dflash|draft)|mmproj|imatrix|(?:^|[-_./])(?:patch|lora)[-_./]|-(?:mtp|draft)\.gguf$")

MODES = {
    "eco": ("Économique", "Une petite IA, un contexte réduit, et la mémoire libérée 2 minutes après la dernière réponse."),
    "equilibre": ("Équilibré", "Une bonne IA, en gardant de la mémoire pour tes autres programmes."),
    "performance": ("Performance maximale", "La plus grande IA qui tient sur la carte graphique. Ferme les jeux et les gros programmes."),
}


# ---------------------------------------------------------------------------- réseau
def fetch(url, accept="application/json", timeout=15, limit=20_000_000):
    """Lit une page JSON. Une erreur devient une phrase claire."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"Accept": accept, "User-Agent": "Atlas-IA/" + __version__}), timeout=timeout) as r:
            return json.loads(r.read(limit))
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            raise ValueError("Cette IA demande un compte ou l'accord de son éditeur : Atlas ne peut pas la télécharger.") from exc
        if exc.code == 404:
            raise ValueError("Introuvable : le nom a peut-être changé, ou l'IA a été retirée.") from exc
        if exc.code == 429:
            raise ValueError("Trop de demandes : réessaie dans quelques minutes.") from exc
        raise ValueError(f"Le site a répondu une erreur ({exc.code}). Réessaie plus tard.") from exc
    except (OSError, ValueError) as exc:
        raise ValueError(f"Impossible de lire le catalogue en ligne. Vérifie Internet. (Détail : {str(getattr(exc, 'reason', exc))[:160]})") from exc


# ---------------------------------------------------------------------------- noms
def split(name):
    """« hf.co/unsloth/X-GGUF:Q4_K_M » -> (hôte, éditeur, dépôt, version). L'hôte est vide pour Ollama, « llama.cpp » pour le second moteur."""
    m = NAME.fullmatch(str(name or "").strip())
    if not m or (m[1] and not m[2]):
        raise ValueError("Nom d'IA invalide.")
    return (PREFIX[:-1] if m[1] == PREFIX[:-1] else "hf.co" if m[1] else "", m[2] or "library", m[3], m[4] or "latest")


def parse_source(value):
    """Lien ou nom collé par la personne -> source. Seuls Hugging Face et Ollama sont acceptés."""
    text = str(value or "").strip().split("?")[0].split("#")[0].rstrip("/")
    text = re.sub(r"(?i)^https?://(?:www\.)?", "", text)
    host = re.match(r"(?i)(huggingface\.co|hf\.co|ollama\.com|registry\.ollama\.ai)/", text)
    if host:
        text = text[host.end():]
        if host[1].lower() in ("ollama.com", "registry.ollama.ai"):
            text = re.sub(r"^library/", "", text)
            split(text)
            return {"kind": "ollama", "value": text, "label": text}
        text = re.sub(r"/(?:tree|blob|resolve)/.*$", "", text)
    elif "://" in str(value) or re.match(r"(?i)[a-z0-9-]+\.(?:com|net|org|io|ai|fr)/", text):
        raise ValueError("Seuls Hugging Face et Ollama sont acceptés pour l'instant.")
    elif ":" in text:
        split(text)
        return {"kind": "ollama", "value": text, "label": text}
    if not re.fullmatch(rf"{PART}(?:/{PART})?", text):
        raise ValueError("Colle un lien Hugging Face ou Ollama, ou un nom comme « unsloth » ou « unsloth/Qwen3.5-9B-GGUF ».")
    return {"kind": "hf", "value": text, "label": text}


# ---------------------------------------------------------------------------- manifestes
def remote_manifest(name):
    host, owner, model, tag = split(name)
    if is_llama(name):
        raise ValueError("Cette IA n'a pas de fiche Ollama.")
    return fetch(f"{HF if host else OLLAMA}/v2/{owner}/{model}/manifests/{tag}", accept=MANIFEST_TYPES)


def local_manifest(name):
    """Fiche de l'IA sur ce PC. Les versions récentes d'Ollama la rangent dans ``manifests-v2``, parfois sous forme de liste de fiches."""
    host, owner, model, tag = split(name)
    base = ollama_folder()
    for path in (base / "manifests-v2" / (host or "ollama.com").replace(":", "%3A"), base / "manifests" / (host or "registry.ollama.ai")):
        try:
            data = json.loads((path / owner / model / tag).read_text(encoding="utf-8"))
            for child in data.get("manifests") or []:
                if not child.get("layers"):
                    child = json.loads((base / "blobs" / child["digest"].replace(":", "-")).read_text(encoding="utf-8"))
                data.setdefault("layers", []).extend(child.get("layers") or [])
            return data
        except (OSError, ValueError, KeyError, AttributeError, TypeError):
            continue
    return None


def layers(manifest):
    """{type: {empreintes}} et la taille totale."""
    found = {}
    for x in manifest.get("layers") or []:
        found.setdefault(str(x.get("mediaType", "")).rsplit(".", 1)[-1], set()).add(x.get("digest"))
    return found, sum(int(x.get("size") or 0) for x in manifest.get("layers") or [])


def compare(old, new):
    """« version » si les poids changent, « reglages » si seule la façon de parler à l'IA change, "" sinon."""
    a, b = layers(old)[0], layers(new)[0]
    if not b.get("model"):
        return ""                       # réponse sans poids : rien de sûr à annoncer
    if old.get("manifests"):            # plusieurs formats sur ce PC : il suffit que celui qui est publié soit là
        return "" if b["model"] <= a.get("model", set()) else "version"
    if any(a.get(k) != b.get(k) for k in WEIGHTS):
        return "version"
    return "reglages" if a != b else ""


# ---------------------------------------------------------------------------- matériel
def room(hw, mode="equilibre"):
    """Taille d'IA conseillée pour ce PC, en Go. Une vraie carte graphique passe avant la mémoire vive, bien plus lente."""
    vram = max((float(g.get("vram", 0) or 0) for g in [*(hw.get("gpu") or []), *(hw.get("gpu_other") or [])]), default=0)
    ram = float(hw.get("ram", 0) or 0)
    if vram >= 4:
        full, best = vram - 1, max(vram - 2.5, (vram - 1) * 0.85)
    else:
        full = max(0, ram - 4)
        best = full * 0.6
    return round({"eco": full * 0.45, "equilibre": full * 0.7}.get(mode, best), 1)


def fit(hw, gb):
    """(état, explication) : vert sur la carte, orange avec la mémoire vive, rouge si ça ne tient pas."""
    vram = max((float(g.get("vram", 0) or 0) for g in [*(hw.get("gpu") or []), *(hw.get("gpu_other") or [])]), default=0)
    ram = max(0, float(hw.get("ram", 0) or 0) - 4)
    if vram >= 4 and gb <= room(hw, "performance"):
        return "ok", "Tient sur ta carte graphique."
    if gb <= ram * 0.6:
        return ("attention", "Une partie tournera sur le processeur : réponses plus lentes.") if vram >= 4 else ("ok", "Tient dans la mémoire de ce PC.")
    if gb <= max(0, vram - 1) + ram * 0.6:
        return "attention", "Elle remplira presque toute la mémoire : réponses lentes."
    return "erreur", "Trop grande pour ce PC."


def variants(info):
    """Fichiers GGUF installables d'un dépôt Hugging Face. Les morceaux d'un même fichier sont regroupés."""
    rows, sizes = {}, {s["rfilename"]: int(s.get("size") or 0) for s in info.get("siblings") or [] if str(s.get("rfilename", "")).lower().endswith(".gguf")}
    projectors = {f: n for f, n in sizes.items() if "mmproj" in f.lower()}
    eyes = max((n for f, n in projectors.items() if "f16" in f.lower()), default=min(projectors.values(), default=0))
    for file, size in sizes.items():
        if SIDE.search(file):
            continue
        whole = SHARD.sub(".gguf", file)
        row = rows.setdefault(whole, {"file": whole, "gb": 0, "files": []})
        row["gb"] += size
        row["files"].append(file)
    quants = {}
    for row in rows.values():
        base = row["file"].rsplit("/", 1)[-1]
        found = QUANT.search(base)
        row["quant"] = found[1] if found else ""
        row["files"].sort()
        row["gb"] = row["mem"] = round((row["gb"] + eyes) / 1e9, 1)
        shard = SHARD.search(row["files"][0])
        row["blocked"] = ("Il manque une partie de cette version dans le dépôt." if shard and len(row["files"]) != int(shard[2]) else
                          "Nom de fichier trop long." if len(base) > 80 else "")
        # Ollama refuse les fichiers découpés et ceux d'un sous-dossier : le second moteur les prend.
        row["llama"] = bool(shard or "/" in row["file"])
        quants[row["quant"]] = quants.get(row["quant"], 0) + 1
    for row in rows.values():
        # La version courte n'est utilisée que si elle désigne un seul fichier ; sinon le nom complet du fichier.
        row["name"] = (PREFIX if row["llama"] else "hf.co/") + info["id"] + ":" + (row["quant"] if row["quant"] and quants[row["quant"]] == 1 else row["file"].rsplit("/", 1)[-1])
    return sorted(rows.values(), key=lambda r: r["gb"]), bool(eyes)


def projector(info, file):
    """Fichier de vision qui va avec cette version : le plus proche dans l'arborescence, en 16 bits si possible."""
    folder = file.rsplit("/", 1)[0] + "/" if "/" in file else ""
    found = [s["rfilename"] for s in info.get("siblings") or [] if re.search(r"(?i)mmproj[^/]*\.gguf$", s["rfilename"])]
    found = [f for f in found if folder.startswith(f.rsplit("/", 1)[0] + "/" if "/" in f else "")]
    return max(found, key=lambda f: (f.count("/"), bool(re.search(r"(?i)[-_.]F16\.gguf$", f)), bool(re.search(r"(?i)BF16", f)), f), default="")


def precision(quant):
    """Bits par nombre : la compression 4 bits est le bon compromis habituel."""
    m = re.search(r"(?i)Q(\d+)", quant or "")
    return int(m[1]) if m else 16


def everywhere(hw):
    """Mémoire de la carte et mémoire vive réunies, en Go : assez pour un modèle MoE, qui n'ouvre que peu d'experts à chaque mot."""
    return room({**hw, "ram": 0}, "performance") + max(0, float(hw.get("ram", 0) or 0) - 4) * 0.6


def choose_variant(rows, hw, mode, moe=False):
    """Meilleure qualité qui tient, sans descendre sous 3 bits : en dessous l'IA se trompe trop. Au-delà de 6 bits le gain est faible : 8 bits
    ne sont choisis que s'ils laissent plus du tiers de la place libre. Un modèle MoE garde au moins 4 bits en débordant sur la mémoire vive."""
    usable = [r for r in rows if not r["blocked"] and 3 <= precision(r["quant"]) <= 8]

    def best(limit, least=3):
        fitting = [r for r in usable if precision(r["quant"]) >= least and r["mem"] <= limit * (0.65 if precision(r["quant"]) > 6 else 1)]
        return max(fitting, key=lambda r: r["mem"], default=None)
    found = best(room(hw, mode)) or best(room(hw, "performance"))         # rien dans ce mode : la plus grande qui tient quand même sur la carte
    if moe and mode != "eco" and (not found or precision(found["quant"]) < 4):
        wide = [r for r in usable if precision(r["quant"]) == 4 and r["mem"] <= everywhere(hw)]
        found = min(wide, key=lambda r: r["mem"], default=found)
    return found


WEIGHT = {4: 4.9, 5: 5.7, 6: 6.6, 8: 8.5}         # octets réels par milliard de nombres, x8 : les formats courants gardent quelques tableaux plus précis


def better_bits(hw, gb, quant):
    """(bits d'aujourd'hui, bits possibles sur la carte de ce PC avec la même IA, taille en Go), ou None si le gain n'en vaut pas la peine."""
    now, limit = precision(quant), room(hw, "performance")
    if now not in WEIGHT or not any(float(g.get("vram", 0) or 0) >= 4 for g in [*(hw.get("gpu") or []), *(hw.get("gpu_other") or [])]):
        return None
    vram = max(float(g.get("vram", 0) or 0) for g in [*(hw.get("gpu") or []), *(hw.get("gpu_other") or [])])
    reads = lambda size: resources.context_for(vram, size, bool(hw.get("kv8")))
    # Une discussion bien relue compte plus que des bits : jamais plus de bits si le contexte devait raccourcir.
    fits = [(b, round(gb * w / WEIGHT[now], 1)) for b, w in WEIGHT.items() if b > now and gb * w / WEIGHT[now] <= limit and reads(gb * w / WEIGHT[now]) >= reads(gb)]
    return (now, *max(fits)) if fits else None


class Hub:
    def __init__(self, path, engine):
        self.path, self.engine = Path(path), engine
        self.lock = threading.RLock()
        self.cache = {}                 # adresse : (heure, réponse)
        self.checking = False
        self.error = ""
        self.learning_check = None
        engine.hub = self
        self._teach()

    # ------------------------------------------------------------------ réglages
    def config(self):
        c = read(self.path, CONFIG)
        return {"mode": c.get("mode") if c.get("mode") in MODES else "equilibre", "sources": c.get("sources") or [], "hidden": c.get("hidden") or [],
                "daily": c.get("daily") is not False, "ignored": c.get("ignored") or [], "free": c.get("free") or [], "libre": c.get("libre") or ""}

    def save(self, **changes):
        with self.lock:
            config = {**self.config(), **changes}
            write(self.path, CONFIG, config)
        self._teach()
        return config

    @property
    def mode(self):
        return self.config()["mode"]

    def set_mode(self, mode):
        if mode not in MODES:
            raise ValueError("Mode inconnu.")
        self.save(mode=mode)

    # ------------------------------------------------------------------ sélection d'Atlas
    def selection(self):
        """Sélection la plus récente : celle livrée avec Atlas, ou celle relue sur le dépôt public."""
        best = json.loads(BUNDLED.read_text(encoding="utf-8"))
        saved = read(self.path, CACHE)
        if self._valid(saved) and saved["version"] > best["version"]:
            best = saved
        # Le nom publié reste celui de Hugging Face : les Atlas plus anciens, sans second moteur, savent encore lire la liste.
        return {**best, "models": [{**m, "id": PREFIX + m["id"].removeprefix("hf.co/")} if m.get("engine") == "llama.cpp" else m for m in best["models"]]}

    @staticmethod
    def _valid(data):
        try:
            for m in data["models"]:
                split(m["id"])
                if not (isinstance(m["label"], str) and 0 < float(m["gb"]) < 5000 and isinstance(m["rank"], int) and isinstance(m.get("replaces", []), list)):
                    return False
            for s in data["sources"]:
                if s["kind"] != "hf" or parse_source(s["value"])["kind"] != "hf" or not isinstance(s["label"], str) or not isinstance(s["id"], str):
                    return False
            return isinstance(data["version"], int)
        except (KeyError, TypeError, ValueError):
            return False

    def refresh_selection(self):
        try:
            data = fetch(SELECTION)
        except ValueError:
            return                      # pas d'Internet : la sélection connue reste valable
        if self._valid(data):
            write(self.path, CACHE, data)
            self._teach()

    def _teach(self):
        """Le reste d'Atlas doit savoir quelles IA sont sans refus, et lesquelles sont les plus capables."""
        models = self.selection()["models"]
        uncensored.EXTRA.clear()
        uncensored.EXTRA.update(self.config()["free"], (m["id"] for m in models if m.get("uncensored")))
        resources.EXTRA.clear()
        resources.EXTRA.update({m["id"]: {"rank": m["rank"], "gb": m.get("mem", m["gb"]), "label": m["label"]} for m in models})

    # ------------------------------------------------------------------ sources
    def sources(self):
        config = self.config()
        fixed = [{**s, "mine": False} for s in self.selection()["sources"]]
        return [{**s, "on": s["id"] not in config["hidden"]} for s in [*fixed, *({**s, "mine": True} for s in config["sources"])]]

    def add_source(self, value, free=False):
        source = parse_source(value)
        if any(s["value"].lower() == source["value"].lower() and s["kind"] == source["kind"] for s in self.sources()):
            raise ValueError("Cette source est déjà dans la liste.")
        if source["kind"] == "ollama":
            remote_manifest(source["value"])            # elle existe vraiment
        elif "/" in source["value"]:
            if not variants(self.info(source["value"]))[0]:
                raise ValueError("Ce dépôt ne contient aucun fichier GGUF : Atlas ne sait pas encore l'installer.")
        elif not self._list({"author": source["value"], "filter": "gguf", "limit": 1}):
            raise ValueError("Aucune IA au format GGUF chez cet éditeur.")
        source.update(id="moi-" + hashlib.sha256((source["kind"] + source["value"].lower()).encode()).hexdigest()[:10], uncensored=bool(free) or uncensored.is_uncensored(source["value"]))
        self.save(sources=[*self.config()["sources"], source])
        return source

    def remove_source(self, sid):
        kept = [s for s in self.config()["sources"] if s["id"] != sid]
        if len(kept) == len(self.config()["sources"]):
            raise ValueError("Source introuvable.")
        self.save(sources=kept)

    def show_source(self, sid, on):
        if sid not in {s["id"] for s in self.sources()}:
            raise ValueError("Source introuvable.")
        self.save(hidden=[s for s in self.config()["hidden"] if s != sid] + ([] if on else [sid]))

    # ------------------------------------------------------------------ recherche
    def _get(self, url, keep=600):
        old = self.cache.get(url)
        if old and time.monotonic() - old[0] < keep:
            return old[1]
        data = fetch(url)
        if len(self.cache) > 60:
            self.cache.clear()
        self.cache[url] = (time.monotonic(), data)
        return data

    def _list(self, query):
        extra = [("expand[]", x) for x in ("gguf", "downloads", "lastModified", "gated", "tags")]
        data = self._get(f"{HF}/api/models?" + urllib.parse.urlencode([*query.items(), *extra]))
        return data if isinstance(data, list) else []

    def info(self, repo):
        if not re.fullmatch(rf"{PART}/{PART}", str(repo or "")):
            raise ValueError("Nom de dépôt invalide.")
        return self._get(f"{HF}/api/models/{repo}?blobs=true")

    def search(self, text="", source="", sort="downloads"):
        """IA des sources choisies, ou de tout Hugging Face avec ``source="*"``."""
        text = " ".join(str(text or "").split())[:100]
        sort = sort if sort in ("downloads", "lastModified", "trendingScore") else "downloads"
        wanted = [s for s in self.sources() if s["on"] and (not source or s["id"] == source)] if source != "*" else [{"kind": "tout", "uncensored": False, "label": ""}]
        if source == "*" and len(text) < 2:
            raise ValueError("Écris au moins deux lettres pour chercher sur tout Hugging Face.")

        def one(s):
            if s["kind"] == "ollama":
                return [{"id": s["value"], "kind": "ollama", "uncensored": s["uncensored"]}] if text.lower() in s["value"].lower() else []
            query = {"filter": "gguf", "sort": sort, "direction": -1, "limit": 40 if source else 12}
            if text:
                query["search"] = text
            if s["kind"] == "hf":
                if "/" in s["value"]:
                    return [self._row(self.info(s["value"]), s)] if text.lower() in s["value"].lower() else []
                query["author"] = s["value"]
            return [self._row(m, s) for m in self._list(query) if m.get("gated") in (False, None)]
        rows, errors = [], []
        with ThreadPoolExecutor(6) as pool:
            for job in [pool.submit(one, s) for s in wanted]:
                try:
                    rows += job.result()
                except ValueError as exc:
                    errors.append(str(exc))
        if errors and not rows:
            raise ValueError(errors[0])
        unique = {r["id"]: r for r in rows}
        key = "date" if sort == "lastModified" else "downloads"
        return {"rows": sorted(unique.values(), key=lambda r: r.get(key) or 0, reverse=True)[:60], "errors": errors}

    @staticmethod
    def _row(m, source):
        gguf = m.get("gguf") or {}
        return {"id": m["id"], "kind": "hf", "downloads": int(m.get("downloads") or 0), "date": str(m.get("lastModified") or "")[:10], "params_b": round(float(gguf.get("total") or 0) / 1e9, 1),
                "uncensored": bool(source["uncensored"]) or uncensored.is_uncensored(m["id"]) or "uncensored" in (m.get("tags") or [])}

    def repo(self, repo):
        """Versions d'un dépôt, avec leur vraie taille et ce qu'elles donnent sur ce PC."""
        info, hw = self.info(repo), self.engine.refresh_hardware()
        rows, eyes = variants(info)
        self._weigh(info, rows)
        best = choose_variant(rows, hw, self.mode, bool(re.search(r"moe|\d+b-a\d+b", " ".join([info["id"], str((info.get("gguf") or {}).get("architecture") or ""), *map(str, info.get("tags") or [])]).lower())))
        names, free = {m["name"] for m in self.engine.installed_all()}, self._free()
        for r in rows:
            r["state"], r["why"] = ("erreur", r["blocked"]) if r["blocked"] else fit(hw, r["mem"])
            r.update(installed=r["name"] in names, weak=precision(r["quant"]) < 3, disk_ok=free[r["llama"]] >= r["gb"] * 1.05 + 2, best=r is best)
        self._learning(rows, key="name")
        card = info.get("cardData") or {}
        return {"id": info["id"], "url": f"{HF}/{info['id']}", "license": str(card.get("license") or "non précisée"), "vision": eyes, "gated": bool(info.get("gated")),
                "uncensored": self._row(info, {"uncensored": self._from_free_source(info["id"])})["uncensored"], "variants": rows}

    def _free(self):
        """Place libre, en Go : [dossier d'Ollama, dossier du second moteur]."""
        return [disk_free(ollama_folder()), disk_free(self.engine.originals.config()["folder"]) if self.engine.originals else disk_free(Path.home())]

    def _weigh(self, info, rows):
        """Retire de la mémoire nécessaire les tables que le second moteur laisse sur le disque (Qwen4). Seul l'en-tête du dernier morceau est lu."""
        siblings = {s["rfilename"]: s for s in info.get("siblings") or []}

        def table(file):
            key = "table:" + str((siblings[file].get("lfs") or {}).get("sha256") or file)
            if key not in self.cache:
                try:
                    ask = urllib.request.Request(f"{HF}/{info['id']}/resolve/{info.get('sha') or 'main'}/{urllib.parse.quote(file)}", headers={"Range": "bytes=0-65535", "User-Agent": "Atlas-IA/" + __version__})
                    with urllib.request.urlopen(ask, timeout=15) as r:
                        self.cache[key] = (time.monotonic(), gguf_file.only_tables(io.BytesIO(r.read(65536))))
                except (OSError, ValueError):
                    return False
            return self.cache[key][1]
        last = {r["files"][-1]: r for r in rows if len(r["files"]) > 1 and not r["blocked"]}
        groups = {}
        for file in last:
            groups.setdefault((siblings[file].get("lfs") or {}).get("sha256") or file, []).append(file)
        with ThreadPoolExecutor(6) as pool:
            for files, found in zip(groups.values(), pool.map(table, [g[0] for g in groups.values()])):
                for file in files if found else []:
                    last[file]["table"] = file
                    last[file]["mem"] = round(last[file]["gb"] - int(siblings[file].get("size") or 0) / 1e9, 1)

    def job(self, name, kind="modele"):
        """Travail d'installation pour le second moteur : fichiers exacts, tailles et empreintes publiées."""
        _, owner, model, _ = split(name)
        info = self.info(f"{owner}/{model}")
        rows, _ = variants(info)
        row = next((r for r in rows if r["name"] == name), None)
        if not row:
            raise ValueError("Cette version n'est plus publiée. Choisis-en une autre dans « Versions ».")
        if row["blocked"]:
            raise ValueError(row["blocked"])
        self._weigh(info, [row])
        siblings = {s["rfilename"]: s for s in info["siblings"]}
        files, eyes = [], projector(info, row["file"])
        for f in [*row["files"], *([eyes] if eyes else [])]:
            sha = str((siblings[f].get("lfs") or {}).get("sha256") or "")
            if not re.fullmatch(r"[0-9a-f]{64}", sha):
                raise ValueError("L'éditeur ne publie pas l'empreinte de ce fichier : Atlas ne peut pas le vérifier.")
            files.append({"file": f, "size": int(siblings[f]["size"]), "sha256": sha, "eyes": f == eyes, "table": f == row.get("table")})
        return {"kind": kind, "name": name, "repo": info["id"], "revision": str(info.get("sha") or "main"), "folder": self.engine.originals.config()["folder"], "files": files}

    def _from_free_source(self, repo):
        owner = repo.split("/")[0].lower()
        return any(s["uncensored"] and s["value"].lower() in (repo.lower(), owner) for s in self.sources())

    # ------------------------------------------------------------------ vue d'ensemble
    def rows(self):
        hw, free = self.engine.refresh_hardware(), self._free()
        names = {m["name"] for m in self.engine.installed_all()}
        out = []
        for m in self.selection()["models"]:
            mem, llama = m.get("mem", m["gb"]), is_llama(m["id"])
            blocked = bool(m.get("engine")) and not llama
            state, why = ("erreur", "Demande une version plus récente d'Atlas.") if blocked else fit(hw, mem)
            if m.get("moe") and state == "attention":
                why = "Une partie tournera sur le processeur. Elle n'active que peu de poids à chaque mot : elle reste utilisable."
            out.append({"id": m["id"], "label": m["label"], "gb": m["gb"], "rank": m["rank"], "about": m.get("about", ""), "vision": bool(m.get("vision")), "uncensored": bool(m.get("uncensored")),
                        "blocked": blocked, "llama": llama, "mem": mem, "installed": m["id"] in names, "state": state, "why": why, "disk_ok": free[llama] >= m["gb"] * 1.05 + 2, "replaces": m.get("replaces", [])})
        return out

    def best(self, mode=None):
        """La meilleure IA de la sélection pour ce PC, dans ce mode."""
        limit = room(self.engine.refresh_hardware(), mode or self.mode)
        rows = [r for r in self.rows() if not r["uncensored"] and not r["blocked"] and r["mem"] <= limit and (r["disk_ok"] or r["installed"])]
        return max(rows, key=lambda r: (r["rank"], -r["gb"]), default=None)

    def _learning(self, rows, key="id"):
        """Ajoute un statut sans modifier les étiquettes ou le classement existants."""
        from .model_learning import preview
        items = {m["name"]: m for m in self.engine.installed_all()} if self.learning_check else {}
        hw = self.engine.refresh_hardware() if items else {}
        for row in rows:
            found = items.get(row[key])
            row["learning"] = self.learning_check(found, hw) if found else preview()
        return rows

    def view(self):
        data = {"mode": self.mode, "modes": [{"id": k, "label": a, "about": b, "best": self.best(k)} for k, (a, b) in MODES.items()], "models": self.rows(),
                "sources": self.sources(), "updates": self.updates(), "download": dict(self.engine.download), "disk_free": disk_free(ollama_folder())}
        self._learning(data["models"] + [m["best"] for m in data["modes"] if m["best"]])
        return data

    # ------------------------------------------------------------------ installation
    def install(self, name, confirm=False, free=False):
        """Vérifie que l'IA existe, sa taille réelle, la mémoire et le disque, puis lance le téléchargement."""
        if confirm is not True:
            raise ValueError("Autorise explicitement le téléchargement.")
        split(name)
        known = next((m for m in self.selection()["models"] if m["id"] == name), {})
        if known.get("engine") and not is_llama(name):
            raise ValueError("Cette IA demande une version plus récente d'Atlas.")
        if is_llama(name):
            job = self.job(name)
            gb, mem = (round(sum(f["size"] for f in job["files"] if not (skip and f["table"])) / 1e9, 1) for skip in (False, True))
        else:
            job = {"kind": "modele", "name": name}
            gb = mem = round(layers(remote_manifest(name))[1] / 1e9, 1)
        self._check_room(gb, mem, is_llama(name))
        if not is_llama(name):
            self.engine.ensure()
        if name in {m["name"] for m in self.engine.installed_all()}:
            return {"model": name, "installed": True}
        if free and not uncensored.is_uncensored(name):
            self.save(free=[*self.config()["free"], name])
        self.engine.launch(job, f"Téléchargement de {name}…")
        return {"model": name, "started": True, "gb": gb}

    def _check_room(self, gb, mem, llama=False):
        state, why = fit(self.engine.refresh_hardware(force=True), mem)
        if state == "erreur":
            raise ValueError(f"{why} Elle demande {mem} Go de mémoire. Choisis une version plus légère.")
        free = self._free()[llama]
        if free < gb * 1.05 + 2:
            raise ValueError(f"Pas assez de place : il faut environ {gb * 1.05 + 2:.0f} Go libres, il en reste {free:.0f}.")

    def use_free(self, name):
        """IA sans refus préférée pour les niveaux « Non censuré » et « Extrême »."""
        if name and not uncensored.is_uncensored(name):
            raise ValueError("Cette IA garde ses refus : choisis-la dans le menu « Modèle ».")
        self.save(libre=str(name or ""))

    # ------------------------------------------------------------------ mises à jour des IA
    def updates(self):
        """Dernier contrôle, sans ce qui a été installé, supprimé ou ignoré depuis."""
        saved, names = read(self.path, UPDATES), {m["name"]: m for m in self.engine.installed_all()}
        ignored = set(self.config()["ignored"])
        rows = [u for u in saved.get("rows") or [] if u["name"] in names and u["digest"] == str(names[u["name"]].get("digest", "")) and u["key"] not in ignored]
        proposals = []
        limit = room(self.engine.refresh_hardware(), "performance")
        for m in self.rows() if names else []:
            old = [n for n in m["replaces"] if n in names]
            key = "nouvelle:" + m["id"]
            if old and not m["installed"] and not m["blocked"] and m["mem"] <= limit and key not in ignored:
                proposals.append({"key": key, "old": old, **{k: m[k] for k in ("id", "label", "gb", "about", "uncensored", "disk_ok")}})
        return {"rows": rows, "proposals": proposals, "at": saved.get("at"), "failed": saved.get("failed") or [], "checking": self.checking, "error": self.error, "daily": self.config()["daily"]}

    def check(self):
        """Compare chaque IA installée à la version publiée. Seules les empreintes sont lues, aucun poids n'est téléchargé."""
        with self.lock:
            if self.checking:
                return
            self.checking, self.error = True, ""
        try:
            self.refresh_selection()
            aliases = {b["alias"] for b in BRAINS.values()}
            items = [m for m in self.engine.installed_all() if m["name"] not in aliases]

            def one(m):
                if is_llama(m["name"]):
                    return self._newer(m)
                old = local_manifest(m["name"])
                if not old:
                    return None
                new = remote_manifest(m["name"])
                kind = compare(old, new)
                if not kind:
                    return None
                mine = {x.get("digest") for x in old.get("layers") or []}
                size = sum(int(x.get("size") or 0) for x in new.get("layers") or [] if x.get("digest") not in mine)
                stamp = hashlib.sha256(json.dumps(sorted(x.get("digest", "") for x in new.get("layers") or [])).encode()).hexdigest()[:16]
                return {"name": m["name"], "digest": str(m.get("digest", "")), "kind": kind, "gb": round(size / 1e9, 2), "key": f"maj:{m['name']}:{stamp}"}
            rows, failed = [], []
            with ThreadPoolExecutor(4) as pool:
                for m, job in [(m, pool.submit(one, m)) for m in items]:
                    try:
                        rows.append(job.result())
                    except ValueError as exc:
                        failed.append({"name": m["name"], "why": str(exc)})
            write(self.path, UPDATES, {"at": time.time(), "rows": [r for r in rows if r], "failed": failed})
        except Exception as exc:
            self.error = str(exc)[:300]
        finally:
            self.checking = False

    def _newer(self, m):
        """Second moteur : compare les empreintes des fichiers installés à celles publiées. Un fichier ajouté à la main n'a pas de source."""
        mine = self.engine.llama.config()["models"].get(m["name"]) or {}
        if not mine.get("repo"):
            return None
        job, here = self.job(m["name"]), {f["sha256"] for f in mine["files"]}
        fresh = [f for f in job["files"] if f["sha256"] not in here]
        if not fresh:
            return None
        stamp = hashlib.sha256("".join(sorted(f["sha256"] for f in job["files"])).encode()).hexdigest()[:16]
        return {"name": m["name"], "digest": m["digest"], "kind": "version", "gb": round(sum(f["size"] for f in fresh) / 1e9, 2), "key": f"maj:{m['name']}:{stamp}"}

    def start_check(self):
        threading.Thread(target=self.check, daemon=True).start()

    def daily(self, stop):
        """Une fois par jour, si la case est cochée. Attend que le moteur soit prêt pour lire la liste des IA."""
        while not stop.wait(60):
            if self.config()["daily"] and self.engine.ready() and time.time() - float(read(self.path, UPDATES).get("at") or 0) > DAY:
                self.check()

    def update(self, name, confirm=False):
        """Installe la nouvelle version. L'ancienne est gardée jusqu'à la fin de l'essai : voir ``Installer.run_job``."""
        if confirm is not True:
            raise ValueError("Autorise explicitement le téléchargement.")
        row = next((u for u in self.updates()["rows"] if u["name"] == name), None)
        if not row:
            raise ValueError("Aucune mise à jour connue pour cette IA.")
        free = self._free()[is_llama(name)]
        if free < row["gb"] * 1.05 + 2:
            raise ValueError(f"Pas assez de place : l'ancienne version est gardée pendant l'essai. Il faut environ {row['gb'] * 1.05 + 2:.0f} Go libres, il en reste {free:.0f}.")
        if not is_llama(name):
            self.engine.ensure()
        self.engine.launch(self.job(name, "maj") if is_llama(name) else {"kind": "maj", "name": name}, f"Mise à jour de {name}…")

    def ignore(self, key):
        if not re.match(r"(?:maj|nouvelle):", str(key)):
            raise ValueError("Proposition inconnue.")
        self.save(ignored=[*(k for k in self.config()["ignored"] if k != key), str(key)[:400]][-300:])

