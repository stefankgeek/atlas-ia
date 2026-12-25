"""Atelier PCB (v0.35.0) : un circuit décrit avec des mots, dessiné dans un schéma, simulé, puis changé en carte prête à fabriquer.

- L'IA locale écrit seulement une description (``redaction.py``). Atlas la vérifie (``circuit.py``), et la personne la relit.
- KiCad, installé sur ce PC avec accord, dessine et contrôle (``schema.py``, ``carte.py``, ``fabrication.py``). Freerouting trace les pistes.
- Pas de fichier Gerber tant que KiCad trouve une erreur, ni sans accord écrit si le circuit parle de 230 V ou de lithium.
- Rien ne part sur Internet. Seuls KiCad et le traceur de pistes sont téléchargés, une fois.
"""
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import time
import unicodedata
import uuid
from pathlib import Path

from .. import vision
from ..background import Stopped
from ..installation import Cancelled, read, write
from ..uncensored import is_uncensored
from . import kicad, redaction, simulation
from .circuit import DANGERS, CircuitError, bom, check
from .fabrication import Builder, limits
from .modeles import MODELES
from .pieces import PIECES

FOLDER, FILE, MAX_PROJECTS = "pcb", "circuit.json", 200
PICTURES = {"schema.svg": "image/svg+xml", "pistes-dessus.svg": "image/svg+xml", "pistes-dessous.svg": "image/svg+xml", "carte-3d.png": "image/png", "carte-dessus.png": "image/png",
            "carte-dessous.png": "image/png"}
PHOTO = "photo.jpg"
KICAD_GB = 10                                    # place annoncée par KiCad


def slug(text):
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:40] or "circuit"


def print_of(raw):
    """Empreinte du circuit : une fabrication faite avant une modification n'est plus valable."""
    return hashlib.sha256(json.dumps({k: raw.get(k) for k in ("nom", "composants", "liaisons", "courants")}, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


class Workshop:
    def __init__(self, state):
        self.state, self.path, self.share = state, Path(state.path), state.share
        self.root = self.path / FOLDER
        self.router = kicad.Router(self.path)
        self.lock, self.cancel = threading.RLock(), threading.Event()
        self.running, self.last_run, self.worker, self.run = False, 0.0, None, None
        self.job = {"active": False, "text": "", "progress": 0, "project": ""}
        self._kicad = (0.0, None)

    # ------------------------------------------------------------------ état
    def kicad(self, fresh=False):
        seen, found = self._kicad
        if fresh or time.monotonic() - seen > 30:
            found = kicad.find()
            self._kicad = (time.monotonic(), found)
        return found

    def check(self):
        if self.cancel.is_set():
            raise Stopped

    def view(self):
        found = self.kicad()
        rows = sorted((self._read(p.parent.name) for p in self.root.glob("*/" + FILE)) if self.root.is_dir() else (), key=lambda p: -p["modifie"])
        return {"kicad": {"installe": bool(found), "version": found["version"] if found else "", "possible": os.name == "nt", "traceur": self.router.ready, "traceur_mo": kicad.DOWNLOAD_MB},
                "projets": [{"id": p["id"], "nom": p["brut"]["nom"], "modifie": p["modifie"], "etat": self._state(p)} for p in rows],
                "modeles": [{"id": k, "nom": m["nom"], "description": m["description"]} for k, m in MODELES.items()],
                "pieces": [{"type": k, "nom": p["label"], "lettre": p["letter"], "valeur": p["value"], "broches": list(dict.fromkeys(x["name"] for x in p["pins"] if x["role"] != "no_connect"))}
                           for k, p in PIECES.items()],
                "job": self.job}

    def _state(self, p):
        done = p.get("resultat")
        if p["problemes"]:
            return "a_corriger"
        if not done or done["empreinte"] != print_of(p["brut"]):
            return "a_fabriquer"
        return "pret" if done.get("gerber") else "erreurs"

    # ------------------------------------------------------------------ fichiers d'un circuit
    def folder(self, ident):
        if not re.fullmatch(r"[0-9a-f]{12}", str(ident)):
            raise ValueError("Circuit inconnu.")
        return self.root / ident

    def _read(self, ident):
        p = read(self.folder(ident), FILE)
        if not p.get("brut"):
            return {"id": ident, "cree": 0, "modifie": 0, "brut": {"nom": "Circuit illisible", "description": "", "composants": [], "liaisons": {}}, "problemes": ["Ce circuit est illisible."]}
        return p

    def _load(self, ident):
        if not (self.folder(ident) / FILE).is_file():
            raise ValueError("Ce circuit n'existe plus.")
        return self._read(ident)

    def _save(self, p):
        p["modifie"] = time.time()
        write(self.folder(p["id"]), FILE, p)

    def _new(self, raw, problems=(), **more):
        if self.root.is_dir() and sum(1 for _ in self.root.iterdir()) >= MAX_PROJECTS:
            raise ValueError(f"Tu as déjà {MAX_PROJECTS} circuits : supprimes-en avant d'en créer un autre.")
        p = {"id": uuid.uuid4().hex[:12], "cree": time.time(), "brut": raw, "problemes": list(problems), **more}
        self._save(p)
        return p

    def get(self, ident):
        """Circuit complet pour l'écran, revérifié à chaque lecture."""
        p = self._load(ident)
        out = {k: p.get(k) for k in ("id", "brut", "origine", "photo", "relu", "manque", "note", "simulation")}
        try:
            good = check(p["brut"])
            out.update(problemes=[], remarques=good["remarques"], dangers=[{"id": d, "texte": DANGERS[d]} for d in good["dangers"]], achats=bom(good),
                       tensions=simulation.supplies(good), boutons=[c["ref"] for c in good["composants"] if c["type"] == "bouton"])
        except CircuitError as exc:
            out.update(problemes=exc.problems, remarques=[], dangers=[], achats=[], tensions={}, boutons=[])
        p["problemes"] = out["problemes"]
        out["etat"], done = self._state(p), p.get("resultat")
        if out["simulation"] and out["simulation"].get("empreinte") != print_of(p["brut"]):
            out["simulation"] = None
        out["accord"] = bool(p.get("accord")) and set(p["accord"]) >= {d["id"] for d in out["dangers"]}
        if done:
            here = self.folder(ident) / "fabrication"
            out["resultat"] = {**done, "perime": done["empreinte"] != print_of(p["brut"]), "images": [n for n in PICTURES if (here / n).is_file()],
                               "fichiers": self._files(p, out["accord"] or not out["dangers"])}
        return out

    def _files(self, p, agreed):
        done, here = p["resultat"], self.folder(p["id"]) / "fabrication"
        if done["empreinte"] != print_of(p["brut"]):
            return []
        name = done["nom"]
        rows = [(name + "-schema.pdf", "Schéma (PDF)"), (name + "-composants.csv", "Liste des composants (Excel)"), (name + ".kicad_pcb", "Carte KiCad")]
        if done.get("gerber") and agreed:
            rows = [(done["gerber"], "Gerber pour le fabricant (ZIP)"), (name + "-positions.csv", "Positions des composants"), *rows]
        return [{"nom": f, "texte": t, "taille": (here / f).stat().st_size} for f, t in rows if (here / f).is_file()]

    def file(self, ident, name):
        """Contenu d'un fichier proposé à la personne, et de lui seul."""
        if name not in {f["nom"] for f in (self.get(ident).get("resultat") or {}).get("fichiers", [])}:
            raise ValueError("Ce fichier n'est pas disponible.")
        return (self.folder(ident) / "fabrication" / name).read_bytes()

    def picture(self, ident, name):
        if name == PHOTO and (self.folder(ident) / PHOTO).is_file():
            return (self.folder(ident) / PHOTO).read_bytes(), "image/jpeg"
        path = self.folder(ident) / "fabrication" / name
        return (path.read_bytes(), PICTURES[name]) if name in PICTURES and path.is_file() else None

    # ------------------------------------------------------------------ actions immédiates
    def from_model(self, key):
        if key not in MODELES:
            raise ValueError("Circuit modèle inconnu.")
        m = {k: v for k, v in MODELES[key].items() if k != "mots"}
        return self.get(self._new(redaction.tidy(m), origine="modele")["id"])

    def save(self, data):
        """Circuit corrigé à la main. Il est gardé même avec des erreurs, pour ne pas perdre le travail."""
        with self.lock:
            self._free(data.get("id"))
            p = self._load(data.get("id"))
            p["brut"] = redaction.tidy(data)
            if data.get("relu") is True:
                p["relu"] = True
            try:
                check(p["brut"])
                p["problemes"] = []
            except CircuitError as exc:
                p["problemes"] = exc.problems
            self._save(p)
        return self.get(p["id"])

    def agree(self, ident, confirm):
        """Accord écrit devant un danger (230 V, lithium). Il ne vaut que pour les dangers montrés."""
        if confirm is not True:
            raise ValueError("Confirme d'abord que tu as lu l'avertissement.")
        with self.lock:
            p = self._load(ident)
            p["accord"] = check(p["brut"])["dangers"]
            self._save(p)
        return self.get(ident)

    def delete(self, ident, confirm):
        if confirm is not True:
            raise ValueError("Confirme la suppression.")
        with self.lock:
            self._free(ident)
            self._load(ident)
            shutil.rmtree(self.folder(ident))
        return {"ok": True}

    def export(self, ident):
        """Copie le projet KiCad et les fichiers proposés dans Documents/Atlas/PCB, sans écraser une copie précédente."""
        p = self.get(ident)
        done = p.get("resultat")
        if not done or done["perime"]:
            raise ValueError("Fabrique d'abord la carte.")
        base, name = Path(self.state.files.work) / "PCB", done["nom"]
        target, n = base / name, 2
        while target.exists():
            target, n = base / f"{name}-{n}", n + 1
        target.mkdir(parents=True)
        source = self.folder(ident) / "fabrication"
        wanted = {f["nom"] for f in done["fichiers"]} | {name + x for x in (".kicad_sch", ".kicad_pro", ".kicad_pcb")} | {"sym-lib-table", "fp-lib-table", "carte-3d.png"}
        for f in wanted:
            if (source / f).is_file():
                shutil.copy2(source / f, target / f)
        return {"dossier": str(target), "projet": str(target / (name + ".kicad_pro"))}

    def open_kicad(self, ident):
        """Ouvre une copie dans KiCad : ce que la personne y change n'abîme pas le circuit d'Atlas."""
        found = self.kicad()
        if not found or not found["app"]:
            raise ValueError("KiCad n'est pas installé.")
        out = self.export(ident)
        subprocess.Popen([found["app"], out["projet"]], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=kicad.NO_WINDOW)
        return out

    # ------------------------------------------------------------------ tâches
    def _free(self, ident=None):
        if self.running and (ident is None or self.job["project"] == ident):
            raise ValueError("L'atelier travaille déjà : attends la fin, ou appuie sur « Arrêter ».")

    def _launch(self, target, *args, project="", first="Préparation…"):
        with self.lock:
            self._free()
            self.cancel.clear()
            self.run = kicad.Runner()
            self.running, self.last_run = True, time.time()
            self.job = {"active": True, "text": first, "progress": 0, "project": project}

        def work():
            text, ident = "", project
            try:
                text, ident = target(*args)
            except (Stopped, Cancelled):
                text = "Arrêté."
            except ValueError as exc:
                text = str(exc)
            except Exception as exc:
                text = f"L'étape a échoué : {type(exc).__name__} : {exc}"[:500]
            finally:
                self.running = False
                self.job = {"active": False, "text": text, "progress": 0, "project": ident}
        self.worker = threading.Thread(target=work, daemon=True)
        self.worker.start()
        return self.job

    def _say(self, text, progress=None):
        self.check()
        self.job = {**self.job, "text": text, **({} if progress is None else {"progress": max(0, min(99, int(progress)))})}

    def halt(self):
        self.cancel.set()
        self.share.interrupt(self)
        if self.run:
            self.run.halt()

    def close(self):
        self.halt()
        if self.worker and self.worker.is_alive():
            self.worker.join(timeout=5)

    # ------------------------------------------------------------------ description par l'IA
    def _ask(self, system, user, predict):
        return self.share.ask(self, system, user, predict, model=self.state.router.route(user, domain="pcb")["model"])

    def create(self, data):
        text = " ".join(str(data.get("texte") or "").split())[:3000]
        image = str(data.get("image") or "")
        if image:
            picture = self.state.files.image(image)
            if not picture:
                raise ValueError("Ce fichier n'est pas une image lisible.")
            eyes = self._eyes()
            return self._launch(self._from_image, text, picture, eyes, str(self.state.files.get(image).get("text") or ""), first="Préparation de l'IA qui voit…")
        if len(text) < 8:
            raise ValueError("Décris ton circuit en quelques mots.")
        if not self.state.engine.tags():
            raise ValueError("Installe d'abord une IA dans « Catalogue IA », ou pars d'un circuit modèle.")
        return self._launch(self._from_text, text, first="Choix des composants…")

    def _eyes(self):
        seeing = [m for m in self.state.engine.vision_models() if not is_uncensored(m)]
        if not seeing:
            offer = self.state.vision_offer()
            raise ValueError(f"Aucune IA installée ne voit les images. Installe {offer['name']} ({offer['size']}) dans « Catalogue IA », ou décris le circuit avec des mots.")
        return self.state.router.eyes(seeing) or self.state.vision_model(seeing)

    def _from_text(self, text):
        raw, left, lack, note = redaction.from_text(self._ask, text, self._say)
        p = self._new(raw, left, origine="texte", manque=lack, note=note)
        return ("Circuit prêt : relis-le avant de fabriquer." if not left else "Circuit à corriger : Atlas montre ce qui ne va pas."), p["id"]

    def _from_image(self, text, picture, eyes, read):
        look = lambda system, user, predict: self.share.ask(self, system, user, predict, model=eyes, images=[picture])
        raw, left = redaction.from_image(look, text, self._say, read)
        p = self._new(raw, left, origine="photo", photo=True, relu=False)
        (self.folder(p["id"]) / PHOTO).write_bytes(base64.b64decode(picture))          # à comparer avec le brouillon
        return "Brouillon lu sur ton image : compare chaque ligne avec l'original.", p["id"]

    def change(self, ident, text):
        text = " ".join(str(text or "").split())[:2000]
        if len(text) < 4:
            raise ValueError("Écris ce que tu veux changer.")
        self._load(ident)

        def work():
            p = self._load(ident)
            raw, left, lack = redaction.change(self._ask, p["brut"], text, self._say)
            if left:
                raise ValueError("L'IA n'a pas réussi ce changement, ton circuit est resté tel quel. Il restait : " + " ".join(left[:2]))
            p.update(precedent=p["brut"], brut=raw, problemes=[], manque=lack)
            self._save(p)
            return "Changement fait : relis le circuit.", ident
        return self._launch(work, project=ident, first="Atlas lit ton circuit…")

    # ------------------------------------------------------------------ installation, simulation, fabrication
    def install(self):
        if self.kicad(fresh=True):
            raise ValueError("KiCad est déjà installé.")
        if os.name != "nt":
            raise ValueError("Sous Linux, installe KiCad 9 ou plus avec le gestionnaire de paquets (paquets kicad, kicad-symbols et kicad-footprints).")
        free = shutil.disk_usage(os.getenv("ProgramFiles") or "C:\\").free / 1e9
        if free < KICAD_GB + 1:
            raise ValueError(f"Il faut {KICAD_GB + 1} Go libres sur le disque de Windows, il en reste {free:.0f}.")

        def work():
            from ..setup_auto import record_installed
            from ..windows_setup import install_from_web

            told = []

            def log(line):
                self.check()
                told.append(line)
                m = re.search(r": (\d+) %", line)
                self._say(line[:200], int(m[1]) * 0.7 if m else None)
            ok, _ = install_from_web("kicad", self.path / "telechargements", log)
            if not self.kicad(fresh=True):
                raise ValueError("KiCad n'a pas été installé. " + ("Redémarre Windows, puis réessaie." if ok else told[-1] if told else "Réessaie."))
            record_installed(self.path, "kicad", "téléchargement direct")
            self._say("Installation du traceur de pistes…", 80)
            self.router.prepare(lambda t: self._say(t), self.cancel)
            return "KiCad est prêt.", ""
        return self._launch(work, first="Téléchargement de KiCad…")

    def _ready(self, ident):
        found = self.kicad(fresh=True)
        if not found:
            raise ValueError("Installe d'abord KiCad : le bouton est en haut de l'Atelier PCB.")
        p = self._load(ident)
        return found, p, check(p["brut"])

    def simulate(self, ident, pressed=()):
        found, p, circuit = self._ready(ident)
        known = {c["ref"] for c in circuit["composants"] if c["type"] == "bouton"}
        pressed = [r for r in pressed if r in known] if isinstance(pressed, list) else []

        def work():
            self._say("Calcul des tensions et des courants…", 40)
            with_folder = self.folder(ident) / "simulation"
            with_folder.mkdir(exist_ok=True)
            out = simulation.simulate(circuit, found["ngspice"], self.run, pressed, folder=with_folder)
            fresh = self._load(ident)
            fresh["simulation"] = {**out, "appuyes": pressed, "empreinte": print_of(p["brut"])}
            self._save(fresh)
            return "Simulation terminée.", ident
        return self._launch(work, project=ident, first="Préparation de la simulation…")

    def build(self, ident, holes=True):
        found, p, circuit = self._ready(ident)
        if p.get("photo") and not p.get("relu"):
            raise ValueError("Ce circuit vient d'une photo. Compare-le avec l'original, puis coche « J'ai comparé avec l'original ».")

        def work():
            name, final = slug(circuit["nom"]), self.folder(ident) / "fabrication"
            folder = self.folder(ident) / "en-cours"
            shutil.rmtree(folder, ignore_errors=True)
            folder.mkdir(parents=True)
            try:
                self.router.prepare(lambda t: self._say(t, 2), self.cancel)
                maker = Builder(found, self.router, self.run, self._say)
                nets, sheet = maker.draw(circuit, folder, name)
                board = maker.lay(circuit, folder, name, nets, holes)
                alerts = sheet + board.pop("alertes")
                lost = maker.pictures(folder, name)
                bad = [a for a in alerts if a["niveau"] == "erreur"]
                gerber = "" if bad else maker.gerbers(folder, name)
                self.check()
                shutil.rmtree(final, ignore_errors=True)
                folder.replace(final)
            finally:
                shutil.rmtree(folder, ignore_errors=True)
            fresh = self._load(ident)
            fresh["resultat"] = {"empreinte": print_of(p["brut"]), "nom": name, "date": time.time(), "alertes": alerts[:60], "erreurs": len(bad), "gerber": gerber, "carte": board,
                                 "pistes": limits(circuit), "kicad": found["version"], "images_ratees": len(lost)}
            self._save(fresh)
            return ("Carte terminée : KiCad n'a trouvé aucune erreur." if not bad else f"Carte faite, mais KiCad a trouvé {len(bad)} erreur(s) : pas de fichier Gerber."), ident
        return self._launch(work, project=ident)
