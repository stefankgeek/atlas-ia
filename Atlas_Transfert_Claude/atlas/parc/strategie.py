"""Orchestrateur (v0.48.0) : où faire tourner une IA, et de quelle façon.

La règle est simple : Atlas calcule des répartitions possibles, les essaie pour de vrai avec llama.cpp, puis garde la plus rapide.
Un appareil qui ralentit l'ensemble n'est donc jamais retenu, sauf si l'IA ne tient pas sans lui.

- Par couches (pipeline) : chaque appareil garde quelques couches et leur mémoire de conversation (cache KV).
- Par experts (MoE) : les couches restent sur le PC, seuls des experts partent sur un appareil.
- Par le SSD (v0.63.0) : ce qui ne tient dans aucune mémoire reste dans le fichier, que llama.cpp relit au besoin (mmap). Très lent, mais une
  IA trop grosse pour toutes les machines réunies démarre quand même. Avec un modèle MoE, seuls les experts choisis sont relus.
- Décodage spéculatif : le PC devine plusieurs mots d'avance, avec une petite IA ou d'après le texte déjà écrit.

Les vitesses affichées sont toujours mesurées. Une estimation sert seulement à choisir quoi essayer d'abord.
"""
import itertools
import json
import re
import subprocess
import threading
import time
from pathlib import Path

from .. import gguf_file, gpu
from ..background import Stopped
from ..llamacpp import LOG, NO_WINDOW, PREFIX, LlamaCpp
from ..worker import secure_write

SHARED = PREFIX + "reparti/"
GIB, MIB = 1024 ** 3, 1024 ** 2
CTX, SPARE = 8192, 700 * MIB           # contexte du second moteur, et place gardée sur chaque appareil pour ses calculs
GPU_SPEED = {"apple": 100e9, "adreno": 30e9, "mali": 25e9}      # octets/s, ordre de grandeur pour trier les essais ; jamais affiché
MODES = {"auto": "Automatique", "performance": "Performance", "intensif": "Intensif", "capacite": "Capacité maximale", "eco": "Économie d'énergie", "apprentissage": "Apprentissage continu"}
PROMPTS = ("Explique en français comment fonctionne un moteur électrique : le rotor, le stator, le champ magnétique et le courant. Donne ensuite trois exemples d'appareils de la maison qui en contiennent un, avec leur puissance habituelle.\n\nRéponse :",
           "Recopie ce programme Python en ajoutant un commentaire à chaque ligne.\n\ndef moyenne(valeurs):\n    total = 0\n    for v in valeurs:\n        total = total + v\n    if len(valeurs) == 0:\n        return 0\n    return total / len(valeurs)\n\nRéponse :\n\ndef moyenne(valeurs):")
TOKENS = 64
BACK = 20               # secondes laissées au moteur d'un appareil qui vient de revenir
HISTORY, KEEP = "parc-mesures.jsonl", 500       # chaque essai réel, réussi ou raté : matière première pour améliorer la répartition


def anatomy(files):
    """Ce qu'il faut savoir d'une IA pour la répartir : taille de chaque couche, part des experts, cache KV par couche."""
    settings, tensors = {}, {}
    for f in files:
        s, t = gguf_file.sizes(f)
        settings = settings or s
        tensors.update(t)
    arch = str(settings.get("general.architecture", ""))
    get = lambda key, default=0: settings.get(f"{arch}.{key}", default)
    n = int(get("block_count") or 0)
    if not n:
        raise ValueError("Atlas ne sait pas répartir cette IA.")
    layers, experts = [0] * n, [0] * n
    for name, size in tensors.items():
        m = re.match(r"blk\.(\d+)\.(.+)", name)
        if m and int(m[1]) < n:
            layers[int(m[1])] += size
            if "_exps" in m[2]:
                experts[int(m[1])] += size
    one = lambda v: max(v) if isinstance(v, list) and v else v or 0
    heads, width = one(get("attention.head_count")) or 1, int(get("embedding_length") or 0)
    kv_heads = one(get("attention.head_count_kv")) or heads
    size = int(get("attention.key_length") or width // heads) + int(get("attention.value_length") or width // heads)
    return {"arch": arch, "layers": layers, "experts": experts, "total": sum(tensors.values()), "outside": sum(tensors.values()) - sum(layers), "kv": kv_heads * size * 2, "width": width, "moe": bool(sum(experts)),
            "vocab": tensors.get("token_embd.weight", 0)}


def place(model, spots, ctx=CTX):
    """Répartition la plus rapide selon l'estimation, ou None si l'IA ne tient pas.

    ``spots`` : [{"id", "kind": "cpu" | "gpu" | "rpc", "free": octets, "speed": octets/s, "hop": secondes}]. Chaque appareil distant
    coûte un aller-retour par mot : Atlas compare donc toutes les combinaisons, y compris celle qui n'en utilise aucun."""
    n, unit = len(model["layers"]), max(model["layers"]) + model["kv"] * ctx
    # Autant de machines que la personne en relie ; au-delà de six, seules les plus rapides sont combinées, sinon le nombre de cas exploserait.
    remote, local = sorted((s for s in spots if s["kind"] == "rpc"), key=lambda s: (-s["speed"], s.get("hop", 0)))[:6], [s for s in spots if s["kind"] != "rpc"]
    best = None
    for k in range(len(remote) + 1):
        for chosen in itertools.combinations(remote, k):
            left, counts, cost = n, {}, 0.0
            for s in sorted([*local, *chosen], key=lambda s: -s["speed"]):
                room = max(0, s["free"] - (model["outside"] if s["kind"] != "rpc" and not counts else 0) - SPARE)
                take = min(left, int(room // unit))
                if take:
                    counts[s["id"]] = take
                    cost += take * unit / s["speed"] + s.get("hop", 0)
                    left -= take
            if left or any(s["id"] not in counts for s in chosen):
                continue
            if best is None or cost < best["cost"]:
                best = {"counts": counts, "cost": cost, "remote": [s["id"] for s in chosen]}
    return best


def layer_args(model, spots, plan):
    """Réglages de llama-server pour cette répartition. L'ordre : processeur du PC, appareils, carte du PC, puis la sortie.

    La dernière étape (la sortie, un nombre par mot du vocabulaire) reste toujours sur le PC : sinon elle traverserait le réseau à chaque mot."""
    chosen = [s for s in spots if plan["counts"].get(s["id"]) and s["kind"] not in ("cpu", "ssd")]
    if not chosen:
        return ["-ngl", "0", "-fit", "off"]
    chosen.sort(key=lambda s: s["kind"] == "gpu")
    split = [plan["counts"][s["id"]] for s in chosen]
    away = sum(split)
    split[-1] += 1
    args = ["--device", ",".join(s["device"] for s in chosen), "-ngl", str(away + 1), "-ts", ",".join(map(str, split)), "-fit", "off"]
    if chosen[-1]["kind"] != "gpu":
        args += ["-ot", r"^(output|token_embd)\.weight$=CPU"]
    return args


def expert_args(model, spots, target, free):
    """Experts des dernières couches sur ``target``, tout le reste sur le PC."""
    names, room = [], free - SPARE
    for i in range(len(model["layers"]) - 1, -1, -1):
        if model["experts"][i] and room >= model["experts"][i]:
            room -= model["experts"][i]
            names.append(str(i))
    if not names:
        return None
    local = [s["device"] for s in spots if s["kind"] == "gpu"]
    return {"args": ["--device", ",".join([*local, target["device"]]), "-ngl", str(len(model["layers"]) + 1) if local else "0", "-ts", ",".join(["1"] * len(local) + ["0"]), "-fit", "off",
                     "-ot", r"blk\.(%s)\.ffn_.*_exps.*=%s" % ("|".join(sorted(names, key=int)), target["buffer"])], "layers": len(names)}


def cohesion(model, spots, ctx=CTX):
    """Modèle MoE plus gros que la mémoire : tout ce qui sert à chaque mot au plus près, et les experts là où il reste de la place.

    Ordre des experts : carte du PC, puis appareils du plus rapide au plus lent, puis mémoire et SSD du PC. None si ce PC ne peut pas porter le reste."""
    if not model["moe"]:
        return None
    cards, away = [s for s in spots if s["kind"] == "gpu"], sorted((s for s in spots if s["kind"] == "rpc"), key=lambda s: (s.get("hop", 0), -s["speed"]))
    ram = sum(s["free"] for s in spots if s["kind"] == "cpu")
    base = model["total"] - sum(model["experts"]) + model["kv"] * ctx * len(model["layers"])
    card = next((s for s in cards if s["free"] - SPARE >= base), None)
    if not card and ram < base:
        return None
    left, rules, used = [i for i, e in enumerate(model["experts"]) if e], [], []
    kept = 0
    for s in [*([card] if card else []), *away]:
        room, mine = s["free"] - SPARE - (base if s is card else 0), []
        while left and room >= model["experts"][left[0]]:
            room -= model["experts"][left[0]]
            mine.append(str(left.pop(0)))
        if mine and s is card:
            kept = len(mine)
        elif mine:
            used.append(s)
            rules += ["-ot", r"blk\.(%s)\.ffn_.*_exps.*=%s" % ("|".join(mine), s["buffer"])]
    if left:
        rules += ["-ot", r"blk\.(%s)\.ffn_.*_exps.*=CPU" % "|".join(map(str, left))]
    devices = [*([card["device"]] if card else []), *(s["device"] for s in used)]
    args = [*(["--device", ",".join(devices)] if devices else []), "-ngl", str(len(model["layers"]) + 1) if card else "0"]
    if len(devices) > 1:
        args += ["-ts", ",".join(["1"] * bool(card) + ["0"] * len(used))]
    return {"args": [*args, "-fit", "off", *rules], "remote": [s["id"] for s in used], "ssd": bool(left) and sum(model["experts"][i] for i in left) + (0 if card else base) > ram, "layers": len(model["experts"]) - len(left), "card": kept}


def disk_speed(path, size=32 * MIB, spots=4):
    """Vitesse de lecture du disque qui porte cette IA, en octets par seconde, à des endroits pris au hasard."""
    import random
    total, begin, done = Path(path).stat().st_size, time.perf_counter(), 0
    with open(path, "rb", buffering=0) as f:
        for _ in range(spots):
            f.seek(random.randrange(max(1, total - size)))
            done += len(f.read(size))
    return done / max(1e-6, time.perf_counter() - begin)


def answer_time(r, prompt=400, words=300):
    """Durée d'une réponse habituelle, en secondes : lire la question, puis écrire."""
    return prompt / max(0.01, r["lecture"]) + words / max(0.01, r["ecriture"])


class Bench(LlamaCpp):
    """Le second moteur, à part de celui du chat, pour les essais."""

    def __init__(self, path, engine):
        super().__init__(path)
        self.engine, self.files = engine, {}

    def models(self):
        return self.files

    def try_out(self, row, check, slow=False):
        """Charge l'IA avec ces réglages et la fait écrire. Le premier passage sert de mise en route et n'est pas compté.

        ``slow`` : une partie est relue sur le SSD ; un essai court suffit pour la mesurer."""
        self.files = {"essai": row}
        begin = time.monotonic()
        self.load("essai", CTX)
        out = {"chargement": round(time.monotonic() - begin, 1), "parts": parts(self.path)}
        read = write = first = 0.0
        words = seen = 0
        for i, prompt in enumerate(("Bonjour", "Le moteur électrique contient") if slow else (PROMPTS[0], *PROMPTS)):
            check()
            limit = 1800 if slow else 600
            with self._open("/completion", {"prompt": prompt, "n_predict": (1 if not i else 8) if slow else 16 if not i else TOKENS, "temperature": 0, "ignore_eos": True, "cache_prompt": False}, limit) as r:
                t = json.load(r)["timings"]
            if i:
                read, write, words, seen = read + t["prompt_ms"], write + t["predicted_ms"], words + t["predicted_n"], seen + t["prompt_n"]
                first = max(first, t["prompt_ms"])
        return {**out, "lecture": round(seen * 1000 / max(read, 0.001), 1), "ecriture": round(words * 1000 / max(write, 0.001), 1), "attente_ms": round(first)}


def parts(folder):
    """Où llama.cpp a vraiment mis les poids et le cache KV, d'après son journal : [(nom, Mio de poids, Mio de cache)]."""
    try:
        text = (Path(folder) / LOG).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    found = {}
    for i, rx in enumerate((r"load_tensors:\s+(\S+) model buffer size\s*=\s*([\d.]+) MiB", r"llama_kv_cache:\s+(\S+) KV buffer size\s*=\s*([\d.]+) MiB")):
        for name, size in re.findall(rx, text):
            name = "CPU" if name.startswith("CPU") else name
            found.setdefault(name, [0.0, 0.0])[i] += float(size)
    return [[k, round(a), round(b)] for k, (a, b) in found.items() if a + b >= 1]


class Strategy:
    """Choix, essais et mise en route de l'IA répartie."""

    def __init__(self, parc):
        self.parc, self.state = parc, parc.state
        self.lock, self.cancel = threading.RLock(), threading.Event()
        self.running, self.last_run, self.message, self.progress, self.error = False, 0.0, "", 0.0, ""
        self.active, self.degraded, self.idle_since = None, [], 0.0
        self.state.llama.shared = self

    # ------------------------------------------------------------------ branché dans le second moteur
    def models(self):
        """IA répartie, sous un nom à part : l'IA d'origine reste utilisable comme avant."""
        a = self.active
        if not a:
            return {}
        try:
            args = self.arguments(a)
        except ValueError:
            return {}
        return {a["name"]: {"repo": "", "folder": "", "revision": "", "arch": a["arch"], "caps": a["caps"], "main": a["files"][0], "mmproj": "", "digest": a["digest"], "mine": False, "args": args,
                            "files": [{"path": f, "file": Path(f).name, "size": Path(f).stat().st_size if Path(f).is_file() else 0} for f in a["files"]]}}

    def arguments(self, a):
        """Remplace les noms d'appareils par les entrées locales de leurs tunnels, qui changent à chaque ouverture."""
        points = []
        for i in a["devices"]:
            t = self.parc.tunnels.get(i)
            if not t:
                raise ValueError("Appareil absent.")
            points.append("127.0.0.1:%d" % t.port)
        fill = lambda x: re.sub(r"@(\d+)@", lambda m: points[int(m[1])], x)
        return [*(["--rpc", ",".join(points)] if points else []), *(fill(x) for x in a["args"]), "-lv", "4"]

    def recover(self, name):
        """Le moteur s'est arrêté pendant une réponse. Vrai si une nouvelle répartition, sans l'appareil perdu, est prête."""
        a = self.active
        if not a or name != a["name"] or not a["devices"]:
            return False
        end = time.monotonic() + 12
        while time.monotonic() < end:                   # le temps que l'appareil perdu se fasse remarquer
            if self.lost_devices(a):
                break
            time.sleep(0.5)
        gone = self.lost_devices(a)
        self.parc.say(("Appareil perdu : " + ", ".join(self.parc.name(i) for i in gone) if gone else "Le calcul réparti s'est arrêté") + ". Atlas reprend la réponse.")
        return self.replan(gone) if gone else True

    def lost_devices(self, a):
        return [i for i in a["devices"] if not self.parc.lending(i, 7)]          # un appareil qui prête sa mémoire parle toutes les 2 secondes

    # ------------------------------------------------------------------ matériel
    def spots(self, devices):
        """Places disponibles, dites par llama.cpp lui-même : cartes du PC, appareils à travers leur tunnel, et RAM du PC."""
        llama, cfg = self.state.llama, gpu.load(self.state.path)
        points = {i: "127.0.0.1:%d" % self.parc.tunnels[i].port for i in devices}
        args = [str(llama.binary()), *(["--rpc", ",".join(points.values())] if points else []), "--list-devices"]
        env = {**gpu.apply(__import__("os").environ, cfg), "GGML_RPC_NO_RDMA": "1"}
        end = time.monotonic() + BACK
        while True:
            try:
                out = subprocess.run(args, capture_output=True, timeout=60, cwd=llama.folder, env=env, stdin=subprocess.DEVNULL, creationflags=NO_WINDOW).stdout.decode("utf-8", "replace")
            except subprocess.TimeoutExpired as exc:
                raise ValueError("Un appareil ne répond pas au moteur.") from exc
            if all(p in out for p in points.values()) or time.monotonic() > end:
                break
            self.check()                                # un appareil qui vient de redémarrer passe encore pour prêt : son moteur a besoin de quelques secondes
            time.sleep(0.5)
        rows, order = [], list(points)
        for name, label, total, free in re.findall(r"(?m)^\s+(\w+): (.*) \((\d+) MiB, (\d+) MiB free\)", out):
            i = next((k for k, p in points.items() if p in label), None)
            if i:
                d = self.parc.live[i]
                lend, card = d.get("lend", 0) * GIB, next(iter(d.get("gpus") or ()), None) or next((g for g in self.parc.device(i)["info"].get("gpus") or () if (g.get("vram") or 0) >= 2), None)
                net, m = self.parc.device(i).get("bench", {}).get("reseau_pc") or {}, self.parc.device(i).get("bench") or {}
                fast = card and int(total) * MIB < (d.get("ram") or 0) * GIB * 0.9
                part = (self.parc.limits(i)["puissance"] or 100) / 100              # v0.63.0 : la carte ne prête que la part de mémoire choisie
                rows.append({"id": i if i not in {r["id"] for r in rows} else i + "+" + name, "device": name, "buffer": "RPC0[@%d@]" % order.index(i), "kind": "rpc", "free": int(free) * MIB * part if fast else min(int(free) * MIB, lend),
                             "speed": GPU_SPEED.get(card.get("vendor"), 150e9) if fast else (m.get("memoire") or 8) * 1e9, "hop": (net.get("latence") or 5) / 1000 + 8 * 4 * 2048 * 2 / ((net.get("envoi") or 50) * 1e6)})
            elif cfg.get("device") != "cpu":
                rows.append({"id": name, "device": name, "buffer": name, "kind": "gpu", "free": int(free) * MIB, "speed": 150e9})
        if points and not any(r["kind"] == "rpc" for r in rows):
            raise ValueError("Les appareils n'ont pas répondu au moteur.")
        from .appareil import memory
        _, free = memory()
        rows.append({"id": "cpu", "device": "", "buffer": "CPU", "kind": "cpu", "free": max(0.0, free - 1.5) * 0.85 * GIB, "speed": (self.parc.config.get("bench", {}).get("memoire") or 12) * 1e9})
        return rows

    # ------------------------------------------------------------------ essais
    def candidates(self, files, model, devices, quick=False):
        """Façons de faire à essayer, la plus prometteuse d'abord. ``args`` peut contenir @0@ : entrée du premier appareil."""
        spots = self.spots(devices)
        local = place(model, [s for s in spots if s["kind"] != "rpc"])
        out = []
        if local:
            out.append({"id": "local", "label": "Ce PC seul", "devices": [], "args": []})
            if not quick:
                out.append({"id": "elan", "label": "Ce PC, en devinant d'après le texte", "devices": [], "args": ["--spec-type", "ngram-mod"]})
                draft = self.draft(files, model)
                if draft:
                    out.append({"id": "brouillon", "label": "Ce PC, aidé d'une petite IA (" + draft[0] + ")", "devices": [], "args": ["-md", draft[1], "--spec-type", "draft-simple"]})
        used = set()
        for group in [devices, *([[d] for d in devices] if len(devices) > 1 and not quick else [])]:
            chosen = [s for s in spots if s["kind"] != "rpc" or s["id"].split("+")[0] in group]
            plan = self.spread(model, chosen, bool(local))
            key = json.dumps(plan and plan["counts"], sort_keys=True)
            if plan and plan["remote"] and key not in used:
                used.add(key)
                mine = [i for i in devices if any(r.split("+")[0] == i for r in plan["remote"])]
                out.append({"id": "couches-" + "-".join(mine), "label": "Couches réparties avec " + ", ".join(self.parc.name(i) for i in mine), "devices": mine, "args": self.renumber(layer_args(model, chosen, plan), spots, devices, mine)})
        if model["moe"]:
            for s in [s for s in spots if s["kind"] == "rpc"][:1 if quick else 3]:
                i = s["id"].split("+")[0]
                e = local and expert_args(model, spots, s, min(s["free"], sum(model["experts"]) / 2 + SPARE if local else s["free"]))
                if e:
                    out.append({"id": "experts-" + i, "label": f"Experts de {e['layers']} couches sur {self.parc.name(i)}", "devices": [i], "args": self.renumber(e["args"], spots, devices, [i])})
        if not local:
            out += self.beyond(files, model, devices, spots, bool(out))
        return out

    def beyond(self, files, model, devices, spots, fits):
        """v0.63.0 : l'IA est trop grosse pour ce PC. Toutes les mémoires servent ensemble : carte, RAM, machines reliées, puis SSD."""
        out, speed = [], disk_speed(files[0])
        self.parc.say(f"IA plus grosse que la mémoire de ce PC : le reste sera relu sur le disque, mesuré à {speed / 1e9:.1f} Go par seconde.")
        whole = cohesion(model, spots)
        if whole:
            mine = [i for i in devices if any(r.split("+")[0] == i for r in whole["remote"])]
            where = [x for x in ("la carte" if whole["card"] else "", "la mémoire", ", ".join(self.parc.name(i) for i in mine), "le SSD" if whole["ssd"] else "") if x]
            out.append({"id": "cohesion", "label": "Experts répartis entre " + ", ".join(where[:-1]) + " et " + where[-1], "devices": mine, "args": self.renumber(whole["args"], spots, devices, mine) if mine else whole["args"], "ssd": whole["ssd"]})
        room = sum(s["free"] for s in spots if s["kind"] == "cpu")
        if not fits and room > model["outside"] + model["kv"] * CTX * len(model["layers"]):
            plan = place(model, [*spots, {"id": "ssd", "kind": "ssd", "free": model["total"] * 4, "speed": speed}])
            if plan and plan["remote"]:
                mine = [i for i in devices if any(r.split("+")[0] == i for r in plan["remote"])]
                out.append({"id": "ssd-" + "-".join(mine), "label": "Couches réparties avec " + ", ".join(self.parc.name(i) for i in mine) + ", le reste sur le SSD", "devices": mine, "args": self.renumber(layer_args(model, spots, plan), spots, devices, mine), "ssd": True})
            out.append({"id": "ssd", "label": "Ce PC et son SSD", "devices": [], "args": [], "ssd": True})
        return out

    @staticmethod
    def spread(model, spots, fits):
        """Répartition à essayer. Quand l'IA tient sur le PC, on force un partage modéré : seule la mesure dira s'il aide."""
        plan = place(model, spots)
        if plan and plan["remote"] or not fits:
            return plan
        unit = max(model["layers"]) + model["kv"] * CTX
        remote = [s for s in spots if s["kind"] == "rpc" and s["free"] - SPARE >= unit]
        if not remote:
            return None
        shares, n = {}, len(model["layers"])
        weight = sum(s["speed"] for s in spots if s["kind"] != "cpu" or not any(x["kind"] == "gpu" for x in spots))
        for s in remote:
            shares[s["id"]] = max(1, min(int((s["free"] - SPARE) // unit), round(n * 0.8 * s["speed"] / weight)))
        while sum(shares.values()) >= n:
            top = max(shares, key=shares.get)
            shares[top] -= 1
        rest = [s for s in spots if s["kind"] != "rpc"]
        left = place({**model, "layers": model["layers"][:n - sum(shares.values())]}, rest)
        return left and {"counts": {**left["counts"], **shares}, "remote": list(shares), "cost": 0}

    @staticmethod
    def renumber(args, spots, devices, mine):
        """llama.cpp numérote les appareils dans l'ordre de ``--rpc``. On ne lui donne que ceux qui servent : leurs numéros changent."""
        kept = [s for s in spots if s["kind"] == "rpc" and s["id"].split("+")[0] in mine]
        names = {s["device"]: "RPC%d" % k for k, s in enumerate(kept)}
        points = {"@%d@" % devices.index(i): "@%d@" % k for k, i in enumerate(mine)}
        out = [re.sub(r"@\d+@", lambda m: points.get(m[0], m[0]), a) for a in args]
        at = out.index("--device") + 1
        out[at] = ",".join(names.get(x, x) for x in out[at].split(","))
        return out

    def draft(self, files, model):
        """(nom, fichier) d'une IA installée de la même famille, au moins quatre fois plus petite."""
        for m in sorted(self.state.neurolab.models(), key=lambda m: m["gb"]):
            if m["ok"] and m.get("arch") == model["arch"].replace("moe", "") and 0 < m["gb"] * 4e9 < model["total"] and not m["name"].startswith(SHARED):
                try:
                    path = self.state.neurolab.source(m["name"])[0]
                    if str(path) not in files and anatomy([path])["vocab"]:
                        return m["name"], str(path)
                except (ValueError, OSError):
                    continue
        return None

    def files(self, name):
        if name.startswith(PREFIX):
            m = self.state.llama.models().get(name)
            if not m or name.startswith(SHARED):
                raise ValueError("Choisis une IA installée.")
            return [f["path"] for f in m["files"] if f["path"] != m.get("mmproj")], list(m["caps"])
        path, _ = self.state.neurolab.source(name)
        return [str(path)], [c for c in self.state.engine.capabilities(name) if c != "vision"]

    def check(self):
        if self.cancel.is_set() or self.parc.closing.is_set():
            raise Stopped()

    def say(self, text, progress=None):
        self.message = text
        if progress is not None:
            self.progress = progress
        self.parc.say(text)

    def prepare(self, wanted=None):
        """Prépare le moteur du PC, puis celui des appareils qui acceptent de partager leur mémoire. Rend ceux qui sont prêts."""
        self.say("Préparation du moteur sur ce PC…", 0.02)
        self.state.llama.prepare(self.cancel)
        ids = [d["id"] for d in self.parc.config["devices"] if self.parc.usable(d["id"], "partage") and (wanted is None or d["id"] in wanted)]
        need = [i for i in ids if not self.parc.live[i].get("engine_ready")]
        if need:
            self.say("Installation du moteur officiel sur : " + ", ".join(map(self.parc.name, need)), 0.05)
            rows = self.parc.queue.gather([self.parc.queue.add("moteur", {}, "Installer le moteur", only=i, priority=0) for i in need], self.check, 1200)
            bad = {i for i, r in zip(need, rows) if r["state"] != "fait"}
            for i, r in zip(need, rows):
                if i in bad:
                    self.parc.say(f"{self.parc.name(i)} : {r['error']}")
            ids = [i for i in ids if i not in bad]
        for i in ids:
            self.parc.share(i, True)
        end = time.monotonic() + 40
        while ids and time.monotonic() < end and not all(self.parc.lending(i) for i in ids):
            self.check()
            time.sleep(0.3)
        ready = [i for i in ids if self.parc.lending(i)]
        for i in ids:
            if i not in ready:
                self.parc.share(i, False)
                self.parc.say(f"{self.parc.name(i)} ne partage pas sa mémoire : {self.parc.live.get(i, {}).get('error') or 'pas de réponse'}")
        return ready

    def launch(self, name, quick=False, devices=None, force=False):
        """« Démarrer » (essai court) ou « Optimiser automatiquement » (toutes les façons de faire)."""
        with self.lock:
            if self.running:
                raise ValueError("Un essai est déjà en cours.")
            files, caps = self.files(str(name))
            if "embedding" in caps and "completion" not in caps:
                raise ValueError("Cette IA sert à l'index de la mémoire : elle n'écrit pas, donc elle ne peut pas être répartie. Choisis une IA du chat.")
            if self.state.evolutive.mode == "strict":
                raise ValueError("L'indépendance stricte interdit les IA du chat. Change ce mode d'abord.")
            self.running, self.error, self.progress = True, "", 0.0
            self.cancel.clear()
        threading.Thread(target=self._work, args=(str(name), files, caps, quick, devices, force), daemon=True).start()

    def _work(self, name, files, caps, quick, devices, force):
        bench, held = Bench(self.state.path, self.state.engine), False
        try:
            ready = self.prepare(devices)
            model = anatomy(files)
            while not (held := self.state.chat_lock.acquire(timeout=1)):
                self.check()
                self.message = "Attend la fin de la réponse en cours."
            self.state.engine.unload()
            bench.binary, bench.prepare = self.state.llama.binary, lambda stop=None: None
            plans = self.candidates(files, model, ready, quick)
            if not plans:
                raise ValueError(f"Cette IA ({model['total'] / GIB:.1f} Gio) ne tient pas, même avec les appareils connectés.")
            if force and any(p["devices"] for p in plans):
                plans = [p for p in plans if p["devices"]]
            rows = []
            for k, p in enumerate(plans):
                self.check()
                self.say(f"Essai {k + 1} sur {len(plans)} : {p['label']}", 0.1 + 0.85 * k / len(plans))
                row = {**p, "at": time.time()}
                try:
                    row.update(bench.try_out({"main": files[0], "files": [], "args": self.arguments(p)}, self.check, bool(p.get("ssd"))))
                    row["watts"], row["watts_measured"] = self.parc.watts(p["devices"])
                except Stopped:
                    raise
                except Exception as exc:
                    row["error"] = str(exc)[:300]
                bench.stop()
                rows.append(row)
                self.remember(name, model, row)
            self.parc.keep_results(name, rows, model)
            good = [r for r in rows if "error" not in r]
            if not good:
                raise ValueError("Aucun essai n'a réussi. " + rows[0]["error"])
            best = self.choose(good)
            self.use(name, files, caps, model, best)
            alone = next((r for r in good if r["id"] == "local"), None)
            gain = f" au lieu de {alone['ecriture']:g}" if alone and best is not alone else ""
            self.say(f"Meilleur choix mesuré : {best['label']}, {best['ecriture']:g} tokens par seconde{gain}.", 1.0)
        except Stopped:
            self.say("Essai arrêté.")
        except Exception as exc:
            self.error = str(exc)[:400] or type(exc).__name__
            self.say("Calcul réparti : " + self.error)
        finally:
            bench.stop()
            if held:
                self.state.chat_lock.release()
            keep = set(self.active["devices"]) if self.active else set()
            for d in self.parc.config["devices"]:
                self.parc.share(d["id"], d["id"] in keep)
            self.running, self.last_run = False, time.time()

    def remember(self, name, model, row):
        """Garde chaque essai avec l'état des machines à ce moment : vitesses, réseau, puissance prêtée, échecs. Rien ne quitte ce PC."""
        def device(i):
            d, live = self.parc.device(i), self.parc.live.get(i, {})
            net = (d.get("bench") or {}).get("reseau_pc") or {}
            return {"id": i, "nom": d["name"], "latence_ms": net.get("latence"), "envoi_mbit": net.get("envoi"), "reception_mbit": net.get("reception"), "puissance": self.parc.limits(i)["puissance"] or None, "memoire_gio": live.get("lend")}
        entry = {"at": round(row["at"]), "ia": name, "octets": model["total"], "moe": model["moe"], "mode": self.parc.config["mode"], **{k: row.get(k) for k in ("id", "label", "ssd", "lecture", "ecriture", "attente_ms", "chargement", "parts", "watts", "error")}, "appareils": [device(i) for i in row["devices"]]}
        try:
            secure_write(self.parc.file.parent / HISTORY, "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in [*self.history(), entry][-KEEP:]).encode())
        except OSError as exc:
            self.parc.say(f"Mesure non gardée : {exc}")

    def history(self):
        """Tous les essais gardés, du plus ancien au plus récent. Une ligne abîmée est ignorée."""
        rows = []
        try:
            for line in (self.parc.file.parent / HISTORY).read_text(encoding="utf-8").splitlines():
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    continue
        except OSError:
            pass
        return rows

    def choose(self, rows):
        """Selon le mode : la réponse la plus rapide, la moins gourmande, ou celle qui libère la mémoire de ce PC."""
        mode, alone = self.parc.config["mode"], next((r for r in rows if r["id"] == "local"), None)
        if mode == "eco" and all(r.get("watts") for r in rows):
            return min(rows, key=lambda r: answer_time(r) * r["watts"])
        if mode == "capacite":
            rows = [r for r in rows if r["devices"]] or rows
        best = min(rows, key=answer_time)
        if mode in ("auto", "apprentissage") and alone and best["devices"] and answer_time(alone) <= answer_time(best) * 1.1:
            return alone                                # moins de 10 % de gain : les appareils restent libres
        return best

    def use(self, name, files, caps, model, row):
        stamp = "".join(f"{f}{Path(f).stat().st_size}" for f in files) + json.dumps(row["args"])
        import hashlib
        short = re.sub(r"[^A-Za-z0-9_.-]+", "-", name.removeprefix(PREFIX).rsplit("/", 1)[-1])[:60]
        with self.lock:
            self.active = {"name": SHARED + short, "source": name, "files": files, "caps": caps, "arch": model["arch"], "digest": hashlib.sha256(stamp.encode()).hexdigest(), "total": model["total"],
                           **{k: row[k] for k in ("id", "label", "devices", "args", "ecriture", "lecture", "attente_ms", "parts")}}
            self.degraded = []
        self.parc.remember_active(self.active)

    # ------------------------------------------------------------------ vie du calcul réparti
    def replan(self, gone):
        """Nouvelle répartition sans les appareils perdus. Elle n'est pas mesurée : la réponse en cours attend."""
        with self.lock:
            a = self.active
            rest = [i for i in a["devices"] if i not in gone]
            try:
                model = anatomy(a["files"])
                plans = self.candidates(a["files"], model, rest, quick=True)
            except (ValueError, OSError) as exc:
                self.error = str(exc)
                return False
            plan = next((p for p in plans if p["id"] == "local"), None) or next(iter(plans), None)
            if not plan:
                self.error = "Sans " + ", ".join(map(self.parc.name, gone)) + ", cette IA ne tient plus en mémoire."
                return False
            self.degraded = self.degraded or [{k: a[k] for k in ("id", "label", "devices", "args", "ecriture", "lecture", "attente_ms", "parts")}]
            self.active = {**a, **plan, "ecriture": None, "lecture": None, "attente_ms": None, "parts": []}
        return True

    def tick(self):
        """Toutes les quelques secondes : coupe un appareil disparu, et remet la bonne répartition quand il est revenu."""
        a = self.active
        if not a or self.running:
            return
        for i in a["devices"]:
            if not self.parc.lending(i, 12) and self.parc.tunnels.get(i):
                self.parc.tunnels[i].cut()              # llama-server s'arrête, et la réponse reprend sans lui
        busy = self.state.chat_lock.locked()
        if self.degraded and not busy:
            wanted = self.degraded[0]["devices"]
            back = all(self.parc.usable(i, "partage") for i in wanted)
            if back:
                for i in wanted:
                    self.parc.share(i, True)
            if not back or not all(self.parc.lending(i) for i in wanted):
                self.idle_since = 0.0
            elif not self.idle_since:
                self.idle_since = time.monotonic()
            elif time.monotonic() - self.idle_since > 60:
                with self.lock:
                    self.active, self.degraded, self.idle_since = {**a, **self.degraded[0]}, [], 0.0
                self.parc.say("Appareil revenu : Atlas reprend la meilleure répartition.")

    def stop(self):
        """Arrête les essais et le calcul réparti, et libère les appareils."""
        self.cancel.set()
        with self.lock:
            a, self.active, self.degraded = self.active, None, []
        if a and self.state.llama.name == a["name"]:
            self.state.llama.stop()
        for d in self.parc.config["devices"]:
            self.parc.share(d["id"], False)
        self.parc.remember_active(None)

    halt = stop

    def view(self):
        a = self.active
        out = {"running": self.running, "message": self.message, "progress": round(self.progress, 2), "error": self.error, "active": None}
        if a:
            llama = self.state.llama
            loaded = llama.name == a["name"] and llama.alive()
            where = parts(self.state.path) if loaded else a.get("parts") or []
            names = {}
            for i in a["devices"]:
                t = self.parc.tunnels.get(i)
                names["127.0.0.1:%d" % t.port if t else "?"] = i
            rows = []
            for k, (name, weights, cache) in enumerate(where):
                m = re.search(r"\[(.+)\]", name)
                device = names.get(m[1]) if m else ""
                if m and not device:                    # mesure d'avant : le tunnel a changé de numéro, l'ordre reste le même
                    remote = [p for p in where if "[" in p[0]]
                    device = a["devices"][min(remote.index(where[k]), len(a["devices"]) - 1)] if a["devices"] else ""
                rows.append({"device": device or "", "label": self.parc.name(device) if device else "Processeur de ce PC" if name.startswith("CPU") else "Carte de ce PC", "weights": weights, "cache": cache})
            out["active"] = {**{k: a[k] for k in ("name", "source", "label", "devices", "ecriture", "lecture", "attente_ms")}, "loaded": loaded, "degraded": bool(self.degraded), "gib": round(a["total"] / GIB, 1), "parts": rows}
        return out
