"""Tous les composants des bibliothèques de KiCad installées sur ce PC, en plus de ceux qu'Atlas connaît bien.

Un composant pris ici s'écrit « kicad:Bibliothèque:Nom », suivi si besoin de « :Bibliothèque d'empreintes:Empreinte ». Atlas vérifie que chaque broche a sa pastille,
mais il ne connaît ni ses limites ni son schéma conseillé : il le dit toujours. Ce qui se branche au secteur n'est jamais proposé.
"""
import fnmatch
import json
import re
import sqlite3
import threading
import unicodedata
from contextlib import closing
from pathlib import Path

from . import sexpr
from .pieces import clean, numbers

PREFIX, INDEX, USED, FORMAT = "kicad:", "composants-kicad.sqlite", "composants-kicad.json", 1
MAX_PINS = 300
HIDDEN = ("power", "Graphic", "Simulation_SPICE")
MAINS_LIBS = ("Converter_ACDC", "Triac_Thyristor", "Relay_SolidState", "Transformer")
MAINS_NAMES = re.compile(r"(?i)IEC_?60320|mains|wall_?(?:plug|socket)|magnetron|circuitbreaker|\b(?:85|90|100)\s*-\s*(?:264|265|240|305)\s*V|\b230\s*V")
WARNING = "vient de la bibliothèque de KiCad. Atlas n'a contrôlé que l'accord entre ses broches et ses pastilles : compare avec sa notice son brochage, sa tension et son schéma conseillé."
RANGE = re.compile(r"(?i)(?<![\d.])(\d{1,2}(?:\.\d+)?)\s*V?\s*(?:-|–|to)\s*\+?(\d{1,2}(?:\.\d+)?)\s*V\b")
TO_ENGLISH = {"capteur": "sensor", "pression": "pressure", "humidite": "humidity", "temperature": "temperature", "lumiere": "light", "accelerometre": "accelerometer", "gyroscope": "gyroscope", "courant": "current",
              "regulateur": "regulator", "tension": "voltage", "moteur": "motor", "moteurs": "motor", "pas": "stepper", "ecran": "display", "afficheur": "display", "memoire": "memory", "horloge": "clock", "microcontroleur": "mcu",
              "convertisseur": "converter", "amplificateur": "amplifier", "audio": "audio", "chargeur": "charger", "batterie": "battery", "prise": "connector", "connecteur": "connector", "bouton": "switch", "relais": "relay",
              "recepteur": "receiver", "emetteur": "transmitter", "radio": "radio", "infrarouge": "infrared", "distance": "distance", "camera": "camera", "interrupteur": "switch", "porte": "gate", "bascule": "flipflop",
              "compteur": "counter", "multiplexeur": "multiplexer", "quartz": "crystal", "bobine": "inductor", "couleur": "color", "gaz": "gas", "son": "microphone", "micro": "microphone", "optocoupleur": "optocoupler"}
SMALL = {"de", "des", "du", "la", "le", "les", "un", "une", "pour", "avec", "et", "en", "au", "aux", "sur"}

START = re.compile(r'^\t\(symbol "((?:[^"\\]|\\.)*)"', re.M)
PROP = re.compile(r'^\t\t\(property "(Reference|Value|Footprint|Datasheet|Description|ki_keywords|ki_fp_filters)" "((?:[^"\\]|\\.)*)"', re.M)
PARENT = re.compile(r'^\t\t\(extends "((?:[^"\\]|\\.)*)"\)', re.M)
PAD = re.compile(r'\(pad\s+"?([^"\s()]*)"?\s+\w+')


def plain(text):
    text = unicodedata.normalize("NFD", str(text).lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def key_of(text):
    return re.sub(r"[^a-z0-9]", "", plain(text))


def blocks(text):
    """{nom: texte du symbole} d'une bibliothèque, sans l'analyser en entier : certaines font plus de 10 Mo."""
    marks = [(m[1], m.start()) for m in START.finditer(text)] + [("", text.rstrip().rfind(")"))]
    return {name: text[at:marks[i + 1][1]] for i, (name, at) in enumerate(marks[:-1])}


def symbol(share, lib, name, cache=None):
    """Symbole complet « lib:name », lu dans le KiCad de ce PC."""
    cache = {} if cache is None else cache
    if lib not in cache:
        try:
            cache[lib] = blocks((Path(share) / "symbols" / (lib + ".kicad_sym")).read_text(encoding="utf-8"))
        except OSError as exc:
            raise ValueError(f"La bibliothèque de symboles {lib} manque dans KiCad. Réinstalle KiCad avec ses bibliothèques.") from exc
    found, wanted = [], name
    while wanted in cache[lib] and len(found) < 5:
        found.append(sexpr.loads(cache[lib][wanted]))
        parent = PARENT.search(cache[lib][wanted])
        wanted = parent[1] if parent else ""
    return sexpr.symbol(["kicad_symbol_lib", *found], lib, name)


class Library:
    """Recherche et lecture des composants de KiCad. ``where`` rend la description du KiCad installé, ou None."""

    def __init__(self, path, where):
        self.path, self.where, self.lock = Path(path), where, threading.RLock()
        self.known, self.texts, self.names = {}, {}, {}
        try:
            self.kept = json.loads((self.path / USED).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.kept = {}

    # ------------------------------------------------------------------ liste
    def _open(self):
        """Base de recherche du KiCad installé. Elle est refaite une fois quand KiCad change."""
        kicad = self.where()
        if not kicad:
            raise ValueError("Installe d'abord KiCad : sa bibliothèque vient avec lui.")
        file, stamp = self.path / INDEX, f"{FORMAT} {kicad['version']} {kicad['share']}"
        with self.lock:
            try:
                with closing(sqlite3.connect(file)) as db:
                    if db.execute("SELECT version FROM etat").fetchone()[0] == stamp:
                        return file
            except (sqlite3.Error, TypeError):
                pass
            fresh = file.with_name(INDEX + ".tmp")
            fresh.unlink(missing_ok=True)
            with closing(sqlite3.connect(fresh)) as db, db:
                db.execute("CREATE TABLE etat(version)")
                db.execute("CREATE TABLE pieces(id INTEGER PRIMARY KEY, lib, nom, cle, texte, empreinte, filtres, notice, lettre, broches)")
                db.execute("CREATE VIRTUAL TABLE mots USING fts5(nom, texte, content='')")
                for path in sorted((Path(kicad["share"]) / "symbols").glob("*.kicad_sym")):
                    if path.stem not in HIDDEN and path.stem not in MAINS_LIBS and not path.stem.endswith("_IEEE"):
                        self._read(db, path)
                db.execute("CREATE INDEX cles ON pieces(cle)")
                db.execute("INSERT INTO etat VALUES(?)", (stamp,))
            fresh.replace(file)
            self.known.clear()
        return file

    @staticmethod
    def _read(db, path):
        table = blocks(path.read_text(encoding="utf-8"))
        facts = {n: {k: re.sub(r"\\(.)", r"\1", v) for k, v in PROP.findall(t)} for n, t in table.items()}
        parent = {n: m[1] for n, t in table.items() if (m := PARENT.search(t))}
        for name, own in facts.items():
            base = parent.get(name, name)
            seen = {**facts.get(base, {}), **{k: v for k, v in own.items() if v}}
            text = " ".join(filter(None, (seen.get("Description"), seen.get("ki_keywords"))))
            if "\n\t\t(power" in table[name] or MAINS_NAMES.search(name + " " + text):
                continue
            row = db.execute("INSERT INTO pieces(lib,nom,cle,texte,empreinte,filtres,notice,lettre,broches) VALUES(?,?,?,?,?,?,?,?,?)",
                             (path.stem, name, key_of(name), seen.get("Description", ""), own.get("Footprint") or seen.get("Footprint", ""), seen.get("ki_fp_filters", ""), seen.get("Datasheet", ""),
                              re.sub(r"[^A-Z]", "", seen.get("Reference", "").upper())[:3] or "U", table.get(base, "").count("(pin "))).lastrowid
            db.execute("INSERT INTO mots(rowid,nom,texte) VALUES(?,?,?)", (row, plain(name).replace("_", " "), plain(text + " " + path.stem).replace("_", " ")))

    def count(self):
        with closing(sqlite3.connect(self._open())) as db:
            return db.execute("SELECT count(*) FROM pieces").fetchone()[0]

    def search(self, text, limit=20):
        """Composants dont le nom ou la description correspond : d'abord le nom exact, puis le début du nom, puis les mots."""
        words = [TO_ENGLISH.get(w, w) for w in re.findall(r"[a-z0-9]+", plain(text)) if len(w) > 1 and w not in SMALL][:8]
        key = key_of(text)
        if not words:
            return []
        with closing(sqlite3.connect(self._open())) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute("SELECT * FROM pieces WHERE cle>=? AND cle<? ORDER BY cle<>?, empreinte='', length(cle), nom LIMIT ?", (key, key + "~", key, limit)).fetchall() if len(key) > 2 else []
            if len(rows) < limit:
                seen, query = {r["id"] for r in rows}, " ".join(f'"{w}"*' for w in words)
                more = db.execute("SELECT p.* FROM mots JOIN pieces p ON p.id=mots.rowid WHERE mots MATCH ? ORDER BY p.empreinte='', bm25(mots, 4.0, 1.0) LIMIT ?", (query, limit * 2)).fetchall()
                rows += [r for r in more if r["id"] not in seen]
        return [{"type": f"{PREFIX}{r['lib']}:{r['nom']}", "nom": r["nom"], "famille": r["lib"].replace("_", " "), "texte": r["texte"], "empreinte": r["empreinte"].split(":")[-1],
                 "notice": r["notice"] if r["notice"].startswith(("https://", "http://")) else "", "broches": r["broches"], "lettre": r["lettre"]} for r in rows[:limit]]

    def match(self, name):
        """Type d'une référence écrite par une personne ou une IA (« BME280 », « drv8833 »), prêt à dessiner. None sans correspondance nette."""
        key = key_of(name)
        if len(key) < 4 or not re.search(r"\d", key) or not self.where():
            return None
        with closing(sqlite3.connect(self._open())) as db:
            rows = db.execute("SELECT lib, nom FROM pieces WHERE cle>=? AND cle<? AND broches BETWEEN 1 AND 100 ORDER BY cle<>?, empreinte='', length(cle), nom LIMIT 3000", (key[:7], key[:7] + "~", key)).fetchall()
            held = db.execute("SELECT lib, nom FROM pieces WHERE cle LIKE ? AND broches BETWEEN 1 AND 100 ORDER BY empreinte='', length(cle), nom LIMIT 20", ("%" + key,)).fetchall() if len(key) > 4 else []
        # Le nom de KiCad peut finir par un boîtier (« DRV8833PW ») ou porter un x à la place d'un caractère libre (« STM32F103C8Tx »). « LM35 » n'est jamais « LM358 ».
        same = lambda part: re.match("".join("[a-z0-9]" if c == "x" and i > 3 else re.escape(c.lower()) + "[^a-z0-9]*" for i, c in enumerate(part) if c.isalnum()) + "$", key)
        ends = lambda part: re.match("[^a-z0-9]*".join(key) + ("(?![0-9])" if len(key) >= 5 else "(?![a-z0-9])"), part.lower())
        inside = [r for r in held if key in [key_of(w) for w in r[1].split("_")]]                       # « Pololu_Breakout_A4988 »
        for lib, part in [*(r for r in rows if same(r[1])), *(r for r in rows if ends(r[1])), *inside][:12]:
            kind = f"{PREFIX}{lib}:{part}"
            if self.piece(kind):
                return kind
        return None

    # ------------------------------------------------------------------ un composant
    def footprints(self, kind):
        """Empreintes possibles, avec une pastille pour chaque broche. La première est celle que KiCad conseille."""
        lib, name, *_ = kind[len(PREFIX):].split(":")
        row, share = self._row(lib, name), self.where()["share"]
        rows = {n for p in sexpr.pins(symbol(share, lib, name, self.texts)) for n in numbers(p["num"])}
        out = [row["empreinte"]] if ":" in row["empreinte"] and rows <= self._pads(row["empreinte"]) else []
        filters = [f.lower() for f in row["filtres"].split()]
        if filters and not self.names:
            self.names = {f"{d.stem}:{f.stem}": f.stem.lower() for d in sorted((Path(share) / "footprints").glob("*.pretty")) for f in d.glob("*.kicad_mod")}
        full = [n for n, short in sorted(self.names.items(), key=lambda x: ("handsolder" not in x[1], len(x[0]), x[0])) if any(fnmatch.fnmatchcase(n.lower() if ":" in f else short, f) for f in filters)]
        for n in full[:150]:
            if n not in out and rows <= self._pads(n):
                out.append(n)
            if len(out) >= 20:
                break
        return out

    def _pads(self, footprint):
        lib, name = footprint.split(":", 1)
        if re.search(r"[/\\]|\.\.", footprint):
            return set()
        try:
            return set(PAD.findall((Path(self.where()["share"]) / "footprints" / (lib + ".pretty") / (name + ".kicad_mod")).read_text(encoding="utf-8"))) - {""}
        except OSError:
            return set()

    def _row(self, lib, name):
        with closing(sqlite3.connect(self._open())) as db:
            db.row_factory = sqlite3.Row
            row = db.execute("SELECT * FROM pieces WHERE lib=? AND nom=?", (lib, name)).fetchone()
        if not row:
            raise ValueError(f"KiCad n'a pas de composant « {name[:60]} » utilisable par Atlas.")
        return row

    def piece(self, kind):
        """Le composant, dans la même forme que ceux d'Atlas. None s'il n'existe pas ou n'a pas d'empreinte sûre."""
        with self.lock:
            if kind in self.known:
                return self.known[kind]
            try:
                found = self._build(kind) if self.where() else self.kept.get(kind)
            except (ValueError, OSError, sqlite3.Error):
                found = None
            if self.where() or found:
                self.known[kind] = found
            if found and self.kept.get(kind) != found:
                self.kept[kind] = found                       # un circuit gardé reste lisible même si KiCad est retiré
                self.path.mkdir(parents=True, exist_ok=True)
                (self.path / USED).write_text(json.dumps(self.kept, ensure_ascii=False), encoding="utf-8")
            return found

    def _build(self, kind):
        lib, name, *chosen = kind[len(PREFIX):].split(":")
        row = self._row(lib, name)
        pins = [{"num": n, "name": clean(p["name"]) if p["name"] not in ("", "~") else n, "role": p["role"]}
                for p in sexpr.pins(symbol(self.where()["share"], lib, name, self.texts)) for n in numbers(p["num"])]
        self.texts.clear()
        pins = list({p["num"]: p for p in pins}.values())
        footprint = ":".join(chosen) if len(chosen) == 2 else next(iter(self.footprints(kind)), "")
        if not pins or len(pins) > MAX_PINS or not footprint or not {p["num"] for p in pins} <= self._pads(footprint):
            return None
        return {"type": kind, "label": name, "symbol": f"{lib}:{name}", "footprint": footprint, "letter": row["lettre"], "value": name[:40], "pins": pins, "sim": "", "size": [5, 5],
                "edge": lib.startswith("Connector"), "kicad": True, "about": row["texte"], "sheet": row["notice"]}
