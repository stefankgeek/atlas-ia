"""Récupérer ses IA depuis un autre PC relié (v0.70.0) : les fichiers passent d'un PC à l'autre, sans rien télécharger d'Internet.

Le PC qui prête sa puissance appelle l'autre par la liaison chiffrée du mini-datacenter. Dans un sens il prend les morceaux, dans l'autre il les donne :
aucune porte de plus ne s'ouvre.

- Chaque PC choisit s'il laisse copier ses IA. C'est coupé au départ, et impossible pendant un prêt limité dans le temps.
- Un PC ne donne que les fichiers des IA qu'il vient de proposer, et n'accepte que les morceaux qu'il a demandés, à la bonne place.
- Une coupure ne perd rien : la copie repart du dernier morceau reçu.
- L'empreinte de chaque fichier est contrôlée avant de servir. Une IA déjà installée ici n'est jamais remplacée.
- Une version apprise avec les données de la personne ne part que si la liaison partage « Tout ».
"""
import hashlib
import http.client
import json
import os
import re
import shutil
import threading
import time
from pathlib import Path

from .. import hub
from ..installation import Cancelled
from ..llamacpp import MINE, PREFIX, describe, digest_of, is_llama, safe_path
from ..model_catalog import disk_free, ollama_folder
from ..worker import secure_write
from . import appareil

PIECE = 8 << 20
EVERY, FRESH, MARGIN = 10, 60, 2            # secondes entre deux passages ; durée d'une liste ; Go laissés libres
MAX_FILE, MAX_MODELS, MAX_FILES, MAX_CARD = 4 << 40, 300, 200, 200_000
SHA = re.compile(r"[0-9a-f]{64}")
OLD = "L'Atlas de l'autre PC est trop ancien pour partager ses IA : mets-le à jour."


def room_text(gb):
    return f"{gb:.1f}".replace(".", ",") + " Go"


def card_path(name):
    """Fiche d'une IA d'Ollama, à l'emplacement que toutes ses versions savent lire."""
    host, owner, model, tag = hub.split(name)
    return ollama_folder() / "manifests" / (host or "registry.ollama.ai") / owner / model / tag


def raw_card(name):
    host, owner, model, tag = hub.split(name)
    for path in (ollama_folder() / "manifests-v2" / (host or "ollama.com").replace(":", "%3A") / owner / model / tag, card_path(name)):
        try:
            return path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
    return ""


def card_files(text, blob=None):
    """Fichiers cités par une fiche d'Ollama : {empreinte: taille}. Une liste de fiches renvoie à d'autres fiches, lues par ``blob``."""
    found, personal = {}, False
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("Fiche illisible.")
    rows = [data.get("config"), *(data.get("layers") or [])]
    for child in data.get("manifests") or []:
        rows.append(child)
        if blob and not child.get("layers"):
            more, mine = card_files(blob(child["digest"]))
            found.update(more)
            personal |= mine
        else:
            rows += [child.get("config"), *(child.get("layers") or [])]
    for x in rows:
        if not isinstance(x, dict) or not x.get("digest"):
            continue
        sha, size = str(x["digest"]).removeprefix("sha256:"), x.get("size")
        if not SHA.fullmatch(sha) or not isinstance(size, int) or not 0 <= size <= MAX_FILE:
            raise ValueError("Fiche illisible.")
        found[sha] = size
        personal |= str(x.get("mediaType", "")).endswith(".adapter")
    return found, personal


def clean_offer(rows):
    """Liste reçue d'un autre PC. Tout vient du réseau : seuls les champs connus et bien formés sont gardés."""
    out = {}
    for r in rows[:MAX_MODELS] if isinstance(rows, list) else []:
        try:
            name, kind, card = str(r["nom"]), r["genre"], r["fiche"]
            if any(p.strip(".") == "" for p in re.split(r"[/:]", name)):
                continue                                # « .. » sortirait du dossier
            hub.split(name)
            if name.startswith(PREFIX + "reparti/") or (kind == "llama") != is_llama(name):
                continue
            files = []
            for f in r["fichiers"][:MAX_FILES]:
                sha, size = str(f["sha"]), f["taille"]
                if not re.fullmatch(r"[0-9a-f]{64}", str(f["id"])) or sha and not SHA.fullmatch(sha) or not isinstance(size, int) or not 0 < size <= MAX_FILE:
                    raise ValueError
                files.append({"id": str(f["id"]), "sha": sha, "taille": size})
            if kind == "ollama":
                if not isinstance(card, str) or len(card) > MAX_CARD or any(not f["sha"] for f in files):
                    raise ValueError
                known = {f["sha"]: f["taille"] for f in files}
                if any(known.get(s) != n for s, n in card_files(card)[0].items() if n):
                    raise ValueError
            elif kind == "llama":
                names = [safe_path(x["file"]).as_posix() for x in card["files"]]
                if len(names) != len(files) or len(set(names)) != len(names) or not 0 <= int(card["main"]) < len(names) or not -1 <= int(card["mmproj"]) < len(names):
                    raise ValueError
                card = {"repo": str(card.get("repo") or "")[:200], "revision": str(card.get("revision") or "")[:80], "main": int(card["main"]), "mmproj": int(card["mmproj"]),
                        "files": [{"file": n, "table": x.get("table") is True} for n, x in zip(names, card["files"])]}
                if card["repo"]:
                    safe_path(card["repo"])
            else:
                continue
            if files:
                out[name] = {"nom": name, "genre": kind, "fiche": card, "fichiers": files, "go": round(sum(f["taille"] for f in files) / 1e9, 1)}
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    return out


class Copies:
    def __init__(self, parc):
        self.parc, self.lock = parc, threading.RLock()
        self.file = parc.file.parent / "parc-ia-copies.json"
        self.offers, self.here = {}, (0.0, "", {}, {})      # offers : {liaison: {rows, tampon, partage, quand}} ; here : (heure, tampon, IA, fichiers) de ce PC
        self.stop, self.next = threading.Event(), 0.0
        self.jobs = {}
        try:
            saved = json.loads(self.file.read_text(encoding="utf-8"))
            self.jobs = {n: j for n, j in saved.items() if isinstance(j, dict) and j.get("etat") in ("copie", "echec")}
        except (OSError, ValueError, AttributeError):
            pass

    def start(self):
        threading.Thread(target=self._loop, daemon=True).start()

    def close(self):
        self.stop.set()

    def _loop(self):
        while not self.parc.closing.wait(2):
            try:
                self.tick()
            except Exception as exc:                    # une copie ratée ne doit jamais gêner le reste
                self.parc.say(f"Copie d'IA : {str(exc)[:200] or type(exc).__name__}")
                self.next = time.monotonic() + 60

    def tick(self):
        if self.parc.held:                              # « Tout arrêter »
            return
        self.finish()
        if time.monotonic() < self.next:
            return
        self.next = time.monotonic() + EVERY
        config = self.parc.lent()
        if config and config.get("actif") is not False and not config.get("fin"):
            self.visit(config)

    def _save(self):
        secure_write(self.file, json.dumps(self.jobs, ensure_ascii=False).encode())

    # ------------------------------------------------------------------ ce que ce PC propose
    def allowed(self, link):
        c = (self.parc.lent() or {}) if link == "chez" else self.parc.device(link)
        return bool(c.get("ia_partage")) and not c.get("fin") and c.get("actif") is not False

    def allow(self, link, on):
        c = (self.parc.lent() or {}) if link == "chez" else self.parc.device(link)
        if on and c.get("fin"):
            raise ValueError("Ce prêt est limité dans le temps : tes IA restent sur ce PC.")
        self.parc.set_link(link, "ia_partage", bool(on))
        self.next = 0.0

    def mine(self):
        """IA de ce PC qui peuvent être copiées, relues au plus une fois par minute : (tampon, {nom: IA}, {identifiant: chemin})."""
        at, stamp, rows, files = self.here
        if stamp and time.monotonic() - at < FRESH:
            return stamp, rows, files
        rows, files, engine = {}, {}, self.parc.state.engine
        blobs = ollama_folder() / "blobs"
        for m in engine.installed_ollama():
            name = m["name"]
            try:
                card = raw_card(name)
                parts, personal = card_files(card, lambda d: (blobs / d.replace(":", "-")).read_text(encoding="utf-8"))
                paths = {s: blobs / ("sha256-" + s) for s in parts}
                if not parts or any(p.stat().st_size != parts[s] for s, p in paths.items()):
                    continue
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                continue
            files.update(paths)
            rows[name] = {"nom": name, "genre": "ollama", "fiche": card, "fichiers": [{"id": s, "sha": s, "taille": n} for s, n in parts.items() if n], "perso": personal or ":rev-" in name}
        for name, m in (engine.llama.config()["models"] if engine.llama else {}).items():
            try:
                if name.startswith(PREFIX + "reparti/"):
                    continue
                listed, order = [], [f["path"] for f in m["files"]]
                for f in m["files"]:
                    s = Path(f["path"]).stat()
                    if s.st_size != f["size"]:
                        raise ValueError
                    ident = f.get("sha256") or hashlib.sha256(f"{f['path']}|{s.st_size}|{s.st_mtime_ns}".encode()).hexdigest()       # fichier ajouté à la main : son empreinte n'est pas connue
                    files[ident] = Path(f["path"])
                    listed.append({"id": ident, "sha": f.get("sha256") or "", "taille": f["size"]})
                card = {"repo": m.get("repo") or "", "revision": m.get("revision") or "", "main": order.index(m["main"]), "mmproj": order.index(m["mmproj"]) if m.get("mmproj") else -1,
                        "files": [{"file": f["file"], "table": bool(f.get("table"))} for f in m["files"]]}
            except (OSError, ValueError, KeyError, TypeError):
                continue
            rows[name] = {"nom": name, "genre": "llama", "fiche": card, "fichiers": listed, "perso": ":rev-" in name}
        stamp = hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()[:24]
        self.here = time.monotonic(), stamp, rows, files
        return stamp, rows, files

    def offer(self, link):
        """(tampon, IA proposées à cette liaison)."""
        if not self.allowed(link):
            return "", []
        stamp, rows, _ = self.mine()
        everything = self.parc.exchange.level(link)[0] == 3
        rows = [{k: v for k, v in r.items() if k != "perso"} for r in rows.values() if everything or not r["perso"]]
        return f"{stamp}-{int(everything)}", rows

    def piece(self, link, ident, start):
        """Un morceau d'un fichier proposé à cette liaison, et d'aucun autre."""
        if not any(f["id"] == ident for r in self.offer(link)[1] for f in r["fichiers"]):
            raise ValueError("Ce fichier n'est pas proposé par ce PC.")
        if not isinstance(start, int) or start < 0:
            raise ValueError("Morceau invalide.")
        with self.mine()[2][ident].open("rb") as f:
            f.seek(start)
            return f.read(PIECE)

    # ------------------------------------------------------------------ ce que ce PC demande
    def installed(self):
        return {m["name"] for m in self.parc.state.engine.installed_all()}

    def take(self, link, name):
        """La personne veut cette IA : les fichiers qui manquent sont notés, puis arrivent morceau par morceau."""
        with self.lock:
            row = (self.offers.get(link) or {}).get("rows", {}).get(name)
            if not row:
                raise ValueError("L'autre PC ne propose plus cette IA.")
            if name in self.installed() or row["genre"] == "ollama" and raw_card(name):
                raise ValueError("Cette IA est déjà installée ici.")
            if (self.jobs.get(name) or {}).get("etat") == "copie":
                raise ValueError("Cette IA est déjà en cours de copie.")
            job = {"liaison": link, "etat": "copie", "texte": "", "quand": time.time(), **{k: row[k] for k in ("nom", "genre", "fiche", "fichiers")}}
            if row["genre"] == "llama":
                job["dossier"] = self.parc.state.engine.originals.config()["folder"]
            left = self.missing(job) + sum(self.missing(j) for j in self.jobs.values() if j["etat"] == "copie" and j["genre"] == job["genre"])
            free = disk_free(self.home(job))
            if free < left / 1e9 + MARGIN:
                raise ValueError(f"Pas assez de place : il faut {room_text(left / 1e9 + MARGIN)}, il reste {room_text(free)}.")
            self.jobs[name] = job
            self._save()
            self.next = 0.0
        self.parc.say(f"{name} : copie demandée à {self.who(link)}.")

    def take_all(self, link):
        """Toutes les IA qui manquent ici, la plus légère d'abord. Rend celles qui n'ont pas pu être demandées."""
        rows, here, left = (self.offers.get(link) or {}).get("rows", {}), self.installed(), []
        for r in sorted(rows.values(), key=lambda r: r["go"]):
            if r["nom"] in here or (self.jobs.get(r["nom"]) or {}).get("etat") == "copie":
                continue
            try:
                self.take(link, r["nom"])
            except ValueError as exc:
                left.append(f"{r['nom']} : {exc}")
        return left

    def cancel(self, name):
        with self.lock:
            job = self.jobs.pop(name, None)
            if not job:
                raise ValueError("Cette copie n'existe plus.")
            self._save()
            self.sweep(job)

    def sweep(self, job):
        """Efface les morceaux d'une copie annulée, sauf ceux qui servent à une autre."""
        kept = {f["id"] for j in self.jobs.values() for f in j["fichiers"]}
        for f in job["fichiers"]:
            if f["id"] not in kept:
                try:
                    self.part(job, f).unlink(missing_ok=True)
                except OSError:
                    pass                                # Windows : fichier en cours de vérification, effacé juste après

    def who(self, link):
        return ((self.parc.lent() or {}).get("chez") or "l'autre PC") if link == "chez" else self.parc.name(link)

    @staticmethod
    def home(job):
        return ollama_folder() if job["genre"] == "ollama" else Path(job["dossier"])

    def part(self, job, f):
        return self.home(job) / ".copies-atlas" / (f["id"] + ".partiel")

    def target(self, job, i):
        """Place définitive d'un fichier."""
        f = job["fichiers"][i]
        if job["genre"] == "ollama":
            return ollama_folder() / "blobs" / ("sha256-" + f["sha"])
        card = job["fiche"]
        base = Path(job["dossier"]) / (safe_path(card["repo"]) if card["repo"] else Path("autres-pc") / job["nom"].rsplit("/", 1)[-1])
        if any((base / safe_path(x["file"])).exists() for x in card["files"]):
            base /= "copie-" + job["fichiers"][0]["id"][:8]          # un autre fichier du même nom est déjà là : les deux cohabitent
        return base / safe_path(card["files"][i]["file"])

    def have(self, job, i):
        """Octets déjà arrivés pour ce fichier."""
        f = job["fichiers"][i]
        if job["genre"] == "ollama":
            try:
                if self.target(job, i).stat().st_size == f["taille"]:
                    return f["taille"]                  # partagé avec une IA déjà installée : rien à copier
            except OSError:
                pass
        try:
            return min(f["taille"], self.part(job, f).stat().st_size)
        except OSError:
            return 0

    def missing(self, job):
        return sum(f["taille"] - self.have(job, i) for i, f in enumerate(job["fichiers"]))

    def wanted(self, link):
        """Prochain morceau attendu de cette liaison, ou None."""
        if self.parc.held:
            return None
        with self.lock:
            for job in sorted(self.jobs.values(), key=lambda j: j["quand"]):
                if job["etat"] == "copie" and job["liaison"] == link:
                    for i, f in enumerate(job["fichiers"]):
                        got = self.have(job, i)
                        if got < f["taille"]:
                            return {"id": f["id"], "debut": got}
        return None

    def receive(self, link, ident, start, data):
        """Écrit un morceau demandé. Un morceau en double, en trop ou au mauvais endroit est refusé."""
        with self.lock:
            want = self.wanted(link)
            if not want or want != {"id": ident, "debut": start}:
                return want
            job, f = next((j, f) for j in self.jobs.values() if j["etat"] == "copie" and j["liaison"] == link for f in j["fichiers"] if f["id"] == ident)
            if not data or start + len(data) > f["taille"]:
                self.fail(job, "Le fichier a changé sur l'autre PC. Recommence la copie.")
                return self.wanted(link)
            part = self.part(job, f)
            try:
                part.parent.mkdir(parents=True, exist_ok=True)
                with part.open("ab") as out:
                    out.write(data)
            except OSError as exc:
                self.fail(job, f"Écriture impossible : {exc.strerror or exc}.")
            return self.wanted(link)

    def fail(self, job, text):
        job.update(etat="echec", texte=text)
        self._save()
        self.parc.say(f"{job['nom']} : {text}")

    # ------------------------------------------------------------------ rangement d'une IA entièrement arrivée
    def finish(self):
        with self.lock:
            ready = [j for j in self.jobs.values() if j["etat"] == "copie" and not self.missing(j)]
        for job in ready:
            try:
                self.install(job)
            except Cancelled:
                return
            except (OSError, ValueError) as exc:
                self.fail(job, str(exc)[:300])

    def install(self, job):
        name, check = job["nom"], []
        if name in self.installed():
            raise ValueError("Cette IA a été installée entre-temps : la copie n'a rien remplacé.")
        for i, f in enumerate(job["fichiers"]):
            part = self.part(job, f)
            if part.is_file():
                job["texte"] = "Vérification…"
                sha = digest_of(part, self.stop).hexdigest()
                if f["sha"] and sha != f["sha"]:
                    part.unlink()
                    raise ValueError("Un fichier est arrivé abîmé. Recommence la copie : seul ce fichier repartira.")
                check.append((i, part, sha))
        targets = [self.target(job, i) for i in range(len(job["fichiers"]))]
        with self.lock:
            if self.jobs.get(name) is not job:          # annulée pendant la vérification
                self.sweep(job)
                return
            shas = {}
            for i, part, sha in check:
                targets[i].parent.mkdir(parents=True, exist_ok=True)
                os.replace(part, targets[i])
                shas[i] = sha
            (self.declare_ollama if job["genre"] == "ollama" else self.declare_llama)(job, targets, shas)
            del self.jobs[name]
            self._save()
            self.here = (0.0, "", {}, {})
        self.parc.say(f"{name} est installée, copiée depuis {self.who(job['liaison'])}.")

    def declare_ollama(self, job, targets, shas):
        path = card_path(job["nom"])
        if raw_card(job["nom"]):
            raise ValueError("Cette IA a été installée entre-temps : la copie n'a rien remplacé.")
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name("." + path.name + ".partiel")
        part.write_text(job["fiche"], encoding="utf-8", newline="")
        os.replace(part, path)

    def declare_llama(self, job, targets, shas):
        llama, card = self.parc.state.engine.llama, job["fiche"]
        arch, caps = describe(targets[card["main"]])
        eyes = card["mmproj"] >= 0
        rows = [{"path": str(p), "file": x["file"], "size": f["taille"], "sha256": f["sha"] or shas.get(i, ""), "table": x["table"]} for i, (p, x, f) in enumerate(zip(targets, card["files"], job["fichiers"]))]
        entry = {"repo": card["repo"], "folder": job["dossier"], "revision": card["revision"], "arch": arch, "caps": caps + (["vision"] if eyes else []), "main": str(targets[card["main"]]),
                 "mmproj": str(targets[card["mmproj"]]) if eyes else "", "digest": hashlib.sha256("".join(sorted(r["sha256"] for r in rows)).encode()).hexdigest(), "mine": True, "files": rows}
        with llama.lock:
            llama._save(models={**llama.config()["models"], job["nom"]: entry})

    # ------------------------------------------------------------------ les deux bouts de la liaison
    def heard(self, link, data):
        """Ce que l'autre PC propose. Sans changement, il n'envoie que son tampon."""
        with self.lock:
            old = self.offers.get(link) or {}
            stamp = str(data.get("tampon") or "")[:80]
            if not isinstance(data.get("offre"), list) and stamp != old.get("tampon"):
                stamp = ""                              # liste jamais reçue (Atlas vient de redémarrer) : elle sera redemandée au prochain passage
            rows = clean_offer(data["offre"]) if isinstance(data.get("offre"), list) else old.get("rows", {})
            self.offers[link] = {"rows": rows if data.get("partage") is True else {}, "tampon": stamp, "partage": data.get("partage") is True, "quand": time.time(), "texte": ""}

    def hello(self, link):
        """Message d'un passage : ce que ce PC propose, si l'autre ne le connaît pas déjà."""
        stamp, rows = self.offer(link)
        return {"partage": self.allowed(link), "tampon": stamp, "vu": (self.offers.get(link) or {}).get("tampon", ""), "offre": rows}

    def answer(self, device, data):
        """Appelé par la porte : un PC relié passe, ou demande un morceau."""
        action = data.get("action")
        if action == "passage":
            self.heard(device, data)
            mine = self.hello(device)
            if mine["tampon"] == data.get("vu"):
                mine.pop("offre")
            return {**mine, "veut": self.wanted(device)}
        if action == "morceau":
            return self.piece(device, str(data.get("id")), data.get("debut"))
        raise ValueError("Demande inconnue.")

    def visit(self, config):
        """Un passage chez l'autre PC : montre et lit les listes, donne ce qu'il attend, prend ce qui manque ici."""
        link = appareil.Link(config["hosts"], config["port"], config["fingerprint"], config["id"], config["token"])
        try:
            mine = self.hello("chez")
            if mine["tampon"] == (self.offers.get("chez") or {}).get("connu"):
                mine.pop("offre")
            d = link.call("/ia", {"action": "passage", **mine}, 30)
            self.heard("chez", d)
            self.offers["chez"]["connu"] = d.get("vu")          # la prochaine liste ne part que si elle a changé
            want = d.get("veut")
            while isinstance(want, dict) and self.goes():
                want = link.call(f"/ia-morceau?id={want['id']}&debut={int(want['debut'])}", raw=self.piece("chez", str(want["id"]), want["debut"]), timeout=60).get("veut")
            while (want := self.wanted("chez")) and self.goes():
                data = link.call("/ia", {"action": "morceau", **want}, 60)
                if not isinstance(data, bytes):
                    raise ValueError("Réponse inattendue de l'autre PC.")
                self.receive("chez", want["id"], want["debut"], data)
        except PermissionError:
            pass                                                # retiré par l'autre PC : Join.tick s'en occupe
        except ValueError as exc:
            self.next = time.monotonic() + 60
            old = "Action inconnue" in str(exc)
            self.offers.setdefault("chez", {"rows": {}, "partage": False, "quand": 0})["texte"] = OLD if old else str(exc)[:200]
            self.next += 540 if old else 0
        except (OSError, http.client.HTTPException):
            self.next = time.monotonic() + 20                   # l'autre PC est éteint : la copie reprendra toute seule

    def goes(self):
        """La copie continue-t-elle ? Elle patiente pendant une réponse du chat."""
        state = self.parc.state
        while state.chat_lock.locked() and state.share.holder is None and not self.parc.closing.wait(0.2):
            pass
        return not self.parc.closing.is_set() and not self.parc.held

    # ------------------------------------------------------------------ écran
    def view(self):
        here, out = self.installed(), []
        try:
            hw = self.parc.state.engine.refresh_hardware()
        except Exception:
            hw = None
        for i, name, on, seen, end in self.parc.exchange.linked():
            o = self.offers.get(i) or {}
            rows = [{"nom": r["nom"], "go": r["go"], "ici": r["nom"] in here, "avis": hub.fit(hw, r["go"]) if hw else None} for r in o.get("rows", {}).values()]
            out.append({"id": i, "nom": name, "active": on, "present": seen, "fin": end, "partage": self.allowed(i), "autre": o.get("partage"), "texte": o.get("texte", ""), "ia": sorted(rows, key=lambda r: (r["ici"], r["go"]))})
        with self.lock:
            jobs = [{"nom": n, "de": self.who(j["liaison"]), "etat": j["etat"], "texte": j["texte"] or ("" if n in (self.offers.get(j["liaison"]) or {}).get("rows", {}) else "En attente de l'autre PC."), "go": round(sum(f["taille"] for f in j["fichiers"]) / 1e9, 1),
                     "fait": round(100 * (1 - self.missing(j) / max(1, sum(f["taille"] for f in j["fichiers"]))), 1)} for n, j in self.jobs.items()]
        return {"liens": out, "copies": jobs, "pause": self.parc.held, "libre": disk_free(ollama_folder())}
